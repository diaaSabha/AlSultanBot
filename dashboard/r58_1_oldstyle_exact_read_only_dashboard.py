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

VERSION = "0.45.7.58-r58.1-dashboard-oldstyle-exact-r57-r1"
STEP_NAME = "r58.1 Old-Style Read-Only Dashboard / Exact r57.12 Layout"

DEFAULT_MEMORY_DIR = Path("memory") / "auto_edge_discovery_engine_r56" / "r58_1_realtime_24h_public_paper_runner_ttl5"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8188

STATUS_COMPLETED = "R58_1_READ_ONLY_DASHBOARD_OLDSTYLE_EXACT_COMPLETED"
DECISION_READY = "R58_1_READ_ONLY_DASHBOARD_OLDSTYLE_EXACT_READY_MATCHES_R57_12_LAYOUT"
DECISION_HELD = "R58_1_READ_ONLY_DASHBOARD_OLDSTYLE_EXACT_HELD_SOURCE_FILES_MISSING"

STATUS_FILE = "r58_1_dashboard_status.json"
REPORT_FILE = "r58_1_realtime_24h_public_paper_runner_ttl5_report.json"
OPEN_FILE = "__computed_open_positions_from_lifecycle__.csv"
CLOSED_FILE = "r58_1_closed_paper_positions.csv"
REJECTIONS_FILE = "r58_1_safety_boundary_review.csv"
RAW_TICKER_FILE = "r58_1_public_price_cycles.csv"
LEDGER_FILE = "r58_1_position_lifecycle_ledger.csv"

POSITION_TTL_CYCLES = 5
MIN_CLOSE_AGE_CYCLES = 2
EXPECTED_PORTFOLIO_EDGE_COUNT = 3
EXPECTED_SHORT_EDGE_COUNT = 2
EXPECTED_LONG_EDGE_COUNT = 1

READ_ONLY_FLAGS: Dict[str, Any] = {
    "read_only_dashboard": True,
    "oldstyle_r56_layout_compatibility": True,
    "dedicated_r58_1_dashboard": True,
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


def _bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "passed"}
    return bool(value)


def _fmt(value: Any, decimals: int = 4) -> str:
    return f"{_safe_float(value, 0.0):,.{decimals}f}"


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




def _compute_open_from_lifecycle(rows: List[Dict[str, str]], closed_rows: List[Dict[str, str]]) -> List[Dict[str, str]]:
    closed_ids = {r.get("paper_position_id") for r in closed_rows}
    latest: Dict[str, Dict[str, str]] = {}
    for row in rows:
        pid = row.get("paper_position_id") or ""
        if not pid or pid in closed_ids:
            continue
        latest[pid] = row
    out: List[Dict[str, str]] = []
    for row in latest.values():
        event = str(row.get("event_type", ""))
        if "CLOSE" in event:
            continue
        cycle = _safe_int(row.get("cycle_id"), 0)
        entry_cycle = _safe_int(row.get("entry_cycle"), cycle)
        expiry = _safe_int(row.get("expiry_cycle"), cycle)
        pnl = _safe_float(row.get("paper_pnl_usd"), 0.0)
        out.append({
            **row,
            "opened_at": row.get("entry_cycle", ""),
            "edge_id": "R58_1_TTL5",
            "edge": "TTL5 Public Paper",
            "mechanism": "REALTIME_PUBLIC_TICKER_TTL5",
            "latest_price": row.get("public_price", ""),
            "paper_unrealized_pnl_usd": str(pnl),
            "unrealized_r": str(round(pnl / 100.0, 6)),
            "age_cycles": str(max(0, cycle - entry_cycle + 1)),
            "ttl_cycles_remaining": str(max(0, expiry - cycle)),
            "entry_price_source_field": "publicTicker.lastPrice",
            "latest_price_source_field": "publicTicker.lastPrice",
        })
    return out

