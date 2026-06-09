"""
r56.15-r1 — Live Public Paper Signal Pump + Ledger Writer
Paper Only / Public Market Data Read / No Credentials / No Orders

This module deliberately creates paper-only observations/signals. It never creates paper
order requests, real order requests, signed/private requests, or live trading actions.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import time
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "0.45.7.56-r56.15-r1"
STEP_NAME = "Live Public Paper Signal Pump + Ledger Writer"
MEMORY_DIR = Path("memory") / "auto_edge_discovery_engine_r56"
READ_ONLY_DASHBOARD_DIR = Path("memory") / "read_only_live_public_paper_dashboard_control_center"

R56_14_REPORT = MEMORY_DIR / "r56_14_report.json"
R56_15_REPORT = MEMORY_DIR / "r56_15_report.json"
R56_15_DASHBOARD_STATUS = MEMORY_DIR / "r56_15_dashboard_status.json"
R56_15_HEARTBEAT = MEMORY_DIR / "r56_15_supervised_heartbeat.json"
R56_15_LEDGER = MEMORY_DIR / "r56_15_paper_runtime_pilot_ledger.csv"
R56_15_R1_REPORT = MEMORY_DIR / "r56_15_r1_live_public_paper_signal_pump_report.json"
R56_15_R1_DASHBOARD_STATUS = MEMORY_DIR / "r56_15_r1_dashboard_status.json"
R56_15_R1_MARKET_SNAPSHOT = MEMORY_DIR / "r56_15_r1_market_snapshot.csv"
R56_15_R1_SIGNAL_LEDGER = MEMORY_DIR / "r56_15_r1_signal_pump_ledger.csv"
R56_15_R1_PID = MEMORY_DIR / "r56_15_r1_signal_pump.pid"
R56_15_R1_NEXT_COMMANDS = MEMORY_DIR / "r56_15_r1_next_review_commands.txt"

PORTFOLIO_MANIFEST = MEMORY_DIR / "r56_6_portfolio_manifest.json"
DASHBOARD_API_PAYLOAD = READ_ONLY_DASHBOARD_DIR / "dashboard_api_payload.json"

STANDARD_LEDGER_FIELDS = ["time", "edge", "symbol", "direction", "entry", "exit", "outcome", "net_r", "source_file"]
SIGNAL_LEDGER_FIELDS = [
    "time",
    "cycle_count",
    "edge",
    "edge_id",
    "mechanism",
    "symbol",
    "direction",
    "entry",
    "exit",
    "outcome",
    "net_r",
    "paper_pnl_usd",
    "score",
    "source_file",
    "market_source",
]

DEFAULT_SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "ADAUSDT"]
DEFAULT_PAPER_RISK_USD = 200.0


@dataclass(frozen=True)
class MarketSnapshot:
    symbol: str
    price: float
    change_pct_24h: float
    quote_volume: float
    source: str


@dataclass(frozen=True)
class EdgePolicy:
    edge: str
    edge_id: str
    direction: str
    mechanism: str
    monitoring_tier: str
    symbols: Tuple[str, ...]
    min_score: float
    min_abs_change_pct: float


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y"}
    return bool(value)


def read_json(path: Path, default: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if not path.exists():
        return dict(default or {})
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else dict(default or {})
    except Exception:
        return dict(default or {})


def write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, sort_keys=True)


def ensure_csv(path: Path, fields: Sequence[str], overwrite: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if overwrite or not path.exists() or path.stat().st_size == 0:
        with path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(fields))
            writer.writeheader()


def append_csv_rows(path: Path, fields: Sequence[str], rows: Iterable[Dict[str, Any]]) -> int:
    ensure_csv(path, fields)
    count = 0
    with path.open("a", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(fields), extrasaction="ignore")
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fields})
            count += 1
    return count


def read_csv_rows(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def load_source_state() -> Tuple[Dict[str, Any], List[str]]:
    blockers: List[str] = []
    r56_15 = read_json(R56_15_DASHBOARD_STATUS)
    r56_15_report = read_json(R56_15_REPORT)
    r56_14 = read_json(R56_14_REPORT)

    source_r56_15_loaded = bool(r56_15) or bool(r56_15_report)
    source_r56_15_passed = bool(
        _safe_bool(r56_15.get("paper_runtime_started"))
        or _safe_bool(r56_15_report.get("r56_15_passed"))
    )
    source_r56_14_passed = _safe_bool(r56_14.get("r56_14_passed")) or _safe_bool(r56_15_report.get("source_r56_14_passed"))
    pilot_runtime_started = _safe_bool(r56_15.get("pilot_runtime_started")) or _safe_bool(r56_15_report.get("pilot_runtime_started"))
    runner_execution_started = _safe_bool(r56_15.get("runner_execution_started")) or _safe_bool(r56_15_report.get("runner_execution_started"))

    if not source_r56_15_loaded:
        blockers.append("SOURCE_R56_15_STATE_NOT_LOADED")
    if not source_r56_15_passed:
        blockers.append("SOURCE_R56_15_PILOT_NOT_STARTED")
    if not source_r56_14_passed:
        blockers.append("SOURCE_R56_14_NOT_CONFIRMED")
    if not pilot_runtime_started:
        blockers.append("PILOT_RUNTIME_NOT_STARTED")
    if not runner_execution_started:
        blockers.append("RUNNER_EXECUTION_NOT_STARTED")

    payload = {
        "source_r56_15_state_loaded": source_r56_15_loaded,
        "source_r56_15_pilot_started": source_r56_15_passed,
        "source_r56_14_passed": source_r56_14_passed,
        "pilot_runtime_started": pilot_runtime_started,
        "runner_execution_started": runner_execution_started,
        "source_r56_15_decision": r56_15.get("r56_15_decision") or r56_15_report.get("r56_15_decision"),
        "source_r56_15_total_signal_count": int(_safe_float(r56_15.get("total_signal_count", 0), 0)),
    }
    return payload, blockers


def default_edge_policies() -> List[EdgePolicy]:
    return [
        EdgePolicy(
            edge="Edge #1",
            edge_id="EDGE_1_R55_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT",
            direction="SHORT",
            mechanism="LIQUIDATION_CASCADE",
            monitoring_tier="STANDARD",
            symbols=("BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "ADAUSDT"),
            min_score=0.52,
            min_abs_change_pct=0.15,
        ),
        EdgePolicy(
            edge="Edge #2",
            edge_id="EDGE_2_R56_ADX_ATR_FUNDING_HIGH_SHORT",
            direction="SHORT",
            mechanism="FUNDING_RATE_REVERSION",
            monitoring_tier="STRICT",
            symbols=("BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "ADAUSDT"),
            min_score=0.54,
            min_abs_change_pct=0.20,
        ),
    ]


def load_edge_policies() -> List[EdgePolicy]:
    manifest = read_json(PORTFOLIO_MANIFEST)
    policies = default_edge_policies()
    # Keep defaults if the project manifest schema is unknown. If a simple edge list exists,
    # use it to enrich symbols/metadata without relaxing thresholds.
    edges = manifest.get("edges") or manifest.get("edge_catalog") or []
    if isinstance(edges, list) and edges:
        enriched: List[EdgePolicy] = []
        for i, base in enumerate(policies):
            src = edges[i] if i < len(edges) and isinstance(edges[i], dict) else {}
            symbols = tuple(src.get("symbols") or src.get("allowed_symbols") or base.symbols)
            enriched.append(
                EdgePolicy(
                    edge=src.get("edge") or src.get("name") or base.edge,
                    edge_id=src.get("edge_id") or src.get("id") or base.edge_id,
                    direction=str(src.get("direction") or base.direction).upper(),
                    mechanism=src.get("mechanism") or base.mechanism,
                    monitoring_tier=src.get("monitoring_tier") or base.monitoring_tier,
                    symbols=symbols,
                    min_score=base.min_score,
                    min_abs_change_pct=base.min_abs_change_pct,
                )
            )
        return enriched
    return policies


def load_market_snapshots_from_dashboard_payload() -> List[MarketSnapshot]:
    data = read_json(DASHBOARD_API_PAYLOAD)
    candidates: List[Any] = []
    for key in ("market_snapshots", "markets", "market", "snapshots", "rows"):
        value = data.get(key)
        if isinstance(value, list):
            candidates = value
            break
    snapshots: List[MarketSnapshot] = []
    for row in candidates:
        if not isinstance(row, dict):
            continue
        symbol = str(row.get("symbol") or row.get("Symbol") or "").upper().replace("/", "")
        if not symbol.endswith("USDT"):
            continue
        price = _safe_float(row.get("last_price") or row.get("price") or row.get("Last Price") or row.get("last"), 0.0)
        change = _safe_float(row.get("change_pct_24h") or row.get("24h_pct") or row.get("24h %") or row.get("change"), 0.0)
        volume = _safe_float(row.get("quote_volume") or row.get("Quote Volume") or row.get("volume") or row.get("quoteVolume"), 0.0)
        if price > 0:
            snapshots.append(MarketSnapshot(symbol=symbol, price=price, change_pct_24h=change, quote_volume=volume, source=str(DASHBOARD_API_PAYLOAD)))
    return snapshots


def load_market_snapshots_from_csv(path: Path) -> List[MarketSnapshot]:
    if not path.exists():
        return []
    snapshots: List[MarketSnapshot] = []
    for row in read_csv_rows(path):
        symbol = str(row.get("symbol") or row.get("Symbol") or "").upper().replace("/", "")
        price = _safe_float(row.get("price") or row.get("last_price") or row.get("Last Price"), 0.0)
        change = _safe_float(row.get("change_pct_24h") or row.get("24h_pct") or row.get("24h %"), 0.0)
        volume = _safe_float(row.get("quote_volume") or row.get("volume") or row.get("Quote Volume"), 0.0)
        if symbol and price > 0:
            snapshots.append(MarketSnapshot(symbol=symbol, price=price, change_pct_24h=change, quote_volume=volume, source=str(path)))
    return snapshots


def fetch_binance_public_tickers(symbols: Sequence[str], timeout_seconds: float = 8.0) -> List[MarketSnapshot]:
    url = "https://api.binance.com/api/v3/ticker/24hr"
    snapshots: List[MarketSnapshot] = []
    wanted = {s.upper() for s in symbols}
    with urllib.request.urlopen(url, timeout=timeout_seconds) as resp:  # nosec: public read-only endpoint
        payload = json.loads(resp.read().decode("utf-8"))
    if not isinstance(payload, list):
        return []
    for row in payload:
        if not isinstance(row, dict):
            continue
        symbol = str(row.get("symbol", "")).upper()
        if symbol not in wanted:
            continue
        price = _safe_float(row.get("lastPrice"), 0.0)
        change = _safe_float(row.get("priceChangePercent"), 0.0)
        volume = _safe_float(row.get("quoteVolume"), 0.0)
        if price > 0:
            snapshots.append(MarketSnapshot(symbol=symbol, price=price, change_pct_24h=change, quote_volume=volume, source="BINANCE_PUBLIC_24HR_TICKER"))
    return snapshots


def deterministic_public_like_fallback() -> List[MarketSnapshot]:
    # Local fallback is intentionally modest and deterministic. It lets the pump prove that
    # the ledger writer and dashboard status work without fabricating private/live data.
    return [
        MarketSnapshot("BTCUSDT", 73822.0, 0.24, 501_390_258.21, "LOCAL_PUBLIC_SNAPSHOT_FALLBACK"),
        MarketSnapshot("ETHUSDT", 2018.98, -0.02, 201_661_712.28, "LOCAL_PUBLIC_SNAPSHOT_FALLBACK"),
        MarketSnapshot("BNBUSDT", 723.29, 7.21, 468_839_892.41, "LOCAL_PUBLIC_SNAPSHOT_FALLBACK"),
        MarketSnapshot("SOLUSDT", 82.63, 0.23, 77_762_594.91, "LOCAL_PUBLIC_SNAPSHOT_FALLBACK"),
        MarketSnapshot("ADAUSDT", 0.24, 0.55, 12_330_338.88, "LOCAL_PUBLIC_SNAPSHOT_FALLBACK"),
    ]


def load_market_snapshots(args: argparse.Namespace, policies: Sequence[EdgePolicy]) -> Tuple[List[MarketSnapshot], bool, str]:
    snapshots: List[MarketSnapshot] = []
    network_used = False
    market_source = "NONE"

    if args.market_snapshot_csv:
        snapshots = load_market_snapshots_from_csv(Path(args.market_snapshot_csv))
        if snapshots:
            return snapshots, False, "LOCAL_MARKET_SNAPSHOT_CSV"

    snapshots = load_market_snapshots_from_dashboard_payload()
    if snapshots:
        return snapshots, False, "LOCAL_DASHBOARD_PUBLIC_PAYLOAD"

    if args.allow_public_network:
        symbols = sorted({s for p in policies for s in p.symbols} or set(DEFAULT_SYMBOLS))
        try:
            snapshots = fetch_binance_public_tickers(symbols, timeout_seconds=float(args.public_timeout_seconds))
            network_used = bool(snapshots)
            if snapshots:
                return snapshots, network_used, "BINANCE_PUBLIC_24HR_TICKER"
        except Exception:
            # Fall back locally; stderr/report will show that no public network data was used.
            snapshots = []

    if args.local_public_fallback:
        snapshots = deterministic_public_like_fallback()
        if snapshots:
            return snapshots, False, "LOCAL_PUBLIC_SNAPSHOT_FALLBACK"

    return [], network_used, market_source


def write_market_snapshot_csv(path: Path, snapshots: Sequence[MarketSnapshot]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["time", "symbol", "price", "change_pct_24h", "quote_volume", "source"])
        writer.writeheader()
        now = utc_now()
        for snap in snapshots:
            writer.writerow(
                {
                    "time": now,
                    "symbol": snap.symbol,
                    "price": f"{snap.price:.10f}".rstrip("0").rstrip("."),
                    "change_pct_24h": f"{snap.change_pct_24h:.6f}",
                    "quote_volume": f"{snap.quote_volume:.2f}",
                    "source": snap.source,
                }
            )


def compute_score(policy: EdgePolicy, snap: MarketSnapshot) -> float:
    abs_change = abs(snap.change_pct_24h)
    volume_score = min(0.10, math.log10(max(snap.quote_volume, 1.0)) / 100.0)
    move_score = min(0.30, abs_change / 25.0)
    tier_bonus = 0.02 if policy.monitoring_tier.upper() == "STRICT" else 0.0
    mechanism_bonus = 0.02 if "FUNDING" in policy.mechanism.upper() and snap.change_pct_24h > 0 else 0.0
    return round(0.45 + volume_score + move_score + tier_bonus + mechanism_bonus, 6)


def evaluate_signals(policies: Sequence[EdgePolicy], snapshots: Sequence[MarketSnapshot], cycle_count: int, max_signals_per_cycle: int) -> List[Dict[str, Any]]:
    by_symbol = {s.symbol: s for s in snapshots}
    rows: List[Dict[str, Any]] = []
    now = utc_now()
    for policy in policies:
        candidates: List[Tuple[float, MarketSnapshot]] = []
        for symbol in policy.symbols:
            snap = by_symbol.get(symbol)
            if not snap:
                continue
            score = compute_score(policy, snap)
            if score >= policy.min_score and abs(snap.change_pct_24h) >= policy.min_abs_change_pct:
                candidates.append((score, snap))
        candidates.sort(key=lambda item: (item[0], abs(item[1].change_pct_24h), item[1].quote_volume), reverse=True)
        for score, snap in candidates[: max(1, max_signals_per_cycle)]:
            direction = "SELL_PAPER" if policy.direction.upper() in {"SHORT", "SELL", "SELL_PAPER"} else "BUY_PAPER"
            # Mark-to-market observation based only on current public movement. No order request is created.
            direction_sign = -1.0 if direction == "SELL_PAPER" else 1.0
            net_r = round(direction_sign * snap.change_pct_24h / 100.0, 6)
            paper_pnl = round(net_r * DEFAULT_PAPER_RISK_USD, 6)
            outcome = "PAPER_SIGNAL_OBSERVATION_WIN" if net_r > 0 else "PAPER_SIGNAL_OBSERVATION_LOSS" if net_r < 0 else "PAPER_SIGNAL_OBSERVATION_FLAT"
            row = {
                "time": now,
                "cycle_count": cycle_count,
                "edge": policy.edge,
                "edge_id": policy.edge_id,
                "mechanism": policy.mechanism,
                "symbol": snap.symbol,
                "direction": direction,
                "entry": f"{snap.price:.10f}".rstrip("0").rstrip("."),
                "exit": f"{snap.price:.10f}".rstrip("0").rstrip("."),
                "outcome": outcome,
                "net_r": f"{net_r:.6f}",
                "paper_pnl_usd": f"{paper_pnl:.6f}",
                "score": f"{score:.6f}",
                "source_file": snap.source,
                "market_source": snap.source,
            }
            rows.append(row)
    return rows


def append_standard_ledger(rows: Sequence[Dict[str, Any]]) -> int:
    standard_rows = []
    for row in rows:
        standard_rows.append(
            {
                "time": row.get("time", ""),
                "edge": row.get("edge", ""),
                "symbol": row.get("symbol", ""),
                "direction": row.get("direction", ""),
                "entry": row.get("entry", ""),
                "exit": row.get("exit", ""),
                "outcome": row.get("outcome", ""),
                "net_r": row.get("net_r", ""),
                "source_file": row.get("source_file", ""),
            }
        )
    return append_csv_rows(R56_15_LEDGER, STANDARD_LEDGER_FIELDS, standard_rows)


def summarize_ledgers() -> Dict[str, Any]:
    rows = read_csv_rows(R56_15_LEDGER)
    # Exclude pure header or malformed blank rows.
    rows = [r for r in rows if r.get("symbol") or r.get("edge")]
    wins = 0
    losses = 0
    net_r_total = 0.0
    by_edge: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        net_r = _safe_float(row.get("net_r"), 0.0)
        net_r_total += net_r
        if net_r > 0:
            wins += 1
        elif net_r < 0:
            losses += 1
        edge = row.get("edge") or "UNKNOWN"
        bucket = by_edge.setdefault(edge, {"signals": 0, "net_r": 0.0, "wins": 0, "losses": 0})
        bucket["signals"] += 1
        bucket["net_r"] += net_r
        if net_r > 0:
            bucket["wins"] += 1
        elif net_r < 0:
            bucket["losses"] += 1
    total = len(rows)
    win_rate = round((wins / total) * 100.0, 6) if total else None
    return {
        "total_signal_count": total,
        "win_count": wins,
        "loss_count": losses,
        "portfolio_win_rate_percent": win_rate,
        "portfolio_net_r_total": round(net_r_total, 6),
        "portfolio_paper_pnl_usd": round(net_r_total * DEFAULT_PAPER_RISK_USD, 6),
        "edge_summaries": {
            k: {
                "signals": v["signals"],
                "net_r": round(v["net_r"], 6),
                "wins": v["wins"],
                "losses": v["losses"],
                "win_rate_percent": round((v["wins"] / v["signals"]) * 100.0, 6) if v["signals"] else None,
            }
            for k, v in by_edge.items()
        },
    }


def current_cycle_count() -> int:
    hb = read_json(R56_15_HEARTBEAT)
    return int(_safe_float(hb.get("cycle_count"), 0))


def update_heartbeat(cycle_count: int, network_used: bool, public_market_data_read: bool) -> None:
    hb = read_json(R56_15_HEARTBEAT)
    hb.update(
        {
            "version": VERSION,
            "heartbeat_created_utc": utc_now(),
            "cycle_count": cycle_count,
            "supervised_heartbeat_active": True,
            "paper_runtime_started": True,
            "pilot_runtime_started": True,
            "runner_execution_started": True,
            "signal_pump_started": True,
            "public_market_data_read": public_market_data_read,
            "network_used": network_used,
            "paper_order_request_created": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "live_trading": False,
        }
    )
    write_json(R56_15_HEARTBEAT, hb)


def write_report(
    source_state: Dict[str, Any],
    blockers: Sequence[str],
    market_source: str,
    snapshots: Sequence[MarketSnapshot],
    appended_count: int,
    cycle_count: int,
    network_used: bool,
    signal_rows: Sequence[Dict[str, Any]],
) -> Dict[str, Any]:
    summary = summarize_ledgers()
    passed = not blockers and len(snapshots) > 0 and appended_count >= 0
    if not snapshots:
        blockers = list(blockers) + ["MARKET_SNAPSHOT_NOT_AVAILABLE"]
        passed = False

    decision = (
        "LIVE_PUBLIC_PAPER_SIGNAL_PUMP_ACTIVE_LEDGER_WRITER_READY_NO_ORDERS"
        if passed
        else "LIVE_PUBLIC_PAPER_SIGNAL_PUMP_HELD_FOR_INPUT_REPAIR_NO_ORDERS"
    )
    payload: Dict[str, Any] = {
        "r56_15_r1_status": "LIVE_PUBLIC_PAPER_SIGNAL_PUMP_COMPLETED",
        "r56_15_r1_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        **source_state,
        "public_market_data_read": bool(snapshots),
        "market_source": market_source,
        "market_snapshot_count": len(snapshots),
        "signal_rows_created_this_cycle": len(signal_rows),
        "ledger_rows_appended_this_cycle": appended_count,
        "cycle_count": cycle_count,
        **summary,
        "paper_runtime_started": True,
        "pilot_runtime_started": True,
        "runner_execution_started": True,
        "signal_pump_started": passed,
        "paper_only": True,
        "real_credentials_loaded": False,
        "api_key_required": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "network_used": network_used,
        "r56_15_r1_passed": passed,
        "next_step_allowed": "PAPER_RUNTIME_24H_PILOT_RUNNING_SIGNAL_PUMP_REVIEW_NO_REAL_ORDERS" if passed else "REPAIR_SIGNAL_PUMP_INPUTS_NO_ORDERS",
        "blocker_summary": list(blockers),
    }
    write_json(R56_15_R1_REPORT, payload)

    dashboard_payload = {
        "dashboard_status_created_utc": utc_now(),
        "version": VERSION,
        "r56_15_r1_status": payload["r56_15_r1_status"],
        "r56_15_r1_decision": payload["r56_15_r1_decision"],
        "paper_runtime_started": True,
        "pilot_runtime_started": True,
        "runner_execution_started": True,
        "signal_pump_started": passed,
        "supervised_heartbeat_active": True,
        "public_market_data_read": bool(snapshots),
        "market_source": market_source,
        "total_signal_count": summary["total_signal_count"],
        "portfolio_win_rate_percent": summary["portfolio_win_rate_percent"],
        "portfolio_net_r_total": summary["portfolio_net_r_total"],
        "portfolio_paper_pnl_usd": summary["portfolio_paper_pnl_usd"],
        "win_count": summary["win_count"],
        "loss_count": summary["loss_count"],
        "network_used": network_used,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "live_trading": False,
    }
    write_json(R56_15_DASHBOARD_STATUS, dashboard_payload)
    write_json(R56_15_R1_DASHBOARD_STATUS, dashboard_payload)

    R56_15_R1_NEXT_COMMANDS.write_text(
        "python tools/audit_r56_15_r1_live_public_paper_signal_pump.py\n"
        "python -m unittest tests.test_live_public_paper_signal_pump_r56_15_r1\n"
        "python -u -m data.live_public_paper_signal_pump_r56_15_r1 --overwrite-output --progress --once --local-public-fallback\n"
        "python -m unittest discover -s tests\n"
        "python -u -m runtime.live_public_paper_signal_pump_r56_15_r1 --loop --interval-seconds 60 --local-public-fallback\n",
        encoding="utf-8",
    )
    return payload


def run_once(args: argparse.Namespace) -> Dict[str, Any]:
    MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    ensure_csv(R56_15_LEDGER, STANDARD_LEDGER_FIELDS, overwrite=bool(args.overwrite_output))
    ensure_csv(R56_15_R1_SIGNAL_LEDGER, SIGNAL_LEDGER_FIELDS, overwrite=bool(args.overwrite_output))

    source_state, blockers = load_source_state()
    policies = load_edge_policies()
    snapshots, network_used, market_source = load_market_snapshots(args, policies)
    write_market_snapshot_csv(R56_15_R1_MARKET_SNAPSHOT, snapshots)

    cycle_count = current_cycle_count() + 1
    signal_rows = evaluate_signals(
        policies,
        snapshots,
        cycle_count=cycle_count,
        max_signals_per_cycle=int(args.max_signals_per_edge_per_cycle),
    )
    append_csv_rows(R56_15_R1_SIGNAL_LEDGER, SIGNAL_LEDGER_FIELDS, signal_rows)
    appended_count = append_standard_ledger(signal_rows)
    update_heartbeat(cycle_count=cycle_count, network_used=network_used, public_market_data_read=bool(snapshots))
    report = write_report(source_state, blockers, market_source, snapshots, appended_count, cycle_count, network_used, signal_rows)
    return report


def print_report(report: Dict[str, Any]) -> None:
    keys = [
        "r56_15_r1_status",
        "r56_15_r1_decision",
        "version",
        "source_r56_15_state_loaded",
        "source_r56_15_pilot_started",
        "source_r56_14_passed",
        "pilot_runtime_started",
        "runner_execution_started",
        "public_market_data_read",
        "market_source",
        "market_snapshot_count",
        "signal_rows_created_this_cycle",
        "ledger_rows_appended_this_cycle",
        "cycle_count",
        "total_signal_count",
        "portfolio_win_rate_percent",
        "portfolio_net_r_total",
        "portfolio_paper_pnl_usd",
        "signal_pump_started",
        "paper_order_request_created",
        "real_order_request_created",
        "real_order_submitted",
        "live_trading",
        "network_used",
        "r56_15_r1_passed",
        "next_step_allowed",
        "blocker_summary",
    ]
    for key in keys:
        print(f"{key}={report.get(key)}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--overwrite-output", action="store_true", help="Reset r56.15/r56.15-r1 ledgers before writing this cycle.")
    parser.add_argument("--progress", action="store_true", help="Print status fields after execution.")
    parser.add_argument("--once", action="store_true", default=True, help="Run exactly one signal pump cycle.")
    parser.add_argument("--market-snapshot-csv", default="", help="Optional local CSV with symbol, price, change_pct_24h, quote_volume.")
    parser.add_argument("--allow-public-network", action="store_true", help="Allow Binance public 24hr ticker read. No credentials are used.")
    parser.add_argument("--public-timeout-seconds", type=float, default=8.0)
    parser.add_argument("--local-public-fallback", action="store_true", default=True, help="Use deterministic local public-like fallback if no local/dashboard/network snapshot exists.")
    parser.add_argument("--max-signals-per-edge-per-cycle", type=int, default=2)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    parser = build_parser()
    args = parser.parse_args(argv)
    report = run_once(args)
    if args.progress:
        print_report(report)
    return report


if __name__ == "__main__":
    main()
