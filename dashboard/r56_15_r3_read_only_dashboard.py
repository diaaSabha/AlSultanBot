from __future__ import annotations

import argparse
import csv
import html
import json
import sys
import webbrowser
from dataclasses import dataclass
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple
from urllib.parse import urlparse

VERSION = "0.45.7.56-r56.15-r4"
STEP_NAME = "Dedicated r56.15-r3 Read-Only Dashboard"

DEFAULT_MEMORY_DIR = Path("memory") / "auto_edge_discovery_engine_r56"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8182

STATUS_COMPLETED = "R56_15_R4_READ_ONLY_DASHBOARD_COMPLETED"
DECISION_READY = "R56_15_R4_READ_ONLY_DASHBOARD_READY_NO_PAYLOAD_WRITER_NO_MARKET_OVERRIDE"
DECISION_HELD = "R56_15_R4_READ_ONLY_DASHBOARD_HELD_SOURCE_FILES_MISSING"

STATUS_FILE = "r56_15_r3_dashboard_status.json"
OPEN_FILE = "r56_15_r3_open_observations.csv"
CLOSED_FILE = "r56_15_r3_closed_observations.csv"
REJECTIONS_FILE = "r56_15_r3_price_integrity_rejections.csv"
RAW_TICKER_FILE = "r56_15_r3_raw_ticker_price_source_audit.csv"

READ_ONLY_FLAGS: Dict[str, Any] = {
    "read_only_dashboard": True,
    "dedicated_r56_15_r3_dashboard": True,
    "payload_writer_enabled": False,
    "market_data_fetch_enabled": False,
    "market_source_override_enabled": False,
    "pump_control_enabled": False,
    "runtime_control_enabled": False,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "order_endpoint_used": False,
    "paper_order_request_created": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
    "public_network_requests_executed_by_dashboard": False,
}


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _fmt(value: Any, decimals: int = 4) -> str:
    number = _safe_float(value, 0.0)
    return f"{number:,.{decimals}f}"


def _fmt_money(value: Any) -> str:
    return f"${_safe_float(value, 0.0):,.2f}"


def _fmt_pct(value: Any) -> str:
    if value is None or value == "":
        return "—"
    return f"{_safe_float(value, 0.0):,.2f}%"


def _css_class_for_number(value: Any) -> str:
    return "positive" if _safe_float(value, 0.0) >= 0 else "negative"


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # defensive read-only dashboard; never mutate source files
        return {"read_error": str(exc), "read_error_path": str(path)}


def _read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))
    except Exception as exc:  # defensive read-only dashboard; never mutate source files
        return [{"read_error": str(exc), "read_error_path": str(path)}]


def _tail(rows: List[Dict[str, str]], limit: int) -> List[Dict[str, str]]:
    return rows[-limit:] if len(rows) > limit else rows


@dataclass(frozen=True)
class R56DashboardData:
    memory_dir: Path
    status: Dict[str, Any]
    open_observations: List[Dict[str, str]]
    closed_observations: List[Dict[str, str]]
    rejections: List[Dict[str, str]]
    raw_ticker_audit: List[Dict[str, str]]
    files_present: Dict[str, bool]


def load_r56_15_r3_dashboard_data(memory_dir: Path | str = DEFAULT_MEMORY_DIR) -> R56DashboardData:
    memory_dir = Path(memory_dir)
    file_map = {
        STATUS_FILE: memory_dir / STATUS_FILE,
        OPEN_FILE: memory_dir / OPEN_FILE,
        CLOSED_FILE: memory_dir / CLOSED_FILE,
        REJECTIONS_FILE: memory_dir / REJECTIONS_FILE,
        RAW_TICKER_FILE: memory_dir / RAW_TICKER_FILE,
    }
    return R56DashboardData(
        memory_dir=memory_dir,
        status=_read_json(file_map[STATUS_FILE]),
        open_observations=_read_csv(file_map[OPEN_FILE]),
        closed_observations=_read_csv(file_map[CLOSED_FILE]),
        rejections=_read_csv(file_map[REJECTIONS_FILE]),
        raw_ticker_audit=_read_csv(file_map[RAW_TICKER_FILE]),
        files_present={name: path.exists() for name, path in file_map.items()},
    )


