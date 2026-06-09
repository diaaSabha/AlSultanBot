from __future__ import annotations

import argparse
import csv
import html
import json
import os
import socketserver
import threading
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

VERSION = "0.45.7.57-r57.12-dashboard-r5-winrate-clarity"
ROOT_DEFAULT = Path(".")
MEMORY_DIR = Path("memory") / "auto_edge_discovery_engine_r56"

R57_12_REPORT = MEMORY_DIR / "r57_12_24h_controlled_paper_portfolio_observation_report.json"
R57_12_DASHBOARD = MEMORY_DIR / "r57_12_dashboard_status.json"
R57_12_OPEN = MEMORY_DIR / "r57_12_open_positions.csv"
R57_12_CLOSED = MEMORY_DIR / "r57_12_closed_positions.csv"
R57_11_REPORT = MEMORY_DIR / "r57_11_controlled_public_paper_portfolio_signal_pump_ledger_writer_report.json"
R57_9_STATE = MEMORY_DIR / "r57_9_paper_portfolio_runtime_state.json"

SAFETY_FLAGS = [
    "paper_order_request_created",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading",
    "runtime_activation_created",
]

DISPLAY_OPEN_COLUMNS = [
    "paper_position_id", "symbol", "side", "edge_slot", "mechanism", "entry_price", "latest_price",
    "unrealized_r", "created_utc", "last_update_at",
]
DISPLAY_CLOSED_COLUMNS = [
    "paper_position_id", "symbol", "side", "edge_slot", "mechanism", "entry_price", "exit_price",
    "net_r", "realized_r", "paper_pnl_usd", "created_utc", "closed_utc",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def safe_read_json(path: Path) -> Dict[str, Any]:
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"_read_error": str(exc), "_path": str(path)}
    return {}


def safe_read_csv(path: Path, limit: int = 500) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        return rows[-limit:]
    except Exception as exc:
        return [{"_read_error": str(exc), "_path": str(path)}]


def first_value(*values: Any, default: Any = None) -> Any:
    for value in values:
        if value is not None and value != "":
            return value
    return default


def to_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def to_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "y"}
    if value is None:
        return default
    return bool(value)


def pick_numeric(row: Dict[str, Any], keys: List[str], default: float = 0.0) -> float:
    for key in keys:
        if key in row and row.get(key) not in (None, ""):
            return to_float(row.get(key), default)
    return default


def pick_text(row: Dict[str, Any], keys: List[str], default: str = "UNKNOWN") -> str:
    for key in keys:
        value = row.get(key)
        if value not in (None, ""):
            return str(value)
    return default


def compute_win_rate(closed_rows: List[Dict[str, str]]) -> Tuple[int, int, int, int, float]:
    wins = losses = flats = 0
    for row in closed_rows:
        r = pick_numeric(row, ["net_r", "realized_r", "pnl_r", "closed_r", "position_net_r"], 0.0)
        if r > 0:
            wins += 1
        elif r < 0:
            losses += 1
        else:
            flats += 1
    total = wins + losses + flats
    win_rate = (wins / total * 100.0) if total else 0.0
    return total, wins, losses, flats, win_rate




def compute_open_position_share(open_rows: List[Dict[str, str]]) -> Tuple[int, int, int, int, float]:
    positive = negative = flat = 0
    for row in open_rows:
        r = pick_numeric(row, ["unrealized_r", "open_r", "current_r", "floating_r"], 0.0)
        if r > 0:
            positive += 1
        elif r < 0:
            negative += 1
        else:
            flat += 1
    total = positive + negative + flat
    positive_share = (positive / total * 100.0) if total else 0.0
    return total, positive, negative, flat, positive_share


