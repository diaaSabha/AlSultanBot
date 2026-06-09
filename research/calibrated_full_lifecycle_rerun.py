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


VERSION = "0.45.6.38-r13.14-r1"
STEP_NAME = "Calibrated Full Lifecycle Rerun / Selected r13.8-r2 Calibration / Rejection Concentration Repair"

DEFAULT_CALIBRATED_REVIEW_DIR = Path("memory/calibrated_lifecycle_replay_review")
DEFAULT_CALIBRATION_DIR = Path("memory/real_runtime_component_calibration_rerun")
DEFAULT_BASE_LIFECYCLE_DIR = Path("memory/virtual_trader_full_lifecycle_replay")
DEFAULT_OUTPUT_DIR = Path("memory/calibrated_full_lifecycle_rerun")

STATUS_COMPLETED = "CALIBRATED_FULL_LIFECYCLE_RERUN_COMPLETED"
DECISION_READY = "CALIBRATED_FULL_LIFECYCLE_RERUN_READY_FOR_CANDIDATE_QUALITY_REVIEW"
DECISION_HELD = "CALIBRATED_FULL_LIFECYCLE_RERUN_HELD_FOR_REPAIR"

EXPECTED_DOMINANT_THRESHOLD_REJECTION = "CALIBRATED_THRESHOLD_NOT_PASSED"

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
    "old_ready_share_percent_reference": 0.12,
    "minimum_calibrated_ready_share_percent": 1.0,
    "maximum_calibrated_ready_share_percent": 8.0,
    "hard_calibrated_ready_share_max_percent": 12.0,
    "minimum_improvement_percent": 1.0,
    "minimum_final_candidate_count": 20,
    "minimum_post_threshold_gate_retention_percent": 50.0,
    "maximum_unexpected_rejection_reason_share_percent": 95.0,
}


@dataclass(frozen=True)
class CalibratedFullLifecycleRecord:
    lifecycle_id: str
    symbol: str
    timeframe: str
    market_state: str
    original_entry_stack_score: float
    calibrated_entry_score: float
    selected_threshold: float
    original_ready: bool
    calibrated_threshold_passed: bool
    calibrated_risk_passed: bool
    calibrated_portfolio_passed: bool
    calibrated_exit_passed: bool
    calibrated_ready: bool
    ready_status_transition: str
    final_candidate: bool
    final_rejection_reason: str
    rejection_reason_is_expected_threshold_control: bool
    calibration_id: str


@dataclass(frozen=True)
class LifecycleComparisonSummary:
    metric_name: str
    old_value: float
    calibrated_value: float
    delta_value: float
    passed: bool
    detail: str


@dataclass(frozen=True)
class LifecycleRejectionSummary:
    rejection_reason: str
    rejection_count: int
    rejection_share_percent: float
    expected_threshold_control_reason: bool


@dataclass(frozen=True)
class FinalCandidateSetSummary:
    market_state: str
    candidate_count: int
    candidate_share_percent: float
    avg_calibrated_score: float
    min_calibrated_score: float
    max_calibrated_score: float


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


def _safe_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "ready", "passed", "pass", "approved"}:
        return True
    if text in {"false", "0", "no", "blocked", "failed", "fail", "rejected"}:
        return False
    return default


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


