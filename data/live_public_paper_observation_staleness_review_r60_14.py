from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

VERSION = "0.45.7.60-r60.14-review"
STEP_NAME = "Open Observation Staleness + Exit Non-Closure Diagnostic"
DEFAULT_MEMORY_DIR = Path("memory/institutional_runner_v2")
LATEST_STATUS = "r60_14_latest_runtime_status.json"
REPORT_NAME = "r60_14_review_open_observation_staleness_report.json"
EXIT_LEDGER = "r60_14_exit_decision_ledger.csv"
CLOSED_OBSERVATIONS = "r60_14_closed_observations.csv"


def _load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _read_csv_rows(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))
    except Exception:
        return []


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except Exception:
        return default


def _as_int(value: Any, default: int = 0) -> int:
    try:
        if value is None:
            return default
        return int(float(value))
    except Exception:
        return default


def build_staleness_diagnostic(memory_dir: Path = DEFAULT_MEMORY_DIR) -> dict[str, Any]:
    memory_dir = Path(memory_dir)
    latest = _load_json(memory_dir / LATEST_STATUS)
    exit_rows = _read_csv_rows(memory_dir / EXIT_LEDGER)
    closed_rows = _read_csv_rows(memory_dir / CLOSED_OBSERVATIONS)

    completed_cycles = _as_int(latest.get("completed_cycle_count"))
    closed_count = _as_int(latest.get("closed_observation_count"))
    open_count = _as_int(latest.get("open_observation_count"))
    final_state = str(latest.get("final_position_state", "UNKNOWN"))
    final_pnl = _as_float(latest.get("final_unrealized_or_realized_pnl_usd"))
    lwm_pnl = _as_float(latest.get("lwm_pnl_usd"))
    hwm_pnl = _as_float(latest.get("hwm_pnl_usd"))
    hwm_atr = _as_float(latest.get("hwm_move_atr_from_entry"))
    fetch_failures = _as_int(latest.get("fetch_failure_count"))
    passed = bool(latest.get("r60_14_passed") is True)

    exit_engine = latest.get("exit_engine_config") or {}
    hard_hwm_enabled = bool(exit_engine.get("hard_hwm_safety_guard_enabled") is True)
    negative_streak_limit = exit_engine.get("negative_streak_limit")
    profit_lock_arm_atr = _as_float(exit_engine.get("profit_lock_arm_atr"), 0.2)
    adverse_fraction = _as_float(exit_engine.get("adverse_pnl_limit_fraction"), 0.6)

    no_closure_after_60 = completed_cycles >= 60 and closed_count == 0 and open_count >= 1
    open_losing_position = final_state == "OPEN_PAPER_OBSERVATION" and final_pnl < 0
    weak_hwm_never_armed = hwm_atr < profit_lock_arm_atr
    no_exit_ledger = len(exit_rows) == 0
    no_closed_file_evidence = len(closed_rows) == 0 and closed_count == 0

    diagnostic_flags: list[str] = []
    if no_closure_after_60:
        diagnostic_flags.append("NO_CLOSURE_AFTER_60_CYCLES")
    if open_losing_position:
        diagnostic_flags.append("OPEN_LOSING_OBSERVATION")
    if weak_hwm_never_armed:
        diagnostic_flags.append("PROFIT_LOCK_NEVER_ARMED_WEAK_HWM")
    if not hard_hwm_enabled:
        diagnostic_flags.append("HARD_HWM_SAFETY_GUARD_DISABLED")
    if negative_streak_limit is None:
        diagnostic_flags.append("NEGATIVE_STREAK_LIMIT_DISABLED")
    if no_exit_ledger:
        diagnostic_flags.append("NO_EXIT_DECISION_LEDGER_FOUND")
    if no_closed_file_evidence:
        diagnostic_flags.append("NO_CLOSED_OBSERVATION_EVIDENCE")

    staleness_confirmed = no_closure_after_60 and open_losing_position
    exit_non_closure_confirmed = no_closure_after_60 and weak_hwm_never_armed

    if staleness_confirmed or exit_non_closure_confirmed:
        decision = "R60_14_REVIEW_EXIT_NON_CLOSURE_CONFIRMED_REPAIR_REQUIRED_NO_ACTIVATION"
        next_step_allowed = "R60_15_EXIT_CANDIDATE_REPAIR_CONTRACT_NO_PARAMETER_PUBLISH"
        continue_blind_collection_allowed = False
    else:
        decision = "R60_14_REVIEW_NO_STALENESS_CONFIRMED_CONTINUE_DATA_COLLECTION"
        next_step_allowed = "CONTINUE_R60_14_DATA_COLLECTION"
        continue_blind_collection_allowed = True

    report = {
        "r60_14_review_status": "R60_14_OPEN_OBSERVATION_STALENESS_DIAGNOSTIC_COMPLETED",
        "r60_14_review_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "source_r60_14_status_loaded": bool(latest),
        "source_r60_14_passed": passed,
        "completed_cycle_count": completed_cycles,
        "closed_observation_count": closed_count,
        "open_observation_count": open_count,
        "final_position_state": final_state,
        "final_unrealized_or_realized_pnl_usd": final_pnl,
        "lwm_pnl_usd": lwm_pnl,
        "hwm_pnl_usd": hwm_pnl,
        "hwm_move_atr_from_entry": hwm_atr,
        "profit_lock_arm_atr": profit_lock_arm_atr,
        "adverse_pnl_limit_fraction": adverse_fraction,
        "hard_hwm_safety_guard_enabled": hard_hwm_enabled,
        "negative_streak_limit": negative_streak_limit,
        "fetch_failure_count": fetch_failures,
        "exit_decision_ledger_row_count": len(exit_rows),
        "closed_observation_file_row_count": len(closed_rows),
        "no_closure_after_60_cycles": no_closure_after_60,
        "open_losing_observation": open_losing_position,
        "profit_lock_never_armed_weak_hwm": weak_hwm_never_armed,
        "staleness_confirmed": staleness_confirmed,
        "exit_non_closure_confirmed": exit_non_closure_confirmed,
        "diagnostic_flags": diagnostic_flags,
        "continue_blind_collection_allowed": continue_blind_collection_allowed,
        "next_step_allowed": next_step_allowed,
        "parameter_change_applied": False,
        "strategy_logic_changed": False,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "paper_only": True,
        "public_data_only": True,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "r60_14_review_passed": True,
        "blocker_summary": [],
    }
    return report


def run(memory_dir: Path = DEFAULT_MEMORY_DIR, overwrite: bool = True, progress: bool = False) -> dict[str, Any]:
    memory_dir = Path(memory_dir)
    memory_dir.mkdir(parents=True, exist_ok=True)
    report = build_staleness_diagnostic(memory_dir)
    out = memory_dir / REPORT_NAME
    if out.exists() and not overwrite:
        raise FileExistsError(out)
    out.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    if progress:
        print(json.dumps(report, indent=2, sort_keys=True))
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--memory-dir", default=str(DEFAULT_MEMORY_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    run(memory_dir=Path(args.memory_dir), overwrite=True if args.overwrite else True, progress=args.progress)


if __name__ == "__main__":
    main()