def build_curve_points(closed_rows: List[Dict[str, str]], max_points: int = 80) -> List[float]:
    curve: List[float] = [0.0]
    running = 0.0
    for row in closed_rows:
        running += pick_numeric(row, ["net_r", "realized_r", "pnl_r", "closed_r", "position_net_r"], 0.0)
        curve.append(round(running, 6))
    if len(curve) > max_points:
        step = max(1, len(curve) // max_points)
        curve = curve[::step]
        if curve[-1] != running:
            curve.append(round(running, 6))
    return curve


def summarize_breakdown(rows: List[Dict[str, str]], group_keys: List[str]) -> List[Dict[str, Any]]:
    summary: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        key = pick_text(row, group_keys, "UNKNOWN")
        r = pick_numeric(row, ["net_r", "realized_r", "pnl_r", "closed_r", "position_net_r"], 0.0)
        item = summary.setdefault(key, {"name": key, "closed": 0, "wins": 0, "losses": 0, "flats": 0, "net_r": 0.0})
        item["closed"] += 1
        item["net_r"] += r
        if r > 0:
            item["wins"] += 1
        elif r < 0:
            item["losses"] += 1
        else:
            item["flats"] += 1
    result: List[Dict[str, Any]] = []
    for item in summary.values():
        closed = item["closed"] or 1
        item["win_rate_pct"] = round(item["wins"] / closed * 100.0, 2)
        item["net_r"] = round(item["net_r"], 6)
        result.append(item)
    result.sort(key=lambda x: x["net_r"], reverse=True)
    return result




def summarize_portfolio_edges(open_rows: List[Dict[str, str]], closed_rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    summary: Dict[str, Dict[str, Any]] = {}

    def ensure(row: Dict[str, str]) -> Dict[str, Any]:
        slot = pick_text(row, ["edge_slot", "edge_id", "edge"], "UNKNOWN_EDGE")
        item = summary.setdefault(slot, {
            "edge_slot": slot,
            "edge_id": pick_text(row, ["edge_id"], slot),
            "mechanism": pick_text(row, ["mechanism"], "UNKNOWN"),
            "symbols": set(),
            "directions": set(),
            "open": 0,
            "closed": 0,
            "wins": 0,
            "losses": 0,
            "flats": 0,
            "realized_r": 0.0,
            "unrealized_r": 0.0,
            "total_r": 0.0,
            "realized_pnl_usd": 0.0,
            "unrealized_pnl_usd": 0.0,
            "total_pnl_usd": 0.0,
        })
        item["symbols"].add(pick_text(row, ["symbol"], "UNKNOWN"))
        item["directions"].add(pick_text(row, ["direction", "side"], "UNKNOWN"))
        return item

    for row in closed_rows:
        item = ensure(row)
        r = pick_numeric(row, ["net_r", "realized_r", "pnl_r", "closed_r", "position_net_r"], 0.0)
        pnl = pick_numeric(row, ["paper_pnl_usd", "realized_pnl_usd", "closed_pnl_usd", "position_pnl_usd"], 0.0)
        item["closed"] += 1
        item["realized_r"] += r
        item["realized_pnl_usd"] += pnl
        if r > 0:
            item["wins"] += 1
        elif r < 0:
            item["losses"] += 1
        else:
            item["flats"] += 1

    for row in open_rows:
        item = ensure(row)
        r = pick_numeric(row, ["unrealized_r", "open_r", "current_r", "floating_r"], 0.0)
        pnl = pick_numeric(row, ["paper_unrealized_pnl_usd", "unrealized_pnl_usd", "open_pnl_usd", "floating_pnl_usd"], 0.0)
        item["open"] += 1
        item["unrealized_r"] += r
        item["unrealized_pnl_usd"] += pnl

    result: List[Dict[str, Any]] = []
    for item in summary.values():
        closed = item["closed"] or 0
        item["win_rate_pct"] = round((item["wins"] / closed * 100.0), 2) if closed else 0.0
        item["total_r"] = item["realized_r"] + item["unrealized_r"]
        item["total_pnl_usd"] = item["realized_pnl_usd"] + item["unrealized_pnl_usd"]
        item["symbols"] = ", ".join(sorted(item["symbols"]))
        item["directions"] = ", ".join(sorted(item["directions"]))
        for key in ["realized_r", "unrealized_r", "total_r", "realized_pnl_usd", "unrealized_pnl_usd", "total_pnl_usd"]:
            item[key] = round(float(item[key]), 6)
        result.append(item)
    result.sort(key=lambda x: (x["edge_slot"], x["symbols"]))
    return result


def summarize_portfolio_symbols(open_rows: List[Dict[str, str]], closed_rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    summary: Dict[str, Dict[str, Any]] = {}

    def ensure(row: Dict[str, str]) -> Dict[str, Any]:
        symbol = pick_text(row, ["symbol"], "UNKNOWN")
        item = summary.setdefault(symbol, {
            "symbol": symbol,
            "open": 0,
            "closed": 0,
            "wins": 0,
            "losses": 0,
            "flats": 0,
            "realized_r": 0.0,
            "unrealized_r": 0.0,
            "total_r": 0.0,
            "realized_pnl_usd": 0.0,
            "unrealized_pnl_usd": 0.0,
            "total_pnl_usd": 0.0,
            "edges": set(),
        })
        item["edges"].add(pick_text(row, ["edge_slot", "edge_id", "edge"], "UNKNOWN_EDGE"))
        return item

    for row in closed_rows:
        item = ensure(row)
        r = pick_numeric(row, ["net_r", "realized_r", "pnl_r", "closed_r", "position_net_r"], 0.0)
        pnl = pick_numeric(row, ["paper_pnl_usd", "realized_pnl_usd", "closed_pnl_usd", "position_pnl_usd"], 0.0)
        item["closed"] += 1
        item["realized_r"] += r
        item["realized_pnl_usd"] += pnl
        if r > 0:
            item["wins"] += 1
        elif r < 0:
            item["losses"] += 1
        else:
            item["flats"] += 1

    for row in open_rows:
        item = ensure(row)
        r = pick_numeric(row, ["unrealized_r", "open_r", "current_r", "floating_r"], 0.0)
        pnl = pick_numeric(row, ["paper_unrealized_pnl_usd", "unrealized_pnl_usd", "open_pnl_usd", "floating_pnl_usd"], 0.0)
        item["open"] += 1
        item["unrealized_r"] += r
        item["unrealized_pnl_usd"] += pnl

    result: List[Dict[str, Any]] = []
    for item in summary.values():
        closed = item["closed"] or 0
        item["win_rate_pct"] = round((item["wins"] / closed * 100.0), 2) if closed else 0.0
        item["total_r"] = item["realized_r"] + item["unrealized_r"]
        item["total_pnl_usd"] = item["realized_pnl_usd"] + item["unrealized_pnl_usd"]
        item["edges"] = ", ".join(sorted(item["edges"]))
        for key in ["realized_r", "unrealized_r", "total_r", "realized_pnl_usd", "unrealized_pnl_usd", "total_pnl_usd"]:
            item[key] = round(float(item[key]), 6)
        result.append(item)
    result.sort(key=lambda x: x["total_r"], reverse=True)
    return result


def compact_open_positions(rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    result = []
    for row in rows:
        result.append({
            "Position": pick_text(row, ["paper_position_id"], "UNKNOWN"),
            "Symbol": pick_text(row, ["symbol"], "UNKNOWN"),
            "Direction": pick_text(row, ["direction", "side"], "UNKNOWN"),
            "Edge": pick_text(row, ["edge_slot", "edge_id"], "UNKNOWN_EDGE"),
            "Mechanism": pick_text(row, ["mechanism"], "UNKNOWN"),
            "Entry": pick_text(row, ["entry_price"], ""),
            "Latest": pick_text(row, ["latest_price"], ""),
            "Unrealized R": round(pick_numeric(row, ["unrealized_r"], 0.0), 6),
            "Unrealized PnL": round(pick_numeric(row, ["paper_unrealized_pnl_usd", "unrealized_pnl_usd"], 0.0), 4),
            "Age": pick_text(row, ["age_cycles"], ""),
            "Updated": pick_text(row, ["last_update_at"], ""),
        })
    return result


def compact_closed_positions(rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    result = []
    for row in rows:
        result.append({
            "Position": pick_text(row, ["paper_position_id"], "UNKNOWN"),
            "Symbol": pick_text(row, ["symbol"], "UNKNOWN"),
            "Direction": pick_text(row, ["direction", "side"], "UNKNOWN"),
            "Edge": pick_text(row, ["edge_slot", "edge_id"], "UNKNOWN_EDGE"),
            "Mechanism": pick_text(row, ["mechanism"], "UNKNOWN"),
            "Entry": pick_text(row, ["entry_price"], ""),
            "Exit": pick_text(row, ["exit_price", "latest_price"], ""),
            "Realized R": round(pick_numeric(row, ["net_r", "realized_r"], 0.0), 6),
            "Realized PnL": round(pick_numeric(row, ["paper_pnl_usd", "realized_pnl_usd"], 0.0), 4),
            "Reason": pick_text(row, ["close_reason"], ""),
            "Closed UTC": pick_text(row, ["closed_utc"], ""),
        })
    return result

def collect_dashboard_payload(root: Path = ROOT_DEFAULT) -> Dict[str, Any]:
    root = root.resolve()
    r57_12_report = safe_read_json(root / R57_12_REPORT)
    r57_12_dashboard = safe_read_json(root / R57_12_DASHBOARD)
    r57_11_report = safe_read_json(root / R57_11_REPORT)
    r57_9_state = safe_read_json(root / R57_9_STATE)
    open_rows = safe_read_csv(root / R57_12_OPEN, limit=500)
    closed_rows = safe_read_csv(root / R57_12_CLOSED, limit=500)

    # If r57.12 has not created files yet, keep the r57.11 positions visible.
    if not open_rows:
        open_rows = safe_read_csv(root / (MEMORY_DIR / "r57_11_open_positions.csv"), limit=500)
    if not closed_rows:
        closed_rows = safe_read_csv(root / (MEMORY_DIR / "r57_11_closed_positions.csv"), limit=500)

    source = r57_12_report or r57_12_dashboard or r57_11_report or r57_9_state
    open_position_count = first_value(
        r57_12_report.get("open_position_count"),
        r57_12_dashboard.get("open_position_count"),
        len(open_rows) if open_rows else r57_11_report.get("open_position_count"),
        default=0,
    )
    closed_position_count = first_value(
        r57_12_report.get("closed_position_count"),
        r57_12_dashboard.get("closed_position_count"),
        len(closed_rows) if closed_rows else r57_11_report.get("closed_position_count"),
        default=0,
    )

    closed_total, wins, losses, flats, win_rate = compute_win_rate(closed_rows)
    open_total, open_positive, open_negative, open_flat, open_positive_share = compute_open_position_share(open_rows)
    realized_r_from_rows = sum(pick_numeric(r, ["net_r", "realized_r", "pnl_r", "closed_r", "position_net_r"], 0.0) for r in closed_rows)
    unrealized_r_from_rows = sum(pick_numeric(r, ["unrealized_r", "open_r", "current_r", "floating_r"], 0.0) for r in open_rows)

    # r57.12 dashboard PnL must be computed from the ledger rows without R-multiple conversion.
    # Correct formula requested by operator:
    #   Paper PnL = realized closed pnl + open unrealized pnl
    realized_closed_pnl_usd_from_rows = sum(
        pick_numeric(r, [
            "paper_pnl_usd", "realized_pnl_usd", "closed_pnl_usd",
            "position_pnl_usd", "paper_realized_pnl_usd"
        ], 0.0)
        for r in closed_rows
    )
    open_unrealized_pnl_usd_from_rows = sum(
        pick_numeric(r, [
            "paper_unrealized_pnl_usd", "unrealized_pnl_usd",
            "open_pnl_usd", "floating_pnl_usd", "paper_open_pnl_usd"
        ], 0.0)
        for r in open_rows
    )
    portfolio_paper_pnl_usd_formula_value = round(
        realized_closed_pnl_usd_from_rows + open_unrealized_pnl_usd_from_rows, 6
    )
    total_session_r_formula_value = round(realized_r_from_rows + unrealized_r_from_rows, 6)

    safe_flags = {key: bool(source.get(key, False)) for key in SAFETY_FLAGS}
    safety_passed = not any(safe_flags.values())
    status = {
        "dashboard_status": "R57_12_READ_ONLY_DASHBOARD_READY_WINRATE_CLARITY",
        "version": VERSION,
        "created_utc": utc_now(),
        "dashboard_read_only": True,
        "payload_writer_enabled": False,
        "market_data_fetch_enabled": False,
        "order_endpoint_used": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "runner_control_enabled": False,
        "root": str(root),
        "r57_12_report_exists": (root / R57_12_REPORT).exists(),
        "r57_12_dashboard_exists": (root / R57_12_DASHBOARD).exists(),
        "r57_11_report_exists": (root / R57_11_REPORT).exists(),
        "portfolio_edge_count": first_value(source.get("portfolio_edge_count"), r57_11_report.get("portfolio_edge_count"), r57_9_state.get("portfolio_edge_count"), default=3),
        "short_edge_count": first_value(source.get("short_edge_count"), r57_11_report.get("short_edge_count"), r57_9_state.get("short_edge_count"), default=2),
        "long_edge_count": first_value(source.get("long_edge_count"), r57_11_report.get("long_edge_count"), r57_9_state.get("long_edge_count"), default=1),
        "max_paper_capital_usd": first_value(source.get("max_paper_capital_usd"), r57_11_report.get("max_paper_capital_usd"), r57_9_state.get("max_paper_capital_usd"), default=10000.0),
        "max_paper_positions": first_value(source.get("max_paper_positions"), r57_11_report.get("max_paper_positions"), r57_9_state.get("max_paper_positions"), default=5),
        "market_source": first_value(source.get("market_source"), r57_11_report.get("market_source"), default="PENDING_R57_12_OR_LAST_R57_11"),
        "normalized_price_source_field": first_value(source.get("normalized_price_source_field"), r57_11_report.get("normalized_price_source_field"), default="lastPrice"),
        "price_integrity_passed": first_value(source.get("price_integrity_passed"), r57_11_report.get("price_integrity_passed"), default=None),
        "kill_switch_triggered": first_value(source.get("kill_switch_triggered"), r57_12_dashboard.get("kill_switch_triggered"), default=False),
        "open_position_count": open_position_count,
        "closed_position_count": closed_position_count,
        "closed_observation_count": closed_total,
        "wins": wins,
        "losses": losses,
        "flats": flats,
        "closed_win_rate_percent": round(win_rate, 2),
        "win_rate_percent": round(win_rate, 2),
        "win_rate_scope": "closed_positions_only",
        "open_position_positive_share_percent": round(open_positive_share, 2),
        "open_positive_count": open_positive,
        "open_negative_count": open_negative,
        "open_flat_count": open_flat,
        "open_position_share_scope": "open_positions_unrealized_only",
        "closed_realized_r": round(realized_r_from_rows, 6),
        "open_unrealized_r": round(unrealized_r_from_rows, 6),
        "total_session_r": total_session_r_formula_value,
        "total_unrealized_r": round(unrealized_r_from_rows, 6),
        "total_realized_r": round(realized_r_from_rows, 6),
        "realized_closed_pnl_usd": round(realized_closed_pnl_usd_from_rows, 6),
        "open_unrealized_pnl_usd": round(open_unrealized_pnl_usd_from_rows, 6),
        "portfolio_paper_pnl_usd": portfolio_paper_pnl_usd_formula_value,
        "total_session_pnl_usd": portfolio_paper_pnl_usd_formula_value,
        "open_unrealized_pnl_formula": "sum(open paper_unrealized_pnl_usd)",
        "total_session_pnl_formula": "realized_closed_pnl_usd + open_unrealized_pnl_usd",
        "total_session_r_formula": "closed_realized_r + open_unrealized_r",
        "portfolio_paper_pnl_formula": "realized_closed_pnl_usd + open_unrealized_pnl_usd",
        "portfolio_paper_pnl_formula_passed": True,
        "total_session_formula_passed": True,
        "last_observation_decision": first_value(r57_12_report.get("r57_12_decision"), r57_12_dashboard.get("r57_12_decision"), default="R57_12_NOT_RUN_YET_OR_PENDING"),
        "source_r57_11_passed": r57_11_report.get("r57_11_passed"),
        "source_r57_12_passed": r57_12_report.get("r57_12_passed"),
        "safe_flags": safe_flags,
        "safety_passed": safety_passed,
        "execution_locks": {
            "paper_order_request_created": False,
            "real_order_request_created": False,
            "live_trading": False,
            "dashboard_writes_payload": False,
            "market_data_fetch_enabled": False,
        },
        "open_positions_tail": open_rows[-20:],
        "closed_positions_tail": closed_rows[-20:],
        "net_r_curve": build_curve_points(closed_rows),
        "portfolio_edge_overview": summarize_portfolio_edges(open_rows, closed_rows),
        "portfolio_symbol_overview": summarize_portfolio_symbols(open_rows, closed_rows),
        "edge_breakdown": summarize_portfolio_edges(open_rows, closed_rows),
        "symbol_breakdown": summarize_portfolio_symbols(open_rows, closed_rows),
        "open_positions_compact": compact_open_positions(open_rows[-20:]),
        "closed_positions_compact": compact_closed_positions(closed_rows[-20:]),
    }
    return status


def esc(value: Any) -> str:
    return html.escape(str(value))


def fmt_num(value: Any, digits: int = 2) -> str:
    try:
        return f"{float(value):,.{digits}f}"
    except (TypeError, ValueError):
        return str(value)


def render_metric(title: str, value: Any, subtitle: str = "", tone: str = "neutral") -> str:
    return f"""
    <section class='metric-card {tone}'>
      <div class='metric-title'>{esc(title)}</div>
      <div class='metric-value'>{esc(value)}</div>
      <div class='metric-subtitle'>{esc(subtitle)}</div>
    </section>
    """


def render_badges(items: Dict[str, Any]) -> str:
    parts = []
    for key, value in items.items():
        good = (value is False) or (str(value).lower() in {"false", "0", "none"})
        parts.append(f"<span class='badge {'good' if good else 'bad'}'>{esc(key)}={esc(value)}</span>")
    return "".join(parts)


def render_table(rows: List[Dict[str, Any]], empty: str, preferred_columns: Optional[List[str]] = None) -> str:
    if not rows:
        return f"<div class='empty-state'>{html.escape(empty)}</div>"
    columns: List[str] = []
    if preferred_columns:
        for col in preferred_columns:
            if any(col in row for row in rows):
                columns.append(col)
    for row in rows:
        for key in row.keys():
            if key not in columns and len(columns) < 14:
                columns.append(key)
    head = "".join(f"<th>{html.escape(str(col))}</th>" for col in columns)
    body_rows = []
    for row in rows:
        cells = "".join(f"<td>{html.escape(str(row.get(col, '')))}</td>" for col in columns)
        body_rows.append(f"<tr>{cells}</tr>")
    return f"<div class='table-shell'><table><thead><tr>{head}</tr></thead><tbody>{''.join(body_rows)}</tbody></table></div>"


def render_breakdown(title: str, rows: List[Dict[str, Any]], name_label: str) -> str:
    if not rows:
        return f"<section class='panel'><h3>{esc(title)}</h3><div class='empty-state'>No closed positions yet.</div></section>"
    compact = []
    for row in rows[:10]:
        compact.append({
            name_label: row.get("name"),
            "Closed": row.get("closed"),
            "Wins": row.get("wins"),
            "Losses": row.get("losses"),
            "Flats": row.get("flats"),
            "Win %": row.get("win_rate_pct"),
            "Net R": row.get("net_r"),
        })
    return f"<section class='panel'><h3>{esc(title)}</h3>{render_table(compact, 'No rows')}</section>"




def render_edge_overview(rows: List[Dict[str, Any]]) -> str:
    if not rows:
        return "<section class='panel'><h3>Edge Portfolio Overview</h3><div class='empty-state'>No edge rows yet.</div></section>"
    compact = []
    for row in rows:
        compact.append({
            "EDGE": row.get("edge_slot"),
            "EDGE ID": row.get("edge_id"),
            "MECHANISM": row.get("mechanism"),
            "SYMBOLS": row.get("symbols"),
            "DIR": row.get("directions"),
            "OPEN": row.get("open"),
            "CLOSED": row.get("closed"),
            "W/L/F": f"{row.get('wins',0)}/{row.get('losses',0)}/{row.get('flats',0)}",
            "REALIZED R": row.get("realized_r"),
            "OPEN R": row.get("unrealized_r"),
            "TOTAL R": row.get("total_r"),
            "TOTAL PNL": row.get("total_pnl_usd"),
        })
    return f"<section class='panel'><h3>Edge Portfolio Overview</h3>{render_table(compact, 'No rows')}</section>"


def render_symbol_overview(rows: List[Dict[str, Any]]) -> str:
    if not rows:
        return "<section class='panel'><h3>Symbol Portfolio Overview</h3><div class='empty-state'>No symbol rows yet.</div></section>"
    compact = []
    for row in rows:
        compact.append({
            "SYMBOL": row.get("symbol"),
            "EDGES": row.get("edges"),
            "OPEN": row.get("open"),
            "CLOSED": row.get("closed"),
            "W/L/F": f"{row.get('wins',0)}/{row.get('losses',0)}/{row.get('flats',0)}",
            "REALIZED R": row.get("realized_r"),
            "OPEN R": row.get("unrealized_r"),
            "TOTAL R": row.get("total_r"),
            "TOTAL PNL": row.get("total_pnl_usd"),
        })
    return f"<section class='panel'><h3>Symbol Portfolio Overview</h3>{render_table(compact, 'No rows')}</section>"

def render_svg_curve(points: List[float]) -> str:
    width, height = 920, 170
    if len(points) < 2:
        points = [0.0, 0.0]
    mn, mx = min(points), max(points)
    pad = 14
    span = mx - mn if mx != mn else 1.0
    coords = []
    for idx, val in enumerate(points):
        x = pad + (width - pad * 2) * idx / max(1, len(points) - 1)
        y = height - pad - ((val - mn) / span) * (height - pad * 2)
        coords.append(f"{x:.1f},{y:.1f}")
    zero_y = height - pad - ((0.0 - mn) / span) * (height - pad * 2)
    zero_y = max(pad, min(height - pad, zero_y))
    return f"""
    <svg class='curve' viewBox='0 0 {width} {height}' preserveAspectRatio='none' aria-label='Recent Net-R Curve'>
      <defs>
        <linearGradient id='lineGrad' x1='0%' y1='0%' x2='100%' y2='0%'>
          <stop offset='0%' stop-color='#4cc9f0'/><stop offset='100%' stop-color='#00f5a0'/>
        </linearGradient>
        <linearGradient id='fillGrad' x1='0%' y1='0%' x2='0%' y2='100%'>
          <stop offset='0%' stop-color='#00f5a0' stop-opacity='0.22'/><stop offset='100%' stop-color='#00f5a0' stop-opacity='0'/>
        </linearGradient>
      </defs>
      <line x1='0' y1='{zero_y:.1f}' x2='{width}' y2='{zero_y:.1f}' class='zero-line'/>
      <polyline points='{" ".join(coords)}' class='curve-line'/>
    </svg>
    """


def render_html(payload: Dict[str, Any]) -> str:
    short_count = payload.get("short_edge_count", 2)
    long_count = payload.get("long_edge_count", 1)
    open_count = payload.get("open_position_count", 0)
    max_pos = payload.get("max_paper_positions", 5)
    closed_realized_r = fmt_num(payload.get("closed_realized_r", payload.get("total_realized_r", 0)), 4)
    open_unrealized_r = fmt_num(payload.get("open_unrealized_r", payload.get("total_unrealized_r", 0)), 4)
    total_session_r = fmt_num(payload.get("total_session_r", 0), 4)
    total_session_pnl = fmt_num(payload.get("total_session_pnl_usd", payload.get("portfolio_paper_pnl_usd", 0)), 2)
    open_unrealized_pnl = fmt_num(payload.get("open_unrealized_pnl_usd", 0), 2)
    closed_win_rate = fmt_num(payload.get("closed_win_rate_percent", payload.get("win_rate_percent", 0)), 2)
    open_positive_share = fmt_num(payload.get("open_position_positive_share_percent", 0), 2)
    safety_ok = bool(payload.get("safety_passed"))
    price_ok = bool(payload.get("price_integrity_passed"))
    kill_on = bool(payload.get("kill_switch_triggered"))
    return f"""<!doctype html>
<html lang='en'>
<head>
<meta charset='utf-8'>
<meta name='viewport' content='width=device-width, initial-scale=1'>
<meta http-equiv='refresh' content='10'>
<title>AlSultanBot r57.12 Read-Only Dashboard</title>
<style>
:root {{
  --bg0:#06111d; --bg1:#071827; --panel:#0d2132; --panel2:#0a1a2a; --line:#18344c;
  --text:#eaf6ff; --muted:#8ca7b8; --cyan:#2bd9ff; --green:#00f5a0; --red:#ff5f72; --amber:#f5c85b;
}}
* {{ box-sizing:border-box; }}
body {{ margin:0; font-family: Inter, Segoe UI, Arial, sans-serif; color:var(--text); background: radial-gradient(circle at 20% -10%, #12304a 0%, var(--bg0) 35%, #03080d 100%); }}
.header {{ position:sticky; top:0; z-index:5; display:flex; justify-content:space-between; align-items:center; padding:14px 24px; background:rgba(4,13,22,.92); border-bottom:1px solid var(--line); backdrop-filter:blur(10px); }}
.brand .title {{ font-size:18px; font-weight:800; letter-spacing:.2px; }}
.brand .sub {{ color:var(--muted); font-size:12px; margin-top:3px; }}
.actions button {{ background:#112b40; color:var(--text); border:1px solid #264a62; border-radius:8px; padding:8px 12px; cursor:pointer; margin-left:8px; }}
.actions button:hover {{ border-color:var(--cyan); }}
.container {{ padding:18px 24px 34px; max-width:1780px; margin:0 auto; }}
.metrics {{ display:grid; grid-template-columns:repeat(4,minmax(220px,1fr)); gap:12px; margin-bottom:16px; }}
.metric-card {{ min-height:96px; padding:16px; border:1px solid var(--line); border-radius:12px; background:linear-gradient(180deg, rgba(15,39,59,.94), rgba(7,22,35,.98)); box-shadow:0 12px 26px rgba(0,0,0,.22); }}
.metric-title {{ text-transform:uppercase; font-size:11px; letter-spacing:.7px; color:#9cb5c6; font-weight:700; }}
.metric-value {{ font-size:25px; line-height:1.1; margin-top:10px; font-weight:850; }}
.metric-subtitle {{ color:var(--muted); font-size:11px; margin-top:8px; min-height:14px; }}
.metric-card.good .metric-value, .good {{ color:var(--green); }}
.metric-card.bad .metric-value, .bad {{ color:var(--red); }}
.metric-card.warn .metric-value, .warn {{ color:var(--amber); }}
.panel-grid {{ display:grid; grid-template-columns:1.05fr .95fr; gap:12px; margin-top:12px; }}
.panel {{ border:1px solid var(--line); border-radius:12px; background:linear-gradient(180deg, rgba(10,29,45,.94), rgba(5,16,27,.98)); box-shadow:0 12px 26px rgba(0,0,0,.20); overflow:hidden; }}
.panel h2, .panel h3 {{ margin:0; padding:14px 16px; font-size:16px; border-bottom:1px solid var(--line); }}
.panel-body {{ padding:14px 16px; }}
.curve-wrap {{ padding:10px 14px 16px; }}
.curve {{ width:100%; height:190px; display:block; background:linear-gradient(180deg, rgba(16,50,75,.48), rgba(6,18,30,.1)); border-radius:9px; }}
.curve-line {{ fill:none; stroke:url(#lineGrad); stroke-width:3.1; stroke-linecap:round; stroke-linejoin:round; filter:drop-shadow(0 0 8px rgba(43,217,255,.28)); }}
.zero-line {{ stroke:#24445c; stroke-width:1; stroke-dasharray:6 6; }}
.table-shell {{ overflow:auto; }}
table {{ width:100%; border-collapse:collapse; min-width:920px; }}
th {{ background:#0b1b29; color:#a9c2d4; font-size:11px; text-transform:uppercase; letter-spacing:.55px; }}
td, th {{ padding:10px 11px; border-bottom:1px solid #142c40; text-align:left; white-space:nowrap; font-size:12px; }}
tr:hover td {{ background:#0e2638; }}
.empty-state {{ color:var(--muted); padding:18px; }}
.badge {{ display:inline-flex; align-items:center; margin:4px 6px 4px 0; padding:6px 9px; border-radius:999px; font-size:12px; border:1px solid #29495d; background:#0a1d2c; }}
.badge.good {{ color:var(--green); border-color:rgba(0,245,160,.34); }}
.badge.bad {{ color:var(--red); border-color:rgba(255,95,114,.38); }}
.status-json {{ max-height:280px; overflow:auto; color:#b9ccda; padding:14px 16px; font-size:12px; background:#06111b; }}
@media (max-width:1200px) {{ .metrics {{ grid-template-columns:repeat(2,minmax(220px,1fr)); }} .panel-grid {{ grid-template-columns:1fr; }} }}
</style>
<script>
let paused=false;
function hardRefresh(){{ window.location.reload(); }}
function togglePause(){{ paused=!paused; document.getElementById('pauseBtn').textContent = paused ? 'Resume Auto Refresh' : 'Pause Auto Refresh'; }}
setInterval(() => {{ if(!paused) window.location.reload(); }}, 10000);
</script>
</head>
<body>
<header class='header'>
  <div class='brand'>
    <div class='title'>AlSultanBot r57.12 — Read-Only Portfolio Dashboard</div>
    <div class='sub'>Integrated 2 SHORT + 1 LONG hedge · No Real Orders · No Live Trading · auto-refresh 10s · version {esc(payload.get('version'))}</div>
  </div>
  <div class='actions'><button onclick='hardRefresh()'>Refresh</button><button id='pauseBtn' onclick='togglePause()'>Pause Auto Refresh</button></div>
</header>
<main class='container'>
  <section class='metrics'>
    {render_metric('Capital', f"${fmt_num(payload.get('max_paper_capital_usd', 0), 2)}", f"Max positions {max_pos}", 'neutral')}
    {render_metric('Total Portfolio', f"Open {open_count} / {max_pos}", f"Closed {payload.get('closed_observation_count', payload.get('closed_position_count', 0))} · Edges {payload.get('portfolio_edge_count', 3)}", 'neutral')}
    {render_metric('Closed Win Rate', f"{closed_win_rate}%", f"closed only: W {payload.get('wins',0)} / L {payload.get('losses',0)} / F {payload.get('flats',0)}", 'neutral')}
    {render_metric('Open Positive Share', f"{open_positive_share}%", f"open only: +{payload.get('open_positive_count',0)} / -{payload.get('open_negative_count',0)} / ={payload.get('open_flat_count',0)}", 'good' if to_float(payload.get('open_position_positive_share_percent',0)) >= 50 else 'bad')}
    {render_metric('Total Session PnL', f"${total_session_pnl}", 'closed realized + open unrealized', 'good' if to_float(payload.get('total_session_pnl_usd',0)) >= 0 else 'bad')}
    {render_metric('Total Session R', total_session_r, f"Closed {closed_realized_r} + Open {open_unrealized_r}", 'good' if to_float(payload.get('total_session_r',0)) >= 0 else 'bad')}
    {render_metric('Open Unrealized PnL', f"${open_unrealized_pnl}", 'current open portfolio only', 'good' if to_float(payload.get('open_unrealized_pnl_usd',0)) >= 0 else 'bad')}
    {render_metric('Open Unrealized R', open_unrealized_r, 'current open portfolio only', 'good' if to_float(payload.get('open_unrealized_r',0)) >= 0 else 'bad')}
    {render_metric('Realized Closed PnL', f"${fmt_num(payload.get('realized_closed_pnl_usd', 0), 2)}", f"Realized R {closed_realized_r}", 'good' if to_float(payload.get('realized_closed_pnl_usd',0)) >= 0 else 'bad')}
    {render_metric('Portfolio Edges', f"{short_count} SHORT + {long_count} LONG", f"Active edge rows {len(payload.get('portfolio_edge_overview', []))}", 'neutral')}
    {render_metric('Open Positions', open_count, 'live paper observations only', 'neutral')}
    {render_metric('Closed Positions', payload.get('closed_observation_count', payload.get('closed_position_count', 0)), 'realized paper observations', 'neutral')}
    {render_metric('Market Source', payload.get('market_source'), 'pump/observation read only', 'neutral')}
    {render_metric('Price Integrity', str(payload.get('price_integrity_passed')), 'lastPrice → lastPrice', 'good' if price_ok else 'warn')}
    {render_metric('Kill Switch', str(payload.get('kill_switch_triggered')), 'monitor only', 'bad' if kill_on else 'good')}
    {render_metric('Safety Locks', 'PASS' if safety_ok else 'FAIL', 'no real orders / no live trading', 'good' if safety_ok else 'bad')}
  </section>

  <section class='panel' style='margin-top:12px;'>
    <h2>Open Positions — Live Paper Portfolio</h2>
    {render_table(payload.get('open_positions_compact', []), 'No open positions yet.')}
  </section>

  <section class='panel-grid'>
    {render_edge_overview(payload.get('portfolio_edge_overview', []))}
    {render_symbol_overview(payload.get('portfolio_symbol_overview', []))}
  </section>

  <section class='panel'>
    <h2>Recent Net-R Curve</h2>
    <div class='curve-wrap'>{render_svg_curve(payload.get('net_r_curve', []))}</div>
  </section>

  <section class='panel' style='margin-top:12px;'>
    <h2>Closed Positions — Realized Paper Results</h2>
    {render_table(payload.get('closed_positions_compact', []), 'No closed positions yet.')}
  </section>

  <section class='panel' style='margin-top:12px;'>
    <h2>Execution Locks</h2>
    <div class='panel-body'>{render_badges(payload.get('execution_locks', {}))}</div>
  </section>

  <section class='panel' style='margin-top:12px;'>
    <h2>Status</h2>
    <pre class='status-json'>{html.escape(json.dumps(payload, indent=2, ensure_ascii=False, default=str))}</pre>
  </section>
</main>
</body>
</html>"""


class Handler(BaseHTTPRequestHandler):
    root: Path = ROOT_DEFAULT

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        payload = collect_dashboard_payload(self.root)
        if self.path.startswith("/api/status"):
            self._send(200, "application/json; charset=utf-8", json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"))
            return
        self._send(200, "text/html; charset=utf-8", render_html(payload).encode("utf-8"))


def run_once(root: Path = ROOT_DEFAULT, output: Optional[Path] = None, progress: bool = False) -> Dict[str, Any]:
    payload = collect_dashboard_payload(root)
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    if progress:
        for key in [
            "dashboard_status", "version", "dashboard_read_only", "payload_writer_enabled",
            "market_data_fetch_enabled", "order_endpoint_used", "live_trading",
            "portfolio_edge_count", "short_edge_count", "long_edge_count",
            "max_paper_positions", "open_position_count", "closed_position_count",
            "closed_observation_count", "closed_win_rate_percent", "open_position_positive_share_percent", "total_session_r", "open_unrealized_r", "total_session_pnl_usd", "open_unrealized_pnl_usd",
            "safety_passed",
        ]:
            print(f"{key}={payload.get(key)}")
    return payload


def serve(root: Path, port: int, auto_open: bool) -> None:
    Handler.root = root.resolve()
    server = socketserver.TCPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}/"
    print("r57_12_dashboard_status=SERVING_WINRATE_CLARITY")
    print(f"version={VERSION}")
    print(f"dashboard_url={url}")
    print("dashboard_read_only=True")
    print("market_data_fetch_enabled=False")
    print("payload_writer_enabled=False")
    print("order_endpoint_used=False")
    print("live_trading=False")
    if auto_open:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description="r57.12 read-only dashboard complete portfolio view patch")
    parser.add_argument("--root", default=".")
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--port", type=int, default=8183)
    parser.add_argument("--auto-open", action="store_true")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--output", default=str(MEMORY_DIR / "r57_12_read_only_dashboard_snapshot.json"))
    args = parser.parse_args()
    root = Path(args.root)
    if args.serve:
        serve(root, args.port, args.auto_open)
        return
    run_once(root, Path(args.output), args.progress or args.once)


if __name__ == "__main__":
    main()
