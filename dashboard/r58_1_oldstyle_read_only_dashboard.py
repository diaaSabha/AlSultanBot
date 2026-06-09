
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
from typing import Any, Dict, List

VERSION = "0.45.7.58-r58.1-dashboard-oldstyle"
STEP_NAME = "r58.1 Realtime 24H Public Paper Dashboard / Old r56 Layout / Read Only"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8186
DEFAULT_MEMORY_DIR = Path("memory") / "auto_edge_discovery_engine_r56" / "r58_1_realtime_24h_public_paper_runner_ttl5"

REPORT_FILE = "r58_1_realtime_24h_public_paper_runner_ttl5_report.json"
FINAL_REVIEW_FILE = "r58_1_final_realtime_24h_review.json"
DASHBOARD_STATUS_FILE = "r58_1_dashboard_status.json"
PORTFOLIO_FILE = "r58_1_portfolio_pnl_timeseries.csv"
CLOSED_FILE = "r58_1_closed_paper_positions.csv"
LIFECYCLE_FILE = "r58_1_position_lifecycle_ledger.csv"
PRICE_FILE = "r58_1_public_price_cycles.csv"
SAFETY_FILE = "r58_1_safety_boundary_review.csv"
HWM_FILE = "r58_1_hwm_profit_locking_review.csv"
CIRCUIT_FILE = "r58_1_circuit_breaker_review.csv"

READ_ONLY_FLAGS: Dict[str, Any] = {
    "read_only_dashboard": True,
    "oldstyle_r56_layout_compatibility": True,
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

def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        if v in (None, ""):
            return default
        return float(v)
    except Exception:
        return default

def _safe_int(v: Any, default: int = 0) -> int:
    try:
        if v in (None, ""):
            return default
        return int(float(v))
    except Exception:
        return default

def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"read_error": str(exc), "read_error_path": str(path)}

def _read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))
    except Exception as exc:
        return [{"read_error": str(exc), "read_error_path": str(path)}]

def _tail(rows: List[Dict[str, str]], limit: int) -> List[Dict[str, str]]:
    return rows[-limit:] if len(rows) > limit else rows

def _fmt_money(v: Any) -> str:
    return f"${_safe_float(v):,.4f}"

def _fmt_pct(v: Any) -> str:
    return f"{_safe_float(v):,.4f}%"

def _class_num(v: Any) -> str:
    return "positive" if _safe_float(v) >= 0 else "negative"

def _html(v: Any) -> str:
    return html.escape(str(v if v is not None else ""))

@dataclass(frozen=True)
class DashboardData:
    memory_dir: Path
    report: Dict[str, Any]
    final_review: Dict[str, Any]
    dashboard_status: Dict[str, Any]
    portfolio: List[Dict[str, str]]
    closed: List[Dict[str, str]]
    lifecycle: List[Dict[str, str]]
    prices: List[Dict[str, str]]
    safety: List[Dict[str, str]]
    hwm: List[Dict[str, str]]
    circuit: List[Dict[str, str]]
    files_present: Dict[str, bool]

def load_dashboard_data(memory_dir: Path | str = DEFAULT_MEMORY_DIR) -> DashboardData:
    memory_dir = Path(memory_dir)
    file_map = {
        REPORT_FILE: memory_dir / REPORT_FILE,
        FINAL_REVIEW_FILE: memory_dir / FINAL_REVIEW_FILE,
        DASHBOARD_STATUS_FILE: memory_dir / DASHBOARD_STATUS_FILE,
        PORTFOLIO_FILE: memory_dir / PORTFOLIO_FILE,
        CLOSED_FILE: memory_dir / CLOSED_FILE,
        LIFECYCLE_FILE: memory_dir / LIFECYCLE_FILE,
        PRICE_FILE: memory_dir / PRICE_FILE,
        SAFETY_FILE: memory_dir / SAFETY_FILE,
        HWM_FILE: memory_dir / HWM_FILE,
        CIRCUIT_FILE: memory_dir / CIRCUIT_FILE,
    }
    return DashboardData(
        memory_dir=memory_dir,
        report=_read_json(file_map[REPORT_FILE]),
        final_review=_read_json(file_map[FINAL_REVIEW_FILE]),
        dashboard_status=_read_json(file_map[DASHBOARD_STATUS_FILE]),
        portfolio=_read_csv(file_map[PORTFOLIO_FILE]),
        closed=_read_csv(file_map[CLOSED_FILE]),
        lifecycle=_read_csv(file_map[LIFECYCLE_FILE]),
        prices=_read_csv(file_map[PRICE_FILE]),
        safety=_read_csv(file_map[SAFETY_FILE]),
        hwm=_read_csv(file_map[HWM_FILE]),
        circuit=_read_csv(file_map[CIRCUIT_FILE]),
        files_present={name: path.exists() for name, path in file_map.items()},
    )

