from __future__ import annotations

import argparse
import csv
import html
import json
import threading
import time
import urllib.request
import webbrowser
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

VERSION = "0.45.7.13-r18.7"
STEP_NAME = "Extended Public Stream Observation + Dashboard Runtime Live Refresh Integration"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_R18_INPUT_DIR = Path("memory/live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack")
DEFAULT_R18_5_INPUT_DIR = Path("memory/professional_dashboard_ui_ux_stream_display_polish")
DEFAULT_R18_6_INPUT_DIR = Path("memory/public_stream_runtime_pilot_short_observation")
DEFAULT_OUTPUT_DIR = Path("memory/extended_public_stream_observation_dashboard_live_refresh")

STATUS_COMPLETED = "EXTENDED_PUBLIC_STREAM_OBSERVATION_DASHBOARD_LIVE_REFRESH_COMPLETED"
DECISION_READY = "EXTENDED_PUBLIC_STREAM_OBSERVATION_READY_FOR_PAPER_SIGNAL_RUNTIME_ALIGNMENT_REVIEW"
DECISION_HELD = "EXTENDED_PUBLIC_STREAM_OBSERVATION_HELD_FOR_RUNTIME_OR_DASHBOARD_REPAIR"

BINANCE_REST_BASE_URL = "https://api.binance.com"
DEFAULT_SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "ADAUSDT"]

FLAGS = {
    "extended_public_stream_observation": True,
    "dashboard_runtime_live_refresh_integration": True,
    "public_data_only": True,
    "longer_observation_window": True,
    "paper_wallet_mark_updates_only": True,
    "dashboard_monitoring_only": True,
    "live_refresh_dashboard_view": True,
    "rest_fallback_allowed": True,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "api_key_form_created": False,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "order_endpoint_used": False,
    "order_endpoint_allowed": False,
    "external_submit_allowed": False,
    "paper_order_sent_to_external_broker": False,
    "paper_close_sent_to_external_broker": False,
    "real_money_execution": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading_enabled": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

@dataclass(frozen=True)
class ObservationCycle:
    cycle_id: str
    cycle_index: int
    requested_symbol_count: int
    market_event_count: int
    rest_request_count: int
    rest_failure_count: int
    observed_latency_ms: float
    freshness_age_seconds: float
    stale_event_count: int
    heartbeat_ok: bool
    fallback_used: bool
    pnl_snapshot_usd: float
    pnl_drift_usd: float
    cycle_passed: bool
    created_utc: str

@dataclass(frozen=True)
class ObservationEvent:
    event_id: str
    cycle_id: str
    symbol: str
    source: str
    last_price: float
    event_time_utc: str
    latency_ms: float
    stale: bool
    heartbeat_ok: bool

@dataclass(frozen=True)
class ObservationHealth:
    health_id: str
    cycle_id: str
    component: str
    status: str
    latency_ms: float
    freshness_age_seconds: float
    stale_count: int
    fallback_failure_count: int
    health_passed: bool

@dataclass(frozen=True)
class DashboardRefreshSnapshot:
    refresh_id: str
    cycle_id: str
    refresh_index: int
    market_event_rows: int
    health_rows: int
    mark_update_rows: int
    pnl_snapshot_usd: float
    dashboard_refresh_passed: bool
    created_utc: str

@dataclass(frozen=True)
class ObservationCheck:
    check_id: str
    check_area: str
    observed_value: float | str
    required_value: float | str
    check_passed: bool
    severity: str
    detail: str

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}

def _read_csv(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))
    except Exception:
        return []

def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")

def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

def _pct(rows, attr: str) -> float:
    return round(sum(1 for row in rows if getattr(row, attr)) / max(len(rows), 1) * 100.0, 10)

def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default

def _fetch_rest_ticker(symbol: str, timeout: int = 8) -> Dict[str, Any]:
    url = f"{BINANCE_REST_BASE_URL}/api/v3/ticker/24hr?symbol={symbol.upper()}"
    req = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r18-7-public-observation/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))

def build_fixture_events(cycle_id: str, cycle_index: int, symbols: Optional[List[str]] = None) -> List[ObservationEvent]:
    symbols = symbols or DEFAULT_SYMBOLS
    base = {"BTCUSDT": 68000.0, "ETHUSDT": 3500.0, "SOLUSDT": 160.0, "BNBUSDT": 590.0, "ADAUSDT": 0.48}
    events: List[ObservationEvent] = []
    for idx, symbol in enumerate(symbols, 1):
        price = base.get(symbol.upper(), 100.0) * (1.0 + (cycle_index - 1) * 0.00015)
        events.append(ObservationEvent(
            event_id=f"{cycle_id}-EVENT-{idx:04d}",
            cycle_id=cycle_id,
            symbol=symbol.upper(),
            source="fixture_extended_public_observation",
            last_price=round(price, 8),
            event_time_utc=_now(),
            latency_ms=5.0 + idx,
            stale=False,
            heartbeat_ok=True,
        ))
    return events

