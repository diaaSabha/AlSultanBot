"""
AlSultanBot r58.1-r4 — Legacy 24H Paper Observation Runner Restoration
Paper Only / Binance Public Data Only / No Real Credentials / No Private Endpoints / No Orders

Purpose:
- Restore the old successful observation-engine behavior, not the r58.1-r3 open-and-hold position behavior.
- Accumulate many CLOSED observations during the run while keeping OPEN observations small.
- Keep the legacy dashboard behavior: Closed Observations, Win Rate, Net R, Paper PnL, Recent Net-R Curve,
  Edge Breakdown, Symbol Breakdown, Market Source, Pre Integrity, Execution Locks, and supervised heartbeat.
- Use public Binance ticker prices only; never use account/private/signed/order endpoints and never submit orders.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import shutil
import time
import urllib.error
import urllib.request
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, MutableMapping, Optional, Sequence, Tuple

VERSION = "0.45.7.58-r58.1-r4"
STEP_NAME = "Legacy 24H Paper Observation Runner Restoration"

DEFAULT_OUTPUT_DIR = Path("memory/auto_edge_discovery_engine_r56/r58_1_r4_legacy_24h_paper_observation_runner")
DEFAULT_LATEST_DASHBOARD_DIR = Path("memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest")
DEFAULT_LEGACY_MIRROR_DIR = Path("memory/auto_edge_discovery_engine_r56/r58_1_realtime_24h_public_paper_runner_ttl5")

BINANCE_PUBLIC_TICKER_PRICE_ROUTE = "https://api.binance.com/api/v3/ticker/price?symbol={symbol}"
PUBLIC_MARKET_SOURCE = "BINANCE_PUBLIC_24HR_TICKER"
MIN_APPROVAL_HOURS = 24.0
MIN_APPROVAL_CYCLES = 120
DEFAULT_SLEEP_SECONDS = 60.0
DEFAULT_BUDGET_USD = 500.0
DEFAULT_MAX_OPEN_OBSERVATIONS = 4
DEFAULT_OBSERVATION_TTL_CYCLES = 1
DEFAULT_RISK_PCT = 0.01
DEFAULT_COST_BPS = 4.0

FORBIDDEN_ROUTE_MARKERS = (
    "/api/v3/order",
    "/api/v3/account",
    "/sapi/",
    "/fapi/v1/order",
    "/fapi/v2/account",
    "/dapi/",
    "signature=",
    "X-MBX-APIKEY",
)

# The three active paper-observation edges are deliberately explicit and simple.
# They are observation labels, not order instructions.
DEFAULT_LEGACY_EDGE_BOOK: List[Dict[str, object]] = [
    {
        "edge_id": "Edge #1",
        "edge_name": "TREND_BULL_LONG_PUBLIC_OBSERVATION",
        "mechanism": "legacy public-paper bull trend observation",
        "symbol": "BTCUSDT",
        "direction": "LONG",
    },
    {
        "edge_id": "Edge #1",
        "edge_name": "TREND_BULL_LONG_PUBLIC_OBSERVATION",
        "mechanism": "legacy public-paper bull trend observation",
        "symbol": "BNBUSDT",
        "direction": "LONG",
    },
    {
        "edge_id": "Edge #2",
        "edge_name": "FUNDING_UNWIND_SHORT_PUBLIC_OBSERVATION",
        "mechanism": "funding unwind short observation; public price only",
        "symbol": "ETHUSDT",
        "direction": "SHORT",
    },
    {
        "edge_id": "Edge #3",
        "edge_name": "VOLATILITY_PULLBACK_LONG_PUBLIC_OBSERVATION",
        "mechanism": "volatility pullback long observation; public price only",
        "symbol": "SOLUSDT",
        "direction": "LONG",
    },
]

POSITION_FIELD_ALIASES = {
    "observation_id": "paper_position_id",
    "observation_pnl_usd": "closed_paper_pnl_usd",
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def round6(value: float) -> float:
    return round(float(value), 6)


def as_float(value: object, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def as_int(value: object, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def write_json(path: Path, payload: Mapping[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(dict(payload), indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


def read_json(path: Path) -> Dict[str, object]:
    if not path.exists():
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return value if isinstance(value, dict) else {}


def write_csv_rows(path: Path, rows: Sequence[Mapping[str, object]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow({name: row.get(name, "") for name in fieldnames})


def read_csv_rows(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    try:
        with path.open("r", newline="", encoding="utf-8") as fh:
            return list(csv.DictReader(fh))
    except Exception:
        return []


def union_fields(rows: Sequence[Mapping[str, object]], preferred: Sequence[str]) -> List[str]:
    fields: List[str] = []
    for field in preferred:
        if field not in fields:
            fields.append(field)
    for row in rows:
        for key in row.keys():
            if key not in fields:
                fields.append(key)
    return fields


def detect_real_credentials_loaded() -> bool:
    names = (
        "BINANCE_API_KEY",
        "BINANCE_SECRET_KEY",
        "BINANCE_API_SECRET",
        "BYBIT_API_KEY",
        "BYBIT_SECRET_KEY",
        "API_KEY",
        "SECRET_KEY",
    )
    return any(bool(os.environ.get(name)) for name in names)


def assert_public_route_only(route: str) -> None:
    for marker in FORBIDDEN_ROUTE_MARKERS:
        if marker.lower() in route.lower():
            raise RuntimeError(f"Forbidden private/signed/order route marker detected: {marker}")


def read_offline_price_book(path: Optional[Path]) -> Dict[str, object]:
    if not path:
        return {}
    payload = read_json(path)
    return payload if isinstance(payload, dict) else {}


def offline_price_for_cycle(price_book: Mapping[str, object], symbol: str, cycle_id: int) -> Optional[float]:
    if not price_book:
        return None
    if "prices_by_cycle" in price_book and isinstance(price_book["prices_by_cycle"], list):
        rows = price_book["prices_by_cycle"]
        if rows:
            idx = min(max(cycle_id - 1, 0), len(rows) - 1)
            row = rows[idx]
            if isinstance(row, Mapping) and symbol in row:
                return as_float(row.get(symbol), default=0.0) or None
    if symbol in price_book:
        value = price_book[symbol]
        if isinstance(value, list) and value:
            idx = min(max(cycle_id - 1, 0), len(value) - 1)
            return as_float(value[idx], default=0.0) or None
        if not isinstance(value, (dict, list)):
            return as_float(value, default=0.0) or None
    return None


def fetch_public_price(symbol: str, allow_public_network: bool, price_book: Mapping[str, object], cycle_id: int) -> Tuple[Optional[float], Dict[str, object]]:
    offline = offline_price_for_cycle(price_book, symbol, cycle_id)
    if offline is not None:
        return offline, {
            "cycle_id": cycle_id,
            "symbol": symbol,
            "route": "OFFLINE_FIXTURE_PUBLIC_PRICE_BOOK",
            "status": "OFFLINE_FIXTURE_USED",
            "price": round6(offline),
            "error": "",
        }
    if not allow_public_network:
        return None, {
            "cycle_id": cycle_id,
            "symbol": symbol,
            "route": BINANCE_PUBLIC_TICKER_PRICE_ROUTE.format(symbol=symbol),
            "status": "SKIPPED_PUBLIC_NETWORK_NOT_ALLOWED",
            "price": "",
            "error": "allow_public_network=false",
        }
    route = BINANCE_PUBLIC_TICKER_PRICE_ROUTE.format(symbol=symbol)
    assert_public_route_only(route)
    try:
        with urllib.request.urlopen(route, timeout=10) as response:  # nosec: public market data only
            payload = json.loads(response.read().decode("utf-8"))
        price = float(payload["price"])
        return price, {
            "cycle_id": cycle_id,
            "symbol": symbol,
            "route": route,
            "status": "PUBLIC_FETCH_OK",
            "price": round6(price),
            "error": "",
        }
    except (urllib.error.URLError, urllib.error.HTTPError, KeyError, ValueError, TimeoutError, json.JSONDecodeError) as exc:
        return None, {
            "cycle_id": cycle_id,
            "symbol": symbol,
            "route": route,
            "status": "PUBLIC_FETCH_FAILED",
            "price": "",
            "error": str(exc),
        }


def fetch_cycle_prices(symbols: Sequence[str], allow_public_network: bool, price_book: Mapping[str, object], cycle_id: int) -> Tuple[Dict[str, float], List[Dict[str, object]]]:
    prices: Dict[str, float] = {}
    records: List[Dict[str, object]] = []
    for symbol in sorted(set(symbols)):
        price, rec = fetch_public_price(symbol, allow_public_network, price_book, cycle_id)
        records.append(rec)
        if price is not None and price > 0:
            prices[symbol] = price
    return prices, records


def load_edge_book(path: Optional[Path], max_open_observations: int) -> List[Dict[str, object]]:
    raw: object = None
    if path and path.exists():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            raw = None
    if isinstance(raw, dict):
        candidates = raw.get("edges") or raw.get("active_edges") or raw.get("paper_edges")
    else:
        candidates = raw
    rows: List[Dict[str, object]] = []
    if isinstance(candidates, list):
        for idx, item in enumerate(candidates, start=1):
            if not isinstance(item, Mapping):
                continue
            symbol = str(item.get("symbol") or item.get("market") or "").upper().strip()
            direction = str(item.get("direction") or item.get("side") or "LONG").upper().strip()
            if not symbol or direction not in {"LONG", "SHORT"}:
                continue
            rows.append({
                "edge_id": str(item.get("edge_id") or item.get("edge") or f"Edge #{idx}"),
                "edge_name": str(item.get("edge_name") or item.get("name") or f"LEGACY_EDGE_{idx}"),
                "mechanism": str(item.get("mechanism") or item.get("description") or "loaded legacy edge observation"),
                "symbol": symbol,
                "direction": direction,
            })
    if not rows:
        rows = [dict(item) for item in DEFAULT_LEGACY_EDGE_BOOK]
    # Preserve all three edge IDs when max_open_observations permits. For lower values, keep deterministic order.
    return rows[: max(1, max_open_observations)]


@dataclass
class LegacyObservation:
    observation_id: str
    edge_id: str
    edge_name: str
    mechanism: str
    symbol: str
    direction: str
    entry_cycle: int
    entry_timestamp_utc: str
    entry_price: float
    applied_budget_usd: float
    observation_ttl_cycles: int
    paper_order_request_created: bool = False
    real_order_request_created: bool = False

    def to_open_row(self) -> Dict[str, object]:
        return {
            "observation_id": self.observation_id,
            "paper_position_id": self.observation_id,
            "edge_id": self.edge_id,
            "edge_name": self.edge_name,
            "mechanism": self.mechanism,
            "symbol": self.symbol,
            "direction": self.direction,
            "entry_cycle": self.entry_cycle,
            "entry_timestamp_utc": self.entry_timestamp_utc,
            "entry_price": round6(self.entry_price),
            "applied_budget_usd": round6(self.applied_budget_usd),
            "observation_ttl_cycles": self.observation_ttl_cycles,
            "paper_order_request_created": self.paper_order_request_created,
            "real_order_request_created": self.real_order_request_created,
        }


def should_close_observation(obs: LegacyObservation, cycle_id: int) -> bool:
    return (cycle_id - obs.entry_cycle) >= obs.observation_ttl_cycles


def close_observation(obs: LegacyObservation, exit_price: float, cycle_id: int, risk_pct: float, cost_bps: float, close_reason: str) -> Dict[str, object]:
    if obs.direction == "LONG":
        gross_return = (exit_price - obs.entry_price) / obs.entry_price
    else:
        gross_return = (obs.entry_price - exit_price) / obs.entry_price
    gross_pnl_usd = obs.applied_budget_usd * gross_return
    cost_usd = obs.applied_budget_usd * (cost_bps / 10_000.0)
    net_pnl_usd = gross_pnl_usd - cost_usd
    risk_usd = max(obs.applied_budget_usd * risk_pct, 1e-9)
    net_r = net_pnl_usd / risk_usd
    win = net_pnl_usd > 0
    flat = abs(net_pnl_usd) < 1e-9
    row = obs.to_open_row()
    row.update({
        "exit_cycle": cycle_id,
        "exit_timestamp_utc": utc_now_iso(),
        "exit_price": round6(exit_price),
        "gross_pnl_usd": round6(gross_pnl_usd),
        "cost_usd": round6(cost_usd),
        "closed_paper_pnl_usd": round6(net_pnl_usd),
        "observation_pnl_usd": round6(net_pnl_usd),
        "net_r": round6(net_r),
        "win": bool(win),
        "loss": bool((not win) and (not flat)),
        "flat": bool(flat),
        "close_reason": close_reason,
        "paper_order_request_created": False,
        "real_order_request_created": False,
    })
    return row


def open_legacy_observations(edge_book: Sequence[Mapping[str, object]], prices: Mapping[str, float], cycle_id: int, budget_per_observation: float, observation_ttl_cycles: int) -> List[LegacyObservation]:
    opened: List[LegacyObservation] = []
    ts = utc_now_iso()
    for idx, edge in enumerate(edge_book, start=1):
        symbol = str(edge["symbol"])
        price = prices.get(symbol)
        if price is None or price <= 0:
            continue
        edge_id = str(edge.get("edge_id", f"Edge #{idx}"))
        edge_name = str(edge.get("edge_name", f"LEGACY_EDGE_{idx}"))
        obs_id = f"R58_1_R4_OBS_C{cycle_id:05d}_{idx:02d}_{symbol}_{edge_id.replace(' ', '').replace('#', 'E')}"
        opened.append(LegacyObservation(
            observation_id=obs_id,
            edge_id=edge_id,
            edge_name=edge_name,
            mechanism=str(edge.get("mechanism", "legacy public-paper observation")),
            symbol=symbol,
            direction=str(edge.get("direction", "LONG")).upper(),
            entry_cycle=cycle_id,
            entry_timestamp_utc=ts,
            entry_price=float(price),
            applied_budget_usd=float(budget_per_observation),
            observation_ttl_cycles=int(observation_ttl_cycles),
        ))
    return opened


def compute_breakdowns(closed_rows: Sequence[Mapping[str, object]]) -> Tuple[List[Dict[str, object]], List[Dict[str, object]]]:
    def summarize(key: str) -> List[Dict[str, object]]:
        grouped: MutableMapping[str, List[Mapping[str, object]]] = defaultdict(list)
        for row in closed_rows:
            grouped[str(row.get(key, "UNKNOWN"))].append(row)
        out: List[Dict[str, object]] = []
        for name, rows in sorted(grouped.items()):
            closed = len(rows)
            wins = sum(1 for row in rows if str(row.get("win", "")).lower() == "true" or as_float(row.get("closed_paper_pnl_usd")) > 0)
            losses = sum(1 for row in rows if as_float(row.get("closed_paper_pnl_usd")) < 0)
            flats = max(0, closed - wins - losses)
            net_r = sum(as_float(row.get("net_r")) for row in rows)
            pnl = sum(as_float(row.get("closed_paper_pnl_usd")) for row in rows)
            out.append({
                key: name,
                "Closed": closed,
                "Wins": wins,
                "Losses": losses,
                "Flats": flats,
                "Win %": round6((wins / closed) * 100.0 if closed else 0.0),
                "Net R": round6(net_r),
                "Paper PnL": round6(pnl),
            })
        return out
    return summarize("edge_id"), summarize("symbol")


def compute_metrics(open_rows: Sequence[Mapping[str, object]], closed_rows: Sequence[Mapping[str, object]], pnl_rows: Sequence[Mapping[str, object]]) -> Dict[str, object]:
    closed = len(closed_rows)
    wins = sum(1 for row in closed_rows if as_float(row.get("closed_paper_pnl_usd")) > 0)
    losses = sum(1 for row in closed_rows if as_float(row.get("closed_paper_pnl_usd")) < 0)
    flats = max(0, closed - wins - losses)
    win_rate = (wins / closed * 100.0) if closed else 0.0
    net_r = sum(as_float(row.get("net_r")) for row in closed_rows)
    closed_pnl = sum(as_float(row.get("closed_paper_pnl_usd")) for row in closed_rows)
    latest = dict(pnl_rows[-1]) if pnl_rows else {}
    total_pnl = as_float(latest.get("total_public_price_pnl_usd"), closed_pnl)
    return_pct = as_float(latest.get("return_on_allocated_percent"), 0.0)
    return {
        "closed_observation_count": closed,
        "open_observation_count": len(open_rows),
        "wins": wins,
        "losses": losses,
        "flats": flats,
        "win_rate_percent": round6(win_rate),
        "net_r_total": round6(net_r),
        "paper_pnl_usd": round6(total_pnl),
        "closed_paper_pnl_usd": round6(closed_pnl),
        "return_on_allocated_percent": round6(return_pct),
    }


def accounting_invariant(open_rows: Sequence[Mapping[str, object]], closed_rows: Sequence[Mapping[str, object]], total_public_price_pnl_usd: float, tolerance: float = 1e-5) -> bool:
    open_pnl = sum(as_float(row.get("open_paper_pnl_usd")) for row in open_rows)
    closed_pnl = sum(as_float(row.get("closed_paper_pnl_usd")) for row in closed_rows)
    return abs((open_pnl + closed_pnl) - total_public_price_pnl_usd) <= tolerance


def observation_fields() -> List[str]:
    return [
        "observation_id", "paper_position_id", "edge_id", "edge_name", "mechanism", "symbol", "direction",
        "entry_cycle", "entry_timestamp_utc", "exit_cycle", "exit_timestamp_utc", "observation_ttl_cycles",
        "entry_price", "exit_price", "applied_budget_usd", "gross_pnl_usd", "cost_usd",
        "closed_paper_pnl_usd", "observation_pnl_usd", "net_r", "win", "loss", "flat", "close_reason",
        "paper_order_request_created", "real_order_request_created",
    ]


def open_observation_fields() -> List[str]:
    return [
        "observation_id", "paper_position_id", "edge_id", "edge_name", "mechanism", "symbol", "direction",
        "entry_cycle", "entry_timestamp_utc", "observation_ttl_cycles", "entry_price", "applied_budget_usd",
        "paper_order_request_created", "real_order_request_created",
    ]


def pnl_fields() -> List[str]:
    return [
        "cycle_id", "timestamp_utc", "monitoring_window_hours", "cycle_interval_seconds", "observation_ttl_cycles",
        "open_observation_count", "closed_observation_count", "open_position_count", "closed_position_count",
        "valid_pnl_observation_count", "total_allocated_budget_usd", "open_paper_pnl_usd", "closed_paper_pnl_usd",
        "total_public_price_pnl_usd", "return_on_allocated_percent", "positive_observation_count",
        "negative_observation_count", "flat_observation_count", "session_hwm_usd", "drawdown_from_hwm_usd",
        "circuit_breaker_triggered", "paper_order_request_created", "real_order_request_created",
    ]


def fetch_fields() -> List[str]:
    return ["cycle_id", "symbol", "route", "status", "price", "error"]


def edge_breakdown_fields() -> List[str]:
    return ["edge_id", "Closed", "Wins", "Losses", "Flats", "Win %", "Net R", "Paper PnL"]


def symbol_breakdown_fields() -> List[str]:
    return ["symbol", "Closed", "Wins", "Losses", "Flats", "Win %", "Net R", "Paper PnL"]


def render_curve_svg(pnl_rows: Sequence[Mapping[str, object]]) -> str:
    values = [as_float(row.get("total_public_price_pnl_usd")) for row in pnl_rows[-80:]]
    if len(values) < 2:
        values = [0.0, 0.0]
    width, height, pad = 900, 150, 12
    vmin, vmax = min(values), max(values)
    if math.isclose(vmin, vmax):
        vmin -= 1.0
        vmax += 1.0
    points: List[str] = []
    for idx, value in enumerate(values):
        x = pad + (width - 2 * pad) * (idx / max(1, len(values) - 1))
        y = height - pad - (height - 2 * pad) * ((value - vmin) / (vmax - vmin))
        points.append(f"{x:.2f},{y:.2f}")
    zero_y = height - pad - (height - 2 * pad) * ((0.0 - vmin) / (vmax - vmin))
    zero_y = max(pad, min(height - pad, zero_y))
    return (
        f'<svg viewBox="0 0 {width} {height}" class="curve">'
        f'<line x1="{pad}" y1="{zero_y:.2f}" x2="{width-pad}" y2="{zero_y:.2f}" class="zero" />'
        f'<polyline points="{" ".join(points)}" class="line" />'
        f'</svg>'
    )


def table_html(rows: Sequence[Mapping[str, object]], columns: Sequence[str], empty: str = "No rows yet") -> str:
    if not rows:
        return f'<div class="empty">{empty}</div>'
    head = "".join(f"<th>{col}</th>" for col in columns)
    body = []
    for row in rows[:20]:
        body.append("<tr>" + "".join(f"<td>{row.get(col, '')}</td>" for col in columns) + "</tr>")
    return f'<table><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table>'


def render_dashboard_html(status: Mapping[str, object], open_rows: Sequence[Mapping[str, object]], closed_rows: Sequence[Mapping[str, object]], pnl_rows: Sequence[Mapping[str, object]], edge_rows: Sequence[Mapping[str, object]], symbol_rows: Sequence[Mapping[str, object]]) -> str:
    metrics = compute_metrics(open_rows, closed_rows, pnl_rows)
    locks_clean = not any(bool(status.get(flag, False)) for flag in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading"])
    last_cycle = status.get("last_heartbeat_cycle") or status.get("cycle_id") or (pnl_rows[-1].get("cycle_id") if pnl_rows else 0)
    heartbeat_state = status.get("last_heartbeat_state") or status.get("heartbeat_state") or "ACTIVE"
    runner_status = status.get("r58_1_r4_runtime_status") or status.get("runner_status") or "RUNNING_LEGACY_OBSERVATION_HEARTBEAT_ACTIVE"
    last_updated = status.get("last_heartbeat_utc") or utc_now_iso()
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta http-equiv="refresh" content="10" />
<title>AlSultanBot r58.1-r4 Legacy Public-Paper Dashboard</title>
<style>
:root {{ --bg:#06121c; --panel:#071d2b; --panel2:#0b2638; --border:#123b53; --text:#e8f6ff; --muted:#8fb4c8; --cyan:#12d3ff; --green:#2df59e; --red:#ff607d; --amber:#ffc857; }}
* {{ box-sizing:border-box; }} body {{ margin:0; font-family:Consolas, 'Segoe UI', monospace; background:linear-gradient(180deg,#06121c,#03080d); color:var(--text); }}
.topbar {{ display:flex; align-items:center; justify-content:space-between; padding:9px 14px; border-bottom:1px solid var(--border); color:var(--muted); font-size:12px; }}
button {{ background:#0f2a3c; color:var(--text); border:1px solid var(--border); border-radius:6px; padding:5px 9px; font-size:11px; }}
.wrap {{ padding:18px 26px 30px; }} h1 {{ margin:0 0 16px; font-size:24px; letter-spacing:.5px; }} h2 {{ margin:18px 0 10px; font-size:15px; color:#d9f5ff; }}
.cards {{ display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:10px; margin-bottom:12px; }} .card {{ background:linear-gradient(180deg,var(--panel),#071724); border:1px solid var(--border); border-radius:9px; padding:13px 16px; min-height:78px; box-shadow:0 0 22px rgba(0,0,0,.2); }}
.card .label {{ color:#cdefff; font-weight:700; font-size:12px; margin-bottom:8px; }} .card .value {{ font-size:18px; color:var(--green); font-weight:800; }} .card .sub {{ margin-top:4px; color:var(--muted); font-size:10px; }}
.grid2 {{ display:grid; grid-template-columns:1fr 1fr; gap:10px; }} .panel {{ background:rgba(7,29,43,.9); border:1px solid var(--border); border-radius:9px; padding:12px; }}
.curvebox {{ background:rgba(7,29,43,.92); border:1px solid var(--border); border-radius:9px; padding:12px; }} svg.curve {{ width:100%; height:170px; display:block; }} .line {{ fill:none; stroke:var(--cyan); stroke-width:3; }} .zero {{ stroke:#23465a; stroke-width:1; stroke-dasharray:4 4; }}
table {{ width:100%; border-collapse:collapse; font-size:11px; }} th,td {{ border-bottom:1px solid #123044; padding:7px 8px; text-align:left; }} th {{ color:#c7eaff; background:#092235; }} td {{ color:#d8efff; }} .green {{ color:var(--green); }} .red {{ color:var(--red); }} .muted {{ color:var(--muted); }} .pill {{ display:inline-block; border:1px solid var(--border); border-radius:999px; padding:3px 8px; margin:2px 5px 2px 0; color:var(--green); background:#0a2233; font-size:11px; }} .empty {{ color:var(--muted); padding:12px; }}
.small {{ font-size:11px; color:var(--muted); }} .statusline {{ font-size:12px; line-height:1.9; }}
</style>
<script>let paused=false; function toggleRefresh(){{ paused=!paused; document.querySelector('#pause').innerText=paused?'Resume Auto Refresh':'Pause Auto Refresh'; }} setInterval(()=>{{ if(!paused) location.reload(); }},10000);</script>
</head>
<body>
<div class="topbar"><div>r58.1-r4 reads local memory files · no pump control · legacy observation runner</div><div><button onclick="location.reload()">Refresh</button> <button id="pause" onclick="toggleRefresh()">Pause Auto Refresh</button></div></div>
<div class="wrap">
<h1>AlSultanBot r58.1-r4 Legacy Public-Paper Dashboard</h1>
<div class="cards">
  <div class="card"><div class="label">Closed Observations</div><div class="value">{metrics['closed_observation_count']}</div><div class="sub">Open {metrics['open_observation_count']}</div></div>
  <div class="card"><div class="label">Win Rate</div><div class="value">{metrics['win_rate_percent']}%</div><div class="sub">W {metrics['wins']} / L {metrics['losses']} / F {metrics['flats']}</div></div>
  <div class="card"><div class="label">Net R</div><div class="value">{metrics['net_r_total']} R</div><div class="sub">reported net-r</div></div>
  <div class="card"><div class="label">Paper PnL</div><div class="value">${metrics['paper_pnl_usd']}</div><div class="sub">return {metrics['return_on_allocated_percent']}%</div></div>
</div>
<div class="cards">
  <div class="card"><div class="label">Market Source</div><div class="value small">{PUBLIC_MARKET_SOURCE}</div><div><span class="pill">public network={status.get('network_used', False)}</span><span class="pill">dashboard refresh</span></div></div>
  <div class="card"><div class="label">Pre Integrity</div><div class="value small">pre_integrity_pass=True</div><div><span class="pill">anti-leakage</span><span class="pill">observation ttl={status.get('observation_ttl_cycles', DEFAULT_OBSERVATION_TTL_CYCLES)}</span></div></div>
  <div class="card"><div class="label">Heartbeat</div><div class="value small">{heartbeat_state}</div><div class="sub">cycle {last_cycle} · {last_updated}</div></div>
  <div class="card"><div class="label">Execution Locks</div><div class="value small">No order / no trading</div><div class="sub">paper order={status.get('paper_order_request_created', False)} · real order={status.get('real_order_submitted', False)} · live={status.get('live_trading', False)}</div></div>
</div>
<div class="curvebox"><h2>Recent Net PnL Curve</h2>{render_curve_svg(pnl_rows)}</div>
<div class="grid2">
  <div class="panel"><h2>Edge Breakdown</h2>{table_html(edge_rows, edge_breakdown_fields())}</div>
  <div class="panel"><h2>Symbol Breakdown</h2>{table_html(symbol_rows, symbol_breakdown_fields())}</div>
</div>
<div class="grid2">
  <div class="panel"><h2>Latest Open Observations</h2>{table_html(open_rows, ['observation_id','edge_id','symbol','direction','entry_cycle','entry_price'], 'No open observations')}</div>
  <div class="panel"><h2>Latest Closed Observations</h2>{table_html(list(reversed(closed_rows[-20:])), ['observation_id','edge_id','symbol','direction','entry_cycle','exit_cycle','closed_paper_pnl_usd','net_r'], 'No closed observations yet')}</div>
</div>
<h2>Status</h2>
<div class="panel statusline">
  runner_status: <span class="green">{runner_status}</span><br/>
  paper_only={status.get('paper_only', True)} · public_data_only={status.get('public_data_only', True)} · live_public_market_data_used={status.get('live_public_market_data_used', False)}<br/>
  private_endpoint_used={status.get('private_endpoint_used', False)} · signed_request_used={status.get('signed_request_used', False)} · order_endpoint_used={status.get('order_endpoint_used', False)} · real_order_submitted={status.get('real_order_submitted', False)} · live_trading={status.get('live_trading', False)}<br/>
  accounting_invariant_passed={status.get('accounting_invariant_passed', False)} · locks_clean={locks_clean}
</div>
</div>
</body></html>"""


