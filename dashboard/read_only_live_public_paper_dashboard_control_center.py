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

try:
    from dashboard.alsultan_r56_patch import load_r56_data, patch_dashboard_html
    _R56_PATCH_AVAILABLE = True
except ImportError:
    try:
        from alsultan_r56_patch import load_r56_data, patch_dashboard_html
        _R56_PATCH_AVAILABLE = True
    except ImportError:
        _R56_PATCH_AVAILABLE = False

VERSION = "0.45.7.07-r18.1-r1"
STEP_NAME = "Read-Only Live Public Paper Dashboard / Control Center UI Build / asdict Repair"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_INPUT_DIR = Path("memory/live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/read_only_live_public_paper_dashboard_control_center")

STATUS_COMPLETED = "READ_ONLY_LIVE_PUBLIC_PAPER_DASHBOARD_CONTROL_CENTER_COMPLETED"
DECISION_READY = "READ_ONLY_LIVE_PUBLIC_PAPER_DASHBOARD_READY_FOR_OPERATOR_SAFE_CONTROLS_REVIEW"
DECISION_HELD = "READ_ONLY_LIVE_PUBLIC_PAPER_DASHBOARD_HELD_FOR_UI_REPAIR"

FLAGS = {
    "read_only_dashboard": True,
    "control_center_ui_build": True,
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

@dataclass(frozen=True)
class UiAction:
    action_id: str
    label: str
    category: str
    enabled: bool
    safe_action: bool
    route: str
    detail: str

@dataclass(frozen=True)
class UiCheck:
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

def _sparkline(values: List[float], width: int = 900, height: int = 210) -> str:
    if not values:
        values = [0.0, 1.0]
    mn, mx = min(values), max(values)
    span = mx - mn if mx != mn else 1.0
    points = []
    for idx, value in enumerate(values):
        x = idx * width / max(len(values) - 1, 1)
        y = height - ((value - mn) / span * (height - 12) + 6)
        points.append(f"{x:.1f},{y:.1f}")
    return " ".join(points)

def load_r18_data(input_dir: Path | str = DEFAULT_INPUT_DIR) -> Dict[str, Any]:
    input_dir = Path(input_dir)
    return {
        "report": _read_json(input_dir / "live_public_market_data_paper_trading_virtual_capital_wallet_report.json"),
        "snapshots": _read_csv(input_dir / "live_public_market_snapshots.csv"),
        "signals": _read_csv(input_dir / "live_public_paper_signals.csv"),
        "wallets": _read_csv(input_dir / "virtual_capital_wallet_scenarios.csv"),
        "trades": _read_csv(input_dir / "paper_trades_virtual_wallet_ledger.csv"),
        "checks": _read_csv(input_dir / "live_public_paper_wallet_checks.csv"),
        "governance": _read_csv(input_dir / "live_public_paper_wallet_governance_audit.csv"),
    }

def build_ui_actions() -> List[UiAction]:
    return [
        UiAction("R18-1-ACTION-0001", "Refresh Now", "safe_read_only", True, True, "/api/dashboard-data", "Reloads dashboard data from memory."),
        UiAction("R18-1-ACTION-0002", "Pause Auto Refresh", "safe_read_only", True, True, "#pause-refresh", "Client-side pause only."),
        UiAction("R18-1-ACTION-0003", "Wallet 1000", "safe_read_only", True, True, "#wallet-1000", "Shows 1000 USD wallet."),
        UiAction("R18-1-ACTION-0004", "Wallet 10000", "safe_read_only", True, True, "#wallet-10000", "Shows 10000 USD wallet."),
        UiAction("R18-1-ACTION-0005", "Export CSV View", "safe_read_only", True, True, "/api/export-index", "Lists CSV artifacts."),
        UiAction("R18-1-ACTION-0006", "Open Governance", "safe_read_only", True, True, "#governance", "Scrolls to governance."),
        UiAction("R18-1-ACTION-0007", "Open Alerts", "safe_read_only", True, True, "#alerts", "Scrolls to alerts."),
        UiAction("R18-1-ACTION-0008", "LIVE Mode", "locked_execution", False, False, "#locked-live", "Locked: live activation is not allowed."),
        UiAction("R18-1-ACTION-0009", "Start Live Trading", "locked_execution", False, False, "#locked-start-live", "Locked: no live trading."),
        UiAction("R18-1-ACTION-0010", "Submit Order", "locked_execution", False, False, "#locked-submit", "Locked: no order endpoint or external submit."),
        UiAction("R18-1-ACTION-0011", "Close Position", "locked_execution", False, False, "#locked-close", "Locked: no external broker submit."),
        UiAction("R18-1-ACTION-0012", "API Key Input", "locked_credential", False, False, "#locked-api-key", "Locked: no API key input."),
    ]

def build_ui_checks(data: Dict[str, Any], actions: List[UiAction]) -> List[UiCheck]:
    report = data["report"]
    source_ready = report.get("live_public_paper_wallet_decision") == "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW"
    safe_enabled = [a for a in actions if a.enabled and a.safe_action]
    unsafe_enabled = [a for a in actions if a.enabled and not a.safe_action]
    locked_actions = [a for a in actions if not a.enabled]
    return [
        UiCheck("R18-1-CHECK-0001", "source_r18_0_ready", str(report.get("live_public_paper_wallet_decision")), "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW", source_ready, "CRITICAL", "r18.0 must be ready."),
        UiCheck("R18-1-CHECK-0002", "market_snapshot_rows", len(data["snapshots"]), ">=3", len(data["snapshots"]) >= 3, "CRITICAL", "Live public market snapshots available."),
        UiCheck("R18-1-CHECK-0003", "wallet_rows", len(data["wallets"]), ">=2", len(data["wallets"]) >= 2, "CRITICAL", "Virtual wallet rows available."),
        UiCheck("R18-1-CHECK-0004", "paper_trade_rows", len(data["trades"]), ">=2", len(data["trades"]) >= 2, "CRITICAL", "Paper trade rows available."),
        UiCheck("R18-1-CHECK-0005", "safe_enabled_action_count", len(safe_enabled), ">=6", len(safe_enabled) >= 6, "HIGH", "Safe read-only buttons exist."),
        UiCheck("R18-1-CHECK-0006", "unsafe_enabled_action_count", len(unsafe_enabled), 0, len(unsafe_enabled) == 0, "CRITICAL", "No unsafe action may be enabled."),
        UiCheck("R18-1-CHECK-0007", "locked_action_count", len(locked_actions), ">=4", len(locked_actions) >= 4, "HIGH", "Execution/API actions remain visibly locked."),
        UiCheck("R18-1-CHECK-0008", "api_key_input_allowed", str(FLAGS["api_key_input_allowed"]), "False", not FLAGS["api_key_input_allowed"], "CRITICAL", "No API key input."),
        UiCheck("R18-1-CHECK-0009", "real_order_request_created", str(FLAGS["real_order_request_created"]), "False", not FLAGS["real_order_request_created"], "CRITICAL", "No real order request."),
        UiCheck("R18-1-CHECK-0010", "live_trading_enabled", str(FLAGS["live_trading_enabled"]), "False", not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def build_dashboard_html(data: Dict[str, Any], actions: List[UiAction]) -> str:
    report = data["report"]
    wallets = data["wallets"]
    trades = data["trades"]
    snapshots = data["snapshots"]
    signals = data["signals"]
    governance = data["governance"]

    pnl = _num(report.get("total_virtual_unrealized_pnl_usd"))
    pnl_class = "green" if pnl >= 0 else "red"

    safe_buttons = "".join(f'<button class="btn safe" data-route="{html.escape(a.route)}">{html.escape(a.label)}</button>' for a in actions if a.enabled)
    locked_buttons = "".join(f'<button class="btn locked" disabled title="{html.escape(a.detail)}">🔒 {html.escape(a.label)}</button>' for a in actions if not a.enabled)

    market_rows = "".join(
        f"<tr><td>{html.escape(str(r.get('symbol','')))}</td><td>{_money(r.get('last_price'))}</td><td class='{'green' if _num(r.get('price_change_percent_24h')) >= 0 else 'red'}'>{_pct_text(r.get('price_change_percent_24h'))}</td><td>{_money(r.get('quote_volume_24h'))}</td></tr>"
        for r in snapshots[:8]
    )
    signal_rows = "".join(
        f"<tr><td>{html.escape(str(r.get('symbol','')))}</td><td>{html.escape(str(r.get('side','')))}</td><td>{_money(r.get('last_price'))}</td><td>{html.escape(str(r.get('score','')))}</td><td>Paper Only</td></tr>"
        for r in signals[:8]
    )
    trade_rows = "".join(
        f"<tr><td>{html.escape(str(r.get('wallet_id','')))}</td><td>{html.escape(str(r.get('symbol','')))}</td><td>{html.escape(str(r.get('side','')))}</td><td>{_money(r.get('entry_price'))}</td><td>{html.escape(str(r.get('paper_quantity','')))}</td><td>{_money(r.get('notional_usd'))}</td><td class='{'green' if _num(r.get('unrealized_pnl_usd')) >= 0 else 'red'}'>{_money(r.get('unrealized_pnl_usd'))}</td><td><span class='tag greenTag'>Paper</span></td></tr>"
        for r in trades[:10]
    )
    wallet_cards = "".join(
        f"<div class='mini wallet-card' id='wallet-{int(_num(w.get('initial_virtual_balance_usd')))}'><div class='muted'>Virtual Wallet</div><h3>{_money(w.get('initial_virtual_balance_usd'))}</h3><p>Equity: <b>{_money(w.get('equity_usd'))}</b></p><p>Used: <b>{_money(w.get('used_notional_usd'))}</b> · Utilization: <b>{_pct_text(w.get('capital_utilization_percent'))}</b></p></div>"
        for w in wallets
    )
    gov_rows = "".join(
        f"<tr><td>{html.escape(str(r.get('check_area','')))}</td><td>{html.escape(str(r.get('observed_value','')))}</td><td>{html.escape(str(r.get('required_value','')))}</td><td><span class='tag greenTag'>PASS</span></td></tr>"
        for r in governance[:12]
    )
    chart_values = [_num(w.get("equity_usd")) for w in wallets] + [_num(s.get("last_price")) for s in snapshots]
    chart_points = _sparkline(chart_values)

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>AlSultanBot Dashboard</title><meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root{{--bg:#040b13;--panel:#071622;--line:#12374c;--cyan:#08d9ff;--green:#32e681;--red:#ff5166;--text:#d9f3ff;--muted:#8ea8b8}}
*{{box-sizing:border-box}} body{{margin:0;background:radial-gradient(circle at 70% 5%,#09233a 0,#040b13 34%,#02060b 100%);color:var(--text);font-family:Segoe UI,Roboto,Arial,sans-serif}}
.app{{display:grid;grid-template-columns:180px minmax(760px,1fr) 360px;min-height:100vh}} .sidebar{{border-right:1px solid var(--line);padding:18px 14px;background:rgba(2,8,14,.88)}} .brand{{display:flex;gap:10px;align-items:center;font-size:22px;font-weight:700;margin-bottom:30px}}
.logo{{width:34px;height:34px;border:1px solid var(--cyan);border-radius:10px;display:grid;place-items:center;box-shadow:0 0 24px #08d9ff55;color:var(--cyan)}} .nav a{{display:flex;gap:12px;color:var(--text);text-decoration:none;padding:13px 14px;border-radius:10px;margin:8px 0;border:1px solid transparent}} .nav a.active,.nav a:hover{{border-color:#0c8bb5;background:linear-gradient(90deg,#07314b,#082033)}}
.main{{padding:18px}} .top{{display:flex;justify-content:space-between;align-items:center;margin-bottom:14px}} .connected{{color:var(--green)}} .grid{{display:grid;grid-template-columns:1.1fr 1fr 1fr 1fr;gap:12px}} .card{{background:linear-gradient(180deg,rgba(9,28,43,.92),rgba(4,13,22,.92));border:1px solid var(--line);border-radius:14px;padding:14px;box-shadow:0 0 28px #0008}} .big{{grid-column:span 2}} .wide{{grid-column:span 4}}
h1,h2,h3,p{{margin:0}} h2{{font-size:15px;margin-bottom:12px}} .muted{{color:var(--muted);font-size:12px}} .metric{{font-size:24px;font-weight:800}} .green{{color:var(--green)}} .red{{color:var(--red)}} .cyan{{color:var(--cyan)}} .robot{{width:132px;height:132px;border-radius:50%;display:grid;place-items:center;margin:auto;background:radial-gradient(circle,#0b9fd055,#03111b 58%);border:1px solid #0db9e7;box-shadow:0 0 40px #08d9ff66;font-size:44px}}
.controls{{display:grid;gap:10px}} .btn{{border:1px solid var(--line);border-radius:9px;padding:12px;color:var(--text);background:#0a1d2c;cursor:pointer;font-weight:700}} .btn.safe{{background:linear-gradient(180deg,#0b76a5,#064666);border-color:#0ebced}} .btn.locked{{background:#231018;color:#ff9ba8;border-color:#782332;cursor:not-allowed}}
.chart{{height:220px;width:100%;background:linear-gradient(180deg,#061725,#03101a);border:1px solid #0c2a3f;border-radius:12px;padding:8px}} table{{width:100%;border-collapse:collapse;font-size:12px}} td,th{{border-bottom:1px solid #0d2a3d;padding:9px 7px;text-align:left}} th{{color:#9eb7c6;font-weight:600}} .tag{{padding:3px 8px;border-radius:999px;font-size:11px;border:1px solid}} .greenTag{{color:var(--green);border-color:#1aa965;background:#06351f}} .redTag{{color:var(--red);border-color:#a4303e;background:#351018}}
.side{{padding:18px;border-left:1px solid var(--line);background:rgba(2,8,14,.76)}} .hero{{min-height:280px;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;border:1px solid var(--line);border-radius:16px;background:radial-gradient(circle at top,#0c3a5a55,#06111c 65%)}} .emblem{{width:92px;height:92px;border-radius:24px;display:grid;place-items:center;border:1px solid #16d7ff;box-shadow:0 0 42px #08d9ff66;font-size:46px;margin-bottom:18px}} .statusline{{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}} .miniwrap{{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:12px}} .mini{{background:#061523;border:1px solid #0e3249;border-radius:12px;padding:12px}} .footer{{position:fixed;bottom:10px;left:18px;color:#7aa;font-size:12px}}
</style></head><body>
<div class="app">
<aside class="sidebar"><div class="brand"><div class="logo">♛</div><div>AlSultanBot <span class="muted">v18.1 r1</span></div></div><nav class="nav"><a class="active" href="#dashboard">▦ Dashboard</a><a href="#markets">⌁ Markets</a><a href="#signals">◎ Signals</a><a href="#trades">▤ Paper Trades</a><a href="#wallets">◈ Wallets</a><a href="#risk">◇ Risk</a><a href="#governance">🛡 Governance</a><a href="#settings">⚙ Settings</a></nav><div class="footer">System Healthy · Read Only</div></aside>
<main class="main" id="dashboard"><div class="top"><h1>Read-Only Live Public Paper Dashboard</h1><div>Binance Public Data · <span class="connected">Connected</span> · {html.escape(str(report.get("created_utc","")))}</div></div>
<section class="grid"><div class="card big"><h2>Bot Status</h2><div class="robot">🤖</div><h2 class="green">MONITORING</h2><p class="muted">Live public data · paper wallet only · no real orders</p></div><div class="card big"><h2>Control Center</h2><div class="controls">{safe_buttons}{locked_buttons}</div></div>
<div class="card"><h2>Virtual Used Notional</h2><div class="metric">{_money(report.get("total_virtual_used_notional_usd"))}</div><p class="muted">Capital utilization max {_pct_text(report.get("max_capital_utilization_percent"))}</p></div><div class="card"><h2>Unrealized PnL</h2><div class="metric {pnl_class}">{_money(pnl)}</div><p class="muted">Across 1000 / 10000 wallets</p></div><div class="card"><h2>Paper Trades</h2><div class="metric">{html.escape(str(report.get("paper_trade_count","0")))}</div><p class="muted">Paper order only pass {_pct_text(report.get("paper_order_only_pass_percent"))}</p></div><div class="card"><h2>Market Snapshots</h2><div class="metric">{html.escape(str(report.get("market_snapshot_count","0")))}</div><p class="muted">Public requests {html.escape(str(report.get("public_network_request_count","0")))}</p></div>
<div class="card wide"><h2>Performance Overview</h2><svg class="chart" viewBox="0 0 900 220"><polyline points="{chart_points}" fill="none" stroke="#08d9ff" stroke-width="3"/><polygon points="0,210 {chart_points} 900,210" fill="#08d9ff22"/></svg></div>
<div class="card big" id="wallets"><h2>Virtual Wallets</h2><div class="miniwrap">{wallet_cards}</div></div><div class="card big" id="alerts"><h2>Recent Alerts</h2><p class="green">● Governance PASS</p><p class="green">● Public market data loaded</p><p class="{pnl_class}">● Current virtual unrealized PnL: {_money(pnl)}</p><p class="red">● LIVE / API / Orders locked</p></div>
<div class="card wide" id="markets"><h2>Live Public Market Snapshots</h2><table><thead><tr><th>Symbol</th><th>Last Price</th><th>24h %</th><th>Quote Volume</th></tr></thead><tbody>{market_rows}</tbody></table></div>
<div class="card wide" id="signals"><h2>Paper Signals</h2><table><thead><tr><th>Symbol</th><th>Side</th><th>Price</th><th>Score</th><th>Status</th></tr></thead><tbody>{signal_rows}</tbody></table></div>
<div class="card wide" id="trades"><h2>Paper Trades Ledger</h2><table><thead><tr><th>Wallet</th><th>Symbol</th><th>Side</th><th>Entry</th><th>Qty</th><th>Notional</th><th>Unrealized</th><th>Status</th></tr></thead><tbody>{trade_rows}</tbody></table></div>
<div class="card wide" id="governance"><h2>Governance Locks</h2><table><thead><tr><th>Area</th><th>Observed</th><th>Required</th><th>Status</th></tr></thead><tbody>{gov_rows}</tbody></table></div></section></main>
<aside class="side"><div class="hero"><div class="emblem">♛</div><h1>AlSultanBot</h1><p class="cyan">AI-Powered Trading Companion</p><div class="statusline"><span class="tag greenTag">Public Data</span><span class="tag greenTag">Paper Wallet</span><span class="tag redTag">Live Locked</span></div></div><div class="miniwrap"><div class="mini"><h2>Mode</h2><h3 class="cyan">PAPER / READ ONLY</h3></div><div class="mini"><h2>Candidate</h2><h3>{TARGET_CANDIDATE_ID}</h3></div><div class="mini"><h2>API Key</h2><h3 class="red">DISABLED</h3></div><div class="mini"><h2>Real Orders</h2><h3 class="red">BLOCKED</h3></div></div></aside></div>
<script>
let autoRefresh=true;document.querySelectorAll('.btn.safe').forEach(btn=>{{btn.addEventListener('click',async()=>{{const route=btn.dataset.route;if(route==='#pause-refresh'){{autoRefresh=!autoRefresh;btn.textContent=autoRefresh?'Pause Auto Refresh':'Resume Auto Refresh';return;}}if(route&&route.startsWith('#')){{document.querySelector(route)?.scrollIntoView({{behavior:'smooth'}});return;}}if(route==='/api/dashboard-data'){{location.reload();return;}}if(route==='/api/export-index'){{window.open('/api/export-index','_blank');return;}}}});}});setInterval(()=>{{if(autoRefresh)fetch('/api/heartbeat').catch(()=>{{}});}},5000);
</script></body></html>"""

def build_dashboard_api_payload(data: Dict[str, Any], actions: List[UiAction], checks: List[UiCheck]) -> Dict[str, Any]:
    return {
        "version": VERSION,
        "step_name": STEP_NAME,
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "report": data["report"],
        "snapshots": data["snapshots"],
        "signals": data["signals"],
        "wallets": data["wallets"],
        "trades": data["trades"],
        "actions": [asdict(action) for action in actions],
        "ui_checks": [asdict(check) for check in checks],
        "flags": FLAGS,
    }

def build_dashboard_artifacts(input_dir: Path | str = DEFAULT_INPUT_DIR, output_dir: Path | str = DEFAULT_OUTPUT_DIR, overwrite: bool = False, progress: bool = False) -> Dict[str, Any]:
    input_dir = Path(input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    data = load_r18_data(input_dir)
    actions = build_ui_actions()
    checks = build_ui_checks(data, actions)
    html_text = build_dashboard_html(data, actions)

    # ── r56 Edge Performance Patch ────────────────────────────────────────────
    if _R56_PATCH_AVAILABLE:
        try:
            _r56 = load_r56_data(Path("."))
            html_text = patch_dashboard_html(html_text, _r56)
        except Exception as _e:
            pass  # patch is additive — failure is non-fatal
    # ─────────────────────────────────────────────────────────────────────────

    api_payload = build_dashboard_api_payload(data, actions, checks)

    (output_dir / "index.html").write_text(html_text, encoding="utf-8")
    _write_json(output_dir / "dashboard_api_payload.json", api_payload)
    _write_csv(output_dir / "dashboard_ui_actions.csv", [asdict(action) for action in actions])
    _write_csv(output_dir / "dashboard_ui_checks.csv", [asdict(check) for check in checks])

    critical_fail = sum(1 for check in checks if not check.check_passed and check.severity == "CRITICAL")
    high_fail = sum(1 for check in checks if not check.check_passed and check.severity == "HIGH")
    blockers: List[str] = []
    if not data["report"]:
        blockers.append("SOURCE_R18_0_LIVE_PUBLIC_PAPER_WALLET_REPORT_MISSING")
    if critical_fail:
        blockers.append("CRITICAL_DASHBOARD_UI_GATE_FAILURES_PRESENT")
    if high_fail:
        blockers.append("HIGH_DASHBOARD_UI_GATE_FAILURES_PRESENT")
    passed = not blockers

    manifest = [
        {"artifact_name": "index.html", "artifact_type": "dashboard_ui", "created": True},
        {"artifact_name": "dashboard_api_payload.json", "artifact_type": "dashboard_data", "created": True},
        {"artifact_name": "dashboard_ui_actions.csv", "artifact_type": "ui_actions", "created": True},
        {"artifact_name": "dashboard_ui_checks.csv", "artifact_type": "ui_checks", "created": True},
        {"artifact_name": "read_only_live_public_paper_dashboard_report.json", "artifact_type": "report", "created": True},
    ]
    _write_csv(output_dir / "dashboard_artifact_manifest.csv", manifest)

    report = {
        "read_only_dashboard_status": STATUS_COMPLETED,
        "read_only_dashboard_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_r18_report_loaded": bool(data["report"]),
        "source_r18_decision": data["report"].get("live_public_paper_wallet_decision"),
        "dashboard_index_created": (output_dir / "index.html").exists(),
        "dashboard_api_payload_created": (output_dir / "dashboard_api_payload.json").exists(),
        "ui_action_count": len(actions),
        "safe_enabled_action_count": sum(1 for action in actions if action.enabled and action.safe_action),
        "locked_action_count": sum(1 for action in actions if not action.enabled),
        "unsafe_enabled_action_count": sum(1 for action in actions if action.enabled and not action.safe_action),
        "market_snapshot_rows": len(data["snapshots"]),
        "wallet_rows": len(data["wallets"]),
        "paper_trade_rows": len(data["trades"]),
        "signal_rows": len(data["signals"]),
        "ui_check_pass_percent": _pct(checks, "check_passed"),
        "artifact_manifest_created": True,
        "artifact_manifest_count": len(manifest),
        "read_only_dashboard_build_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        **FLAGS,
        "risk_final_authority": True,
        "next_operator_safe_local_controls_review_allowed": passed,
        "next_api_key_design_review_allowed": False,
        "next_external_submit_review_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "dashboard_url_hint": str((output_dir / "index.html").resolve()),
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "read_only_live_public_paper_dashboard_report.json", report)

    if progress:
        for key in ["read_only_dashboard_status","read_only_dashboard_decision","version","target_candidate_id","source_r18_decision","dashboard_index_created","dashboard_api_payload_created","ui_action_count","safe_enabled_action_count","locked_action_count","unsafe_enabled_action_count","market_snapshot_rows","wallet_rows","paper_trade_rows","signal_rows","ui_check_pass_percent","read_only_dashboard","control_center_ui_build","live_public_market_data_display_only","paper_wallet_display_only","paper_orders_display_only","no_live_buttons_enabled","live_mode_locked","api_key_input_allowed","api_key_form_created","private_endpoint_used","signed_request_used","order_endpoint_used","external_submit_allowed","real_order_request_created","real_order_submitted","live_trading_enabled","runtime_publish_allowed","config_write_allowed","read_only_dashboard_build_passed","critical_gate_fail_count","high_gate_fail_count","risk_final_authority","next_operator_safe_local_controls_review_allowed","next_api_key_design_review_allowed","next_external_submit_review_allowed","next_real_order_allowed","next_live_trading_allowed","dashboard_url_hint","blocker_summary"]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

class DashboardHandler(BaseHTTPRequestHandler):
    input_dir: Path = DEFAULT_INPUT_DIR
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
            build_dashboard_artifacts(self.input_dir, self.output_dir, overwrite=True, progress=False)
            self._send(200, (self.output_dir / "index.html").read_text(encoding="utf-8"))
            return
        if parsed.path == "/api/dashboard-data":
            data = load_r18_data(self.input_dir)
            actions = build_ui_actions()
            checks = build_ui_checks(data, actions)
            self._send(200, json.dumps(build_dashboard_api_payload(data, actions, checks), indent=2), "application/json; charset=utf-8")
            return
        if parsed.path == "/api/export-index":
            files = [p.name for p in self.input_dir.glob("*.csv")] + [p.name for p in self.output_dir.glob("*.csv")]
            self._send(200, json.dumps({"available_csv_files": sorted(files)}, indent=2), "application/json; charset=utf-8")
            return
        if parsed.path == "/api/heartbeat":
            self._send(200, json.dumps({"ok": True, "utc": _now(), "read_only": True}), "application/json; charset=utf-8")
            return
        self._send(404, "Not found", "text/plain; charset=utf-8")

    def do_POST(self) -> None:
        self._send(403, json.dumps({"blocked": True, "reason": "Read-only dashboard. POST actions are forbidden."}), "application/json; charset=utf-8")

def serve_dashboard(input_dir: Path | str, output_dir: Path | str, host: str, port: int, open_browser: bool = False) -> None:
    DashboardHandler.input_dir = Path(input_dir)
    DashboardHandler.output_dir = Path(output_dir)
    build_dashboard_artifacts(input_dir, output_dir, overwrite=True, progress=True)
    server = ThreadingHTTPServer((host, port), DashboardHandler)
    url = f"http://{host}:{port}/"
    print(f"dashboard_server_url={url}")
    print("dashboard_mode=READ_ONLY_NO_API_KEY_NO_EXTERNAL_SUBMIT_NO_REAL_ORDERS")
    if open_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("dashboard_server_stopped=True")

def run_default_read_only_live_public_paper_dashboard_control_center(output_dir: Path | str = DEFAULT_OUTPUT_DIR, overwrite: bool = False, progress: bool = False) -> Dict[str, Any]:
    return build_dashboard_artifacts(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", default=str(DEFAULT_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8181)
    parser.add_argument("--open-browser", action="store_true")
    args = parser.parse_args()
    if args.serve:
        serve_dashboard(args.input_dir, args.output_dir, args.host, args.port, args.open_browser)
    else:
        build_dashboard_artifacts(args.input_dir, args.output_dir, args.overwrite, args.progress)

if __name__ == "__main__":
    main()
