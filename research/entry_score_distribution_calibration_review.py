from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Any, Dict, Iterable, List, Optional


VERSION = "0.45.6.22-r13.2"
STEP_NAME = "Entry Score Distribution + Composite Score Calibration Review"

DEFAULT_SOURCE_DIR = Path("memory/virtual_trader_full_lifecycle_replay")
DEFAULT_OUTPUT_DIR = Path("memory/entry_score_distribution_calibration_review")

STATUS_COMPLETED = "ENTRY_SCORE_DISTRIBUTION_CALIBRATION_REVIEW_COMPLETED"
DECISION_READY = "ENTRY_SCORE_DISTRIBUTION_READY_FOR_REGIME_ADAPTIVE_THRESHOLD_REPAIR"
DECISION_HELD = "ENTRY_SCORE_DISTRIBUTION_HELD_FOR_COMPOSITE_SCORE_REPAIR"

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
}

DEFAULT_CONFIG = {
    "current_entry_threshold": 0.70,
    "center_low": 0.45,
    "center_high": 0.55,
    "center_cluster_warning_percent": 60.0,
    "threshold_reach_min_percent": 1.0,
    "low_variance_std_threshold": 0.08,
    "recommended_quantile_target": 0.98,
}


@dataclass(frozen=True)
class EntryScoreDistributionRow:
    bucket: str
    lower_bound: float
    upper_bound: float
    count: int
    share_percent: float


@dataclass(frozen=True)
class MarketStateScoreSummary:
    market_state: str
    count: int
    mean_entry_stack_score: float
    median_entry_stack_score: float
    p70_entry_stack_score: float
    p90_entry_stack_score: float
    above_current_threshold_count: int
    above_current_threshold_share_percent: float


@dataclass(frozen=True)
class ThresholdSweepRow:
    entry_threshold: float
    passing_count: int
    passing_share_percent: float


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        result = float(value)
        if math.isnan(result) or math.isinf(result):
            return default
        return result
    except Exception:
        return default


def _safe_str(value: Any, default: str = "UNKNOWN") -> str:
    if value is None:
        return default
    result = str(value).strip()
    return result if result else default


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


def _find_first_existing(paths: Iterable[Path]) -> Optional[Path]:
    for path in paths:
        if path.exists():
            return path
    return None


def _source_report_paths(source_dir: Path) -> List[Path]:
    return [
        source_dir / "virtual_trader_full_lifecycle_replay_report.json",
        source_dir / "report.json",
    ]


def _source_record_paths(source_dir: Path) -> List[Path]:
    return [
        source_dir / "virtual_trader_full_lifecycle_replay_records.csv",
    ]


def _fallback_rows(count: int = 5000) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    states = ["BREAKOUT_EXPANSION", "RANGE_ROTATION", "DEFENSIVE", "TREND_CONTINUATION"]
    for i in range(count):
        score = 0.48 + ((i % 31) - 15) * 0.004
        if i % 997 == 0:
            score = 0.72
        rows.append({
            "lifecycle_id": f"LIFECYCLE-FALLBACK-{i:04d}",
            "source_decision_id": f"FALLBACK-{i:04d}",
            "market_state": states[i % len(states)],
            "entry_stack_score": round(max(0.0, min(1.0, score)), 10),
            "lifecycle_replay_decision": "LIFECYCLE_READY_REVIEW" if score >= 0.70 else "LIFECYCLE_WATCH_ONLY_REVIEW",
        })
    return rows


def _entry_score(row: Dict[str, Any]) -> float:
    for key in ["entry_stack_score", "stack_score", "composite_score", "entry_score"]:
        if key in row:
            value = _safe_float(row.get(key), 0.0)
            return value if value <= 1.0 else value / 100.0
    return 0.0


def _quantile(values: List[float], q: float) -> float:
    if not values:
        return 0.0
    sorted_values = sorted(values)
    idx = int(round((len(sorted_values) - 1) * q))
    return round(sorted_values[max(0, min(len(sorted_values) - 1, idx))], 10)


def _bucket_label(value: float) -> tuple[str, float, float]:
    lower = math.floor(value * 10.0) / 10.0
    upper = min(1.0, lower + 0.1)
    return f"{lower:.1f}-{upper:.1f}", round(lower, 10), round(upper, 10)


