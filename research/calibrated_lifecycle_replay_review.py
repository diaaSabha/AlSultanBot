from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.37-r13.13"
STEP_NAME = "Calibrated Lifecycle Replay Review / Selected r13.8-r2 Calibration"

DEFAULT_CALIBRATION_DIR = Path("memory/real_runtime_component_calibration_rerun")
DEFAULT_BASE_LIFECYCLE_DIR = Path("memory/virtual_trader_full_lifecycle_replay")
DEFAULT_OUTPUT_DIR = Path("memory/calibrated_lifecycle_replay_review")

STATUS_COMPLETED = "CALIBRATED_LIFECYCLE_REPLAY_REVIEW_COMPLETED"
DECISION_READY = "CALIBRATED_LIFECYCLE_REPLAY_REVIEW_READY_FOR_NEXT_REVIEW"
DECISION_HELD = "CALIBRATED_LIFECYCLE_REPLAY_REVIEW_HELD_FOR_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "paper_execution_enabled": False,
    "paper_order_request_created": False,
    "market_close_order_created": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading_enabled": False,
    "api_key_required": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "network_used": False,
    "leverage_activation_allowed": False,
    "paperbroker_activation_allowed": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

DEFAULT_CONFIG = {
    "expected_record_count": 5000,
    "minimum_record_count": 100,
    "minimum_ready_share_percent": 1.0,
    "maximum_ready_share_percent": 8.0,
    "hard_ready_share_max_percent": 12.0,
    "minimum_improvement_vs_old_ready_share_percent": 1.0,
    "old_ready_share_percent_reference": 0.12,
    "minimum_threshold_pass_count": 20,
    "minimum_gate_retention_percent": 50.0,
}


@dataclass(frozen=True)
class CalibratedLifecycleRecord:
    lifecycle_id: str
    symbol: str
    timeframe: str
    market_state: str
    original_entry_stack_score: float
    calibrated_entry_score: float
    selected_threshold: float
    threshold_passed: bool
    risk_gate_passed: bool
    portfolio_gate_passed: bool
    exit_gate_passed: bool
    calibrated_ready: bool
    rejection_reason: str
    calibration_id: str


@dataclass(frozen=True)
class CalibratedLifecycleSummaryByState:
    market_state: str
    record_count: int
    threshold_pass_count: int
    calibrated_ready_count: int
    threshold_pass_share_percent: float
    ready_share_percent: float


@dataclass(frozen=True)
class CalibratedLifecycleGateSummary:
    gate_name: str
    pass_count: int
    fail_count: int
    pass_share_percent: float


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        out = float(value)
        if math.isnan(out) or math.isinf(out):
            return default
        return out
    except Exception:
        return default