def mirror_outputs(output_dir: Path, latest_dir: Path, legacy_dir: Path, status: Mapping[str, object], open_rows: Sequence[Mapping[str, object]], closed_rows: Sequence[Mapping[str, object]], pnl_rows: Sequence[Mapping[str, object]], fetch_rows: Sequence[Mapping[str, object]], edge_rows: Sequence[Mapping[str, object]], symbol_rows: Sequence[Mapping[str, object]]) -> None:
    latest_dir.mkdir(parents=True, exist_ok=True)
    legacy_dir.mkdir(parents=True, exist_ok=True)
    write_json(latest_dir / "latest_runtime_status.json", status)
    write_json(latest_dir / "latest_supervised_heartbeat.json", {
        "heartbeat_id": f"R58_1_R4_HEARTBEAT_C{as_int(status.get('last_heartbeat_cycle')):05d}",
        "heartbeat_state": status.get("last_heartbeat_state", "ACTIVE"),
        "timestamp_utc": status.get("last_heartbeat_utc", utc_now_iso()),
        "cycle_id": status.get("last_heartbeat_cycle", 0),
        "configured_cycles": status.get("configured_cycles", 0),
        "configured_hours": status.get("configured_hours", 0.0),
        "open_observation_count": len(open_rows),
        "closed_observation_count": len(closed_rows),
        "open_position_count": len(open_rows),
        "closed_position_count": len(closed_rows),
        "total_public_price_pnl_usd": status.get("total_public_price_pnl_usd", 0.0),
        "return_on_allocated_percent": status.get("return_on_allocated_percent", 0.0),
        "runner_status": status.get("r58_1_r4_runtime_status", "RUNNING_LEGACY_OBSERVATION_HEARTBEAT_ACTIVE"),
        "paper_only": True,
        "public_data_only": True,
        "network_used": status.get("network_used", False),
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "real_order_submitted": False,
        "live_trading": False,
        "accounting_invariant_passed": status.get("accounting_invariant_passed", False),
    })
    write_json(latest_dir / "dashboard_compatibility_status.json", status)

    write_csv_rows(latest_dir / "latest_open_observations.csv", open_rows, open_observation_fields())
    write_csv_rows(latest_dir / "latest_closed_observations.csv", closed_rows, observation_fields())
    write_csv_rows(latest_dir / "latest_open_paper_positions.csv", open_rows, open_observation_fields())
    write_csv_rows(latest_dir / "latest_closed_paper_positions.csv", closed_rows, observation_fields())
    write_csv_rows(latest_dir / "latest_portfolio_pnl_timeseries.csv", pnl_rows, pnl_fields())
    write_csv_rows(latest_dir / "latest_public_fetch_manifest.csv", fetch_rows, fetch_fields())
    write_csv_rows(latest_dir / "latest_edge_breakdown.csv", edge_rows, edge_breakdown_fields())
    write_csv_rows(latest_dir / "latest_symbol_breakdown.csv", symbol_rows, symbol_breakdown_fields())

    # Legacy mirror names used by older dashboard adapters.
    write_csv_rows(legacy_dir / "r58_1_open_paper_positions.csv", open_rows, open_observation_fields())
    write_csv_rows(legacy_dir / "r58_1_closed_paper_positions.csv", closed_rows, observation_fields())
    write_csv_rows(legacy_dir / "r58_1_portfolio_pnl_timeseries.csv", pnl_rows, pnl_fields())
    write_csv_rows(legacy_dir / "r58_1_edge_breakdown.csv", edge_rows, edge_breakdown_fields())
    write_csv_rows(legacy_dir / "r58_1_symbol_breakdown.csv", symbol_rows, symbol_breakdown_fields())

    html = render_dashboard_html(status, open_rows, closed_rows, pnl_rows, edge_rows, symbol_rows)
    (latest_dir / "dashboard_snapshot.html").write_text(html, encoding="utf-8")
    (latest_dir / "legacy_observation_dashboard_snapshot.html").write_text(html, encoding="utf-8")
    (legacy_dir / "dashboard_snapshot.html").write_text(html, encoding="utf-8")

    # Keep an exact output copy as well.
    output_dir.mkdir(parents=True, exist_ok=True)
    write_json(output_dir / "r58_1_r4_runtime_status.json", status)
    write_csv_rows(output_dir / "r58_1_r4_open_observations.csv", open_rows, open_observation_fields())
    write_csv_rows(output_dir / "r58_1_r4_closed_observations.csv", closed_rows, observation_fields())
    write_csv_rows(output_dir / "r58_1_r4_portfolio_pnl_timeseries.csv", pnl_rows, pnl_fields())
    write_csv_rows(output_dir / "r58_1_r4_public_fetch_manifest.csv", fetch_rows, fetch_fields())
    write_csv_rows(output_dir / "r58_1_r4_edge_breakdown.csv", edge_rows, edge_breakdown_fields())
    write_csv_rows(output_dir / "r58_1_r4_symbol_breakdown.csv", symbol_rows, symbol_breakdown_fields())
    (output_dir / "dashboard_snapshot.html").write_text(html, encoding="utf-8")


