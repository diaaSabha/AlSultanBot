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


VERSION = "0.45.6.39-r13.15"
STEP_NAME = "Final Candidate Quality Review / Calibrated Lifecycle Candidate Set"

DEFAULT_R13_14_DIR = Path("memory/calibrated_full_lifecycle_rerun")
DEFAULT_OUTPUT_DIR = Path("memory/final_candidate_quality_review")

STATUS_COMPLETED = "FINAL_CANDIDATE_QUALITY_REVIEW_COMPLETED"
DECISION_READY = "FINAL_CANDIDATE_QUALITY_REVIEW_READY_FOR_DIVERSIFICATION_OR_SHADOW_REVIEW"
DECISION_HELD = "FINAL_CANDIDATE_QUALITY_REVIEW_HELD_FOR_DIVERSIFICATION_REPAIR"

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
    "expected_full_record_count": 5000,
    "minimum_final_candidate_count": 20,
    "maximum_final_candidate_count": 500,
    "minimum_ready_share_percent": 1.0,
    "maximum_ready_share_percent": 8.0,
    "minimum_score_std": 0.005,
    "minimum_candidate_state_count": 1,
    "recommended_candidate_state_count": 2,
    "maximum_top_state_share_percent": 100.0,
    "maximum_top_symbol_share_percent": 50.0,
    "maximum_top_timeframe_share_percent": 80.0,
    "minimum_candidate_score_avg": 0.70,
}


@dataclass(frozen=True)
class CandidateQualityRecord:
    lifecycle_id: str
    symbol: str
    timeframe: str
    market_state: str
    calibrated_entry_score: float
    selected_threshold: float
    score_margin_above_threshold: float
    calibration_id: str
    candidate_quality_tier: str


@dataclass(frozen=True)
class CandidateDistributionRecord:
    dimension_name: str
    dimension_value: str
    candidate_count: int
    candidate_share_percent: float
    avg_score: float
    min_score: float
    max_score: float


@dataclass(frozen=True)
class CandidateQualityGate:
    gate_name: str
    passed: bool
    observed_value: float
    required_value: float
    detail: str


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


def _tier(score: float, threshold: float) -> str:
    margin = score - threshold
    if margin >= 0.06:
        return "HIGH_MARGIN_CANDIDATE"
    if margin >= 0.03:
        return "MEDIUM_MARGIN_CANDIDATE"
    return "LOW_MARGIN_CANDIDATE"


def build_candidate_quality_records(full_lifecycle_rows: List[Dict[str, Any]]) -> List[CandidateQualityRecord]:
    out: List[CandidateQualityRecord] = []
    for idx, row in enumerate(full_lifecycle_rows):
        if not _safe_bool(row.get("final_candidate"), False):
            continue
        score = _safe_float(row.get("calibrated_entry_score"), 0.0)
        threshold = _safe_float(row.get("selected_threshold"), 0.0)
        out.append(CandidateQualityRecord(
            lifecycle_id=_safe_str(row.get("lifecycle_id"), f"LIFECYCLE-{idx:04d}"),
            symbol=_safe_str(row.get("symbol"), "UNKNOWN_SYMBOL"),
            timeframe=_safe_str(row.get("timeframe"), "UNKNOWN_TIMEFRAME"),
            market_state=_safe_str(row.get("market_state"), "UNKNOWN_STATE"),
            calibrated_entry_score=round(score, 10),
            selected_threshold=round(threshold, 10),
            score_margin_above_threshold=round(score - threshold, 10),
            calibration_id=_safe_str(row.get("calibration_id"), "UNKNOWN_CALIBRATION"),
            candidate_quality_tier=_tier(score, threshold),
        ))
    return out


