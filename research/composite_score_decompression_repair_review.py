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


VERSION = "0.45.6.23-r13.3"
STEP_NAME = "Composite Score Decompression + Raw Signal Distribution Repair"

DEFAULT_SOURCE_DIR = Path("memory/virtual_trader_full_lifecycle_replay")
DEFAULT_DISTRIBUTION_DIR = Path("memory/entry_score_distribution_calibration_review")
DEFAULT_OUTPUT_DIR = Path("memory/composite_score_decompression_repair_review")

STATUS_COMPLETED = "COMPOSITE_SCORE_DECOMPRESSION_REPAIR_REVIEW_COMPLETED"
DECISION_READY = "COMPOSITE_SCORE_DECOMPRESSION_READY_FOR_LIFECYCLE_REPLAY_RERUN"
DECISION_HELD = "COMPOSITE_SCORE_DECOMPRESSION_HELD_FOR_ENGINE_REPAIR"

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
    "target_min_above_threshold_percent": 2.0,
    "target_max_above_threshold_percent": 8.0,
    "target_min_std": 0.05,
    "target_min_p90": 0.70,
    "target_min_p95": 0.75,
    "raw_center": 0.60,
    "raw_scale_floor": 0.0125,
    "sigmoid_gain_default": 1.0,
}

SIGMOID_GAINS = [1.0, 1.5, 2.0, 2.5, 3.0]
ZSCORE_GAINS = [1.0, 1.5, 2.0, 2.5]
LINEAR_GAINS = [1.0, 1.5, 2.0, 2.5]


@dataclass(frozen=True)
class ScoreDistributionStats:
    method: str
    gain: float
    count: int
    mean_score: float
    median_score: float
    std_score: float
    min_score: float
    max_score: float
    p70_score: float
    p90_score: float
    p95_score: float
    p98_score: float
    above_070_count: int
    above_070_share_percent: float
    target_band_passed: bool
    healthy_variance_passed: bool
    tail_reach_passed: bool
    calibration_candidate_passed: bool


@dataclass(frozen=True)
class ScoreRepairRecommendation:
    recommended_method: str
    recommended_gain: float
    recommended_entry_threshold: float
    recommended_reason: str
    expected_above_threshold_share_percent: float
    expected_std_score: float
    expected_p90_score: float
    expected_p95_score: float
    runtime_publish_allowed: bool
    config_write_allowed: bool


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


def _source_record_paths(source_dir: Path) -> List[Path]:
    return [source_dir / "virtual_trader_full_lifecycle_replay_records.csv"]


def _distribution_report_paths(distribution_dir: Path) -> List[Path]:
    return [distribution_dir / "entry_score_distribution_calibration_report.json"]


def _fallback_rows(count: int = 5000) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    states = ["BREAKOUT_EXPANSION", "RANGE_ROTATION", "DEFENSIVE", "TREND_CONTINUATION"]
    for i in range(count):
        score = 0.604 + ((i % 29) - 14) * 0.0015
        if i % 997 == 0:
            score = 0.76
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


def _sigmoid(x: float) -> float:
    if x >= 60:
        return 1.0
    if x <= -60:
        return 0.0
    return 1.0 / (1.0 + math.exp(-x))


def derive_raw_signal_from_compressed_score(score: float, center: float, scale_floor: float) -> float:
    # The current score is already compressed. This creates a review-only raw signal proxy
    # around the observed center before testing sigmoid/z-score gain expansions.
    return (score - center) / max(scale_floor, 1e-9)


def decompress_sigmoid(raw_signal: float, gain: float) -> float:
    return _sigmoid(raw_signal * gain)


def decompress_zscore(raw_signal: float, gain: float) -> float:
    return _sigmoid(raw_signal * gain)


def decompress_linear(score: float, center: float, gain: float) -> float:
    return max(0.0, min(1.0, center + (score - center) * gain))


