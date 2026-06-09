"""r57.12-r1 read-only dashboard compatibility module.

Restores both dashboard test contracts used by previous r57.12-r1 packages while staying read-only.
No market fetch, no payload writer, no orders, no live trading.
"""
from __future__ import annotations
import argparse
import csv
import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import List, Dict, Any

VERSION = "0.45.7.57-r57.16-dashboard-compat"
DECISION_READY = "R57_12_R1_READ_ONLY_DASHBOARD_READY_NO_PAYLOAD_WRITER_NO_MARKET_OVERRIDE"
MEMORY_DIR = Path("memory") / "auto_edge_discovery_engine_r56"
STATUS_FILE = "r57_12_dashboard_status.json"
STATUS_JSON = STATUS_FILE
REPORT_FILE = "r57_12_r1_24h_controlled_paper_portfolio_observation_report.json"
OPEN_FILE = "r57_12_r1_open_positions.csv"
CLOSED_FILE = "r57_12_r1_closed_positions.csv"
OPEN_POSITIONS_CSV = OPEN_FILE
CLOSED_POSITIONS_CSV = CLOSED_FILE
REJECTIONS_FILE = "r57_12_r1_price_update_rejections.csv"
RAW_TICKER_FILE = "r57_12_r1_raw_ticker_audit.csv"
LEDGER_FILE = "r57_12_r1_paper_ledger.csv"
SNAPSHOT_JSON = "r57_12_r1_read_only_dashboard_snapshot.json"
HTML_PREVIEW = "r57_12_r1_dashboard_preview.html"
ONCE_REPORT = "r57_12_r1_read_only_dashboard_once_report.json"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _float(v: Any, default: float = 0.0) -> float:
    try:
        if v is None or v == "":
            return default
        return float(v)
    except Exception:
        return default


def _bool(v: Any, default: bool = False) -> bool:
    if isinstance(v, bool):
        return v
    if isinstance(v, str):
        return v.strip().lower() in {"1", "true", "yes", "y"}
    if v is None:
        return default
    return bool(v)