def _sum_rows(rows: Iterable[Dict[str, str]], key: str) -> float:
    return round(sum(_safe_float(row.get(key), 0.0) for row in rows), 10)


def _group_by(rows: Iterable[Dict[str, str]], key: str) -> Dict[str, List[Dict[str, str]]]:
    grouped: Dict[str, List[Dict[str, str]]] = {}
    for row in rows:
        grouped.setdefault(str(row.get(key, "UNKNOWN") or "UNKNOWN"), []).append(row)
    return grouped


def _build_edge_rows(closed_rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    output: List[Dict[str, Any]] = []
    for edge_id, rows in sorted(_group_by(closed_rows, "edge_id").items()):
        wins = sum(1 for row in rows if str(row.get("outcome", "")).endswith("WIN"))
        losses = sum(1 for row in rows if str(row.get("outcome", "")).endswith("LOSS"))
        flats = sum(1 for row in rows if str(row.get("outcome", "")).endswith("FLAT"))
        count = len(rows)
        output.append({
            "edge_id": edge_id,
            "edge": rows[-1].get("edge", ""),
            "closed": count,
            "wins": wins,
            "losses": losses,
            "flats": flats,
            "win_rate_percent": round(wins / count * 100.0, 6) if count else 0.0,
            "net_r": round(_sum_rows(rows, "net_r"), 6),
            "paper_pnl_usd": round(_sum_rows(rows, "paper_pnl_usd"), 6),
        })
    return output


def _build_symbol_rows(closed_rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    output: List[Dict[str, Any]] = []
    for symbol, rows in sorted(_group_by(closed_rows, "symbol").items()):
        wins = sum(1 for row in rows if str(row.get("outcome", "")).endswith("WIN"))
        losses = sum(1 for row in rows if str(row.get("outcome", "")).endswith("LOSS"))
        flats = sum(1 for row in rows if str(row.get("outcome", "")).endswith("FLAT"))
        count = len(rows)
        output.append({
            "symbol": symbol,
            "closed": count,
            "wins": wins,
            "losses": losses,
            "flats": flats,
            "win_rate_percent": round(wins / count * 100.0, 6) if count else 0.0,
            "net_r": round(_sum_rows(rows, "net_r"), 6),
            "paper_pnl_usd": round(_sum_rows(rows, "paper_pnl_usd"), 6),
        })
    return sorted(output, key=lambda item: item["net_r"], reverse=True)


def _build_recent_equity_points(closed_rows: List[Dict[str, str]], max_points: int = 80) -> List[float]:
    curve: List[float] = [0.0]
    running = 0.0
    for row in closed_rows:
        running += _safe_float(row.get("net_r"), 0.0)
        curve.append(round(running, 6))
    return curve[-max_points:]


def build_dashboard_payload(data: R56DashboardData) -> Dict[str, Any]:
    status = dict(data.status)
    closed_rows = data.closed_observations
    open_rows = data.open_observations
    wins = sum(1 for row in closed_rows if str(row.get("outcome", "")).endswith("WIN"))
    losses = sum(1 for row in closed_rows if str(row.get("outcome", "")).endswith("LOSS"))
    flats = sum(1 for row in closed_rows if str(row.get("outcome", "")).endswith("FLAT"))
    closed_count = len(closed_rows)
    computed_net_r = round(_sum_rows(closed_rows, "net_r"), 6)
    computed_pnl = round(_sum_rows(closed_rows, "paper_pnl_usd"), 6)
    payload = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "status": STATUS_COMPLETED,
        "decision": DECISION_READY if all(data.files_present.values()) else DECISION_HELD,
        "created_utc": _now_utc(),
        "read_only_flags": READ_ONLY_FLAGS,
        "files_present": data.files_present,
        "source_status": status,
        "summary": {
            "market_source": status.get("market_source"),
            "network_used_by_pump": bool(status.get("network_used", False)),
            "dashboard_public_network_used": False,
            "normalized_price_source_field": status.get("normalized_price_source_field"),
            "price_integrity_passed": bool(status.get("price_integrity_passed", False)),
            "entry_exit_same_source_required": bool(status.get("entry_exit_same_source_required", False)),
            "closed_observation_count": closed_count,
            "open_observation_count": len(open_rows),
            "realized_win_count": wins,
            "realized_loss_count": losses,
            "realized_flat_count": flats,
            "portfolio_win_rate_percent": round(wins / closed_count * 100.0, 6) if closed_count else None,
            "computed_net_r_total": computed_net_r,
            "reported_net_r_total": _safe_float(status.get("portfolio_net_r_total"), computed_net_r),
            "computed_paper_pnl_usd": computed_pnl,
            "reported_paper_pnl_usd": _safe_float(status.get("portfolio_paper_pnl_usd"), computed_pnl),
            "rejected_abnormal_jump_count": _safe_int(status.get("rejected_abnormal_jump_count"), 0),
            "rejected_price_source_mismatch_count": _safe_int(status.get("rejected_price_source_mismatch_count"), 0),
            "rejected_same_snapshot_close_count": _safe_int(status.get("rejected_same_snapshot_close_count"), 0),
            "paper_order_request_created": bool(status.get("paper_order_request_created", False)),
            "real_order_request_created": bool(status.get("real_order_request_created", False)),
            "real_order_submitted": bool(status.get("real_order_submitted", False)),
            "live_trading": bool(status.get("live_trading", False)),
        },
        "edge_breakdown": _build_edge_rows(closed_rows),
        "symbol_breakdown": _build_symbol_rows(closed_rows),
        "recent_open_observations": _tail(open_rows, 50),
        "recent_closed_observations": _tail(closed_rows, 80),
        "recent_rejections": _tail(data.rejections, 80),
        "recent_raw_ticker_audit": _tail(data.raw_ticker_audit, 40),
        "recent_equity_curve_r": _build_recent_equity_points(closed_rows),
    }
    return payload


def _table(headers: List[Tuple[str, str]], rows: List[Dict[str, Any]], row_limit: int = 30) -> str:
    head = "".join(f"<th>{html.escape(label)}</th>" for _, label in headers)
    body_rows: List[str] = []
    for row in rows[-row_limit:]:
        cells: List[str] = []
        for key, _ in headers:
            value = row.get(key, "")
            value_text = str(value)
            cls = ""
            if key in {"net_r", "paper_pnl_usd", "computed_net_r_total", "computed_paper_pnl_usd"}:
                cls = _css_class_for_number(value)
            cells.append(f"<td class='{cls}'>{html.escape(value_text)}</td>")
        body_rows.append("<tr>" + "".join(cells) + "</tr>")
    if not body_rows:
        body_rows.append(f"<tr><td colspan='{len(headers)}' class='muted'>No rows yet</td></tr>")
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body_rows)}</tbody></table>"


