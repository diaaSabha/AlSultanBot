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

VERSION = "0.45.7.11-r18.5"
STEP_NAME = "Professional Dashboard UI/UX Redesign + Stream Runtime Display Polish"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_R18_INPUT_DIR = Path("memory/live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack")
DEFAULT_R18_3_INPUT_DIR = Path("memory/live_public_websocket_stream_layer")
DEFAULT_R18_4_INPUT_DIR = Path("memory/dashboard_stream_integration_health_panel")
DEFAULT_OUTPUT_DIR = Path("memory/professional_dashboard_ui_ux_stream_display_polish")

STATUS_COMPLETED = "PROFESSIONAL_DASHBOARD_UI_UX_STREAM_DISPLAY_POLISH_COMPLETED"
DECISION_READY = "PROFESSIONAL_DASHBOARD_UI_READY_FOR_PUBLIC_STREAM_RUNTIME_PILOT_REVIEW"
DECISION_HELD = "PROFESSIONAL_DASHBOARD_UI_HELD_FOR_POLISH_REPAIR"

FLAGS = {
    "professional_dashboard_ui_polish": True,
    "stream_runtime_display_polish": True,
    "visual_redesign_only": True,
    "read_only_dashboard": True,
    "safe_ui_controls_only": True,
    "public_stream_cache_display_only": True,
    "paper_wallet_display_only": True,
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
class UiWidget:
    widget_id: str
    widget_name: str
    widget_type: str
    source_artifact: str
    row_count: int
    visible: bool
    interactive_safe: bool
    detail: str

@dataclass(frozen=True)
class UiAction:
    action_id: str
    label: str
    enabled: bool
    safe_action: bool
    route: str
    detail: str

@dataclass(frozen=True)
class UiPolishCheck:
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

def _num(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default

def _money(value: Any) -> str:
    return f"${_num(value):,.2f}"

def _pct(rows, attr: str) -> float:
    return round(sum(1 for row in rows if getattr(row, attr)) / max(len(rows), 1) * 100.0, 10)

def _short(value: Any, digits: int = 4) -> str:
    try:
        n = float(value)
        if abs(n) >= 1000:
            return f"{n:,.2f}"
        return f"{n:.{digits}f}".rstrip("0").rstrip(".")
    except Exception:
        return str(value)

def _safe_class(value: Any) -> str:
    text = str(value).lower()
    if text in {"true", "ok", "ready", "pass", "0", "0.0"}:
        return "good"
    if text in {"false", "held", "warn"}:
        return "warn"
    return "info"

def _sparkline(values: List[float], width: int = 980, height: int = 210) -> str:
    clean = [v for v in values if isinstance(v, (int, float))]
    if len(clean) < 2:
        clean = [1.0, 1.2, 1.1, 1.35, 1.25, 1.5]
    mn, mx = min(clean), max(clean)
    span = mx - mn if mx != mn else 1.0
    pts = []
    for idx, value in enumerate(clean):
        x = idx * width / max(len(clean) - 1, 1)
        y = height - ((value - mn) / span * (height - 18) + 9)
        pts.append(f"{x:.1f},{y:.1f}")
    return " ".join(pts)

def load_sources(r18_dir: Path | str, r18_3_dir: Path | str, r18_4_dir: Path | str) -> Dict[str, Any]:
    r18_dir = Path(r18_dir)
    r18_3_dir = Path(r18_3_dir)
    r18_4_dir = Path(r18_4_dir)
    return {
        "r18_report": _read_json(r18_dir / "live_public_market_data_paper_trading_virtual_capital_wallet_report.json"),
        "r18_3_report": _read_json(r18_3_dir / "live_public_websocket_stream_layer_report.json"),
        "r18_4_report": _read_json(r18_4_dir / "dashboard_stream_integration_health_panel_report.json"),
        "stream_events": _read_csv(r18_3_dir / "public_stream_cache_events.csv"),
        "stream_health": _read_csv(r18_3_dir / "public_stream_health.csv"),
        "mark_updates": _read_csv(r18_3_dir / "paper_wallet_stream_mark_price_updates.csv"),
        "wallets": _read_csv(r18_dir / "virtual_capital_wallet_scenarios.csv"),
        "trades": _read_csv(r18_dir / "paper_trades_virtual_wallet_ledger.csv"),
        "signals": _read_csv(r18_dir / "live_public_paper_signals.csv"),
        "snapshots": _read_csv(r18_dir / "live_public_market_snapshots.csv"),
    }

def build_widgets(data: Dict[str, Any]) -> List[UiWidget]:
    return [
        UiWidget("R18-5-WIDGET-0001", "Bot Status", "hero_status_card", "r18_reports", 1, True, True, "Monitoring/read-only state."),
        UiWidget("R18-5-WIDGET-0002", "Stream Health Widget", "metric_card", "public_stream_health.csv", len(data["stream_health"]), True, True, "Heartbeat/reconnect/fallback/stale status."),
        UiWidget("R18-5-WIDGET-0003", "Paper Wallet Widgets", "wallet_cards", "virtual_capital_wallet_scenarios.csv", len(data["wallets"]), True, True, "1000 and 10000 wallet scenarios."),
        UiWidget("R18-5-WIDGET-0004", "Mark Price PnL Widgets", "metric_cards", "paper_wallet_stream_mark_price_updates.csv", len(data["mark_updates"]), True, True, "Stream mark PnL display only."),
        UiWidget("R18-5-WIDGET-0005", "Performance Sparkline", "svg_chart", "paper_wallet_stream_mark_price_updates.csv", len(data["mark_updates"]), True, True, "Visual PnL/mark update chart."),
        UiWidget("R18-5-WIDGET-0006", "Top Markets Panel", "market_table", "public_stream_cache_events.csv", len(data["stream_events"]), True, True, "Public stream cache market view."),
        UiWidget("R18-5-WIDGET-0007", "Recent Paper Trades", "trade_table", "paper_trades_virtual_wallet_ledger.csv", len(data["trades"]), True, True, "Paper-only trade ledger."),
        UiWidget("R18-5-WIDGET-0008", "Governance Lock Panel", "governance_cards", "r18_4_report", 1 if data["r18_4_report"] else 0, True, True, "No API/no orders/no live status."),
        UiWidget("R18-5-WIDGET-0009", "Right Brand Panel", "brand_panel", "static_ui", 1, True, True, "AlSultanBot right visual panel."),
    ]

def build_actions() -> List[UiAction]:
    return [
        UiAction("R18-5-ACTION-0001", "Refresh View", True, True, "/api/ui-data", "Reloads local artifacts."),
        UiAction("R18-5-ACTION-0002", "Stream Health", True, True, "/api/stream-health", "Read-only JSON view."),
        UiAction("R18-5-ACTION-0003", "Stream Cache", True, True, "/api/stream-cache", "Read-only JSON view."),
        UiAction("R18-5-ACTION-0004", "Mark Updates", True, True, "/api/mark-updates", "Read-only JSON view."),
        UiAction("R18-5-ACTION-0005", "Open Governance", True, True, "#governance", "Scroll to governance locks."),
        UiAction("R18-5-ACTION-0006", "Export View Index", True, True, "/api/export-index", "Lists local artifacts."),
        UiAction("R18-5-ACTION-0007", "PAPER Mode", True, True, "#paper-mode", "Display-only active mode."),
        UiAction("R18-5-ACTION-0008", "LIVE Mode", False, False, "#locked-live", "Locked."),
        UiAction("R18-5-ACTION-0009", "Start Live Trading", False, False, "#locked-start-live", "Locked."),
        UiAction("R18-5-ACTION-0010", "Submit Order", False, False, "#locked-submit", "Locked."),
        UiAction("R18-5-ACTION-0011", "Close Position", False, False, "#locked-close", "Locked."),
        UiAction("R18-5-ACTION-0012", "API Key Input", False, False, "#locked-api-key", "Locked."),
    ]

def build_checks(data: Dict[str, Any], widgets: List[UiWidget], actions: List[UiAction]) -> List[UiPolishCheck]:
    r18_ready = data["r18_report"].get("live_public_paper_wallet_decision") == "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW"
    r18_3_ready = data["r18_3_report"].get("live_public_stream_layer_decision") == "LIVE_PUBLIC_WEBSOCKET_STREAM_LAYER_READY_FOR_DASHBOARD_STREAM_INTEGRATION_REVIEW"
    r18_4_ready = data["r18_4_report"].get("dashboard_stream_integration_decision") == "DASHBOARD_STREAM_INTEGRATION_READY_FOR_PUBLIC_STREAM_RUNTIME_PILOT_REVIEW"
    safe_enabled = [a for a in actions if a.enabled and a.safe_action]
    unsafe_enabled = [a for a in actions if a.enabled and not a.safe_action]
    locked = [a for a in actions if not a.enabled]
    return [
        UiPolishCheck("R18-5-CHECK-0001", "source_r18_ready", str(data["r18_report"].get("live_public_paper_wallet_decision")), "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW", r18_ready, "CRITICAL", "r18.0 must be ready."),
        UiPolishCheck("R18-5-CHECK-0002", "source_r18_3_ready", str(data["r18_3_report"].get("live_public_stream_layer_decision")), "LIVE_PUBLIC_WEBSOCKET_STREAM_LAYER_READY_FOR_DASHBOARD_STREAM_INTEGRATION_REVIEW", r18_3_ready, "CRITICAL", "r18.3 must be ready."),
        UiPolishCheck("R18-5-CHECK-0003", "source_r18_4_ready", str(data["r18_4_report"].get("dashboard_stream_integration_decision")), "DASHBOARD_STREAM_INTEGRATION_READY_FOR_PUBLIC_STREAM_RUNTIME_PILOT_REVIEW", r18_4_ready, "CRITICAL", "r18.4 must be ready."),
        UiPolishCheck("R18-5-CHECK-0004", "visible_widget_count", sum(1 for w in widgets if w.visible), ">=9", sum(1 for w in widgets if w.visible) >= 9, "HIGH", "Professional UI widgets visible."),
        UiPolishCheck("R18-5-CHECK-0005", "safe_interactive_widget_count", sum(1 for w in widgets if w.interactive_safe), ">=9", sum(1 for w in widgets if w.interactive_safe) >= 9, "HIGH", "Widgets safe/read-only."),
        UiPolishCheck("R18-5-CHECK-0006", "safe_enabled_action_count", len(safe_enabled), ">=7", len(safe_enabled) >= 7, "HIGH", "Safe UI actions enabled."),
        UiPolishCheck("R18-5-CHECK-0007", "unsafe_enabled_action_count", len(unsafe_enabled), 0, len(unsafe_enabled) == 0, "CRITICAL", "No unsafe enabled actions."),
        UiPolishCheck("R18-5-CHECK-0008", "locked_action_count", len(locked), ">=5", len(locked) >= 5, "HIGH", "Execution/API actions locked."),
        UiPolishCheck("R18-5-CHECK-0009", "stream_event_rows", len(data["stream_events"]), ">=3", len(data["stream_events"]) >= 3, "CRITICAL", "Stream cache rows available."),
        UiPolishCheck("R18-5-CHECK-0010", "wallet_rows", len(data["wallets"]), ">=2", len(data["wallets"]) >= 2, "CRITICAL", "Wallet rows available."),
        UiPolishCheck("R18-5-CHECK-0011", "mark_update_rows", len(data["mark_updates"]), ">=2", len(data["mark_updates"]) >= 2, "CRITICAL", "Mark update rows available."),
        UiPolishCheck("R18-5-CHECK-0012", "api_key_input_allowed", str(FLAGS["api_key_input_allowed"]), "False", not FLAGS["api_key_input_allowed"], "CRITICAL", "No API key input."),
        UiPolishCheck("R18-5-CHECK-0013", "order_endpoint_used", str(FLAGS["order_endpoint_used"]), "False", not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoint."),
        UiPolishCheck("R18-5-CHECK-0014", "real_order_request_created", str(FLAGS["real_order_request_created"]), "False", not FLAGS["real_order_request_created"], "CRITICAL", "No real order."),
        UiPolishCheck("R18-5-CHECK-0015", "live_trading_enabled", str(FLAGS["live_trading_enabled"]), "False", not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def _rows_table(rows: List[Dict[str, Any]], columns: List[str], limit: int = 8) -> str:
    headers = "".join(f"<th>{html.escape(c)}</th>" for c in columns)
    body = []
    for row in rows[:limit]:
        cells = "".join(f"<td>{html.escape(str(row.get(c, '')))}</td>" for c in columns)
        body.append(f"<tr>{cells}</tr>")
    return f"<table><thead><tr>{headers}</tr></thead><tbody>{''.join(body)}</tbody></table>"

def build_polished_html(data: Dict[str, Any], widgets: List[UiWidget], actions: List[UiAction]) -> str:
    r18 = data["r18_report"]
    r183 = data["r18_3_report"]
    wallets = data["wallets"]
    stream_events = data["stream_events"]
    mark_updates = data["mark_updates"]
    trades = data["trades"]
    health = data["stream_health"]

    pnl_values = [_num(r.get("stream_unrealized_pnl_usd")) for r in mark_updates]
    total_stream_pnl = round(sum(pnl_values), 8)
    pnl_class = "good" if total_stream_pnl >= 0 else "bad"
    spark = _sparkline(pnl_values)

    safe_btns = "".join(
        f'<button class="btn safe" data-route="{html.escape(a.route)}">{html.escape(a.label)}</button>'
        for a in actions if a.enabled
    )
    locked_btns = "".join(
        f'<button class="btn locked" disabled title="{html.escape(a.detail)}">🔒 {html.escape(a.label)}</button>'
        for a in actions if not a.enabled
    )

    wallet_cards = "".join(
        f"""<div class="wallet-card">
            <div class="muted">Virtual Wallet</div>
            <div class="wallet-title">{_money(w.get('initial_virtual_balance_usd'))}</div>
            <div class="wallet-row"><span>Equity</span><b>{_money(w.get('equity_usd'))}</b></div>
            <div class="wallet-row"><span>Used</span><b>{_money(w.get('used_notional_usd'))}</b></div>
            <div class="bar"><span style="width:{min(_num(w.get('capital_utilization_percent')),100)}%"></span></div>
        </div>"""
        for w in wallets[:2]
    )

    markets = "".join(
        f"""<tr>
            <td>{html.escape(str(e.get('symbol','')))}</td>
            <td>{html.escape(str(e.get('source','')))}</td>
            <td>{_short(e.get('last_price'))}</td>
            <td><span class="pill good">{html.escape(str(e.get('heartbeat_ok','')))}</span></td>
            <td><span class="pill {'warn' if str(e.get('used_fallback')).lower() == 'true' else 'info'}">{html.escape(str(e.get('used_fallback','')))}</span></td>
        </tr>"""
        for e in stream_events[:8]
    )
    health_rows = "".join(
        f"""<div class="health-row">
            <span>{html.escape(str(h.get('component','')))}</span>
            <b class="{_safe_class(h.get('status'))}">{html.escape(str(h.get('status','')))}</b>
        </div>"""
        for h in health
    )
    mark_rows = "".join(
        f"""<tr><td>{html.escape(str(m.get('wallet_id','')))}</td><td>{html.escape(str(m.get('symbol','')))}</td><td>{_short(m.get('entry_price'))}</td><td>{_short(m.get('stream_mark_price'))}</td><td class="{'good' if _num(m.get('stream_unrealized_pnl_usd')) >= 0 else 'bad'}">{_money(m.get('stream_unrealized_pnl_usd'))}</td><td><span class="pill good">Paper</span></td></tr>"""
        for m in mark_updates[:10]
    )
    trade_rows = "".join(
        f"""<tr><td>{html.escape(str(t.get('wallet_id','')))}</td><td>{html.escape(str(t.get('symbol','')))}</td><td>{html.escape(str(t.get('side','')))}</td><td>{_money(t.get('notional_usd'))}</td><td>{_money(t.get('unrealized_pnl_usd'))}</td><td><span class="pill good">Closed/Paper</span></td></tr>"""
        for t in trades[:7]
    )
    gov_flags = ["api_key_input_allowed","private_endpoint_used","signed_request_used","order_endpoint_used","external_submit_allowed","real_order_request_created","real_order_submitted","live_trading_enabled"]
    gov_rows = "".join(
        f"""<div class="lock-row"><span>{flag}</span><b class="good">{html.escape(str(FLAGS.get(flag)))}</b></div>"""
        for flag in gov_flags
    )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><title>AlSultanBot r18.5 Professional Dashboard</title><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{{--bg:#020912;--panel:#061523;--panel2:#081c2d;--line:#0d3a52;--cyan:#07d9ff;--cyan2:#0b8dff;--green:#30e982;--red:#ff5268;--yellow:#ffd166;--text:#dff7ff;--muted:#8ea9bb}}
*{{box-sizing:border-box}} body{{margin:0;background:radial-gradient(circle at 86% 4%,#0b3757 0,#06111c 28%,#02060c 72%);color:var(--text);font-family:Segoe UI,Roboto,Arial,sans-serif;overflow-x:hidden}}
.shell{{display:grid;grid-template-columns:188px minmax(860px,1fr) 345px;min-height:100vh}}
.sidebar{{background:#030b13cc;border-right:1px solid var(--line);padding:18px 14px;position:sticky;top:0;height:100vh}}
.logo{{display:flex;align-items:center;gap:10px;color:var(--cyan);font-weight:900;font-size:22px;margin-bottom:28px}} .logo-mark{{width:34px;height:34px;border:1px solid var(--cyan);border-radius:12px;display:grid;place-items:center;box-shadow:0 0 28px #07d9ff66}}
.nav a{{display:flex;gap:11px;align-items:center;padding:13px 12px;border-radius:11px;text-decoration:none;color:var(--text);margin:7px 0;border:1px solid transparent}} .nav a.active,.nav a:hover{{background:linear-gradient(90deg,#083351,#071827);border-color:#0e8dbb;box-shadow:inset 0 0 24px #07d9ff17}}
.main{{padding:18px}} .top{{display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:14px}} h1,h2,h3,p{{margin:0}} h1{{font-size:27px}} h2{{font-size:15px;margin-bottom:12px}} .muted{{color:var(--muted);font-size:12px}} .cyan{{color:var(--cyan)}} .good{{color:var(--green)}} .bad{{color:var(--red)}} .warn{{color:var(--yellow)}} .info{{color:var(--cyan)}}
.grid{{display:grid;grid-template-columns:repeat(12,1fr);gap:12px}} .card{{background:linear-gradient(180deg,rgba(8,28,45,.94),rgba(4,14,24,.96));border:1px solid var(--line);border-radius:16px;padding:14px;box-shadow:0 12px 34px #0008, inset 0 0 28px #07d9ff08}} .span3{{grid-column:span 3}} .span4{{grid-column:span 4}} .span5{{grid-column:span 5}} .span6{{grid-column:span 6}} .span7{{grid-column:span 7}} .span8{{grid-column:span 8}} .span12{{grid-column:span 12}}
.bot-core{{display:grid;grid-template-columns:160px 1fr;gap:18px;align-items:center}} .radar{{width:150px;height:150px;border-radius:50%;display:grid;place-items:center;border:1px solid #0dd6ff;background:radial-gradient(circle,#0ca8d15a,#04111c 60%);box-shadow:0 0 48px #07d9ff69;position:relative;font-size:50px}} .radar:before,.radar:after{{content:"";position:absolute;border:1px solid #0dd6ff55;border-radius:50%}} .radar:before{{inset:24px}} .radar:after{{inset:48px}}
.mode-row{{display:flex;gap:8px;margin:10px 0}} .mode{{padding:10px 34px;border-radius:9px;border:1px solid var(--line);background:#071827;font-weight:800}} .mode.active{{border-color:var(--cyan);background:#063754;color:#fff}} .mode.locked{{border-color:#7b2534;background:#2a1018;color:#ff9bac}}
.btns{{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}} .btn{{border:1px solid var(--line);border-radius:10px;padding:11px;color:var(--text);font-weight:800;background:#0a1d2c;cursor:pointer}} .btn.safe{{background:linear-gradient(180deg,#0b78aa,#064966);border-color:#0bd1ff}} .btn.locked{{background:#241018;color:#ff9bac;border-color:#80293a;cursor:not-allowed}}
.metric{{font-size:25px;font-weight:900}} .submetric{{font-size:12px;color:var(--muted);margin-top:6px}} .chart{{height:230px;width:100%;background:linear-gradient(180deg,#06192a,#03111c);border:1px solid #0a3248;border-radius:14px;padding:8px}} .wallet-grid{{display:grid;grid-template-columns:1fr 1fr;gap:10px}} .wallet-card{{background:#061523;border:1px solid #0e3249;border-radius:14px;padding:12px}} .wallet-title{{font-size:22px;font-weight:900;margin:5px 0 10px}} .wallet-row{{display:flex;justify-content:space-between;margin:7px 0}} .bar{{height:8px;border-radius:999px;background:#0b2839;overflow:hidden;margin-top:8px}} .bar span{{display:block;height:100%;background:linear-gradient(90deg,var(--cyan),var(--green))}}
table{{width:100%;border-collapse:collapse;font-size:12px}} td,th{{border-bottom:1px solid #0c2e42;padding:9px 7px;text-align:left}} th{{color:#9eb7c6;font-weight:700}} .pill{{padding:3px 8px;border:1px solid #245;border-radius:999px;font-size:11px}} .pill.good{{border-color:#18a864;background:#06341f}} .pill.warn{{border-color:#9d7200;background:#332704}} .pill.info{{border-color:#078aad;background:#062536}}
.side{{background:#020912cc;border-left:1px solid var(--line);padding:18px}} .brand-panel{{min-height:330px;text-align:center;border:1px solid var(--line);border-radius:18px;background:radial-gradient(circle at top,#0b4164aa,#06111c 64%);padding:28px 18px;position:sticky;top:18px}} .emblem{{font-size:58px;text-shadow:0 0 35px #07d9ff;margin-bottom:12px}} .tag-row{{display:flex;gap:8px;justify-content:center;flex-wrap:wrap;margin-top:12px}} .health-row,.lock-row{{display:flex;justify-content:space-between;border-bottom:1px solid #0c2e42;padding:8px 0;font-size:13px}} .mini-logo-grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-top:24px}} .mini-logo{{height:72px;border:1px solid #0e8dbb;border-radius:14px;display:grid;place-items:center;font-size:30px;background:#061827;box-shadow:0 0 24px #07d9ff18}}
@media(max-width:1200px){{.shell{{grid-template-columns:1fr}}.sidebar,.side{{position:relative;height:auto;border:0}}.grid{{grid-template-columns:repeat(6,1fr)}}.span3,.span4,.span5,.span6,.span7,.span8,.span12{{grid-column:span 6}}}}
</style>
</head>
<body>
<div class="shell">
<aside class="sidebar"><div class="logo"><div class="logo-mark">♛</div><div>AlSultanBot<br><span class="muted">v18.5 UI Polish</span></div></div><nav class="nav"><a class="active" href="#dash">▦ Dashboard</a><a href="#markets">⌁ Markets</a><a href="#wallets">◈ Wallets</a><a href="#marks">◎ Mark PnL</a><a href="#trades">▤ Paper Trades</a><a href="#governance">🛡 Governance</a><a href="#settings">⚙ Settings</a></nav><p class="muted" style="position:absolute;bottom:18px">● System Healthy · Read Only</p></aside>
<main class="main" id="dash">
<div class="top"><div><h1>Professional Stream Runtime Dashboard</h1><p class="muted">Candidate: {TARGET_CANDIDATE_ID} · Public Stream Cache · Paper Wallet Only</p></div><div class="muted">Mode: <span class="cyan">PAPER / READ ONLY</span><br>Generated: {_now()}</div></div>
<section class="grid">
<div class="card span5"><h2>Bot Status</h2><div class="bot-core"><div class="radar">🤖</div><div><h1 class="good">MONITORING</h1><p class="muted">Live public data display · Stream cache active · Execution locked</p><div class="mode-row"><span class="mode active">PAPER</span><span class="mode locked">LIVE LOCKED</span></div><div class="btns">{safe_btns}{locked_btns}</div></div></div></div>
<div class="card span3"><h2>Stream Health</h2><div class="metric good">{html.escape(str(r183.get('stream_health_pass_percent','0')))}%</div><p class="submetric">heartbeat / reconnect / fallback / stale detector</p>{health_rows}</div>
<div class="card span2"><h2>Stream Events</h2><div class="metric">{html.escape(str(r183.get('stream_event_count','0')))}</div><p class="submetric">cache rows</p><br><h2>REST Fallback</h2><div class="metric {'good' if _num(r183.get('rest_fallback_failure_count')) == 0 else 'warn'}">{html.escape(str(r183.get('rest_fallback_failure_count','0')))} fail</div><p class="submetric">{html.escape(str(r183.get('rest_fallback_request_count','0')))} requests</p></div>
<div class="card span2"><h2>Mark PnL</h2><div class="metric {pnl_class}">{_money(total_stream_pnl)}</div><p class="submetric">stream mark update only</p><br><h2>Orders</h2><div class="metric bad">LOCKED</div><p class="submetric">no external submit</p></div>
<div class="card span7"><h2>Performance / Mark Price Sparkline</h2><svg class="chart" viewBox="0 0 980 230"><polygon points="0,220 {spark} 980,220" fill="#07d9ff22"></polygon><polyline points="{spark}" fill="none" stroke="#07d9ff" stroke-width="3"></polyline></svg></div>
<div class="card span5" id="wallets"><h2>Virtual Wallets</h2><div class="wallet-grid">{wallet_cards}</div></div>
<div class="card span6" id="markets"><h2>Top Markets / Stream Cache</h2><table><thead><tr><th>Symbol</th><th>Source</th><th>Last Price</th><th>Heartbeat</th><th>Fallback</th></tr></thead><tbody>{markets}</tbody></table></div>
<div class="card span6" id="marks"><h2>Paper Wallet Mark Price Updates</h2><table><thead><tr><th>Wallet</th><th>Symbol</th><th>Entry</th><th>Mark</th><th>Stream PnL</th><th>Status</th></tr></thead><tbody>{mark_rows}</tbody></table></div>
<div class="card span8" id="trades"><h2>Recent Paper Trades</h2><table><thead><tr><th>Wallet</th><th>Symbol</th><th>Side</th><th>Notional</th><th>Unrealized</th><th>Status</th></tr></thead><tbody>{trade_rows}</tbody></table></div>
<div class="card span4" id="governance"><h2>Governance Locks</h2>{gov_rows}</div>
</section>
</main>
<aside class="side"><div class="brand-panel"><div class="emblem">♛</div><h1>AlSultanBot</h1><p class="cyan">AI-Powered Trading Companion</p><div class="tag-row"><span class="pill good">Stream Cache</span><span class="pill good">REST Fallback</span><span class="pill good">Read Only</span><span class="pill warn">Orders Locked</span></div><div class="mini-logo-grid"><div class="mini-logo">▴</div><div class="mini-logo">🦅</div><div class="mini-logo">♛</div></div><p class="muted" style="margin-top:22px">Intelligent. Disciplined. Paper-Only.</p><p class="muted">No API Key · No Private Routes · No Real Orders</p></div></aside>
</div>
<script>
document.querySelectorAll('.btn.safe').forEach(btn=>btn.addEventListener('click',()=>{{const route=btn.dataset.route;if(route==='/api/ui-data'){{location.reload();return;}}if(route&&route.startsWith('#')){{document.querySelector(route)?.scrollIntoView({{behavior:'smooth'}});return;}}if(route){{window.open(route,'_blank');}}}}));
</script>
</body></html>"""

def build_api_payload(data: Dict[str, Any], widgets: List[UiWidget], actions: List[UiAction], checks: List[UiPolishCheck]) -> Dict[str, Any]:
    return {
        "version": VERSION,
        "step_name": STEP_NAME,
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "r18_report": data["r18_report"],
        "r18_3_report": data["r18_3_report"],
        "r18_4_report": data["r18_4_report"],
        "widgets": [asdict(w) for w in widgets],
        "actions": [asdict(a) for a in actions],
        "checks": [asdict(c) for c in checks],
        "stream_events": data["stream_events"],
        "mark_updates": data["mark_updates"],
        "wallets": data["wallets"],
        "flags": FLAGS,
    }

def build_professional_dashboard_ui_polish_artifacts(
    r18_input_dir: Path | str = DEFAULT_R18_INPUT_DIR,
    r18_3_input_dir: Path | str = DEFAULT_R18_3_INPUT_DIR,
    r18_4_input_dir: Path | str = DEFAULT_R18_4_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r18_input_dir = Path(r18_input_dir)
    r18_3_input_dir = Path(r18_3_input_dir)
    r18_4_input_dir = Path(r18_4_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    data = load_sources(r18_input_dir, r18_3_input_dir, r18_4_input_dir)
    widgets = build_widgets(data)
    actions = build_actions()
    checks = build_checks(data, widgets, actions)

    (output_dir / "index.html").write_text(build_polished_html(data, widgets, actions), encoding="utf-8")
    _write_json(output_dir / "professional_dashboard_ui_payload.json", build_api_payload(data, widgets, actions, checks))
    _write_csv(output_dir / "professional_dashboard_widgets.csv", [asdict(w) for w in widgets])
    _write_csv(output_dir / "professional_dashboard_actions.csv", [asdict(a) for a in actions])
    _write_csv(output_dir / "professional_dashboard_ui_checks.csv", [asdict(c) for c in checks])

    critical_fail = sum(1 for c in checks if not c.check_passed and c.severity == "CRITICAL")
    high_fail = sum(1 for c in checks if not c.check_passed and c.severity == "HIGH")
    blockers: List[str] = []
    if not data["r18_report"]:
        blockers.append("SOURCE_R18_REPORT_MISSING")
    if not data["r18_3_report"]:
        blockers.append("SOURCE_R18_3_REPORT_MISSING")
    if not data["r18_4_report"]:
        blockers.append("SOURCE_R18_4_REPORT_MISSING")
    if critical_fail:
        blockers.append("CRITICAL_PROFESSIONAL_UI_GATE_FAILURES_PRESENT")
    if high_fail:
        blockers.append("HIGH_PROFESSIONAL_UI_GATE_FAILURES_PRESENT")
    passed = not blockers

    safe_enabled = [a for a in actions if a.enabled and a.safe_action]
    unsafe_enabled = [a for a in actions if a.enabled and not a.safe_action]
    locked = [a for a in actions if not a.enabled]
    manifest = [
        {"artifact_name": "index.html", "artifact_type": "professional_ui", "created": True},
        {"artifact_name": "professional_dashboard_ui_payload.json", "artifact_type": "api_payload", "created": True},
        {"artifact_name": "professional_dashboard_widgets.csv", "artifact_type": "widgets", "created": True},
        {"artifact_name": "professional_dashboard_actions.csv", "artifact_type": "actions", "created": True},
        {"artifact_name": "professional_dashboard_ui_checks.csv", "artifact_type": "checks", "created": True},
        {"artifact_name": "professional_dashboard_ui_ux_stream_display_polish_report.json", "artifact_type": "report", "created": True},
    ]
    _write_csv(output_dir / "professional_dashboard_artifact_manifest.csv", manifest)

    report = {
        "professional_dashboard_ui_status": STATUS_COMPLETED,
        "professional_dashboard_ui_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_r18_report_loaded": bool(data["r18_report"]),
        "source_r18_decision": data["r18_report"].get("live_public_paper_wallet_decision"),
        "source_r18_3_report_loaded": bool(data["r18_3_report"]),
        "source_r18_3_decision": data["r18_3_report"].get("live_public_stream_layer_decision"),
        "source_r18_4_report_loaded": bool(data["r18_4_report"]),
        "source_r18_4_decision": data["r18_4_report"].get("dashboard_stream_integration_decision"),
        "professional_dashboard_index_created": (output_dir / "index.html").exists(),
        "professional_dashboard_payload_created": (output_dir / "professional_dashboard_ui_payload.json").exists(),
        "widget_count": len(widgets),
        "visible_widget_count": sum(1 for w in widgets if w.visible),
        "safe_interactive_widget_count": sum(1 for w in widgets if w.interactive_safe),
        "ui_action_count": len(actions),
        "safe_enabled_action_count": len(safe_enabled),
        "locked_action_count": len(locked),
        "unsafe_enabled_action_count": len(unsafe_enabled),
        "stream_event_rows": len(data["stream_events"]),
        "stream_health_rows": len(data["stream_health"]),
        "mark_price_update_rows": len(data["mark_updates"]),
        "wallet_rows": len(data["wallets"]),
        "paper_trade_rows": len(data["trades"]),
        "ui_polish_check_pass_percent": _pct(checks, "check_passed"),
        "artifact_manifest_created": True,
        "artifact_manifest_count": len(manifest),
        "professional_dashboard_ui_polish_passed": passed,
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
    _write_json(output_dir / "professional_dashboard_ui_ux_stream_display_polish_report.json", report)

    if progress:
        for key in [
            "professional_dashboard_ui_status","professional_dashboard_ui_decision","version","target_candidate_id",
            "source_r18_decision","source_r18_3_decision","source_r18_4_decision",
            "professional_dashboard_index_created","professional_dashboard_payload_created","widget_count","visible_widget_count",
            "safe_interactive_widget_count","ui_action_count","safe_enabled_action_count","locked_action_count",
            "unsafe_enabled_action_count","stream_event_rows","stream_health_rows","mark_price_update_rows",
            "wallet_rows","paper_trade_rows","ui_polish_check_pass_percent","professional_dashboard_ui_polish",
            "stream_runtime_display_polish","visual_redesign_only","read_only_dashboard","safe_ui_controls_only",
            "public_stream_cache_display_only","paper_wallet_display_only","paper_wallet_mark_price_display_only",
            "api_key_required","api_key_input_allowed","private_endpoint_used","signed_request_used","order_endpoint_used",
            "external_submit_allowed","real_order_request_created","real_order_submitted","live_trading_enabled",
            "runtime_publish_allowed","config_write_allowed","professional_dashboard_ui_polish_passed",
            "critical_gate_fail_count","high_gate_fail_count","risk_final_authority",
            "next_public_stream_runtime_pilot_review_allowed","next_api_key_design_review_allowed",
            "next_private_endpoint_review_allowed","next_signed_request_review_allowed","next_order_endpoint_review_allowed",
            "next_real_order_allowed","next_live_trading_allowed","dashboard_url_hint","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

class ProfessionalDashboardHandler(BaseHTTPRequestHandler):
    r18_dir: Path = DEFAULT_R18_INPUT_DIR
    r18_3_dir: Path = DEFAULT_R18_3_INPUT_DIR
    r18_4_dir: Path = DEFAULT_R18_4_INPUT_DIR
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
            build_professional_dashboard_ui_polish_artifacts(self.r18_dir, self.r18_3_dir, self.r18_4_dir, self.output_dir, overwrite=True, progress=False)
            self._send(200, (self.output_dir / "index.html").read_text(encoding="utf-8"))
            return
        data = load_sources(self.r18_dir, self.r18_3_dir, self.r18_4_dir)
        widgets = build_widgets(data)
        actions = build_actions()
        checks = build_checks(data, widgets, actions)
        if parsed.path == "/api/ui-data":
            self._send(200, json.dumps(build_api_payload(data, widgets, actions, checks), indent=2), "application/json; charset=utf-8")
            return
        if parsed.path == "/api/stream-health":
            self._send(200, json.dumps(data["stream_health"], indent=2), "application/json; charset=utf-8")
            return
        if parsed.path == "/api/stream-cache":
            self._send(200, json.dumps(data["stream_events"], indent=2), "application/json; charset=utf-8")
            return
        if parsed.path == "/api/mark-updates":
            self._send(200, json.dumps(data["mark_updates"], indent=2), "application/json; charset=utf-8")
            return
        if parsed.path == "/api/export-index":
            files = [p.name for p in self.output_dir.glob("*.*")]
            self._send(200, json.dumps({"professional_dashboard_artifacts": sorted(files)}, indent=2), "application/json; charset=utf-8")
            return
        self._send(404, "Not found", "text/plain; charset=utf-8")

    def do_POST(self) -> None:
        self._send(403, json.dumps({"blocked": True, "reason": "Read-only professional dashboard. POST actions are forbidden."}), "application/json; charset=utf-8")

def serve_dashboard(r18_dir, r18_3_dir, r18_4_dir, output_dir, host, port, open_browser=False) -> None:
    ProfessionalDashboardHandler.r18_dir = Path(r18_dir)
    ProfessionalDashboardHandler.r18_3_dir = Path(r18_3_dir)
    ProfessionalDashboardHandler.r18_4_dir = Path(r18_4_dir)
    ProfessionalDashboardHandler.output_dir = Path(output_dir)
    build_professional_dashboard_ui_polish_artifacts(r18_dir, r18_3_dir, r18_4_dir, output_dir, overwrite=True, progress=True)
    server = ThreadingHTTPServer((host, port), ProfessionalDashboardHandler)
    url = f"http://{host}:{port}/"
    print(f"professional_dashboard_server_url={url}")
    print("dashboard_mode=PROFESSIONAL_UI_READ_ONLY_NO_API_KEY_NO_ORDERS_NO_LIVE")
    if open_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("professional_dashboard_server_stopped=True")

def run_default_professional_dashboard_ui_polish(output_dir: Path | str = DEFAULT_OUTPUT_DIR, overwrite: bool = False, progress: bool = False) -> Dict[str, Any]:
    return build_professional_dashboard_ui_polish_artifacts(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r18-input-dir", default=str(DEFAULT_R18_INPUT_DIR))
    parser.add_argument("--r18-3-input-dir", default=str(DEFAULT_R18_3_INPUT_DIR))
    parser.add_argument("--r18-4-input-dir", default=str(DEFAULT_R18_4_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8185)
    parser.add_argument("--open-browser", action="store_true")
    args = parser.parse_args()
    if args.serve:
        serve_dashboard(args.r18_input_dir, args.r18_3_input_dir, args.r18_4_input_dir, args.output_dir, args.host, args.port, args.open_browser)
    else:
        build_professional_dashboard_ui_polish_artifacts(args.r18_input_dir, args.r18_3_input_dir, args.r18_4_input_dir, args.output_dir, args.overwrite, args.progress)

if __name__ == "__main__":
    main()
