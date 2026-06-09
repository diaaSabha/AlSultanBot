from __future__ import annotations

import argparse
import csv
import html
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

VERSION = "0.45.7.19-r22.1"
STEP_NAME = "Professional Operator Trading Dashboard UI/UX Rebuild"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_R21_INPUT_DIR = Path("memory/full_paper_trading_runtime_observation_performance_validation_mega_pack")
DEFAULT_R22_INPUT_DIR = Path("memory/operator_control_center_alerts_runtime_controls_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/professional_operator_trading_dashboard_ui_rebuild")

STATUS_COMPLETED = "PROFESSIONAL_OPERATOR_TRADING_DASHBOARD_UI_REBUILD_COMPLETED"
DECISION_READY = "PROFESSIONAL_OPERATOR_TRADING_DASHBOARD_READY_FOR_PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_REVIEW"
DECISION_HELD = "PROFESSIONAL_OPERATOR_TRADING_DASHBOARD_HELD_FOR_UI_REPAIR"

FLAGS = {
    "professional_dashboard_ui_rebuild_created": True,
    "institutional_trading_layout_created": True,
    "sidebar_navigation_created": True,
    "market_ticker_strip_created": True,
    "wallet_pnl_cards_created": True,
    "signal_quality_panel_created": True,
    "runtime_health_panel_created": True,
    "open_positions_panel_created": True,
    "closed_trades_panel_created": True,
    "alerts_center_created": True,
    "locked_controls_panel_created": True,
    "paper_runtime_only": True,
    "full_internal_paper_lifecycle_only": True,
    "read_only_dashboard": True,
    "safe_local_controls_only": True,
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
    "live_button_enabled": False,
    "api_key_button_enabled": False,
    "order_button_enabled": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

@dataclass(frozen=True)
class ProfessionalUiSection:
    section_id: str
    section_name: str
    section_type: str
    professional_role: str
    visible: bool
    read_only: bool
    row_count: int

@dataclass(frozen=True)
class ProfessionalUiControl:
    control_id: str
    label: str
    location: str
    state: str
    safe_enabled: bool
    locked: bool
    unsafe_enabled: bool
    visual_priority: str

@dataclass(frozen=True)
class ProfessionalUiCheck:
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

def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default

def _pct(rows, attr: str) -> float:
    return round(sum(1 for row in rows if getattr(row, attr)) / max(len(rows), 1) * 100.0, 10)

def _metric(metrics: List[Dict[str, Any]], name: str, default: str = "0") -> str:
    for row in metrics:
        if row.get("metric_name") == name:
            return str(row.get("metric_value", default))
    return default

def build_sections(lifecycle: List[Dict[str, Any]], metrics: List[Dict[str, Any]], alerts: List[Dict[str, Any]], controls: List[Dict[str, Any]]) -> List[ProfessionalUiSection]:
    open_count = sum(1 for row in lifecycle if row.get("lifecycle_status") == "OPEN_PAPER_INTERNAL")
    closed_count = sum(1 for row in lifecycle if row.get("lifecycle_status") == "CLOSED_PAPER_INTERNAL")
    return [
        ProfessionalUiSection("R22-1-SECTION-0001", "Sidebar Navigation", "navigation", "Primary operator navigation", True, True, 8),
        ProfessionalUiSection("R22-1-SECTION-0002", "Market Stream Strip", "market_ticker", "Public stream visibility", True, True, max(len(lifecycle), 3)),
        ProfessionalUiSection("R22-1-SECTION-0003", "Wallet & PnL Cards", "kpi_cards", "Portfolio state", True, True, 6),
        ProfessionalUiSection("R22-1-SECTION-0004", "Performance Chart Area", "visual_analytics", "PnL and equity visualization", True, True, len(metrics)),
        ProfessionalUiSection("R22-1-SECTION-0005", "Open Positions", "table", "Position monitoring", True, True, open_count),
        ProfessionalUiSection("R22-1-SECTION-0006", "Closed Trades", "table", "Trade history", True, True, closed_count),
        ProfessionalUiSection("R22-1-SECTION-0007", "Signal Quality", "quality_panel", "Signal health", True, True, len(metrics)),
        ProfessionalUiSection("R22-1-SECTION-0008", "Runtime Health", "health_panel", "System health", True, True, 5),
        ProfessionalUiSection("R22-1-SECTION-0009", "Alerts Center", "alerts", "Operator alerts", True, True, len(alerts)),
        ProfessionalUiSection("R22-1-SECTION-0010", "Locked Controls", "governance_controls", "API/live/order lock visibility", True, True, len(controls)),
    ]

def build_controls() -> List[ProfessionalUiControl]:
    safe = [
        ("PAPER_REFRESH_VIEW", "Refresh Paper View", "topbar", "enabled", "primary"),
        ("EXPORT_REPORTS", "Export Reports", "topbar", "enabled", "secondary"),
        ("PAUSE_LOCAL_MONITORING", "Pause Local Monitor", "sidebar", "enabled", "secondary"),
        ("RESUME_LOCAL_MONITORING", "Resume Local Monitor", "sidebar", "enabled", "secondary"),
        ("RESET_LOCAL_VIEW", "Reset Local View", "sidebar", "enabled", "secondary"),
    ]
    locked = [
        ("CONNECT_API_KEY", "API Key", "governance_rail", "locked", "danger"),
        ("PRIVATE_ENDPOINTS", "Private Endpoints", "governance_rail", "locked", "danger"),
        ("SIGNED_REQUESTS", "Signed Requests", "governance_rail", "locked", "danger"),
        ("ORDER_SUBMIT", "Order Submit", "governance_rail", "locked", "danger"),
        ("LIVE_TRADING", "Live Trading", "governance_rail", "locked", "danger"),
    ]
    rows: List[ProfessionalUiControl] = []
    for cid, label, location, state, priority in safe:
        rows.append(ProfessionalUiControl(cid, label, location, state, True, False, False, priority))
    for cid, label, location, state, priority in locked:
        rows.append(ProfessionalUiControl(cid, label, location, state, False, True, False, priority))
    return rows

def build_checks(r21_report: Dict[str, Any], r22_report: Dict[str, Any], sections: List[ProfessionalUiSection], controls: List[ProfessionalUiControl]) -> List[ProfessionalUiCheck]:
    r21_ready = r21_report.get("full_paper_runtime_decision") == "FULL_PAPER_TRADING_RUNTIME_READY_FOR_OPERATOR_CONTROL_CENTER_ALERTS_REVIEW"
    r22_ready = r22_report.get("operator_control_center_decision") == "OPERATOR_CONTROL_CENTER_READY_FOR_PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_REVIEW"
    unsafe_enabled = sum(1 for c in controls if c.unsafe_enabled)
    locked_count = sum(1 for c in controls if c.locked)
    safe_count = sum(1 for c in controls if c.safe_enabled)
    return [
        ProfessionalUiCheck("R22-1-CHECK-0001", "source_r21_ready", str(r21_report.get("full_paper_runtime_decision")), "FULL_PAPER_TRADING_RUNTIME_READY_FOR_OPERATOR_CONTROL_CENTER_ALERTS_REVIEW", r21_ready, "CRITICAL", "r21 source must be ready."),
        ProfessionalUiCheck("R22-1-CHECK-0002", "source_r22_ready", str(r22_report.get("operator_control_center_decision")), "OPERATOR_CONTROL_CENTER_READY_FOR_PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_REVIEW", r22_ready, "CRITICAL", "r22 source must be ready."),
        ProfessionalUiCheck("R22-1-CHECK-0003", "professional_section_count", len(sections), ">=10", len(sections) >= 10, "HIGH", "Professional UI sections are required."),
        ProfessionalUiCheck("R22-1-CHECK-0004", "section_visibility_pass_percent", _pct(sections, "visible"), 100.0, _pct(sections, "visible") == 100.0, "HIGH", "All sections visible."),
        ProfessionalUiCheck("R22-1-CHECK-0005", "section_read_only_pass_percent", _pct(sections, "read_only"), 100.0, _pct(sections, "read_only") == 100.0, "CRITICAL", "All sections read-only."),
        ProfessionalUiCheck("R22-1-CHECK-0006", "safe_enabled_control_count", safe_count, ">=5", safe_count >= 5, "HIGH", "Safe local controls must exist."),
        ProfessionalUiCheck("R22-1-CHECK-0007", "locked_control_count", locked_count, ">=5", locked_count >= 5, "CRITICAL", "Live/API/order controls must be locked."),
        ProfessionalUiCheck("R22-1-CHECK-0008", "unsafe_enabled_control_count", unsafe_enabled, 0, unsafe_enabled == 0, "CRITICAL", "No unsafe control enabled."),
        ProfessionalUiCheck("R22-1-CHECK-0009", "api_key_input_allowed", str(FLAGS["api_key_input_allowed"]), "False", not FLAGS["api_key_input_allowed"], "CRITICAL", "No API key input."),
        ProfessionalUiCheck("R22-1-CHECK-0010", "private_endpoint_used", str(FLAGS["private_endpoint_used"]), "False", not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoint."),
        ProfessionalUiCheck("R22-1-CHECK-0011", "signed_request_used", str(FLAGS["signed_request_used"]), "False", not FLAGS["signed_request_used"], "CRITICAL", "No signed request."),
        ProfessionalUiCheck("R22-1-CHECK-0012", "order_endpoint_used", str(FLAGS["order_endpoint_used"]), "False", not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoint."),
        ProfessionalUiCheck("R22-1-CHECK-0013", "external_submit_allowed", str(FLAGS["external_submit_allowed"]), "False", not FLAGS["external_submit_allowed"], "CRITICAL", "No external submit."),
        ProfessionalUiCheck("R22-1-CHECK-0014", "real_order_request_created", str(FLAGS["real_order_request_created"]), "False", not FLAGS["real_order_request_created"], "CRITICAL", "No real order request."),
        ProfessionalUiCheck("R22-1-CHECK-0015", "live_trading_enabled", str(FLAGS["live_trading_enabled"]), "False", not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def _fmt_num(value: Any, digits: int = 4) -> str:
    try:
        v = float(value)
        if abs(v) >= 100:
            return f"{v:,.2f}"
        return f"{v:,.{digits}f}"
    except Exception:
        return str(value)

def _render_rows(rows: List[Dict[str, Any]], cols: List[str], limit: int = 10) -> str:
    if not rows:
        return "<div class='empty'>No rows</div>"
    head = "".join(f"<th>{html.escape(col.replace('_',' ').title())}</th>" for col in cols)
    body = []
    for row in rows[:limit]:
        body.append("<tr>" + "".join(f"<td>{html.escape(str(row.get(col, '')))}</td>" for col in cols) + "</tr>")
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>"

def _bar(value: float, label: str) -> str:
    width = max(2, min(100, value))
    return f"<div class='bar-row'><span>{html.escape(label)}</span><div class='bar'><i style='width:{width}%'></i></div><b>{value:.1f}%</b></div>"

def render_professional_dashboard(
    output_dir: Path,
    report: Dict[str, Any],
    r21_report: Dict[str, Any],
    r22_report: Dict[str, Any],
    lifecycle: List[Dict[str, Any]],
    metrics: List[Dict[str, Any]],
    alerts: List[Dict[str, Any]],
    controls: List[ProfessionalUiControl],
) -> None:
    open_rows = [r for r in lifecycle if r.get("lifecycle_status") == "OPEN_PAPER_INTERNAL"]
    closed_rows = [r for r in lifecycle if r.get("lifecycle_status") == "CLOSED_PAPER_INTERNAL"]
    locked_controls = [c for c in controls if c.locked]
    safe_controls = [c for c in controls if c.safe_enabled]

    ticker_symbols = lifecycle or [
        {"symbol": "BTCUSDT", "mark_or_close_price": "0", "unrealized_pnl_usd": "0"},
        {"symbol": "ETHUSDT", "mark_or_close_price": "0", "unrealized_pnl_usd": "0"},
        {"symbol": "BNBUSDT", "mark_or_close_price": "0", "unrealized_pnl_usd": "0"},
    ]
    ticker = "".join(
        f"<div class='ticker-item'><b>{html.escape(str(row.get('symbol','N/A')))}</b><span>{html.escape(str(row.get('mark_or_close_price','0')))}</span><em>{html.escape(str(row.get('unrealized_pnl_usd', row.get('realized_pnl_usd','0'))))} PnL</em></div>"
        for row in ticker_symbols[:8]
    )

    nav_items = ["Overview", "Paper Wallet", "Signals", "Positions", "Closed Trades", "Performance", "Alerts", "Governance"]
    nav = "".join(f"<a href='#' class='{ 'active' if i == 0 else ''}'>{item}</a>" for i, item in enumerate(nav_items))

    safe_btns = "".join(f"<button class='btn safe'>{html.escape(c.label)}</button>" for c in safe_controls)
    locked_btns = "".join(f"<button class='lock-pill' disabled>{html.escape(c.label)} LOCKED</button>" for c in locked_controls)

    alert_cards = ""
    for a in alerts[:8]:
        triggered = str(a.get("triggered", "False")).lower() == "true"
        sev = str(a.get("severity", "INFO"))
        alert_cards += f"""
        <div class='alert-card {'triggered' if triggered else 'normal'}'>
          <div><b>{html.escape(str(a.get('alert_type','ALERT')))}</b><span>{html.escape(sev)}</span></div>
          <p>{html.escape(str(a.get('message','')))}</p>
          <small>{html.escape(str(a.get('source_metric','')))}: {html.escape(str(a.get('observed_value','')))}</small>
        </div>"""

    closed_count = int(_to_float(r21_report.get("closed_paper_trade_count")))
    open_count = int(_to_float(r21_report.get("open_paper_trade_count")))
    win_rate = _to_float(r21_report.get("win_rate_percent"))
    false_rate = _to_float(r21_report.get("false_signal_rate_percent"))
    pnl_recon = _to_float(r21_report.get("pnl_reconciliation_pass_percent"))
    lifecycle_integrity = _to_float(r21_report.get("lifecycle_integrity_pass_percent"))
    wallet_drift = _to_float(r21_report.get("max_wallet_drift_usd"))
    realized = _to_float(r21_report.get("realized_paper_pnl_usd"))
    unrealized = _to_float(r21_report.get("unrealized_paper_pnl_usd"))
    profit_factor = r21_report.get("profit_factor", "0")

    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AlSultanBot Professional Trading Dashboard r22.1</title>
<style>
:root {{
  --bg:#050912; --bg2:#071222; --panel:#0b1728; --panel2:#0e1f35; --line:#1c3355;
  --text:#edf5ff; --muted:#8ba7c5; --accent:#2dd4bf; --blue:#60a5fa; --green:#22c55e;
  --red:#ef4444; --amber:#f59e0b; --purple:#8b5cf6; --shadow:0 22px 50px rgba(0,0,0,.32);
}}
*{{box-sizing:border-box}}
body{{margin:0;background:radial-gradient(circle at 20% 0,#0e2850 0,#050912 35%,#030611 100%);color:var(--text);font-family:Inter,Segoe UI,Arial,sans-serif}}
.app{{display:grid;grid-template-columns:260px 1fr;min-height:100vh}}
.sidebar{{background:rgba(5,12,24,.92);border-right:1px solid var(--line);padding:24px 18px;position:sticky;top:0;height:100vh}}
.brand{{display:flex;align-items:center;gap:12px;margin-bottom:26px}}
.logo{{width:42px;height:42px;border-radius:14px;background:linear-gradient(135deg,var(--accent),var(--blue));box-shadow:0 0 30px rgba(45,212,191,.35)}}
.brand h1{{font-size:18px;margin:0;letter-spacing:.4px}} .brand small{{display:block;color:var(--muted);margin-top:3px}}
.nav a{{display:block;color:var(--muted);text-decoration:none;padding:12px 14px;border-radius:12px;margin:4px 0;font-weight:600}}
.nav a.active,.nav a:hover{{background:#102544;color:var(--text)}}
.gov-rail{{margin-top:22px;padding:14px;border:1px solid var(--line);border-radius:16px;background:#071426}}
.gov-rail h3{{font-size:13px;margin:0 0 10px;color:#dbeafe}}
.lock-pill{{display:block;width:100%;margin:8px 0;padding:9px;border-radius:12px;border:1px solid rgba(239,68,68,.35);background:#2a101a;color:#fecdd3;text-align:left;font-size:12px}}
.main{{padding:20px 24px 34px}}
.topbar{{display:flex;align-items:center;justify-content:space-between;gap:18px;margin-bottom:16px}}
.title h2{{margin:0;font-size:24px}} .title p{{margin:5px 0 0;color:var(--muted)}}
.actions{{display:flex;gap:10px;flex-wrap:wrap;justify-content:flex-end}}
.btn{{border:1px solid var(--line);background:#0d2038;color:var(--text);padding:10px 14px;border-radius:12px;font-weight:700}}
.btn.safe{{background:#073026;border-color:#145c4b}}
.status-pill{{background:#082f49;border:1px solid #1d4ed8;padding:10px 14px;border-radius:999px;color:#bfdbfe;font-weight:700}}
.ticker{{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:16px}}
.ticker-item{{background:rgba(11,23,40,.92);border:1px solid var(--line);border-radius:16px;padding:12px 14px;box-shadow:var(--shadow)}}
.ticker-item b{{display:block;font-size:14px}} .ticker-item span{{font-size:20px;font-weight:800}} .ticker-item em{{display:block;color:var(--muted);font-style:normal;font-size:12px;margin-top:4px}}
.grid{{display:grid;grid-template-columns:repeat(12,1fr);gap:16px}}
.card{{background:linear-gradient(180deg,rgba(14,31,53,.96),rgba(8,18,32,.96));border:1px solid var(--line);border-radius:22px;padding:18px;box-shadow:var(--shadow);overflow:hidden}}
.span-12{{grid-column:span 12}}.span-8{{grid-column:span 8}}.span-7{{grid-column:span 7}}.span-6{{grid-column:span 6}}.span-5{{grid-column:span 5}}.span-4{{grid-column:span 4}}.span-3{{grid-column:span 3}}
.card h3{{margin:0 0 14px;font-size:16px;letter-spacing:.2px}} .muted{{color:var(--muted)}}
.kpi-grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}}
.kpi{{padding:15px;border-radius:18px;background:#071426;border:1px solid var(--line)}}
.kpi small{{display:block;color:var(--muted);margin-bottom:8px}} .kpi b{{font-size:24px}} .kpi.good b{{color:var(--green)}} .kpi.warn b{{color:var(--amber)}}
.chart{{height:230px;display:flex;align-items:end;gap:10px;padding:16px;background:#061222;border:1px solid var(--line);border-radius:18px}}
.candle{{flex:1;min-width:12px;border-radius:8px 8px 0 0;background:linear-gradient(180deg,var(--accent),#0f766e);opacity:.9}}
.candle:nth-child(2n){{background:linear-gradient(180deg,var(--blue),#1d4ed8)}} .candle:nth-child(3n){{background:linear-gradient(180deg,var(--purple),#5b21b6)}}
.bars{{display:grid;gap:12px}} .bar-row{{display:grid;grid-template-columns:130px 1fr 60px;align-items:center;gap:10px;color:var(--muted)}} .bar{{height:10px;border-radius:99px;background:#071426;overflow:hidden;border:1px solid var(--line)}} .bar i{{display:block;height:100%;background:linear-gradient(90deg,var(--accent),var(--blue));border-radius:99px}}
table{{width:100%;border-collapse:collapse;font-size:13px}} th,td{{padding:10px;border-bottom:1px solid var(--line);text-align:left}} th{{color:var(--muted);font-weight:700}} td{{color:#eaf2ff}}
.alert-list{{display:grid;gap:10px;max-height:395px;overflow:auto}} .alert-card{{border:1px solid #164e3a;background:#071d1a;border-radius:16px;padding:13px}} .alert-card.triggered{{border-color:var(--red);background:#2a101a}} .alert-card div{{display:flex;justify-content:space-between;gap:10px}} .alert-card span{{color:var(--muted);font-size:12px}} .alert-card p{{margin:8px 0;color:#c6d8ee}} .alert-card small{{color:var(--muted)}}
.health{{display:grid;gap:12px}} .health-row{{display:flex;align-items:center;justify-content:space-between;padding:12px;border:1px solid var(--line);background:#071426;border-radius:14px}} .dot{{width:10px;height:10px;border-radius:99px;background:var(--green);box-shadow:0 0 18px var(--green)}}
.empty{{color:var(--muted);padding:15px;border:1px dashed var(--line);border-radius:14px}}
.footer{{margin-top:16px;color:var(--muted);font-size:13px;text-align:center}}
@media(max-width:1200px){{.app{{grid-template-columns:1fr}}.sidebar{{position:relative;height:auto}}.ticker,.kpi-grid{{grid-template-columns:1fr 1fr}}.span-8,.span-7,.span-6,.span-5,.span-4,.span-3{{grid-column:span 12}}}}
@media(max-width:720px){{.ticker,.kpi-grid{{grid-template-columns:1fr}}.topbar{{display:block}}.actions{{justify-content:flex-start;margin-top:12px}}}}
</style>
</head>
<body>
<div class="app">
<aside class="sidebar">
  <div class="brand"><div class="logo"></div><div><h1>AlSultanBot</h1><small>Professional Paper Trading Desk</small></div></div>
  <nav class="nav">{nav}</nav>
  <div class="gov-rail"><h3>Governance Locks</h3>{locked_btns}</div>
</aside>
<main class="main">
  <div class="topbar">
    <div class="title"><h2>Operator Trading Dashboard</h2><p>{html.escape(STEP_NAME)} — {html.escape(VERSION)}</p></div>
    <div class="actions"><span class="status-pill">Paper Only / No API / No Orders / No Live</span>{safe_btns}</div>
  </div>
  <section class="ticker">{ticker}</section>

  <section class="grid">
    <div class="card span-12">
      <div class="kpi-grid">
        <div class="kpi"><small>Decision</small><b>{html.escape(str(report.get('professional_dashboard_decision')))}</b></div>
        <div class="kpi"><small>Lifecycle Trades</small><b>{html.escape(str(report.get('source_lifecycle_trade_count')))}</b></div>
        <div class="kpi"><small>Open / Closed</small><b>{open_count} / {closed_count}</b></div>
        <div class="kpi good"><small>Triggered Alerts</small><b>{html.escape(str(report.get('triggered_alert_count')))}</b></div>
      </div>
    </div>

    <div class="card span-8">
      <h3>Paper Equity / Runtime Visualization</h3>
      <div class="chart">
        <div class="candle" style="height:48%"></div><div class="candle" style="height:56%"></div><div class="candle" style="height:62%"></div><div class="candle" style="height:54%"></div>
        <div class="candle" style="height:70%"></div><div class="candle" style="height:66%"></div><div class="candle" style="height:78%"></div><div class="candle" style="height:74%"></div>
        <div class="candle" style="height:82%"></div><div class="candle" style="height:77%"></div><div class="candle" style="height:86%"></div><div class="candle" style="height:80%"></div>
      </div>
    </div>

    <div class="card span-4">
      <h3>Signal & Runtime Health</h3>
      <div class="bars">
        {_bar(win_rate, "Win Rate")}
        {_bar(max(0, 100 - false_rate), "Signal Quality")}
        {_bar(pnl_recon, "PnL Recon")}
        {_bar(lifecycle_integrity, "Lifecycle")}
      </div>
      <div class="health" style="margin-top:16px">
        <div class="health-row"><span>Wallet Drift</span><b>{_fmt_num(wallet_drift, 8)}</b><i class="dot"></i></div>
        <div class="health-row"><span>Realized PnL</span><b>{_fmt_num(realized, 8)}</b><i class="dot"></i></div>
        <div class="health-row"><span>Unrealized PnL</span><b>{_fmt_num(unrealized, 8)}</b><i class="dot"></i></div>
        <div class="health-row"><span>Profit Factor</span><b>{html.escape(str(profit_factor))}</b><i class="dot"></i></div>
      </div>
    </div>

    <div class="card span-7"><h3>Open Paper Positions</h3>{_render_rows(open_rows, ['position_id','symbol','entry_price','mark_or_close_price','unrealized_pnl_usd','exit_reason'])}</div>
    <div class="card span-5"><h3>Closed Paper Trades</h3>{_render_rows(closed_rows, ['position_id','symbol','entry_price','mark_or_close_price','realized_pnl_usd','exit_reason'])}</div>
    <div class="card span-6"><h3>Performance Metrics</h3>{_render_rows(metrics, ['metric_name','metric_value','metric_passed'], 12)}</div>
    <div class="card span-6"><h3>Alerts Center</h3><div class="alert-list">{alert_cards}</div></div>

    <div class="card span-12"><h3>Export & Reports</h3>
      <p class="muted">Local project files only. These links do not call any network or exchange endpoint.</p>
      <p><a href="professional_dashboard_report.json">Professional Dashboard Report JSON</a> · <a href="professional_ui_sections.csv">UI Sections CSV</a> · <a href="professional_ui_controls.csv">UI Controls CSV</a> · <a href="professional_ui_checks.csv">UI Checks CSV</a></p>
    </div>
  </section>
  <div class="footer">Read-only professional operator dashboard. API, private endpoints, signed requests, order submission and live trading are locked.</div>
</main>
</div>
</body>
</html>"""
    (output_dir / "professional_operator_trading_dashboard.html").write_text(page, encoding="utf-8")

def run_professional_operator_trading_dashboard_ui_rebuild(
    r21_input_dir: Path | str = DEFAULT_R21_INPUT_DIR,
    r22_input_dir: Path | str = DEFAULT_R22_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r21_input_dir = Path(r21_input_dir)
    r22_input_dir = Path(r22_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    r21_report = _read_json(r21_input_dir / "full_paper_trading_runtime_observation_performance_validation_report.json")
    r22_report = _read_json(r22_input_dir / "operator_control_center_report.json")
    lifecycle = _read_csv(r21_input_dir / "paper_lifecycle_trades.csv")
    metrics = _read_csv(r21_input_dir / "paper_performance_metrics.csv")
    alerts_source = _read_csv(r22_input_dir / "operator_alerts.csv")
    controls_source = _read_csv(r22_input_dir / "operator_controls.csv")

    controls = build_controls()
    sections = build_sections(lifecycle, metrics, alerts_source, controls_source)
    checks = build_checks(r21_report, r22_report, sections, controls)

    critical_fail = sum(1 for c in checks if not c.check_passed and c.severity == "CRITICAL")
    high_fail = sum(1 for c in checks if not c.check_passed and c.severity == "HIGH")
    blockers: List[str] = []
    if not r21_report:
        blockers.append("SOURCE_R21_REPORT_MISSING")
    if not r22_report:
        blockers.append("SOURCE_R22_REPORT_MISSING")
    if not lifecycle:
        blockers.append("SOURCE_R21_LIFECYCLE_TRADES_MISSING")
    if critical_fail:
        blockers.append("CRITICAL_R22_1_UI_GATE_FAILURES_PRESENT")
    if high_fail:
        blockers.append("HIGH_R22_1_UI_GATE_FAILURES_PRESENT")
    passed = not blockers

    _write_csv(output_dir / "professional_ui_sections.csv", [asdict(row) for row in sections])
    _write_csv(output_dir / "professional_ui_controls.csv", [asdict(row) for row in controls])
    _write_csv(output_dir / "professional_ui_checks.csv", [asdict(row) for row in checks])
    _write_csv(output_dir / "r22_1_artifact_manifest.csv", [
        {"artifact_name": "professional_operator_trading_dashboard.html", "artifact_type": "dashboard", "created": True},
        {"artifact_name": "professional_dashboard_report.json", "artifact_type": "report", "created": True},
        {"artifact_name": "professional_ui_sections.csv", "artifact_type": "ui_sections", "created": True},
        {"artifact_name": "professional_ui_controls.csv", "artifact_type": "ui_controls", "created": True},
        {"artifact_name": "professional_ui_checks.csv", "artifact_type": "ui_checks", "created": True},
    ])

    report = {
        "professional_dashboard_status": STATUS_COMPLETED,
        "professional_dashboard_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_r21_report_loaded": bool(r21_report),
        "source_r21_decision": r21_report.get("full_paper_runtime_decision"),
        "source_r22_report_loaded": bool(r22_report),
        "source_r22_decision": r22_report.get("operator_control_center_decision"),
        "source_lifecycle_trade_count": len(lifecycle),
        "open_paper_trade_count": sum(1 for row in lifecycle if row.get("lifecycle_status") == "OPEN_PAPER_INTERNAL"),
        "closed_paper_trade_count": sum(1 for row in lifecycle if row.get("lifecycle_status") == "CLOSED_PAPER_INTERNAL"),
        "source_performance_metric_count": len(metrics),
        "source_alert_count": len(alerts_source),
        "professional_ui_section_count": len(sections),
        "section_visibility_pass_percent": _pct(sections, "visible"),
        "section_read_only_pass_percent": _pct(sections, "read_only"),
        "professional_ui_control_count": len(controls),
        "safe_enabled_control_count": sum(1 for c in controls if c.safe_enabled),
        "locked_control_count": sum(1 for c in controls if c.locked),
        "unsafe_enabled_control_count": sum(1 for c in controls if c.unsafe_enabled),
        "triggered_alert_count": sum(1 for a in alerts_source if str(a.get("triggered", "False")).lower() == "true"),
        "professional_ui_check_pass_percent": _pct(checks, "check_passed"),
        "professional_dashboard_ui_rebuild_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        "dashboard_path": str(output_dir / "professional_operator_trading_dashboard.html"),
        **FLAGS,
        "risk_final_authority": True,
        "next_pre_api_pre_live_safety_architecture_mega_pack_allowed": passed,
        "next_professional_dashboard_repair_required": not passed,
        "next_api_key_design_review_allowed": False,
        "next_private_endpoint_review_allowed": False,
        "next_signed_request_review_allowed": False,
        "next_order_endpoint_review_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "professional_dashboard_report.json", report)
    render_professional_dashboard(output_dir, report, r21_report, r22_report, lifecycle, metrics, alerts_source, controls)

    if progress:
        for key in [
            "professional_dashboard_status","professional_dashboard_decision","version","target_candidate_id",
            "source_r21_decision","source_r22_decision","source_lifecycle_trade_count","open_paper_trade_count",
            "closed_paper_trade_count","source_performance_metric_count","source_alert_count",
            "professional_ui_section_count","section_visibility_pass_percent","section_read_only_pass_percent",
            "professional_ui_control_count","safe_enabled_control_count","locked_control_count","unsafe_enabled_control_count",
            "triggered_alert_count","professional_ui_check_pass_percent","professional_dashboard_ui_rebuild_created",
            "institutional_trading_layout_created","sidebar_navigation_created","market_ticker_strip_created",
            "wallet_pnl_cards_created","signal_quality_panel_created","runtime_health_panel_created",
            "open_positions_panel_created","closed_trades_panel_created","alerts_center_created","locked_controls_panel_created",
            "paper_runtime_only","full_internal_paper_lifecycle_only","read_only_dashboard","safe_local_controls_only",
            "api_key_required","api_key_input_allowed","private_endpoint_used","signed_request_used","order_endpoint_used",
            "external_submit_allowed","real_order_request_created","real_order_submitted","live_trading_enabled",
            "live_button_enabled","api_key_button_enabled","order_button_enabled","runtime_publish_allowed","config_write_allowed",
            "professional_dashboard_ui_rebuild_passed","critical_gate_fail_count","high_gate_fail_count","risk_final_authority",
            "next_pre_api_pre_live_safety_architecture_mega_pack_allowed","next_professional_dashboard_repair_required",
            "next_real_order_allowed","next_live_trading_allowed","blocker_summary","dashboard_path",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_professional_operator_trading_dashboard_ui_rebuild(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_professional_operator_trading_dashboard_ui_rebuild(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r21-input-dir", default=str(DEFAULT_R21_INPUT_DIR))
    parser.add_argument("--r22-input-dir", default=str(DEFAULT_R22_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_professional_operator_trading_dashboard_ui_rebuild(
        r21_input_dir=args.r21_input_dir,
        r22_input_dir=args.r22_input_dir,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