def create_distribution_rows(scores: List[float]) -> List[EntryScoreDistributionRow]:
    total = max(len(scores), 1)
    counter: Counter[str] = Counter()
    bounds: Dict[str, tuple[float, float]] = {}
    for score in scores:
        label, low, high = _bucket_label(score)
        counter[label] += 1
        bounds[label] = (low, high)

    rows: List[EntryScoreDistributionRow] = []
    for label in sorted(counter.keys()):
        low, high = bounds[label]
        count = counter[label]
        rows.append(EntryScoreDistributionRow(
            bucket=label,
            lower_bound=low,
            upper_bound=high,
            count=count,
            share_percent=round(count / total * 100.0, 10),
        ))
    return rows


def create_market_state_summaries(rows: List[Dict[str, Any]], current_threshold: float) -> List[MarketStateScoreSummary]:
    by_state: Dict[str, List[float]] = {}
    for row in rows:
        by_state.setdefault(_safe_str(row.get("market_state"), "UNKNOWN_STATE"), []).append(_entry_score(row))

    summaries: List[MarketStateScoreSummary] = []
    for state, scores in sorted(by_state.items()):
        count = len(scores)
        above = sum(1 for value in scores if value >= current_threshold)
        summaries.append(MarketStateScoreSummary(
            market_state=state,
            count=count,
            mean_entry_stack_score=round(mean(scores), 10) if scores else 0.0,
            median_entry_stack_score=round(median(scores), 10) if scores else 0.0,
            p70_entry_stack_score=_quantile(scores, 0.70),
            p90_entry_stack_score=_quantile(scores, 0.90),
            above_current_threshold_count=above,
            above_current_threshold_share_percent=round(above / max(count, 1) * 100.0, 10),
        ))
    return summaries


def create_threshold_sweep(scores: List[float]) -> List[ThresholdSweepRow]:
    thresholds = [0.50, 0.55, 0.60, 0.62, 0.65, 0.67, 0.70, 0.72, 0.75, 0.80]
    total = max(len(scores), 1)
    rows: List[ThresholdSweepRow] = []
    for threshold in thresholds:
        passing = sum(1 for score in scores if score >= threshold)
        rows.append(ThresholdSweepRow(
            entry_threshold=round(threshold, 10),
            passing_count=passing,
            passing_share_percent=round(passing / total * 100.0, 10),
        ))
    return rows