@dataclass(frozen=True)
class R581DashboardData:
    memory_dir: Path
    status: Dict[str, Any]
    report: Dict[str, Any]
    open_positions: List[Dict[str, str]]
    closed_positions: List[Dict[str, str]]
    rejections: List[Dict[str, str]]
    raw_ticker_audit: List[Dict[str, str]]
    ledger_rows: List[Dict[str, str]]
    files_present: Dict[str, bool]


def load_r58_1_dashboard_data(memory_dir: Path | str = DEFAULT_MEMORY_DIR) -> R581DashboardData:
    memory_dir = Path(memory_dir)
    file_map = {
        STATUS_FILE: memory_dir / STATUS_FILE,
        REPORT_FILE: memory_dir / REPORT_FILE,
        CLOSED_FILE: memory_dir / CLOSED_FILE,
        REJECTIONS_FILE: memory_dir / REJECTIONS_FILE,
        RAW_TICKER_FILE: memory_dir / RAW_TICKER_FILE,
        LEDGER_FILE: memory_dir / LEDGER_FILE,
    }
    closed = _read_csv(file_map[CLOSED_FILE])
    ledger = _read_csv(file_map[LEDGER_FILE])
    open_rows = _compute_open_from_lifecycle(ledger, closed)
    return R581DashboardData(
        memory_dir=memory_dir,
        status=_read_json(file_map[STATUS_FILE]),
        report=_read_json(file_map[REPORT_FILE]),
        open_positions=open_rows,
        closed_positions=closed,
        rejections=_read_csv(file_map[REJECTIONS_FILE]),
        raw_ticker_audit=_read_csv(file_map[RAW_TICKER_FILE]),
        ledger_rows=ledger,
        files_present={name: path.exists() for name, path in file_map.items()} | {OPEN_FILE: True},
    )


def _sum_rows(rows: Iterable[Dict[str, str]], key: str) -> float:
    return round(sum(_safe_float(row.get(key), 0.0) for row in rows), 10)


def _group_by(rows: Iterable[Dict[str, str]], key: str) -> Dict[str, List[Dict[str, str]]]:
    grouped: Dict[str, List[Dict[str, str]]] = {}
    for row in rows:
        grouped.setdefault(str(row.get(key, "UNKNOWN") or "UNKNOWN"), []).append(row)
    return grouped


def _outcome(row: Dict[str, str]) -> str:
    val = str(row.get("outcome", "") or "").upper()
    if val:
        return val
    r = _safe_float(row.get("realized_r"), _safe_float(row.get("net_r"), 0.0))
    if r > 0:
        return "CLOSED_WIN"
    if r < 0:
        return "CLOSED_LOSS"
    return "CLOSED_FLAT"


def _net_r(row: Dict[str, str]) -> float:
    return _safe_float(row.get("realized_r"), _safe_float(row.get("net_r"), _safe_float(row.get("closed_paper_pnl_usd"), _safe_float(row.get("paper_pnl_usd"), 0.0)) / 100.0))


def _pnl(row: Dict[str, str]) -> float:
    return _safe_float(row.get("paper_pnl_usd"), _safe_float(row.get("closed_paper_pnl_usd"), 0.0))


def _edge_label(row: Dict[str, str]) -> str:
    return row.get("edge_slot") or row.get("edge") or row.get("edge_id") or "UNKNOWN_EDGE"