def _distribution(records: List[CandidateQualityRecord], dimension: str) -> List[CandidateDistributionRecord]:
    grouped: Dict[str, List[CandidateQualityRecord]] = {}
    for record in records:
        key = getattr(record, dimension)
        grouped.setdefault(key, []).append(record)

    total = max(len(records), 1)
    out: List[CandidateDistributionRecord] = []
    for value, rows in sorted(grouped.items(), key=lambda item: (-len(item[1]), item[0])):
        scores = [item.calibrated_entry_score for item in rows]
        out.append(CandidateDistributionRecord(
            dimension_name=dimension,
            dimension_value=value,
            candidate_count=len(rows),
            candidate_share_percent=round(len(rows) / total * 100.0, 10),
            avg_score=round(mean(scores), 10) if scores else 0.0,
            min_score=round(min(scores), 10) if scores else 0.0,
            max_score=round(max(scores), 10) if scores else 0.0,
        ))
    return out


def build_candidate_distribution(records: List[CandidateQualityRecord]) -> List[CandidateDistributionRecord]:
    out: List[CandidateDistributionRecord] = []
    for dimension in ["symbol", "timeframe", "market_state", "candidate_quality_tier"]:
        out.extend(_distribution(records, dimension))
    return out


def build_quality_gates(
    candidates: List[CandidateQualityRecord],
    full_lifecycle_count: int,
    config: Dict[str, float],
) -> List[CandidateQualityGate]:
    count = len(candidates)
    ready_share = count / max(full_lifecycle_count, 1) * 100.0
    scores = [item.calibrated_entry_score for item in candidates]
    avg_score = mean(scores) if scores else 0.0
    score_std = pstdev(scores) if len(scores) > 1 else 0.0

    state_dist = _distribution(candidates, "market_state")
    symbol_dist = _distribution(candidates, "symbol")
    timeframe_dist = _distribution(candidates, "timeframe")

    state_count = len(state_dist)
    top_state_share = state_dist[0].candidate_share_percent if state_dist else 0.0
    top_symbol_share = symbol_dist[0].candidate_share_percent if symbol_dist else 0.0
    top_timeframe_share = timeframe_dist[0].candidate_share_percent if timeframe_dist else 0.0

    return [
        CandidateQualityGate(
            "FINAL_CANDIDATE_COUNT_MIN",
            count >= config["minimum_final_candidate_count"],
            float(count),
            float(config["minimum_final_candidate_count"]),
            "Enough final candidates must exist before any next review.",
        ),
        CandidateQualityGate(
            "FINAL_CANDIDATE_COUNT_MAX",
            count <= config["maximum_final_candidate_count"],
            float(count),
            float(config["maximum_final_candidate_count"]),
            "Final candidates must not flood review capacity.",
        ),
        CandidateQualityGate(
            "READY_SHARE_MIN",
            ready_share >= config["minimum_ready_share_percent"],
            round(ready_share, 10),
            float(config["minimum_ready_share_percent"]),
            "Ready share must improve above the old low-share failure.",
        ),
        CandidateQualityGate(
            "READY_SHARE_MAX",
            ready_share <= config["maximum_ready_share_percent"],
            round(ready_share, 10),
            float(config["maximum_ready_share_percent"]),
            "Ready share must remain controlled.",
        ),
        CandidateQualityGate(
            "CANDIDATE_SCORE_AVG",
            avg_score >= config["minimum_candidate_score_avg"],
            round(avg_score, 10),
            float(config["minimum_candidate_score_avg"]),
            "Average candidate score should be above selected threshold with margin.",
        ),
        CandidateQualityGate(
            "CANDIDATE_SCORE_STD",
            score_std >= config["minimum_score_std"],
            round(score_std, 10),
            float(config["minimum_score_std"]),
            "Candidate scores should not be fully compressed.",
        ),
        CandidateQualityGate(
            "STATE_COVERAGE_MIN",
            state_count >= config["minimum_candidate_state_count"],
            float(state_count),
            float(config["minimum_candidate_state_count"]),
            "At least one market state must be represented.",
        ),
        CandidateQualityGate(
            "STATE_COVERAGE_RECOMMENDED",
            state_count >= config["recommended_candidate_state_count"],
            float(state_count),
            float(config["recommended_candidate_state_count"]),
            "Recommended diversification is at least two market states; fail is advisory unless configured downstream.",
        ),
        CandidateQualityGate(
            "TOP_STATE_CONCENTRATION",
            top_state_share <= config["maximum_top_state_share_percent"],
            round(top_state_share, 10),
            float(config["maximum_top_state_share_percent"]),
            "Top state concentration must stay under configured cap.",
        ),
        CandidateQualityGate(
            "TOP_SYMBOL_CONCENTRATION",
            top_symbol_share <= config["maximum_top_symbol_share_percent"],
            round(top_symbol_share, 10),
            float(config["maximum_top_symbol_share_percent"]),
            "Top symbol concentration must stay under configured cap.",
        ),
        CandidateQualityGate(
            "TOP_TIMEFRAME_CONCENTRATION",
            top_timeframe_share <= config["maximum_top_timeframe_share_percent"],
            round(top_timeframe_share, 10),
            float(config["maximum_top_timeframe_share_percent"]),
            "Top timeframe concentration must stay under configured cap.",
        ),
    ]