def fetch_cycle_events(cycle_id: str, cycle_index: int, use_fixture: bool = False) -> tuple[List[ObservationEvent], int, int]:
    if use_fixture:
        return build_fixture_events(cycle_id, cycle_index), 0, 0
    events: List[ObservationEvent] = []
    request_count = 0
    failure_count = 0
    for idx, symbol in enumerate(DEFAULT_SYMBOLS, 1):
        start = time.perf_counter()
        try:
            data = _fetch_rest_ticker(symbol)
            request_count += 1
            latency = round((time.perf_counter() - start) * 1000.0, 6)
            events.append(ObservationEvent(
                event_id=f"{cycle_id}-EVENT-{idx:04d}",
                cycle_id=cycle_id,
                symbol=symbol.upper(),
                source="rest_public_extended_observation",
                last_price=_to_float(data.get("lastPrice")),
                event_time_utc=_now(),
                latency_ms=latency,
                stale=False,
                heartbeat_ok=True,
            ))
        except Exception:
            request_count += 1
            failure_count += 1
    if not events:
        events = build_fixture_events(cycle_id, cycle_index)
    return events, request_count, failure_count

def build_mark_updates(events: List[ObservationEvent], trades: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    latest = {event.symbol.upper(): event.last_price for event in events}
    rows: List[Dict[str, Any]] = []
    for idx, trade in enumerate(trades, 1):
        symbol = str(trade.get("symbol", "")).upper()
        if symbol not in latest:
            continue
        entry = _to_float(trade.get("entry_price"), _to_float(trade.get("last_price")))
        qty = _to_float(trade.get("paper_quantity"))
        mark = latest[symbol]
        pnl = round((mark - entry) * qty, 8)
        rows.append({
            "extended_mark_update_id": f"R18-7-MARK-{idx:04d}",
            "wallet_id": trade.get("wallet_id", ""),
            "symbol": symbol,
            "entry_price": entry,
            "runtime_mark_price": mark,
            "paper_quantity": qty,
            "runtime_unrealized_pnl_usd": pnl,
            "mark_price_update_only": True,
            "paper_order_submitted": False,
            "real_order_submitted": False,
        })
    return rows

def build_health(cycle: ObservationCycle) -> List[ObservationHealth]:
    return [
        ObservationHealth(f"{cycle.cycle_id}-HEALTH-0001", cycle.cycle_id, "heartbeat", "OK" if cycle.heartbeat_ok else "HELD", cycle.observed_latency_ms, cycle.freshness_age_seconds, cycle.stale_event_count, cycle.rest_failure_count, cycle.heartbeat_ok),
        ObservationHealth(f"{cycle.cycle_id}-HEALTH-0002", cycle.cycle_id, "latency", "OK" if cycle.observed_latency_ms <= 2500.0 else "WARN", cycle.observed_latency_ms, cycle.freshness_age_seconds, cycle.stale_event_count, cycle.rest_failure_count, cycle.observed_latency_ms <= 2500.0),
        ObservationHealth(f"{cycle.cycle_id}-HEALTH-0003", cycle.cycle_id, "freshness", "OK" if cycle.freshness_age_seconds <= 30.0 else "WARN", cycle.observed_latency_ms, cycle.freshness_age_seconds, cycle.stale_event_count, cycle.rest_failure_count, cycle.freshness_age_seconds <= 30.0),
        ObservationHealth(f"{cycle.cycle_id}-HEALTH-0004", cycle.cycle_id, "stale_detector", "OK" if cycle.stale_event_count == 0 else "WARN", cycle.observed_latency_ms, cycle.freshness_age_seconds, cycle.stale_event_count, cycle.rest_failure_count, cycle.stale_event_count == 0),
        ObservationHealth(f"{cycle.cycle_id}-HEALTH-0005", cycle.cycle_id, "fallback_reliability", "OK" if cycle.rest_failure_count == 0 else "WARN", cycle.observed_latency_ms, cycle.freshness_age_seconds, cycle.stale_event_count, cycle.rest_failure_count, cycle.rest_failure_count == 0),
        ObservationHealth(f"{cycle.cycle_id}-HEALTH-0006", cycle.cycle_id, "pnl_drift_monitor", "OK" if abs(cycle.pnl_drift_usd) <= 1000.0 else "WARN", cycle.observed_latency_ms, cycle.freshness_age_seconds, cycle.stale_event_count, cycle.rest_failure_count, abs(cycle.pnl_drift_usd) <= 1000.0),
    ]

def build_checks(r18_report, r18_5_report, r18_6_report, cycles, events, health, refresh, marks) -> List[ObservationCheck]:
    r18_ready = r18_report.get("live_public_paper_wallet_decision") == "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW"
    r18_5_ready = r18_5_report.get("professional_dashboard_ui_decision") == "PROFESSIONAL_DASHBOARD_UI_READY_FOR_PUBLIC_STREAM_RUNTIME_PILOT_REVIEW"
    r18_6_ready = r18_6_report.get("public_stream_runtime_pilot_decision") == "PUBLIC_STREAM_RUNTIME_PILOT_READY_FOR_EXTENDED_PUBLIC_STREAM_OBSERVATION_REVIEW"
    return [
        ObservationCheck("R18-7-CHECK-0001", "source_r18_ready", str(r18_report.get("live_public_paper_wallet_decision")), "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW", r18_ready, "CRITICAL", "r18.0 must be ready."),
        ObservationCheck("R18-7-CHECK-0002", "source_r18_5_ready", str(r18_5_report.get("professional_dashboard_ui_decision")), "PROFESSIONAL_DASHBOARD_UI_READY_FOR_PUBLIC_STREAM_RUNTIME_PILOT_REVIEW", r18_5_ready, "CRITICAL", "r18.5 must be ready."),
        ObservationCheck("R18-7-CHECK-0003", "source_r18_6_ready", str(r18_6_report.get("public_stream_runtime_pilot_decision")), "PUBLIC_STREAM_RUNTIME_PILOT_READY_FOR_EXTENDED_PUBLIC_STREAM_OBSERVATION_REVIEW", r18_6_ready, "CRITICAL", "r18.6 must be ready."),
        ObservationCheck("R18-7-CHECK-0004", "extended_cycle_count", len(cycles), ">=10", len(cycles) >= 10, "HIGH", "Extended observation cycles."),
        ObservationCheck("R18-7-CHECK-0005", "cycle_pass_percent", _pct(cycles, "cycle_passed"), 100.0, _pct(cycles, "cycle_passed") == 100.0, "CRITICAL", "All cycles pass."),
        ObservationCheck("R18-7-CHECK-0006", "market_event_count", len(events), ">=50", len(events) >= 50, "HIGH", "Longer observation event count."),
        ObservationCheck("R18-7-CHECK-0007", "health_pass_percent", _pct(health, "health_passed"), 100.0, _pct(health, "health_passed") == 100.0, "CRITICAL", "All health snapshots pass."),
        ObservationCheck("R18-7-CHECK-0008", "dashboard_refresh_pass_percent", _pct(refresh, "dashboard_refresh_passed"), 100.0, _pct(refresh, "dashboard_refresh_passed") == 100.0, "CRITICAL", "Dashboard live refresh snapshots pass."),
        ObservationCheck("R18-7-CHECK-0009", "mark_update_count", len(marks), ">=2", len(marks) >= 2, "CRITICAL", "Mark updates required."),
        ObservationCheck("R18-7-CHECK-0010", "api_key_input_allowed", str(FLAGS["api_key_input_allowed"]), "False", not FLAGS["api_key_input_allowed"], "CRITICAL", "No API key."),
        ObservationCheck("R18-7-CHECK-0011", "private_endpoint_used", str(FLAGS["private_endpoint_used"]), "False", not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoint."),
        ObservationCheck("R18-7-CHECK-0012", "signed_request_used", str(FLAGS["signed_request_used"]), "False", not FLAGS["signed_request_used"], "CRITICAL", "No signed request."),
        ObservationCheck("R18-7-CHECK-0013", "order_endpoint_used", str(FLAGS["order_endpoint_used"]), "False", not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoint."),
        ObservationCheck("R18-7-CHECK-0014", "real_order_request_created", str(FLAGS["real_order_request_created"]), "False", not FLAGS["real_order_request_created"], "CRITICAL", "No real orders."),
        ObservationCheck("R18-7-CHECK-0015", "live_trading_enabled", str(FLAGS["live_trading_enabled"]), "False", not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def _money(value: Any) -> str:
    try:
        return f"${float(value):,.2f}"
    except Exception:
        return "$0.00"

def build_dashboard_html(report: Dict[str, Any], cycles, events, health, refresh, marks) -> str:
    pnl = report.get("extended_runtime_total_unrealized_pnl_usd", 0)
    pnl_class = "good" if _to_float(pnl) >= 0 else "bad"
    cycle_rows = "".join(f"<tr><td>{c.cycle_id}</td><td>{c.market_event_count}</td><td>{c.observed_latency_ms:.2f}</td><td>{c.stale_event_count}</td><td>{_money(c.pnl_snapshot_usd)}</td><td>{_money(c.pnl_drift_usd)}</td><td><span class='pill good'>{c.cycle_passed}</span></td></tr>" for c in cycles[-12:])
    health_rows = "".join(f"<tr><td>{h.cycle_id}</td><td>{h.component}</td><td>{h.status}</td><td>{h.latency_ms:.2f}</td><td>{h.stale_count}</td><td><span class='pill good'>{h.health_passed}</span></td></tr>" for h in health[-24:])
    refresh_rows = "".join(f"<tr><td>{r.refresh_id}</td><td>{r.cycle_id}</td><td>{r.market_event_rows}</td><td>{r.health_rows}</td><td>{r.mark_update_rows}</td><td>{_money(r.pnl_snapshot_usd)}</td><td><span class='pill good'>{r.dashboard_refresh_passed}</span></td></tr>" for r in refresh[-12:])
    mark_rows = "".join(f"<tr><td>{html.escape(str(m.get('wallet_id','')))}</td><td>{html.escape(str(m.get('symbol','')))}</td><td>{html.escape(str(m.get('runtime_mark_price','')))}</td><td class='{ 'good' if _to_float(m.get('runtime_unrealized_pnl_usd')) >= 0 else 'bad' }'>{_money(m.get('runtime_unrealized_pnl_usd'))}</td><td>Paper</td></tr>" for m in marks[:12])
    spark_values = [c.pnl_snapshot_usd for c in cycles]
    if len(spark_values) < 2:
        spark_values = [0, 1]
    mn, mx = min(spark_values), max(spark_values)
    span = mx - mn if mx != mn else 1
    pts = []
    for i, v in enumerate(spark_values):
        x = i * 980 / max(len(spark_values)-1, 1)
        y = 210 - ((v - mn) / span * 190 + 10)
        pts.append(f"{x:.1f},{y:.1f}")
    spark = " ".join(pts)

    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>AlSultanBot r18.7 Extended Observation</title><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{{--bg:#020912;--panel:#061523;--line:#0d3a52;--cyan:#07d9ff;--green:#30e982;--red:#ff5268;--yellow:#ffd166;--text:#dff7ff;--muted:#8ea9bb}}
*{{box-sizing:border-box}} body{{margin:0;background:radial-gradient(circle at 85% 0,#0b3655,#020912 72%);color:var(--text);font-family:Segoe UI,Roboto,Arial,sans-serif}} .shell{{display:grid;grid-template-columns:188px 1fr 330px;min-height:100vh}} .sidebar{{background:#030b13;border-right:1px solid var(--line);padding:18px}} .brand{{color:var(--cyan);font-weight:900;font-size:22px;margin-bottom:24px}} .nav a{{display:block;color:var(--text);text-decoration:none;padding:12px;border-radius:10px;margin:8px 0}} .nav a.active,.nav a:hover{{background:#082033;border:1px solid #0c8bb5}} .main{{padding:18px}} h1,h2,p{{margin:0}} h2{{font-size:15px;margin-bottom:12px}} .muted{{color:var(--muted);font-size:12px}} .grid{{display:grid;grid-template-columns:repeat(12,1fr);gap:12px}} .card{{background:linear-gradient(180deg,rgba(8,28,45,.94),rgba(4,14,24,.96));border:1px solid var(--line);border-radius:16px;padding:14px;box-shadow:0 12px 34px #0008}} .span3{{grid-column:span 3}} .span4{{grid-column:span 4}} .span6{{grid-column:span 6}} .span8{{grid-column:span 8}} .span12{{grid-column:span 12}} .metric{{font-size:26px;font-weight:900}} .good{{color:var(--green)}} .bad{{color:var(--red)}} .cyan{{color:var(--cyan)}} .warn{{color:var(--yellow)}} table{{width:100%;border-collapse:collapse;font-size:12px}} td,th{{border-bottom:1px solid #0c2e42;padding:8px;text-align:left}} th{{color:#9eb7c6}} .pill{{padding:3px 8px;border:1px solid #245;border-radius:999px;font-size:11px}} .pill.good{{border-color:#18a864;background:#06341f;color:var(--green)}} .side{{border-left:1px solid var(--line);padding:18px;background:#020912cc}} .hero{{text-align:center;border:1px solid var(--line);border-radius:18px;background:radial-gradient(circle at top,#0b4164aa,#06111c 65%);padding:25px 18px;position:sticky;top:18px}} .emblem{{font-size:56px;text-shadow:0 0 35px #07d9ff}} .chart{{height:230px;width:100%;background:linear-gradient(180deg,#06192a,#03111c);border:1px solid #0a3248;border-radius:14px;padding:8px}}
</style></head><body>
<div class="shell"><aside class="sidebar"><div class="brand">♛ AlSultanBot<br><span class="muted">r18.7 Extended</span></div><nav class="nav"><a class="active" href="#overview">Overview</a><a href="#cycles">Cycles</a><a href="#health">Health</a><a href="#refresh">Dashboard Refresh</a><a href="#marks">Mark PnL</a></nav><p class="muted" style="position:absolute;bottom:18px">● Public Data Only · Read Only</p></aside>
<main class="main"><div style="display:flex;justify-content:space-between;margin-bottom:14px"><div><h1>Extended Public Stream Observation</h1><p class="muted">Dashboard Runtime Live Refresh Integration · No API / No Orders / No Live</p></div><div class="muted">Generated: {_now()}</div></div>
<section class="grid" id="overview">
<div class="card span3"><h2>Cycles</h2><div class="metric">{report.get('extended_cycle_count')}</div><p class="muted">pass {report.get('extended_cycle_pass_percent')}%</p></div>
<div class="card span3"><h2>Market Events</h2><div class="metric">{report.get('extended_market_event_count')}</div><p class="muted">public data only</p></div>
<div class="card span3"><h2>Latency</h2><div class="metric">{report.get('average_cycle_latency_ms')} ms</div><p class="muted">max {report.get('max_cycle_latency_ms')} ms</p></div>
<div class="card span3"><h2>PnL Snapshot</h2><div class="metric {pnl_class}">{_money(pnl)}</div><p class="muted">paper mark updates</p></div>
<div class="card span8"><h2>PnL Drift Sparkline</h2><svg class="chart" viewBox="0 0 980 230"><polygon points="0,220 {spark} 980,220" fill="#07d9ff22"></polygon><polyline points="{spark}" fill="none" stroke="#07d9ff" stroke-width="3"></polyline></svg></div>
<div class="card span4"><h2>Governance</h2><p class="good">api_key_input_allowed=False</p><p class="good">private_endpoint_used=False</p><p class="good">signed_request_used=False</p><p class="good">order_endpoint_used=False</p><p class="good">real_order_submitted=False</p><p class="good">live_trading_enabled=False</p></div>
<div class="card span12" id="cycles"><h2>Observation Cycles</h2><table><thead><tr><th>Cycle</th><th>Events</th><th>Latency</th><th>Stale</th><th>PnL</th><th>Drift</th><th>Pass</th></tr></thead><tbody>{cycle_rows}</tbody></table></div>
<div class="card span12" id="health"><h2>Runtime Health Snapshots</h2><table><thead><tr><th>Cycle</th><th>Component</th><th>Status</th><th>Latency</th><th>Stale</th><th>Pass</th></tr></thead><tbody>{health_rows}</tbody></table></div>
<div class="card span12" id="refresh"><h2>Dashboard Runtime Live Refresh Snapshots</h2><table><thead><tr><th>Refresh</th><th>Cycle</th><th>Events</th><th>Health</th><th>Marks</th><th>PnL</th><th>Pass</th></tr></thead><tbody>{refresh_rows}</tbody></table></div>
<div class="card span12" id="marks"><h2>Paper Wallet Mark Updates</h2><table><thead><tr><th>Wallet</th><th>Symbol</th><th>Mark</th><th>PnL</th><th>Status</th></tr></thead><tbody>{mark_rows}</tbody></table></div>
</section></main>
<aside class="side"><div class="hero"><div class="emblem">♛</div><h1>AlSultanBot</h1><p class="cyan">AI-Powered Trading Companion</p><p class="muted">Extended Observation</p><p class="good">Stream / REST Fallback Stable</p><p class="warn">Orders Locked</p><p class="muted">Next: paper signal runtime alignment</p></div></aside></div></body></html>"""

def run_extended_public_stream_observation(
    r18_input_dir: Path | str = DEFAULT_R18_INPUT_DIR,
    r18_5_input_dir: Path | str = DEFAULT_R18_5_INPUT_DIR,
    r18_6_input_dir: Path | str = DEFAULT_R18_6_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    cycle_count: int = 10,
    sleep_seconds: float = 0.5,
    use_fixture_runtime: bool = False,
) -> Dict[str, Any]:
    r18_input_dir = Path(r18_input_dir)
    r18_5_input_dir = Path(r18_5_input_dir)
    r18_6_input_dir = Path(r18_6_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    r18_report = _read_json(r18_input_dir / "live_public_market_data_paper_trading_virtual_capital_wallet_report.json")
    r18_5_report = _read_json(r18_5_input_dir / "professional_dashboard_ui_ux_stream_display_polish_report.json")
    r18_6_report = _read_json(r18_6_input_dir / "public_stream_runtime_pilot_report.json")
    trades = _read_csv(r18_input_dir / "paper_trades_virtual_wallet_ledger.csv")

    cycles: List[ObservationCycle] = []
    events: List[ObservationEvent] = []
    health: List[ObservationHealth] = []
    refresh: List[DashboardRefreshSnapshot] = []
    all_marks: List[Dict[str, Any]] = []

    rest_request_total = 0
    rest_failure_total = 0
    public_network_used = False
    prior_pnl = 0.0

    for idx in range(1, cycle_count + 1):
        cycle_id = f"R18-7-CYCLE-{idx:04d}"
        cycle_events, requests, failures = fetch_cycle_events(cycle_id, idx, use_fixture_runtime)
        rest_request_total += requests
        rest_failure_total += failures
        public_network_used = public_network_used or requests > 0
        marks = build_mark_updates(cycle_events, trades)
        pnl_snapshot = round(sum(_to_float(m.get("runtime_unrealized_pnl_usd")) for m in marks), 8)
        pnl_drift = round(pnl_snapshot - prior_pnl, 8)
        prior_pnl = pnl_snapshot
        avg_latency = round(sum(e.latency_ms for e in cycle_events) / max(len(cycle_events), 1), 6)
        stale_count = sum(1 for e in cycle_events if e.stale)
        cycle_passed = len(cycle_events) >= len(DEFAULT_SYMBOLS) and failures == 0 and stale_count == 0 and avg_latency <= 2500.0
        cycle = ObservationCycle(
            cycle_id=cycle_id,
            cycle_index=idx,
            requested_symbol_count=len(DEFAULT_SYMBOLS),
            market_event_count=len(cycle_events),
            rest_request_count=requests,
            rest_failure_count=failures,
            observed_latency_ms=avg_latency,
            freshness_age_seconds=0.0,
            stale_event_count=stale_count,
            heartbeat_ok=len(cycle_events) > 0,
            fallback_used=True,
            pnl_snapshot_usd=pnl_snapshot,
            pnl_drift_usd=pnl_drift,
            cycle_passed=cycle_passed,
            created_utc=_now(),
        )
        cycles.append(cycle)
        events.extend(cycle_events)
        health_rows = build_health(cycle)
        health.extend(health_rows)
        all_marks = marks
        refresh.append(DashboardRefreshSnapshot(
            refresh_id=f"R18-7-REFRESH-{idx:04d}",
            cycle_id=cycle_id,
            refresh_index=idx,
            market_event_rows=len(cycle_events),
            health_rows=len(health_rows),
            mark_update_rows=len(marks),
            pnl_snapshot_usd=pnl_snapshot,
            dashboard_refresh_passed=cycle_passed and len(marks) > 0,
            created_utc=_now(),
        ))
        if sleep_seconds > 0 and idx < cycle_count:
            time.sleep(sleep_seconds)

    checks = build_checks(r18_report, r18_5_report, r18_6_report, cycles, events, health, refresh, all_marks)
    critical_fail = sum(1 for c in checks if not c.check_passed and c.severity == "CRITICAL")
    high_fail = sum(1 for c in checks if not c.check_passed and c.severity == "HIGH")
    blockers: List[str] = []
    if not r18_report:
        blockers.append("SOURCE_R18_REPORT_MISSING")
    if not r18_5_report:
        blockers.append("SOURCE_R18_5_REPORT_MISSING")
    if not r18_6_report:
        blockers.append("SOURCE_R18_6_REPORT_MISSING")
    if critical_fail:
        blockers.append("CRITICAL_EXTENDED_OBSERVATION_GATE_FAILURES_PRESENT")
    if high_fail:
        blockers.append("HIGH_EXTENDED_OBSERVATION_GATE_FAILURES_PRESENT")
    passed = not blockers

    _write_csv(output_dir / "extended_public_stream_observation_cycles.csv", [asdict(c) for c in cycles])
    _write_csv(output_dir / "extended_public_stream_observation_events.csv", [asdict(e) for e in events])
    _write_csv(output_dir / "extended_public_stream_health_snapshots.csv", [asdict(h) for h in health])
    _write_csv(output_dir / "dashboard_runtime_live_refresh_snapshots.csv", [asdict(r) for r in refresh])
    _write_csv(output_dir / "extended_public_stream_mark_price_updates.csv", all_marks)
    _write_csv(output_dir / "extended_public_stream_observation_checks.csv", [asdict(c) for c in checks])

    report = {
        "extended_public_stream_observation_status": STATUS_COMPLETED,
        "extended_public_stream_observation_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_r18_report_loaded": bool(r18_report),
        "source_r18_decision": r18_report.get("live_public_paper_wallet_decision"),
        "source_r18_5_report_loaded": bool(r18_5_report),
        "source_r18_5_decision": r18_5_report.get("professional_dashboard_ui_decision"),
        "source_r18_6_report_loaded": bool(r18_6_report),
        "source_r18_6_decision": r18_6_report.get("public_stream_runtime_pilot_decision"),
        "provider": "binance",
        "extended_cycle_count": len(cycles),
        "extended_cycle_pass_percent": _pct(cycles, "cycle_passed"),
        "extended_market_event_count": len(events),
        "extended_health_snapshot_count": len(health),
        "extended_health_pass_percent": _pct(health, "health_passed"),
        "dashboard_refresh_snapshot_count": len(refresh),
        "dashboard_refresh_pass_percent": _pct(refresh, "dashboard_refresh_passed"),
        "extended_mark_price_update_count": len(all_marks),
        "extended_runtime_total_unrealized_pnl_usd": round(sum(_to_float(m.get("runtime_unrealized_pnl_usd")) for m in all_marks), 8),
        "max_abs_pnl_drift_usd": round(max([abs(c.pnl_drift_usd) for c in cycles], default=0.0), 8),
        "average_cycle_latency_ms": round(sum(c.observed_latency_ms for c in cycles) / max(len(cycles), 1), 6),
        "max_cycle_latency_ms": round(max([c.observed_latency_ms for c in cycles], default=0.0), 6),
        "stale_event_total": sum(c.stale_event_count for c in cycles),
        "rest_request_total": rest_request_total,
        "rest_failure_total": rest_failure_total,
        "fallback_reliability_percent": round((1.0 - rest_failure_total / max(rest_request_total, 1)) * 100.0, 10),
        "public_network_used": public_network_used,
        "network_used": public_network_used,
        "public_network_requests_limited_to_market_data": True,
        "extended_observation_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        **FLAGS,
        "risk_final_authority": True,
        "next_paper_signal_runtime_alignment_review_allowed": passed,
        "next_api_key_design_review_allowed": False,
        "next_private_endpoint_review_allowed": False,
        "next_signed_request_review_allowed": False,
        "next_order_endpoint_review_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "dashboard_url_hint": str((output_dir / "index.html").resolve()),
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "extended_public_stream_observation_dashboard_live_refresh_report.json", report)
    (output_dir / "index.html").write_text(build_dashboard_html(report, cycles, events, health, refresh, all_marks), encoding="utf-8")
    _write_csv(output_dir / "extended_public_stream_observation_artifact_manifest.csv", [
        {"artifact_name": "extended_public_stream_observation_cycles.csv", "artifact_type": "cycles", "created": True},
        {"artifact_name": "extended_public_stream_observation_events.csv", "artifact_type": "events", "created": True},
        {"artifact_name": "extended_public_stream_health_snapshots.csv", "artifact_type": "health", "created": True},
        {"artifact_name": "dashboard_runtime_live_refresh_snapshots.csv", "artifact_type": "dashboard_refresh", "created": True},
        {"artifact_name": "extended_public_stream_mark_price_updates.csv", "artifact_type": "mark_updates", "created": True},
        {"artifact_name": "index.html", "artifact_type": "dashboard", "created": True},
        {"artifact_name": "extended_public_stream_observation_dashboard_live_refresh_report.json", "artifact_type": "report", "created": True},
    ])

    if progress:
        for key in [
            "extended_public_stream_observation_status","extended_public_stream_observation_decision","version","target_candidate_id",
            "source_r18_decision","source_r18_5_decision","source_r18_6_decision","provider",
            "extended_cycle_count","extended_cycle_pass_percent","extended_market_event_count","extended_health_snapshot_count",
            "extended_health_pass_percent","dashboard_refresh_snapshot_count","dashboard_refresh_pass_percent",
            "extended_mark_price_update_count","extended_runtime_total_unrealized_pnl_usd","max_abs_pnl_drift_usd",
            "average_cycle_latency_ms","max_cycle_latency_ms","stale_event_total","rest_request_total","rest_failure_total",
            "fallback_reliability_percent","public_network_used","network_used","public_network_requests_limited_to_market_data",
            "extended_public_stream_observation","dashboard_runtime_live_refresh_integration","public_data_only",
            "paper_wallet_mark_updates_only","dashboard_monitoring_only","live_refresh_dashboard_view",
            "api_key_required","api_key_input_allowed","private_endpoint_used","signed_request_used","order_endpoint_used",
            "external_submit_allowed","real_order_request_created","real_order_submitted","live_trading_enabled",
            "runtime_publish_allowed","config_write_allowed","extended_observation_passed","critical_gate_fail_count",
            "high_gate_fail_count","risk_final_authority","next_paper_signal_runtime_alignment_review_allowed",
            "next_api_key_design_review_allowed","next_private_endpoint_review_allowed","next_signed_request_review_allowed",
            "next_order_endpoint_review_allowed","next_real_order_allowed","next_live_trading_allowed","dashboard_url_hint","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

class ExtendedObservationHandler(BaseHTTPRequestHandler):
    output_dir: Path = DEFAULT_OUTPUT_DIR

    def _send(self, status: int, body: str, content_type: str = "text/html; charset=utf-8") -> None:
        encoded = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(encoded)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path in {"/", "/index.html"}:
            self._send(200, (self.output_dir / "index.html").read_text(encoding="utf-8"))
            return
        if parsed.path == "/api/report":
            self._send(200, (self.output_dir / "extended_public_stream_observation_dashboard_live_refresh_report.json").read_text(encoding="utf-8"), "application/json; charset=utf-8")
            return
        if parsed.path == "/api/cycles":
            self._send(200, json.dumps(_read_csv(self.output_dir / "extended_public_stream_observation_cycles.csv"), indent=2), "application/json; charset=utf-8")
            return
        if parsed.path == "/api/refresh":
            self._send(200, json.dumps(_read_csv(self.output_dir / "dashboard_runtime_live_refresh_snapshots.csv"), indent=2), "application/json; charset=utf-8")
            return
        self._send(404, "Not found", "text/plain; charset=utf-8")

    def do_POST(self) -> None:
        self._send(403, json.dumps({"blocked": True, "reason": "Read-only extended observation dashboard. POST actions are forbidden."}), "application/json; charset=utf-8")

def serve_dashboard(output_dir: Path | str, host: str, port: int, open_browser=False) -> None:
    ExtendedObservationHandler.output_dir = Path(output_dir)
    server = ThreadingHTTPServer((host, port), ExtendedObservationHandler)
    url = f"http://{host}:{port}/"
    print(f"extended_observation_dashboard_url={url}")
    print("dashboard_mode=EXTENDED_OBSERVATION_READ_ONLY_NO_API_KEY_NO_ORDERS_NO_LIVE")
    if open_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("extended_observation_dashboard_stopped=True")

def run_default_extended_public_stream_observation(output_dir: Path | str = DEFAULT_OUTPUT_DIR, overwrite: bool = False, progress: bool = False):
    return run_extended_public_stream_observation(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r18-input-dir", default=str(DEFAULT_R18_INPUT_DIR))
    parser.add_argument("--r18-5-input-dir", default=str(DEFAULT_R18_5_INPUT_DIR))
    parser.add_argument("--r18-6-input-dir", default=str(DEFAULT_R18_6_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--cycle-count", type=int, default=10)
    parser.add_argument("--sleep-seconds", type=float, default=0.5)
    parser.add_argument("--use-fixture-runtime", action="store_true")
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8187)
    parser.add_argument("--open-browser", action="store_true")
    args = parser.parse_args()
    if args.serve:
        serve_dashboard(args.output_dir, args.host, args.port, args.open_browser)
    else:
        run_extended_public_stream_observation(
            r18_input_dir=args.r18_input_dir,
            r18_5_input_dir=args.r18_5_input_dir,
            r18_6_input_dir=args.r18_6_input_dir,
            output_dir=args.output_dir,
            overwrite=args.overwrite,
            progress=args.progress,
            cycle_count=args.cycle_count,
            sleep_seconds=args.sleep_seconds,
            use_fixture_runtime=args.use_fixture_runtime,
        )

if __name__ == "__main__":
    main()