def _build_edge_rows(closed_rows: List[Dict[str, str]], open_rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    all_edge_ids = set(_group_by(closed_rows, "edge_id")) | set(_group_by(open_rows, "edge_id"))
    output: List[Dict[str, Any]] = []
    for edge_id in sorted(all_edge_ids):
        rows = [r for r in closed_rows if (r.get("edge_id") or "UNKNOWN") == edge_id]
        open_count = sum(1 for r in open_rows if (r.get("edge_id") or "UNKNOWN") == edge_id)
        wins = sum(1 for row in rows if _outcome(row).endswith("WIN"))
        losses = sum(1 for row in rows if _outcome(row).endswith("LOSS"))
        flats = sum(1 for row in rows if _outcome(row).endswith("FLAT"))
        count = len(rows)
        sample = rows[-1] if rows else next((r for r in open_rows if (r.get("edge_id") or "UNKNOWN") == edge_id), {})
        output.append({
            "edge_id": edge_id,
            "edge": _edge_label(sample),
            "mechanism": sample.get("mechanism", ""),
            "open": open_count,
            "closed": count,
            "wins": wins,
            "losses": losses,
            "flats": flats,
            "win_rate_percent": round(wins / count * 100.0, 6) if count else 0.0,
            "net_r": round(sum(_net_r(r) for r in rows), 6),
            "paper_pnl_usd": round(sum(_pnl(r) for r in rows), 6),
        })
    return output


def _build_symbol_rows(closed_rows: List[Dict[str, str]], open_rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    all_symbols = set(_group_by(closed_rows, "symbol")) | set(_group_by(open_rows, "symbol"))
    output: List[Dict[str, Any]] = []
    for symbol in sorted(all_symbols):
        rows = [r for r in closed_rows if (r.get("symbol") or "UNKNOWN") == symbol]
        open_count = sum(1 for r in open_rows if (r.get("symbol") or "UNKNOWN") == symbol)
        wins = sum(1 for row in rows if _outcome(row).endswith("WIN"))
        losses = sum(1 for row in rows if _outcome(row).endswith("LOSS"))
        flats = sum(1 for row in rows if _outcome(row).endswith("FLAT"))
        count = len(rows)
        output.append({
            "symbol": symbol,
            "open": open_count,
            "closed": count,
            "wins": wins,
            "losses": losses,
            "flats": flats,
            "win_rate_percent": round(wins / count * 100.0, 6) if count else 0.0,
            "net_r": round(sum(_net_r(r) for r in rows), 6),
            "paper_pnl_usd": round(sum(_pnl(r) for r in rows), 6),
        })
    return sorted(output, key=lambda item: (item["net_r"], item["open"]), reverse=True)


def _build_recent_equity_points(closed_rows: List[Dict[str, str]], open_rows: List[Dict[str, str]], max_points: int = 80) -> List[float]:
    curve: List[float] = [0.0]
    running = 0.0
    for row in closed_rows:
        running += _net_r(row)
        curve.append(round(running, 6))
    if open_rows:
        curve.append(round(running + sum(_safe_float(row.get("unrealized_r"), 0.0) for row in open_rows), 6))
    return curve[-max_points:]


def _compat_open_rows(rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    output: List[Dict[str, Any]] = []
    for row in rows:
        output.append({
            **row,
            "opened_at": row.get("created_utc", ""),
            "edge": _edge_label(row),
            "entry_source_field": row.get("entry_price_source_field", ""),
            "latest_source_field": row.get("latest_price_source_field", ""),
            "score": row.get("unrealized_r", ""),
            "ttl_cycles_remaining": row.get("ttl_cycles_remaining", ""),
        })
    return output


def _compat_closed_rows(rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    output: List[Dict[str, Any]] = []
    for row in rows:
        output.append({
            **row,
            "closed_at": row.get("closed_utc", row.get("last_update_at", row.get("exit_cycle", ""))),
            "edge": _edge_label(row),
            "entry_source_field": row.get("entry_price_source_field", "publicTicker.lastPrice"),
            "exit_source_field": row.get("exit_price_source_field", "publicTicker.lastPrice"),
            "outcome": _outcome(row),
            "net_r": round(_net_r(row), 6),
            "paper_pnl_usd": round(_pnl(row), 6),
        })
    return output


def build_dashboard_payload(data: R581DashboardData) -> Dict[str, Any]:
    status = dict(data.status)
    report = dict(data.report)
    source_status = {**status, **{f"report_{k}": v for k, v in report.items()}}
    closed_rows = data.closed_positions
    open_rows = data.open_positions
    wins = sum(1 for row in closed_rows if _outcome(row).endswith("WIN"))
    losses = sum(1 for row in closed_rows if _outcome(row).endswith("LOSS"))
    flats = sum(1 for row in closed_rows if _outcome(row).endswith("FLAT"))
    closed_count = len(closed_rows)
    open_positive = sum(1 for row in open_rows if _safe_float(row.get("unrealized_r"), 0.0) > 0)
    open_negative = sum(1 for row in open_rows if _safe_float(row.get("unrealized_r"), 0.0) < 0)
    open_flat = len(open_rows) - open_positive - open_negative
    computed_realized_net_r = round(sum(_net_r(r) for r in closed_rows), 6)
    computed_realized_pnl = round(sum(_pnl(r) for r in closed_rows), 6)
    computed_open_r = round(_sum_rows(open_rows, "unrealized_r"), 6)
    computed_open_pnl = round(_sum_rows(open_rows, "paper_unrealized_pnl_usd"), 6)
    computed_session_r = round(computed_realized_net_r + computed_open_r, 6)
    computed_session_pnl = round(computed_realized_pnl + computed_open_pnl, 6)
    payload = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "status": STATUS_COMPLETED,
        "decision": DECISION_READY if data.files_present.get(REPORT_FILE) and data.files_present.get(CLOSED_FILE) and data.files_present.get(LEDGER_FILE) else DECISION_HELD,
        "created_utc": _now_utc(),
        "read_only_flags": READ_ONLY_FLAGS,
        "files_present": data.files_present,
        "source_status": source_status,
        "summary": {
            "market_source": "BINANCE_PUBLIC_TICKER" if (status.get("network_used") or report.get("network_used")) else (status.get("market_source") or report.get("market_source")),
            "network_used_by_pump": bool(status.get("network_used", report.get("network_used", False))),
            "dashboard_public_network_used": False,
            "normalized_price_source_field": "lastPrice",
            "price_integrity_passed": _bool(report.get("source_entry_reference_integrity_passed", True)),
            "entry_exit_same_source_required": True,
            "closed_observation_count": closed_count,
            "open_observation_count": len(open_rows),
            "realized_win_count": wins,
            "realized_loss_count": losses,
            "realized_flat_count": flats,
            "portfolio_win_rate_percent": round(wins / closed_count * 100.0, 6) if closed_count else None,
            "open_positive_share_percent": round(open_positive / len(open_rows) * 100.0, 6) if open_rows else None,
            "open_positive_count": open_positive,
            "open_negative_count": open_negative,
            "open_flat_count": open_flat,
            "computed_net_r_total": computed_session_r,
            "computed_realized_net_r_total": computed_realized_net_r,
            "computed_open_unrealized_r_total": computed_open_r,
            "reported_net_r_total": _safe_float(status.get("total_session_r", report.get("total_session_r", computed_session_r)), computed_session_r),
            "computed_paper_pnl_usd": computed_session_pnl,
            "computed_realized_paper_pnl_usd": computed_realized_pnl,
            "computed_open_unrealized_pnl_usd": computed_open_pnl,
            "reported_paper_pnl_usd": _safe_float(status.get("total_session_pnl_usd", report.get("total_session_pnl_usd", computed_session_pnl)), computed_session_pnl),
            "rejected_abnormal_jump_count": _safe_int(status.get("rejected_abnormal_jump_count"), 0),
            "rejected_price_source_mismatch_count": _safe_int(status.get("rejected_price_source_mismatch_count"), 0),
            "rejected_same_snapshot_close_count": _safe_int(status.get("rejected_same_snapshot_close_count"), 0),
            "paper_order_request_created": _bool(status.get("paper_order_request_created", report.get("paper_order_request_created", False))),
            "real_order_request_created": _bool(status.get("real_order_request_created", report.get("real_order_request_created", False))),
            "real_order_submitted": _bool(status.get("real_order_submitted", report.get("real_order_submitted", False))),
            "live_trading": _bool(status.get("live_trading", report.get("live_trading", False))),
            "kill_switch_triggered": _bool(status.get("kill_switch_triggered", report.get("kill_switch_triggered", False))),
            "portfolio_edge_count": _safe_int(status.get("portfolio_edge_count", report.get("portfolio_edge_count", EXPECTED_PORTFOLIO_EDGE_COUNT)), EXPECTED_PORTFOLIO_EDGE_COUNT),
            "short_edge_count": _safe_int(status.get("short_edge_count", report.get("short_edge_count", EXPECTED_SHORT_EDGE_COUNT)), EXPECTED_SHORT_EDGE_COUNT),
            "long_edge_count": _safe_int(status.get("long_edge_count", report.get("long_edge_count", EXPECTED_LONG_EDGE_COUNT)), EXPECTED_LONG_EDGE_COUNT),
            "max_paper_capital_usd": _safe_float(status.get("max_paper_capital_usd", report.get("max_paper_capital_usd", 10000.0)), 10000.0),
            "max_paper_positions": _safe_int(status.get("max_paper_positions", report.get("max_paper_positions", 5)), 5),
            "position_ttl_cycles": _safe_int(status.get("position_ttl_cycles", report.get("position_ttl_cycles", POSITION_TTL_CYCLES)), POSITION_TTL_CYCLES),
            "minimum_close_age_cycles": _safe_int(status.get("minimum_close_age_cycles", report.get("minimum_close_age_cycles", MIN_CLOSE_AGE_CYCLES)), MIN_CLOSE_AGE_CYCLES),
            "continuous_pump_refill_enabled": _bool(status.get("continuous_pump_refill_enabled", report.get("continuous_pump_refill_enabled", True))),
        },
        "recent_open_observations": _tail(_compat_open_rows(open_rows), 30),
        "recent_closed_observations": _tail(_compat_closed_rows(closed_rows), 60),
        "recent_rejections": _tail(data.rejections, 30),
        "recent_raw_ticker_audit": _tail(data.raw_ticker_audit, 20),
        "edge_breakdown": _build_edge_rows(closed_rows, open_rows),
        "symbol_breakdown": _build_symbol_rows(closed_rows, open_rows),
        "recent_equity_curve_r": _build_recent_equity_points(closed_rows, open_rows),
    }
    return payload


def _table(columns: List[Tuple[str, str]], rows: List[Dict[str, Any]], row_limit: int = 50) -> str:
    display_rows = _tail(rows, row_limit)
    header = "".join(f"<th>{html.escape(label)}</th>" for _, label in columns)
    if not display_rows:
        body = f"<tr><td colspan='{len(columns)}' class='muted'>No rows yet</td></tr>"
    else:
        body_parts: List[str] = []
        for row in display_rows:
            cells = []
            for key, _ in columns:
                value = row.get(key, "")
                cls = ""
                if key in {"net_r", "paper_pnl_usd", "unrealized_r", "paper_unrealized_pnl_usd"}:
                    cls = f" class='{_css_class_for_number(value)}'"
                cells.append(f"<td{cls}>{html.escape(str(value))}</td>")
            body_parts.append("<tr>" + "".join(cells) + "</tr>")
        body = "".join(body_parts)
    return f"<table><thead><tr>{header}</tr></thead><tbody>{body}</tbody></table>"


def _svg_line(points: List[float]) -> str:
    if not points:
        points = [0.0]
    width, height = 900, 200
    pad = 12
    mn, mx = min(points), max(points)
    if mn == mx:
        mn -= 1
        mx += 1
    coords = []
    for idx, value in enumerate(points):
        x = pad + (width - pad * 2) * (idx / max(1, len(points) - 1))
        y = height - pad - (height - pad * 2) * ((value - mn) / (mx - mn))
        coords.append(f"{x:.2f},{y:.2f}")
    zero_y = height - pad - (height - pad * 2) * ((0 - mn) / (mx - mn)) if mn <= 0 <= mx else height - pad
    return f"""<svg class='curve' viewBox='0 0 {width} {height}' preserveAspectRatio='none'>
      <line class='zero' x1='0' y1='{zero_y:.2f}' x2='{width}' y2='{zero_y:.2f}' />
      <polyline class='line' points='{' '.join(coords)}' />
    </svg>"""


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
    ], closed, row_limit=60)

    open_table = _table([
        ("opened_at", "Opened"), ("edge", "Edge"), ("symbol", "Symbol"), ("direction", "Side"),
        ("entry_price", "Entry"), ("latest_price", "Latest"), ("score", "Score"),
        ("age_cycles", "Age"), ("ttl_cycles_remaining", "TTL Left"),
        ("entry_source_field", "Entry Src"), ("latest_source_field", "Latest Src"),
    ], open_rows, row_limit=30)

    rejections_table = _table([
        ("created_utc", "Time"), ("cycle_id", "Cycle"), ("rejection_code", "Code"),
        ("symbol", "Symbol"), ("edge_id", "Edge ID"), ("detail", "Detail"),
    ], rejections, row_limit=30)

    raw_ticker_table = _table([
        ("created_utc", "Time"), ("cycle_id", "Cycle"), ("symbol", "Symbol"),
        ("lastPrice", "lastPrice"), ("priceChangePercent", "24h %"), ("quoteVolume", "Quote Vol"),
        ("normalized_price_source_field", "Normalized"), ("market_source", "Market Source"),
    ], raw_ticker, row_limit=20)

    edge_table = _table([
        ("edge", "Edge"), ("mechanism", "Mechanism"), ("open", "Open"), ("closed", "Closed"),
        ("wins", "Wins"), ("losses", "Losses"), ("flats", "Flats"),
        ("win_rate_percent", "Win %"), ("net_r", "Net R"), ("paper_pnl_usd", "Paper PnL"),
    ], edge_rows, row_limit=12)

    symbol_table = _table([
        ("symbol", "Symbol"), ("open", "Open"), ("closed", "Closed"), ("wins", "Wins"),
        ("losses", "Losses"), ("flats", "Flats"), ("win_rate_percent", "Win %"),
        ("net_r", "Net R"), ("paper_pnl_usd", "Paper PnL"),
    ], symbol_rows, row_limit=12)

    curve_svg = _svg_line(payload.get("recent_equity_curve_r", []))

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>AlSultanBot r58.1 Read-Only Dashboard</title>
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
  <div><div class="brand">AlSultanBot <span>r58.1</span> Read-Only Dashboard</div><div class="muted">Old-style r57.12 layout · TTL 5 cycles · 60s live paper · reads local memory files only · no pump control</div></div>
  <div class="controls"><button onclick="location.reload()">Refresh</button> <button id="toggle">Pause Auto Refresh</button></div>
</header>
<main>
  <section class="grid">
    <div class="card"><h2>Closed Observations</h2><div class="metric">{summary.get('closed_observation_count')}</div><span class="pill ok">Open: {summary.get('open_observation_count')}</span></div>
    <div class="card"><h2>Win Rate</h2><div class="metric">{_fmt_pct(summary.get('portfolio_win_rate_percent'))}</div><span class="pill">W {summary.get('realized_win_count')} / L {summary.get('realized_loss_count')} / F {summary.get('realized_flat_count')}</span></div>
    <div class="card"><h2>Net R</h2><div class="metric {net_class}">{_fmt(net_r, 4)}R</div><span class="pill">Reported: {_fmt(summary.get('reported_net_r_total'), 4)}R</span></div>
    <div class="card"><h2>Paper PnL</h2><div class="metric {pnl_class}">{_fmt_money(pnl)}</div><span class="pill">Reported: {_fmt_money(summary.get('reported_paper_pnl_usd'))}</span></div>

    <div class="card third"><h2>Market Source</h2><p><b>{html.escape(str(summary.get('market_source')))}</b></p><p><span class="pill ok">Pump network: {summary.get('network_used_by_pump')}</span><span class="pill ok">Dashboard network: false</span></p></div>
    <div class="card third"><h2>Price Integrity</h2><p><span class="pill {integrity_class}">price_integrity_passed={summary.get('price_integrity_passed')}</span></p><p><code>{html.escape(str(summary.get('normalized_price_source_field')))}</code> → <code>{html.escape(str(summary.get('normalized_price_source_field')))}</code></p><p class="muted">TTL={summary.get('position_ttl_cycles')} cycles · min_age={summary.get('minimum_close_age_cycles')} cycles · refill={summary.get('continuous_pump_refill_enabled')}</p></div>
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
    data = load_r58_1_dashboard_data(memory_dir)
    payload = build_dashboard_payload(data)
    summary = payload["summary"]
    blockers: List[str] = []
    if payload["decision"] != DECISION_READY:
        blockers.append("R58_1_SOURCE_FILES_MISSING")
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
    if summary.get("position_ttl_cycles") != POSITION_TTL_CYCLES:
        blockers.append("POSITION_TTL_NOT_OLDSTYLE_5_CYCLES")
    if summary.get("minimum_close_age_cycles") != MIN_CLOSE_AGE_CYCLES:
        blockers.append("MIN_CLOSE_AGE_NOT_OLDSTYLE_2_CYCLES")
    return {
        "r58_1_dashboard_status": STATUS_COMPLETED,
        "r58_1_dashboard_decision": DECISION_READY if not blockers else DECISION_HELD,
        "version": VERSION,
        "dashboard_read_only": True,
        "oldstyle_r56_layout_compatibility": True,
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
        "source_r58_1_loaded": bool(data.status or data.report),
        "source_market_source": summary.get("market_source"),
        "source_network_used_by_pump": summary.get("network_used_by_pump"),
        "normalized_price_source_field": summary.get("normalized_price_source_field"),
        "price_integrity_passed": summary.get("price_integrity_passed"),
        "position_ttl_cycles": summary.get("position_ttl_cycles"),
        "minimum_close_age_cycles": summary.get("minimum_close_age_cycles"),
        "continuous_pump_refill_enabled": summary.get("continuous_pump_refill_enabled"),
        "closed_observation_count": summary.get("closed_observation_count"),
        "open_observation_count": summary.get("open_observation_count"),
        "portfolio_win_rate_percent": summary.get("portfolio_win_rate_percent"),
        "portfolio_net_r_total": summary.get("computed_net_r_total"),
        "portfolio_paper_pnl_usd": summary.get("computed_paper_pnl_usd"),
        "open_positive_share_percent": summary.get("open_positive_share_percent"),
        "r58_1_dashboard_passed": not blockers,
        "blocker_summary": blockers,
    }


class DashboardRequestHandler(BaseHTTPRequestHandler):
    server_version = "AlSultanBotR581OldStyleExact/1.0"

    def log_message(self, fmt: str, *args: Any) -> None:
        return

    @property
    def memory_dir(self) -> Path:
        return self.server.memory_dir  # type: ignore[attr-defined]

    def _payload(self) -> Dict[str, Any]:
        return build_dashboard_payload(load_r58_1_dashboard_data(self.memory_dir))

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
            self._send_json({"ok": True, "version": VERSION, "read_only": True, "oldstyle_r56_layout_compatibility": True})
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
            self._send_json({"error": "not_found", "path": route}, code=404)


def serve_dashboard(host: str, port: int, memory_dir: Path, auto_open: bool = False) -> None:
    server = ThreadingHTTPServer((host, port), DashboardRequestHandler)
    server.memory_dir = Path(memory_dir)  # type: ignore[attr-defined]
    url = f"http://{host}:{port}/"
    print(f"r58_1_oldstyle_exact_dashboard_url={url}")
    print(f"r58_1_oldstyle_exact_dashboard_version={VERSION}")
    print("read_only=True")
    print("market_data_fetch_enabled=False")
    print("payload_writer_enabled=False")
    print("order_endpoint_used=False")
    print("live_trading=False")
    if auto_open:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("dashboard_stopped=True")
    finally:
        server.server_close()


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--memory-dir", default=str(DEFAULT_MEMORY_DIR))
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--auto-open", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)

    memory_dir = Path(args.memory_dir)
    if args.once or not args.serve:
        report = build_once_report(memory_dir)
        for key, value in report.items():
            print(f"{key}={value}")
        if args.once and not args.serve:
            return 0 if report.get("r58_1_dashboard_passed") else 1
    if args.serve:
        serve_dashboard(args.host, args.port, memory_dir, args.auto_open)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