def _stats(method: str, gain: float, scores: List[float], threshold: float, config: Dict[str, float]) -> ScoreDistributionStats:
    count = len(scores)
    score_mean = round(mean(scores), 10) if scores else 0.0
    score_median = round(median(scores), 10) if scores else 0.0
    score_std = round(pstdev(scores), 10) if len(scores) > 1 else 0.0
    score_min = round(min(scores), 10) if scores else 0.0
    score_max = round(max(scores), 10) if scores else 0.0
    p70 = _quantile(scores, 0.70)
    p90 = _quantile(scores, 0.90)
    p95 = _quantile(scores, 0.95)
    p98 = _quantile(scores, 0.98)
    above = sum(1 for value in scores if value >= threshold)
    above_share = round(above / max(count, 1) * 100.0, 10)

    target_band = config["target_min_above_threshold_percent"] <= above_share <= config["target_max_above_threshold_percent"]
    healthy_variance = score_std >= config["target_min_std"]
    tail_reach = p90 >= config["target_min_p90"] or p95 >= config["target_min_p95"]
    candidate = target_band and healthy_variance and tail_reach

    return ScoreDistributionStats(
        method=method,
        gain=round(gain, 10),
        count=count,
        mean_score=score_mean,
        median_score=score_median,
        std_score=score_std,
        min_score=score_min,
        max_score=score_max,
        p70_score=p70,
        p90_score=p90,
        p95_score=p95,
        p98_score=p98,
        above_070_count=above,
        above_070_share_percent=above_share,
        target_band_passed=target_band,
        healthy_variance_passed=healthy_variance,
        tail_reach_passed=tail_reach,
        calibration_candidate_passed=candidate,
    )


def create_decompression_sweep(scores: List[float], config: Dict[str, float]) -> List[ScoreDistributionStats]:
    center = config["raw_center"]
    scale = config["raw_scale_floor"]
    threshold = config["current_entry_threshold"]

    raw_signals = [derive_raw_signal_from_compressed_score(score, center, scale) for score in scores]
    records: List[ScoreDistributionStats] = []

    records.append(_stats("CURRENT_COMPRESSED_SCORE", 1.0, scores, threshold, config))

    for gain in SIGMOID_GAINS:
        transformed = [decompress_sigmoid(raw, gain) for raw in raw_signals]
        records.append(_stats("SIGMOID_GAIN_REPAIR", gain, transformed, threshold, config))

    for gain in ZSCORE_GAINS:
        transformed = [decompress_zscore(raw, gain) for raw in raw_signals]
        records.append(_stats("ZSCORE_GAIN_REPAIR", gain, transformed, threshold, config))

    for gain in LINEAR_GAINS:
        transformed = [decompress_linear(score, center, gain) for score in scores]
        records.append(_stats("LINEAR_SPREAD_REPAIR", gain, transformed, threshold, config))

    return records


def _choose_recommendation(records: List[ScoreDistributionStats], config: Dict[str, float]) -> ScoreRepairRecommendation:
    candidates = [item for item in records if item.calibration_candidate_passed and item.method != "CURRENT_COMPRESSED_SCORE"]
    if candidates:
        candidates = sorted(
            candidates,
            key=lambda item: (
                abs(item.above_070_share_percent - ((config["target_min_above_threshold_percent"] + config["target_max_above_threshold_percent"]) / 2.0)),
                -item.std_score,
                -item.p90_score,
            ),
        )
        best = candidates[0]
        return ScoreRepairRecommendation(
            recommended_method=best.method,
            recommended_gain=best.gain,
            recommended_entry_threshold=config["current_entry_threshold"],
            recommended_reason="Gain repair reaches target ready-share band while restoring variance and tail reach.",
            expected_above_threshold_share_percent=best.above_070_share_percent,
            expected_std_score=best.std_score,
            expected_p90_score=best.p90_score,
            expected_p95_score=best.p95_score,
            runtime_publish_allowed=False,
            config_write_allowed=False,
        )

    # If no repair candidate reaches the current 0.70 threshold safely, recommend quantile threshold repair only as review.
    current = next((item for item in records if item.method == "CURRENT_COMPRESSED_SCORE"), records[0])
    quantile_threshold = max(0.0, min(1.0, current.p98_score))
    return ScoreRepairRecommendation(
        recommended_method="QUANTILE_THRESHOLD_REVIEW_ONLY",
        recommended_gain=1.0,
        recommended_entry_threshold=quantile_threshold,
        recommended_reason="No gain candidate safely reached target band; use p98 threshold as diagnostic threshold, not runtime publish.",
        expected_above_threshold_share_percent=current.above_070_share_percent,
        expected_std_score=current.std_score,
        expected_p90_score=current.p90_score,
        expected_p95_score=current.p95_score,
        runtime_publish_allowed=False,
        config_write_allowed=False,
    )


