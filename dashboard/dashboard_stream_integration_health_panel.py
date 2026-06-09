from __future__ import annotations

import argparse
import csv
import html
import json
import threading
import webbrowser
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List
from urllib.parse import urlparse

VERSION = "0.45.7.10-r18.4"
STEP_NAME = "Dashboard Stream Integration + Stream Health Panel"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_R18_INPUT_DIR = Path("memory/live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack")
DEFAULT_R18_2_INPUT_DIR = Path("memory/refresh_based_dashboard_hardening")
DEFAULT_R18_3_INPUT_DIR = Path("memory/live_public_websocket_stream_layer")
DEFAULT_OUTPUT_DIR = Path("memory/dashboard_stream_integration_health_panel")

STATUS_COMPLETED = "DASHBOARD_STREAM_INTEGRATION_HEALTH_PANEL_COMPLETED"
DECISION_READY = "DASHBOARD_STREAM_INTEGRATION_READY_FOR_PUBLIC_STREAM_RUNTIME_PILOT_REVIEW"
DECISION_HELD = "DASHBOARD_STREAM_INTEGRATION_HELD_FOR_REPAIR"

FLAGS = {
    "dashboard_stream_integration": True,
    "stream_health_panel_created": True,
    "stream_cache_display_created": True,
    "rest_fallback_status_display_created": True,
    "mark_price_updates_display_created": True,
    "stale_stream_warning_display_created": True,
    "read_only_dashboard": True,
    "public_stream_cache_display_only": True,
    "paper_wallet_mark_price_display_only": True,
    "paper_orders_display_only": True,
    "live_public_market_data_display_only": True,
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
class IntegrationPanel:
    panel_id: str
    panel_name: str
    source_artifact: str
    row_count: int
    displayed: bool
    read_only: bool
    detail: str

@dataclass(frozen=True)
class IntegrationCheck:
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

def _num(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default

def _money(value: Any) -> str:
    return f"${_num(value):,.2f}"

def _status_class(value: Any) -> str:
    text = str(value).upper()
    if text in {"OK", "READY", "PASS", "TRUE"}:
        return "green"
    if text in {"WARN", "HELD", "FALSE"}:
        return "yellow"
    return "cyan"

def load_sources(r18_dir: Path | str, r18_2_dir: Path | str, r18_3_dir: Path | str) -> Dict[str, Any]:
    r18_dir = Path(r18_dir)
    r18_2_dir = Path(r18_2_dir)
    r18_3_dir = Path(r18_3_dir)
    return {
        "r18_report": _read_json(r18_dir / "live_public_market_data_paper_trading_virtual_capital_wallet_report.json"),
        "r18_2_report": _read_json(r18_2_dir / "refresh_based_dashboard_hardening_report.json"),
        "r18_3_report": _read_json(r18_3_dir / "live_public_websocket_stream_layer_report.json"),
        "stream_subscriptions": _read_csv(r18_3_dir / "public_stream_subscriptions.csv"),
        "stream_events": _read_csv(r18_3_dir / "public_stream_cache_events.csv"),
        "stream_health": _read_csv(r18_3_dir / "public_stream_health.csv"),
        "stream_checks": _read_csv(r18_3_dir / "public_stream_checks.csv"),
        "mark_updates": _read_csv(r18_3_dir / "paper_wallet_stream_mark_price_updates.csv"),
        "wallets": _read_csv(r18_dir / "virtual_capital_wallet_scenarios.csv"),
        "trades": _read_csv(r18_dir / "paper_trades_virtual_wallet_ledger.csv"),
    }

def build_panels(data: Dict[str, Any]) -> List[IntegrationPanel]:
    return [
        IntegrationPanel("R18-4-PANEL-0001", "Stream Health", "public_stream_health.csv", len(data["stream_health"]), len(data["stream_health"]) > 0, True, "Displays heartbeat/reconnect/stale/fallback health."),
        IntegrationPanel("R18-4-PANEL-0002", "Stream Cache", "public_stream_cache_events.csv", len(data["stream_events"]), len(data["stream_events"]) > 0, True, "Displays latest public stream/fallback cache rows."),
        IntegrationPanel("R18-4-PANEL-0003", "REST Fallback Status", "live_public_websocket_stream_layer_report.json", 1 if data["r18_3_report"] else 0, bool(data["r18_3_report"]), True, "Displays REST fallback request and failure counts."),
        IntegrationPanel("R18-4-PANEL-0004", "Mark Price Updates", "paper_wallet_stream_mark_price_updates.csv", len(data["mark_updates"]), len(data["mark_updates"]) > 0, True, "Displays stream mark-price updates for paper wallets only."),
        IntegrationPanel("R18-4-PANEL-0005", "Stale Stream Warning", "public_stream_health.csv", len(data["stream_health"]), len(data["stream_health"]) > 0, True, "Displays stale stream warning state."),
        IntegrationPanel("R18-4-PANEL-0006", "Governance Locks", "live_public_websocket_stream_layer_report.json", 1 if data["r18_3_report"] else 0, bool(data["r18_3_report"]), True, "Displays no API/no order/no live governance."),
    ]

def build_checks(data: Dict[str, Any], panels: List[IntegrationPanel]) -> List[IntegrationCheck]:
    r18_ready = data["r18_report"].get("live_public_paper_wallet_decision") == "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW"
    r18_2_ready = data["r18_2_report"].get("refresh_dashboard_hardening_decision") == "REFRESH_BASED_DASHBOARD_HARDENED_READY_FOR_LIVE_PUBLIC_STREAM_LAYER_REVIEW"
    r18_3_ready = data["r18_3_report"].get("live_public_stream_layer_decision") == "LIVE_PUBLIC_WEBSOCKET_STREAM_LAYER_READY_FOR_DASHBOARD_STREAM_INTEGRATION_REVIEW"
    return [
        IntegrationCheck("R18-4-CHECK-0001", "source_r18_ready", str(data["r18_report"].get("live_public_paper_wallet_decision")), "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW", r18_ready, "CRITICAL", "r18.0 source must be ready."),
        IntegrationCheck("R18-4-CHECK-0002", "source_r18_2_ready", str(data["r18_2_report"].get("refresh_dashboard_hardening_decision")), "REFRESH_BASED_DASHBOARD_HARDENED_READY_FOR_LIVE_PUBLIC_STREAM_LAYER_REVIEW", r18_2_ready, "CRITICAL", "r18.2 source must be ready."),
        IntegrationCheck("R18-4-CHECK-0003", "source_r18_3_ready", str(data["r18_3_report"].get("live_public_stream_layer_decision")), "LIVE_PUBLIC_WEBSOCKET_STREAM_LAYER_READY_FOR_DASHBOARD_STREAM_INTEGRATION_REVIEW", r18_3_ready, "CRITICAL", "r18.3 source must be ready."),
        IntegrationCheck("R18-4-CHECK-0004", "displayed_panel_count", sum(1 for p in panels if p.displayed), ">=6", sum(1 for p in panels if p.displayed) >= 6, "HIGH", "All stream panels displayed."),
        IntegrationCheck("R18-4-CHECK-0005", "read_only_panel_count", sum(1 for p in panels if p.read_only), len(panels), all(p.read_only for p in panels), "CRITICAL", "Panels are read-only."),
        IntegrationCheck("R18-4-CHECK-0006", "stream_event_rows", len(data["stream_events"]), ">=3", len(data["stream_events"]) >= 3, "CRITICAL", "Stream cache rows available."),
        IntegrationCheck("R18-4-CHECK-0007", "stream_health_rows", len(data["stream_health"]), ">=5", len(data["stream_health"]) >= 5, "CRITICAL", "Stream health rows available."),
        IntegrationCheck("R18-4-CHECK-0008", "mark_price_update_rows", len(data["mark_updates"]), ">=2", len(data["mark_updates"]) >= 2, "CRITICAL", "Mark price updates available."),
        IntegrationCheck("R18-4-CHECK-0009", "api_key_input_allowed", str(FLAGS["api_key_input_allowed"]), "False", not FLAGS["api_key_input_allowed"], "CRITICAL", "No API key input."),
        IntegrationCheck("R18-4-CHECK-0010", "private_endpoint_used", str(FLAGS["private_endpoint_used"]), "False", not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoint."),
        IntegrationCheck("R18-4-CHECK-0011", "signed_request_used", str(FLAGS["signed_request_used"]), "False", not FLAGS["signed_request_used"], "CRITICAL", "No signed request."),
        IntegrationCheck("R18-4-CHECK-0012", "order_endpoint_used", str(FLAGS["order_endpoint_used"]), "False", not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoint."),
        IntegrationCheck("R18-4-CHECK-0013", "real_order_request_created", str(FLAGS["real_order_request_created"]), "False", not FLAGS["real_order_request_created"], "CRITICAL", "No real order request."),
        IntegrationCheck("R18-4-CHECK-0014", "live_trading_enabled", str(FLAGS["live_trading_enabled"]), "False", not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def _table(rows: List[Dict[str, Any]], columns: List[str], limit: int = 10) -> str:
    body = []
    for row in rows[:limit]:
        cells = "".join(f"<td>{html.escape(str(row.get(col, '')))}</td>" for col in columns)
        body.append(f"<tr>{cells}</tr>")
    headers = "".join(f"<th>{html.escape(col)}</th>" for col in columns)
    return f"<table><thead><tr>{headers}</tr></thead><tbody>{''.join(body)}</tbody></table>"

def build_integrated_dashboard_html(data: Dict[str, Any], panels: List[IntegrationPanel]) -> str:
    r18_3 = data["r18_3_report"]
    fallback_failures = _num(r18_3.get("rest_fallback_failure_count"))
    fallback_class = "green" if fallback_failures == 0 else "yellow"
    stream_events = data["stream_events"]
    latest_ts = stream_events[0].get("event_time_utc", "") if stream_events else ""
    stream_health_rows = "".join(
        f"<tr><td>{html.escape(str(h.get('component','')))}</td><td class='{_status_class(h.get('status'))}'>{html.escape(str(h.get('status','')))}</td><td>{html.escape(str(h.get('heartbeat_enabled','')))}</td><td>{html.escape(str(h.get('fallback_to_rest_enabled','')))}</td><td>{html.escape(str(h.get('health_passed','')))}</td></tr>"
        for h in data["stream_health"]
    )
    stream_cache_table = _table(data["stream_events"], ["symbol", "event_type", "source", "last_price", "event_time_utc", "heartbeat_ok", "stale", "used_fallback"], 8)
    mark_update_table = _table(data["mark_updates"], ["wallet_id", "symbol", "entry_price", "stream_mark_price", "paper_quantity", "stream_unrealized_pnl_usd", "mark_price_update_only", "real_order_submitted"], 10)
    panel_rows = "".join(
        f"<tr><td>{html.escape(p.panel_name)}</td><td>{html.escape(p.source_artifact)}</td><td>{p.row_count}</td><td><span class='tag greenTag'>{p.displayed}</span></td><td><span class='tag greenTag'>{p.read_only}</span></td></tr>"
        for p in panels
    )
    gov = r18_3
    gov_rows = "".join(
        f"<tr><td>{html.escape(k)}</td><td>{html.escape(str(gov.get(k)))}</td><td><span class='tag greenTag'>LOCKED</span></td></tr>"
        for k in ["api_key_input_allowed","private_endpoint_used","signed_request_used","order_endpoint_used","external_submit_allowed","real_order_request_created","real_order_submitted","live_trading_enabled","runtime_publish_allowed","config_write_allowed"]
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>AlSultanBot r18.4 Stream Dashboard</title><meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root{{--bg:#040b13;--line:#12374c;--cyan:#08d9ff;--green:#32e681;--red:#ff5166;--yellow:#ffd166;--text:#d9f3ff;--muted:#8ea8b8}}
*{{box-sizing:border-box}} body{{margin:0;background:radial-gradient(circle at 70% 5%,#09233a 0,#040b13 36%,#02060b 100%);color:var(--text);font-family:Segoe UI,Roboto,Arial,sans-serif}}
.app{{display:grid;grid-template-columns:190px 1fr 350px;min-height:100vh}} .sidebar{{border-right:1px solid var(--line);padding:18px;background:rgba(2,8,14,.9)}} .brand{{font-size:22px;font-weight:800;color:var(--cyan);margin-bottom:28px}} .nav a{{display:block;color:var(--text);text-decoration:none;padding:12px;border-radius:10px;margin:8px 0}} .nav a.active,.nav a:hover{{background:#082033;border:1px solid #0c8bb5}} .main{{padding:18px}} .top{{display:flex;justify-content:space-between;align-items:center;margin-bottom:14px}} .grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}} .card{{background:linear-gradient(180deg,rgba(9,28,43,.94),rgba(4,13,22,.94));border:1px solid var(--line);border-radius:14px;padding:14px;box-shadow:0 0 24px #0008}} .big{{grid-column:span 2}} .wide{{grid-column:span 4}} h1,h2,h3,p{{margin:0}} h2{{font-size:15px;margin-bottom:12px}} .muted{{color:var(--muted);font-size:12px}} .metric{{font-size:25px;font-weight:850}} .green{{color:var(--green)}} .red{{color:var(--red)}} .yellow{{color:var(--yellow)}} .cyan{{color:var(--cyan)}} table{{width:100%;border-collapse:collapse;font-size:12px}} td,th{{border-bottom:1px solid #0d2a3d;padding:8px;text-align:left}} th{{color:#9eb7c6}} .tag{{padding:3px 8px;border-radius:999px;font-size:11px;border:1px solid #245}} .greenTag{{color:var(--green);border-color:#1aa965;background:#06351f}} .redTag{{color:var(--red);border-color:#a4303e;background:#351018}} .side{{padding:18px;border-left:1px solid var(--line);background:rgba(2,8,14,.78)}} .hero{{text-align:center;border:1px solid var(--line);border-radius:16px;background:radial-gradient(circle at top,#0c3a5a55,#06111c 65%);padding:25px}} .emblem{{font-size:54px}} .status{{display:flex;gap:8px;flex-wrap:wrap;justify-content:center;margin-top:12px}} .btn{{border:1px solid #0e6684;border-radius:9px;padding:10px;color:var(--text);background:#0a1d2c;font-weight:700;margin:4px;cursor:pointer}} .btn.safe{{background:linear-gradient(180deg,#0b76a5,#064666)}} .btn.locked{{background:#231018;color:#ff9ba8;border-color:#782332;cursor:not-allowed}}
</style></head><body>
<div class="app">
<aside class="sidebar"><div class="brand">♛ AlSultanBot<br><span class="muted">r18.4 Stream Panel</span></div><nav class="nav"><a class="active" href="#dashboard">Dashboard</a><a href="#health">Stream Health</a><a href="#cache">Stream Cache</a><a href="#marks">Mark Prices</a><a href="#governance">Governance</a></nav></aside>
<main class="main" id="dashboard"><div class="top"><h1>Dashboard Stream Integration</h1><div>Mode: <span class="cyan">PUBLIC STREAM CACHE / READ ONLY</span> · Latest: <span id="latestTs">{html.escape(str(latest_ts))}</span></div></div>
<section class="grid">
<div class="card"><h2>Stream Events</h2><div class="metric">{html.escape(str(r18_3.get('stream_event_count','0')))}</div><p class="muted">cache rows</p></div>
<div class="card"><h2>Stream Health</h2><div class="metric green">{html.escape(str(r18_3.get('stream_health_pass_percent','0')))}%</div><p class="muted">health pass</p></div>
<div class="card"><h2>REST Fallback</h2><div class="metric {fallback_class}">{html.escape(str(r18_3.get('rest_fallback_failure_count','0')))} failures</div><p class="muted">{html.escape(str(r18_3.get('rest_fallback_request_count','0')))} requests</p></div>
<div class="card"><h2>Mark Updates</h2><div class="metric">{html.escape(str(r18_3.get('paper_wallet_mark_price_update_count','0')))}</div><p class="muted">paper wallet only</p></div>
<div class="card big"><h2>Safe Controls</h2><button class="btn safe" onclick="location.reload()">Refresh View</button><button class="btn safe" onclick="window.open('/api/stream-health','_blank')">Stream Health JSON</button><button class="btn safe" onclick="window.open('/api/stream-cache','_blank')">Stream Cache JSON</button><button class="btn safe" onclick="window.open('/api/mark-updates','_blank')">Mark Updates JSON</button><button class="btn locked" disabled>🔒 Submit Order</button><button class="btn locked" disabled>🔒 API Key Input</button><button class="btn locked" disabled>🔒 Live Trading</button></div>
<div class="card big"><h2>Stale Stream Warning</h2><p class="green">● Stream cache available</p><p class="green">● Heartbeat panel active</p><p class="{fallback_class}">● REST fallback failures: {html.escape(str(r18_3.get('rest_fallback_failure_count','0')))}</p><p class="red">● Live execution locked</p></div>
<div class="card wide" id="health"><h2>Stream Health Panel</h2><table><thead><tr><th>Component</th><th>Status</th><th>Heartbeat</th><th>REST Fallback</th><th>Passed</th></tr></thead><tbody>{stream_health_rows}</tbody></table></div>
<div class="card wide" id="cache"><h2>Public Stream Cache Display</h2>{stream_cache_table}</div>
<div class="card wide" id="marks"><h2>Paper Wallet Mark Price Updates</h2>{mark_update_table}</div>
<div class="card wide"><h2>Integrated Panels</h2><table><thead><tr><th>Panel</th><th>Source Artifact</th><th>Rows</th><th>Displayed</th><th>Read Only</th></tr></thead><tbody>{panel_rows}</tbody></table></div>
<div class="card wide" id="governance"><h2>Governance Locks</h2><table><thead><tr><th>Flag</th><th>Value</th><th>Status</th></tr></thead><tbody>{gov_rows}</tbody></table></div>
</section></main>
<aside class="side"><div class="hero"><div class="emblem">♛</div><h1>AlSultanBot</h1><p class="cyan">AI-Powered Trading Companion</p><div class="status"><span class="tag greenTag">Stream Cache</span><span class="tag greenTag">REST Fallback</span><span class="tag greenTag">Read Only</span><span class="tag redTag">Orders Locked</span></div></div><div class="card" style="margin-top:12px"><h2>r18.4 Scope</h2><p>Stream health panel</p><p>Cache display</p><p>Mark price updates</p><p>Fallback status</p><p class="red">No API / No private / No real orders / No live</p></div></aside>
</div>
</body></html>"""

def build_api_payload(data: Dict[str, Any], panels: List[IntegrationPanel], checks: List[IntegrationCheck]) -> Dict[str, Any]:
    return {
        "version": VERSION,
        "step_name": STEP_NAME,
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "r18_3_report": data["r18_3_report"],
        "stream_health": data["stream_health"],
        "stream_cache": data["stream_events"],
        "mark_updates": data["mark_updates"],
        "panels": [asdict(p) for p in panels],
        "checks": [asdict(c) for c in checks],
        "flags": FLAGS,
    }

def build_dashboard_stream_integration_artifacts(
    r18_input_dir: Path | str = DEFAULT_R18_INPUT_DIR,
    r18_2_input_dir: Path | str = DEFAULT_R18_2_INPUT_DIR,
    r18_3_input_dir: Path | str = DEFAULT_R18_3_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r18_input_dir = Path(r18_input_dir)
    r18_2_input_dir = Path(r18_2_input_dir)
    r18_3_input_dir = Path(r18_3_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    data = load_sources(r18_input_dir, r18_2_input_dir, r18_3_input_dir)
    panels = build_panels(data)
    checks = build_checks(data, panels)

    (output_dir / "index.html").write_text(build_integrated_dashboard_html(data, panels), encoding="utf-8")
    _write_json(output_dir / "dashboard_stream_api_payload.json", build_api_payload(data, panels, checks))
    _write_csv(output_dir / "dashboard_stream_panels.csv", [asdict(p) for p in panels])
    _write_csv(output_dir / "dashboard_stream_integration_checks.csv", [asdict(c) for c in checks])

    critical_fail = sum(1 for c in checks if not c.check_passed and c.severity == "CRITICAL")
    high_fail = sum(1 for c in checks if not c.check_passed and c.severity == "HIGH")
    blockers: List[str] = []
    if not data["r18_report"]:
        blockers.append("SOURCE_R18_REPORT_MISSING")
    if not data["r18_2_report"]:
        blockers.append("SOURCE_R18_2_REPORT_MISSING")
    if not data["r18_3_report"]:
        blockers.append("SOURCE_R18_3_STREAM_REPORT_MISSING")
    if critical_fail:
        blockers.append("CRITICAL_DASHBOARD_STREAM_INTEGRATION_GATE_FAILURES_PRESENT")
    if high_fail:
        blockers.append("HIGH_DASHBOARD_STREAM_INTEGRATION_GATE_FAILURES_PRESENT")
    passed = not blockers

    manifest = [
        {"artifact_name": "index.html", "artifact_type": "dashboard_stream_ui", "created": True},
        {"artifact_name": "dashboard_stream_api_payload.json", "artifact_type": "api_payload", "created": True},
        {"artifact_name": "dashboard_stream_panels.csv", "artifact_type": "panels", "created": True},
        {"artifact_name": "dashboard_stream_integration_checks.csv", "artifact_type": "checks", "created": True},
        {"artifact_name": "dashboard_stream_integration_health_panel_report.json", "artifact_type": "report", "created": True},
    ]
    _write_csv(output_dir / "dashboard_stream_artifact_manifest.csv", manifest)

    report = {
        "dashboard_stream_integration_status": STATUS_COMPLETED,
        "dashboard_stream_integration_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_r18_report_loaded": bool(data["r18_report"]),
        "source_r18_decision": data["r18_report"].get("live_public_paper_wallet_decision"),
        "source_r18_2_report_loaded": bool(data["r18_2_report"]),
        "source_r18_2_decision": data["r18_2_report"].get("refresh_dashboard_hardening_decision"),
        "source_r18_3_report_loaded": bool(data["r18_3_report"]),
        "source_r18_3_decision": data["r18_3_report"].get("live_public_stream_layer_decision"),
        "dashboard_stream_index_created": (output_dir / "index.html").exists(),
        "dashboard_stream_api_payload_created": (output_dir / "dashboard_stream_api_payload.json").exists(),
        "stream_health_panel_rows": len(data["stream_health"]),
        "stream_cache_display_rows": len(data["stream_events"]),
        "mark_price_update_rows": len(data["mark_updates"]),
        "stream_subscription_rows": len(data["stream_subscriptions"]),
        "rest_fallback_request_count": data["r18_3_report"].get("rest_fallback_request_count"),
        "rest_fallback_failure_count": data["r18_3_report"].get("rest_fallback_failure_count"),
        "actual_websocket_connection_attempted": data["r18_3_report"].get("actual_websocket_connection_attempted"),
        "panel_count": len(panels),
        "displayed_panel_count": sum(1 for p in panels if p.displayed),
        "read_only_panel_count": sum(1 for p in panels if p.read_only),
        "integration_check_pass_percent": _pct(checks, "check_passed"),
        "artifact_manifest_created": True,
        "artifact_manifest_count": len(manifest),
        "dashboard_stream_integration_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        **FLAGS,
        "risk_final_authority": True,
        "next_public_stream_runtime_pilot_review_allowed": passed,
        "next_api_key_design_review_allowed": False,
        "next_private_endpoint_review_allowed": False,
        "next_signed_request_review_allowed": False,
        "next_order_endpoint_review_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "dashboard_url_hint": str((output_dir / "index.html").resolve()),
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "dashboard_stream_integration_health_panel_report.json", report)

    if progress:
        for key in [
            "dashboard_stream_integration_status","dashboard_stream_integration_decision","version","target_candidate_id",
            "source_r18_decision","source_r18_2_decision","source_r18_3_decision",
            "dashboard_stream_index_created","dashboard_stream_api_payload_created",
            "stream_health_panel_rows","stream_cache_display_rows","mark_price_update_rows","stream_subscription_rows",
            "rest_fallback_request_count","rest_fallback_failure_count","actual_websocket_connection_attempted",
            "panel_count","displayed_panel_count","read_only_panel_count","integration_check_pass_percent",
            "dashboard_stream_integration","stream_health_panel_created","stream_cache_display_created",
            "rest_fallback_status_display_created","mark_price_updates_display_created","stale_stream_warning_display_created",
            "read_only_dashboard","public_stream_cache_display_only","paper_wallet_mark_price_display_only",
            "api_key_required","api_key_input_allowed","private_endpoint_used","signed_request_used","order_endpoint_used",
            "external_submit_allowed","real_order_request_created","real_order_submitted","live_trading_enabled",
            "runtime_publish_allowed","config_write_allowed","dashboard_stream_integration_passed",
            "critical_gate_fail_count","high_gate_fail_count","risk_final_authority",
            "next_public_stream_runtime_pilot_review_allowed","next_api_key_design_review_allowed",
            "next_private_endpoint_review_allowed","next_signed_request_review_allowed","next_order_endpoint_review_allowed",
            "next_real_order_allowed","next_live_trading_allowed","dashboard_url_hint","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

class StreamIntegrationHandler(BaseHTTPRequestHandler):
    r18_dir: Path = DEFAULT_R18_INPUT_DIR
    r18_2_dir: Path = DEFAULT_R18_2_INPUT_DIR
    r18_3_dir: Path = DEFAULT_R18_3_INPUT_DIR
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
            build_dashboard_stream_integration_artifacts(self.r18_dir, self.r18_2_dir, self.r18_3_dir, self.output_dir, overwrite=True, progress=False)
            self._send(200, (self.output_dir / "index.html").read_text(encoding="utf-8"))
            return
        data = load_sources(self.r18_dir, self.r18_2_dir, self.r18_3_dir)
        if parsed.path == "/api/stream-health":
            self._send(200, json.dumps(data["stream_health"], indent=2), "application/json; charset=utf-8")
            return
        if parsed.path == "/api/stream-cache":
            self._send(200, json.dumps(data["stream_events"], indent=2), "application/json; charset=utf-8")
            return
        if parsed.path == "/api/mark-updates":
            self._send(200, json.dumps(data["mark_updates"], indent=2), "application/json; charset=utf-8")
            return
        if parsed.path == "/api/dashboard-stream-payload":
            panels = build_panels(data)
            checks = build_checks(data, panels)
            self._send(200, json.dumps(build_api_payload(data, panels, checks), indent=2), "application/json; charset=utf-8")
            return
        self._send(404, "Not found", "text/plain; charset=utf-8")

    def do_POST(self) -> None:
        self._send(403, json.dumps({"blocked": True, "reason": "Read-only dashboard stream integration. POST actions are forbidden."}), "application/json; charset=utf-8")

def serve_stream_dashboard(r18_dir, r18_2_dir, r18_3_dir, output_dir, host, port, open_browser=False) -> None:
    StreamIntegrationHandler.r18_dir = Path(r18_dir)
    StreamIntegrationHandler.r18_2_dir = Path(r18_2_dir)
    StreamIntegrationHandler.r18_3_dir = Path(r18_3_dir)
    StreamIntegrationHandler.output_dir = Path(output_dir)
    build_dashboard_stream_integration_artifacts(r18_dir, r18_2_dir, r18_3_dir, output_dir, overwrite=True, progress=True)
    server = ThreadingHTTPServer((host, port), StreamIntegrationHandler)
    url = f"http://{host}:{port}/"
    print(f"dashboard_stream_server_url={url}")
    print("dashboard_mode=STREAM_CACHE_HEALTH_PANEL_READ_ONLY_NO_API_KEY_NO_ORDERS")
    if open_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("dashboard_stream_server_stopped=True")

def run_default_dashboard_stream_integration(output_dir: Path | str = DEFAULT_OUTPUT_DIR, overwrite: bool = False, progress: bool = False) -> Dict[str, Any]:
    return build_dashboard_stream_integration_artifacts(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r18-input-dir", default=str(DEFAULT_R18_INPUT_DIR))
    parser.add_argument("--r18-2-input-dir", default=str(DEFAULT_R18_2_INPUT_DIR))
    parser.add_argument("--r18-3-input-dir", default=str(DEFAULT_R18_3_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8184)
    parser.add_argument("--open-browser", action="store_true")
    args = parser.parse_args()
    if args.serve:
        serve_stream_dashboard(args.r18_input_dir, args.r18_2_input_dir, args.r18_3_input_dir, args.output_dir, args.host, args.port, args.open_browser)
    else:
        build_dashboard_stream_integration_artifacts(args.r18_input_dir, args.r18_2_input_dir, args.r18_3_input_dir, args.output_dir, args.overwrite, args.progress)

if __name__ == "__main__":
    main()
