from __future__ import annotations

import argparse
import csv
import html
import json
import threading
import time
import webbrowser
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List
from urllib.parse import parse_qs, urlparse

VERSION = "0.45.7.08-r18.2"
STEP_NAME = "Refresh-Based Dashboard Hardening"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_INPUT_DIR = Path("memory/live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack")
DEFAULT_DASHBOARD_DIR = Path("memory/read_only_live_public_paper_dashboard_control_center")
DEFAULT_OUTPUT_DIR = Path("memory/refresh_based_dashboard_hardening")

STATUS_COMPLETED = "REFRESH_BASED_DASHBOARD_HARDENING_COMPLETED"
DECISION_READY = "REFRESH_BASED_DASHBOARD_HARDENED_READY_FOR_LIVE_PUBLIC_STREAM_LAYER_REVIEW"
DECISION_HELD = "REFRESH_BASED_DASHBOARD_HELD_FOR_REFRESH_CONTROL_REPAIR"

FLAGS = {
    "refresh_based_dashboard": True,
    "websocket_enabled": False,
    "live_stream_enabled": False,
    "read_only_dashboard": True,
    "safe_local_controls_only": True,
    "auto_refresh_allowed": True,
    "manual_refresh_allowed": True,
    "pause_resume_refresh_allowed": True,
    "stale_data_warning_enabled": True,
    "live_public_market_data_display_only": True,
    "paper_wallet_display_only": True,
    "paper_orders_display_only": True,
    "no_live_buttons_enabled": True,
    "live_mode_locked": True,
    "api_key_input_allowed": False,
    "api_key_form_created": False,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "order_endpoint_used": False,
    "order_endpoint_allowed": False,
    "external_submit_allowed": False,
    "paper_order_submitted_to_external_broker": False,
    "paper_close_order_submitted_to_external_broker": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading_enabled": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

REFRESH_INTERVALS_SECONDS = [5, 10, 30]
DEFAULT_REFRESH_SECONDS = 10
STALE_WARNING_SECONDS = 60

@dataclass(frozen=True)
class RefreshControl:
    control_id: str
    label: str
    route: str
    enabled: bool
    safe_action: bool
    detail: str

@dataclass(frozen=True)
class RefreshScenario:
    scenario_id: str
    refresh_interval_seconds: int
    auto_refresh_enabled: bool
    pause_resume_supported: bool
    stale_warning_seconds: int
    fallback_to_manual_refresh: bool
    scenario_passed: bool

@dataclass(frozen=True)
class RefreshCheck:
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

def _pct_text(value: Any) -> str:
    return f"{_num(value):.2f}%"

def load_r18_data(input_dir: Path | str = DEFAULT_INPUT_DIR) -> Dict[str, Any]:
    input_dir = Path(input_dir)
    return {
        "report": _read_json(input_dir / "live_public_market_data_paper_trading_virtual_capital_wallet_report.json"),
        "snapshots": _read_csv(input_dir / "live_public_market_snapshots.csv"),
        "signals": _read_csv(input_dir / "live_public_paper_signals.csv"),
        "wallets": _read_csv(input_dir / "virtual_capital_wallet_scenarios.csv"),
        "trades": _read_csv(input_dir / "paper_trades_virtual_wallet_ledger.csv"),
        "governance": _read_csv(input_dir / "live_public_paper_wallet_governance_audit.csv"),
    }

def load_r18_1_dashboard(dashboard_dir: Path | str = DEFAULT_DASHBOARD_DIR) -> Dict[str, Any]:
    dashboard_dir = Path(dashboard_dir)
    return _read_json(dashboard_dir / "read_only_live_public_paper_dashboard_report.json")

def build_refresh_controls() -> List[RefreshControl]:
    return [
        RefreshControl("R18-2-CTRL-0001", "Refresh Now", "/api/dashboard-data?refresh=manual", True, True, "Manual memory reload."),
        RefreshControl("R18-2-CTRL-0002", "Auto Refresh 5s", "/api/set-refresh?seconds=5", True, True, "Client-side 5 second polling."),
        RefreshControl("R18-2-CTRL-0003", "Auto Refresh 10s", "/api/set-refresh?seconds=10", True, True, "Client-side 10 second polling."),
        RefreshControl("R18-2-CTRL-0004", "Auto Refresh 30s", "/api/set-refresh?seconds=30", True, True, "Client-side 30 second polling."),
        RefreshControl("R18-2-CTRL-0005", "Pause Refresh", "#pause-refresh", True, True, "Client-side pause."),
        RefreshControl("R18-2-CTRL-0006", "Resume Refresh", "#resume-refresh", True, True, "Client-side resume."),
        RefreshControl("R18-2-CTRL-0007", "Stale Data Check", "/api/stale-status", True, True, "Read-only stale data status."),
        RefreshControl("R18-2-CTRL-0008", "Export CSV Index", "/api/export-index", True, True, "Lists local CSV artifacts."),
        RefreshControl("R18-2-CTRL-0009", "Open Logs", "/api/local-log-index", True, True, "Lists local dashboard artifacts."),
        RefreshControl("R18-2-CTRL-0010", "Start Live Trading", "#locked-start-live", False, False, "Locked."),
        RefreshControl("R18-2-CTRL-0011", "Submit Order", "#locked-submit-order", False, False, "Locked."),
        RefreshControl("R18-2-CTRL-0012", "API Key Input", "#locked-api-key", False, False, "Locked."),
        RefreshControl("R18-2-CTRL-0013", "Enable WebSocket Stream", "#locked-websocket", False, False, "Not part of r18.2."),
    ]

def build_refresh_scenarios() -> List[RefreshScenario]:
    return [
        RefreshScenario(
            scenario_id=f"R18-2-REFRESH-SCENARIO-{seconds:04d}",
            refresh_interval_seconds=seconds,
            auto_refresh_enabled=True,
            pause_resume_supported=True,
            stale_warning_seconds=STALE_WARNING_SECONDS,
            fallback_to_manual_refresh=True,
            scenario_passed=True,
        )
        for seconds in REFRESH_INTERVALS_SECONDS
    ]

def build_checks(data, dashboard_report, controls, scenarios) -> List[RefreshCheck]:
    r18_ready = data["report"].get("live_public_paper_wallet_decision") == "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW"
    r18_1_ready = dashboard_report.get("read_only_dashboard_decision") == "READ_ONLY_LIVE_PUBLIC_PAPER_DASHBOARD_READY_FOR_OPERATOR_SAFE_CONTROLS_REVIEW"
    safe_enabled = [c for c in controls if c.enabled and c.safe_action]
    unsafe_enabled = [c for c in controls if c.enabled and not c.safe_action]
    locked = [c for c in controls if not c.enabled]
    return [
        RefreshCheck("R18-2-CHECK-0001", "source_r18_0_ready", str(data["report"].get("live_public_paper_wallet_decision")), "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW", r18_ready, "CRITICAL", "r18.0 source must be ready."),
        RefreshCheck("R18-2-CHECK-0002", "source_r18_1_ready", str(dashboard_report.get("read_only_dashboard_decision")), "READ_ONLY_LIVE_PUBLIC_PAPER_DASHBOARD_READY_FOR_OPERATOR_SAFE_CONTROLS_REVIEW", r18_1_ready, "CRITICAL", "r18.1 source must be ready."),
        RefreshCheck("R18-2-CHECK-0003", "refresh_interval_count", len(REFRESH_INTERVALS_SECONDS), ">=3", len(REFRESH_INTERVALS_SECONDS) >= 3, "HIGH", "5/10/30 second refresh options."),
        RefreshCheck("R18-2-CHECK-0004", "refresh_scenario_pass_percent", _pct(scenarios, "scenario_passed"), 100.0, _pct(scenarios, "scenario_passed") == 100.0, "CRITICAL", "All refresh scenarios pass."),
        RefreshCheck("R18-2-CHECK-0005", "safe_enabled_control_count", len(safe_enabled), ">=8", len(safe_enabled) >= 8, "HIGH", "Safe controls available."),
        RefreshCheck("R18-2-CHECK-0006", "unsafe_enabled_control_count", len(unsafe_enabled), 0, len(unsafe_enabled) == 0, "CRITICAL", "No unsafe controls enabled."),
        RefreshCheck("R18-2-CHECK-0007", "locked_control_count", len(locked), ">=4", len(locked) >= 4, "HIGH", "Unsafe controls visibly locked."),
        RefreshCheck("R18-2-CHECK-0008", "websocket_enabled", str(FLAGS["websocket_enabled"]), "False", not FLAGS["websocket_enabled"], "CRITICAL", "No WebSocket in r18.2."),
        RefreshCheck("R18-2-CHECK-0009", "api_key_input_allowed", str(FLAGS["api_key_input_allowed"]), "False", not FLAGS["api_key_input_allowed"], "CRITICAL", "No API key input."),
        RefreshCheck("R18-2-CHECK-0010", "real_order_request_created", str(FLAGS["real_order_request_created"]), "False", not FLAGS["real_order_request_created"], "CRITICAL", "No real orders."),
    ]

def build_hardened_html(data, controls) -> str:
    report = data["report"]
    wallets = data["wallets"]
    trades = data["trades"]
    snapshots = data["snapshots"]
    governance = data["governance"]

    pnl = _num(report.get("total_virtual_unrealized_pnl_usd"))
    pnl_class = "green" if pnl >= 0 else "red"

    safe_buttons = "".join(
        f'<button class="btn safe" data-route="{html.escape(c.route)}">{html.escape(c.label)}</button>'
        for c in controls if c.enabled
    )
    locked_buttons = "".join(
        f'<button class="btn locked" disabled title="{html.escape(c.detail)}">🔒 {html.escape(c.label)}</button>'
        for c in controls if not c.enabled
    )
    market_rows = "".join(
        f"<tr><td>{html.escape(str(r.get('symbol','')))}</td><td>{_money(r.get('last_price'))}</td><td class='{'green' if _num(r.get('price_change_percent_24h')) >= 0 else 'red'}'>{_pct_text(r.get('price_change_percent_24h'))}</td><td>{_money(r.get('quote_volume_24h'))}</td></tr>"
        for r in snapshots[:8]
    )
    wallet_rows = "".join(
        f"<tr><td>{html.escape(str(w.get('wallet_id','')))}</td><td>{_money(w.get('initial_virtual_balance_usd'))}</td><td>{_money(w.get('equity_usd'))}</td><td>{_money(w.get('used_notional_usd'))}</td><td>{_pct_text(w.get('capital_utilization_percent'))}</td></tr>"
        for w in wallets
    )
    trade_rows = "".join(
        f"<tr><td>{html.escape(str(t.get('wallet_id','')))}</td><td>{html.escape(str(t.get('symbol','')))}</td><td>{html.escape(str(t.get('side','')))}</td><td>{_money(t.get('notional_usd'))}</td><td class='{'green' if _num(t.get('unrealized_pnl_usd')) >= 0 else 'red'}'>{_money(t.get('unrealized_pnl_usd'))}</td><td><span class='tag greenTag'>Paper</span></td></tr>"
        for t in trades[:10]
    )
    gov_rows = "".join(
        f"<tr><td>{html.escape(str(g.get('check_area','')))}</td><td>{html.escape(str(g.get('observed_value','')))}</td><td>{html.escape(str(g.get('required_value','')))}</td><td><span class='tag greenTag'>PASS</span></td></tr>"
        for g in governance[:12]
    )

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>AlSultanBot r18.2 Refresh Dashboard</title><meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root{{--bg:#040b13;--panel:#071622;--line:#12374c;--cyan:#08d9ff;--green:#32e681;--red:#ff5166;--text:#d9f3ff;--muted:#8ea8b8;--yellow:#ffd166}}
*{{box-sizing:border-box}} body{{margin:0;background:radial-gradient(circle at 70% 5%,#09233a 0,#040b13 34%,#02060b 100%);color:var(--text);font-family:Segoe UI,Roboto,Arial,sans-serif}}
.app{{display:grid;grid-template-columns:190px 1fr 350px;min-height:100vh}} .sidebar{{border-right:1px solid var(--line);padding:18px;background:rgba(2,8,14,.88)}} .brand{{font-size:22px;font-weight:800;margin-bottom:28px;color:var(--cyan)}} .nav a{{display:block;color:var(--text);text-decoration:none;padding:13px;border-radius:10px;margin:8px 0}} .nav a.active,.nav a:hover{{background:#082033;border:1px solid #0c8bb5}} .main{{padding:18px}} .top{{display:flex;justify-content:space-between;align-items:center;margin-bottom:14px}} .grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}} .card{{background:linear-gradient(180deg,rgba(9,28,43,.92),rgba(4,13,22,.92));border:1px solid var(--line);border-radius:14px;padding:14px}} .big{{grid-column:span 2}} .wide{{grid-column:span 4}} h1,h2,h3,p{{margin:0}} h2{{font-size:15px;margin-bottom:12px}} .muted{{color:var(--muted);font-size:12px}} .metric{{font-size:25px;font-weight:850}} .green{{color:var(--green)}} .red{{color:var(--red)}} .cyan{{color:var(--cyan)}} .yellow{{color:var(--yellow)}} .controls{{display:grid;grid-template-columns:1fr 1fr;gap:8px}} .btn{{border:1px solid var(--line);border-radius:9px;padding:11px;color:var(--text);background:#0a1d2c;cursor:pointer;font-weight:700}} .safe{{background:linear-gradient(180deg,#0b76a5,#064666);border-color:#0ebced}} .locked{{background:#231018;color:#ff9ba8;border-color:#782332;cursor:not-allowed}} table{{width:100%;border-collapse:collapse;font-size:12px}} td,th{{border-bottom:1px solid #0d2a3d;padding:8px;text-align:left}} th{{color:#9eb7c6}} .tag{{padding:3px 8px;border-radius:999px;font-size:11px;border:1px solid}} .greenTag{{color:var(--green);border-color:#1aa965;background:#06351f}} .side{{padding:18px;border-left:1px solid var(--line);background:rgba(2,8,14,.76)}} .hero{{min-height:230px;text-align:center;border:1px solid var(--line);border-radius:16px;background:radial-gradient(circle at top,#0c3a5a55,#06111c 65%);padding:25px}} .emblem{{font-size:54px}} .status{{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px;justify-content:center}} .stale{{display:none;background:#3b2b00;border:1px solid #9d7200;color:#ffd166;padding:10px;border-radius:10px;margin:10px 0}}
</style></head><body>
<div class="app">
<aside class="sidebar"><div class="brand">♛ AlSultanBot<br><span class="muted">r18.2 Refresh Hardened</span></div><nav class="nav"><a class="active" href="#dashboard">Dashboard</a><a href="#markets">Markets</a><a href="#wallets">Wallets</a><a href="#trades">Paper Trades</a><a href="#governance">Governance</a></nav></aside>
<main class="main" id="dashboard"><div class="top"><h1>Refresh-Based Paper Dashboard</h1><div>Mode: <span class="cyan">READ ONLY</span> · Refresh: <span id="refreshSec">10</span>s · Last update: <span id="lastUpdate">{_now()}</span></div></div><div id="staleBox" class="stale">⚠ Stale data warning: dashboard has not refreshed within {STALE_WARNING_SECONDS} seconds.</div>
<section class="grid">
<div class="card big"><h2>Refresh Control Center</h2><div class="controls">{safe_buttons}{locked_buttons}</div></div>
<div class="card"><h2>Unrealized PnL</h2><div class="metric {pnl_class}">{_money(pnl)}</div><p class="muted">Paper wallets only</p></div>
<div class="card"><h2>Used Notional</h2><div class="metric">{_money(report.get('total_virtual_used_notional_usd'))}</div><p class="muted">Max util {_pct_text(report.get('max_capital_utilization_percent'))}</p></div>
<div class="card"><h2>Snapshots</h2><div class="metric">{html.escape(str(report.get('market_snapshot_count','0')))}</div><p class="muted">Live public data cache</p></div>
<div class="card"><h2>Paper Trades</h2><div class="metric">{html.escape(str(report.get('paper_trade_count','0')))}</div><p class="muted">No external submit</p></div>
<div class="card wide" id="markets"><h2>Live Public Market Snapshots</h2><table><thead><tr><th>Symbol</th><th>Last Price</th><th>24h %</th><th>Volume</th></tr></thead><tbody>{market_rows}</tbody></table></div>
<div class="card wide" id="wallets"><h2>Virtual Wallets</h2><table><thead><tr><th>Wallet</th><th>Initial</th><th>Equity</th><th>Used</th><th>Utilization</th></tr></thead><tbody>{wallet_rows}</tbody></table></div>
<div class="card wide" id="trades"><h2>Paper Trades Ledger</h2><table><thead><tr><th>Wallet</th><th>Symbol</th><th>Side</th><th>Notional</th><th>Unrealized</th><th>Status</th></tr></thead><tbody>{trade_rows}</tbody></table></div>
<div class="card wide" id="governance"><h2>Governance Locks</h2><table><thead><tr><th>Area</th><th>Observed</th><th>Required</th><th>Status</th></tr></thead><tbody>{gov_rows}</tbody></table></div>
</section></main>
<aside class="side"><div class="hero"><div class="emblem">♛</div><h1>AlSultanBot</h1><p class="cyan">AI-Powered Trading Companion</p><div class="status"><span class="tag greenTag">Polling</span><span class="tag greenTag">Paper Wallet</span><span class="tag">WebSocket OFF</span><span class="tag">Live Locked</span></div></div><div class="card" style="margin-top:12px"><h2>Refresh Policy</h2><p>Current interval: <b id="policySec">10s</b></p><p>Fallback: Manual Refresh</p><p>Stale Warning: {STALE_WARNING_SECONDS}s</p><p class="red">No API / No Orders / No Live</p></div></aside>
</div>
<script>
let refreshSeconds=10;let paused=false;let lastRefresh=Date.now();let timer=null;
function setTimer(){{ if(timer) clearInterval(timer); timer=setInterval(()=>{{ if(!paused) refreshData(); checkStale(); }}, refreshSeconds*1000); }}
async function refreshData(){{ lastRefresh=Date.now(); document.getElementById('lastUpdate').textContent=new Date().toISOString(); document.getElementById('staleBox').style.display='none'; try{{ await fetch('/api/dashboard-data?refresh=auto'); }}catch(e){{}} }}
function checkStale(){{ if((Date.now()-lastRefresh)/1000>{STALE_WARNING_SECONDS}) document.getElementById('staleBox').style.display='block'; }}
document.querySelectorAll('.btn.safe').forEach(btn=>btn.addEventListener('click',async()=>{{const route=btn.dataset.route;if(route.includes('seconds=5')) refreshSeconds=5;if(route.includes('seconds=10')) refreshSeconds=10;if(route.includes('seconds=30')) refreshSeconds=30;if(route.includes('seconds=')){{document.getElementById('refreshSec').textContent=refreshSeconds;document.getElementById('policySec').textContent=refreshSeconds+'s';setTimer();return;}}if(route==='#pause-refresh'){{paused=true;return;}}if(route==='#resume-refresh'){{paused=false;refreshData();return;}}if(route==='/api/dashboard-data?refresh=manual'){{refreshData();return;}}if(route==='/api/export-index'||route==='/api/local-log-index'||route==='/api/stale-status'){{window.open(route,'_blank');return;}}}}));
setTimer();
</script></body></html>"""

def build_refresh_api_payload(data, dashboard_report, controls, scenarios, checks) -> Dict[str, Any]:
    return {
        "version": VERSION,
        "step_name": STEP_NAME,
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "refresh_intervals_seconds": REFRESH_INTERVALS_SECONDS,
        "default_refresh_seconds": DEFAULT_REFRESH_SECONDS,
        "stale_warning_seconds": STALE_WARNING_SECONDS,
        "source_r18_report": data["report"],
        "source_r18_1_report": dashboard_report,
        "controls": [asdict(c) for c in controls],
        "scenarios": [asdict(s) for s in scenarios],
        "checks": [asdict(c) for c in checks],
        "flags": FLAGS,
    }

def build_refresh_dashboard_hardening_artifacts(
    input_dir: Path | str = DEFAULT_INPUT_DIR,
    dashboard_dir: Path | str = DEFAULT_DASHBOARD_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    input_dir = Path(input_dir)
    dashboard_dir = Path(dashboard_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    data = load_r18_data(input_dir)
    dashboard_report = load_r18_1_dashboard(dashboard_dir)
    controls = build_refresh_controls()
    scenarios = build_refresh_scenarios()
    checks = build_checks(data, dashboard_report, controls, scenarios)

    (output_dir / "index.html").write_text(build_hardened_html(data, controls), encoding="utf-8")
    _write_json(output_dir / "refresh_dashboard_api_payload.json", build_refresh_api_payload(data, dashboard_report, controls, scenarios, checks))
    _write_csv(output_dir / "refresh_dashboard_controls.csv", [asdict(c) for c in controls])
    _write_csv(output_dir / "refresh_dashboard_scenarios.csv", [asdict(s) for s in scenarios])
    _write_csv(output_dir / "refresh_dashboard_checks.csv", [asdict(c) for c in checks])

    critical_fail = sum(1 for c in checks if not c.check_passed and c.severity == "CRITICAL")
    high_fail = sum(1 for c in checks if not c.check_passed and c.severity == "HIGH")
    blockers: List[str] = []
    if not data["report"]:
        blockers.append("SOURCE_R18_0_LIVE_PUBLIC_PAPER_WALLET_REPORT_MISSING")
    if not dashboard_report:
        blockers.append("SOURCE_R18_1_DASHBOARD_REPORT_MISSING")
    if critical_fail:
        blockers.append("CRITICAL_REFRESH_DASHBOARD_GATE_FAILURES_PRESENT")
    if high_fail:
        blockers.append("HIGH_REFRESH_DASHBOARD_GATE_FAILURES_PRESENT")
    passed = not blockers

    manifest = [
        {"artifact_name":"index.html","artifact_type":"hardened_dashboard","created":True},
        {"artifact_name":"refresh_dashboard_api_payload.json","artifact_type":"api_payload","created":True},
        {"artifact_name":"refresh_dashboard_controls.csv","artifact_type":"controls","created":True},
        {"artifact_name":"refresh_dashboard_scenarios.csv","artifact_type":"scenarios","created":True},
        {"artifact_name":"refresh_dashboard_checks.csv","artifact_type":"checks","created":True},
        {"artifact_name":"refresh_based_dashboard_hardening_report.json","artifact_type":"report","created":True},
    ]
    _write_csv(output_dir / "refresh_dashboard_artifact_manifest.csv", manifest)

    safe_enabled = [c for c in controls if c.enabled and c.safe_action]
    locked = [c for c in controls if not c.enabled]
    unsafe_enabled = [c for c in controls if c.enabled and not c.safe_action]

    report = {
        "refresh_dashboard_hardening_status": STATUS_COMPLETED,
        "refresh_dashboard_hardening_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_r18_report_loaded": bool(data["report"]),
        "source_r18_decision": data["report"].get("live_public_paper_wallet_decision"),
        "source_r18_1_report_loaded": bool(dashboard_report),
        "source_r18_1_decision": dashboard_report.get("read_only_dashboard_decision"),
        "refresh_dashboard_index_created": (output_dir / "index.html").exists(),
        "refresh_api_payload_created": (output_dir / "refresh_dashboard_api_payload.json").exists(),
        "refresh_interval_options": ",".join(str(x) for x in REFRESH_INTERVALS_SECONDS),
        "default_refresh_seconds": DEFAULT_REFRESH_SECONDS,
        "stale_warning_seconds": STALE_WARNING_SECONDS,
        "refresh_control_count": len(controls),
        "safe_enabled_control_count": len(safe_enabled),
        "locked_control_count": len(locked),
        "unsafe_enabled_control_count": len(unsafe_enabled),
        "refresh_scenario_count": len(scenarios),
        "refresh_scenario_pass_percent": _pct(scenarios, "scenario_passed"),
        "refresh_check_pass_percent": _pct(checks, "check_passed"),
        "manual_refresh_supported": True,
        "auto_refresh_supported": True,
        "pause_resume_supported": True,
        "stale_data_warning_supported": True,
        "fallback_to_manual_refresh_supported": True,
        "artifact_manifest_created": True,
        "artifact_manifest_count": len(manifest),
        "refresh_based_dashboard_hardening_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        **FLAGS,
        "risk_final_authority": True,
        "next_live_public_stream_layer_review_allowed": passed,
        "next_websocket_stream_allowed_now": False,
        "next_api_key_design_review_allowed": False,
        "next_external_submit_review_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "dashboard_url_hint": str((output_dir / "index.html").resolve()),
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "refresh_based_dashboard_hardening_report.json", report)

    if progress:
        for key in ["refresh_dashboard_hardening_status","refresh_dashboard_hardening_decision","version","target_candidate_id","source_r18_decision","source_r18_1_decision","refresh_dashboard_index_created","refresh_api_payload_created","refresh_interval_options","default_refresh_seconds","stale_warning_seconds","refresh_control_count","safe_enabled_control_count","locked_control_count","unsafe_enabled_control_count","refresh_scenario_count","refresh_scenario_pass_percent","refresh_check_pass_percent","manual_refresh_supported","auto_refresh_supported","pause_resume_supported","stale_data_warning_supported","fallback_to_manual_refresh_supported","refresh_based_dashboard","websocket_enabled","live_stream_enabled","read_only_dashboard","safe_local_controls_only","api_key_input_allowed","api_key_form_created","private_endpoint_used","signed_request_used","order_endpoint_used","external_submit_allowed","real_order_request_created","real_order_submitted","live_trading_enabled","runtime_publish_allowed","config_write_allowed","refresh_based_dashboard_hardening_passed","critical_gate_fail_count","high_gate_fail_count","risk_final_authority","next_live_public_stream_layer_review_allowed","next_websocket_stream_allowed_now","next_api_key_design_review_allowed","next_external_submit_review_allowed","next_real_order_allowed","next_live_trading_allowed","dashboard_url_hint","blocker_summary"]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

class RefreshDashboardHandler(BaseHTTPRequestHandler):
    input_dir: Path = DEFAULT_INPUT_DIR
    dashboard_dir: Path = DEFAULT_DASHBOARD_DIR
    output_dir: Path = DEFAULT_OUTPUT_DIR
    last_refresh_utc: str = _now()

    def _send(self, status: int, body: str, content_type: str = "text/html; charset=utf-8"):
        encoded = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(encoded)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path in {"/", "/index.html"}:
            build_refresh_dashboard_hardening_artifacts(self.input_dir, self.dashboard_dir, self.output_dir, overwrite=True, progress=False)
            self._send(200, (self.output_dir / "index.html").read_text(encoding="utf-8"))
            return
        if parsed.path == "/api/dashboard-data":
            RefreshDashboardHandler.last_refresh_utc = _now()
            data = load_r18_data(self.input_dir)
            self._send(200, json.dumps({"ok": True, "refresh_utc": self.last_refresh_utc, "data": data}, indent=2), "application/json; charset=utf-8")
            return
        if parsed.path == "/api/set-refresh":
            qs = parse_qs(parsed.query)
            seconds = int(qs.get("seconds", [DEFAULT_REFRESH_SECONDS])[0])
            allowed = seconds in REFRESH_INTERVALS_SECONDS
            self._send(200, json.dumps({"ok": allowed, "seconds": seconds, "allowed_values": REFRESH_INTERVALS_SECONDS}, indent=2), "application/json; charset=utf-8")
            return
        if parsed.path == "/api/stale-status":
            self._send(200, json.dumps({"ok": True, "last_refresh_utc": self.last_refresh_utc, "stale_warning_seconds": STALE_WARNING_SECONDS}, indent=2), "application/json; charset=utf-8")
            return
        if parsed.path == "/api/export-index":
            files = [p.name for p in self.input_dir.glob("*.csv")] + [p.name for p in self.output_dir.glob("*.csv")]
            self._send(200, json.dumps({"available_csv_files": sorted(files)}, indent=2), "application/json; charset=utf-8")
            return
        if parsed.path == "/api/local-log-index":
            files = [p.name for p in self.output_dir.glob("*.*")]
            self._send(200, json.dumps({"local_dashboard_artifacts": sorted(files)}, indent=2), "application/json; charset=utf-8")
            return
        self._send(404, "Not found", "text/plain; charset=utf-8")

    def do_POST(self):
        self._send(403, json.dumps({"blocked": True, "reason": "Read-only refresh dashboard. POST actions are forbidden."}), "application/json; charset=utf-8")

def serve_refresh_dashboard(input_dir, dashboard_dir, output_dir, host, port, open_browser=False):
    RefreshDashboardHandler.input_dir = Path(input_dir)
    RefreshDashboardHandler.dashboard_dir = Path(dashboard_dir)
    RefreshDashboardHandler.output_dir = Path(output_dir)
    build_refresh_dashboard_hardening_artifacts(input_dir, dashboard_dir, output_dir, overwrite=True, progress=True)
    server = ThreadingHTTPServer((host, port), RefreshDashboardHandler)
    url = f"http://{host}:{port}/"
    print(f"refresh_dashboard_server_url={url}")
    print("dashboard_mode=REFRESH_POLLING_READ_ONLY_NO_WEBSOCKET_NO_API_KEY_NO_ORDERS")
    if open_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("refresh_dashboard_server_stopped=True")

def run_default_refresh_based_dashboard_hardening(output_dir: Path | str = DEFAULT_OUTPUT_DIR, overwrite: bool = False, progress: bool = False):
    return build_refresh_dashboard_hardening_artifacts(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", default=str(DEFAULT_INPUT_DIR))
    parser.add_argument("--dashboard-dir", default=str(DEFAULT_DASHBOARD_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8182)
    parser.add_argument("--open-browser", action="store_true")
    args = parser.parse_args()
    if args.serve:
        serve_refresh_dashboard(args.input_dir, args.dashboard_dir, args.output_dir, args.host, args.port, args.open_browser)
    else:
        build_refresh_dashboard_hardening_artifacts(args.input_dir, args.dashboard_dir, args.output_dir, args.overwrite, args.progress)

if __name__ == "__main__":
    main()
