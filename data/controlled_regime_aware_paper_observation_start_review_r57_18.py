"""r57.18 Controlled Regime-Aware Paper Observation Start Review / No Real Orders.

Review-only package. It reads the r57.17 runner-review contract and produces a
controlled observation-start readiness pack. It never starts a runtime, never
creates paper/real order requests, and never uses private/signed/order endpoints.
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping

VERSION = "0.45.7.57-r57.18"
STEP_NAME = "Controlled Regime-Aware Paper Observation Start Review / No Real Orders"

ROOT = Path("memory") / "auto_edge_discovery_engine_r56"
SOURCE_DIR = ROOT / "r57_17_controlled_regime_aware_paper_runner_review"
OUTPUT_DIR = ROOT / "r57_18_controlled_regime_aware_paper_observation_start_review"

SOURCE_REPORT = SOURCE_DIR / "r57_17_controlled_regime_aware_paper_runner_review_report.json"
SOURCE_LEDGER = SOURCE_DIR / "r57_17_runner_decision_ledger.csv"
SOURCE_SAFETY = SOURCE_DIR / "r57_17_safety_boundary_review.csv"

REPORT_JSON = OUTPUT_DIR / "r57_18_controlled_regime_aware_paper_observation_start_review_report.json"
OBSERVATION_START_CONTRACT_JSON = OUTPUT_DIR / "r57_18_observation_start_contract.json"
OBSERVATION_CYCLE_PREVIEW_CSV = OUTPUT_DIR / "r57_18_observation_cycle_preview.csv"
ACCEPTED_POSITION_PREVIEW_CSV = OUTPUT_DIR / "r57_18_accepted_position_preview.csv"
SAFETY_BOUNDARY_REVIEW_CSV = OUTPUT_DIR / "r57_18_safety_boundary_review.csv"
START_CHECKLIST_CSV = OUTPUT_DIR / "r57_18_start_readiness_checklist.csv"

BLOCKED_DIRECTIONS = {"SHORT"}
_ALLOWED_REGIMES_FOR_REVIEW = {"EXTREME_BULL", "STRONG_BULL", "WEAK_BULL", "RANGING", "BEAR"}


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


def _ledger_long_rows(ledger_rows: List[Dict[str, str]]) -> List[Dict[str, str]]:
    return [
        row for row in ledger_rows
        if row.get("candidate_direction") == "LONG" and row.get("decision") == "PREVIEW_ACCEPTED_NO_ORDER"
    ]


def _ledger_short_blocked_rows(ledger_rows: List[Dict[str, str]]) -> List[Dict[str, str]]:
    return [
        row for row in ledger_rows
        if row.get("candidate_direction") == "SHORT" and row.get("decision") == "BLOCKED"
    ]


def _build_observation_preview(long_rows: List[Dict[str, str]], max_positions: int) -> List[Dict[str, Any]]:
    # Keep one preview row per symbol, preserving the first cycle order. This is a review
    # preview only, not an order request or runtime start.
    selected: Dict[str, Dict[str, str]] = {}
    for row in long_rows:
        symbol = row.get("symbol", "")
        if symbol and symbol not in selected:
            selected[symbol] = row
        if len(selected) >= max_positions:
            break

    preview: List[Dict[str, Any]] = []
    for idx, (symbol, row) in enumerate(selected.items(), start=1):
        preview.append({
            "preview_position_id": f"R57_18_PREVIEW_{idx:02d}_{symbol}",
            "symbol": symbol,
            "direction": "LONG",
            "regime_v2": row.get("regime_v2", ""),
            "confidence_tier": row.get("confidence_tier", ""),
            "applied_budget_usd": round(_as_float(row.get("applied_budget_usd")), 6),
            "session_move_pct": round(_as_float(row.get("session_move_pct")), 6),
            "preview_pnl_usd": round(_as_float(row.get("preview_pnl_usd")), 6),
            "paper_order_request_created": False,
            "real_order_request_created": False,
        })
    return preview


def build_report(memory_root: Path = ROOT, cycles: int = 3, operator_id: str = "LOCAL_OPERATOR") -> Dict[str, Any]:
    source_dir = memory_root / "r57_17_controlled_regime_aware_paper_runner_review"
    output_dir = memory_root / "r57_18_controlled_regime_aware_paper_observation_start_review"

    source_report_path = source_dir / SOURCE_REPORT.name
    source_ledger_path = source_dir / SOURCE_LEDGER.name
    source_safety_path = source_dir / SOURCE_SAFETY.name

    source_report = _read_json(source_report_path)
    ledger_rows = _read_csv(source_ledger_path)
    safety_rows = _read_csv(source_safety_path)

    source_loaded = bool(source_report)
    source_passed = _as_bool(source_report.get("r57_17_passed"))
    source_safety_passed = all(_as_bool(row.get("passed")) for row in safety_rows) if safety_rows else False

    regime = str(source_report.get("selected_regime_v2", "UNKNOWN"))
    confidence_tier = str(source_report.get("selected_confidence_tier", "UNKNOWN"))
    short_budget = _as_float(source_report.get("selected_short_budget_usd"))
    long_budget = _as_float(source_report.get("selected_long_budget_usd"))
    max_positions = max(1, _int(source_report.get("max_positions"), 5))
    preview_cycles = max(1, min(_int(cycles, 3), 12))

    long_rows = _ledger_long_rows(ledger_rows)
    short_blocked_rows = _ledger_short_blocked_rows(ledger_rows)
    accepted_preview = _build_observation_preview(long_rows, max_positions=max_positions)
    preview_budget_total = round(sum(_as_float(row.get("applied_budget_usd")) for row in accepted_preview), 6)
    preview_pnl_total = round(sum(_as_float(row.get("preview_pnl_usd")) for row in accepted_preview) * preview_cycles, 6)

    regime_before_selection = _as_bool(source_report.get("regime_evaluated_before_candidate_selection"))
    short_block_rule = bool(short_blocked_rows) if regime == "EXTREME_BULL" else True
    no_order_flags = not any(_as_bool(row.get("paper_order_request_created")) or _as_bool(row.get("real_order_request_created")) for row in ledger_rows)
    public_paper_only = not _as_bool(source_report.get("private_endpoint_used")) and not _as_bool(source_report.get("signed_request_used")) and not _as_bool(source_report.get("order_endpoint_used"))
    hwm_ready = _as_bool(source_report.get("profit_locking_hwm_evaluated"))
    circuit_ready = _as_bool(source_report.get("regime_aware_circuit_breaker_applied"))

    checklist = [
        {"check": "SOURCE_R57_17_LOADED", "passed": source_loaded, "detail": str(source_report_path)},
        {"check": "SOURCE_R57_17_PASSED", "passed": source_passed, "detail": "r57_17_passed must be true"},
        {"check": "SOURCE_SAFETY_REVIEW_PASSED", "passed": source_safety_passed, "detail": "all r57.17 safety review rows passed"},
        {"check": "REGIME_VALID", "passed": regime in _ALLOWED_REGIMES_FOR_REVIEW, "detail": regime},
        {"check": "REGIME_BEFORE_CANDIDATE_SELECTION", "passed": regime_before_selection, "detail": "must compute regime before candidate selection"},
        {"check": "EXTREME_BULL_SHORT_BLOCK", "passed": short_block_rule, "detail": f"blocked_short_rows={len(short_blocked_rows)}"},
        {"check": "LONG_PREVIEW_AVAILABLE", "passed": len(accepted_preview) > 0, "detail": f"accepted_preview_count={len(accepted_preview)}"},
        {"check": "BUDGET_WITHIN_SELECTED_TIER", "passed": preview_budget_total <= max(long_budget, 0.0) + 1e-9, "detail": f"preview_budget_total={preview_budget_total}; selected_long_budget={long_budget}"},
        {"check": "HWM_PROFIT_LOCKING_READY", "passed": hwm_ready, "detail": "profit locking evaluated before exposure"},
        {"check": "REGIME_AWARE_CIRCUIT_BREAKER_READY", "passed": circuit_ready, "detail": "cycle-loss limit available"},
        {"check": "NO_ORDER_REQUESTS_CREATED", "passed": no_order_flags, "detail": "ledger contains preview rows only"},
        {"check": "PUBLIC_DATA_PAPER_ONLY", "passed": public_paper_only, "detail": "no private/signed/order endpoint"},
    ]
    passed_count = sum(1 for row in checklist if row["passed"])
    fail_count = len(checklist) - passed_count
    observation_start_review_passed = fail_count == 0

    cycle_rows: List[Dict[str, Any]] = []
    for cycle in range(1, preview_cycles + 1):
        cycle_rows.append({
            "cycle_id": cycle,
            "operator_id": operator_id,
            "regime_v2": regime,
            "confidence_tier": confidence_tier,
            "regime_evaluated_before_candidate_selection": regime_before_selection,
            "short_budget_usd": short_budget,
            "long_budget_usd": long_budget,
            "preview_budget_total_usd": preview_budget_total,
            "preview_position_count": len(accepted_preview),
            "preview_pnl_usd": round(sum(_as_float(row.get("preview_pnl_usd")) for row in accepted_preview), 6),
            "paper_observation_runtime_started": False,
            "paper_order_request_created": False,
            "real_order_request_created": False,
        })

    safety_rows_out = [
        {"check": row["check"], "passed": row["passed"], "detail": row["detail"]}
        for row in checklist
    ]

    contract = {
        "observation_start_contract_status": "READY_FOR_CONTROLLED_OBSERVATION_START_REVIEW_NOT_STARTED",
        "version": VERSION,
        "source_r57_17_passed": source_passed,
        "selected_regime_v2": regime,
        "selected_confidence_tier": confidence_tier,
        "selected_short_budget_usd": short_budget,
        "selected_long_budget_usd": long_budget,
        "max_positions": max_positions,
        "regime_must_be_computed_before_candidate_selection": True,
        "extreme_bull_blocks_new_short": regime == "EXTREME_BULL",
        "profit_locking_hwm_required_before_new_exposure": True,
        "regime_flip_guard_required": True,
        "review_ledger_required": True,
        "paper_observation_runtime_started": False,
        "runner_start_allowed": False,
        "activation_allowed": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "live_trading": False,
    }

    report = {
        "r57_18_status": "CONTROLLED_REGIME_AWARE_PAPER_OBSERVATION_START_REVIEW_COMPLETED",
        "r57_18_decision": "R57_18_READY_FOR_R57_19_CONTROLLED_REGIME_AWARE_PAPER_OBSERVATION_MANUAL_START_NO_REAL_ORDERS" if observation_start_review_passed else "R57_18_HELD_FOR_REPAIR_NO_ACTIVATION",
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _utc_now(),
        "source_r57_17_report_loaded": source_loaded,
        "source_r57_17_passed": source_passed,
        "source_safety_review_passed": source_safety_passed,
        "selected_regime_v2": regime,
        "selected_confidence_tier": confidence_tier,
        "selected_short_budget_usd": short_budget,
        "selected_long_budget_usd": long_budget,
        "max_positions": max_positions,
        "observation_start_review_cycle_count": preview_cycles,
        "regime_evaluated_before_candidate_selection": regime_before_selection,
        "short_blocked_count_review": len(short_blocked_rows),
        "accepted_preview_position_count": len(accepted_preview),
        "preview_budget_total_usd": preview_budget_total,
        "diagnostic_preview_pnl_usd": preview_pnl_total,
        "profit_locking_hwm_ready": hwm_ready,
        "regime_aware_circuit_breaker_ready": circuit_ready,
        "observation_start_review_passed": observation_start_review_passed,
        "runner_start_allowed": False,
        "paper_observation_runtime_started": False,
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
        "network_used": False,
        "r57_18_passed": observation_start_review_passed,
        "next_step_allowed": "R57_19_CONTROLLED_REGIME_AWARE_PAPER_OBSERVATION_MANUAL_START_NO_REAL_ORDERS" if observation_start_review_passed else "R57_18_REPAIR_REQUIRED_NO_ACTIVATION",
        "blocker_summary": [row["check"] for row in checklist if not row["passed"]],
        "artifacts": {
            "observation_start_contract_json": str(output_dir / OBSERVATION_START_CONTRACT_JSON.name),
            "observation_cycle_preview_csv": str(output_dir / OBSERVATION_CYCLE_PREVIEW_CSV.name),
            "accepted_position_preview_csv": str(output_dir / ACCEPTED_POSITION_PREVIEW_CSV.name),
            "safety_boundary_review_csv": str(output_dir / SAFETY_BOUNDARY_REVIEW_CSV.name),
            "start_readiness_checklist_csv": str(output_dir / START_CHECKLIST_CSV.name),
        },
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    _write_json(output_dir / REPORT_JSON.name, report)
    _write_json(output_dir / OBSERVATION_START_CONTRACT_JSON.name, contract)
    _write_csv(
        output_dir / OBSERVATION_CYCLE_PREVIEW_CSV.name,
        cycle_rows,
        [
            "cycle_id", "operator_id", "regime_v2", "confidence_tier",
            "regime_evaluated_before_candidate_selection", "short_budget_usd", "long_budget_usd",
            "preview_budget_total_usd", "preview_position_count", "preview_pnl_usd",
            "paper_observation_runtime_started", "paper_order_request_created", "real_order_request_created",
        ],
    )
    _write_csv(
        output_dir / ACCEPTED_POSITION_PREVIEW_CSV.name,
        accepted_preview,
        [
            "preview_position_id", "symbol", "direction", "regime_v2", "confidence_tier",
            "applied_budget_usd", "session_move_pct", "preview_pnl_usd",
            "paper_order_request_created", "real_order_request_created",
        ],
    )
    _write_csv(output_dir / SAFETY_BOUNDARY_REVIEW_CSV.name, safety_rows_out, ["check", "passed", "detail"])
    _write_csv(output_dir / START_CHECKLIST_CSV.name, checklist, ["check", "passed", "detail"])

    return report


def main(argv: List[str] | None = None) -> Dict[str, Any]:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--overwrite", action="store_true", help="accepted for pipeline compatibility")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--operator-id", default="LOCAL_OPERATOR")
    parser.add_argument("--cycles", type=int, default=3)
    args = parser.parse_args(argv)

    report = build_report(ROOT, cycles=args.cycles, operator_id=args.operator_id)
    if args.progress:
        for key in [
            "r57_18_status", "r57_18_decision", "version", "source_r57_17_passed",
            "selected_regime_v2", "selected_confidence_tier", "selected_short_budget_usd",
            "selected_long_budget_usd", "observation_start_review_cycle_count",
            "short_blocked_count_review", "accepted_preview_position_count", "diagnostic_preview_pnl_usd",
            "runner_start_allowed", "paper_order_request_created", "real_order_request_created",
            "real_order_submitted", "live_trading", "r57_18_passed", "next_step_allowed", "blocker_summary",
        ]:
            print(f"{key}={report.get(key)}")
    return report


if __name__ == "__main__":
    main()
