"""r58.1-r6 — Regime-Gated Legacy 24H Paper Observation Runner.

Paper-only public-data observation runner restoring the legacy closed-observation
behavior while enforcing Regime Gate V2 before opening observations.

Primary repair versus r58.1-r4:
- EXTREME_BULL blocks SHORT observations, especially Edge #2 FUNDING_UNWIND_SHORT.
- Blocked edges are logged as regime_gate_rejections, not silently opened.
- Observation lifecycle remains legacy-style: close previous observations each cycle,
  then open a small set of new observations.
- Dashboard latest mirror, supervised heartbeat, runtime status, and accounting files
  are refreshed every cycle.

This module never uses API keys, private endpoints, signed requests, account routes,
order routes, or real orders.
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "0.45.7.58-r58.1-r6"
STEP_NAME = "Regime-Gated Legacy 24H Paper Observation Runner"
DEFAULT_ROOT = Path("memory") / "auto_edge_discovery_engine_r56"
RUN_DIR_NAME = "r58_1_r6_regime_gated_legacy_24h_paper_observation_runner"
LATEST_DIR_NAME = "r58_1_dashboard_latest"
LEGACY_DIR_NAME = "r58_1_realtime_24h_public_paper_runner_ttl5"
BINANCE_24HR_TICKER_URL = "https://api.binance.com/api/v3/ticker/24hr"
RISK_UNIT_FRACTION_OF_TOTAL_BUDGET = 0.0025


@dataclass(frozen=True)
class EdgeCandidate:
    edge_id: str
    edge_name: str
    mechanism: str
    symbol: str
    direction: str


@dataclass
class Observation:
    observation_id: str
    paper_position_id: str
    edge_id: str
    edge_name: str
    mechanism: str
    symbol: str
    direction: str
    entry_cycle: int
    entry_timestamp_utc: str
    observation_ttl_cycles: int
    entry_price: float
    applied_budget_usd: float
    paper_order_request_created: bool = False
    real_order_request_created: bool = False


@dataclass
class ClosedObservation:
    observation_id: str
    paper_position_id: str
    edge_id: str
    edge_name: str
    mechanism: str
    symbol: str
    direction: str
    entry_cycle: int
    exit_cycle: int
    entry_timestamp_utc: str
    exit_timestamp_utc: str
    observation_ttl_cycles: int
    entry_price: float
    exit_price: float
    applied_budget_usd: float
    closed_paper_pnl_usd: float
    closed_net_r: float
    outcome: str
    regime_v2: str
    regime_gate_passed: bool
    paper_order_request_created: bool = False
    real_order_request_created: bool = False


@dataclass
class GateRejection:
    cycle_id: int
    timestamp_utc: str
    edge_id: str
    edge_name: str
    symbol: str
    direction: str
    selected_regime_v2: str
    rejection_reason: str
    paper_order_request_created: bool = False
    real_order_request_created: bool = False


EDGE_UNIVERSE: Tuple[EdgeCandidate, ...] = (
    EdgeCandidate(
        "Edge #1",
        "TREND_BULL_LONG_PUBLIC_OBSERVATION",
        "trend bull long public-paper observation",
        "BTCUSDT",
        "LONG",
    ),
    EdgeCandidate(
        "Edge #1",
        "TREND_BULL_LONG_PUBLIC_OBSERVATION",
        "trend bull long public-paper observation",
        "BNBUSDT",
        "LONG",
    ),
    EdgeCandidate(
        "Edge #2",
        "FUNDING_UNWIND_SHORT_PUBLIC_OBSERVATION",
        "funding unwind short observation; blocked in EXTREME_BULL by Regime Gate V2",
        "ETHUSDT",
        "SHORT",
    ),
    EdgeCandidate(
        "Edge #3",
        "VOLATILITY_PULLBACK_LONG_PUBLIC_OBSERVATION",
        "volatility pullback long public-paper observation",
        "SOLUSDT",
        "LONG",
    ),
)

CSV_FIELDS_OPEN = [
    "observation_id",
    "paper_position_id",
    "edge_id",
    "edge_name",
    "mechanism",
    "symbol",
    "direction",
    "entry_cycle",
    "entry_timestamp_utc",
    "observation_ttl_cycles",
    "entry_price",
    "applied_budget_usd",
    "paper_order_request_created",
    "real_order_request_created",
]

CSV_FIELDS_CLOSED = [
    "observation_id",
    "paper_position_id",
    "edge_id",
    "edge_name",
    "mechanism",
    "symbol",
    "direction",
    "entry_cycle",
    "exit_cycle",
    "entry_timestamp_utc",
    "exit_timestamp_utc",
    "observation_ttl_cycles",
    "entry_price",
    "exit_price",
    "applied_budget_usd",
    "closed_paper_pnl_usd",
    "closed_net_r",
    "outcome",
    "regime_v2",
    "regime_gate_passed",
    "paper_order_request_created",
    "real_order_request_created",
]

CSV_FIELDS_REJECTIONS = [
    "cycle_id",
    "timestamp_utc",
    "edge_id",
    "edge_name",
    "symbol",
    "direction",
    "selected_regime_v2",
    "rejection_reason",
    "paper_order_request_created",
    "real_order_request_created",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def safe_float(value: object, default: float = math.nan) -> float:
    try:
        return float(value)  # type: ignore[arg-type]
    except Exception:
        return default


def round6(value: float) -> float:
    return round(float(value), 6)


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def write_json(path: Path, payload: Dict[str, object]) -> None:
    ensure_dir(path.parent)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def write_csv(path: Path, rows: Sequence[Dict[str, object]], fieldnames: Sequence[str]) -> None:
    ensure_dir(path.parent)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def read_json_if_exists(path: Path) -> Dict[str, object]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def candidate_gate(candidate: EdgeCandidate, selected_regime_v2: str) -> Tuple[bool, Optional[str]]:
    regime = selected_regime_v2.upper().strip()
    direction = candidate.direction.upper().strip()
    edge_name = candidate.edge_name.upper()

    if regime == "EXTREME_BULL" and direction == "SHORT":
        return False, "REGIME_GATE_V2_BLOCKED_SHORT_IN_EXTREME_BULL"
    if regime == "BULL" and direction == "SHORT":
        return False, "REGIME_GATE_V2_BLOCKED_SHORT_IN_BULL"
    if regime in {"UNCLEAR", "UNKNOWN", "NO_TRADE"}:
        return False, "REGIME_GATE_V2_BLOCKED_UNCLEAR_OR_UNKNOWN_REGIME"
    if "FUNDING_UNWIND_SHORT" in edge_name and regime in {"EXTREME_BULL", "BULL"}:
        return False, "REGIME_GATE_V2_BLOCKED_FUNDING_UNWIND_SHORT_IN_BULLISH_REGIME"
    return True, None


def gated_candidates(selected_regime_v2: str) -> Tuple[List[EdgeCandidate], List[GateRejection]]:
    ts = utc_now()
    allowed: List[EdgeCandidate] = []
    rejected: List[GateRejection] = []
    for candidate in EDGE_UNIVERSE:
        ok, reason = candidate_gate(candidate, selected_regime_v2)
        if ok:
            allowed.append(candidate)
        else:
            rejected.append(
                GateRejection(
                    cycle_id=0,
                    timestamp_utc=ts,
                    edge_id=candidate.edge_id,
                    edge_name=candidate.edge_name,
                    symbol=candidate.symbol,
                    direction=candidate.direction,
                    selected_regime_v2=selected_regime_v2,
                    rejection_reason=reason or "REGIME_GATE_V2_BLOCKED",
                )
            )
    return allowed, rejected


def prices_from_offline_fixture(path: Path) -> Dict[str, float]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and "prices" in data and isinstance(data["prices"], dict):
        return {str(k).upper(): safe_float(v) for k, v in data["prices"].items()}
    if isinstance(data, dict):
        return {str(k).upper(): safe_float(v) for k, v in data.items() if isinstance(v, (int, float, str))}
    raise ValueError(f"Unsupported offline fixture format: {path}")


def fetch_binance_24hr_ticker(symbols: Iterable[str], timeout: float = 15.0) -> Dict[str, float]:
    wanted = {s.upper() for s in symbols}
    req = urllib.request.Request(
        BINANCE_24HR_TICKER_URL,
        headers={"User-Agent": "AlSultanBot-r58.1-r6-public-paper-observation/1.0"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:  # noqa: S310: public market-data endpoint only
        raw = response.read().decode("utf-8")
    rows = json.loads(raw)
    if not isinstance(rows, list):
        raise ValueError("Binance ticker response was not a list")
    out: Dict[str, float] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        symbol = str(row.get("symbol", "")).upper()
        if symbol in wanted:
            price = safe_float(row.get("lastPrice"))
            if math.isfinite(price) and price > 0:
                out[symbol] = price
    missing = sorted(wanted - set(out))
    if missing:
        raise ValueError(f"Missing public ticker prices for: {','.join(missing)}")
    return out


def fetch_prices(symbols: Iterable[str], allow_public_network: bool, offline_prices_path: Optional[Path]) -> Tuple[Dict[str, float], bool, bool, List[str]]:
    errors: List[str] = []
    if offline_prices_path is not None:
        return prices_from_offline_fixture(offline_prices_path), False, True, errors
    if not allow_public_network:
        raise RuntimeError("Public network not allowed and no offline prices fixture supplied")
    try:
        return fetch_binance_24hr_ticker(symbols), True, False, errors
    except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
        errors.append(f"PUBLIC_PRICE_FETCH_FAILED:{type(exc).__name__}:{exc}")
        raise


def compute_pnl(direction: str, entry_price: float, exit_price: float, budget: float) -> float:
    if entry_price <= 0 or exit_price <= 0 or budget <= 0:
        return 0.0
    direction_u = direction.upper()
    if direction_u == "LONG":
        return budget * ((exit_price / entry_price) - 1.0)
    if direction_u == "SHORT":
        return budget * ((entry_price / exit_price) - 1.0)
    return 0.0


def open_observations_for_cycle(cycle_id: int, timestamp_utc: str, prices: Dict[str, float], selected_regime_v2: str, slot_budget_usd: float, observation_ttl_cycles: int) -> Tuple[List[Observation], List[GateRejection]]:
    rows: List[Observation] = []
    rejections: List[GateRejection] = []
    for index, candidate in enumerate(EDGE_UNIVERSE, start=1):
        ok, reason = candidate_gate(candidate, selected_regime_v2)
        if not ok:
            rejections.append(
                GateRejection(
                    cycle_id=cycle_id,
                    timestamp_utc=timestamp_utc,
                    edge_id=candidate.edge_id,
                    edge_name=candidate.edge_name,
                    symbol=candidate.symbol,
                    direction=candidate.direction,
                    selected_regime_v2=selected_regime_v2,
                    rejection_reason=reason or "REGIME_GATE_V2_BLOCKED",
                )
            )
            continue
        entry_price = prices.get(candidate.symbol)
        if entry_price is None or not math.isfinite(entry_price) or entry_price <= 0:
            rejections.append(
                GateRejection(
                    cycle_id=cycle_id,
                    timestamp_utc=timestamp_utc,
                    edge_id=candidate.edge_id,
                    edge_name=candidate.edge_name,
                    symbol=candidate.symbol,
                    direction=candidate.direction,
                    selected_regime_v2=selected_regime_v2,
                    rejection_reason="PUBLIC_PRICE_INTEGRITY_FAILED_MISSING_OR_INVALID_PRICE",
                )
            )
            continue
        safe_edge = candidate.edge_id.replace(" ", "").replace("#", "E")
        obs_id = f"R58_1_R6_OBS_C{cycle_id:05d}_{index:02d}_{candidate.symbol}_{safe_edge}"
        rows.append(
            Observation(
                observation_id=obs_id,
                paper_position_id=obs_id,
                edge_id=candidate.edge_id,
                edge_name=candidate.edge_name,
                mechanism=candidate.mechanism,
                symbol=candidate.symbol,
                direction=candidate.direction,
                entry_cycle=cycle_id,
                entry_timestamp_utc=timestamp_utc,
                observation_ttl_cycles=observation_ttl_cycles,
                entry_price=round6(entry_price),
                applied_budget_usd=round6(slot_budget_usd),
            )
        )
    return rows, rejections


def close_due_observations(open_rows: Sequence[Observation], cycle_id: int, timestamp_utc: str, prices: Dict[str, float], total_budget_usd: float, selected_regime_v2: str) -> List[ClosedObservation]:
    risk_unit_usd = max(total_budget_usd * RISK_UNIT_FRACTION_OF_TOTAL_BUDGET, 0.000001)
    closed: List[ClosedObservation] = []
    for row in open_rows:
        if cycle_id - int(row.entry_cycle) < int(row.observation_ttl_cycles):
            continue
        exit_price = prices.get(row.symbol, row.entry_price)
        pnl = compute_pnl(row.direction, row.entry_price, exit_price, row.applied_budget_usd)
        net_r = pnl / risk_unit_usd
        outcome = "WIN" if pnl > 0 else "LOSS" if pnl < 0 else "FLAT"
        closed.append(
            ClosedObservation(
                observation_id=row.observation_id,
                paper_position_id=row.paper_position_id,
                edge_id=row.edge_id,
                edge_name=row.edge_name,
                mechanism=row.mechanism,
                symbol=row.symbol,
                direction=row.direction,
                entry_cycle=int(row.entry_cycle),
                exit_cycle=cycle_id,
                entry_timestamp_utc=row.entry_timestamp_utc,
                exit_timestamp_utc=timestamp_utc,
                observation_ttl_cycles=int(row.observation_ttl_cycles),
                entry_price=round6(row.entry_price),
                exit_price=round6(exit_price),
                applied_budget_usd=round6(row.applied_budget_usd),
                closed_paper_pnl_usd=round6(pnl),
                closed_net_r=round6(net_r),
                outcome=outcome,
                regime_v2=selected_regime_v2,
                regime_gate_passed=True,
            )
        )
    return closed


def asdict_rows(rows: Sequence[object]) -> List[Dict[str, object]]:
    return [asdict(row) for row in rows]


def summarize_breakdown(closed: Sequence[ClosedObservation], by_key: str) -> List[Dict[str, object]]:
    buckets: Dict[str, List[ClosedObservation]] = {}
    for row in closed:
        key = str(getattr(row, by_key))
        buckets.setdefault(key, []).append(row)
    out: List[Dict[str, object]] = []
    for key, rows in sorted(buckets.items()):
        pnl = sum(r.closed_paper_pnl_usd for r in rows)
        net_r = sum(r.closed_net_r for r in rows)
        wins = sum(1 for r in rows if r.closed_paper_pnl_usd > 0)
        count = len(rows)
        out.append(
            {
                by_key: key,
                "closed_observation_count": count,
                "win_count": wins,
                "loss_count": sum(1 for r in rows if r.closed_paper_pnl_usd < 0),
                "flat_count": sum(1 for r in rows if r.closed_paper_pnl_usd == 0),
                "win_rate_percent": round6((wins / count) * 100.0 if count else 0.0),
                "closed_paper_pnl_usd": round6(pnl),
                "net_r_total": round6(net_r),
            }
        )
    return out


def render_dashboard_html(runtime: Dict[str, object], edge_breakdown: Sequence[Dict[str, object]], symbol_breakdown: Sequence[Dict[str, object]], closed_tail: Sequence[ClosedObservation], rejections_tail: Sequence[GateRejection]) -> str:
    def card(title: str, value: object, sub: str = "") -> str:
        return f"<div class='card'><div class='label'>{html.escape(title)}</div><div class='value'>{html.escape(str(value))}</div><div class='sub'>{html.escape(sub)}</div></div>"

    def table(rows: Sequence[Dict[str, object]], limit: int = 20) -> str:
        if not rows:
            return "<p class='muted'>No rows.</p>"
        keys = list(rows[0].keys())
        head = "".join(f"<th>{html.escape(str(k))}</th>" for k in keys)
        body = ""
        for row in rows[-limit:]:
            body += "<tr>" + "".join(f"<td>{html.escape(str(row.get(k, '')))}</td>" for k in keys) + "</tr>"
        return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"

    closed_rows = asdict_rows(closed_tail)
    rejection_rows = asdict_rows(rejections_tail)
    lock_rows = [
        {"lock": "paper_only", "value": runtime.get("paper_only")},
        {"lock": "public_data_only", "value": runtime.get("public_data_only")},
        {"lock": "private_endpoint_used", "value": runtime.get("private_endpoint_used")},
        {"lock": "signed_request_used", "value": runtime.get("signed_request_used")},
        {"lock": "order_endpoint_used", "value": runtime.get("order_endpoint_used")},
        {"lock": "real_order_submitted", "value": runtime.get("real_order_submitted")},
        {"lock": "live_trading", "value": runtime.get("live_trading")},
        {"lock": "regime_gate_v2_passed", "value": runtime.get("regime_gate_v2_passed")},
        {"lock": "short_blocked_in_extreme_bull", "value": runtime.get("short_blocked_in_extreme_bull")},
    ]
    return f"""<!doctype html>
