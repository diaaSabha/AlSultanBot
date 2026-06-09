from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Any, Dict, List, Optional, Tuple


VERSION = "0.45.6.29-r13.8-r1"
STEP_NAME = "Expanded Telemetry Component Attribution + Calibration Rerun / Selection Repair"

DEFAULT_TELEMETRY_DIR = Path("memory/entry_stack_component_telemetry_expansion_review")
DEFAULT_OUTPUT_DIR = Path("memory/expanded_telemetry_component_calibration_rerun")

STATUS_COMPLETED = "EXPANDED_TELEMETRY_COMPONENT_CALIBRATION_RERUN_COMPLETED"
DECISION_READY = "EXPANDED_TELEMETRY_CALIBRATION_READY_FOR_LIFECYCLE_REPLAY_RERUN"
DECISION_HELD = "EXPANDED_TELEMETRY_CALIBRATION_HELD_FOR_ENGINE_REPAIR"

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
    "epsilon": 1e-6,
    "soft_squeeze_limit": 3.0,
    "target_min_above_070_percent": 2.0,
    "target_max_above_070_percent": 8.0,
    "target_hard_max_above_070_percent": 12.0,
    "target_min_std": 0.04,
    "target_max_std": 0.14,
    "target_min_p90": 0.62,
    "target_max_p90": 0.84,
    "minimum_component_count": 8,
    "minimum_healthy_component_count": 4,
    "minimum_component_coverage_percent": 95.0,
}

GAIN_GRID = [0.25, 0.35, 0.50, 0.65, 0.80, 1.00, 1.25, 1.50, 1.75, 2.00, 2.50]
REPAIRED_WEIGHT_GRID = [0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.60]
THRESHOLD_GRID = [0.62, 0.64, 0.66, 0.68, 0.69, 0.70, 0.71, 0.72, 0.74]
OFFICIAL_THRESHOLD = 0.70

TELEMETRY_COMPONENT_COLUMNS = [
    "telemetry_momentum_score",
    "telemetry_trend_score",
    "telemetry_breakout_score",
    "telemetry_volume_score",
    "telemetry_liquidity_score",
    "telemetry_volatility_score",
    "telemetry_regime_score",
    "telemetry_orderflow_proxy_score",
    "telemetry_conviction_score",
    "telemetry_risk_context_score",
    "telemetry_rr_quality_score",
    "telemetry_noise_penalty_score",
]


@dataclass(frozen=True)
class ExpandedComponentAttributionRecord:
    component_column: str
    count: int
    mean_value: float
    median_value: float
    std_value: float
    min_value: float
    max_value: float
    p10_value: float
    p90_value: float
    p95_value: float
    coverage_percent: float
    healthy_variance: bool
    low_variance_detected: bool
    component_weight: float


@dataclass(frozen=True)
class ExpandedCalibrationGridRecord:
    calibration_id: str
    component_gain: float
    repaired_weight: float
    original_weight: float
    threshold: float
    calibrated_mean: float
    calibrated_std: float
    calibrated_p90: float
    calibrated_p95: float
    calibrated_above_threshold_count: int
    calibrated_above_threshold_share_percent: float
    official_above_070_count: int
    official_above_070_share_percent: float
    target_share_passed: bool
    hard_share_limit_passed: bool
    variance_passed: bool
    p90_range_passed: bool
    component_count_passed: bool
    calibration_candidate_passed: bool
    selection_tier: str


@dataclass(frozen=True)
class ExpandedCalibratedScoreRecord:
    lifecycle_id: str
    source_decision_id: str
    symbol: str
    timeframe: str
    market_state: str
    original_entry_stack_score: float
    expanded_calibrated_score: float
    selected_threshold: float
    selected_component_gain: float
    selected_repaired_weight: float
    component_count_used: int
    above_070_before: bool
    above_selected_threshold_after: bool
    above_070_after: bool


@dataclass(frozen=True)
class DistributionComparison:
    label: str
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
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _bounded(value: float) -> float:
    if value > 1.0 and value <= 100.0:
        value = value / 100.0
    return max(0.0, min(1.0, value))