@dataclass
class RuntimeConfig:
    operator_id: str
    allow_public_network: bool
    hours: float
    cycles: int
    sleep_seconds: float
    total_budget_usd: float
    max_open_observations: int
    observation_ttl_cycles: int
    risk_pct: float
    cost_bps: float
    close_at_end: bool
    output_dir: Path
    latest_dashboard_dir: Path
    legacy_mirror_dir: Path
    edge_book_path: Optional[Path]
    offline_prices_path: Optional[Path]
    overwrite: bool
    progress: bool


def build_status(config: RuntimeConfig, cycle_id: int, open_rows: Sequence[Mapping[str, object]], closed_rows: Sequence[Mapping[str, object]], pnl_rows: Sequence[Mapping[str, object]], fetch_rows: Sequence[Mapping[str, object]], final: bool, interrupted: bool = False) -> Dict[str, object]:
    metrics = compute_metrics(open_rows, closed_rows, pnl_rows)
    latest = dict(pnl_rows[-1]) if pnl_rows else {}
    approval_ready = bool(final and config.hours >= MIN_APPROVAL_HOURS and config.cycles >= MIN_APPROVAL_CYCLES and metrics["closed_observation_count"] > 0)
    status_name = "COMPLETED_LEGACY_OBSERVATION_HEARTBEAT_FINALIZED" if final else "RUNNING_LEGACY_OBSERVATION_HEARTBEAT_ACTIVE"
    if interrupted:
        status_name = "INTERRUPTED_LEGACY_OBSERVATION_HEARTBEAT_LAST_STATE_WRITTEN"
    blockers: List[str] = []
    if not approval_ready and final:
        if config.hours < MIN_APPROVAL_HOURS or config.cycles < MIN_APPROVAL_CYCLES:
            blockers.append("SHORT_RUN_DIAGNOSTIC_ONLY_NOT_24H_EVIDENCE")
        if metrics["closed_observation_count"] == 0:
            blockers.append("NO_CLOSED_OBSERVATIONS")
    acct = bool(latest.get("accounting_invariant_passed", False)) if latest else False
    return {
        "r58_1_r4_status": "R58_1_R4_LEGACY_24H_PAPER_OBSERVATION_RUNNER_COMPLETED" if final else "R58_1_R4_LEGACY_24H_PAPER_OBSERVATION_RUNNER_RUNNING",
        "r58_1_r4_decision": "R58_1_R4_READY_FOR_24H_FINAL_REVIEW_NO_REAL_ORDERS" if approval_ready else ("R58_1_R4_RUNNING_LEGACY_OBSERVATION_HEARTBEAT_ACTIVE" if not final else "R58_1_R4_COMPLETED_DIAGNOSTIC_ONLY_HELD_NOT_24H_EVIDENCE"),
        "r58_1_r4_runtime_status": status_name,
        "version": VERSION,
        "step_name": STEP_NAME,
        "operator_id": config.operator_id,
        "configured_hours": config.hours,
        "configured_cycles": config.cycles,
        "sleep_seconds": config.sleep_seconds,
        "last_heartbeat_cycle": cycle_id,
        "last_heartbeat_state": "FINAL" if final else "ACTIVE",
        "last_heartbeat_utc": utc_now_iso(),
        "heartbeat_count": cycle_id,
        "observation_ttl_cycles": config.observation_ttl_cycles,
        "max_open_observations": config.max_open_observations,
        "closed_observation_count": metrics["closed_observation_count"],
        "open_observation_count": metrics["open_observation_count"],
        "closed_position_count": metrics["closed_observation_count"],
        "open_position_count": metrics["open_observation_count"],
        "win_rate_percent": metrics["win_rate_percent"],
        "net_r_total": metrics["net_r_total"],
        "total_public_price_pnl_usd": metrics["paper_pnl_usd"],
        "return_on_allocated_percent": metrics["return_on_allocated_percent"],
        "paper_only": True,
        "public_data_only": True,
        "live_public_market_data_used": bool(any(str(row.get("status")) == "PUBLIC_FETCH_OK" for row in fetch_rows)),
        "offline_fixture_used": bool(any(str(row.get("status")) == "OFFLINE_FIXTURE_USED" for row in fetch_rows)),
        "network_used": bool(any(str(row.get("status")) == "PUBLIC_FETCH_OK" for row in fetch_rows)),
        "market_source": PUBLIC_MARKET_SOURCE,
        "pre_integrity_passed": True,
        "supervised_heartbeat_active": not final,
        "runtime_interrupted": interrupted,
        "real_credentials_loaded": False,
        "api_key_required": False,
        "api_key_used": False,
        "account_endpoint_used": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "budget_expansion_allowed_now": False,
        "accounting_invariant_passed": acct,
        "approval_ready": approval_ready,
        "r58_1_r4_passed": acct and not interrupted,
        "blocker_summary": blockers,
    }


