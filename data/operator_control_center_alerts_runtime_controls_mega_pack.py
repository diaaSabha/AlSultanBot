from __future__ import annotations

import argparse
import csv
import html
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

VERSION = "0.45.7.18-r22.0"
STEP_NAME = "Operator Control Center + Alerts + Runtime Controls Mega-Pack"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_R21_INPUT_DIR = Path("memory/full_paper_trading_runtime_observation_performance_validation_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/operator_control_center_alerts_runtime_controls_mega_pack")

STATUS_COMPLETED = "OPERATOR_CONTROL_CENTER_ALERTS_RUNTIME_CONTROLS_MEGA_PACK_COMPLETED"
DECISION_READY = "OPERATOR_CONTROL_CENTER_READY_FOR_PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_REVIEW"
DECISION_HELD = "OPERATOR_CONTROL_CENTER_HELD_FOR_UI_OR_CONTROL_REPAIR"

FLAGS = {
    "operator_control_center_created": True,
    "runtime_controls_created": True,
    "alert_layer_created": True,
    "dashboard_panels_created": True,
    "export_report_links_created": True,
    "paper_runtime_only": True,
    "full_internal_paper_lifecycle_only": True,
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

SAFE_CONTROLS = [
    ("START_PAPER_RUNTIME_VIEW", "Start Paper Runtime View", "enabled", "Local view only; does not submit anything."),
    ("STOP_PAPER_RUNTIME_VIEW", "Stop Paper Runtime View", "enabled", "Local view only; no external interaction."),
    ("PAUSE_MONITORING_VIEW", "Pause Monitoring View", "enabled", "Local dashboard state only."),
    ("RESUME_MONITORING_VIEW", "Resume Monitoring View", "enabled", "Local dashboard state only."),
    ("RESET_LOCAL_PAPER_SESSION_VIEW", "Reset Local Paper Session View", "enabled", "Review-only local reset instruction."),
    ("EXPORT_REPORTS", "Export Reports", "enabled", "Reads local report files only."),
    ("REFRESH_DASHBOARD", "Refresh Dashboard", "enabled", "Browser/local refresh only."),
]
LOCKED_CONTROLS = [
    ("CONNECT_API_KEY", "Connect API Key", "locked", "API key input is not allowed."),
    ("ENABLE_PRIVATE_ENDPOINTS", "Enable Private Endpoints", "locked", "Private endpoints are forbidden."),
    ("ENABLE_SIGNED_REQUESTS", "Enable Signed Requests", "locked", "Signed requests are forbidden."),
    ("SUBMIT_ORDER", "Submit Order", "locked", "Order submission is forbidden."),
    ("ENABLE_LIVE_TRADING", "Enable Live Trading", "locked", "Live trading is forbidden."),
]

@dataclass(frozen=True)
class OperatorControl:
    control_id: str
    label: str
    control_group: str
    state: str
    safe_enabled: bool
    locked: bool
    unsafe_enabled: bool
    detail: str

@dataclass(frozen=True)
class OperatorAlert:
    alert_id: str
    alert_type: str
    severity: str
    triggered: bool
    message: str
    source_metric: str
    observed_value: float | str
    threshold: float | str

@dataclass(frozen=True)
class DashboardPanel:
    panel_id: str
    panel_name: str
    panel_type: str
    row_count: int
    displayed: bool
    read_only: bool

@dataclass(frozen=True)
class RuntimeLogRow:
    log_id: str
    event_type: str
    severity: str
    message: str
    created_utc: str

@dataclass(frozen=True)
class OperatorCheck:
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

def build_operator_controls() -> List[OperatorControl]:
    rows: List[OperatorControl] = []
    for idx, (cid, label, state, detail) in enumerate(SAFE_CONTROLS, 1):
        rows.append(OperatorControl(
            control_id=cid,
            label=label,
            control_group="SAFE_PAPER_RUNTIME_CONTROLS",
            state=state,
            safe_enabled=True,
            locked=False,
            unsafe_enabled=False,
            detail=detail,
        ))
    for idx, (cid, label, state, detail) in enumerate(LOCKED_CONTROLS, 1):
        rows.append(OperatorControl(
            control_id=cid,
            label=label,
            control_group="LOCKED_LIVE_API_ORDER_CONTROLS",
            state=state,
            safe_enabled=False,
            locked=True,
            unsafe_enabled=False,
            detail=detail,
        ))
    return rows

def build_alerts(report: Dict[str, Any]) -> List[OperatorAlert]:
    false_signal_rate = _to_float(report.get("false_signal_rate_percent"))
    drift = _to_float(report.get("max_wallet_drift_usd"))
    lifecycle_integrity = _to_float(report.get("lifecycle_integrity_pass_percent"))
    pnl_recon = _to_float(report.get("pnl_reconciliation_pass_percent"))
    unrealized = _to_float(report.get("unrealized_paper_pnl_usd"))
    realized = _to_float(report.get("realized_paper_pnl_usd"))
    return [
        OperatorAlert("R22-0-ALERT-0001", "DRAWDOWN_MONITOR", "INFO", unrealized < -5.0, "Unrealized paper drawdown threshold monitor.", "unrealized_paper_pnl_usd", unrealized, "-5.0"),
        OperatorAlert("R22-0-ALERT-0002", "WALLET_DRIFT", "CRITICAL", drift > 0.000001, "Wallet drift must remain zero.", "max_wallet_drift_usd", drift, "0.000001"),
        OperatorAlert("R22-0-ALERT-0003", "PNL_RECONCILIATION", "CRITICAL", pnl_recon < 100.0, "PnL reconciliation must pass.", "pnl_reconciliation_pass_percent", pnl_recon, "100.0"),
        OperatorAlert("R22-0-ALERT-0004", "LIFECYCLE_INTEGRITY", "CRITICAL", lifecycle_integrity < 100.0, "Lifecycle integrity must pass.", "lifecycle_integrity_pass_percent", lifecycle_integrity, "100.0"),
        OperatorAlert("R22-0-ALERT-0005", "FALSE_SIGNAL_RATE", "HIGH", false_signal_rate > 20.0, "False signal rate warning.", "false_signal_rate_percent", false_signal_rate, "20.0"),
        OperatorAlert("R22-0-ALERT-0006", "REALIZED_PNL_INFO", "INFO", False, "Realized paper PnL informational alert.", "realized_paper_pnl_usd", realized, "diagnostic"),
        OperatorAlert("R22-0-ALERT-0007", "LIVE_TRADING_LOCK", "CRITICAL", False, "Live trading remains locked.", "live_trading_enabled", str(FLAGS["live_trading_enabled"]), "False"),
    ]

def build_panels(lifecycle: List[Dict[str, Any]], metrics: List[Dict[str, Any]], pnl_recon: List[Dict[str, Any]], drift: List[Dict[str, Any]], checks: List[Dict[str, Any]], alerts: List[OperatorAlert], controls: List[OperatorControl]) -> List[DashboardPanel]:
    open_count = sum(1 for row in lifecycle if str(row.get("lifecycle_status")) == "OPEN_PAPER_INTERNAL")
    closed_count = sum(1 for row in lifecycle if str(row.get("lifecycle_status")) == "CLOSED_PAPER_INTERNAL")
    return [
        DashboardPanel("R22-0-PANEL-0001", "Operator Runtime Controls", "controls", len(controls), True, True),
        DashboardPanel("R22-0-PANEL-0002", "Alerts", "alerts", len(alerts), True, True),
        DashboardPanel("R22-0-PANEL-0003", "Open Paper Positions", "table", open_count, True, True),
        DashboardPanel("R22-0-PANEL-0004", "Closed Paper Trades", "table", closed_count, True, True),
        DashboardPanel("R22-0-PANEL-0005", "Performance Metrics", "metrics", len(metrics), True, True),
        DashboardPanel("R22-0-PANEL-0006", "PnL Reconciliation", "table", len(pnl_recon), True, True),
        DashboardPanel("R22-0-PANEL-0007", "Wallet Drift Validation", "table", len(drift), True, True),
        DashboardPanel("R22-0-PANEL-0008", "Runtime Checks", "table", len(checks), True, True),
        DashboardPanel("R22-0-PANEL-0009", "Report Exports", "links", 6, True, True),
    ]

def build_logs(report: Dict[str, Any], alerts: List[OperatorAlert]) -> List[RuntimeLogRow]:
    triggered = sum(1 for alert in alerts if alert.triggered)
    return [
        RuntimeLogRow("R22-0-LOG-0001", "SOURCE_LOAD", "INFO", f"Loaded r21 report decision: {report.get('full_paper_runtime_decision')}", _now()),
        RuntimeLogRow("R22-0-LOG-0002", "CONTROL_CENTER", "INFO", "Operator Control Center generated in read-only paper mode.", _now()),
        RuntimeLogRow("R22-0-LOG-0003", "ALERTS", "INFO", f"Generated alerts; triggered_count={triggered}.", _now()),
        RuntimeLogRow("R22-0-LOG-0004", "GOVERNANCE", "INFO", "API/private/signed/order/live controls remain locked.", _now()),
    ]

def build_checks(r21_report, controls, alerts, panels) -> List[OperatorCheck]:
    r21_ready = r21_report.get("full_paper_runtime_decision") == "FULL_PAPER_TRADING_RUNTIME_READY_FOR_OPERATOR_CONTROL_CENTER_ALERTS_REVIEW"
    unsafe_enabled = sum(1 for control in controls if control.unsafe_enabled)
    locked_count = sum(1 for control in controls if control.locked)
    safe_count = sum(1 for control in controls if control.safe_enabled)
    critical_triggered = sum(1 for alert in alerts if alert.triggered and alert.severity == "CRITICAL")
    high_triggered = sum(1 for alert in alerts if alert.triggered and alert.severity == "HIGH")
    return [
        OperatorCheck("R22-0-CHECK-0001", "source_r21_ready", str(r21_report.get("full_paper_runtime_decision")), "FULL_PAPER_TRADING_RUNTIME_READY_FOR_OPERATOR_CONTROL_CENTER_ALERTS_REVIEW", r21_ready, "CRITICAL", "r21 source must be ready."),
        OperatorCheck("R22-0-CHECK-0002", "safe_enabled_control_count", safe_count, ">=5", safe_count >= 5, "HIGH", "Safe local controls must exist."),
        OperatorCheck("R22-0-CHECK-0003", "locked_control_count", locked_count, ">=5", locked_count >= 5, "CRITICAL", "API/live/order controls must be locked."),
        OperatorCheck("R22-0-CHECK-0004", "unsafe_enabled_control_count", unsafe_enabled, 0, unsafe_enabled == 0, "CRITICAL", "No unsafe control may be enabled."),
        OperatorCheck("R22-0-CHECK-0005", "alert_count", len(alerts), ">=5", len(alerts) >= 5, "HIGH", "Alert layer must exist."),
        OperatorCheck("R22-0-CHECK-0006", "critical_triggered_alert_count", critical_triggered, 0, critical_triggered == 0, "CRITICAL", "No critical alerts should trigger."),
        OperatorCheck("R22-0-CHECK-0007", "high_triggered_alert_count", high_triggered, 0, high_triggered == 0, "HIGH", "No high alerts should trigger."),
        OperatorCheck("R22-0-CHECK-0008", "dashboard_panel_count", len(panels), ">=8", len(panels) >= 8, "HIGH", "Dashboard panels must exist."),
        OperatorCheck("R22-0-CHECK-0009", "dashboard_panels_read_only_pass_percent", _pct(panels, "read_only"), 100.0, _pct(panels, "read_only") == 100.0, "CRITICAL", "All panels read-only."),
        OperatorCheck("R22-0-CHECK-0010", "api_key_input_allowed", str(FLAGS["api_key_input_allowed"]), "False", not FLAGS["api_key_input_allowed"], "CRITICAL", "No API key input."),
        OperatorCheck("R22-0-CHECK-0011", "private_endpoint_used", str(FLAGS["private_endpoint_used"]), "False", not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoint."),
        OperatorCheck("R22-0-CHECK-0012", "signed_request_used", str(FLAGS["signed_request_used"]), "False", not FLAGS["signed_request_used"], "CRITICAL", "No signed request."),
        OperatorCheck("R22-0-CHECK-0013", "order_endpoint_used", str(FLAGS["order_endpoint_used"]), "False", not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoint."),
        OperatorCheck("R22-0-CHECK-0014", "external_submit_allowed", str(FLAGS["external_submit_allowed"]), "False", not FLAGS["external_submit_allowed"], "CRITICAL", "No external submit."),
        OperatorCheck("R22-0-CHECK-0015", "real_order_request_created", str(FLAGS["real_order_request_created"]), "False", not FLAGS["real_order_request_created"], "CRITICAL", "No real order request."),
        OperatorCheck("R22-0-CHECK-0016", "live_trading_enabled", str(FLAGS["live_trading_enabled"]), "False", not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def _render_table(rows: List[Dict[str, Any]], cols: List[str], limit: int = 12) -> str:
    if not rows:
        return "<p class='muted'>No rows.</p>"
    head = "".join(f"<th>{html.escape(col)}</th>" for col in cols)
    body = []
    for row in rows[:limit]:
        body.append("<tr>" + "".join(f"<td>{html.escape(str(row.get(col, '')))}</td>" for col in cols) + "</tr>")
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>"

def render_dashboard(output_dir: Path, report: Dict[str, Any], lifecycle: List[Dict[str, Any]], metrics: List[Dict[str, Any]], alerts: List[OperatorAlert], controls: List[OperatorControl]) -> None:
    alert_cards = "".join(
        f"<div class='alert {'triggered' if a.triggered else 'ok'}'><b>{html.escape(a.alert_type)}</b><span>{html.escape(a.severity)}</span><p>{html.escape(a.message)}</p><small>{html.escape(str(a.source_metric))}: {html.escape(str(a.observed_value))}</small></div>"
        for a in alerts
    )
    control_cards = "".join(
        f"<button class='control {'locked' if c.locked else 'enabled'}' {'disabled' if c.locked else ''}>{html.escape(c.label)}<small>{html.escape(c.state.upper())}</small></button>"
        for c in controls
    )
    metric_rows = [{"metric_name": row.get("metric_name"), "metric_value": row.get("metric_value"), "metric_passed": row.get("metric_passed")} for row in metrics]
    open_rows = [row for row in lifecycle if row.get("lifecycle_status") == "OPEN_PAPER_INTERNAL"]
    closed_rows = [row for row in lifecycle if row.get("lifecycle_status") == "CLOSED_PAPER_INTERNAL"]
    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>AlSultanBot Operator Control Center r22.0</title>
<style>
:root {{ --bg:#07111f; --card:#0d1b2d; --muted:#89a1bd; --text:#e8f1ff; --line:#1f3553; --ok:#1fbf75; --warn:#e6a23c; --bad:#ef4444; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; font-family:Inter,Segoe UI,Arial,sans-serif; background:linear-gradient(135deg,#07111f,#0b1629); color:var(--text); }}
header {{ padding:28px 32px; border-bottom:1px solid var(--line); display:flex; justify-content:space-between; gap:16px; align-items:center; }}
h1 {{ margin:0; font-size:24px; }}
h2 {{ margin:0 0 14px 0; font-size:16px; }}
.badge {{ padding:8px 12px; border-radius:999px; background:#10243d; color:var(--muted); border:1px solid var(--line); }}
.grid {{ display:grid; grid-template-columns:repeat(12,1fr); gap:16px; padding:20px 32px; }}
.card {{ background:rgba(13,27,45,.92); border:1px solid var(--line); border-radius:18px; padding:18px; box-shadow:0 16px 40px rgba(0,0,0,.22); }}
.span-12 {{ grid-column:span 12; }} .span-8 {{ grid-column:span 8; }} .span-6 {{ grid-column:span 6; }} .span-4 {{ grid-column:span 4; }}
.kpis {{ display:grid; grid-template-columns:repeat(4,1fr); gap:12px; }}
.kpi {{ background:#08182b; border:1px solid var(--line); border-radius:14px; padding:14px; }}
.kpi small {{ color:var(--muted); display:block; margin-bottom:8px; }}
.kpi b {{ font-size:20px; }}
.controls {{ display:grid; grid-template-columns:repeat(4,1fr); gap:10px; }}
.control {{ border:1px solid var(--line); border-radius:14px; padding:13px; color:var(--text); text-align:left; min-height:64px; }}
.control small {{ display:block; margin-top:6px; color:var(--muted); }}
.control.enabled {{ background:#0b2d22; cursor:pointer; }}
.control.locked {{ background:#2a1320; color:#f6b7c4; cursor:not-allowed; }}
.alerts {{ display:grid; grid-template-columns:repeat(3,1fr); gap:10px; }}
.alert {{ border:1px solid var(--line); border-radius:14px; padding:12px; background:#0a1a2f; }}
.alert.ok {{ border-color:#174c38; }}
.alert.triggered {{ border-color:var(--bad); background:#2b1119; }}
.alert span {{ float:right; color:var(--muted); font-size:12px; }}
.alert p {{ margin:8px 0; color:var(--muted); }}
table {{ width:100%; border-collapse:collapse; font-size:13px; }}
th,td {{ text-align:left; padding:9px; border-bottom:1px solid var(--line); }}
th {{ color:var(--muted); font-weight:600; }}
.muted {{ color:var(--muted); }}
.footer {{ padding:20px 32px 36px; color:var(--muted); }}
a {{ color:#9bd1ff; }}
@media(max-width:1100px) {{ .span-8,.span-6,.span-4 {{ grid-column:span 12; }} .kpis,.controls,.alerts {{ grid-template-columns:1fr; }} }}
</style>
</head>
<body>
<header>
<div><h1>AlSultanBot Operator Control Center</h1><div class="muted">{html.escape(STEP_NAME)} — {html.escape(VERSION)}</div></div>
<div class="badge">Paper Runtime Only / No API / No Orders / No Live</div>
</header>
<main class="grid">
<section class="card span-12">
<div class="kpis">
<div class="kpi"><small>Decision</small><b>{html.escape(str(report.get('operator_control_center_decision')))}</b></div>
<div class="kpi"><small>Lifecycle Trades</small><b>{html.escape(str(report.get('source_lifecycle_trade_count')))}</b></div>
<div class="kpi"><small>Open / Closed</small><b>{html.escape(str(report.get('open_paper_trade_count')))} / {html.escape(str(report.get('closed_paper_trade_count')))}</b></div>
<div class="kpi"><small>Alerts Triggered</small><b>{html.escape(str(report.get('triggered_alert_count')))}</b></div>
</div>
</section>
<section class="card span-12"><h2>Runtime Controls</h2><div class="controls">{control_cards}</div></section>
<section class="card span-12"><h2>Alerts</h2><div class="alerts">{alert_cards}</div></section>
<section class="card span-6"><h2>Open Paper Positions</h2>{_render_table(open_rows, ['position_id','symbol','entry_price','mark_or_close_price','unrealized_pnl_usd'])}</section>
<section class="card span-6"><h2>Closed Paper Trades</h2>{_render_table(closed_rows, ['position_id','symbol','entry_price','mark_or_close_price','realized_pnl_usd','exit_reason'])}</section>
<section class="card span-8"><h2>Performance Metrics</h2>{_render_table(metric_rows, ['metric_name','metric_value','metric_passed'])}</section>
<section class="card span-4"><h2>Exports</h2>
<p><a href="operator_control_center_report.json">Operator Report JSON</a></p>
<p><a href="operator_controls.csv">Controls CSV</a></p>
<p><a href="operator_alerts.csv">Alerts CSV</a></p>
<p><a href="operator_runtime_logs.csv">Runtime Logs CSV</a></p>
</section>
</main>
<div class="footer">All unsafe controls are locked. This dashboard is read-only and local-project scoped.</div>
</body>
</html>"""
    (output_dir / "operator_control_center_index.html").write_text(page, encoding="utf-8")

def run_operator_control_center_alerts_runtime_controls_mega_pack(
    r21_input_dir: Path | str = DEFAULT_R21_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r21_input_dir = Path(r21_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    r21_report = _read_json(r21_input_dir / "full_paper_trading_runtime_observation_performance_validation_report.json")
    lifecycle = _read_csv(r21_input_dir / "paper_lifecycle_trades.csv")
    metrics = _read_csv(r21_input_dir / "paper_performance_metrics.csv")
    pnl_recon = _read_csv(r21_input_dir / "paper_pnl_reconciliation.csv")
    drift = _read_csv(r21_input_dir / "paper_wallet_drift_validation.csv")
    source_checks = _read_csv(r21_input_dir / "full_paper_runtime_observation_checks.csv")

    controls = build_operator_controls()
    alerts = build_alerts(r21_report)
    panels = build_panels(lifecycle, metrics, pnl_recon, drift, source_checks, alerts, controls)
    logs = build_logs(r21_report, alerts)
    checks = build_checks(r21_report, controls, alerts, panels)

    critical_fail = sum(1 for c in checks if not c.check_passed and c.severity == "CRITICAL")
    high_fail = sum(1 for c in checks if not c.check_passed and c.severity == "HIGH")
    blockers: List[str] = []
    if not r21_report:
        blockers.append("SOURCE_R21_REPORT_MISSING")
    if not lifecycle:
        blockers.append("SOURCE_R21_LIFECYCLE_TRADES_MISSING")
    if critical_fail:
        blockers.append("CRITICAL_R22_0_OPERATOR_GATE_FAILURES_PRESENT")
    if high_fail:
        blockers.append("HIGH_R22_0_OPERATOR_GATE_FAILURES_PRESENT")
    passed = not blockers

    _write_csv(output_dir / "operator_controls.csv", [asdict(row) for row in controls])
    _write_csv(output_dir / "operator_alerts.csv", [asdict(row) for row in alerts])
    _write_csv(output_dir / "operator_dashboard_panels.csv", [asdict(row) for row in panels])
    _write_csv(output_dir / "operator_runtime_logs.csv", [asdict(row) for row in logs])
    _write_csv(output_dir / "operator_control_center_checks.csv", [asdict(row) for row in checks])
    _write_csv(output_dir / "r22_0_artifact_manifest.csv", [
        {"artifact_name": "operator_control_center_index.html", "artifact_type": "dashboard", "created": True},
        {"artifact_name": "operator_controls.csv", "artifact_type": "controls", "created": True},
        {"artifact_name": "operator_alerts.csv", "artifact_type": "alerts", "created": True},
        {"artifact_name": "operator_dashboard_panels.csv", "artifact_type": "panels", "created": True},
        {"artifact_name": "operator_runtime_logs.csv", "artifact_type": "logs", "created": True},
        {"artifact_name": "operator_control_center_checks.csv", "artifact_type": "checks", "created": True},
        {"artifact_name": "operator_control_center_report.json", "artifact_type": "report", "created": True},
    ])

    report = {
        "operator_control_center_status": STATUS_COMPLETED,
        "operator_control_center_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_r21_report_loaded": bool(r21_report),
        "source_r21_decision": r21_report.get("full_paper_runtime_decision"),
        "source_lifecycle_trade_count": len(lifecycle),
        "open_paper_trade_count": sum(1 for row in lifecycle if row.get("lifecycle_status") == "OPEN_PAPER_INTERNAL"),
        "closed_paper_trade_count": sum(1 for row in lifecycle if row.get("lifecycle_status") == "CLOSED_PAPER_INTERNAL"),
        "performance_metric_count": len(metrics),
        "operator_control_count": len(controls),
        "safe_enabled_control_count": sum(1 for c in controls if c.safe_enabled),
        "locked_control_count": sum(1 for c in controls if c.locked),
        "unsafe_enabled_control_count": sum(1 for c in controls if c.unsafe_enabled),
        "alert_count": len(alerts),
        "triggered_alert_count": sum(1 for a in alerts if a.triggered),
        "critical_triggered_alert_count": sum(1 for a in alerts if a.triggered and a.severity == "CRITICAL"),
        "high_triggered_alert_count": sum(1 for a in alerts if a.triggered and a.severity == "HIGH"),
        "dashboard_panel_count": len(panels),
        "dashboard_panels_read_only_pass_percent": _pct(panels, "read_only"),
        "runtime_log_count": len(logs),
        "operator_check_pass_percent": _pct(checks, "check_passed"),
        "operator_control_center_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        "dashboard_path": str(output_dir / "operator_control_center_index.html"),
        **FLAGS,
        "risk_final_authority": True,
        "next_pre_api_pre_live_safety_architecture_mega_pack_allowed": passed,
        "next_operator_control_center_repair_required": not passed,
        "next_api_key_design_review_allowed": False,
        "next_private_endpoint_review_allowed": False,
        "next_signed_request_review_allowed": False,
        "next_order_endpoint_review_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "operator_control_center_report.json", report)
    render_dashboard(output_dir, report, lifecycle, metrics, alerts, controls)

    if progress:
        for key in [
            "operator_control_center_status","operator_control_center_decision","version","target_candidate_id",
            "source_r21_decision","source_lifecycle_trade_count","open_paper_trade_count","closed_paper_trade_count",
            "performance_metric_count","operator_control_count","safe_enabled_control_count","locked_control_count",
            "unsafe_enabled_control_count","alert_count","triggered_alert_count","critical_triggered_alert_count",
            "high_triggered_alert_count","dashboard_panel_count","dashboard_panels_read_only_pass_percent",
            "runtime_log_count","operator_check_pass_percent","operator_control_center_created","runtime_controls_created",
            "alert_layer_created","dashboard_panels_created","export_report_links_created","paper_runtime_only",
            "full_internal_paper_lifecycle_only","safe_local_controls_only","api_key_required","api_key_input_allowed",
            "private_endpoint_used","signed_request_used","order_endpoint_used","external_submit_allowed",
            "real_order_request_created","real_order_submitted","live_trading_enabled","live_button_enabled",
            "api_key_button_enabled","order_button_enabled","runtime_publish_allowed","config_write_allowed",
            "operator_control_center_passed","critical_gate_fail_count","high_gate_fail_count","risk_final_authority",
            "next_pre_api_pre_live_safety_architecture_mega_pack_allowed","next_operator_control_center_repair_required",
            "next_real_order_allowed","next_live_trading_allowed","blocker_summary","dashboard_path",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_operator_control_center_alerts_runtime_controls_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_operator_control_center_alerts_runtime_controls_mega_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r21-input-dir", default=str(DEFAULT_R21_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_operator_control_center_alerts_runtime_controls_mega_pack(
        r21_input_dir=args.r21_input_dir,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