def run_final_candidate_quality_review(
    r13_14_dir: Path | str = DEFAULT_R13_14_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    r13_14_dir = Path(r13_14_dir)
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

    source_report = _read_json(r13_14_dir / "calibrated_full_lifecycle_rerun_report.json")
    full_rows = _read_csv(r13_14_dir / "calibrated_full_lifecycle_records.csv")
    candidates = build_candidate_quality_records(full_rows)
    distribution = build_candidate_distribution(candidates)
    gates = build_quality_gates(candidates, len(full_rows), active_config)

    _write_csv(output_dir / "final_candidate_quality_records.csv", [asdict(item) for item in candidates])
    _write_csv(output_dir / "final_candidate_distribution.csv", [asdict(item) for item in distribution])
    _write_csv(output_dir / "final_candidate_quality_gates.csv", [asdict(item) for item in gates])

    full_count = len(full_rows)
    candidate_count = len(candidates)
    ready_share = candidate_count / max(full_count, 1) * 100.0
    scores = [item.calibrated_entry_score for item in candidates]
    margins = [item.score_margin_above_threshold for item in candidates]

    state_dist = [row for row in distribution if row.dimension_name == "market_state"]
    symbol_dist = [row for row in distribution if row.dimension_name == "symbol"]
    timeframe_dist = [row for row in distribution if row.dimension_name == "timeframe"]
    tier_dist = [row for row in distribution if row.dimension_name == "candidate_quality_tier"]

    state_count = len(state_dist)
    symbol_count = len(symbol_dist)
    timeframe_count = len(timeframe_dist)
    top_state_share = state_dist[0].candidate_share_percent if state_dist else 0.0
    top_symbol_share = symbol_dist[0].candidate_share_percent if symbol_dist else 0.0
    top_timeframe_share = timeframe_dist[0].candidate_share_percent if timeframe_dist else 0.0
    dominant_state = state_dist[0].dimension_value if state_dist else "NONE"
    dominant_symbol = symbol_dist[0].dimension_value if symbol_dist else "NONE"
    dominant_timeframe = timeframe_dist[0].dimension_value if timeframe_dist else "NONE"

    hard_gate_names = {
        "FINAL_CANDIDATE_COUNT_MIN",
        "FINAL_CANDIDATE_COUNT_MAX",
        "READY_SHARE_MIN",
        "READY_SHARE_MAX",
        "CANDIDATE_SCORE_AVG",
        "CANDIDATE_SCORE_STD",
        "STATE_COVERAGE_MIN",
        "TOP_STATE_CONCENTRATION",
        "TOP_SYMBOL_CONCENTRATION",
        "TOP_TIMEFRAME_CONCENTRATION",
    }
    hard_gate_fail_count = sum(1 for gate in gates if gate.gate_name in hard_gate_names and not gate.passed)
    advisory_gate_fail_count = sum(1 for gate in gates if gate.gate_name not in hard_gate_names and not gate.passed)

    blockers: List[str] = []
    if source_report and not source_report.get("next_candidate_quality_review_required", False):
        blockers.append("SOURCE_R13_14_NOT_READY_FOR_CANDIDATE_QUALITY_REVIEW")
    if full_count != int(active_config["expected_full_record_count"]):
        blockers.append("FULL_RECORD_COUNT_MISMATCH")
    if candidate_count < active_config["minimum_final_candidate_count"]:
        blockers.append("INSUFFICIENT_FINAL_CANDIDATES")
    if candidate_count > active_config["maximum_final_candidate_count"]:
        blockers.append("TOO_MANY_FINAL_CANDIDATES")
    if hard_gate_fail_count > 0:
        blockers.append("HARD_QUALITY_GATE_FAILURES_PRESENT")

    ready = not blockers

    report = {
        "final_candidate_quality_review_status": STATUS_COMPLETED,
        "final_candidate_quality_review_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r13_14_report_loaded": bool(source_report),
        "source_r13_14_decision": source_report.get("calibrated_full_lifecycle_rerun_decision"),
        "source_next_candidate_quality_review_required": bool(source_report.get("next_candidate_quality_review_required", False)),
        "full_lifecycle_record_count": full_count,
        "record_count_matches_expected": full_count == int(active_config["expected_full_record_count"]),
        "final_candidate_records_created": bool(candidates),
        "final_candidate_count": candidate_count,
        "final_candidate_share_percent": round(ready_share, 10),
        "candidate_score_avg": round(mean(scores), 10) if scores else 0.0,
        "candidate_score_median": round(median(scores), 10) if scores else 0.0,
        "candidate_score_std": round(pstdev(scores), 10) if len(scores) > 1 else 0.0,
        "candidate_score_min": round(min(scores), 10) if scores else 0.0,
        "candidate_score_max": round(max(scores), 10) if scores else 0.0,
        "candidate_margin_avg": round(mean(margins), 10) if margins else 0.0,
        "candidate_margin_min": round(min(margins), 10) if margins else 0.0,
        "candidate_distribution_created": bool(distribution),
        "candidate_state_count": state_count,
        "candidate_symbol_count": symbol_count,
        "candidate_timeframe_count": timeframe_count,
        "dominant_state": dominant_state,
        "dominant_symbol": dominant_symbol,
        "dominant_timeframe": dominant_timeframe,
        "top_state_share_percent": round(top_state_share, 10),
        "top_symbol_share_percent": round(top_symbol_share, 10),
        "top_timeframe_share_percent": round(top_timeframe_share, 10),
        "candidate_quality_tier_count": len(tier_dist),
        "quality_gate_count": len(gates),
        "hard_quality_gate_fail_count": hard_gate_fail_count,
        "advisory_quality_gate_fail_count": advisory_gate_fail_count,
        "state_diversification_advisory_warning": state_count < active_config["recommended_candidate_state_count"],
        "candidate_quality_review_passed": ready,
        "review_only_not_runtime_activation": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_diversification_review_required": state_count < active_config["recommended_candidate_state_count"],
        "next_candidate_quality_repair_required": not ready,
        "next_paperbroker_shadow_review_allowed": False,
        "next_live_readiness_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }

    _write_json(output_dir / "final_candidate_quality_review_report.json", report)

    if progress:
        for key in [
            "final_candidate_quality_review_status",
            "final_candidate_quality_review_decision",
            "version",
            "source_r13_14_decision",
            "full_lifecycle_record_count",
            "record_count_matches_expected",
            "final_candidate_count",
            "final_candidate_share_percent",
            "candidate_score_avg",
            "candidate_score_std",
            "candidate_margin_avg",
            "candidate_state_count",
            "candidate_symbol_count",
            "candidate_timeframe_count",
            "dominant_state",
            "dominant_symbol",
            "dominant_timeframe",
            "top_state_share_percent",
            "top_symbol_share_percent",
            "top_timeframe_share_percent",
            "hard_quality_gate_fail_count",
            "advisory_quality_gate_fail_count",
            "state_diversification_advisory_warning",
            "candidate_quality_review_passed",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_diversification_review_required",
            "next_candidate_quality_repair_required",
            "next_paperbroker_shadow_review_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_final_candidate_quality_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_final_candidate_quality_review(
        r13_14_dir=DEFAULT_R13_14_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--r13-14-dir", default=str(DEFAULT_R13_14_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_final_candidate_quality_review(
        r13_14_dir=Path(args.r13_14_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