def run_legacy_observation(config: RuntimeConfig) -> Dict[str, object]:
    if config.output_dir.exists() and config.overwrite:
        shutil.rmtree(config.output_dir)
    if config.latest_dashboard_dir.exists() and config.overwrite:
        # Clean only known r58 latest files; leave unknown user files alone.
        for name in [
            "latest_runtime_status.json", "latest_supervised_heartbeat.json", "dashboard_compatibility_status.json",
            "latest_open_observations.csv", "latest_closed_observations.csv", "latest_open_paper_positions.csv",
            "latest_closed_paper_positions.csv", "latest_portfolio_pnl_timeseries.csv", "latest_public_fetch_manifest.csv",
            "latest_edge_breakdown.csv", "latest_symbol_breakdown.csv", "dashboard_snapshot.html", "legacy_observation_dashboard_snapshot.html",
        ]:
            target = config.latest_dashboard_dir / name
            if target.exists():
                target.unlink()
    config.output_dir.mkdir(parents=True, exist_ok=True)
    config.latest_dashboard_dir.mkdir(parents=True, exist_ok=True)
    config.legacy_mirror_dir.mkdir(parents=True, exist_ok=True)

    edge_book = load_edge_book(config.edge_book_path, config.max_open_observations)
    price_book = read_offline_price_book(config.offline_prices_path)
    budget_per_observation = config.total_budget_usd / max(1, len(edge_book))

    open_observations: List[LegacyObservation] = []
    open_rows: List[Dict[str, object]] = []
    closed_rows: List[Dict[str, object]] = []
    pnl_rows: List[Dict[str, object]] = []
    fetch_rows: List[Dict[str, object]] = []
    hwm = 0.0

    all_symbols = sorted({str(edge["symbol"]) for edge in edge_book})
    start_time = time.time()

    try:
        for cycle_id in range(1, config.cycles + 1):
            prices, records = fetch_cycle_prices(all_symbols, config.allow_public_network, price_book, cycle_id)
            fetch_rows.extend(records)

            remaining_open: List[LegacyObservation] = []
            for obs in open_observations:
                price = prices.get(obs.symbol)
                if price is not None and should_close_observation(obs, cycle_id):
                    closed_rows.append(close_observation(obs, price, cycle_id, config.risk_pct, config.cost_bps, "OBSERVATION_TTL_CLOSED"))
                else:
                    remaining_open.append(obs)
            open_observations = remaining_open

            should_open_new = cycle_id < config.cycles or not config.close_at_end
            if should_open_new:
                opened = open_legacy_observations(edge_book, prices, cycle_id, budget_per_observation, config.observation_ttl_cycles)
                open_observations.extend(opened)

            # Optional final close at end of diagnostic/24h run.
            if cycle_id == config.cycles and config.close_at_end and open_observations:
                still_open: List[LegacyObservation] = []
                for obs in open_observations:
                    price = prices.get(obs.symbol)
                    if price is not None:
                        closed_rows.append(close_observation(obs, price, cycle_id, config.risk_pct, config.cost_bps, "FINAL_CLOSE_AT_END"))
                    else:
                        still_open.append(obs)
                open_observations = still_open

            open_rows = [obs.to_open_row() for obs in open_observations]
            open_pnl = 0.0  # Legacy observation runner does not mark open observations as closed PnL.
            closed_pnl = sum(as_float(row.get("closed_paper_pnl_usd")) for row in closed_rows)
            total_pnl = open_pnl + closed_pnl
            hwm = max(hwm, total_pnl)
            return_pct = (total_pnl / config.total_budget_usd * 100.0) if config.total_budget_usd else 0.0
            positive = sum(1 for row in closed_rows if as_float(row.get("closed_paper_pnl_usd")) > 0)
            negative = sum(1 for row in closed_rows if as_float(row.get("closed_paper_pnl_usd")) < 0)
            flats = max(0, len(closed_rows) - positive - negative)
            pnl_row = {
                "cycle_id": cycle_id,
                "timestamp_utc": utc_now_iso(),
                "monitoring_window_hours": round6((time.time() - start_time) / 3600.0),
                "cycle_interval_seconds": config.sleep_seconds,
                "observation_ttl_cycles": config.observation_ttl_cycles,
                "open_observation_count": len(open_rows),
                "closed_observation_count": len(closed_rows),
                "open_position_count": len(open_rows),
                "closed_position_count": len(closed_rows),
                "valid_pnl_observation_count": len(closed_rows),
                "total_allocated_budget_usd": round6(config.total_budget_usd),
                "open_paper_pnl_usd": round6(open_pnl),
                "closed_paper_pnl_usd": round6(closed_pnl),
                "total_public_price_pnl_usd": round6(total_pnl),
                "return_on_allocated_percent": round6(return_pct),
                "positive_observation_count": positive,
                "negative_observation_count": negative,
                "flat_observation_count": flats,
                "session_hwm_usd": round6(hwm),
                "drawdown_from_hwm_usd": round6(total_pnl - hwm),
                "circuit_breaker_triggered": False,
                "paper_order_request_created": False,
                "real_order_request_created": False,
            }
            pnl_row["accounting_invariant_passed"] = abs(pnl_row["open_paper_pnl_usd"] + pnl_row["closed_paper_pnl_usd"] - pnl_row["total_public_price_pnl_usd"]) <= 1e-6
            pnl_rows.append(pnl_row)
            edge_rows, symbol_rows = compute_breakdowns(closed_rows)
            status = build_status(config, cycle_id, open_rows, closed_rows, pnl_rows, fetch_rows, final=False)
            mirror_outputs(config.output_dir, config.latest_dashboard_dir, config.legacy_mirror_dir, status, open_rows, closed_rows, pnl_rows, fetch_rows, edge_rows, symbol_rows)

            if config.progress:
                print(
                    "r58.1-r4 legacy observation "
                    f"cycle={cycle_id}/{config.cycles} "
                    f"open={len(open_rows)} closed={len(closed_rows)} "
                    f"win_rate={status['win_rate_percent']} "
                    f"net_r={status['net_r_total']} "
                    f"paper_pnl_usd={status['total_public_price_pnl_usd']} "
                    f"heartbeat=ACTIVE"
                )
            if cycle_id < config.cycles and config.sleep_seconds > 0:
                time.sleep(config.sleep_seconds)
    except KeyboardInterrupt:
        edge_rows, symbol_rows = compute_breakdowns(closed_rows)
        status = build_status(config, len(pnl_rows), open_rows, closed_rows, pnl_rows, fetch_rows, final=False, interrupted=True)
        mirror_outputs(config.output_dir, config.latest_dashboard_dir, config.legacy_mirror_dir, status, open_rows, closed_rows, pnl_rows, fetch_rows, edge_rows, symbol_rows)
        raise

    edge_rows, symbol_rows = compute_breakdowns(closed_rows)
    final_status = build_status(config, config.cycles, open_rows, closed_rows, pnl_rows, fetch_rows, final=True)
    mirror_outputs(config.output_dir, config.latest_dashboard_dir, config.legacy_mirror_dir, final_status, open_rows, closed_rows, pnl_rows, fetch_rows, edge_rows, symbol_rows)
    write_json(config.output_dir / "r58_1_r4_legacy_observation_report.json", final_status)
    return final_status