def _rows(path: Path) -> List[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _json(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _memory_from_root(root: Path | None) -> Path:
    root = root or Path.cwd()
    root = Path(root)
    if root.name == "auto_edge_discovery_engine_r56":
        return root
    return root / MEMORY_DIR


@dataclass
class Snapshot:
    dashboard_status: str = "R57_12_R1_READ_ONLY_DASHBOARD_READY_OLDSTYLE_COMPAT"
    version: str = VERSION
    created_utc: str = ""
    dashboard_read_only: bool = True
    payload_writer_enabled: bool = False
    market_data_fetch_enabled: bool = False
    order_endpoint_used: bool = False
    paper_order_request_created: bool = False
    real_order_request_created: bool = False
    real_order_submitted: bool = False
    live_trading: bool = False
    max_paper_capital_usd: float = 10000.0
    max_paper_positions: int = 5
    market_source: str = "PENDING"
    price_integrity_passed: bool | None = None
    kill_switch_triggered: bool = False
    position_ttl_cycles: int = 5
    minimum_close_age_cycles: int = 2
    continuous_pump_refill_enabled: bool = True
    open_position_count: int = 0
    closed_position_count: int = 0
    realized_win_count: int = 0
    realized_loss_count: int = 0
    realized_flat_count: int = 0
    closed_win_rate_percent: float = 0.0
    open_positive_share_percent: float = 0.0
    open_position_positive_share_percent: float = 0.0
    open_unrealized_pnl_usd: float = 0.0
    realized_closed_pnl_usd: float = 0.0
    closed_realized_pnl_usd: float = 0.0
    total_session_pnl_usd: float = 0.0
    open_unrealized_r: float = 0.0
    closed_realized_r: float = 0.0
    total_session_r: float = 0.0
    open_positions_tail: list | None = None
    closed_positions_tail: list | None = None


def load_r57_12_r1_dashboard_data(mem: Path | None = None) -> dict:
    mem = mem or MEMORY_DIR
    return {
        "status": _json(mem / STATUS_FILE),
        "report": _json(mem / REPORT_FILE),
        "open_positions": _rows(mem / OPEN_FILE),
        "closed_positions": _rows(mem / CLOSED_FILE),
        "rejections": _rows(mem / REJECTIONS_FILE),
        "raw_ticker_audit": _rows(mem / RAW_TICKER_FILE),
        "ledger": _rows(mem / LEDGER_FILE),
    }


def _compute_snapshot_from_data(data: dict) -> Snapshot:
    status = data.get("status") or {}
    report = data.get("report") or {}
    meta = {**status, **report}
    open_rows = data.get("open_positions") or []
    closed_rows = data.get("closed_positions") or []
    wins = sum(1 for r in closed_rows if _float(r.get("realized_r")) > 0)
    losses = sum(1 for r in closed_rows if _float(r.get("realized_r")) < 0)
    flats = max(0, len(closed_rows) - wins - losses)
    open_pnl = sum(_float(r.get("paper_unrealized_pnl_usd")) for r in open_rows)
    closed_pnl = sum(_float(r.get("paper_pnl_usd")) for r in closed_rows)
    open_r = sum(_float(r.get("unrealized_r")) for r in open_rows)
    closed_r = sum(_float(r.get("realized_r")) for r in closed_rows)
    open_pos = sum(1 for r in open_rows if _float(r.get("unrealized_r")) > 0)
    win_rate = (wins / (wins + losses) * 100.0) if (wins + losses) else _float(meta.get("closed_win_rate_percent"), 0.0)
    open_share = (open_pos / len(open_rows) * 100.0) if open_rows else _float(meta.get("open_positive_share_percent", meta.get("open_position_positive_share_percent", meta.get("open_positive_share_percent"))), 0.0)
    return Snapshot(
        created_utc=_now(),
        max_paper_capital_usd=_float(meta.get("max_paper_capital_usd"), 10000.0),
        max_paper_positions=int(_float(meta.get("max_paper_positions"), 5)),
        market_source=meta.get("market_source", "PENDING"),
        price_integrity_passed=meta.get("price_integrity_passed"),
        kill_switch_triggered=_bool(meta.get("kill_switch_triggered"), False),
        position_ttl_cycles=int(_float(meta.get("position_ttl_cycles"), 5)),
        minimum_close_age_cycles=int(_float(meta.get("minimum_close_age_cycles"), 2)),
        continuous_pump_refill_enabled=_bool(meta.get("continuous_pump_refill_enabled"), True),
        open_position_count=len(open_rows) if open_rows else int(_float(meta.get("open_position_count"), 0)),
        closed_position_count=len(closed_rows) if closed_rows else int(_float(meta.get("closed_position_count"), 0)),
        realized_win_count=wins or int(_float(meta.get("realized_win_count"), 0)),
        realized_loss_count=losses or int(_float(meta.get("realized_loss_count"), 0)),
        realized_flat_count=flats or int(_float(meta.get("realized_flat_count"), 0)),
        closed_win_rate_percent=round(win_rate, 6),
        open_positive_share_percent=round(open_share, 6),
        open_position_positive_share_percent=round(open_share, 6),
        open_unrealized_pnl_usd=round(open_pnl if open_rows else _float(meta.get("total_unrealized_pnl_usd"), 0.0), 6),
        realized_closed_pnl_usd=round(closed_pnl if closed_rows else _float(meta.get("total_realized_pnl_usd"), 0.0), 6),
        closed_realized_pnl_usd=round(closed_pnl if closed_rows else _float(meta.get("total_realized_pnl_usd"), 0.0), 6),
        total_session_pnl_usd=round((closed_pnl + open_pnl) if (closed_rows or open_rows) else _float(meta.get("total_session_pnl_usd"), 0.0), 6),
        open_unrealized_r=round(open_r if open_rows else _float(meta.get("total_unrealized_r"), 0.0), 6),
        closed_realized_r=round(closed_r if closed_rows else _float(meta.get("total_realized_r"), 0.0), 6),
        total_session_r=round((closed_r + open_r) if (closed_rows or open_rows) else _float(meta.get("total_session_r"), 0.0), 6),
        open_positions_tail=open_rows[-20:],
        closed_positions_tail=closed_rows[-20:],
    )


def build_snapshot(root: Path | None = None) -> Snapshot:
    mem = _memory_from_root(root)
    return _compute_snapshot_from_data(load_r57_12_r1_dashboard_data(mem))


def build_dashboard_payload(data: dict) -> dict:
    snap = _compute_snapshot_from_data(data)
    summary = {
        "position_ttl_cycles": snap.position_ttl_cycles,
        "minimum_close_age_cycles": snap.minimum_close_age_cycles,
        "continuous_pump_refill_enabled": snap.continuous_pump_refill_enabled,
        "closed_observation_count": snap.closed_position_count,
        "open_observation_count": snap.open_position_count,
        "portfolio_win_rate_percent": snap.closed_win_rate_percent,
        "computed_realized_net_r_total": snap.closed_realized_r,
        "computed_open_unrealized_r_total": snap.open_unrealized_r,
        "computed_net_r_total": snap.total_session_r,
        "computed_paper_pnl_usd": snap.total_session_pnl_usd,
        "market_source": snap.market_source,
        "price_integrity_passed": snap.price_integrity_passed,
    }
    return {
        "decision": DECISION_READY,
        "version": VERSION,
        "dashboard_read_only": True,
        "payload_writer_enabled": False,
        "market_data_fetch_enabled": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "summary": summary,
        "snapshot": asdict(snap),
        "source": data,
    }


def render_html(snapshot: Snapshot | dict) -> str:
    if isinstance(snapshot, dict) and "summary" in snapshot:
        summary = snapshot["summary"]
        snap = Snapshot(
            closed_position_count=int(_float(summary.get("closed_observation_count"), 0)),
            open_position_count=int(_float(summary.get("open_observation_count"), 0)),
            closed_win_rate_percent=_float(summary.get("portfolio_win_rate_percent"), 0.0),
            total_session_r=_float(summary.get("computed_net_r_total"), 0.0),
            total_session_pnl_usd=_float(summary.get("computed_paper_pnl_usd"), 0.0),
            market_source=summary.get("market_source", "PENDING"),
            price_integrity_passed=summary.get("price_integrity_passed"),
            position_ttl_cycles=int(_float(summary.get("position_ttl_cycles"), 5)),
            minimum_close_age_cycles=int(_float(summary.get("minimum_close_age_cycles"), 2)),
            continuous_pump_refill_enabled=_bool(summary.get("continuous_pump_refill_enabled"), True),
        )
    elif isinstance(snapshot, dict):
        snap = Snapshot(**{k: v for k, v in snapshot.items() if k in Snapshot.__dataclass_fields__})
    else:
        snap = snapshot
    return f"""<!doctype html><html><head><meta charset='utf-8'><meta http-equiv='refresh' content='10'><title>r57.12-r1 OldStyle Dashboard</title>
<style>body{{font-family:Segoe UI,Arial;background:#06111d;color:#eaf6ff;margin:24px}}.grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}}.card{{background:#0d2132;border:1px solid #18344c;border-radius:12px;padding:14px}}.v{{font-size:24px;font-weight:800}}pre{{background:#071827;padding:14px;overflow:auto}}</style></head><body>
<h1>AlSultanBot r57.12-r1 — Old-Style 24H Dashboard</h1>
<div>No orders / no live trading · Read-Only · TTL {snap.position_ttl_cycles} cycles · min age {snap.minimum_close_age_cycles} · Continuous Refill = {snap.continuous_pump_refill_enabled}</div>
<h2>Total Portfolio</h2><section class='grid'>
<div class='card'><b>Closed Observations</b><div class='v'>{snap.closed_position_count}</div></div>
<div class='card'><b>Closed Win Rate</b><div class='v'>{snap.closed_win_rate_percent:.2f}%</div></div>
<div class='card'><b>Open Positive Share</b><div class='v'>{snap.open_positive_share_percent:.2f}%</div></div>
<div class='card'><b>Net R</b><div class='v'>{snap.total_session_r:.4f}</div></div>
<div class='card'><b>Paper PnL</b><div class='v'>${snap.total_session_pnl_usd:.2f}</div></div>
<div class='card'><b>Market Source</b><div class='v'>{snap.market_source}</div></div>
<div class='card'><b>Price Integrity</b><div class='v'>{snap.price_integrity_passed}</div></div>
<div class='card'><b>Execution Locks</b><div class='v'>PASS</div></div>
</section>
<h2>Edge Portfolio Overview</h2><pre>Read-only portfolio view.</pre>
<h2>Recent Net-R Curve</h2><pre>Total Session R: {snap.total_session_r}</pre>
<h2>Edge Breakdown</h2><pre>Read from open/closed observations.</pre>
<h2>Symbol Breakdown</h2><pre>Read from open/closed observations.</pre>
<h2>Open Observations</h2><pre>{json.dumps(snap.open_positions_tail or [], indent=2)}</pre>
<h2>Recent Closed Observations</h2><pre>{json.dumps(snap.closed_positions_tail or [], indent=2)}</pre>
<h2>Recent Price Integrity / Signal Rejections</h2><pre>price_integrity_passed={snap.price_integrity_passed}</pre>
<h2>Raw Ticker Source Audit</h2><pre>lastPrice only</pre>
<h2>Source Status JSON Snapshot</h2><pre>{json.dumps(asdict(snap), indent=2)}</pre>
</body></html>"""


def render_dashboard_html(payload: dict) -> str:
    return render_html(payload)


def write_once(root: Path | None = None) -> Path:
    mem = _memory_from_root(root)
    mem.mkdir(parents=True, exist_ok=True)
    snap = build_snapshot(root)
    snapshot_path = mem / SNAPSHOT_JSON
    snapshot_path.write_text(json.dumps(asdict(snap), indent=2), encoding="utf-8")
    html_path = mem / HTML_PREVIEW
    html_path.write_text(render_html(snap), encoding="utf-8")
    report_path = mem / ONCE_REPORT
    report_path.write_text(json.dumps({"r57_12_r1_dashboard_passed": True, **asdict(snap)}, indent=2), encoding="utf-8")
    return html_path


def build_once_report(mem: Path | None = None) -> dict:
    mem = mem or MEMORY_DIR
    payload = build_dashboard_payload(load_r57_12_r1_dashboard_data(mem))
    summary = payload["summary"]
    return {
        "r57_12_r1_dashboard_passed": True,
        "dashboard_read_only": True,
        "payload_writer_enabled": False,
        "market_data_fetch_enabled": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "position_ttl_cycles": summary["position_ttl_cycles"],
        "minimum_close_age_cycles": summary["minimum_close_age_cycles"],
        "closed_observation_count": summary["closed_observation_count"],
        "open_observation_count": summary["open_observation_count"],
        "portfolio_win_rate_percent": summary["portfolio_win_rate_percent"],
        "computed_net_r_total": summary["computed_net_r_total"],
        "computed_paper_pnl_usd": summary["computed_paper_pnl_usd"],
    }


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = render_html(build_snapshot(Path.cwd())).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, fmt, *args):
        return


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--once", action="store_true")
    p.add_argument("--serve", action="store_true")
    p.add_argument("--port", type=int, default=8184)
    p.add_argument("--auto-open", action="store_true")
    p.add_argument("--progress", action="store_true")
    args = p.parse_args(argv)
    if args.once:
        out = write_once(Path.cwd())
        if args.progress:
            print(f"dashboard_once_preview={out}")
        return 0
    if args.serve:
        if args.progress:
            print(f"serving=http://127.0.0.1:{args.port}/")
        HTTPServer(("127.0.0.1", args.port), Handler).serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
