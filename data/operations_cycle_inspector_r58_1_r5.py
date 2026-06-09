"""
AlSultanBot r58.1-r5 — Operations Cycle Inspector / Read-Only Runtime Forensics
Paper Only / Local Files Only / No Network / No Runner Logic Change / No Orders

Purpose:
- Inspect what the r58.1-r4 legacy observation runner did at any time while it is running or after it stops.
- Let the operator open a specific group of cycles, last N cycles, or a full run snapshot.
- Produce a detailed JSON/CSV/HTML report covering heartbeat, runtime state, open/closed observations,
  per-cycle PnL, edge breakdown, symbol breakdown, public fetch rows, and safety locks.
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import math
import shutil
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

VERSION = "0.45.7.58-r58.1-r5"
STEP_NAME = "Operations Cycle Inspector / Read-Only Runtime Forensics"

DEFAULT_SOURCE_DIR = Path("memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest")
DEFAULT_R4_OUTPUT_DIR = Path("memory/auto_edge_discovery_engine_r56/r58_1_r4_legacy_24h_paper_observation_runner")
DEFAULT_OUTPUT_DIR = Path("memory/auto_edge_discovery_engine_r56/r58_1_r5_operations_cycle_inspector")
DEFAULT_MAX_HEARTBEAT_AGE_SECONDS = 180

STATUS_FILES = ("latest_runtime_status.json", "latest_supervised_heartbeat.json", "dashboard_compatibility_status.json")
OPEN_FILES = ("latest_open_observations.csv", "latest_open_paper_positions.csv")
CLOSED_FILES = ("latest_closed_observations.csv", "latest_closed_paper_positions.csv")
PNL_FILES = ("latest_portfolio_pnl_timeseries.csv", "r58_1_r4_portfolio_pnl_timeseries.csv")
FETCH_FILES = ("latest_public_fetch_manifest.csv", "r58_1_r4_public_fetch_manifest.csv")
EDGE_FILES = ("latest_edge_breakdown.csv", "r58_1_r4_edge_breakdown.csv")
SYMBOL_FILES = ("latest_symbol_breakdown.csv", "r58_1_r4_symbol_breakdown.csv")

FORBIDDEN_TRUE_FLAGS = (
    "private_endpoint_used",
    "signed_request_used",
    "order_endpoint_used",
    "account_endpoint_used",
    "real_credentials_loaded",
    "api_key_used",
    "paper_order_request_created",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading",
)

ROW_ORDER_FLAGS = ("paper_order_request_created", "real_order_request_created", "real_order_submitted")


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def utc_now_iso() -> str:
    return utc_now().isoformat()


def parse_dt(value: object) -> Optional[datetime]:
    if not value:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def round6(value: float) -> float:
    return round(float(value), 6)


def as_float(value: object, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def as_int(value: object, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def as_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    text = str(value).strip().lower()
    return text in {"1", "true", "yes", "y", "on"}


def read_json(path: Path) -> Dict[str, object]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def write_json(path: Path, payload: Mapping[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(dict(payload), indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


def read_csv_rows(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    try:
        with path.open("r", newline="", encoding="utf-8") as fh:
            return list(csv.DictReader(fh))
    except Exception:
        return []


def write_csv_rows(path: Path, rows: Sequence[Mapping[str, object]], fieldnames: Optional[Sequence[str]] = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(fieldnames or union_fields(rows))
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def union_fields(rows: Sequence[Mapping[str, object]], preferred: Sequence[str] = ()) -> List[str]:
    fields: List[str] = []
    for field in preferred:
        if field not in fields:
            fields.append(field)
    for row in rows:
        for key in row.keys():
            if key not in fields:
                fields.append(key)
    return fields


def first_existing(base_dirs: Sequence[Path], names: Sequence[str]) -> Optional[Path]:
    for base in base_dirs:
        for name in names:
            candidate = base / name
            if candidate.exists():
                return candidate
    return None


def load_status(source_dir: Path, r4_output_dir: Path) -> Tuple[Dict[str, object], Dict[str, object], Dict[str, object]]:
    runtime = read_json(source_dir / "latest_runtime_status.json") or read_json(r4_output_dir / "r58_1_r4_runtime_status.json")
    heartbeat = read_json(source_dir / "latest_supervised_heartbeat.json")
    compatibility = read_json(source_dir / "dashboard_compatibility_status.json")
    return runtime, heartbeat, compatibility


def load_table(source_dir: Path, r4_output_dir: Path, names: Sequence[str]) -> Tuple[List[Dict[str, str]], Optional[Path]]:
    path = first_existing([source_dir, r4_output_dir], names)
    return (read_csv_rows(path), path) if path else ([], None)


def cycle_for_row(row: Mapping[str, object]) -> int:
    for key in ("cycle_id", "exit_cycle", "entry_cycle"):
        value = as_int(row.get(key), default=0)
        if value:
            return value
    return 0


def row_in_cycle_range(row: Mapping[str, object], from_cycle: Optional[int], to_cycle: Optional[int]) -> bool:
    if from_cycle is None and to_cycle is None:
        return True
    candidates = [as_int(row.get(k), default=0) for k in ("cycle_id", "entry_cycle", "exit_cycle")]
    candidates = [c for c in candidates if c > 0]
    if not candidates:
        return False
    for cycle in candidates:
        if from_cycle is not None and cycle < from_cycle:
            continue
        if to_cycle is not None and cycle > to_cycle:
            continue
        return True
    return False


def apply_cycle_filter(rows: Sequence[Mapping[str, object]], from_cycle: Optional[int], to_cycle: Optional[int]) -> List[Dict[str, object]]:
    return [dict(row) for row in rows if row_in_cycle_range(row, from_cycle, to_cycle)]


def infer_cycle_range(pnl_rows: Sequence[Mapping[str, object]], last_cycles: Optional[int], from_cycle: Optional[int], to_cycle: Optional[int]) -> Tuple[Optional[int], Optional[int]]:
    if last_cycles and last_cycles > 0:
        cycles = [as_int(row.get("cycle_id"), 0) for row in pnl_rows]
        cycles = [c for c in cycles if c > 0]
        if cycles:
            max_cycle = max(cycles)
            return max(1, max_cycle - last_cycles + 1), max_cycle
    return from_cycle, to_cycle


def compute_accounting_checks(pnl_rows: Sequence[Mapping[str, object]], runtime: Mapping[str, object]) -> Dict[str, object]:
    if not pnl_rows:
        return {
            "pnl_timeseries_available": False,
            "last_cycle_accounting_invariant_passed": False,
            "all_cycle_accounting_invariant_passed": False,
            "accounting_error_max_abs_usd": None,
        }
    errors: List[float] = []
    bad_cycles: List[int] = []
    for row in pnl_rows:
        open_pnl = as_float(row.get("open_paper_pnl_usd"))
        closed_pnl = as_float(row.get("closed_paper_pnl_usd"))
        total = as_float(row.get("total_public_price_pnl_usd"))
        error = round6((open_pnl + closed_pnl) - total)
        errors.append(abs(error))
        if abs(error) > 1e-5:
            bad_cycles.append(as_int(row.get("cycle_id"), 0))
    last = pnl_rows[-1]
    last_error = round6(as_float(last.get("open_paper_pnl_usd")) + as_float(last.get("closed_paper_pnl_usd")) - as_float(last.get("total_public_price_pnl_usd")))
    return {
        "pnl_timeseries_available": True,
        "last_cycle": as_int(last.get("cycle_id"), 0),
        "last_cycle_open_pnl_usd": round6(as_float(last.get("open_paper_pnl_usd"))),
        "last_cycle_closed_pnl_usd": round6(as_float(last.get("closed_paper_pnl_usd"))),
        "last_cycle_total_pnl_usd": round6(as_float(last.get("total_public_price_pnl_usd"))),
        "last_cycle_accounting_error_usd": last_error,
        "last_cycle_accounting_invariant_passed": abs(last_error) <= 1e-5,
        "all_cycle_accounting_invariant_passed": not bad_cycles,
        "accounting_error_max_abs_usd": round6(max(errors) if errors else 0.0),
        "bad_accounting_cycles": bad_cycles[:50],
        "runtime_accounting_invariant_passed": bool(runtime.get("accounting_invariant_passed", False)),
    }


def compute_trade_metrics(closed_rows: Sequence[Mapping[str, object]], pnl_rows: Sequence[Mapping[str, object]]) -> Dict[str, object]:
    wins = sum(1 for row in closed_rows if as_bool(row.get("win")) or as_float(row.get("closed_paper_pnl_usd")) > 0)
    losses = sum(1 for row in closed_rows if as_bool(row.get("loss")) or as_float(row.get("closed_paper_pnl_usd")) < 0)
    flats = max(0, len(closed_rows) - wins - losses)
    net_r = sum(as_float(row.get("net_r")) for row in closed_rows)
    paper_pnl = sum(as_float(row.get("closed_paper_pnl_usd")) for row in closed_rows)
    win_rate = round6((wins / len(closed_rows) * 100.0) if closed_rows else 0.0)
    avg_net_r = round6((net_r / len(closed_rows)) if closed_rows else 0.0)
    avg_pnl = round6((paper_pnl / len(closed_rows)) if closed_rows else 0.0)
    last_total = round6(as_float(pnl_rows[-1].get("total_public_price_pnl_usd"))) if pnl_rows else 0.0
    last_return = round6(as_float(pnl_rows[-1].get("return_on_allocated_percent"))) if pnl_rows else 0.0
    return {
        "closed_observation_count": len(closed_rows),
        "wins": wins,
        "losses": losses,
        "flats": flats,
        "win_rate_percent": win_rate,
        "net_r_total_from_closed_rows": round6(net_r),
        "avg_net_r_per_closed_observation": avg_net_r,
        "closed_paper_pnl_usd_from_closed_rows": round6(paper_pnl),
        "avg_closed_pnl_usd": avg_pnl,
        "last_timeseries_total_public_price_pnl_usd": last_total,
        "last_timeseries_return_on_allocated_percent": last_return,
    }


def aggregate_by(rows: Sequence[Mapping[str, object]], key: str) -> List[Dict[str, object]]:
    bucket: Dict[str, Dict[str, object]] = {}
    for row in rows:
        label = str(row.get(key, "UNKNOWN") or "UNKNOWN")
        rec = bucket.setdefault(label, {key: label, "Closed": 0, "Wins": 0, "Losses": 0, "Flats": 0, "Net R": 0.0, "Paper PnL": 0.0})
        rec["Closed"] = as_int(rec["Closed"]) + 1
        pnl = as_float(row.get("closed_paper_pnl_usd"))
        if as_bool(row.get("win")) or pnl > 0:
            rec["Wins"] = as_int(rec["Wins"]) + 1
        elif as_bool(row.get("loss")) or pnl < 0:
            rec["Losses"] = as_int(rec["Losses"]) + 1
        else:
            rec["Flats"] = as_int(rec["Flats"]) + 1
        rec["Net R"] = round6(as_float(rec["Net R"]) + as_float(row.get("net_r")))
        rec["Paper PnL"] = round6(as_float(rec["Paper PnL"]) + pnl)
    rows_out: List[Dict[str, object]] = []
    for rec in bucket.values():
        closed = as_int(rec["Closed"])
        rec["Win %"] = round6((as_int(rec["Wins"]) / closed * 100.0) if closed else 0.0)
        rows_out.append(rec)
    return sorted(rows_out, key=lambda r: as_float(r.get("Paper PnL")), reverse=True)


def build_cycle_summary(pnl_rows: Sequence[Mapping[str, object]], closed_rows: Sequence[Mapping[str, object]], fetch_rows: Sequence[Mapping[str, object]]) -> List[Dict[str, object]]:
    closed_by_cycle: Dict[int, List[Mapping[str, object]]] = {}
    for row in closed_rows:
        closed_by_cycle.setdefault(as_int(row.get("exit_cycle"), 0), []).append(row)
    fetch_by_cycle: Dict[int, List[Mapping[str, object]]] = {}
    for row in fetch_rows:
        fetch_by_cycle.setdefault(as_int(row.get("cycle_id"), 0), []).append(row)
    summary: List[Dict[str, object]] = []
    for row in pnl_rows:
        cycle = as_int(row.get("cycle_id"), 0)
        closed_here = closed_by_cycle.get(cycle, [])
        fetch_here = fetch_by_cycle.get(cycle, [])
        summary.append({
            "cycle_id": cycle,
            "timestamp_utc": row.get("timestamp_utc", ""),
            "open_observation_count": as_int(row.get("open_observation_count"), 0),
            "closed_observation_count_total": as_int(row.get("closed_observation_count"), 0),
            "closed_this_cycle": len(closed_here),
            "wins_this_cycle": sum(1 for r in closed_here if as_bool(r.get("win")) or as_float(r.get("closed_paper_pnl_usd")) > 0),
            "losses_this_cycle": sum(1 for r in closed_here if as_bool(r.get("loss")) or as_float(r.get("closed_paper_pnl_usd")) < 0),
            "net_r_this_cycle": round6(sum(as_float(r.get("net_r")) for r in closed_here)),
            "closed_pnl_this_cycle_usd": round6(sum(as_float(r.get("closed_paper_pnl_usd")) for r in closed_here)),
            "open_paper_pnl_usd": round6(as_float(row.get("open_paper_pnl_usd"))),
            "closed_paper_pnl_usd_total": round6(as_float(row.get("closed_paper_pnl_usd"))),
            "total_public_price_pnl_usd": round6(as_float(row.get("total_public_price_pnl_usd"))),
            "return_on_allocated_percent": round6(as_float(row.get("return_on_allocated_percent"))),
            "fetch_rows_this_cycle": len(fetch_here),
            "fetch_failures_this_cycle": sum(1 for r in fetch_here if str(r.get("status", "")).upper() not in {"OK", "OFFLINE_FIXTURE"}),
            "paper_order_request_created": as_bool(row.get("paper_order_request_created")),
            "real_order_request_created": as_bool(row.get("real_order_request_created")),
            "circuit_breaker_triggered": as_bool(row.get("circuit_breaker_triggered")),
        })
    return summary


def build_event_log(open_rows: Sequence[Mapping[str, object]], closed_rows: Sequence[Mapping[str, object]], cycle_rows: Sequence[Mapping[str, object]]) -> List[Dict[str, object]]:
    events: List[Dict[str, object]] = []
    for row in cycle_rows:
        events.append({
            "event_type": "CYCLE_STATUS",
            "cycle_id": row.get("cycle_id", 0),
            "timestamp_utc": row.get("timestamp_utc", ""),
            "observation_id": "",
            "edge_id": "",
            "symbol": "",
            "direction": "",
            "pnl_usd": row.get("total_public_price_pnl_usd", 0.0),
            "net_r": "",
            "details": f"open={row.get('open_observation_count')} closed_total={row.get('closed_observation_count_total')} closed_this_cycle={row.get('closed_this_cycle')}",
        })
    for row in open_rows:
        events.append({
            "event_type": "OPEN_OBSERVATION",
            "cycle_id": as_int(row.get("entry_cycle"), 0),
            "timestamp_utc": row.get("entry_timestamp_utc", ""),
            "observation_id": row.get("observation_id", row.get("paper_position_id", "")),
            "edge_id": row.get("edge_id", ""),
            "symbol": row.get("symbol", ""),
            "direction": row.get("direction", ""),
            "pnl_usd": "",
            "net_r": "",
            "details": f"entry_price={row.get('entry_price','')} budget={row.get('applied_budget_usd','')}",
        })
    for row in closed_rows:
        events.append({
            "event_type": "CLOSE_OBSERVATION",
            "cycle_id": as_int(row.get("exit_cycle"), 0),
            "timestamp_utc": row.get("exit_timestamp_utc", ""),
            "observation_id": row.get("observation_id", row.get("paper_position_id", "")),
            "edge_id": row.get("edge_id", ""),
            "symbol": row.get("symbol", ""),
            "direction": row.get("direction", ""),
            "pnl_usd": round6(as_float(row.get("closed_paper_pnl_usd"))),
            "net_r": round6(as_float(row.get("net_r"))),
            "details": f"entry={row.get('entry_price','')} exit={row.get('exit_price','')} reason={row.get('close_reason','')}",
        })
    return sorted(events, key=lambda r: (as_int(r.get("cycle_id"), 0), str(r.get("event_type", ""))))


def compute_lock_checks(runtime: Mapping[str, object], heartbeat: Mapping[str, object], rows: Sequence[Mapping[str, object]]) -> Dict[str, object]:
    flag_status = {flag: bool(runtime.get(flag, heartbeat.get(flag, False))) for flag in FORBIDDEN_TRUE_FLAGS}
    true_flags = [flag for flag, value in flag_status.items() if value]
    row_violations: List[Dict[str, object]] = []
    for idx, row in enumerate(rows, start=1):
        for flag in ROW_ORDER_FLAGS:
            if as_bool(row.get(flag)):
                row_violations.append({"row_number": idx, "observation_id": row.get("observation_id", ""), "flag": flag, "value": row.get(flag)})
    return {
        "forbidden_runtime_flags_true": true_flags,
        "row_order_flag_violation_count": len(row_violations),
        "row_order_flag_violations_sample": row_violations[:20],
        "locks_clean": not true_flags and not row_violations,
        "paper_only": bool(runtime.get("paper_only", heartbeat.get("paper_only", True))),
        "public_data_only": bool(runtime.get("public_data_only", heartbeat.get("public_data_only", True))),
        "live_public_market_data_used": bool(runtime.get("live_public_market_data_used", heartbeat.get("network_used", False))),
    }


def compute_heartbeat_checks(runtime: Mapping[str, object], heartbeat: Mapping[str, object], max_age_seconds: int) -> Dict[str, object]:
    hb_time = parse_dt(heartbeat.get("timestamp_utc") or runtime.get("last_heartbeat_utc"))
    now = utc_now()
    age = None if hb_time is None else (now - hb_time).total_seconds()
    active_state = str(heartbeat.get("heartbeat_state") or runtime.get("last_heartbeat_state") or "").upper() == "ACTIVE"
    running_status = "RUNNING" in str(runtime.get("r58_1_r4_runtime_status") or heartbeat.get("runner_status") or "").upper()
    fresh = age is not None and age <= max_age_seconds
    return {
        "heartbeat_available": bool(heartbeat),
        "heartbeat_state_active": active_state,
        "runner_status_running": running_status,
        "last_heartbeat_utc": heartbeat.get("timestamp_utc") or runtime.get("last_heartbeat_utc", ""),
        "heartbeat_age_seconds": None if age is None else round6(age),
        "heartbeat_fresh": fresh,
        "max_heartbeat_age_seconds": max_age_seconds,
        "heartbeat_count": as_int(runtime.get("heartbeat_count", heartbeat.get("cycle_id", 0))),
        "last_heartbeat_cycle": as_int(runtime.get("last_heartbeat_cycle", heartbeat.get("cycle_id", 0))),
    }


def render_html(summary: Mapping[str, object], cycle_rows: Sequence[Mapping[str, object]], events: Sequence[Mapping[str, object]], closed_rows: Sequence[Mapping[str, object]], edge_rows: Sequence[Mapping[str, object]], symbol_rows: Sequence[Mapping[str, object]]) -> str:
    def esc(v: object) -> str:
        return html.escape(str(v))
    def table(rows: Sequence[Mapping[str, object]], columns: Sequence[str], limit: int = 80) -> str:
        if not rows:
            return '<div class="empty">No rows in selected range.</div>'
        head = "".join(f"<th>{esc(c)}</th>" for c in columns)
        body = []
        for row in rows[:limit]:
            body.append("<tr>" + "".join(f"<td>{esc(row.get(c,''))}</td>" for c in columns) + "</tr>")
        return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>"
    cards = [
        ("Selected Cycle Range", f"{summary.get('selected_from_cycle')} → {summary.get('selected_to_cycle')}", f"cycles={summary.get('selected_cycle_row_count')}"),
        ("Closed Observations", summary.get("selected_metrics", {}).get("closed_observation_count", 0), f"win={summary.get('selected_metrics', {}).get('win_rate_percent', 0)}%"),
        ("Net R", summary.get("selected_metrics", {}).get("net_r_total_from_closed_rows", 0), "selected closed rows"),
        ("Paper PnL", f"${summary.get('selected_metrics', {}).get('closed_paper_pnl_usd_from_closed_rows', 0)}", f"last total=${summary.get('selected_metrics', {}).get('last_timeseries_total_public_price_pnl_usd', 0)}"),
        ("Heartbeat", "FRESH" if summary.get("heartbeat_checks", {}).get("heartbeat_fresh") else "STALE/UNKNOWN", f"cycle={summary.get('heartbeat_checks', {}).get('last_heartbeat_cycle')}"),
        ("Locks", "CLEAN" if summary.get("lock_checks", {}).get("locks_clean") else "CHECK", f"public={summary.get('lock_checks', {}).get('public_data_only')}"),
    ]
    card_html = "".join(f'<div class="card"><div class="label">{esc(a)}</div><div class="value">{esc(b)}</div><div class="sub">{esc(c)}</div></div>' for a,b,c in cards)
    return f"""<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="refresh" content="15"><title>r58.1-r5 Operations Inspector</title>