def _safe_str(value: Any, default: str = "UNKNOWN") -> str:
    if value is None:
        return default
    out = str(value).strip()
    return out if out else default


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _read_csv(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _bool_from_row(row: Dict[str, Any], keys: List[str], default: bool = True) -> bool:
    for key in keys:
        if key in row:
            value = str(row.get(key)).strip().lower()
            if value in {"true", "1", "yes", "pass", "passed", "ready", "approved"}:
                return True
            if value in {"false", "0", "no", "fail", "failed", "blocked", "rejected"}:
                return False
    return default


def _base_rows_by_lifecycle(base_lifecycle_dir: Path) -> Dict[str, Dict[str, Any]]:
    rows = _read_csv(base_lifecycle_dir / "virtual_trader_full_lifecycle_replay_records.csv")
    out: Dict[str, Dict[str, Any]] = {}
    for idx, row in enumerate(rows):
        lifecycle_id = _safe_str(row.get("lifecycle_id"), f"LIFECYCLE-{idx:04d}")
        out[lifecycle_id] = row
    return out


def _risk_gate(row: Dict[str, Any], base: Dict[str, Any]) -> bool:
    return _bool_from_row(row, ["risk_gate_passed", "risk_passed", "risk_decision_passed"], _bool_from_row(base, ["risk_gate_passed", "risk_passed", "risk_decision_passed"], True))


def _portfolio_gate(row: Dict[str, Any], base: Dict[str, Any]) -> bool:
    return _bool_from_row(row, ["portfolio_gate_passed", "portfolio_passed", "portfolio_guard_passed"], _bool_from_row(base, ["portfolio_gate_passed", "portfolio_passed", "portfolio_guard_passed"], True))


def _exit_gate(row: Dict[str, Any], base: Dict[str, Any]) -> bool:
    return _bool_from_row(row, ["exit_gate_passed", "exit_passed", "exit_contract_passed"], _bool_from_row(base, ["exit_gate_passed", "exit_passed", "exit_contract_passed"], True))


def build_calibrated_lifecycle_records(
    calibrated_rows: List[Dict[str, Any]],
    base_rows: Dict[str, Dict[str, Any]],
) -> List[CalibratedLifecycleRecord]:
    records: List[CalibratedLifecycleRecord] = []
    for idx, row in enumerate(calibrated_rows):
        lifecycle_id = _safe_str(row.get("lifecycle_id"), f"LIFECYCLE-{idx:04d}")
        base = base_rows.get(lifecycle_id, {})
        threshold_passed = str(row.get("above_threshold", "")).strip().lower() == "true"
        risk_passed = _risk_gate(row, base)
        portfolio_passed = _portfolio_gate(row, base)
        exit_passed = _exit_gate(row, base)
        ready = threshold_passed and risk_passed and portfolio_passed and exit_passed

        if ready:
            reason = "READY_AFTER_CALIBRATION_REVIEW_ONLY"
        elif not threshold_passed:
            reason = "CALIBRATED_THRESHOLD_NOT_PASSED"
        elif not risk_passed:
            reason = "RISK_GATE_BLOCKED"
        elif not portfolio_passed:
            reason = "PORTFOLIO_GATE_BLOCKED"
        elif not exit_passed:
            reason = "EXIT_GATE_BLOCKED"
        else:
            reason = "UNKNOWN_BLOCK"

        records.append(CalibratedLifecycleRecord(
            lifecycle_id=lifecycle_id,
            symbol=_safe_str(row.get("symbol") or base.get("symbol"), "UNKNOWN_SYMBOL"),
            timeframe=_safe_str(row.get("timeframe") or base.get("timeframe"), "UNKNOWN_TIMEFRAME"),
            market_state=_safe_str(row.get("market_state") or base.get("market_state"), "UNKNOWN_STATE"),
            original_entry_stack_score=_safe_float(row.get("original_entry_stack_score") or base.get("entry_stack_score"), 0.0),
            calibrated_entry_score=_safe_float(row.get("calibrated_entry_score"), 0.0),
            selected_threshold=_safe_float(row.get("threshold"), 0.0),
            threshold_passed=threshold_passed,
            risk_gate_passed=risk_passed,
            portfolio_gate_passed=portfolio_passed,
            exit_gate_passed=exit_passed,
            calibrated_ready=ready,
            rejection_reason=reason,
            calibration_id=_safe_str(row.get("calibration_id"), "UNKNOWN_CALIBRATION"),
        ))
    return records


def build_state_summary(records: List[CalibratedLifecycleRecord]) -> List[CalibratedLifecycleSummaryByState]:
    grouped: Dict[str, List[CalibratedLifecycleRecord]] = {}
    for record in records:
        grouped.setdefault(record.market_state, []).append(record)

    out: List[CalibratedLifecycleSummaryByState] = []
    for state, rows in sorted(grouped.items()):
        total = len(rows)
        threshold_count = sum(1 for row in rows if row.threshold_passed)
        ready_count = sum(1 for row in rows if row.calibrated_ready)
        out.append(CalibratedLifecycleSummaryByState(
            market_state=state,
            record_count=total,
            threshold_pass_count=threshold_count,
            calibrated_ready_count=ready_count,
            threshold_pass_share_percent=round(threshold_count / max(total, 1) * 100.0, 10),
            ready_share_percent=round(ready_count / max(total, 1) * 100.0, 10),
        ))
    return out


def build_gate_summary(records: List[CalibratedLifecycleRecord]) -> List[CalibratedLifecycleGateSummary]:
    gates = [
        ("threshold_gate", [row.threshold_passed for row in records]),
        ("risk_gate", [row.risk_gate_passed for row in records if row.threshold_passed]),
        ("portfolio_gate", [row.portfolio_gate_passed for row in records if row.threshold_passed and row.risk_gate_passed]),
        ("exit_gate", [row.exit_gate_passed for row in records if row.threshold_passed and row.risk_gate_passed and row.portfolio_gate_passed]),
        ("final_calibrated_ready", [row.calibrated_ready for row in records]),
    ]
    out: List[CalibratedLifecycleGateSummary] = []
    for name, values in gates:
        passed = sum(1 for value in values if value)
        failed = len(values) - passed
        out.append(CalibratedLifecycleGateSummary(
            gate_name=name,
            pass_count=passed,
            fail_count=failed,
            pass_share_percent=round(passed / max(len(values), 1) * 100.0, 10),
        ))
    return out


def run_calibrated_lifecycle_replay_review(
    calibration_dir: Path | str = DEFAULT_CALIBRATION_DIR,
    base_lifecycle_dir: Path | str = DEFAULT_BASE_LIFECYCLE_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    calibration_dir = Path(calibration_dir)
    base_lifecycle_dir = Path(base_lifecycle_dir)
    output_dir = Path(output_dir)

    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    active_config = dict(DEFAULT_CONFIG)
    if config:
        for key, value in config.items():
            if key in active_config:
                active_config[key] = _safe_float(value, active_config[key])

    calibration_report = _read_json(calibration_dir / "real_runtime_component_calibration_rerun_report.json")
    calibrated_rows = _read_csv(calibration_dir / "real_runtime_component_calibrated_scores.csv")
    base_rows = _base_rows_by_lifecycle(base_lifecycle_dir)

    lifecycle_records = build_calibrated_lifecycle_records(calibrated_rows, base_rows)
    state_summary = build_state_summary(lifecycle_records)
    gate_summary = build_gate_summary(lifecycle_records)

    _write_csv(output_dir / "calibrated_lifecycle_replay_records.csv", [asdict(item) for item in lifecycle_records])
    _write_csv(output_dir / "calibrated_lifecycle_state_summary.csv", [asdict(item) for item in state_summary])
    _write_csv(output_dir / "calibrated_lifecycle_gate_summary.csv", [asdict(item) for item in gate_summary])

    total = len(lifecycle_records)
    threshold_count = sum(1 for item in lifecycle_records if item.threshold_passed)
    ready_count = sum(1 for item in lifecycle_records if item.calibrated_ready)
    risk_pass_after_threshold = sum(1 for item in lifecycle_records if item.threshold_passed and item.risk_gate_passed)
    portfolio_pass_after_risk = sum(1 for item in lifecycle_records if item.threshold_passed and item.risk_gate_passed and item.portfolio_gate_passed)
    exit_pass_after_portfolio = sum(1 for item in lifecycle_records if item.threshold_passed and item.risk_gate_passed and item.portfolio_gate_passed and item.exit_gate_passed)
    final_score_only_count = sum(1 for row in calibrated_rows if str(row.get("final_score_only_record", "")).lower() == "true")

    threshold_share = threshold_count / max(total, 1) * 100.0
    ready_share = ready_count / max(total, 1) * 100.0
    improvement = ready_share - active_config["old_ready_share_percent_reference"]
    gate_retention = ready_count / max(threshold_count, 1) * 100.0

    calibrated_scores = [_safe_float(item.calibrated_entry_score, 0.0) for item in lifecycle_records]
    score_mean = round(mean(calibrated_scores), 10) if calibrated_scores else 0.0
    score_median = round(median(calibrated_scores), 10) if calibrated_scores else 0.0
    score_std = round(pstdev(calibrated_scores), 10) if len(calibrated_scores) > 1 else 0.0

    blockers: List[str] = []
    if calibration_report and not calibration_report.get("next_lifecycle_replay_review_required", False):
        blockers.append("SOURCE_CALIBRATION_NOT_READY_FOR_LIFECYCLE_REVIEW")
    if total < active_config["minimum_record_count"]:
        blockers.append("INSUFFICIENT_CALIBRATED_SCORE_RECORDS")
    if total != int(active_config["expected_record_count"]):
        blockers.append("RECORD_COUNT_MISMATCH")
    if threshold_count < active_config["minimum_threshold_pass_count"]:
        blockers.append("INSUFFICIENT_THRESHOLD_PASS_COUNT")
    if not (active_config["minimum_ready_share_percent"] <= ready_share <= active_config["maximum_ready_share_percent"]):
        blockers.append("READY_SHARE_OUTSIDE_TARGET_RANGE")
    if ready_share > active_config["hard_ready_share_max_percent"]:
        blockers.append("READY_SHARE_OVERSHOOT_HARD_LIMIT")
    if improvement < active_config["minimum_improvement_vs_old_ready_share_percent"]:
        blockers.append("READY_SHARE_IMPROVEMENT_TOO_LOW")
    if gate_retention < active_config["minimum_gate_retention_percent"] and threshold_count > 0:
        blockers.append("POST_THRESHOLD_GATE_RETENTION_TOO_LOW")
    if final_score_only_count > 0:
        blockers.append("FINAL_SCORE_ONLY_RECORDS_PRESENT")

    ready = not blockers

    report = {
        "calibrated_lifecycle_replay_status": STATUS_COMPLETED,
        "calibrated_lifecycle_replay_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_calibration_report_loaded": bool(calibration_report),
        "source_calibration_decision": calibration_report.get("real_runtime_component_calibration_decision"),
        "source_selected_calibration_id": calibration_report.get("selected_calibration_id"),
        "source_selected_threshold": calibration_report.get("selected_threshold"),
        "source_selected_above_threshold_share_percent": calibration_report.get("selected_above_threshold_share_percent"),
        "lifecycle_record_count": total,
        "record_count_matches_expected": total == int(active_config["expected_record_count"]),
        "calibrated_lifecycle_records_created": bool(lifecycle_records),
        "state_summary_created": bool(state_summary),
        "state_summary_count": len(state_summary),
        "gate_summary_created": bool(gate_summary),
        "threshold_pass_count": threshold_count,
        "threshold_pass_share_percent": round(threshold_share, 10),
        "risk_pass_after_threshold_count": risk_pass_after_threshold,
        "portfolio_pass_after_risk_count": portfolio_pass_after_risk,
        "exit_pass_after_portfolio_count": exit_pass_after_portfolio,
        "calibrated_ready_count": ready_count,
        "calibrated_ready_share_percent": round(ready_share, 10),
        "old_ready_share_percent_reference": active_config["old_ready_share_percent_reference"],
        "ready_share_improvement_percent": round(improvement, 10),
        "post_threshold_gate_retention_percent": round(gate_retention, 10),
        "final_score_only_record_count": final_score_only_count,
        "calibrated_score_mean": score_mean,
        "calibrated_score_median": score_median,
        "calibrated_score_std": score_std,
        "ready_share_target_passed": active_config["minimum_ready_share_percent"] <= ready_share <= active_config["maximum_ready_share_percent"],
        "ready_share_hard_limit_passed": ready_share <= active_config["hard_ready_share_max_percent"],
        "improvement_vs_old_ready_share_passed": improvement >= active_config["minimum_improvement_vs_old_ready_share_percent"],
        "post_threshold_gate_retention_passed": gate_retention >= active_config["minimum_gate_retention_percent"] if threshold_count > 0 else False,
        "calibrated_lifecycle_replay_passed": ready,
        "review_only_not_runtime_activation": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_lifecycle_replay_rerun_allowed": ready,
        "next_paperbroker_shadow_review_allowed": False,
        "next_live_readiness_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }

    _write_json(output_dir / "calibrated_lifecycle_replay_review_report.json", report)

    if progress:
        for key in [
            "calibrated_lifecycle_replay_status",
            "calibrated_lifecycle_replay_decision",
            "version",
            "source_calibration_decision",
            "source_selected_calibration_id",
            "source_selected_threshold",
            "lifecycle_record_count",
            "record_count_matches_expected",
            "threshold_pass_count",
            "threshold_pass_share_percent",
            "calibrated_ready_count",
            "calibrated_ready_share_percent",
            "old_ready_share_percent_reference",
            "ready_share_improvement_percent",
            "post_threshold_gate_retention_percent",
            "final_score_only_record_count",
            "calibrated_score_std",
            "ready_share_target_passed",
            "ready_share_hard_limit_passed",
            "improvement_vs_old_ready_share_passed",
            "post_threshold_gate_retention_passed",
            "calibrated_lifecycle_replay_passed",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_lifecycle_replay_rerun_allowed",
            "next_paperbroker_shadow_review_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_calibrated_lifecycle_replay_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_calibrated_lifecycle_replay_review(
        calibration_dir=DEFAULT_CALIBRATION_DIR,
        base_lifecycle_dir=DEFAULT_BASE_LIFECYCLE_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--calibration-dir", default=str(DEFAULT_CALIBRATION_DIR))
    parser.add_argument("--base-lifecycle-dir", default=str(DEFAULT_BASE_LIFECYCLE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_calibrated_lifecycle_replay_review(
        calibration_dir=Path(args.calibration_dir),
        base_lifecycle_dir=Path(args.base_lifecycle_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
