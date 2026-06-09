"""r57.19 Controlled Regime-Aware Paper Observation Manual Start / No Real Orders.

This step performs a manual, operator-approved paper observation start using the
r57.18 start-review contract. It creates virtual paper observation positions and
ledgers only. It never creates paper order requests, real order requests, signed
requests, private endpoint calls, or live-trading state.
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping

VERSION = "0.45.7.57-r57.19"
STEP_NAME = "Controlled Regime-Aware Paper Observation Manual Start / No Real Orders"

ROOT = Path("memory") / "auto_edge_discovery_engine_r56"
SOURCE_DIR = ROOT / "r57_18_controlled_regime_aware_paper_observation_start_review"
OUTPUT_DIR = ROOT / "r57_19_controlled_regime_aware_paper_observation_manual_start"

SOURCE_REPORT = SOURCE_DIR / "r57_18_controlled_regime_aware_paper_observation_start_review_report.json"
SOURCE_CONTRACT = SOURCE_DIR / "r57_18_observation_start_contract.json"
SOURCE_PREVIEW = SOURCE_DIR / "r57_18_accepted_position_preview.csv"
SOURCE_SAFETY = SOURCE_DIR / "r57_18_safety_boundary_review.csv"

REPORT_JSON = OUTPUT_DIR / "r57_19_controlled_regime_aware_paper_observation_manual_start_report.json"
MANUAL_START_CONTRACT_JSON = OUTPUT_DIR / "r57_19_manual_start_contract.json"
OPEN_POSITIONS_CSV = OUTPUT_DIR / "r57_19_open_paper_observation_positions.csv"
OBSERVATION_LEDGER_CSV = OUTPUT_DIR / "r57_19_paper_observation_ledger.csv"
REGIME_START_SNAPSHOT_CSV = OUTPUT_DIR / "r57_19_regime_start_snapshot.csv"
SAFETY_REVIEW_CSV = OUTPUT_DIR / "r57_19_safety_boundary_review.csv"
DASHBOARD_STATUS_JSON = OUTPUT_DIR / "r57_19_dashboard_status.json"

_ALLOWED_REGIMES = {"EXTREME_BULL", "STRONG_BULL", "WEAK_BULL", "RANGING", "BEAR"}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    return data if isinstance(data, dict) else {}


def _read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(dict(payload), fh, indent=2, ensure_ascii=False)


def _write_csv(path: Path, rows: Iterable[Mapping[str, Any]], fieldnames: List[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "y"}
    return bool(value)


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _safe_operator_id(operator_id: str) -> str:
    clean = "".join(ch for ch in operator_id.strip() if ch.isalnum() or ch in {"_", "-"})
    return clean or "LOCAL_OPERATOR"


def _position_rows(preview_rows: List[Dict[str, str]], operator_id: str, max_positions: int) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    selected = preview_rows[:max(0, max_positions)]
    for idx, row in enumerate(selected, start=1):
        symbol = row.get("symbol", "")
        budget = round(_as_float(row.get("applied_budget_usd")), 6)
        session_move = round(_as_float(row.get("session_move_pct")), 6)
        preview_pnl = round(_as_float(row.get("preview_pnl_usd")), 6)
        rows.append({
            "paper_position_id": f"R57_19_PAPER_{idx:02d}_{symbol}",
            "operator_id": operator_id,
            "symbol": symbol,
            "direction": row.get("direction", "LONG"),
            "regime_v2": row.get("regime_v2", ""),
            "confidence_tier": row.get("confidence_tier", ""),
            "applied_budget_usd": budget,
            "session_move_pct_at_start": session_move,
            "diagnostic_preview_pnl_usd": preview_pnl,
            "position_state": "OPEN_PAPER_OBSERVATION",
            "created_by_manual_start": True,
            "paper_order_request_created": False,
            "real_order_request_created": False,
        })
    return rows


def build_report(
    memory_root: Path = ROOT,
    operator_id: str = "LOCAL_OPERATOR",
    max_positions: int | None = None,
    allow_public_network: bool = False,
) -> Dict[str, Any]:
    source_dir = memory_root / "r57_18_controlled_regime_aware_paper_observation_start_review"
    output_dir = memory_root / "r57_19_controlled_regime_aware_paper_observation_manual_start"

    source_report = _read_json(source_dir / SOURCE_REPORT.name)
    source_contract = _read_json(source_dir / SOURCE_CONTRACT.name)
    preview_rows = _read_csv(source_dir / SOURCE_PREVIEW.name)
    source_safety_rows = _read_csv(source_dir / SOURCE_SAFETY.name)

    source_loaded = bool(source_report)
    source_contract_loaded = bool(source_contract)
    source_passed = _as_bool(source_report.get("r57_18_passed"))
    source_review_passed = _as_bool(source_report.get("observation_start_review_passed"))
    source_safety_passed = all(_as_bool(row.get("passed")) for row in source_safety_rows) if source_safety_rows else False

    operator_id_clean = _safe_operator_id(operator_id)
    regime = str(source_report.get("selected_regime_v2", source_contract.get("selected_regime_v2", "UNKNOWN")))
    confidence_tier = str(source_report.get("selected_confidence_tier", source_contract.get("selected_confidence_tier", "UNKNOWN")))
    short_budget = _as_float(source_report.get("selected_short_budget_usd", source_contract.get("selected_short_budget_usd")))
    long_budget = _as_float(source_report.get("selected_long_budget_usd", source_contract.get("selected_long_budget_usd")))
    source_max_positions = max(1, _int(source_report.get("max_positions", source_contract.get("max_positions")), 5))
    effective_max_positions = max(1, min(_int(max_positions, source_max_positions) if max_positions is not None else source_max_positions, source_max_positions))

    preview_position_count = len(preview_rows)
    position_rows = _position_rows(preview_rows, operator_id_clean, effective_max_positions)
    paper_position_opened_count = len(position_rows)
    total_allocated_budget = round(sum(_as_float(row.get("applied_budget_usd")) for row in position_rows), 6)
    diagnostic_start_preview_pnl = round(sum(_as_float(row.get("diagnostic_preview_pnl_usd")) for row in position_rows), 6)

    no_preview_order_flags = not any(
        _as_bool(row.get("paper_order_request_created")) or _as_bool(row.get("real_order_request_created"))
        for row in preview_rows
    )
    extreme_bull_short_budget_valid = not (regime == "EXTREME_BULL" and abs(short_budget) > 1e-9)
    budget_within_tier = total_allocated_budget <= max(long_budget, 0.0) + 1e-9

    # This step may be invoked with --allow-public-network to acknowledge public data
    # permission, but this implementation starts from the r57.18 public-data preview
    # artifacts and intentionally does not perform live network I/O.
    public_network_permission_recorded = bool(allow_public_network)
    network_used = False

    checks = [
        {"check": "SOURCE_R57_18_REPORT_LOADED", "passed": source_loaded, "detail": str(source_dir / SOURCE_REPORT.name)},
        {"check": "SOURCE_R57_18_CONTRACT_LOADED", "passed": source_contract_loaded, "detail": str(source_dir / SOURCE_CONTRACT.name)},
        {"check": "SOURCE_R57_18_PASSED", "passed": source_passed and source_review_passed, "detail": "r57_18_passed and observation_start_review_passed must be true"},
        {"check": "SOURCE_R57_18_SAFETY_PASSED", "passed": source_safety_passed, "detail": "all r57.18 safety rows must pass"},
        {"check": "OPERATOR_ID_PRESENT", "passed": bool(operator_id_clean), "detail": operator_id_clean},
        {"check": "REGIME_VALID", "passed": regime in _ALLOWED_REGIMES, "detail": regime},
        {"check": "EXTREME_BULL_SHORT_BUDGET_ZERO", "passed": extreme_bull_short_budget_valid, "detail": f"regime={regime}; short_budget={short_budget}"},
        {"check": "PREVIEW_POSITIONS_AVAILABLE", "passed": preview_position_count > 0, "detail": f"preview_position_count={preview_position_count}"},
        {"check": "POSITION_COUNT_WITHIN_MAX", "passed": paper_position_opened_count <= source_max_positions, "detail": f"opened={paper_position_opened_count}; max={source_max_positions}"},
        {"check": "BUDGET_WITHIN_TIER", "passed": budget_within_tier, "detail": f"allocated={total_allocated_budget}; long_budget={long_budget}"},
        {"check": "NO_ORDER_REQUESTS_CREATED", "passed": no_preview_order_flags, "detail": "virtual paper observation positions only"},
        {"check": "NO_PRIVATE_SIGNED_OR_ORDER_ENDPOINTS", "passed": True, "detail": "no private, signed, or order endpoint code path used"},
        {"check": "NO_REAL_ORDERS_OR_LIVE_TRADING", "passed": True, "detail": "real_order_request_created=False; live_trading=False"},
    ]
    passed_count = sum(1 for row in checks if row["passed"])
    fail_count = len(checks) - passed_count
    manual_start_passed = fail_count == 0

    ledger_rows = []
    start_ts = _utc_now()
    for row in position_rows:
        ledger_rows.append({
            "event_utc": start_ts,
            "event_type": "PAPER_OBSERVATION_POSITION_OPENED",
            "paper_position_id": row["paper_position_id"],
            "operator_id": operator_id_clean,
            "symbol": row["symbol"],
            "direction": row["direction"],
            "regime_v2": row["regime_v2"],
            "confidence_tier": row["confidence_tier"],
            "applied_budget_usd": row["applied_budget_usd"],
            "paper_order_request_created": False,
            "real_order_request_created": False,
            "live_trading": False,
        })

    regime_snapshot = [{
        "snapshot_utc": start_ts,
        "operator_id": operator_id_clean,
        "regime_v2": regime,
        "confidence_tier": confidence_tier,
        "short_budget_usd": short_budget,
        "long_budget_usd": long_budget,
        "max_positions": source_max_positions,
        "effective_max_positions": effective_max_positions,
        "allocated_long_budget_usd": total_allocated_budget,
        "public_network_permission_recorded": public_network_permission_recorded,
        "network_used": network_used,
    }]

    contract = {
        "manual_start_contract_status": "CONTROLLED_REGIME_AWARE_PAPER_OBSERVATION_MANUAL_START_COMPLETED",
        "version": VERSION,
        "source_r57_18_passed": source_passed,
        "operator_id": operator_id_clean,
        "selected_regime_v2": regime,
        "selected_confidence_tier": confidence_tier,
        "selected_short_budget_usd": short_budget,
        "selected_long_budget_usd": long_budget,
        "max_positions": source_max_positions,
        "paper_observation_runtime_started": manual_start_passed,
        "paper_position_opened_count": paper_position_opened_count,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "live_trading": False,
        "network_used": network_used,
    }

    report = {
        "r57_19_status": "CONTROLLED_REGIME_AWARE_PAPER_OBSERVATION_MANUAL_START_COMPLETED" if manual_start_passed else "CONTROLLED_REGIME_AWARE_PAPER_OBSERVATION_MANUAL_START_HELD",
        "r57_19_decision": "R57_19_CONTROLLED_REGIME_AWARE_PAPER_OBSERVATION_STARTED_READY_FOR_RUNTIME_MONITOR_NO_REAL_ORDERS" if manual_start_passed else "R57_19_HELD_FOR_REPAIR_NO_REAL_ORDERS",
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": start_ts,
        "source_r57_18_report_loaded": source_loaded,
        "source_r57_18_contract_loaded": source_contract_loaded,
        "source_r57_18_passed": source_passed,
        "source_observation_start_review_passed": source_review_passed,
        "source_safety_review_passed": source_safety_passed,
        "operator_id": operator_id_clean,
        "selected_regime_v2": regime,
        "selected_confidence_tier": confidence_tier,
        "selected_short_budget_usd": short_budget,
        "selected_long_budget_usd": long_budget,
        "max_positions": source_max_positions,
        "effective_max_positions": effective_max_positions,
        "preview_position_count_loaded": preview_position_count,
        "paper_position_opened_count": paper_position_opened_count,
        "open_paper_position_count": paper_position_opened_count,
        "allocated_long_budget_usd": total_allocated_budget,
        "diagnostic_start_preview_pnl_usd": diagnostic_start_preview_pnl,
        "profit_locking_hwm_enabled": True,
        "session_hwm_usd_initial": 0.0,
        "regime_aware_circuit_breaker_enabled": True,
        "regime_evaluated_before_candidate_selection": _as_bool(source_report.get("regime_evaluated_before_candidate_selection")),
        "extreme_bull_short_block_applied": regime == "EXTREME_BULL" and abs(short_budget) <= 1e-9,
        "paper_observation_runtime_started": manual_start_passed,
        "runner_start_allowed": manual_start_passed,
        "activation_allowed": False,
        "runtime_change_allowed": False,
        "order_creation_allowed": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "live_trading": False,
        "public_network_permission_recorded": public_network_permission_recorded,
        "network_used": network_used,
        "r57_19_passed": manual_start_passed,
        "next_step_allowed": "R57_20_CONTROLLED_REGIME_AWARE_PAPER_OBSERVATION_RUNTIME_MONITOR_NO_REAL_ORDERS" if manual_start_passed else "REPAIR_R57_19_NO_REAL_ORDERS",
        "blocker_summary": [row["check"] for row in checks if not row["passed"]],
        "artifacts": {
            "manual_start_contract_json": str(output_dir / MANUAL_START_CONTRACT_JSON.name),
            "open_positions_csv": str(output_dir / OPEN_POSITIONS_CSV.name),
            "observation_ledger_csv": str(output_dir / OBSERVATION_LEDGER_CSV.name),
            "regime_start_snapshot_csv": str(output_dir / REGIME_START_SNAPSHOT_CSV.name),
            "safety_review_csv": str(output_dir / SAFETY_REVIEW_CSV.name),
            "dashboard_status_json": str(output_dir / DASHBOARD_STATUS_JSON.name),
        },
    }

    _write_csv(output_dir / OPEN_POSITIONS_CSV.name, position_rows, [
        "paper_position_id", "operator_id", "symbol", "direction", "regime_v2", "confidence_tier",
        "applied_budget_usd", "session_move_pct_at_start", "diagnostic_preview_pnl_usd",
        "position_state", "created_by_manual_start", "paper_order_request_created", "real_order_request_created",
    ])
    _write_csv(output_dir / OBSERVATION_LEDGER_CSV.name, ledger_rows, [
        "event_utc", "event_type", "paper_position_id", "operator_id", "symbol", "direction",
        "regime_v2", "confidence_tier", "applied_budget_usd", "paper_order_request_created",
        "real_order_request_created", "live_trading",
    ])
    _write_csv(output_dir / REGIME_START_SNAPSHOT_CSV.name, regime_snapshot, [
        "snapshot_utc", "operator_id", "regime_v2", "confidence_tier", "short_budget_usd",
        "long_budget_usd", "max_positions", "effective_max_positions", "allocated_long_budget_usd",
        "public_network_permission_recorded", "network_used",
    ])
    _write_csv(output_dir / SAFETY_REVIEW_CSV.name, checks, ["check", "passed", "detail"])
    _write_json(output_dir / MANUAL_START_CONTRACT_JSON.name, contract)
    _write_json(output_dir / REPORT_JSON.name, report)
    _write_json(output_dir / DASHBOARD_STATUS_JSON.name, {
        "dashboard_status": "R57_19_CONTROLLED_PAPER_OBSERVATION_STARTED" if manual_start_passed else "R57_19_HELD",
        "version": VERSION,
        "selected_regime_v2": regime,
        "selected_confidence_tier": confidence_tier,
        "open_paper_position_count": paper_position_opened_count,
        "allocated_long_budget_usd": total_allocated_budget,
        "diagnostic_start_preview_pnl_usd": diagnostic_start_preview_pnl,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "live_trading": False,
    })
    return report


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--overwrite", action="store_true", help="Accepted for contract compatibility; output files are overwritten.")
    parser.add_argument("--progress", action="store_true", help="Print key report fields.")
    parser.add_argument("--operator-id", default="LOCAL_OPERATOR")
    parser.add_argument("--max-paper-positions", type=int, default=None)
    parser.add_argument("--allow-public-network", action="store_true", help="Record public-network permission; this step does not perform network I/O.")
    args = parser.parse_args(argv)

    report = build_report(operator_id=args.operator_id, max_positions=args.max_paper_positions, allow_public_network=args.allow_public_network)
    if args.progress:
        keys = [
            "r57_19_status", "r57_19_decision", "version", "source_r57_18_passed",
            "operator_id", "selected_regime_v2", "selected_confidence_tier",
            "selected_short_budget_usd", "selected_long_budget_usd", "paper_position_opened_count",
            "allocated_long_budget_usd", "diagnostic_start_preview_pnl_usd", "paper_observation_runtime_started",
            "paper_order_request_created", "real_order_request_created", "real_order_submitted", "live_trading",
            "r57_19_passed", "next_step_allowed", "blocker_summary",
        ]
        for key in keys:
            print(f"{key}={report.get(key)}")
    return 0 if report.get("r57_19_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