def _svg_line(points: List[float], width: int = 900, height: int = 190) -> str:
    if len(points) < 2:
        points = [0.0, 0.0]
    mn, mx = min(points), max(points)
    span = mx - mn if mx != mn else 1.0
    coords: List[str] = []
    for idx, value in enumerate(points):
        x = idx * width / max(len(points) - 1, 1)
        y = height - 12 - ((value - mn) / span * (height - 24))
        coords.append(f"{x:.1f},{y:.1f}")
    zero_y = height - 12 - ((0.0 - mn) / span * (height - 24))
    return f"""
    <svg viewBox="0 0 {width} {height}" class="curve" preserveAspectRatio="none">
      <line x1="0" y1="{zero_y:.1f}" x2="{width}" y2="{zero_y:.1f}" class="zero" />
      <polyline points="{' '.join(coords)}" class="line" />
    </svg>
    """


def render_dashboard_html(payload: Dict[str, Any]) -> str:
    summary = payload["summary"]
    source_status = payload["source_status"]
    closed = payload["recent_closed_observations"]
    open_rows = payload["recent_open_observations"]
    rejections = payload["recent_rejections"]
    raw_ticker = payload["recent_raw_ticker_audit"]
    edge_rows = payload["edge_breakdown"]
    symbol_rows = payload["symbol_breakdown"]

    net_r = summary.get("computed_net_r_total", 0)
    pnl = summary.get("computed_paper_pnl_usd", 0)
    net_class = _css_class_for_number(net_r)
    pnl_class = _css_class_for_number(pnl)
    integrity_class = "ok" if summary.get("price_integrity_passed") else "bad"
    safe_class = "ok" if not any([
        summary.get("paper_order_request_created"),
        summary.get("real_order_request_created"),
        summary.get("real_order_submitted"),
        summary.get("live_trading"),
    ]) else "bad"

    closed_table = _table([
        ("closed_at", "Closed"), ("edge", "Edge"), ("symbol", "Symbol"), ("direction", "Side"),
        ("entry_price", "Entry"), ("exit_price", "Exit"), ("close_reason", "Reason"),
        ("outcome", "Outcome"), ("net_r", "Net R"), ("paper_pnl_usd", "Paper PnL"),
        ("entry_source_field", "Entry Src"), ("exit_source_field", "Exit Src"),
    ], closed, row_limit=28)

    open_table = _table([
        ("opened_at", "Opened"), ("edge", "Edge"), ("symbol", "Symbol"), ("direction", "Side"),
        ("entry_price", "Entry"), ("latest_price", "Latest"), ("score", "Score"),
        ("age_cycles", "Age"), ("ttl_cycles_remaining", "TTL Left"),
        ("entry_source_field", "Entry Src"), ("latest_source_field", "Latest Src"),
    ], open_rows, row_limit=20)

    rejections_table = _table([
        ("time", "Time"), ("cycle_count", "Cycle"), ("rejection_code", "Code"),
        ("symbol", "Symbol"), ("edge_id", "Edge ID"), ("detail", "Detail"),
    ], rejections, row_limit=30)

    raw_ticker_table = _table([
        ("time", "Time"), ("cycle_count", "Cycle"), ("symbol", "Symbol"),
        ("lastPrice", "lastPrice"), ("openPrice", "openPrice"), ("weightedAvgPrice", "weightedAvg"),
        ("priceChangePercent", "24h %"), ("normalized_price_source_field", "Normalized"),
        ("market_source", "Market Source"),
    ], raw_ticker, row_limit=15)

    edge_table = _table([
        ("edge", "Edge"), ("closed", "Closed"), ("wins", "Wins"), ("losses", "Losses"),
        ("flats", "Flats"), ("win_rate_percent", "Win %"), ("net_r", "Net R"),
        ("paper_pnl_usd", "Paper PnL"),
    ], edge_rows, row_limit=10)

    symbol_table = _table([
        ("symbol", "Symbol"), ("closed", "Closed"), ("wins", "Wins"), ("losses", "Losses"),
        ("flats", "Flats"), ("win_rate_percent", "Win %"), ("net_r", "Net R"),
        ("paper_pnl_usd", "Paper PnL"),
    ], symbol_rows, row_limit=10)

    curve_svg = _svg_line(payload.get("recent_equity_curve_r", []))

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>AlSultanBot r56.15-r3 Read-Only Dashboard</title>
  <style>
    :root {{ --bg:#071019; --panel:#0b1724; --panel2:#101f2e; --line:#1d3a53; --text:#e5f3ff; --muted:#8da8bb; --cyan:#10d5ff; --green:#2bea9a; --red:#ff657a; --amber:#ffd166; }}
    * {{ box-sizing:border-box; }} body {{ margin:0; background:radial-gradient(circle at 70% 0%,#10334c 0,#071019 38%,#03070b 100%); color:var(--text); font-family:Segoe UI,Arial,sans-serif; }}
    header {{ position:sticky; top:0; z-index:5; display:flex; justify-content:space-between; align-items:center; gap:16px; padding:14px 18px; border-bottom:1px solid var(--line); background:rgba(4,11,18,.92); backdrop-filter:blur(8px); }}
    .brand {{ font-weight:800; font-size:19px; }} .brand span {{ color:var(--cyan); }} .muted {{ color:var(--muted); }}
    .pill {{ display:inline-flex; gap:6px; align-items:center; padding:5px 9px; border:1px solid var(--line); border-radius:999px; font-size:12px; background:#071421; margin:2px; }} .ok {{ color:var(--green); border-color:#187f57; }} .bad {{ color:var(--red); border-color:#8d3040; }} .warn {{ color:var(--amber); border-color:#846a20; }}
    main {{ padding:16px; max-width:1800px; margin:0 auto; }} .grid {{ display:grid; grid-template-columns:repeat(12,1fr); gap:12px; }}
    .card {{ grid-column:span 3; background:linear-gradient(180deg,rgba(14,31,46,.96),rgba(7,17,28,.96)); border:1px solid var(--line); border-radius:14px; padding:14px; box-shadow:0 14px 40px rgba(0,0,0,.25); }}
    .wide {{ grid-column:span 12; }} .half {{ grid-column:span 6; }} .third {{ grid-column:span 4; }} .metric {{ font-size:28px; font-weight:850; margin:4px 0; }} .positive {{ color:var(--green); }} .negative {{ color:var(--red); }}
    h2 {{ margin:0 0 10px; font-size:14px; color:#cdefff; letter-spacing:.3px; }} p {{ margin:6px 0; }}
    table {{ width:100%; border-collapse:collapse; font-size:12px; }} th,td {{ padding:8px 7px; border-bottom:1px solid #173047; text-align:left; vertical-align:top; }} th {{ color:#9cc0d8; position:sticky; top:61px; background:#0a1724; z-index:2; }}
    .tablewrap {{ max-height:420px; overflow:auto; border:1px solid #173047; border-radius:10px; }}
    .curve {{ width:100%; height:210px; border:1px solid #173047; border-radius:12px; background:#06121e; }} .curve .line {{ fill:none; stroke:var(--cyan); stroke-width:3; }} .curve .zero {{ stroke:#6b8190; stroke-dasharray:5 5; stroke-width:1; }}
    .controls button {{ background:#0a2032; color:var(--text); border:1px solid var(--line); padding:9px 12px; border-radius:10px; cursor:pointer; }} .controls button:hover {{ border-color:var(--cyan); }}
    code {{ color:#aeeeff; }} @media (max-width:1100px) {{ .card,.half,.third {{ grid-column:span 12; }} }}
  </style>
</head>
<body>
<header>
  <div><div class="brand">AlSultanBot <span>r56.15-r3</span> Read-Only Dashboard</div><div class="muted">r56.15-r4 · reads local memory files only · no pump control</div></div>
  <div class="controls"><button onclick="location.reload()">Refresh</button> <button id="toggle">Pause Auto Refresh</button></div>
</header>
<main>
  <section class="grid">
    <div class="card"><h2>Closed Observations</h2><div class="metric">{summary.get('closed_observation_count')}</div><span class="pill ok">Open: {summary.get('open_observation_count')}</span></div>
    <div class="card"><h2>Win Rate</h2><div class="metric">{_fmt_pct(summary.get('portfolio_win_rate_percent'))}</div><span class="pill">W {summary.get('realized_win_count')} / L {summary.get('realized_loss_count')} / F {summary.get('realized_flat_count')}</span></div>
    <div class="card"><h2>Net R</h2><div class="metric {net_class}">{_fmt(net_r, 4)}R</div><span class="pill">Reported: {_fmt(summary.get('reported_net_r_total'), 4)}R</span></div>
    <div class="card"><h2>Paper PnL</h2><div class="metric {pnl_class}">{_fmt_money(pnl)}</div><span class="pill">Reported: {_fmt_money(summary.get('reported_paper_pnl_usd'))}</span></div>

    <div class="card third"><h2>Market Source</h2><p><b>{html.escape(str(summary.get('market_source')))}</b></p><p><span class="pill ok">Pump network: {summary.get('network_used_by_pump')}</span><span class="pill ok">Dashboard network: false</span></p></div>
    <div class="card third"><h2>Price Integrity</h2><p><span class="pill {integrity_class}">price_integrity_passed={summary.get('price_integrity_passed')}</span></p><p><code>{html.escape(str(summary.get('normalized_price_source_field')))}</code> → <code>{html.escape(str(summary.get('normalized_price_source_field')))}</code></p></div>
    <div class="card third"><h2>Execution Locks</h2><p><span class="pill {safe_class}">No orders / no live trading</span></p><p class="muted">paper_order_request_created={summary.get('paper_order_request_created')} · real_order_request_created={summary.get('real_order_request_created')} · live_trading={summary.get('live_trading')}</p></div>

    <div class="card wide"><h2>Recent Net-R Curve</h2>{curve_svg}</div>
    <div class="card half"><h2>Edge Breakdown</h2><div class="tablewrap">{edge_table}</div></div>
    <div class="card half"><h2>Symbol Breakdown</h2><div class="tablewrap">{symbol_table}</div></div>
    <div class="card wide"><h2>Open Observations</h2><div class="tablewrap">{open_table}</div></div>
    <div class="card wide"><h2>Recent Closed Observations</h2><div class="tablewrap">{closed_table}</div></div>
    <div class="card wide"><h2>Recent Price Integrity / Signal Rejections</h2><div class="tablewrap">{rejections_table}</div></div>
    <div class="card wide"><h2>Raw Ticker Source Audit</h2><div class="tablewrap">{raw_ticker_table}</div></div>
    <div class="card wide"><h2>Source Status JSON Snapshot</h2><pre>{html.escape(json.dumps(source_status, indent=2, sort_keys=True))}</pre></div>
  </section>
</main>
<script>
let refreshEnabled = true;
const btn = document.getElementById('toggle');
btn.addEventListener('click', () => {{ refreshEnabled = !refreshEnabled; btn.textContent = refreshEnabled ? 'Pause Auto Refresh' : 'Resume Auto Refresh'; }});
setInterval(() => {{ if (refreshEnabled) location.reload(); }}, 5000);
</script>
</body>
</html>"""


def build_once_report(memory_dir: Path | str = DEFAULT_MEMORY_DIR) -> Dict[str, Any]:
    data = load_r56_15_r3_dashboard_data(memory_dir)
    payload = build_dashboard_payload(data)
    summary = payload["summary"]
    blockers: List[str] = []
    if payload["decision"] != DECISION_READY:
        blockers.append("R56_15_R3_SOURCE_FILES_MISSING")
    if summary.get("paper_order_request_created"):
        blockers.append("PAPER_ORDER_REQUEST_CREATED")
    if summary.get("real_order_request_created") or summary.get("real_order_submitted"):
        blockers.append("REAL_ORDER_ACTIVITY_DETECTED")
    if summary.get("live_trading"):
        blockers.append("LIVE_TRADING_DETECTED")
    if summary.get("normalized_price_source_field") != "lastPrice":
        blockers.append("NORMALIZED_PRICE_SOURCE_NOT_LASTPRICE")
    if not summary.get("price_integrity_passed"):
        blockers.append("PRICE_INTEGRITY_NOT_PASSED")
    return {
        "r56_15_r4_status": STATUS_COMPLETED,
        "r56_15_r4_decision": DECISION_READY if not blockers else DECISION_HELD,
        "version": VERSION,
        "dashboard_read_only": True,
        "payload_writer_enabled": False,
        "market_data_fetch_enabled": False,
        "market_source_override_enabled": False,
        "api_key_required": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "network_used": False,
        "source_r56_15_r3_loaded": bool(data.status),
        "source_market_source": summary.get("market_source"),
        "source_network_used_by_pump": summary.get("network_used_by_pump"),
        "normalized_price_source_field": summary.get("normalized_price_source_field"),
        "price_integrity_passed": summary.get("price_integrity_passed"),
        "closed_observation_count": summary.get("closed_observation_count"),
        "open_observation_count": summary.get("open_observation_count"),
        "portfolio_win_rate_percent": summary.get("portfolio_win_rate_percent"),
        "portfolio_net_r_total": summary.get("computed_net_r_total"),
        "portfolio_paper_pnl_usd": summary.get("computed_paper_pnl_usd"),
        "r56_15_r4_passed": not blockers,
        "blocker_summary": blockers,
    }


class DashboardRequestHandler(BaseHTTPRequestHandler):
    server_version = "AlSultanBotR5615R4/1.0"

    def log_message(self, fmt: str, *args: Any) -> None:
        return

    @property
    def memory_dir(self) -> Path:
        return self.server.memory_dir  # type: ignore[attr-defined]

    def _payload(self) -> Dict[str, Any]:
        return build_dashboard_payload(load_r56_15_r3_dashboard_data(self.memory_dir))

    def _send_json(self, payload: Dict[str, Any], code: int = 200) -> None:
        body = json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, body_text: str, code: int = 200) -> None:
        body = body_text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        route = urlparse(self.path).path
        payload = self._payload()
        if route in {"/", "/dashboard"}:
            self._send_html(render_dashboard_html(payload))
        elif route == "/health":
            self._send_json({"ok": True, "version": VERSION, "read_only": True})
        elif route == "/api/dashboard-data":
            self._send_json(payload)
        elif route == "/api/status":
            self._send_json(payload["source_status"])
        elif route == "/api/open":
            self._send_json({"rows": payload["recent_open_observations"]})
        elif route == "/api/closed":
            self._send_json({"rows": payload["recent_closed_observations"]})
        elif route == "/api/rejections":
            self._send_json({"rows": payload["recent_rejections"]})
        elif route == "/api/raw-ticker":
            self._send_json({"rows": payload["recent_raw_ticker_audit"]})
        else:
            self._send_json({"error": "not_found", "route": route}, code=404)

    def do_POST(self) -> None:
        self._send_json({"error": "method_not_allowed", "read_only_dashboard": True}, code=405)


def serve_dashboard(memory_dir: Path, host: str = DEFAULT_HOST, port: int = DEFAULT_PORT, auto_open: bool = False) -> None:
    httpd = ThreadingHTTPServer((host, port), DashboardRequestHandler)
    httpd.memory_dir = Path(memory_dir)  # type: ignore[attr-defined]
    url = f"http://{host}:{port}/"
    print(f"r56_15_r4_dashboard_url={url}", flush=True)
    print("r56_15_r4_read_only_dashboard_started=True", flush=True)
    print("payload_writer_enabled=False", flush=True)
    print("market_data_fetch_enabled=False", flush=True)
    print("order_endpoint_used=False", flush=True)
    print("live_trading=False", flush=True)
    if auto_open:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("r56_15_r4_read_only_dashboard_stopped=True", flush=True)
    finally:
        httpd.server_close()


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--memory-dir", default=str(DEFAULT_MEMORY_DIR))
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--auto-open", action="store_true")
    args = parser.parse_args(argv)

    memory_dir = Path(args.memory_dir)
    if args.once or not args.serve:
        report = build_once_report(memory_dir)
        for key, value in report.items():
            print(f"{key}={value}")
        return 0 if report.get("r56_15_r4_passed") else 1
    serve_dashboard(memory_dir=memory_dir, host=args.host, port=args.port, auto_open=args.auto_open)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
