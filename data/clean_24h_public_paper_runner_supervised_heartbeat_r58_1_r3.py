"""
AlSultanBot r58.1-r3 — Clean 24H Public Paper Runner + Supervised Heartbeat Restoration
Paper Only / Binance Public Data Only / No Real Credentials / No Private Endpoints / No Orders

Purpose:
- Restore the old successful supervised 24h observation path while preserving r58.1-r2 clean accounting.
- Keep strategy/runtime behavior aligned with the clean 24h runner: fixed public-paper basket, no TTL5 approval path,
  no budget expansion, no private/signed/order endpoints, no real orders.
- Add supervised heartbeat files, runtime status, live dashboard mirror, and static dashboard snapshot updates every cycle.
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from data.clean_24h_public_paper_runner_restoration_r58_1_r2 import (
    DEFAULT_SYMBOLS,
    BINANCE_PUBLIC_TICKER_PRICE_ROUTE,
    FORBIDDEN_ROUTE_MARKERS,
    PaperPosition,
    PublicFetchRecord,
    assert_public_route_only,
    build_portfolio_row,
    detect_real_credentials_loaded,
    get_cycle_prices,
    open_new_position,
    parse_symbols,
    position_to_row,
    read_offline_price_book,
    round6,
    should_close_position,
    utc_now_iso,
    validate_accounting_row,
    write_csv,
)

VERSION = "0.45.7.58-r58.1-r3"
STEP_NAME = "Clean 24H Public Paper Runner + Supervised Heartbeat Restoration"
DEFAULT_OUTPUT_DIR = Path(
    "memory/auto_edge_discovery_engine_r56/r58_1_r3_clean_24h_public_paper_runner_supervised_heartbeat"
)
DEFAULT_LATEST_DASHBOARD_DIR = Path("memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest")
DEFAULT_LEGACY_DASHBOARD_DIR = Path("memory/auto_edge_discovery_engine_r56/r58_1_realtime_24h_public_paper_runner_ttl5")

MIN_APPROVAL_HOURS = 24.0
MIN_APPROVAL_CYCLES = 120
RUNNER_STATUS_RUNNING = "RUNNING_SUPERVISED_HEARTBEAT_ACTIVE"
RUNNER_STATUS_COMPLETED = "COMPLETED_SUPERVISED_HEARTBEAT_FINALIZED"
RUNNER_STATUS_INTERRUPTED = "INTERRUPTED_SUPERVISED_HEARTBEAT_LAST_STATE_WRITTEN"


@dataclass
class RuntimeConfigR3:
    operator_id: str
    allow_public_network: bool
    symbols: List[str]
    total_budget_usd: float
    max_positions: int
    hours: float
    cycles: int
    sleep_seconds: float
    output_dir: Path
    latest_dashboard_dir: Path
    legacy_dashboard_dir: Path
    progress: bool
    overwrite: bool
    close_at_end: bool
    enable_reentry: bool
    enable_controlled_exits: bool
    take_profit_pct: Optional[float]
    stop_loss_pct: Optional[float]
    max_position_age_cycles: int
    offline_prices_path: Optional[Path]
    write_dashboard_snapshot: bool
    mirror_to_legacy_dashboard: bool
    heartbeat_interval_cycles: int


def write_json(path: Path, payload: Dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


def read_csv_rows(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write_csv_rows(path: Path, rows: Sequence[Dict[str, object]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def union_fieldnames(rows: Sequence[Dict[str, object]], preferred: Sequence[str]) -> List[str]:
    fields: List[str] = []
    for name in preferred:
        if name not in fields:
            fields.append(name)
    for row in rows:
        for name in row.keys():
            if name not in fields:
                fields.append(name)
    return fields


def normalize_pnl_rows_for_dashboard(rows: Sequence[Dict[str, object]]) -> List[Dict[str, object]]:
    normalized: List[Dict[str, object]] = []
    for row in rows:
        out = dict(row)
        out.setdefault("cycle", row.get("cycle_id", ""))
        out.setdefault("total_pnl_usd", row.get("total_public_price_pnl_usd", ""))
        out.setdefault("portfolio_return_percent", row.get("return_on_allocated_percent", ""))
        normalized.append(out)
    return normalized


def normalize_position_rows_for_dashboard(rows: Sequence[Dict[str, object]]) -> List[Dict[str, object]]:
    normalized: List[Dict[str, object]] = []
    for row in rows:
        out = dict(row)
        out.setdefault("paper_order_request_created", False)
        out.setdefault("real_order_request_created", False)
        normalized.append(out)
    return normalized


def position_fields() -> List[str]:
    return [
        "paper_position_id",
        "symbol",
        "direction",
        "entry_cycle",
        "exit_cycle",
        "entry_price",
        "exit_price",
        "applied_budget_usd",
        "closed_paper_pnl_usd",
        "close_reason",
        "paper_order_request_created",
        "real_order_request_created",
    ]


def pnl_fields() -> List[str]:
    return [
        "cycle_id",
        "timestamp_utc",
        "monitoring_window_hours",
        "cycle_interval_seconds",
        "approval_eligible_runtime_hours",
        "approval_eligible_cycle_count",
        "open_position_count",
        "closed_position_count",
        "valid_pnl_position_count",
        "total_allocated_budget_usd",
        "open_paper_pnl_usd",
        "closed_paper_pnl_usd",
        "total_public_price_pnl_usd",
        "return_on_allocated_percent",
        "positive_position_count",
        "negative_position_count",
        "flat_position_count",
        "session_hwm_usd",
        "drawdown_from_hwm_usd",
        "circuit_breaker_triggered",
        "paper_order_request_created",
        "real_order_request_created",
    ]


def dashboard_pnl_fields() -> List[str]:
    return [
        "cycle_id",
        "cycle",
        "timestamp_utc",
        "monitoring_window_hours",
        "cycle_interval_seconds",
        "approval_eligible_runtime_hours",
        "approval_eligible_cycle_count",
        "open_position_count",
        "closed_position_count",
        "valid_pnl_position_count",
        "total_allocated_budget_usd",
        "open_paper_pnl_usd",
        "closed_paper_pnl_usd",
        "total_public_price_pnl_usd",
        "total_pnl_usd",
        "return_on_allocated_percent",
        "portfolio_return_percent",
        "positive_position_count",
        "negative_position_count",
        "flat_position_count",
        "session_hwm_usd",
        "drawdown_from_hwm_usd",
        "circuit_breaker_triggered",
        "paper_order_request_created",
        "real_order_request_created",
    ]


def fetch_fields() -> List[str]:
    return ["cycle_id", "symbol", "route", "status", "price", "error"]


def heartbeat_fields() -> List[str]:
    return [
        "heartbeat_id",
        "cycle_id",
        "timestamp_utc",
        "runner_status",
        "heartbeat_state",
        "operator_id",
        "configured_cycles",
        "configured_hours",
        "sleep_seconds",
        "open_position_count",
        "closed_position_count",
        "total_public_price_pnl_usd",
        "return_on_allocated_percent",
        "accounting_invariant_passed",
        "public_data_only",
        "paper_only",
        "network_used",
        "private_endpoint_used",
        "signed_request_used",
        "order_endpoint_used",
        "real_order_submitted",
        "live_trading",
    ]


def positions_to_rows(positions: Sequence[PaperPosition], open_only: Optional[bool] = None) -> List[Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    for pos in positions:
        if open_only is True and not pos.open:
            continue
        if open_only is False and pos.open:
            continue
        rows.append(position_to_row(pos))
    return rows


def build_heartbeat_row(
    config: RuntimeConfigR3,
    cycle_id: int,
    runner_status: str,
    pnl_row: Dict[str, object],
    network_used: bool,
    accounting_passed: bool,
) -> Dict[str, object]:
    return {
        "heartbeat_id": f"R58_1_R3_HEARTBEAT_C{cycle_id:05d}",
        "cycle_id": cycle_id,
        "timestamp_utc": utc_now_iso(),
        "runner_status": runner_status,
        "heartbeat_state": "ACTIVE" if runner_status == RUNNER_STATUS_RUNNING else "FINAL",
        "operator_id": config.operator_id,
        "configured_cycles": config.cycles,
        "configured_hours": config.hours,
        "sleep_seconds": config.sleep_seconds,
        "open_position_count": int(pnl_row.get("open_position_count", 0)),
        "closed_position_count": int(pnl_row.get("closed_position_count", 0)),
        "total_public_price_pnl_usd": pnl_row.get("total_public_price_pnl_usd", 0.0),
        "return_on_allocated_percent": pnl_row.get("return_on_allocated_percent", 0.0),
        "accounting_invariant_passed": accounting_passed,
        "public_data_only": True,
        "paper_only": True,
        "network_used": network_used,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "real_order_submitted": False,
        "live_trading": False,
    }


def build_runtime_status(
    config: RuntimeConfigR3,
    cycle_id: int,
    runner_status: str,
    heartbeat_row: Dict[str, object],
    pnl_row: Dict[str, object],
    heartbeat_count: int,
    network_used: bool,
    interrupted: bool = False,
) -> Dict[str, object]:
    return {
        "r58_1_r3_runtime_status": runner_status,
        "version": VERSION,
        "step_name": STEP_NAME,
        "operator_id": config.operator_id,
        "supervised_heartbeat_active": runner_status == RUNNER_STATUS_RUNNING,
        "last_heartbeat_state": heartbeat_row.get("heartbeat_state"),
        "last_heartbeat_cycle": cycle_id,
        "last_heartbeat_utc": heartbeat_row.get("timestamp_utc"),
        "heartbeat_count": heartbeat_count,
        "configured_cycles": config.cycles,
        "configured_hours": config.hours,
        "sleep_seconds": config.sleep_seconds,
        "runtime_interrupted": interrupted,
        "open_position_count": pnl_row.get("open_position_count", 0),
        "closed_position_count": pnl_row.get("closed_position_count", 0),
        "total_public_price_pnl_usd": pnl_row.get("total_public_price_pnl_usd", 0.0),
        "return_on_allocated_percent": pnl_row.get("return_on_allocated_percent", 0.0),
        "paper_only": True,
        "public_data_only": True,
        "live_public_market_data_used": network_used,
        "real_credentials_loaded": detect_real_credentials_loaded(),
        "api_key_required": False,
        "api_key_used": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "account_endpoint_used": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "budget_expansion_allowed_now": False,
        "created_at_utc": utc_now_iso(),
    }


def build_dashboard_status(
    config: RuntimeConfigR3,
    runner_status: str,
    latest_report: Dict[str, object],
    open_rows: Sequence[Dict[str, object]],
    closed_rows: Sequence[Dict[str, object]],
    pnl_rows: Sequence[Dict[str, object]],
    heartbeat_row: Dict[str, object],
    network_used: bool,
) -> Dict[str, object]:
    final_row = pnl_rows[-1] if pnl_rows else {}
    return {
        "r58_1_r3_dashboard_status": "R58_1_R3_DASHBOARD_LIVE_MIRROR_UPDATED",
        "version": VERSION,
        "step_name": STEP_NAME,
        "runner_status": runner_status,
        "source_dir": str(config.output_dir),
        "latest_dir": str(config.latest_dashboard_dir),
        "legacy_dir": str(config.legacy_dashboard_dir),
        "supervised_heartbeat_active": runner_status == RUNNER_STATUS_RUNNING,
        "last_heartbeat_utc": heartbeat_row.get("timestamp_utc", ""),
        "last_heartbeat_cycle": heartbeat_row.get("cycle_id", 0),
        "open_position_count_for_dashboard": len(open_rows),
        "closed_position_count_for_dashboard": len(closed_rows),
        "pnl_row_count_for_dashboard": len(pnl_rows),
        "dashboard_total_public_price_pnl_usd": final_row.get("total_public_price_pnl_usd", 0.0),
        "dashboard_return_on_allocated_percent": final_row.get("return_on_allocated_percent", 0.0),
        "dashboard_accounting_invariant_passed": latest_report.get("accounting_invariant_passed", True),
        "source_r58_1_r3_passed": latest_report.get("r58_1_r3_passed", False),
        "source_approval_ready": latest_report.get("approval_ready", False),
        "paper_only": True,
        "public_data_only": True,
        "live_public_market_data_used": network_used,
        "no_strategy_logic_change_from_r58_1_r2": True,
        "network_used_by_dashboard_mirror": False,
        "api_key_required": False,
        "api_key_used": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "blocker_summary": latest_report.get("blocker_summary", []),
        "created_at_utc": utc_now_iso(),
    }


def render_dashboard_snapshot(
    status: Dict[str, object],
    open_rows: Sequence[Dict[str, object]],
    closed_rows: Sequence[Dict[str, object]],
    pnl_rows: Sequence[Dict[str, object]],
    heartbeat_rows: Sequence[Dict[str, object]],
) -> str:
    def esc(value: object) -> str:
        return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    final = pnl_rows[-1] if pnl_rows else {}
    last_hb = heartbeat_rows[-1] if heartbeat_rows else {}
    cards = [
        ("Runner Status", status.get("runner_status", "")),
        ("Heartbeat", "ACTIVE" if status.get("supervised_heartbeat_active") else "FINAL"),
        ("Last HB Cycle", last_hb.get("cycle_id", 0)),
        ("Total PnL USD", final.get("total_public_price_pnl_usd", 0)),
        ("Return %", final.get("return_on_allocated_percent", 0)),
        ("Open", len(open_rows)),
        ("Closed", len(closed_rows)),
        ("Accounting", status.get("dashboard_accounting_invariant_passed", False)),
    ]
    html = [
        "<!doctype html><html><head><meta charset='utf-8'>",
        "<meta http-equiv='refresh' content='30'>",
        "<title>AlSultanBot r58.1-r3 Supervised Public-Paper Dashboard</title>",
        "<style>body{font-family:Arial,sans-serif;margin:24px;background:#111;color:#eee}.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.card{background:#1f1f1f;padding:16px;border-radius:10px;border:1px solid #333}table{border-collapse:collapse;width:100%;margin-top:12px}th,td{border:1px solid #333;padding:6px;text-align:left;font-size:12px}th{background:#222}.ok{color:#8ef58e}.bad{color:#ff9a9a}</style>",
        "</head><body>",
        "<h1>AlSultanBot r58.1-r3 Supervised Public-Paper Dashboard</h1>",
        "<div class='grid'>",
    ]
    for label, value in cards:
        html.append(f"<div class='card'><b>{esc(label)}</b><br><span>{esc(value)}</span></div>")
    html.append("</div>")
    html.append("<h2>Status</h2><table><tbody>")
    for key in [
        "runner_status",
        "last_heartbeat_utc",
        "last_heartbeat_cycle",
        "paper_only",
        "public_data_only",
        "live_public_market_data_used",
        "private_endpoint_used",
        "signed_request_used",
        "order_endpoint_used",
        "real_order_submitted",
        "live_trading",
        "blocker_summary",
    ]:
        html.append(f"<tr><th>{esc(key)}</th><td>{esc(status.get(key, ''))}</td></tr>")
    html.append("</tbody></table>")

    def add_table(title: str, rows: Sequence[Dict[str, object]], limit: int = 20) -> None:
        html.append(f"<h2>{esc(title)}</h2>")
        if not rows:
            html.append("<p>No rows.</p>")
            return
        headers = list(rows[0].keys())
        html.append("<table><thead><tr>" + "".join(f"<th>{esc(h)}</th>" for h in headers) + "</tr></thead><tbody>")
        for row in rows[-limit:]:
            html.append("<tr>" + "".join(f"<td>{esc(row.get(h, ''))}</td>" for h in headers) + "</tr>")
        html.append("</tbody></table>")

    add_table("Latest PnL Rows", pnl_rows, 30)
    add_table("Heartbeat History", heartbeat_rows, 30)
    add_table("Open Positions", open_rows, 20)
    add_table("Closed Positions", closed_rows, 20)
    html.append("</body></html>")
    return "\n".join(html)


def write_runtime_contract(config: RuntimeConfigR3) -> None:
    contract = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "paper_only": True,
        "public_data_only": True,
        "supervised_heartbeat_required": True,
        "supervised_heartbeat_active_during_runtime": True,
        "allowed_public_routes": [BINANCE_PUBLIC_TICKER_PRICE_ROUTE],
        "forbidden_private_order_routes": list(FORBIDDEN_ROUTE_MARKERS),
        "no_real_credentials_required": True,
        "no_private_endpoints": True,
        "no_signed_requests": True,
        "no_real_orders": True,
        "no_budget_expansion": True,
        "ttl5_smoke_runner_approval_disallowed": True,
        "strategy_logic_change_from_r58_1_r2": False,
        "dashboard_live_mirror_enabled": True,
        "accounting_invariant": "total_public_price_pnl_usd == open_paper_pnl_usd + closed_paper_pnl_usd; open_paper_pnl_usd == 0 when open_position_count == 0",
        "output_dir": str(config.output_dir),
        "latest_dashboard_dir": str(config.latest_dashboard_dir),
        "legacy_dashboard_dir": str(config.legacy_dashboard_dir),
        "created_at_utc": utc_now_iso(),
    }
    write_json(config.output_dir / "r58_1_r3_runtime_contract.json", contract)


def write_live_artifacts(
    config: RuntimeConfigR3,
    positions: Sequence[PaperPosition],
    pnl_rows: Sequence[Dict[str, object]],
    fetch_records: Sequence[PublicFetchRecord],
    heartbeat_rows: Sequence[Dict[str, object]],
    runtime_status: Dict[str, object],
    dashboard_status: Dict[str, object],
) -> None:
    config.output_dir.mkdir(parents=True, exist_ok=True)
    open_rows = positions_to_rows(positions, open_only=True)
    closed_rows = positions_to_rows(positions, open_only=False)
    fetch_rows = [record.__dict__ for record in fetch_records]

    write_csv(config.output_dir / "r58_1_r3_open_paper_positions.csv", open_rows, position_fields())
    write_csv(config.output_dir / "r58_1_r3_closed_paper_positions.csv", closed_rows, position_fields())
    write_csv(config.output_dir / "r58_1_r3_portfolio_pnl_timeseries.csv", pnl_rows, pnl_fields())
    write_csv(config.output_dir / "r58_1_r3_public_fetch_manifest.csv", fetch_rows, fetch_fields())
    write_csv(config.output_dir / "r58_1_r3_heartbeat_history.csv", heartbeat_rows, heartbeat_fields())
    write_json(config.output_dir / "r58_1_r3_supervised_heartbeat.json", heartbeat_rows[-1] if heartbeat_rows else {})
    write_json(config.output_dir / "r58_1_r3_runtime_status.json", runtime_status)
    write_runtime_contract(config)

    latest_open = normalize_position_rows_for_dashboard(open_rows)
    latest_closed = normalize_position_rows_for_dashboard(closed_rows)
    latest_pnl = normalize_pnl_rows_for_dashboard(pnl_rows)
    latest_hb = [dict(row) for row in heartbeat_rows]

    config.latest_dashboard_dir.mkdir(parents=True, exist_ok=True)
    write_csv_rows(config.latest_dashboard_dir / "latest_open_paper_positions.csv", latest_open, union_fieldnames(latest_open, position_fields()))
    write_csv_rows(config.latest_dashboard_dir / "latest_closed_paper_positions.csv", latest_closed, union_fieldnames(latest_closed, position_fields()))
    write_csv_rows(config.latest_dashboard_dir / "latest_portfolio_pnl_timeseries.csv", latest_pnl, union_fieldnames(latest_pnl, dashboard_pnl_fields()))
    write_csv_rows(config.latest_dashboard_dir / "latest_public_fetch_manifest.csv", fetch_rows, fetch_fields())
    write_csv_rows(config.latest_dashboard_dir / "latest_heartbeat_history.csv", latest_hb, heartbeat_fields())
    write_json(config.latest_dashboard_dir / "latest_supervised_heartbeat.json", heartbeat_rows[-1] if heartbeat_rows else {})
    write_json(config.latest_dashboard_dir / "latest_runtime_status.json", runtime_status)
    write_json(config.latest_dashboard_dir / "dashboard_compatibility_status.json", dashboard_status)

    if config.write_dashboard_snapshot:
        html = render_dashboard_snapshot(dashboard_status, latest_open, latest_closed, latest_pnl, latest_hb)
        (config.latest_dashboard_dir / "dashboard_snapshot.html").write_text(html, encoding="utf-8")
        (config.output_dir / "dashboard_snapshot.html").write_text(html, encoding="utf-8")

    if config.mirror_to_legacy_dashboard:
        config.legacy_dashboard_dir.mkdir(parents=True, exist_ok=True)
        write_csv_rows(config.legacy_dashboard_dir / "r58_1_open_paper_positions.csv", latest_open, union_fieldnames(latest_open, position_fields()))
        write_csv_rows(config.legacy_dashboard_dir / "r58_1_closed_paper_positions.csv", latest_closed, union_fieldnames(latest_closed, position_fields()))
        write_csv_rows(config.legacy_dashboard_dir / "r58_1_portfolio_pnl_timeseries.csv", latest_pnl, union_fieldnames(latest_pnl, dashboard_pnl_fields()))
        write_csv_rows(config.legacy_dashboard_dir / "r58_1_public_fetch_manifest.csv", fetch_rows, fetch_fields())
        write_csv_rows(config.legacy_dashboard_dir / "r58_1_heartbeat_history.csv", latest_hb, heartbeat_fields())
        write_json(config.legacy_dashboard_dir / "r58_1_supervised_heartbeat.json", heartbeat_rows[-1] if heartbeat_rows else {})
        write_json(config.legacy_dashboard_dir / "r58_1_runtime_status.json", runtime_status)
        write_json(config.legacy_dashboard_dir / "dashboard_compatibility_status.json", dashboard_status)
        if config.write_dashboard_snapshot:
            shutil.copy2(config.latest_dashboard_dir / "dashboard_snapshot.html", config.legacy_dashboard_dir / "dashboard_snapshot.html")


def build_final_report(
    config: RuntimeConfigR3,
    positions: Sequence[PaperPosition],
    pnl_rows: Sequence[Dict[str, object]],
    fetch_records: Sequence[PublicFetchRecord],
    heartbeat_rows: Sequence[Dict[str, object]],
    network_used: bool,
    interrupted: bool,
) -> Dict[str, object]:
    final_row = pnl_rows[-1] if pnl_rows else {}
    public_failures = [record for record in fetch_records if record.status != "OK"]
    short_run = config.hours < MIN_APPROVAL_HOURS or config.cycles < MIN_APPROVAL_CYCLES
    accounting_passed = True
    accounting_failures: List[str] = []
    for row in pnl_rows:
        try:
            validate_accounting_row(row)
        except AssertionError as exc:
            accounting_passed = False
            accounting_failures.append(f"cycle={row.get('cycle_id')}: {exc}")

    heartbeat_complete = bool(heartbeat_rows and len(heartbeat_rows) == len(pnl_rows))
    r58_1_r3_passed = bool(accounting_passed and heartbeat_complete and not detect_real_credentials_loaded())
    approval_ready = bool(r58_1_r3_passed and not short_run and not public_failures and network_used and not interrupted)

    if approval_ready:
        decision = "R58_1_R3_24H_PUBLIC_PAPER_SUPERVISED_HEARTBEAT_COMPLETED_READY_FOR_REVIEW_NO_REAL_ORDERS"
        next_step_allowed = "R58_2_24H_PUBLIC_PAPER_RESULT_REVIEW_NO_BUDGET_EXPANSION"
    elif interrupted:
        decision = "R58_1_R3_SUPERVISED_RUN_INTERRUPTED_HELD_NO_APPROVAL"
        next_step_allowed = "RERUN_CLEAN_24H_PUBLIC_PAPER_SUPERVISED_HEARTBEAT"
    elif short_run:
        decision = "R58_1_R3_COMPLETED_DIAGNOSTIC_ONLY_HELD_NOT_24H_EVIDENCE"
        next_step_allowed = "RUN_FULL_24H_PUBLIC_PAPER_SUPERVISED_HEARTBEAT"
    elif public_failures:
        decision = "R58_1_R3_COMPLETED_HELD_PUBLIC_FETCH_FAILURES"
        next_step_allowed = "REPAIR_PUBLIC_FETCH_STABILITY_THEN_RERUN"
    else:
        decision = "R58_1_R3_COMPLETED_HELD_REVIEW_REQUIRED"
        next_step_allowed = "REVIEW_OUTPUTS_BEFORE_NEXT_STEP"

    blocker_summary: List[str] = []
    if interrupted:
        blocker_summary.append("RUNTIME_INTERRUPTED")
    if short_run:
        blocker_summary.append("SHORT_RUN_DIAGNOSTIC_ONLY_NOT_24H_EVIDENCE")
    if public_failures:
        blocker_summary.append("PUBLIC_FETCH_FAILURES")
    if detect_real_credentials_loaded():
        blocker_summary.append("REAL_CREDENTIALS_LOADED")
    if not accounting_passed:
        blocker_summary.append("ACCOUNTING_INVARIANT_FAILED")
    if not heartbeat_complete:
        blocker_summary.append("SUPERVISED_HEARTBEAT_INCOMPLETE")

    return {
        "r58_1_r3_status": "R58_1_R3_CLEAN_24H_PUBLIC_PAPER_RUNNER_SUPERVISED_HEARTBEAT_COMPLETED",
        "r58_1_r3_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "operator_id": config.operator_id,
        "symbols": config.symbols,
        "configured_hours": config.hours,
        "configured_cycles": config.cycles,
        "cycle_interval_seconds": config.sleep_seconds,
        "approval_eligible_runtime_hours": config.hours >= MIN_APPROVAL_HOURS,
        "approval_eligible_cycle_count": config.cycles >= MIN_APPROVAL_CYCLES,
        "short_run_diagnostic_only": short_run,
        "runtime_interrupted": interrupted,
        "paper_only": True,
        "public_data_only": True,
        "live_public_market_data_used": network_used,
        "offline_fixture_used": bool(config.offline_prices_path),
        "provider": "binance" if network_used else "offline_fixture",
        "public_route_count": len({record.route for record in fetch_records if record.route != "OFFLINE_FIXTURE"}),
        "successful_public_response_count": sum(1 for record in fetch_records if record.status == "OK"),
        "fetch_failure_count": len(public_failures),
        "supervised_heartbeat_active": False,
        "supervised_heartbeat_restored": True,
        "heartbeat_count": len(heartbeat_rows),
        "last_heartbeat_utc": heartbeat_rows[-1].get("timestamp_utc", "") if heartbeat_rows else "",
        "heartbeat_complete": heartbeat_complete,
        "dashboard_live_mirror_enabled": True,
        "dashboard_snapshot_created": config.write_dashboard_snapshot,
        "legacy_dashboard_mirror_enabled": config.mirror_to_legacy_dashboard,
        "real_credentials_loaded": detect_real_credentials_loaded(),
        "api_key_required": False,
        "api_key_used": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "account_endpoint_used": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "budget_expansion_allowed_now": False,
        "runtime_change_allowed": False,
        "strategy_logic_change_from_r58_1_r2": False,
        "ttl5_smoke_runner_used": False,
        "invalid_r58_1_ttl5_result_approved": False,
        "max_positions": config.max_positions,
        "total_budget_usd": config.total_budget_usd,
        "open_event_count": len(positions),
        "close_event_count": sum(1 for pos in positions if not pos.open),
        "reentry_event_count": sum(1 for pos in positions if pos.entry_cycle > 1),
        "open_paper_position_count": int(final_row.get("open_position_count", 0)) if final_row else 0,
        "closed_paper_position_count": int(final_row.get("closed_position_count", 0)) if final_row else 0,
        "total_allocated_budget_usd": final_row.get("total_allocated_budget_usd", 0.0) if final_row else 0.0,
        "open_paper_pnl_usd": final_row.get("open_paper_pnl_usd", 0.0) if final_row else 0.0,
        "closed_paper_pnl_usd": final_row.get("closed_paper_pnl_usd", 0.0) if final_row else 0.0,
        "total_public_price_pnl_usd": final_row.get("total_public_price_pnl_usd", 0.0) if final_row else 0.0,
        "return_on_allocated_percent": final_row.get("return_on_allocated_percent", 0.0) if final_row else 0.0,
        "session_hwm_usd": final_row.get("session_hwm_usd", 0.0) if final_row else 0.0,
        "drawdown_from_hwm_usd": final_row.get("drawdown_from_hwm_usd", 0.0) if final_row else 0.0,
        "accounting_invariant_passed": accounting_passed,
        "accounting_failure_count": len(accounting_failures),
        "accounting_failures": accounting_failures,
        "r58_1_r3_passed": r58_1_r3_passed,
        "approval_ready": approval_ready,
        "next_step_allowed": next_step_allowed,
        "blocker_summary": blocker_summary,
        "created_at_utc": utc_now_iso(),
    }


def run_supervised_runner(config: RuntimeConfigR3) -> Dict[str, object]:
    for route in [BINANCE_PUBLIC_TICKER_PRICE_ROUTE]:
        assert_public_route_only(route)

    if config.output_dir.exists() and config.overwrite:
        for child in config.output_dir.iterdir():
            if child.is_file():
                child.unlink()
    config.output_dir.mkdir(parents=True, exist_ok=True)

    offline_price_book = read_offline_price_book(config.offline_prices_path)
    network_used = bool(config.allow_public_network and not offline_price_book)
    positions: List[PaperPosition] = []
    pnl_rows: List[Dict[str, object]] = []
    fetch_records: List[PublicFetchRecord] = []
    heartbeat_rows: List[Dict[str, object]] = []
    hwm_usd = 0.0
    interrupted = False

    try:
        for cycle_id in range(1, config.cycles + 1):
            prices, records = get_cycle_prices(config.symbols, cycle_id, config.allow_public_network, offline_price_book)
            fetch_records.extend(records)

            for pos in list(positions):
                close_now, reason = should_close_position(
                    pos,
                    prices.get(pos.symbol),
                    cycle_id,
                    config.enable_controlled_exits,
                    config.take_profit_pct,
                    config.stop_loss_pct,
                    config.max_position_age_cycles,
                )
                if close_now and prices.get(pos.symbol) is not None:
                    pos.close(cycle_id, float(prices[pos.symbol]), reason)

            open_symbols = {pos.symbol for pos in positions if pos.open}
            capacity = max(config.max_positions - len(open_symbols), 0)
            if cycle_id == 1 or config.enable_reentry:
                for symbol in config.symbols:
                    if capacity <= 0:
                        break
                    if symbol in open_symbols:
                        continue
                    price = prices.get(symbol)
                    if price is None or price <= 0:
                        continue
                    new_pos = open_new_position(positions, symbol, float(price), cycle_id, config.total_budget_usd, config.symbols)
                    # Keep r58.1-r3 IDs distinct while preserving r58.1-r2 position logic.
                    new_pos.paper_position_id = new_pos.paper_position_id.replace("R58_1_R2", "R58_1_R3")
                    open_symbols.add(new_pos.symbol)
                    capacity -= 1

            if config.close_at_end and cycle_id == config.cycles:
                for pos in list(positions):
                    if pos.open and prices.get(pos.symbol) is not None:
                        pos.close(cycle_id, float(prices[pos.symbol]), "END_OF_RUN_CLOSE")

            row, hwm_usd = build_portfolio_row(cycle_id, config, positions, prices, hwm_usd)  # type: ignore[arg-type]
            pnl_rows.append(row)

            accounting_passed = True
            try:
                validate_accounting_row(row)
            except AssertionError:
                accounting_passed = False

            heartbeat_row = build_heartbeat_row(config, cycle_id, RUNNER_STATUS_RUNNING, row, network_used, accounting_passed)
            heartbeat_rows.append(heartbeat_row)

            provisional_report = {
                "r58_1_r3_passed": False,
                "approval_ready": False,
                "accounting_invariant_passed": accounting_passed,
                "blocker_summary": ["RUNNING_SUPERVISED_HEARTBEAT_ACTIVE"],
            }
            runtime_status = build_runtime_status(
                config, cycle_id, RUNNER_STATUS_RUNNING, heartbeat_row, row, len(heartbeat_rows), network_used
            )
            dashboard_status = build_dashboard_status(
                config,
                RUNNER_STATUS_RUNNING,
                provisional_report,
                positions_to_rows(positions, open_only=True),
                positions_to_rows(positions, open_only=False),
                pnl_rows,
                heartbeat_row,
                network_used,
            )
            write_live_artifacts(config, positions, pnl_rows, fetch_records, heartbeat_rows, runtime_status, dashboard_status)

            if config.progress:
                print(
                    "r58.1-r3 supervised public-paper "
                    f"cycle={cycle_id}/{config.cycles} "
                    f"open={row['open_position_count']} closed={row['closed_position_count']} "
                    f"total_pnl_usd={row['total_public_price_pnl_usd']} "
                    f"heartbeat=ACTIVE dashboard=UPDATED network_used={network_used}"
                )

            if cycle_id < config.cycles and config.sleep_seconds > 0 and not offline_price_book:
                time.sleep(config.sleep_seconds)
    except KeyboardInterrupt:  # pragma: no cover - manual runtime safety path
        interrupted = True

    final_report = build_final_report(config, positions, pnl_rows, fetch_records, heartbeat_rows, network_used, interrupted)
    final_status = RUNNER_STATUS_INTERRUPTED if interrupted else RUNNER_STATUS_COMPLETED
    final_row = pnl_rows[-1] if pnl_rows else {}
    final_heartbeat = heartbeat_rows[-1] if heartbeat_rows else build_heartbeat_row(
        config, 0, final_status, final_row, network_used, False
    )
    runtime_status = build_runtime_status(
        config,
        int(final_heartbeat.get("cycle_id", 0) or 0),
        final_status,
        final_heartbeat,
        final_row,
        len(heartbeat_rows),
        network_used,
        interrupted=interrupted,
    )
    dashboard_status = build_dashboard_status(
        config,
        final_status,
        final_report,
        positions_to_rows(positions, open_only=True),
        positions_to_rows(positions, open_only=False),
        pnl_rows,
        final_heartbeat,
        network_used,
    )
    write_live_artifacts(config, positions, pnl_rows, fetch_records, heartbeat_rows, runtime_status, dashboard_status)
    write_json(config.output_dir / "r58_1_r3_clean_24h_supervised_runner_report.json", final_report)
    write_json(config.latest_dashboard_dir / "latest_runner_report.json", final_report)
    if config.mirror_to_legacy_dashboard:
        write_json(config.legacy_dashboard_dir / "r58_1_realtime_24h_public_paper_runner_report.json", final_report)
    return final_report


def build_config_from_args(argv: Optional[Sequence[str]] = None) -> RuntimeConfigR3:
    parser = argparse.ArgumentParser(description=f"r58.1-r3 — {STEP_NAME}")
    parser.add_argument("--operator-id", required=True)
    parser.add_argument("--allow-public-network", action="store_true")
    parser.add_argument("--symbols", type=parse_symbols, default=list(DEFAULT_SYMBOLS))
    parser.add_argument("--total-budget-usd", type=float, default=500.0)
    parser.add_argument("--max-positions", type=int, default=3)
    parser.add_argument("--hours", type=float, default=24.0)
    parser.add_argument("--cycles", type=int, default=0, help="0 = derive from hours / sleep_seconds")
    parser.add_argument("--sleep-seconds", type=float, default=60.0)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--latest-dashboard-dir", type=Path, default=DEFAULT_LATEST_DASHBOARD_DIR)
    parser.add_argument("--legacy-dashboard-dir", type=Path, default=DEFAULT_LEGACY_DASHBOARD_DIR)
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--close-at-end", action="store_true")
    parser.add_argument("--disable-reentry", action="store_true")
    parser.add_argument("--enable-controlled-exits", action="store_true")
    parser.add_argument("--take-profit-pct", type=float, default=None)
    parser.add_argument("--stop-loss-pct", type=float, default=None)
    parser.add_argument("--max-position-age-cycles", type=int, default=0, help="0 disables age-based closure; TTL5 approval shape is blocked")
    parser.add_argument("--offline-prices", type=Path, default=None, help="JSON fixture for tests/offline diagnostics only")
    parser.add_argument("--no-dashboard-snapshot", action="store_true")
    parser.add_argument("--no-legacy-dashboard-mirror", action="store_true")
    parser.add_argument("--heartbeat-interval-cycles", type=int, default=1)
    args = parser.parse_args(argv)

    cycles = int(args.cycles)
    if cycles <= 0:
        if args.sleep_seconds <= 0:
            raise SystemExit("--sleep-seconds must be > 0 when --cycles is 0")
        cycles = max(1, int(round((args.hours * 3600.0) / args.sleep_seconds)))

    if args.total_budget_usd <= 0:
        raise SystemExit("--total-budget-usd must be positive")
    if args.max_positions <= 0:
        raise SystemExit("--max-positions must be positive")
    if args.heartbeat_interval_cycles <= 0:
        raise SystemExit("--heartbeat-interval-cycles must be positive")
    if args.max_position_age_cycles == 5 and cycles <= 5:
        raise SystemExit("Blocked: TTL5 smoke shape cannot be used as supervised 24h runner evidence")

    return RuntimeConfigR3(
        operator_id=args.operator_id,
        allow_public_network=bool(args.allow_public_network),
        symbols=list(args.symbols),
        total_budget_usd=float(args.total_budget_usd),
        max_positions=int(args.max_positions),
        hours=float(args.hours),
        cycles=int(cycles),
        sleep_seconds=float(args.sleep_seconds),
        output_dir=args.output_dir,
        latest_dashboard_dir=args.latest_dashboard_dir,
        legacy_dashboard_dir=args.legacy_dashboard_dir,
        progress=bool(args.progress),
        overwrite=bool(args.overwrite),
        close_at_end=bool(args.close_at_end),
        enable_reentry=not bool(args.disable_reentry),
        enable_controlled_exits=bool(args.enable_controlled_exits),
        take_profit_pct=args.take_profit_pct,
        stop_loss_pct=args.stop_loss_pct,
        max_position_age_cycles=int(args.max_position_age_cycles),
        offline_prices_path=args.offline_prices,
        write_dashboard_snapshot=not bool(args.no_dashboard_snapshot),
        mirror_to_legacy_dashboard=not bool(args.no_legacy_dashboard_mirror),
        heartbeat_interval_cycles=int(args.heartbeat_interval_cycles),
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    config = build_config_from_args(argv)
    report = run_supervised_runner(config)
    for key in [
        "r58_1_r3_status",
        "r58_1_r3_decision",
        "version",
        "configured_hours",
        "configured_cycles",
        "paper_only",
        "public_data_only",
        "live_public_market_data_used",
        "supervised_heartbeat_restored",
        "heartbeat_count",
        "heartbeat_complete",
        "dashboard_live_mirror_enabled",
        "open_paper_position_count",
        "closed_paper_position_count",
        "open_paper_pnl_usd",
        "closed_paper_pnl_usd",
        "total_public_price_pnl_usd",
        "return_on_allocated_percent",
        "accounting_invariant_passed",
        "r58_1_r3_passed",
        "approval_ready",
        "next_step_allowed",
        "blocker_summary",
    ]:
        print(f"{key}={report.get(key)}")
    return 0 if report.get("r58_1_r3_passed") else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