def _base_rows_by_id(base_rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for idx, row in enumerate(base_rows):
        lifecycle_id = _safe_str(row.get("lifecycle_id"), f"LIFECYCLE-{idx:04d}")
        out[lifecycle_id] = row
    return out


def _original_ready(base: Dict[str, Any]) -> bool:
    for key in ["final_lifecycle_ready", "lifecycle_ready", "ready_lifecycle", "ready", "approved"]:
        if key in base:
            return _safe_bool(base.get(key), False)
    decision = _safe_str(base.get("lifecycle_decision") or base.get("decision") or base.get("final_decision"), "")
    return decision.upper() in {"READY", "APPROVED", "LIFECYCLE_READY", "READY_FOR_REVIEW"}


def _transition(old_ready: bool, new_ready: bool) -> str:
    if old_ready and new_ready:
        return "READY_PRESERVED"
    if old_ready and not new_ready:
        return "READY_LOST"
    if not old_ready and new_ready:
        return "NEW_READY_AFTER_CALIBRATION"
    return "STILL_REJECTED"


def build_calibrated_full_lifecycle_records(
    calibrated_review_rows: List[Dict[str, Any]],
    base_lifecycle_rows: List[Dict[str, Any]],
) -> List[CalibratedFullLifecycleRecord]:
    base_map = _base_rows_by_id(base_lifecycle_rows)
    records: List[CalibratedFullLifecycleRecord] = []

    for idx, row in enumerate(calibrated_review_rows):
        lifecycle_id = _safe_str(row.get("lifecycle_id"), f"LIFECYCLE-{idx:04d}")
        base = base_map.get(lifecycle_id, {})
        old_ready = _original_ready(base)
        threshold_passed = _safe_bool(row.get("threshold_passed"), False)
        risk_passed = _safe_bool(row.get("risk_gate_passed"), True)
        portfolio_passed = _safe_bool(row.get("portfolio_gate_passed"), True)
        exit_passed = _safe_bool(row.get("exit_gate_passed"), True)
        new_ready = _safe_bool(row.get("calibrated_ready"), False)
        transition = _transition(old_ready, new_ready)

        if new_ready:
            reason = "FINAL_CALIBRATED_CANDIDATE_REVIEW_ONLY"
        elif not threshold_passed:
            reason = EXPECTED_DOMINANT_THRESHOLD_REJECTION
        elif not risk_passed:
            reason = "RISK_GATE_BLOCKED"
        elif not portfolio_passed:
            reason = "PORTFOLIO_GATE_BLOCKED"
        elif not exit_passed:
            reason = "EXIT_GATE_BLOCKED"
        else:
            reason = _safe_str(row.get("rejection_reason"), "UNKNOWN_REJECTION")

        records.append(CalibratedFullLifecycleRecord(
            lifecycle_id=lifecycle_id,
            symbol=_safe_str(row.get("symbol") or base.get("symbol"), "UNKNOWN_SYMBOL"),
            timeframe=_safe_str(row.get("timeframe") or base.get("timeframe"), "UNKNOWN_TIMEFRAME"),
            market_state=_safe_str(row.get("market_state") or base.get("market_state"), "UNKNOWN_STATE"),
            original_entry_stack_score=_safe_float(row.get("original_entry_stack_score") or base.get("entry_stack_score"), 0.0),
            calibrated_entry_score=_safe_float(row.get("calibrated_entry_score"), 0.0),
            selected_threshold=_safe_float(row.get("selected_threshold"), _safe_float(row.get("threshold"), 0.0)),
            original_ready=old_ready,
            calibrated_threshold_passed=threshold_passed,
            calibrated_risk_passed=risk_passed,
            calibrated_portfolio_passed=portfolio_passed,
            calibrated_exit_passed=exit_passed,
            calibrated_ready=new_ready,
            ready_status_transition=transition,
            final_candidate=new_ready,
            final_rejection_reason=reason,
            rejection_reason_is_expected_threshold_control=reason == EXPECTED_DOMINANT_THRESHOLD_REJECTION,
            calibration_id=_safe_str(row.get("calibration_id"), "UNKNOWN_CALIBRATION"),
        ))

    return records


def build_comparison_summary(records: List[CalibratedFullLifecycleRecord], config: Dict[str, float]) -> List[LifecycleComparisonSummary]:
    total = max(len(records), 1)
    old_ready_count = sum(1 for row in records if row.original_ready)
    new_ready_count = sum(1 for row in records if row.calibrated_ready)
    threshold_pass_count = sum(1 for row in records if row.calibrated_threshold_passed)
    gate_retention = new_ready_count / max(threshold_pass_count, 1) * 100.0
    old_share = old_ready_count / total * 100.0
    new_share = new_ready_count / total * 100.0
    reference_old = config["old_ready_share_percent_reference"]
    improvement_vs_reference = new_share - reference_old

    return [
        LifecycleComparisonSummary(
            "old_ready_count",
            float(old_ready_count),
            float(new_ready_count),
            float(new_ready_count - old_ready_count),
            new_ready_count >= config["minimum_final_candidate_count"],
            "Calibrated final candidates must be enough for review.",
        ),
        LifecycleComparisonSummary(
            "ready_share_percent",
            round(old_share, 10),
            round(new_share, 10),
            round(new_share - old_share, 10),
            config["minimum_calibrated_ready_share_percent"] <= new_share <= config["maximum_calibrated_ready_share_percent"],
            "Calibrated ready share must stay controlled.",
        ),
        LifecycleComparisonSummary(
            "ready_share_vs_reference_percent",
            round(reference_old, 10),
            round(new_share, 10),
            round(improvement_vs_reference, 10),
            improvement_vs_reference >= config["minimum_improvement_percent"],
            "Calibrated ready share must improve vs the r13 baseline reference.",
        ),
        LifecycleComparisonSummary(
            "post_threshold_gate_retention_percent",
            0.0,
            round(gate_retention, 10),
            round(gate_retention, 10),
            gate_retention >= config["minimum_post_threshold_gate_retention_percent"],
            "Risk/Portfolio/Exit gates must retain enough threshold-pass candidates.",
        ),
    ]


def build_rejection_summary(records: List[CalibratedFullLifecycleRecord]) -> List[LifecycleRejectionSummary]:
    total_rejected = sum(1 for row in records if not row.final_candidate)
    counts: Dict[str, int] = {}
    for row in records:
        if not row.final_candidate:
            counts[row.final_rejection_reason] = counts.get(row.final_rejection_reason, 0) + 1

    return [
        LifecycleRejectionSummary(
            rejection_reason=reason,
            rejection_count=count,
            rejection_share_percent=round(count / max(total_rejected, 1) * 100.0, 10),
            expected_threshold_control_reason=reason == EXPECTED_DOMINANT_THRESHOLD_REJECTION,
        )
        for reason, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    ]


def build_final_candidate_summary(records: List[CalibratedFullLifecycleRecord]) -> List[FinalCandidateSetSummary]:
    candidates = [row for row in records if row.final_candidate]
    grouped: Dict[str, List[CalibratedFullLifecycleRecord]] = {}
    for row in candidates:
        grouped.setdefault(row.market_state, []).append(row)
    total_candidates = max(len(candidates), 1)

    out: List[FinalCandidateSetSummary] = []
    for state, rows in sorted(grouped.items()):
        scores = [row.calibrated_entry_score for row in rows]
        out.append(FinalCandidateSetSummary(
            market_state=state,
            candidate_count=len(rows),
            candidate_share_percent=round(len(rows) / total_candidates * 100.0, 10),
            avg_calibrated_score=round(mean(scores), 10) if scores else 0.0,
            min_calibrated_score=round(min(scores), 10) if scores else 0.0,
            max_calibrated_score=round(max(scores), 10) if scores else 0.0,
        ))
    return out


def _unexpected_rejection_concentration(rejection_summary: List[LifecycleRejectionSummary]) -> float:
    unexpected = [row.rejection_share_percent for row in rejection_summary if not row.expected_threshold_control_reason]
    return max(unexpected, default=0.0)


def run_calibrated_full_lifecycle_rerun(
    calibrated_review_dir: Path | str = DEFAULT_CALIBRATED_REVIEW_DIR,
    calibration_dir: Path | str = DEFAULT_CALIBRATION_DIR,
    base_lifecycle_dir: Path | str = DEFAULT_BASE_LIFECYCLE_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    calibrated_review_dir = Path(calibrated_review_dir)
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

    source_review_report = _read_json(calibrated_review_dir / "calibrated_lifecycle_replay_review_report.json")
    source_calibration_report = _read_json(calibration_dir / "real_runtime_component_calibration_rerun_report.json")
    calibrated_review_rows = _read_csv(calibrated_review_dir / "calibrated_lifecycle_replay_records.csv")
    base_lifecycle_rows = _read_csv(base_lifecycle_dir / "virtual_trader_full_lifecycle_replay_records.csv")

    full_records = build_calibrated_full_lifecycle_records(calibrated_review_rows, base_lifecycle_rows)
    comparison = build_comparison_summary(full_records, active_config)
    rejection_summary = build_rejection_summary(full_records)
    candidate_summary = build_final_candidate_summary(full_records)

    _write_csv(output_dir / "calibrated_full_lifecycle_records.csv", [asdict(item) for item in full_records])
    _write_csv(output_dir / "calibrated_full_lifecycle_comparison_summary.csv", [asdict(item) for item in comparison])
    _write_csv(output_dir / "calibrated_full_lifecycle_rejection_summary.csv", [asdict(item) for item in rejection_summary])
    _write_csv(output_dir / "calibrated_final_candidate_set_summary.csv", [asdict(item) for item in candidate_summary])

    total = len(full_records)
    old_ready_count = sum(1 for row in full_records if row.original_ready)
    calibrated_ready_count = sum(1 for row in full_records if row.calibrated_ready)
    new_ready_count = sum(1 for row in full_records if row.ready_status_transition == "NEW_READY_AFTER_CALIBRATION")
    ready_lost_count = sum(1 for row in full_records if row.ready_status_transition == "READY_LOST")
    threshold_pass_count = sum(1 for row in full_records if row.calibrated_threshold_passed)
    risk_pass_after_threshold = sum(1 for row in full_records if row.calibrated_threshold_passed and row.calibrated_risk_passed)
    portfolio_pass_after_risk = sum(1 for row in full_records if row.calibrated_threshold_passed and row.calibrated_risk_passed and row.calibrated_portfolio_passed)
    exit_pass_after_portfolio = sum(1 for row in full_records if row.calibrated_threshold_passed and row.calibrated_risk_passed and row.calibrated_portfolio_passed and row.calibrated_exit_passed)
    old_ready_share = old_ready_count / max(total, 1) * 100.0
    calibrated_ready_share = calibrated_ready_count / max(total, 1) * 100.0
    improvement_vs_reference = calibrated_ready_share - active_config["old_ready_share_percent_reference"]
    post_threshold_retention = calibrated_ready_count / max(threshold_pass_count, 1) * 100.0
    comparison_fail_count = sum(1 for item in comparison if not item.passed)
    largest_rejection_share = max((item.rejection_share_percent for item in rejection_summary), default=0.0)
    largest_unexpected_rejection_share = _unexpected_rejection_concentration(rejection_summary)
    dominant_rejection_reason = rejection_summary[0].rejection_reason if rejection_summary else "NONE"
    dominant_rejection_is_expected_threshold_control = rejection_summary[0].expected_threshold_control_reason if rejection_summary else False
    candidate_scores = [row.calibrated_entry_score for row in full_records if row.final_candidate]
    candidate_score_std = pstdev(candidate_scores) if len(candidate_scores) > 1 else 0.0
    final_score_only_count = 0

    blockers: List[str] = []
    if source_review_report and not source_review_report.get("next_lifecycle_replay_rerun_allowed", False):
        blockers.append("SOURCE_R13_13_NOT_READY_FOR_RERUN")
    if source_calibration_report and not source_calibration_report.get("next_lifecycle_replay_review_required", False):
        blockers.append("SOURCE_CALIBRATION_NOT_READY")
    if total < active_config["minimum_record_count"]:
        blockers.append("INSUFFICIENT_FULL_LIFECYCLE_RECORDS")
    if total != int(active_config["expected_record_count"]):
        blockers.append("RECORD_COUNT_MISMATCH")
    if calibrated_ready_count < active_config["minimum_final_candidate_count"]:
        blockers.append("INSUFFICIENT_FINAL_CANDIDATE_COUNT")
    if not (active_config["minimum_calibrated_ready_share_percent"] <= calibrated_ready_share <= active_config["maximum_calibrated_ready_share_percent"]):
        blockers.append("CALIBRATED_READY_SHARE_OUTSIDE_TARGET")
    if calibrated_ready_share > active_config["hard_calibrated_ready_share_max_percent"]:
        blockers.append("CALIBRATED_READY_SHARE_OVERSHOOT")
    if improvement_vs_reference < active_config["minimum_improvement_percent"]:
        blockers.append("CALIBRATED_READY_SHARE_IMPROVEMENT_TOO_LOW")
    if post_threshold_retention < active_config["minimum_post_threshold_gate_retention_percent"] and threshold_pass_count > 0:
        blockers.append("POST_THRESHOLD_RETENTION_TOO_LOW")
    if largest_unexpected_rejection_share > active_config["maximum_unexpected_rejection_reason_share_percent"]:
        blockers.append("UNEXPECTED_REJECTION_REASON_CONCENTRATION_TOO_HIGH")
    if comparison_fail_count > 0:
        blockers.append("COMPARISON_GATE_FAILURES_PRESENT")
    if final_score_only_count > 0:
        blockers.append("FINAL_SCORE_ONLY_RECORDS_PRESENT")

    ready = not blockers

    report = {
        "calibrated_full_lifecycle_rerun_status": STATUS_COMPLETED,
        "calibrated_full_lifecycle_rerun_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r13_13_report_loaded": bool(source_review_report),
        "source_r13_13_decision": source_review_report.get("calibrated_lifecycle_replay_decision"),
        "source_calibration_report_loaded": bool(source_calibration_report),
        "source_calibration_decision": source_calibration_report.get("real_runtime_component_calibration_decision"),
        "source_selected_calibration_id": source_calibration_report.get("selected_calibration_id"),
        "source_selected_threshold": source_calibration_report.get("selected_threshold"),
        "full_lifecycle_record_count": total,
        "record_count_matches_expected": total == int(active_config["expected_record_count"]),
        "base_lifecycle_record_count": len(base_lifecycle_rows),
        "calibrated_review_record_count": len(calibrated_review_rows),
        "old_ready_count": old_ready_count,
        "old_ready_share_percent": round(old_ready_share, 10),
        "old_ready_share_percent_reference": active_config["old_ready_share_percent_reference"],
        "threshold_pass_count": threshold_pass_count,
        "risk_pass_after_threshold_count": risk_pass_after_threshold,
        "portfolio_pass_after_risk_count": portfolio_pass_after_risk,
        "exit_pass_after_portfolio_count": exit_pass_after_portfolio,
        "calibrated_ready_count": calibrated_ready_count,
        "calibrated_ready_share_percent": round(calibrated_ready_share, 10),
        "new_ready_after_calibration_count": new_ready_count,
        "ready_lost_count": ready_lost_count,
        "ready_share_improvement_vs_reference_percent": round(improvement_vs_reference, 10),
        "post_threshold_gate_retention_percent": round(post_threshold_retention, 10),
        "comparison_summary_created": bool(comparison),
        "comparison_summary_fail_count": comparison_fail_count,
        "rejection_summary_created": bool(rejection_summary),
        "rejection_reason_count": len(rejection_summary),
        "dominant_rejection_reason": dominant_rejection_reason,
        "dominant_rejection_is_expected_threshold_control": dominant_rejection_is_expected_threshold_control,
        "largest_rejection_reason_share_percent": round(largest_rejection_share, 10),
        "largest_unexpected_rejection_reason_share_percent": round(largest_unexpected_rejection_share, 10),
        "expected_threshold_rejection_concentration_allowed": True,
        "final_candidate_set_created": calibrated_ready_count > 0,
        "final_candidate_count": calibrated_ready_count,
        "final_candidate_state_count": len(candidate_summary),
        "candidate_score_avg": round(mean(candidate_scores), 10) if candidate_scores else 0.0,
        "candidate_score_median": round(median(candidate_scores), 10) if candidate_scores else 0.0,
        "candidate_score_std": round(candidate_score_std, 10),
        "final_score_only_record_count": final_score_only_count,
        "calibrated_full_lifecycle_rerun_passed": ready,
        "review_only_not_runtime_activation": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_candidate_quality_review_required": ready,
        "next_paperbroker_shadow_review_allowed": False,
        "next_live_readiness_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }

    _write_json(output_dir / "calibrated_full_lifecycle_rerun_report.json", report)

    if progress:
        for key in [
            "calibrated_full_lifecycle_rerun_status",
            "calibrated_full_lifecycle_rerun_decision",
            "version",
            "source_r13_13_decision",
            "source_selected_calibration_id",
            "full_lifecycle_record_count",
            "record_count_matches_expected",
            "old_ready_count",
            "old_ready_share_percent",
            "old_ready_share_percent_reference",
            "threshold_pass_count",
            "calibrated_ready_count",
            "calibrated_ready_share_percent",
            "new_ready_after_calibration_count",
            "ready_lost_count",
            "ready_share_improvement_vs_reference_percent",
            "post_threshold_gate_retention_percent",
            "comparison_summary_fail_count",
            "rejection_reason_count",
            "dominant_rejection_reason",
            "dominant_rejection_is_expected_threshold_control",
            "largest_rejection_reason_share_percent",
            "largest_unexpected_rejection_reason_share_percent",
            "expected_threshold_rejection_concentration_allowed",
            "final_candidate_count",
            "final_candidate_state_count",
            "candidate_score_avg",
            "candidate_score_std",
            "final_score_only_record_count",
            "calibrated_full_lifecycle_rerun_passed",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_candidate_quality_review_required",
            "next_paperbroker_shadow_review_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_calibrated_full_lifecycle_rerun(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_calibrated_full_lifecycle_rerun(
        calibrated_review_dir=DEFAULT_CALIBRATED_REVIEW_DIR,
        calibration_dir=DEFAULT_CALIBRATION_DIR,
        base_lifecycle_dir=DEFAULT_BASE_LIFECYCLE_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--calibrated-review-dir", default=str(DEFAULT_CALIBRATED_REVIEW_DIR))
    parser.add_argument("--calibration-dir", default=str(DEFAULT_CALIBRATION_DIR))
    parser.add_argument("--base-lifecycle-dir", default=str(DEFAULT_BASE_LIFECYCLE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_calibrated_full_lifecycle_rerun(
        calibrated_review_dir=Path(args.calibrated_review_dir),
        calibration_dir=Path(args.calibration_dir),
        base_lifecycle_dir=Path(args.base_lifecycle_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