<style>
body{{margin:0;background:#06121c;color:#e8f6ff;font-family:Consolas,'Segoe UI',monospace}} .top{{padding:10px 18px;border-bottom:1px solid #123b53;color:#8fb4c8;font-size:12px}} .wrap{{padding:18px 24px}} h1{{margin:0 0 16px;font-size:22px}} h2{{font-size:15px;margin:18px 0 8px;color:#d9f5ff}} .cards{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}} .card,.panel{{background:#071d2b;border:1px solid #123b53;border-radius:9px;padding:12px}} .label{{font-size:12px;color:#cdefff;font-weight:700}} .value{{font-size:18px;color:#2df59e;font-weight:800;margin:5px 0}} .sub,.empty{{font-size:11px;color:#8fb4c8}} table{{width:100%;border-collapse:collapse;font-size:11px}} th,td{{border-bottom:1px solid #123044;padding:7px;text-align:left}} th{{background:#092235;color:#c7eaff}} .grid2{{display:grid;grid-template-columns:1fr 1fr;gap:10px}}
</style></head><body><div class="top">r58.1-r5 read-only inspector · local files only · no network · no runner changes</div><div class="wrap">
<h1>Operations Cycle Inspector</h1><div class="cards">{card_html}</div>
<h2>Selected Cycle Summary</h2><div class="panel">{table(cycle_rows, ['cycle_id','timestamp_utc','open_observation_count','closed_observation_count_total','closed_this_cycle','wins_this_cycle','losses_this_cycle','net_r_this_cycle','closed_pnl_this_cycle_usd','total_public_price_pnl_usd','return_on_allocated_percent','fetch_failures_this_cycle'])}</div>
<div class="grid2"><div class="panel"><h2>Edge Breakdown in Selected Range</h2>{table(edge_rows, union_fields(edge_rows, ['edge_id','Closed','Wins','Losses','Flats','Win %','Net R','Paper PnL']))}</div><div class="panel"><h2>Symbol Breakdown in Selected Range</h2>{table(symbol_rows, union_fields(symbol_rows, ['symbol','Closed','Wins','Losses','Flats','Win %','Net R','Paper PnL']))}</div></div>
<h2>Recent Events in Selected Range</h2><div class="panel">{table(list(reversed(events[-120:])), ['event_type','cycle_id','timestamp_utc','observation_id','edge_id','symbol','direction','pnl_usd','net_r','details'], 120)}</div>
<h2>Closed Observations in Selected Range</h2><div class="panel">{table(list(reversed(closed_rows[-120:])), union_fields(closed_rows, ['observation_id','edge_id','symbol','direction','entry_cycle','exit_cycle','closed_paper_pnl_usd','net_r','win','loss','close_reason']), 120)}</div>
<h2>Inspection Summary JSON</h2><div class="panel"><pre>{esc(json.dumps(summary, indent=2, sort_keys=True))}</pre></div>
</div></body></html>"""


@dataclass
class InspectorConfig:
    source_dir: Path
    r4_output_dir: Path
    output_dir: Path
    from_cycle: Optional[int]
    to_cycle: Optional[int]
    last_cycles: Optional[int]
    snapshot_label: Optional[str]
    max_heartbeat_age_seconds: int
    write_html: bool
    overwrite: bool
    progress: bool


def inspect_once(config: InspectorConfig) -> Dict[str, object]:
    runtime, heartbeat, compatibility = load_status(config.source_dir, config.r4_output_dir)
    open_rows, open_path = load_table(config.source_dir, config.r4_output_dir, OPEN_FILES)
    closed_rows, closed_path = load_table(config.source_dir, config.r4_output_dir, CLOSED_FILES)
    pnl_rows, pnl_path = load_table(config.source_dir, config.r4_output_dir, PNL_FILES)
    fetch_rows, fetch_path = load_table(config.source_dir, config.r4_output_dir, FETCH_FILES)
    edge_rows_current, edge_path = load_table(config.source_dir, config.r4_output_dir, EDGE_FILES)
    symbol_rows_current, symbol_path = load_table(config.source_dir, config.r4_output_dir, SYMBOL_FILES)

    from_cycle, to_cycle = infer_cycle_range(pnl_rows, config.last_cycles, config.from_cycle, config.to_cycle)
    selected_open = apply_cycle_filter(open_rows, from_cycle, to_cycle)
    selected_closed = apply_cycle_filter(closed_rows, from_cycle, to_cycle)
    selected_pnl = apply_cycle_filter(pnl_rows, from_cycle, to_cycle)
    selected_fetch = apply_cycle_filter(fetch_rows, from_cycle, to_cycle)

    cycle_rows = build_cycle_summary(selected_pnl, selected_closed, selected_fetch)
    event_rows = build_event_log(selected_open, selected_closed, cycle_rows)
    selected_edge_breakdown = aggregate_by(selected_closed, "edge_id")
    selected_symbol_breakdown = aggregate_by(selected_closed, "symbol")

    heartbeat_checks = compute_heartbeat_checks(runtime, heartbeat, config.max_heartbeat_age_seconds)
    accounting_checks = compute_accounting_checks(pnl_rows, runtime)
    selected_accounting_checks = compute_accounting_checks(selected_pnl, runtime)
    lock_checks = compute_lock_checks(runtime, heartbeat, list(open_rows) + list(closed_rows) + list(pnl_rows))
    selected_metrics = compute_trade_metrics(selected_closed, selected_pnl)
    all_metrics = compute_trade_metrics(closed_rows, pnl_rows)

    warnings: List[str] = []
    if not runtime:
        warnings.append("MISSING_RUNTIME_STATUS")
    if not heartbeat:
        warnings.append("MISSING_SUPERVISED_HEARTBEAT")
    if not pnl_rows:
        warnings.append("MISSING_PNL_TIMESERIES")
    if not closed_rows:
        warnings.append("NO_CLOSED_OBSERVATIONS_YET")
    if not heartbeat_checks.get("heartbeat_fresh"):
        warnings.append("HEARTBEAT_NOT_FRESH_OR_UNKNOWN")
    if not accounting_checks.get("all_cycle_accounting_invariant_passed"):
        warnings.append("ACCOUNTING_INVARIANT_FAILED")
    if not lock_checks.get("locks_clean"):
        warnings.append("EXECUTION_LOCK_VIOLATION")

    output_dir = config.output_dir
    if config.snapshot_label:
        safe_label = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in config.snapshot_label.strip())[:80] or "snapshot"
        output_dir = output_dir / "snapshots" / safe_label
    if output_dir.exists() and config.overwrite and output_dir == config.output_dir:
        # Do not delete historical snapshots; only replace latest report files.
        for name in [
            "r58_1_r5_operations_inspection_summary.json",
            "r58_1_r5_selected_cycle_summary.csv",
            "r58_1_r5_selected_events.csv",
            "r58_1_r5_selected_closed_observations.csv",
            "r58_1_r5_selected_open_observations.csv",
            "r58_1_r5_selected_fetch_manifest.csv",
            "r58_1_r5_selected_edge_breakdown.csv",
            "r58_1_r5_selected_symbol_breakdown.csv",
            "operations_inspection_dashboard.html",
        ]:
            target = output_dir / name
            if target.exists():
                target.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    summary: Dict[str, object] = {
        "r58_1_r5_status": "R58_1_R5_OPERATIONS_CYCLE_INSPECTION_COMPLETED",
        "r58_1_r5_decision": "READ_ONLY_OPERATIONAL_FORENSICS_READY" if not warnings or warnings == ["NO_CLOSED_OBSERVATIONS_YET"] else "READ_ONLY_OPERATIONAL_FORENSICS_COMPLETED_WITH_WARNINGS",
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_at_utc": utc_now_iso(),
        "source_dir": str(config.source_dir),
        "r4_output_dir": str(config.r4_output_dir),
        "output_dir": str(output_dir),
        "selected_from_cycle": from_cycle,
        "selected_to_cycle": to_cycle,
        "selected_cycle_row_count": len(selected_pnl),
        "selected_open_observation_count": len(selected_open),
        "selected_closed_observation_count": len(selected_closed),
        "all_open_observation_count": len(open_rows),
        "all_closed_observation_count": len(closed_rows),
        "loaded_files": {
            "runtime_status": str(config.source_dir / "latest_runtime_status.json"),
            "heartbeat": str(config.source_dir / "latest_supervised_heartbeat.json"),
            "open_rows": str(open_path) if open_path else None,
            "closed_rows": str(closed_path) if closed_path else None,
            "pnl_rows": str(pnl_path) if pnl_path else None,
            "fetch_rows": str(fetch_path) if fetch_path else None,
            "edge_rows_current": str(edge_path) if edge_path else None,
            "symbol_rows_current": str(symbol_path) if symbol_path else None,
        },
        "runtime_status_snapshot": runtime,
        "heartbeat_snapshot": heartbeat,
        "dashboard_compatibility_snapshot": compatibility,
        "heartbeat_checks": heartbeat_checks,
        "accounting_checks_all_rows": accounting_checks,
        "accounting_checks_selected_rows": selected_accounting_checks,
        "lock_checks": lock_checks,
        "selected_metrics": selected_metrics,
        "all_metrics": all_metrics,
        "warnings": warnings,
        "network_used_by_inspector": False,
        "runner_logic_changed": False,
        "paper_order_request_created_by_inspector": False,
        "real_order_request_created_by_inspector": False,
        "real_order_submitted_by_inspector": False,
        "live_trading_by_inspector": False,
        "r58_1_r5_passed": bool(lock_checks.get("locks_clean")) and bool(accounting_checks.get("all_cycle_accounting_invariant_passed", False)) and bool(runtime),
    }

    write_json(output_dir / "r58_1_r5_operations_inspection_summary.json", summary)
    write_csv_rows(output_dir / "r58_1_r5_selected_cycle_summary.csv", cycle_rows, [
        "cycle_id", "timestamp_utc", "open_observation_count", "closed_observation_count_total", "closed_this_cycle",
        "wins_this_cycle", "losses_this_cycle", "net_r_this_cycle", "closed_pnl_this_cycle_usd", "open_paper_pnl_usd",
        "closed_paper_pnl_usd_total", "total_public_price_pnl_usd", "return_on_allocated_percent", "fetch_rows_this_cycle",
        "fetch_failures_this_cycle", "paper_order_request_created", "real_order_request_created", "circuit_breaker_triggered",
    ])
    write_csv_rows(output_dir / "r58_1_r5_selected_events.csv", event_rows, ["event_type", "cycle_id", "timestamp_utc", "observation_id", "edge_id", "symbol", "direction", "pnl_usd", "net_r", "details"])
    write_csv_rows(output_dir / "r58_1_r5_selected_closed_observations.csv", selected_closed)
    write_csv_rows(output_dir / "r58_1_r5_selected_open_observations.csv", selected_open)
    write_csv_rows(output_dir / "r58_1_r5_selected_fetch_manifest.csv", selected_fetch)
    write_csv_rows(output_dir / "r58_1_r5_selected_edge_breakdown.csv", selected_edge_breakdown, ["edge_id", "Closed", "Wins", "Losses", "Flats", "Win %", "Net R", "Paper PnL"])
    write_csv_rows(output_dir / "r58_1_r5_selected_symbol_breakdown.csv", selected_symbol_breakdown, ["symbol", "Closed", "Wins", "Losses", "Flats", "Win %", "Net R", "Paper PnL"])

    if config.write_html:
        html_doc = render_html(summary, cycle_rows, event_rows, selected_closed, selected_edge_breakdown, selected_symbol_breakdown)
        (output_dir / "operations_inspection_dashboard.html").write_text(html_doc, encoding="utf-8")

    if config.progress:
        print(f"r58.1-r5 inspected cycles={from_cycle}->{to_cycle} selected_closed={len(selected_closed)} all_closed={len(closed_rows)} warnings={warnings}")
        print(f"output_dir={output_dir}")
        print(f"r58_1_r5_passed={summary['r58_1_r5_passed']}")
    return summary


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="r58.1-r5 read-only operations cycle inspector")
    parser.add_argument("--source-dir", type=Path, default=DEFAULT_SOURCE_DIR)
    parser.add_argument("--r4-output-dir", type=Path, default=DEFAULT_R4_OUTPUT_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--from-cycle", type=int, default=None)
    parser.add_argument("--to-cycle", type=int, default=None)
    parser.add_argument("--last-cycles", type=int, default=None)
    parser.add_argument("--snapshot-label", type=str, default=None)
    parser.add_argument("--max-heartbeat-age-seconds", type=int, default=DEFAULT_MAX_HEARTBEAT_AGE_SECONDS)
    parser.add_argument("--write-html", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--interval-seconds", type=float, default=30.0)
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> Dict[str, object]:
    args = parse_args(argv)
    config = InspectorConfig(
        source_dir=args.source_dir,
        r4_output_dir=args.r4_output_dir,
        output_dir=args.output_dir,
        from_cycle=args.from_cycle,
        to_cycle=args.to_cycle,
        last_cycles=args.last_cycles,
        snapshot_label=args.snapshot_label,
        max_heartbeat_age_seconds=args.max_heartbeat_age_seconds,
        write_html=args.write_html,
        overwrite=args.overwrite,
        progress=args.progress,
    )
    if args.watch:
        last_summary: Dict[str, object] = {}
        while True:
            last_summary = inspect_once(config)
            time.sleep(max(1.0, float(args.interval_seconds)))
        return last_summary
    return inspect_once(config)


if __name__ == "__main__":
    main()