def _latest_portfolio(data: DashboardData) -> Dict[str, Any]:
    return data.portfolio[-1] if data.portfolio else {}

def _render_table(rows: List[Dict[str, str]], columns: List[str], empty: str = "No rows yet") -> str:
    if not rows:
        return f"<div class='empty'>{_html(empty)}</div>"
    head = "".join(f"<th>{_html(c)}</th>" for c in columns)
    body = []
    for row in rows:
        tds = []
        for col in columns:
            value = row.get(col, "")
            cls = ""
            if col.lower().endswith("pnl_usd") or "return" in col.lower() or "drawdown" in col.lower():
                cls = f" class='{_class_num(value)}'"
            tds.append(f"<td{cls}>{_html(value)}</td>")
        body.append("<tr>" + "".join(tds) + "</tr>")
    return f"<div class='table-wrap'><table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table></div>"

def render_dashboard(data: DashboardData, refresh_seconds: int = 5) -> str:
    r = data.report
    f = data.final_review
    p = _latest_portfolio(data)
    cycle = p.get("cycle_id") or r.get("live_public_observation_cycle_count") or 0
    total_cycles = 1440 if _safe_float(r.get("monitoring_window_hours"), 24.0) >= 24 else r.get("live_public_observation_cycle_count", 0)
    current_pnl = p.get("total_public_price_pnl_usd", r.get("final_total_public_paper_pnl_usd", f.get("final_total_public_paper_pnl_usd", 0)))
    current_ret = p.get("return_on_allocated_percent", r.get("final_return_on_allocated_percent", f.get("final_return_on_allocated_percent", 0)))
    closed_count = p.get("closed_position_count", r.get("closed_paper_position_count", len(data.closed)))
    open_count = p.get("open_position_count", r.get("open_paper_position_count", 0))
    success = r.get("successful_public_response_count", len([x for x in data.prices if str(x.get("fetch_status","")).upper()=="OK"]))
    failures = r.get("fetch_failure_count", len([x for x in data.prices if str(x.get("fetch_status","")).upper()!="OK"]))
    passed_safety = sum(1 for x in data.safety if str(x.get("passed","")).lower() == "true")
    total_safety = len(data.safety)
    files_ok = sum(1 for ok in data.files_present.values() if ok)
    total_files = len(data.files_present)

    status_badge = "RUNNING / LIVE READ" if data.portfolio else "WAITING FOR RUNNER FILES"
    if r.get("r58_1_passed") is True:
        status_badge = "COMPLETED / PASSED"
    elif r.get("r58_1_passed") is False:
        status_badge = "HELD / CHECK REPORT"

    css = """
    :root { --bg:#07111f; --panel:#0d1b2e; --panel2:#10243c; --text:#e8f1ff; --muted:#8ea3bc; --line:#1f3a5a; --accent:#38bdf8; --green:#22c55e; --red:#ef4444; --yellow:#f59e0b; }
    *{box-sizing:border-box} body{margin:0;background:linear-gradient(180deg,#06101d,#0a1525);color:var(--text);font-family:Segoe UI,Arial,sans-serif} .wrap{max-width:1500px;margin:0 auto;padding:18px}
    .top{display:flex;justify-content:space-between;gap:12px;align-items:center;margin-bottom:14px}.title h1{margin:0;font-size:24px}.title p{margin:5px 0 0;color:var(--muted)}
    .badge{padding:9px 14px;border:1px solid var(--line);border-radius:999px;background:#0b2037;color:var(--accent);font-weight:700}.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:12px 0}
    .card{background:linear-gradient(180deg,var(--panel),#0b1728);border:1px solid var(--line);border-radius:16px;padding:14px;box-shadow:0 10px 30px rgba(0,0,0,.22)}
    .card .label{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.05em}.card .value{font-size:25px;font-weight:800;margin-top:6px}.positive{color:var(--green)!important}.negative{color:var(--red)!important}.warn{color:var(--yellow)!important}
    .section{margin-top:14px}.section h2{font-size:17px;margin:0 0 8px}.table-wrap{overflow:auto;border:1px solid var(--line);border-radius:13px;background:var(--panel)}table{border-collapse:collapse;width:100%;min-width:900px}th,td{border-bottom:1px solid var(--line);padding:9px 10px;text-align:left;font-size:13px;white-space:nowrap}th{background:var(--panel2);color:#bad7f4;position:sticky;top:0}tr:hover{background:#0f2238}.empty{color:var(--muted);padding:18px;border:1px dashed var(--line);border-radius:12px}.two{display:grid;grid-template-columns:1fr 1fr;gap:12px}.footer{color:var(--muted);font-size:12px;margin-top:16px}.mono{font-family:Consolas,monospace}.small{font-size:12px;color:var(--muted)}
    @media(max-width:1100px){.grid{grid-template-columns:repeat(2,1fr)}.two{grid-template-columns:1fr}}@media(max-width:650px){.grid{grid-template-columns:1fr}.top{display:block}.badge{display:inline-block;margin-top:10px}}
    """
    return f"""<!doctype html><html><head><meta charset='utf-8'><meta http-equiv='refresh' content='{int(refresh_seconds)}'><title>r58.1 Dashboard</title><style>{css}</style></head><body><div class='wrap'>
      <div class='top'><div class='title'><h1>r58.1 Live Public Paper Dashboard</h1><p>Old r56-style read-only view · TTL 5 cycles · auto refresh every {int(refresh_seconds)}s</p></div><div class='badge'>{_html(status_badge)}</div></div>
      <div class='grid'>
        <div class='card'><div class='label'>Cycle</div><div class='value'>{_html(cycle)} / {_html(total_cycles)}</div><div class='small'>interval: {_html(r.get('cycle_interval_seconds', p.get('cycle_interval_seconds','—')))}s · TTL: {_html(r.get('position_ttl_cycles', p.get('position_ttl_cycles','5')))} cycles</div></div>
        <div class='card'><div class='label'>Total Paper PnL</div><div class='value {_class_num(current_pnl)}'>{_fmt_money(current_pnl)}</div><div class='small'>return: <span class='{_class_num(current_ret)}'>{_fmt_pct(current_ret)}</span></div></div>
        <div class='card'><div class='label'>Positions</div><div class='value'>{_html(open_count)} open / {_html(closed_count)} closed</div><div class='small'>opened: {_html(r.get('opened_paper_position_count','—'))}</div></div>
        <div class='card'><div class='label'>Public Ticker</div><div class='value'>{_html(success)} OK</div><div class='small'>failures: {_html(failures)} · provider: {_html(r.get('provider','binance'))}</div></div>
        <div class='card'><div class='label'>HWM</div><div class='value'>{_fmt_money(p.get('session_hwm_usd', r.get('session_hwm_usd',0)))}</div><div class='small'>drawdown: <span class='{_class_num(p.get('drawdown_from_hwm_usd',0))}'>{_fmt_money(p.get('drawdown_from_hwm_usd',0))}</span></div></div>
        <div class='card'><div class='label'>Safety</div><div class='value'>{passed_safety} / {total_safety}</div><div class='small'>files present: {files_ok} / {total_files}</div></div>
        <div class='card'><div class='label'>Orders</div><div class='value positive'>ZERO</div><div class='small'>private/signed/order/live all blocked</div></div>
        <div class='card'><div class='label'>Last Refresh</div><div class='value mono' style='font-size:16px'>{_html(_now_utc())}</div><div class='small'>{_html(str(data.memory_dir))}</div></div>
      </div>
      <div class='section'><h2>Portfolio PnL Time-Series Tail</h2>{_render_table(_tail(data.portfolio,25), ['cycle_id','open_position_count','closed_position_count','total_allocated_budget_usd','open_paper_pnl_usd','closed_paper_pnl_usd','total_public_price_pnl_usd','return_on_allocated_percent','session_hwm_usd','drawdown_from_hwm_usd','circuit_breaker_triggered'])}</div>
      <div class='two section'><div><h2>Closed Paper Positions</h2>{_render_table(_tail(data.closed,25), ['paper_position_id','symbol','direction','entry_cycle','exit_cycle','ttl_cycles','entry_price','exit_price','applied_budget_usd','closed_paper_pnl_usd'])}</div><div><h2>Lifecycle Ledger Tail</h2>{_render_table(_tail(data.lifecycle,25), ['cycle_id','event_type','paper_position_id','symbol','direction','entry_price','public_price','entry_cycle','expiry_cycle','ttl_cycles','paper_pnl_usd'])}</div></div>
      <div class='two section'><div><h2>Safety Boundary Review</h2>{_render_table(data.safety, ['check','passed','detail'])}</div><div><h2>Latest Public Price Reads</h2>{_render_table(_tail(data.prices,30), ['cycle_id','symbol','public_price','provider','public_route','fetch_status','latency_ms'])}</div></div>
      <div class='footer'>Read-only dashboard. It does not fetch market data, does not write payloads, does not control runtime, and cannot create paper/real orders. Version: {VERSION}</div>
    </div></body></html>"""