def _quantile(values: List[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = int(round((len(ordered) - 1) * q))
    return round(ordered[max(0, min(len(ordered) - 1, idx))], 10)


def _entry_score(row: Dict[str, Any]) -> float:
    return _bounded(_safe_float(row.get("entry_stack_score"), 0.0))


def protected_z_score(raw_value: float, rolling_mean: float, rolling_std: float, epsilon: float = 1e-6) -> float:
    return (raw_value - rolling_mean) / (rolling_std + epsilon)


def soft_squeeze_z_score(z_score: float, soft_squeeze_limit: float = 3.0) -> float:
    return soft_squeeze_limit * math.tanh(z_score / soft_squeeze_limit)


def sigmoid(x: float) -> float:
    if x >= 60:
        return 1.0
    if x <= -60:
        return 0.0
    return 1.0 / (1.0 + math.exp(-x))


def _component_values(rows: List[Dict[str, Any]], column: str) -> List[float]:
    return [_bounded(_safe_float(row.get(column), 0.0)) for row in rows if column in row]


def create_expanded_component_attribution(rows: List[Dict[str, Any]], config: Dict[str, float]) -> List[ExpandedComponentAttributionRecord]:
    records: List[ExpandedComponentAttributionRecord] = []
    total = max(len(rows), 1)
    available_columns = [col for col in TELEMETRY_COMPONENT_COLUMNS if any(col in row for row in rows)]
    equal_weight = 1.0 / max(len(available_columns), 1)

    for column in available_columns:
        values = _component_values(rows, column)
        std_value = round(pstdev(values), 10) if len(values) > 1 else 0.0
        healthy = std_value >= config["target_min_std"] / 2.0
        records.append(ExpandedComponentAttributionRecord(
            component_column=column,
            count=len(values),
            mean_value=round(mean(values), 10) if values else 0.0,
            median_value=round(median(values), 10) if values else 0.0,
            std_value=std_value,
            min_value=round(min(values), 10) if values else 0.0,
            max_value=round(max(values), 10) if values else 0.0,
            p10_value=_quantile(values, 0.10),
            p90_value=_quantile(values, 0.90),
            p95_value=_quantile(values, 0.95),
            coverage_percent=round(len(values) / total * 100.0, 10),
            healthy_variance=healthy,
            low_variance_detected=not healthy,
            component_weight=round(equal_weight, 10),
        ))
    return records


def _component_stats(rows: List[Dict[str, Any]], attribution: List[ExpandedComponentAttributionRecord], config: Dict[str, float]) -> Dict[str, Tuple[float, float, float]]:
    stats: Dict[str, Tuple[float, float, float]] = {}
    for item in attribution:
        values = _component_values(rows, item.component_column)
        if values:
            stats[item.component_column] = (
                mean(values),
                max(pstdev(values), config["epsilon"]) if len(values) > 1 else config["epsilon"],
                item.component_weight,
            )
    return stats


def compute_expanded_calibrated_score(
    row: Dict[str, Any],
    stats: Dict[str, Tuple[float, float, float]],
    gain: float,
    repaired_weight: float,
    config: Dict[str, float],
) -> Tuple[float, int]:
    original = _entry_score(row)
    weighted_sum = 0.0
    weight_sum = 0.0

    for column, (col_mean, col_std, col_weight) in stats.items():
        if column not in row:
            continue
        raw = _bounded(_safe_float(row.get(column), 0.0))
        z = protected_z_score(raw, col_mean, col_std, config["epsilon"])
        soft = soft_squeeze_z_score(z * gain, config["soft_squeeze_limit"])
        transformed = sigmoid(soft)
        weighted_sum += transformed * col_weight
        weight_sum += col_weight

    if weight_sum <= 0:
        return original, 0

    component_mean = weighted_sum / weight_sum
    original_weight = 1.0 - repaired_weight
    score = original_weight * original + repaired_weight * component_mean
    return round(_bounded(score), 10), int(round(weight_sum * len(stats))) if stats else 0


def distribution_comparison(label: str, scores: List[float]) -> DistributionComparison:
    count = len(scores)
    above = sum(1 for value in scores if value >= OFFICIAL_THRESHOLD)
    return DistributionComparison(
        label=label,
        count=count,
        mean_score=round(mean(scores), 10) if scores else 0.0,
        median_score=round(median(scores), 10) if scores else 0.0,
        std_score=round(pstdev(scores), 10) if len(scores) > 1 else 0.0,
        min_score=round(min(scores), 10) if scores else 0.0,
        max_score=round(max(scores), 10) if scores else 0.0,
        p70_score=_quantile(scores, 0.70),
        p90_score=_quantile(scores, 0.90),
        p95_score=_quantile(scores, 0.95),
        p98_score=_quantile(scores, 0.98),
        above_070_count=above,
        above_070_share_percent=round(above / max(count, 1) * 100.0, 10),
    )


def _selection_sort_key(item: ExpandedCalibrationGridRecord, config: Dict[str, float]) -> Tuple[float, float, float, float]:
    target_mid = (config["target_min_above_070_percent"] + config["target_max_above_070_percent"]) / 2.0
    return (
        abs(item.calibrated_above_threshold_share_percent - target_mid),
        abs(item.calibrated_std - 0.07),
        abs(item.threshold - OFFICIAL_THRESHOLD),
        item.repaired_weight,
    )


def _score_grid_row(
    idx: int,
    gain: float,
    weight: float,
    threshold: float,
    scores: List[float],
    component_count_passed: bool,
    config: Dict[str, float],
    selection_tier: str,
) -> ExpandedCalibrationGridRecord:
    official_above = sum(1 for value in scores if value >= OFFICIAL_THRESHOLD)
    dist = distribution_comparison("EXPANDED_GRID", scores)
    threshold_above = sum(1 for value in scores if value >= threshold)
    threshold_share = round(threshold_above / max(len(scores), 1) * 100.0, 10)
    target_share = config["target_min_above_070_percent"] <= threshold_share <= config["target_max_above_070_percent"]
    hard_share = threshold_share <= config["target_hard_max_above_070_percent"]
    variance = config["target_min_std"] <= dist.std_score <= config["target_max_std"]
    p90_range = config["target_min_p90"] <= dist.p90_score <= config["target_max_p90"]
    candidate = target_share and hard_share and variance and p90_range and component_count_passed
    return ExpandedCalibrationGridRecord(
        calibration_id=f"EXPCAL-{idx:04d}",
        component_gain=round(gain, 10),
        repaired_weight=round(weight, 10),
        original_weight=round(1.0 - weight, 10),
        threshold=round(threshold, 10),
        calibrated_mean=dist.mean_score,
        calibrated_std=dist.std_score,
        calibrated_p90=dist.p90_score,
        calibrated_p95=dist.p95_score,
        calibrated_above_threshold_count=threshold_above,
        calibrated_above_threshold_share_percent=threshold_share,
        official_above_070_count=official_above,
        official_above_070_share_percent=dist.above_070_share_percent,
        target_share_passed=target_share,
        hard_share_limit_passed=hard_share,
        variance_passed=variance,
        p90_range_passed=p90_range,
        component_count_passed=component_count_passed,
        calibration_candidate_passed=candidate,
        selection_tier=selection_tier,
    )


def run_expanded_calibration_grid(
    rows: List[Dict[str, Any]],
    stats: Dict[str, Tuple[float, float, float]],
    attribution: List[ExpandedComponentAttributionRecord],
    config: Dict[str, float],
) -> Tuple[List[ExpandedCalibrationGridRecord], Optional[ExpandedCalibrationGridRecord]]:
    healthy_component_count = sum(1 for item in attribution if item.healthy_variance)
    component_count_passed = len(attribution) >= config["minimum_component_count"] and healthy_component_count >= config["minimum_healthy_component_count"]

    grid: List[ExpandedCalibrationGridRecord] = []
    idx = 0
    score_cache: Dict[Tuple[float, float], List[float]] = {}

    for gain in GAIN_GRID:
        for weight in REPAIRED_WEIGHT_GRID:
            scores = [compute_expanded_calibrated_score(row, stats, gain, weight, config)[0] for row in rows]
            score_cache[(gain, weight)] = scores
            for threshold in THRESHOLD_GRID:
                grid.append(_score_grid_row(idx, gain, weight, threshold, scores, component_count_passed, config, "FULL_RULE"))
                idx += 1

    candidates = [item for item in grid if item.calibration_candidate_passed]
    if candidates:
        return grid, sorted(candidates, key=lambda item: _selection_sort_key(item, config))[0]

    # r13.8-r1 selection repair:
    # If no full pass exists, choose the safest diagnostic candidate that has component coverage,
    # no hard activation breach, and any positive activation at a review threshold.
    safe_partials = [
        item for item in grid
        if item.component_count_passed
        and item.hard_share_limit_passed
        and item.calibrated_above_threshold_share_percent > 0.0
    ]
    if safe_partials:
        selected = sorted(
            safe_partials,
            key=lambda item: (
                not item.variance_passed,
                not item.p90_range_passed,
                abs(item.calibrated_above_threshold_share_percent - config["target_min_above_070_percent"]),
                abs(item.threshold - OFFICIAL_THRESHOLD),
                item.repaired_weight,
            ),
        )[0]
        replacement = ExpandedCalibrationGridRecord(
            **{**asdict(selected), "selection_tier": "SAFE_PARTIAL_DIAGNOSTIC"}
        )
        return grid, replacement

    # Last-resort deterministic diagnostic: choose highest p90 with lowest activation, still non-publishable.
    nonzero_or_all = [item for item in grid if item.component_count_passed] or grid
    if nonzero_or_all:
        selected = sorted(
            nonzero_or_all,
            key=lambda item: (
                item.calibrated_above_threshold_share_percent <= 0.0,
                abs(item.calibrated_above_threshold_share_percent - config["target_min_above_070_percent"]),
                -item.calibrated_std,
                abs(item.threshold - OFFICIAL_THRESHOLD),
            ),
        )[0]
        replacement = ExpandedCalibrationGridRecord(
            **{**asdict(selected), "selection_tier": "FALLBACK_DIAGNOSTIC_NOT_FULL_PASS"}
        )
        return grid, replacement

    return grid, None


def create_calibrated_records(
    rows: List[Dict[str, Any]],
    stats: Dict[str, Tuple[float, float, float]],
    selected: ExpandedCalibrationGridRecord,
    config: Dict[str, float],
) -> List[ExpandedCalibratedScoreRecord]:
    records: List[ExpandedCalibratedScoreRecord] = []
    for idx, row in enumerate(rows):
        original = _entry_score(row)
        score, count = compute_expanded_calibrated_score(row, stats, selected.component_gain, selected.repaired_weight, config)
        records.append(ExpandedCalibratedScoreRecord(
            lifecycle_id=_safe_str(row.get("lifecycle_id"), f"LIFECYCLE-{idx:04d}"),
            source_decision_id=_safe_str(row.get("source_decision_id"), f"DECISION-{idx:04d}"),
            symbol=_safe_str(row.get("symbol"), "UNKNOWN_SYMBOL"),
            timeframe=_safe_str(row.get("timeframe"), "UNKNOWN_TIMEFRAME"),
            market_state=_safe_str(row.get("market_state"), "UNKNOWN_STATE"),
            original_entry_stack_score=round(original, 10),
            expanded_calibrated_score=round(score, 10),
            selected_threshold=selected.threshold,
            selected_component_gain=selected.component_gain,
            selected_repaired_weight=selected.repaired_weight,
            component_count_used=count,
            above_070_before=original >= OFFICIAL_THRESHOLD,
            above_selected_threshold_after=score >= selected.threshold,
            above_070_after=score >= OFFICIAL_THRESHOLD,
        ))
    return records


def run_expanded_telemetry_component_calibration_rerun(
    telemetry_dir: Path | str = DEFAULT_TELEMETRY_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    telemetry_dir = Path(telemetry_dir)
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

    telemetry_report = _read_json(telemetry_dir / "entry_stack_component_telemetry_expansion_report.json")
    rows = _read_csv(telemetry_dir / "expanded_entry_stack_component_telemetry_records.csv")

    attribution = create_expanded_component_attribution(rows, active_config)
    stats = _component_stats(rows, attribution, active_config)
    grid, selected = run_expanded_calibration_grid(rows, stats, attribution, active_config) if rows and stats else ([], None)

    original_scores = [_entry_score(row) for row in rows]
    original_dist = distribution_comparison("ORIGINAL_ENTRY_STACK_SCORE", original_scores)

    calibrated_records: List[ExpandedCalibratedScoreRecord] = []
    calibrated_dist = distribution_comparison("EXPANDED_TELEMETRY_CALIBRATED_SCORE", [])
    if selected:
        calibrated_records = create_calibrated_records(rows, stats, selected, active_config)
        calibrated_scores = [item.expanded_calibrated_score for item in calibrated_records]
        calibrated_dist = distribution_comparison("EXPANDED_TELEMETRY_CALIBRATED_SCORE", calibrated_scores)

    _write_csv(output_dir / "expanded_component_attribution_stats.csv", [asdict(item) for item in attribution])
    _write_csv(output_dir / "expanded_telemetry_gain_calibration_grid.csv", [asdict(item) for item in grid])
    _write_csv(output_dir / "expanded_telemetry_calibrated_score_records.csv", [asdict(item) for item in calibrated_records])
    _write_csv(output_dir / "expanded_telemetry_distribution_comparison.csv", [asdict(original_dist), asdict(calibrated_dist)])
    if selected:
        _write_json(output_dir / "selected_expanded_telemetry_calibration.json", asdict(selected))

    healthy_component_count = sum(1 for item in attribution if item.healthy_variance)
    min_coverage = min((item.coverage_percent for item in attribution), default=0.0)
    calibration_candidate_count = sum(1 for item in grid if item.calibration_candidate_passed)
    selected_full_pass = bool(selected and selected.calibration_candidate_passed)
    selected_partial = bool(selected and not selected.calibration_candidate_passed)
    std_improvement_ratio = round(calibrated_dist.std_score / max(original_dist.std_score, 1e-9), 10) if calibrated_records else 0.0
    official_above_improvement = round(calibrated_dist.above_070_share_percent - original_dist.above_070_share_percent, 10) if calibrated_records else 0.0
    selected_threshold_share = selected.calibrated_above_threshold_share_percent if selected else 0.0

    blockers: List[str] = []
    if telemetry_report and not telemetry_report.get("next_component_attribution_rerun_required", False):
        blockers.append("SOURCE_TELEMETRY_NOT_READY_FOR_RERUN")
    if not rows:
        blockers.append("NO_EXPANDED_TELEMETRY_RECORDS_FOUND")
    if len(attribution) < active_config["minimum_component_count"]:
        blockers.append("INSUFFICIENT_EXPANDED_COMPONENT_COUNT")
    if healthy_component_count < active_config["minimum_healthy_component_count"]:
        blockers.append("INSUFFICIENT_HEALTHY_COMPONENT_COUNT")
    if min_coverage < active_config["minimum_component_coverage_percent"]:
        blockers.append("INSUFFICIENT_COMPONENT_COVERAGE")
    if not selected:
        blockers.append("NO_EXPANDED_TELEMETRY_CALIBRATION_SELECTED")
    if selected_partial:
        blockers.append("SELECTED_EXPANDED_TELEMETRY_CALIBRATION_PARTIAL_ONLY")
    if calibrated_records and calibrated_dist.std_score <= original_dist.std_score:
        blockers.append("NO_VARIANCE_IMPROVEMENT_VS_ORIGINAL")
    if selected and selected.calibrated_above_threshold_share_percent > active_config["target_hard_max_above_070_percent"]:
        blockers.append("SELECTED_THRESHOLD_SHARE_EXCEEDS_HARD_LIMIT")

    ready = not blockers

    report = {
        "expanded_telemetry_calibration_status": STATUS_COMPLETED,
        "expanded_telemetry_calibration_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_telemetry_report_loaded": bool(telemetry_report),
        "source_telemetry_decision": telemetry_report.get("component_telemetry_decision"),
        "source_expanded_telemetry_record_count": len(rows),
        "expanded_component_attribution_created": bool(attribution),
        "expanded_component_count": len(attribution),
        "healthy_component_count": healthy_component_count,
        "minimum_component_coverage_percent": min_coverage,
        "expanded_gain_calibration_grid_created": bool(grid),
        "expanded_gain_calibration_grid_count": len(grid),
        "expanded_calibration_candidate_count": calibration_candidate_count,
        "selected_expanded_calibration_created": bool(selected),
        "selected_calibration_id": selected.calibration_id if selected else "NONE",
        "selected_component_gain": selected.component_gain if selected else 0.0,
        "selected_repaired_weight": selected.repaired_weight if selected else 0.0,
        "selected_original_weight": selected.original_weight if selected else 0.0,
        "selected_threshold": selected.threshold if selected else 0.0,
        "selected_calibration_full_pass": selected_full_pass,
        "selected_calibration_partial_only": selected_partial,
        "selected_calibration_tier": selected.selection_tier if selected else "NONE",
        "calibrated_score_records_created": bool(calibrated_records),
        "distribution_comparison_created": True,
        "original_score_std": original_dist.std_score,
        "expanded_calibrated_score_std": calibrated_dist.std_score,
        "std_improvement_ratio": std_improvement_ratio,
        "original_p90_score": original_dist.p90_score,
        "expanded_calibrated_p90_score": calibrated_dist.p90_score,
        "original_p95_score": original_dist.p95_score,
        "expanded_calibrated_p95_score": calibrated_dist.p95_score,
        "original_above_070_share_percent": original_dist.above_070_share_percent,
        "expanded_official_above_070_share_percent": calibrated_dist.above_070_share_percent,
        "official_above_070_improvement_percent_points": official_above_improvement,
        "selected_threshold_above_share_percent": selected_threshold_share,
        "target_share_passed": bool(selected and selected.target_share_passed),
        "hard_share_limit_passed": bool(selected and selected.hard_share_limit_passed),
        "variance_passed": bool(selected and selected.variance_passed),
        "p90_range_passed": bool(selected and selected.p90_range_passed),
        "component_count_passed": bool(selected and selected.component_count_passed),
        "expanded_telemetry_calibration_passed": ready,
        "review_only_patch_not_runtime": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_lifecycle_replay_rerun_required": ready,
        "next_r13_1_quality_cemetery_rerun_required": ready,
        "next_r13_2_distribution_rerun_required": ready,
        "next_engine_real_component_source_required": selected_partial,
        "next_paperbroker_shadow_review_allowed": False,
        "next_live_readiness_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "expanded_telemetry_component_calibration_rerun_report.json", report)

    if progress:
        for key in [
            "expanded_telemetry_calibration_status",
            "expanded_telemetry_calibration_decision",
            "version",
            "source_telemetry_decision",
            "source_expanded_telemetry_record_count",
            "expanded_component_count",
            "healthy_component_count",
            "minimum_component_coverage_percent",
            "expanded_gain_calibration_grid_created",
            "expanded_gain_calibration_grid_count",
            "expanded_calibration_candidate_count",
            "selected_expanded_calibration_created",
            "selected_calibration_id",
            "selected_component_gain",
            "selected_repaired_weight",
            "selected_original_weight",
            "selected_threshold",
            "selected_calibration_full_pass",
            "selected_calibration_partial_only",
            "selected_calibration_tier",
            "calibrated_score_records_created",
            "original_score_std",
            "expanded_calibrated_score_std",
            "std_improvement_ratio",
            "original_p90_score",
            "expanded_calibrated_p90_score",
            "original_p95_score",
            "expanded_calibrated_p95_score",
            "original_above_070_share_percent",
            "expanded_official_above_070_share_percent",
            "official_above_070_improvement_percent_points",
            "selected_threshold_above_share_percent",
            "target_share_passed",
            "hard_share_limit_passed",
            "variance_passed",
            "p90_range_passed",
            "component_count_passed",
            "expanded_telemetry_calibration_passed",
            "review_only_patch_not_runtime",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_lifecycle_replay_rerun_required",
            "next_engine_real_component_source_required",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_expanded_telemetry_component_calibration_rerun(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_expanded_telemetry_component_calibration_rerun(
        telemetry_dir=DEFAULT_TELEMETRY_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--telemetry-dir", default=str(DEFAULT_TELEMETRY_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_expanded_telemetry_component_calibration_rerun(
        telemetry_dir=Path(args.telemetry_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