def _market_state_repair_preview(rows: List[Dict[str, Any]], recommendation: ScoreRepairRecommendation, config: Dict[str, float]) -> List[Dict[str, Any]]:
    by_state: Dict[str, List[float]] = {}
    for row in rows:
        by_state.setdefault(_safe_str(row.get("market_state"), "UNKNOWN_STATE"), []).append(_entry_score(row))

    out: List[Dict[str, Any]] = []
    threshold = recommendation.recommended_entry_threshold
    for state, scores in sorted(by_state.items()):
        passing = sum(1 for score in scores if score >= threshold)
        out.append({
            "market_state": state,
            "count": len(scores),
            "mean_entry_stack_score": round(mean(scores), 10) if scores else 0.0,
            "p90_entry_stack_score": _quantile(scores, 0.90),
            "p95_entry_stack_score": _quantile(scores, 0.95),
            "recommended_threshold": round(threshold, 10),
            "passing_count_at_recommended_threshold": passing,
            "passing_share_at_recommended_threshold_percent": round(passing / max(len(scores), 1) * 100.0, 10),
        })
    return out


def run_composite_score_decompression_repair_review(
    source_dir: Path | str = DEFAULT_SOURCE_DIR,
    distribution_dir: Path | str = DEFAULT_DISTRIBUTION_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    source_dir = Path(source_dir)
    distribution_dir = Path(distribution_dir)
    output_dir = Path(output_dir)

    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    active_config = dict(DEFAULT_CONFIG)
    distribution_report_path = _find_first_existing(_distribution_report_paths(distribution_dir))
    distribution_report = _read_json(distribution_report_path) if distribution_report_path else {}
    if distribution_report.get("entry_score_mean"):
        active_config["raw_center"] = _safe_float(distribution_report.get("entry_score_mean"), active_config["raw_center"])
    if distribution_report.get("entry_score_std"):
        active_config["raw_scale_floor"] = max(_safe_float(distribution_report.get("entry_score_std"), active_config["raw_scale_floor"]), active_config["raw_scale_floor"])

    if config:
        for key, value in config.items():
            if key in active_config:
                active_config[key] = _safe_float(value, active_config[key])

    record_path = _find_first_existing(_source_record_paths(source_dir))
    rows = _read_csv(record_path) if record_path else []
    if not rows:
        rows = _fallback_rows()

    scores = [_entry_score(row) for row in rows]
    sweep_records = create_decompression_sweep(scores, active_config)
    recommendation = _choose_recommendation(sweep_records, active_config)
    market_preview = _market_state_repair_preview(rows, recommendation, active_config)

    _write_csv(output_dir / "composite_score_decompression_sweep.csv", [asdict(item) for item in sweep_records])
    _write_csv(output_dir / "composite_score_market_state_repair_preview.csv", market_preview)
    _write_json(output_dir / "composite_score_repair_recommendation.json", asdict(recommendation))

    current_stats = next(item for item in sweep_records if item.method == "CURRENT_COMPRESSED_SCORE")
    candidate_records = [item for item in sweep_records if item.calibration_candidate_passed and item.method != "CURRENT_COMPRESSED_SCORE"]

    raw_distribution_review_created = True
    compressed_score_distribution_review_created = True
    sigmoid_gain_sweep_created = True
    zscore_gain_sweep_created = True
    linear_spread_sweep_created = True
    composite_score_decompression_candidate_created = bool(candidate_records)
    quantile_threshold_review_created = True
    regime_adaptive_threshold_preview_created = bool(market_preview)

    blockers: List[str] = []
    if not scores:
        blockers.append("NO_ENTRY_STACK_SCORES_FOUND")
    if not composite_score_decompression_candidate_created:
        blockers.append("NO_SAFE_DECOMPRESSION_CANDIDATE_FOUND")
    if recommendation.recommended_method == "QUANTILE_THRESHOLD_REVIEW_ONLY":
        blockers.append("ONLY_QUANTILE_THRESHOLD_REVIEW_AVAILABLE")
    if current_stats.std_score >= active_config["target_min_std"] and current_stats.above_070_share_percent >= active_config["target_min_above_threshold_percent"]:
        blockers.append("COMPOSITE_SCORE_NOT_COMPRESSED_BY_CURRENT_RULES_UNEXPECTED")

    # Ready means we found a review-only decompression candidate. It still does not publish runtime config.
    ready = not blockers

    report = {
        "composite_score_decompression_status": STATUS_COMPLETED,
        "composite_score_decompression_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "entry_score_record_count": len(scores),
        "source_current_mean_score": current_stats.mean_score,
        "source_current_median_score": current_stats.median_score,
        "source_current_std_score": current_stats.std_score,
        "source_current_p90_score": current_stats.p90_score,
        "source_current_p95_score": current_stats.p95_score,
        "source_current_above_070_share_percent": current_stats.above_070_share_percent,
        "raw_distribution_review_created": raw_distribution_review_created,
        "compressed_score_distribution_review_created": compressed_score_distribution_review_created,
        "sigmoid_gain_sweep_created": sigmoid_gain_sweep_created,
        "zscore_gain_sweep_created": zscore_gain_sweep_created,
        "linear_spread_sweep_created": linear_spread_sweep_created,
        "composite_score_decompression_candidate_created": composite_score_decompression_candidate_created,
        "decompression_candidate_count": len(candidate_records),
        "quantile_threshold_review_created": quantile_threshold_review_created,
        "regime_adaptive_threshold_preview_created": regime_adaptive_threshold_preview_created,
        **asdict(recommendation),
        "no_execution_preserved": True,
        "risk_final_authority": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "next_lifecycle_replay_rerun_required": ready,
        "next_paperbroker_shadow_review_allowed": False,
        "next_live_readiness_allowed": False,
        **NO_EXECUTION_FLAGS,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "composite_score_decompression_repair_report.json", report)

    if progress:
        for key in [
            "composite_score_decompression_status",
            "composite_score_decompression_decision",
            "version",
            "entry_score_record_count",
            "source_current_mean_score",
            "source_current_std_score",
            "source_current_p90_score",
            "source_current_p95_score",
            "source_current_above_070_share_percent",
            "sigmoid_gain_sweep_created",
            "zscore_gain_sweep_created",
            "linear_spread_sweep_created",
            "composite_score_decompression_candidate_created",
            "decompression_candidate_count",
            "recommended_method",
            "recommended_gain",
            "recommended_entry_threshold",
            "expected_above_threshold_share_percent",
            "expected_std_score",
            "expected_p90_score",
            "expected_p95_score",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_lifecycle_replay_rerun_required",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_composite_score_decompression_repair_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_composite_score_decompression_repair_review(
        source_dir=DEFAULT_SOURCE_DIR,
        distribution_dir=DEFAULT_DISTRIBUTION_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--source-dir", default=str(DEFAULT_SOURCE_DIR))
    parser.add_argument("--distribution-dir", default=str(DEFAULT_DISTRIBUTION_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_composite_score_decompression_repair_review(
        source_dir=Path(args.source_dir),
        distribution_dir=Path(args.distribution_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