def write_dashboard_status(memory_dir: Path | str = DEFAULT_MEMORY_DIR) -> Path:
    memory_dir = Path(memory_dir)
    memory_dir.mkdir(parents=True, exist_ok=True)
    status = {
        "dashboard_status": "R58_1_OLDSTYLE_READ_ONLY_DASHBOARD_READY",
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now_utc(),
        "memory_dir": str(memory_dir),
        **READ_ONLY_FLAGS,
    }
    path = memory_dir / DASHBOARD_STATUS_FILE
    path.write_text(json.dumps(status, indent=2), encoding="utf-8")
    return path

class Handler(BaseHTTPRequestHandler):
    memory_dir: Path = DEFAULT_MEMORY_DIR
    refresh_seconds: int = 5
    def do_GET(self):
        if self.path not in ("/", "/index.html", "/dashboard"):
            self.send_error(404)
            return
        data = load_dashboard_data(self.memory_dir)
        content = render_dashboard(data, self.refresh_seconds).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)
    def log_message(self, fmt, *args):
        sys.stderr.write("r58.1-dashboard: " + fmt % args + "\n")

def serve(host: str, port: int, memory_dir: Path, refresh_seconds: int, open_browser: bool) -> None:
    write_dashboard_status(memory_dir)
    Handler.memory_dir = memory_dir
    Handler.refresh_seconds = refresh_seconds
    server = ThreadingHTTPServer((host, port), Handler)
    url = f"http://{host}:{port}"
    print(f"r58.1 oldstyle dashboard running at {url}")
    print(f"reading: {memory_dir}")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("dashboard stopped")
    finally:
        server.server_close()

def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=STEP_NAME)
    ap.add_argument("--host", default=DEFAULT_HOST)
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--memory-dir", default=str(DEFAULT_MEMORY_DIR))
    ap.add_argument("--refresh-seconds", type=int, default=5)
    ap.add_argument("--open-browser", action="store_true")
    args = ap.parse_args(argv)
    serve(args.host, args.port, Path(args.memory_dir), args.refresh_seconds, args.open_browser)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