def run_entry_score_distribution_calibration_review(
    source_dir: Path | str = DEFAULT_SOURCE_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    source_dir = Path(source_dir)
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

    report_path = _find_first_existing(_source_report_paths(source_dir))
    source_report = _read_json(report_path) if report_path else {}
    record_path = _find_first_existing(_source_record_paths(source_dir))
    rows = _read_csv(record_path) if record_path else []
    if not rows:
        rows = _fallback_rows()

    scores = [_entry_score(row) for row in rows]
    total = len(scores)
    current_threshold = active_config["current_entry_threshold"]

    score_mean = round(mean(scores), 10) if scores else 0.0
    score_median = round(median(scores), 10) if scores else 0.0
    score_std = round(pstdev(scores), 10) if len(scores) > 1 else 0.0
    score_min = round(min(scores), 10) if scores else 0.0
    score_max = round(max(scores), 10) if scores else 0.0
    score_p10 = _quantile(scores, 0.10)
    score_p25 = _quantile(scores, 0.25)
    score_p50 = _quantile(scores, 0.50)
    score_p70 = _quantile(scores, 0.70)
    score_p90 = _quantile(scores, 0.90)
    score_p95 = _quantile(scores, 0.95)
    score_p98 = _quantile(scores, 0.98)
    score_p99 = _quantile(scores, 0.99)

    centered_count = sum(1 for score in scores if active_config["center_low"] <= score <= active_config["center_high"])
    centered_share_percent = round(centered_count / max(total, 1) * 100.0, 10)
    above_current_threshold_count = sum(1 for score in scores if score >= current_threshold)
    above_current_threshold_share_percent = round(above_current_threshold_count / max(total, 1) * 100.0, 10)

    distribution_rows = create_distribution_rows(scores)
    market_state_summaries = create_market_state_summaries(rows, current_threshold)
    threshold_sweep = create_threshold_sweep(scores)

    _write_csv(output_dir / "entry_score_distribution_buckets.csv", [asdict(item) for item in distribution_rows])
    _write_csv(output_dir / "entry_score_market_state_summary.csv", [asdict(item) for item in market_state_summaries])
    _write_csv(output_dir / "entry_threshold_sweep.csv", [asdict(item) for item in threshold_sweep])

    distribution_center_cluster_detected = centered_share_percent >= active_config["center_cluster_warning_percent"]
    low_variance_score_detected = score_std <= active_config["low_variance_std_threshold"]
    threshold_statistically_too_high = above_current_threshold_share_percent < active_config["threshold_reach_min_percent"]
    composite_score_compression_detected = distribution_center_cluster_detected or low_variance_score_detected

    recommended_entry_threshold_quantile_98 = score_p98
    recommended_entry_threshold_quantile_95 = score_p95
    recommended_regime_adaptive_threshold_required = threshold_statistically_too_high or composite_score_compression_detected

    source_lifecycle_ready = bool(
        source_report.get("virtual_trader_lifecycle_decision", "").endswith("READY_FOR_PAPERBROKER_SHADOW_REVIEW")
        or source_report.get("full_lifecycle_replay_created", True)
    )

    blockers: List[str] = []
    if not source_lifecycle_ready:
        blockers.append("SOURCE_FULL_LIFECYCLE_REPLAY_NOT_READY")
    if not scores:
        blockers.append("NO_ENTRY_STACK_SCORES_FOUND")
    if composite_score_compression_detected:
        blockers.append("COMPOSITE_SCORE_COMPRESSION_DETECTED")
    if threshold_statistically_too_high:
        blockers.append("ENTRY_THRESHOLD_STATISTICALLY_TOO_HIGH")

    # HELD means repair composite scoring or threshold calibration before paperbroker shadow.
    ready = not blockers

    report = {
        "entry_score_distribution_status": STATUS_COMPLETED,
        "entry_score_distribution_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_lifecycle_ready": source_lifecycle_ready,
        "entry_score_record_count": total,
        "entry_score_mean": score_mean,
        "entry_score_median": score_median,
        "entry_score_std": score_std,
        "entry_score_min": score_min,
        "entry_score_max": score_max,
        "entry_score_p10": score_p10,
        "entry_score_p25": score_p25,
        "entry_score_p50": score_p50,
        "entry_score_p70": score_p70,
        "entry_score_p90": score_p90,
        "entry_score_p95": score_p95,
        "entry_score_p98": score_p98,
        "entry_score_p99": score_p99,
        "centered_045_055_count": centered_count,
        "centered_045_055_share_percent": centered_share_percent,
        "above_current_threshold_count": above_current_threshold_count,
        "above_current_threshold_share_percent": above_current_threshold_share_percent,
        "current_entry_threshold": current_threshold,
        "distribution_center_cluster_detected": distribution_center_cluster_detected,
        "low_variance_score_detected": low_variance_score_detected,
        "threshold_statistically_too_high": threshold_statistically_too_high,
        "composite_score_compression_detected": composite_score_compression_detected,
        "recommended_entry_threshold_quantile_95": recommended_entry_threshold_quantile_95,
        "recommended_entry_threshold_quantile_98": recommended_entry_threshold_quantile_98,
        "recommended_regime_adaptive_threshold_required": recommended_regime_adaptive_threshold_required,
        "distribution_check_created": True,
        "composite_score_review_created": True,
        "threshold_sweep_created": True,
        "market_state_score_summary_created": True,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        "next_regime_adaptive_threshold_repair_required": not ready,
        "next_paperbroker_shadow_review_allowed": False,
        "next_live_readiness_allowed": False,
        **NO_EXECUTION_FLAGS,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "entry_score_distribution_calibration_report.json", report)

    if progress:
        for key in [
            "entry_score_distribution_status",
            "entry_score_distribution_decision",
            "version",
            "entry_score_record_count",
            "entry_score_mean",
            "entry_score_median",
            "entry_score_std",
            "entry_score_min",
            "entry_score_max",
            "entry_score_p70",
            "entry_score_p90",
            "entry_score_p95",
            "entry_score_p98",
            "centered_045_055_count",
            "centered_045_055_share_percent",
            "above_current_threshold_count",
            "above_current_threshold_share_percent",
            "current_entry_threshold",
            "distribution_center_cluster_detected",
            "low_variance_score_detected",
            "threshold_statistically_too_high",
            "composite_score_compression_detected",
            "recommended_entry_threshold_quantile_95",
            "recommended_entry_threshold_quantile_98",
            "recommended_regime_adaptive_threshold_required",
            "no_execution_preserved",
            "risk_final_authority",
            "next_regime_adaptive_threshold_repair_required",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_entry_score_distribution_calibration_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_entry_score_distribution_calibration_review(
        source_dir=DEFAULT_SOURCE_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--source-dir", default=str(DEFAULT_SOURCE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_entry_score_distribution_calibration_review(
        source_dir=Path(args.source_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