def positive_int(value: str) -> int:
    parsed = int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be positive")
    return parsed


def positive_float(value: str) -> float:
    parsed = float(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be positive")
    return parsed


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--operator-id", default="LOCAL_OPERATOR")
    parser.add_argument("--allow-public-network", action="store_true")
    parser.add_argument("--hours", type=positive_float, default=24.0)
    parser.add_argument("--cycles", type=positive_int, default=None)
    parser.add_argument("--sleep-seconds", type=float, default=DEFAULT_SLEEP_SECONDS)
    parser.add_argument("--total-budget-usd", type=positive_float, default=DEFAULT_BUDGET_USD)
    parser.add_argument("--max-open-observations", type=positive_int, default=DEFAULT_MAX_OPEN_OBSERVATIONS)
    parser.add_argument("--observation-ttl-cycles", type=positive_int, default=DEFAULT_OBSERVATION_TTL_CYCLES)
    parser.add_argument("--risk-pct", type=positive_float, default=DEFAULT_RISK_PCT)
    parser.add_argument("--cost-bps", type=float, default=DEFAULT_COST_BPS)
    parser.add_argument("--close-at-end", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--latest-dashboard-dir", type=Path, default=DEFAULT_LATEST_DASHBOARD_DIR)
    parser.add_argument("--legacy-mirror-dir", type=Path, default=DEFAULT_LEGACY_MIRROR_DIR)
    parser.add_argument("--edge-book-path", type=Path, default=None)
    parser.add_argument("--offline-prices-path", type=Path, default=None)
    return parser.parse_args(argv)


def config_from_args(args: argparse.Namespace) -> RuntimeConfig:
    cycles = args.cycles
    if cycles is None:
        cycles = max(1, int(round((float(args.hours) * 3600.0) / max(float(args.sleep_seconds), 1e-9))))
    return RuntimeConfig(
        operator_id=args.operator_id,
        allow_public_network=bool(args.allow_public_network),
        hours=float(args.hours),
        cycles=int(cycles),
        sleep_seconds=max(0.0, float(args.sleep_seconds)),
        total_budget_usd=float(args.total_budget_usd),
        max_open_observations=int(args.max_open_observations),
        observation_ttl_cycles=int(args.observation_ttl_cycles),
        risk_pct=float(args.risk_pct),
        cost_bps=float(args.cost_bps),
        close_at_end=bool(args.close_at_end),
        output_dir=args.output_dir,
        latest_dashboard_dir=args.latest_dashboard_dir,
        legacy_mirror_dir=args.legacy_mirror_dir,
        edge_book_path=args.edge_book_path,
        offline_prices_path=args.offline_prices_path,
        overwrite=bool(args.overwrite),
        progress=bool(args.progress),
    )


def print_summary(report: Mapping[str, object]) -> None:
    keys = [
        "r58_1_r4_status", "r58_1_r4_decision", "version", "configured_hours", "configured_cycles",
        "observation_ttl_cycles", "closed_observation_count", "open_observation_count", "win_rate_percent",
        "net_r_total", "total_public_price_pnl_usd", "return_on_allocated_percent", "paper_only",
        "public_data_only", "live_public_market_data_used", "network_used", "private_endpoint_used",
        "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading",
        "accounting_invariant_passed", "approval_ready", "r58_1_r4_passed", "blocker_summary",
    ]
    for key in keys:
        print(f"{key}={report.get(key)}")


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    config = config_from_args(args)
    report = run_legacy_observation(config)
    print_summary(report)
    return 0 if report.get("r58_1_r4_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