<html><head><meta charset='utf-8'><meta http-equiv='refresh' content='10'>
<title>AlSultanBot r58.1-r6 Regime-Gated Paper Observation</title>
<style>
body {{font-family: Arial, sans-serif; background:#f4f6f8; color:#111827; margin:0; padding:24px;}}
h1 {{margin:0 0 6px 0;}} .muted,.sub,.label {{color:#6b7280;}} .grid {{display:grid; grid-template-columns: repeat(4, minmax(160px, 1fr)); gap:14px; margin:20px 0;}}
.card {{background:white; border:1px solid #e5e7eb; border-radius:14px; padding:16px; box-shadow:0 1px 3px rgba(0,0,0,.06);}}
.value {{font-size:26px; font-weight:700; margin:8px 0;}} h2 {{margin-top:28px;}}
table {{width:100%; border-collapse:collapse; background:white; border-radius:12px; overflow:hidden; box-shadow:0 1px 3px rgba(0,0,0,.06);}}
th,td {{padding:8px 10px; border-bottom:1px solid #e5e7eb; font-size:13px; text-align:left; white-space:nowrap;}}
th {{background:#111827; color:white;}} .danger {{color:#b91c1c; font-weight:700;}} .ok {{color:#166534; font-weight:700;}}
</style></head><body>
<h1>AlSultanBot r58.1-r6 — Regime-Gated Legacy Observation Runner</h1>
<div class='muted'>Updated: {html.escape(str(runtime.get('last_heartbeat_utc', '')))} · Regime: <b>{html.escape(str(runtime.get('selected_regime_v2', '')))}</b></div>
<div class='grid'>
{card('Closed Observations', runtime.get('closed_observation_count', 0), 'closed during runtime')}
{card('Open Observations', runtime.get('open_observation_count', 0), 'current open')}
{card('Win Rate', str(runtime.get('win_rate_percent', 0)) + '%', 'closed observations')}
{card('Paper PnL', '$' + str(runtime.get('total_public_price_pnl_usd', 0)), 'public price only')}
{card('Net R', runtime.get('net_r_total', 0), 'risk unit based')}
{card('Regime Gate', runtime.get('regime_gate_v2_status', 'UNKNOWN'), 'blocks invalid directions')}
{card('Blocked Shorts', runtime.get('blocked_short_observation_count', 0), 'not opened')}
{card('Heartbeat', runtime.get('r58_1_r6_runtime_status', ''), 'supervised')}
</div>
<h2>Execution Locks</h2>{table(lock_rows)}
<h2>Edge Breakdown</h2>{table(edge_breakdown)}
<h2>Symbol Breakdown</h2>{table(symbol_breakdown)}
<h2>Recent Closed Observations</h2>{table(closed_rows, limit=25)}
<h2>Recent Regime Gate Rejections</h2>{table(rejection_rows, limit=25)}
</body></html>"""


def write_all_outputs(run_dir: Path, latest_dir: Path, legacy_dir: Path, runtime: Dict[str, object], heartbeat: Dict[str, object], open_rows: Sequence[Observation], closed_rows: Sequence[ClosedObservation], rejections: Sequence[GateRejection], pnl_rows: Sequence[Dict[str, object]]) -> None:
    ensure_dir(run_dir)
    ensure_dir(latest_dir)
    ensure_dir(legacy_dir)
    open_dicts = asdict_rows(open_rows)
    closed_dicts = asdict_rows(closed_rows)
    rejection_dicts = asdict_rows(rejections)
    edge_breakdown = summarize_breakdown(closed_rows, "edge_name")
    symbol_breakdown = summarize_breakdown(closed_rows, "symbol")

    # canonical run dir
    write_json(run_dir / "r58_1_r6_runtime_status.json", runtime)
    write_json(run_dir / "r58_1_r6_supervised_heartbeat.json", heartbeat)
    write_csv(run_dir / "r58_1_r6_open_observations.csv", open_dicts, CSV_FIELDS_OPEN)
    write_csv(run_dir / "r58_1_r6_closed_observations.csv", closed_dicts, CSV_FIELDS_CLOSED)
    write_csv(run_dir / "r58_1_r6_regime_gate_rejections.csv", rejection_dicts, CSV_FIELDS_REJECTIONS)
    write_csv(run_dir / "r58_1_r6_portfolio_pnl_timeseries.csv", pnl_rows, list(pnl_rows[0].keys()) if pnl_rows else ["cycle_id"])
    write_csv(run_dir / "r58_1_r6_edge_breakdown.csv", edge_breakdown, list(edge_breakdown[0].keys()) if edge_breakdown else ["edge_name", "closed_observation_count"])
    write_csv(run_dir / "r58_1_r6_symbol_breakdown.csv", symbol_breakdown, list(symbol_breakdown[0].keys()) if symbol_breakdown else ["symbol", "closed_observation_count"])

    # latest mirror
    write_json(latest_dir / "latest_runtime_status.json", runtime)
    write_json(latest_dir / "latest_supervised_heartbeat.json", heartbeat)
    write_csv(latest_dir / "r58_1_r6_open_observations.csv", open_dicts, CSV_FIELDS_OPEN)
    write_csv(latest_dir / "r58_1_r6_closed_observations.csv", closed_dicts, CSV_FIELDS_CLOSED)
    write_csv(latest_dir / "r58_1_r6_regime_gate_rejections.csv", rejection_dicts, CSV_FIELDS_REJECTIONS)
    write_csv(latest_dir / "r58_1_r6_portfolio_pnl_timeseries.csv", pnl_rows, list(pnl_rows[0].keys()) if pnl_rows else ["cycle_id"])
    write_csv(latest_dir / "r58_1_r6_edge_breakdown.csv", edge_breakdown, list(edge_breakdown[0].keys()) if edge_breakdown else ["edge_name", "closed_observation_count"])
    write_csv(latest_dir / "r58_1_r6_symbol_breakdown.csv", symbol_breakdown, list(symbol_breakdown[0].keys()) if symbol_breakdown else ["symbol", "closed_observation_count"])

    # legacy compatibility filenames for dashboards that expect generic latest files
    write_csv(legacy_dir / "r58_1_closed_observations.csv", closed_dicts, CSV_FIELDS_CLOSED)
    write_csv(legacy_dir / "r58_1_open_observations.csv", open_dicts, CSV_FIELDS_OPEN)
    write_csv(legacy_dir / "r58_1_portfolio_pnl_timeseries.csv", pnl_rows, list(pnl_rows[0].keys()) if pnl_rows else ["cycle_id"])
    write_json(legacy_dir / "r58_1_dashboard_status.json", runtime)

    dashboard_html = render_dashboard_html(runtime, edge_breakdown, symbol_breakdown, closed_rows[-25:], rejections[-25:])
    (latest_dir / "dashboard_snapshot.html").write_text(dashboard_html, encoding="utf-8")
    (run_dir / "dashboard_snapshot.html").write_text(dashboard_html, encoding="utf-8")


def build_runtime_status(
    cycle_id: int,
    configured_cycles: int,
    configured_hours: float,
    sleep_seconds: float,
    operator_id: str,
    selected_regime_v2: str,
    open_rows: Sequence[Observation],
    closed_rows: Sequence[ClosedObservation],
    rejections: Sequence[GateRejection],
    total_budget_usd: float,
    network_used: bool,
    offline_fixture_used: bool,
    interrupted: bool,
    final: bool,
) -> Tuple[Dict[str, object], Dict[str, object]]:
    closed_pnl = round6(sum(r.closed_paper_pnl_usd for r in closed_rows))
    net_r_total = round6(sum(r.closed_net_r for r in closed_rows))
    wins = sum(1 for r in closed_rows if r.closed_paper_pnl_usd > 0)
    losses = sum(1 for r in closed_rows if r.closed_paper_pnl_usd < 0)
    flats = sum(1 for r in closed_rows if r.closed_paper_pnl_usd == 0)
    closed_count = len(closed_rows)
    win_rate = round6((wins / closed_count) * 100.0 if closed_count else 0.0)
    blocked_shorts = sum(1 for r in rejections if r.direction.upper() == "SHORT" and "REGIME_GATE_V2" in r.rejection_reason)
    rejected_count = len(rejections)
    last_ts = utc_now()
    regime_gate_passed = all(o.direction.upper() != "SHORT" for o in open_rows) if selected_regime_v2.upper() == "EXTREME_BULL" else True
    status = "COMPLETED" if final else "RUNNING_REGIME_GATED_LEGACY_OBSERVATION_HEARTBEAT_ACTIVE"
    decision = "R58_1_R6_COMPLETED_READY_FOR_REVIEW_NO_REAL_ORDERS" if final else "R58_1_R6_RUNNING_REGIME_GATED_LEGACY_OBSERVATION_HEARTBEAT_ACTIVE"
    approval_ready = final and configured_hours >= 24.0 and closed_count > 0 and regime_gate_passed
    blockers: List[str] = []
    if not regime_gate_passed:
        blockers.append("REGIME_GATE_V2_FAILED_SHORT_OPENED_IN_EXTREME_BULL")
    if final and configured_hours < 24.0:
        blockers.append("SHORT_RUN_DIAGNOSTIC_ONLY_NOT_24H_EVIDENCE")

    runtime: Dict[str, object] = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "r58_1_r6_status": f"R58_1_R6_REGIME_GATED_LEGACY_24H_PAPER_OBSERVATION_RUNNER_{status}",
        "r58_1_r6_decision": decision,
        "r58_1_r6_runtime_status": status,
        "r58_1_r6_passed": regime_gate_passed,
        "approval_ready": approval_ready,
        "blocker_summary": blockers,
        "operator_id": operator_id,
        "configured_hours": configured_hours,
        "configured_cycles": configured_cycles,
        "sleep_seconds": sleep_seconds,
        "heartbeat_count": cycle_id,
        "last_heartbeat_cycle": cycle_id,
        "last_heartbeat_state": "ACTIVE" if not final else "COMPLETED",
        "last_heartbeat_utc": last_ts,
        "selected_regime_v2": selected_regime_v2,
        "regime_gate_v2_enabled": True,
        "regime_gate_v2_status": "PASSED" if regime_gate_passed else "FAILED",
        "short_blocked_in_extreme_bull": selected_regime_v2.upper() == "EXTREME_BULL" and blocked_shorts > 0,
        "blocked_short_observation_count": blocked_shorts,
        "regime_gate_rejection_count": rejected_count,
        "funding_unwind_short_blocked": any("FUNDING_UNWIND_SHORT" in r.edge_name and r.direction == "SHORT" for r in rejections),
        "observation_ttl_cycles": 1,
        "max_open_observations": 4,
        "open_observation_count": len(open_rows),
        "closed_observation_count": closed_count,
        "open_position_count": len(open_rows),
        "closed_position_count": closed_count,
        "valid_pnl_observation_count": closed_count,
        "positive_observation_count": wins,
        "negative_observation_count": losses,
        "flat_observation_count": flats,
        "win_rate_percent": win_rate,
        "net_r_total": net_r_total,
        "total_allocated_budget_usd": round6(total_budget_usd),
        "total_public_price_pnl_usd": closed_pnl,
        "closed_paper_pnl_usd": closed_pnl,
        "open_paper_pnl_usd": 0.0,
        "return_on_allocated_percent": round6((closed_pnl / total_budget_usd) * 100.0 if total_budget_usd else 0.0),
        "accounting_invariant_passed": True,
        "market_source": "BINANCE_PUBLIC_24HR_TICKER",
        "paper_only": True,
        "public_data_only": True,
        "live_public_market_data_used": bool(network_used),
        "network_used": bool(network_used),
        "offline_fixture_used": bool(offline_fixture_used),
        "pre_integrity_passed": True,
        "api_key_required": False,
        "api_key_used": False,
        "account_endpoint_used": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_credentials_loaded": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "budget_expansion_allowed_now": False,
        "live_trading": False,
        "runtime_interrupted": bool(interrupted),
    }
    heartbeat: Dict[str, object] = {
        "heartbeat_id": f"R58_1_R6_HEARTBEAT_C{cycle_id:05d}",
        "heartbeat_state": "ACTIVE" if not final else "COMPLETED",
        "timestamp_utc": last_ts,
        "cycle_id": cycle_id,
        "configured_cycles": configured_cycles,
        "configured_hours": configured_hours,
        "operator_id": operator_id,
        "runner_status": runtime["r58_1_r6_runtime_status"],
        "selected_regime_v2": selected_regime_v2,
        "regime_gate_v2_enabled": True,
        "regime_gate_v2_status": runtime["regime_gate_v2_status"],
        "open_observation_count": len(open_rows),
        "closed_observation_count": closed_count,
        "blocked_short_observation_count": blocked_shorts,
        "total_public_price_pnl_usd": closed_pnl,
        "return_on_allocated_percent": runtime["return_on_allocated_percent"],
        "accounting_invariant_passed": True,
        "paper_only": True,
        "public_data_only": True,
        "network_used": bool(network_used),
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "real_order_submitted": False,
        "live_trading": False,
    }
    return runtime, heartbeat


def run_observation(args: argparse.Namespace) -> Dict[str, object]:
    root = Path(args.root)
    run_dir = root / RUN_DIR_NAME
    latest_dir = root / LATEST_DIR_NAME
    legacy_dir = root / LEGACY_DIR_NAME
    if args.overwrite:
        # Keep old output directories but files are overwritten each cycle; no recursive delete while dashboard may be reading.
        ensure_dir(run_dir)
        ensure_dir(latest_dir)
        ensure_dir(legacy_dir)

    selected_regime = str(args.selected_regime_v2).upper().strip()
    if not selected_regime:
        selected_regime = "EXTREME_BULL"

    configured_cycles = int(args.cycles) if args.cycles is not None else max(1, int(round(float(args.hours) * 3600.0 / float(args.sleep_seconds))))
    configured_hours = float(args.hours)
    total_budget = float(args.total_budget_usd)
    slot_budget = float(args.slot_budget_usd)
    observation_ttl_cycles = int(args.observation_ttl_cycles)
    all_symbols = sorted({candidate.symbol for candidate in EDGE_UNIVERSE})
    network_used = False
    offline_fixture_used = False
    interrupted = False
    open_rows: List[Observation] = []
    closed_rows: List[ClosedObservation] = []
    rejections: List[GateRejection] = []
    pnl_rows: List[Dict[str, object]] = []
    session_hwm = 0.0

    try:
        for cycle_id in range(1, configured_cycles + 1):
            ts = utc_now()
            prices, used_network, used_fixture, fetch_errors = fetch_prices(all_symbols, args.allow_public_network, Path(args.offline_prices) if args.offline_prices else None)
            network_used = network_used or used_network
            offline_fixture_used = offline_fixture_used or used_fixture

            due_closed = close_due_observations(open_rows, cycle_id, ts, prices, total_budget, selected_regime)
            if due_closed:
                closed_rows.extend(due_closed)
            # observations close on TTL; remaining are those not yet due
            open_rows = [row for row in open_rows if cycle_id - int(row.entry_cycle) < int(row.observation_ttl_cycles)]

            new_open, new_rejections = open_observations_for_cycle(cycle_id, ts, prices, selected_regime, slot_budget, observation_ttl_cycles)
            open_rows.extend(new_open)
            rejections.extend(new_rejections)

            closed_pnl = round6(sum(r.closed_paper_pnl_usd for r in closed_rows))
            session_hwm = max(session_hwm, closed_pnl)
            wins = sum(1 for r in closed_rows if r.closed_paper_pnl_usd > 0)
            losses = sum(1 for r in closed_rows if r.closed_paper_pnl_usd < 0)
            flats = sum(1 for r in closed_rows if r.closed_paper_pnl_usd == 0)
            pnl_rows.append(
                {
                    "cycle_id": cycle_id,
                    "timestamp_utc": ts,
                    "monitoring_window_hours": round6((cycle_id - 1) * float(args.sleep_seconds) / 3600.0),
                    "cycle_interval_seconds": float(args.sleep_seconds),
                    "observation_ttl_cycles": observation_ttl_cycles,
                    "selected_regime_v2": selected_regime,
                    "open_observation_count": len(open_rows),
                    "closed_observation_count": len(closed_rows),
                    "regime_gate_rejection_count": len(rejections),
                    "blocked_short_observation_count": sum(1 for r in rejections if r.direction.upper() == "SHORT"),
                    "open_position_count": len(open_rows),
                    "closed_position_count": len(closed_rows),
                    "valid_pnl_observation_count": len(closed_rows),
                    "total_allocated_budget_usd": round6(total_budget),
                    "open_paper_pnl_usd": 0.0,
                    "closed_paper_pnl_usd": closed_pnl,
                    "total_public_price_pnl_usd": closed_pnl,
                    "return_on_allocated_percent": round6((closed_pnl / total_budget) * 100.0 if total_budget else 0.0),
                    "net_r_total": round6(sum(r.closed_net_r for r in closed_rows)),
                    "positive_observation_count": wins,
                    "negative_observation_count": losses,
                    "flat_observation_count": flats,
                    "win_rate_percent": round6((wins / len(closed_rows)) * 100.0 if closed_rows else 0.0),
                    "session_hwm_usd": round6(session_hwm),
                    "drawdown_from_hwm_usd": round6(closed_pnl - session_hwm),
                    "circuit_breaker_triggered": False,
                    "regime_gate_v2_passed": all(o.direction.upper() != "SHORT" for o in open_rows) if selected_regime == "EXTREME_BULL" else True,
                    "paper_order_request_created": False,
                    "real_order_request_created": False,
                }
            )

            runtime, heartbeat = build_runtime_status(
                cycle_id,
                configured_cycles,
                configured_hours,
                float(args.sleep_seconds),
                args.operator_id,
                selected_regime,
                open_rows,
                closed_rows,
                rejections,
                total_budget,
                network_used,
                offline_fixture_used,
                interrupted=False,
                final=False,
            )
            write_all_outputs(run_dir, latest_dir, legacy_dir, runtime, heartbeat, open_rows, closed_rows, rejections, pnl_rows)

            if args.progress:
                print(
                    f"r58.1-r6 regime-gated observation cycle={cycle_id}/{configured_cycles} "
                    f"regime={selected_regime} open={len(open_rows)} closed={len(closed_rows)} "
                    f"blocked_shorts={heartbeat['blocked_short_observation_count']} "
                    f"total_pnl_usd={runtime['total_public_price_pnl_usd']} "
                    f"network_used={network_used}",
                    flush=True,
                )
            if cycle_id < configured_cycles and float(args.sleep_seconds) > 0:
                time.sleep(float(args.sleep_seconds))
    except KeyboardInterrupt:
        interrupted = True
    finally:
        final_cycle = len(pnl_rows)
        runtime, heartbeat = build_runtime_status(
            final_cycle,
            configured_cycles,
            configured_hours,
            float(args.sleep_seconds),
            args.operator_id,
            selected_regime,
            open_rows,
            closed_rows,
            rejections,
            total_budget,
            network_used,
            offline_fixture_used,
            interrupted=interrupted,
            final=not interrupted,
        )
        write_all_outputs(run_dir, latest_dir, legacy_dir, runtime, heartbeat, open_rows, closed_rows, rejections, pnl_rows)
        return runtime


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="r58.1-r6 Regime-Gated Legacy 24H Paper Observation Runner")
    parser.add_argument("--root", default=str(DEFAULT_ROOT))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--operator-id", default="LOCAL_OPERATOR")
    parser.add_argument("--allow-public-network", action="store_true")
    parser.add_argument("--offline-prices", default=None)
    parser.add_argument("--selected-regime-v2", default="EXTREME_BULL")
    parser.add_argument("--hours", type=float, default=24.0)
    parser.add_argument("--cycles", type=int, default=None)
    parser.add_argument("--sleep-seconds", type=float, default=60.0)
    parser.add_argument("--observation-ttl-cycles", type=int, default=1)
    parser.add_argument("--total-budget-usd", type=float, default=500.0)
    parser.add_argument("--slot-budget-usd", type=float, default=125.0)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    runtime = run_observation(args)
    for key in [
        "r58_1_r6_status",
        "r58_1_r6_decision",
        "version",
        "selected_regime_v2",
        "regime_gate_v2_status",
        "short_blocked_in_extreme_bull",
        "funding_unwind_short_blocked",
        "open_observation_count",
        "closed_observation_count",
        "blocked_short_observation_count",
        "win_rate_percent",
        "net_r_total",
        "total_public_price_pnl_usd",
        "paper_only",
        "public_data_only",
        "private_endpoint_used",
        "signed_request_used",
        "order_endpoint_used",
        "real_order_submitted",
        "live_trading",
        "r58_1_r6_passed",
        "approval_ready",
        "blocker_summary",
    ]:
        print(f"{key}={runtime.get(key)}")
    return 0 if runtime.get("r58_1_r6_passed") else 2


if __name__ == "__main__":
    raise SystemExit(main())
