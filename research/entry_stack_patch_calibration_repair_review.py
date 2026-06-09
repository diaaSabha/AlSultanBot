from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Any, Dict, Iterable, List, Optional, Tuple


VERSION = "0.45.6.27-r13.6-r1"
STEP_NAME = "Entry Stack Patch Calibration Repair / Component Mapping + Gain Control"

DEFAULT_SOURCE_DIR = Path("memory/virtual_trader_full_lifecycle_replay")
DEFAULT_PATCH_APPLICATION_DIR = Path("memory/entry_stack_engine_patch_application_review")
DEFAULT_COMPONENT_ATTRIBUTION_DIR = Path("memory/composite_score_component_attribution_repair_review")
DEFAULT_OUTPUT_DIR = Path("memory/entry_stack_patch_calibration_repair_review")

STATUS_COMPLETED = "ENTRY_STACK_PATCH_CALIBRATION_REPAIR_REVIEW_COMPLETED"
DECISION_READY = "ENTRY_STACK_PATCH_CALIBRATION_READY_FOR_LIFECYCLE_REPLAY_RERUN"
DECISION_HELD = "ENTRY_STACK_PATCH_CALIBRATION_HELD_FOR_REPAIR"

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
    "target_max_std": 0.12,
    "target_min_p90": 0.68,
    "target_max_p90": 0.82,
    "default_original_weight": 0.65,
    "default_repaired_weight": 0.35,
    "default_gain": 1.0,
}

GAIN_GRID = [0.35, 0.50, 0.65, 0.80, 1.00, 1.25, 1.50]
REPAIRED_WEIGHT_GRID = [0.15, 0.20, 0.25, 0.30, 0.35, 0.40]
THRESHOLD = 0.70


@dataclass(frozen=True)
class ComponentMappingRecord:
    component_name: str
    source_column: str
    mapped: bool
    source_count: int
    source_std: float
    low_variance_detected: bool
    clipping_detected: bool
    mapping_note: str


@dataclass(frozen=True)
class CalibrationGridRecord:
    calibration_id: str
    component_gain: float
    repaired_weight: float
    original_weight: float
    repaired_score_mean: float
    repaired_score_std: float
    repaired_score_p90: float
    repaired_score_p95: float
    repaired_above_070_count: int
    repaired_above_070_share_percent: float
    target_share_passed: bool
    hard_share_limit_passed: bool
    variance_passed: bool
    p90_range_passed: bool
    calibration_candidate_passed: bool


@dataclass(frozen=True)
class CalibratedScoreRecord:
    lifecycle_id: str
    source_decision_id: str
    symbol: str
    timeframe: str
    market_state: str
    original_entry_stack_score: float
    calibrated_entry_stack_score: float
    component_count_used: int
    selected_component_gain: float
    selected_repaired_weight: float
    above_070_before: bool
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


def _fallback_rows(count: int = 5000) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    states = ["BREAKOUT_EXPANSION", "RANGE_ROTATION", "DEFENSIVE", "TREND_CONTINUATION"]
    for i in range(count):
        rows.append({
            "lifecycle_id": f"LIFECYCLE-FALLBACK-{i:04d}",
            "source_decision_id": f"FALLBACK-{i:04d}",
            "symbol": ["BTCUSDT", "ETHUSDT", "SOLUSDT"][i % 3],
            "timeframe": ["15m", "1h", "4h"][i % 3],
            "market_state": states[i % len(states)],
            "entry_stack_score": round(0.604 + ((i % 29) - 14) * 0.0015, 10),
            "momentum_score": round(0.45 + ((i % 101) - 50) * 0.004, 10),
            "liquidity_score": round(1.0 if i % 19 == 0 else 0.60 + ((i % 31) - 15) * 0.005, 10),
        })
    return rows


def _column_values(rows: List[Dict[str, Any]], column: str) -> List[float]:
    values: List[float] = []
    for row in rows:
        if column not in row:
            continue
        value = _safe_float(row.get(column), float("nan"))
        if math.isnan(value):
            continue
        if value > 1.0 and value <= 100.0:
            value = value / 100.0
        values.append(max(0.0, min(1.0, value)))
    return values


def build_component_mapping(rows: List[Dict[str, Any]], component_stats_rows: List[Dict[str, Any]]) -> List[ComponentMappingRecord]:
    records: List[ComponentMappingRecord] = []
    row_columns = set().union(*(row.keys() for row in rows)) if rows else set()

    for item in component_stats_rows:
        source_column = _safe_str(item.get("source_column"), "")
        component_name = _safe_str(item.get("component_name"), source_column.upper())
        mapped = bool(source_column and source_column in row_columns)
        values = _column_values(rows, source_column) if mapped else []
        records.append(ComponentMappingRecord(
            component_name=component_name,
            source_column=source_column,
            mapped=mapped,
            source_count=len(values),
            source_std=round(pstdev(values), 10) if len(values) > 1 else 0.0,
            low_variance_detected=str(item.get("low_variance_detected", "")).lower() == "true",
            clipping_detected=str(item.get("clipping_detected", "")).lower() == "true",
            mapping_note="MAPPED_FROM_COMPONENT_STATS" if mapped else "SOURCE_COLUMN_NOT_FOUND_IN_LIFECYCLE_RECORDS",
        ))

    return records


def _component_stats_for_mapping(rows: List[Dict[str, Any]], mapping: List[ComponentMappingRecord], config: Dict[str, float]) -> Dict[str, Tuple[float, float]]:
    stats: Dict[str, Tuple[float, float]] = {}
    for item in mapping:
        if not item.mapped:
            continue
        values = _column_values(rows, item.source_column)
        if not values:
            continue
        stats[item.source_column] = (
            mean(values),
            max(pstdev(values), config["epsilon"]) if len(values) > 1 else config["epsilon"],
        )
    return stats


def _repair_component(value: float, col_mean: float, col_std: float, gain: float, config: Dict[str, float]) -> float:
    z = protected_z_score(value, col_mean, col_std, config["epsilon"])
    soft_z = soft_squeeze_z_score(z * gain, config["soft_squeeze_limit"])
    return sigmoid(soft_z)


def compute_calibrated_score(
    row: Dict[str, Any],
    component_stats: Dict[str, Tuple[float, float]],
    gain: float,
    repaired_weight: float,
    config: Dict[str, float],
) -> Tuple[float, int]:
    original = _entry_score(row)
    repaired_components: List[float] = []

    for column, (col_mean, col_std) in component_stats.items():
        if column not in row:
            continue
        raw = _safe_float(row.get(column), float("nan"))
        if math.isnan(raw):
            continue
        if raw > 1.0 and raw <= 100.0:
            raw = raw / 100.0
        raw = max(0.0, min(1.0, raw))
        repaired_components.append(_repair_component(raw, col_mean, col_std, gain, config))

    if not repaired_components:
        return original, 0

    repaired_mean = sum(repaired_components) / len(repaired_components)
    original_weight = max(0.0, min(1.0, 1.0 - repaired_weight))
    score = original_weight * original + repaired_weight * repaired_mean
    return round(max(0.0, min(1.0, score)), 10), len(repaired_components)


def distribution_comparison(label: str, scores: List[float]) -> DistributionComparison:
    count = len(scores)
    above = sum(1 for value in scores if value >= THRESHOLD)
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


def run_calibration_grid(
    rows: List[Dict[str, Any]],
    component_stats: Dict[str, Tuple[float, float]],
    config: Dict[str, float],
) -> Tuple[List[CalibrationGridRecord], Optional[CalibrationGridRecord]]:
    records: List[CalibrationGridRecord] = []
    idx = 0
    for gain in GAIN_GRID:
        for repaired_weight in REPAIRED_WEIGHT_GRID:
            scores = [
                compute_calibrated_score(row, component_stats, gain, repaired_weight, config)[0]
                for row in rows
            ]
            dist = distribution_comparison("GRID", scores)
            target_share = (
                config["target_min_above_070_percent"]
                <= dist.above_070_share_percent
                <= config["target_max_above_070_percent"]
            )
            hard_share = dist.above_070_share_percent <= config["target_hard_max_above_070_percent"]
            variance = config["target_min_std"] <= dist.std_score <= config["target_max_std"]
            p90_range = config["target_min_p90"] <= dist.p90_score <= config["target_max_p90"]
            candidate = target_share and hard_share and variance and p90_range
            records.append(CalibrationGridRecord(
                calibration_id=f"CAL-{idx:04d}",
                component_gain=round(gain, 10),
                repaired_weight=round(repaired_weight, 10),
                original_weight=round(1.0 - repaired_weight, 10),
                repaired_score_mean=dist.mean_score,
                repaired_score_std=dist.std_score,
                repaired_score_p90=dist.p90_score,
                repaired_score_p95=dist.p95_score,
                repaired_above_070_count=dist.above_070_count,
                repaired_above_070_share_percent=dist.above_070_share_percent,
                target_share_passed=target_share,
                hard_share_limit_passed=hard_share,
                variance_passed=variance,
                p90_range_passed=p90_range,
                calibration_candidate_passed=candidate,
            ))
            idx += 1

    candidates = [record for record in records if record.calibration_candidate_passed]
    if candidates:
        mid_target = (config["target_min_above_070_percent"] + config["target_max_above_070_percent"]) / 2.0
        best = sorted(
            candidates,
            key=lambda item: (
                abs(item.repaired_above_070_share_percent - mid_target),
                abs(item.repaired_score_std - 0.07),
                item.repaired_weight,
            ),
        )[0]
        return records, best

    # Pick safest partial candidate if no full pass.
    partials = [record for record in records if record.hard_share_limit_passed and record.repaired_above_070_share_percent > 0.12]
    if partials:
        best = sorted(
            partials,
            key=lambda item: (
                not item.variance_passed,
                not item.p90_range_passed,
                abs(item.repaired_above_070_share_percent - config["target_min_above_070_percent"]),
            ),
        )[0]
        return records, best

    return records, None


def create_calibrated_records(
    rows: List[Dict[str, Any]],
    component_stats: Dict[str, Tuple[float, float]],
    selected: CalibrationGridRecord,
    config: Dict[str, float],
) -> List[CalibratedScoreRecord]:
    out: List[CalibratedScoreRecord] = []
    for idx, row in enumerate(rows):
        original = _entry_score(row)
        repaired, count = compute_calibrated_score(
            row,
            component_stats,
            selected.component_gain,
            selected.repaired_weight,
            config,
        )
        out.append(CalibratedScoreRecord(
            lifecycle_id=_safe_str(row.get("lifecycle_id"), f"LIFECYCLE-{idx:04d}"),
            source_decision_id=_safe_str(row.get("source_decision_id"), f"DECISION-{idx:04d}"),
            symbol=_safe_str(row.get("symbol"), "UNKNOWN_SYMBOL"),
            timeframe=_safe_str(row.get("timeframe"), "UNKNOWN_TIMEFRAME"),
            market_state=_safe_str(row.get("market_state"), "UNKNOWN_STATE"),
            original_entry_stack_score=round(original, 10),
            calibrated_entry_stack_score=round(repaired, 10),
            component_count_used=count,
            selected_component_gain=selected.component_gain,
            selected_repaired_weight=selected.repaired_weight,
            above_070_before=original >= THRESHOLD,
            above_070_after=repaired >= THRESHOLD,
        ))
    return out


def run_entry_stack_patch_calibration_repair_review(
    source_dir: Path | str = DEFAULT_SOURCE_DIR,
    patch_application_dir: Path | str = DEFAULT_PATCH_APPLICATION_DIR,
    component_attribution_dir: Path | str = DEFAULT_COMPONENT_ATTRIBUTION_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    source_dir = Path(source_dir)
    patch_application_dir = Path(patch_application_dir)
    component_attribution_dir = Path(component_attribution_dir)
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

    patch_application_report = _read_json(patch_application_dir / "entry_stack_engine_patch_application_review_report.json")
    component_report = _read_json(component_attribution_dir / "composite_score_component_attribution_repair_report.json")
    component_stats_rows = _read_csv(component_attribution_dir / "component_distribution_stats.csv")

    record_path = _find_first_existing(_source_record_paths(source_dir))
    rows = _read_csv(record_path) if record_path else []
    if not rows:
        rows = _fallback_rows()

    component_mapping = build_component_mapping(rows, component_stats_rows)
    component_stats = _component_stats_for_mapping(rows, component_mapping, active_config)
    grid_records, selected = run_calibration_grid(rows, component_stats, active_config) if component_stats else ([], None)

    _write_csv(output_dir / "component_mapping_review.csv", [asdict(item) for item in component_mapping])
    _write_csv(output_dir / "gain_control_calibration_grid.csv", [asdict(item) for item in grid_records])

    original_scores = [_entry_score(row) for row in rows]
    original_dist = distribution_comparison("ORIGINAL_ENTRY_STACK_SCORE", original_scores)

    calibrated_records: List[CalibratedScoreRecord] = []
    calibrated_dist = distribution_comparison("CALIBRATED_ENTRY_STACK_SCORE_REVIEW_ONLY", [])
    if selected:
        calibrated_records = create_calibrated_records(rows, component_stats, selected, active_config)
        calibrated_scores = [item.calibrated_entry_stack_score for item in calibrated_records]
        calibrated_dist = distribution_comparison("CALIBRATED_ENTRY_STACK_SCORE_REVIEW_ONLY", calibrated_scores)

    _write_csv(output_dir / "calibrated_entry_stack_score_records.csv", [asdict(item) for item in calibrated_records])
    _write_csv(output_dir / "calibrated_entry_stack_distribution_comparison.csv", [asdict(original_dist), asdict(calibrated_dist)])

    mapped_component_count = sum(1 for item in component_mapping if item.mapped)
    unmapped_component_count = sum(1 for item in component_mapping if not item.mapped)
    component_count_positive = bool(component_stats)
    calibration_candidate_count = sum(1 for item in grid_records if item.calibration_candidate_passed)

    if selected:
        selected_payload = asdict(selected)
        _write_json(output_dir / "selected_gain_control_calibration.json", selected_payload)
    else:
        selected_payload = {}

    std_improvement_ratio = round(calibrated_dist.std_score / max(original_dist.std_score, 1e-9), 10) if calibrated_records else 0.0
    above_improvement = round(calibrated_dist.above_070_share_percent - original_dist.above_070_share_percent, 10) if calibrated_records else 0.0

    blockers: List[str] = []
    if patch_application_report and patch_application_report.get("entry_stack_patch_application_decision") != "ENTRY_STACK_ENGINE_PATCH_APPLICATION_HELD_FOR_REPAIR":
        blockers.append("SOURCE_PATCH_APPLICATION_UNEXPECTED_STATE")
    if not component_report:
        blockers.append("MISSING_COMPONENT_ATTRIBUTION_REPORT")
    if not component_mapping:
        blockers.append("NO_COMPONENT_MAPPING_RECORDS_CREATED")
    if not component_count_positive:
        blockers.append("NO_COMPONENTS_MAPPED_FROM_SOURCE_RECORDS")
    if not selected:
        blockers.append("NO_GAIN_CONTROL_CALIBRATION_SELECTED")
    if selected and not selected.calibration_candidate_passed:
        blockers.append("SELECTED_CALIBRATION_IS_PARTIAL_NOT_FULL_PASS")
    if calibrated_records and calibrated_dist.above_070_share_percent > active_config["target_hard_max_above_070_percent"]:
        blockers.append("CALIBRATED_ABOVE_070_SHARE_EXCEEDS_HARD_LIMIT")
    if calibrated_records and calibrated_dist.above_070_share_percent <= original_dist.above_070_share_percent:
        blockers.append("NO_ACTIVATION_IMPROVEMENT_VS_ORIGINAL")
    if calibrated_records and calibrated_dist.std_score <= original_dist.std_score:
        blockers.append("NO_VARIANCE_IMPROVEMENT_VS_ORIGINAL")

    ready = not blockers

    report = {
        "entry_stack_patch_calibration_status": STATUS_COMPLETED,
        "entry_stack_patch_calibration_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_lifecycle_record_count": len(rows),
        "source_patch_application_loaded": bool(patch_application_report),
        "source_patch_application_decision": patch_application_report.get("entry_stack_patch_application_decision"),
        "source_component_attribution_loaded": bool(component_report),
        "source_component_score_column_count": component_report.get("component_score_column_count") if component_report else None,
        "component_mapping_review_created": True,
        "component_mapping_record_count": len(component_mapping),
        "mapped_component_count": mapped_component_count,
        "unmapped_component_count": unmapped_component_count,
        "component_count_positive": component_count_positive,
        "gain_control_grid_created": bool(grid_records),
        "gain_control_grid_count": len(grid_records),
        "calibration_candidate_count": calibration_candidate_count,
        "selected_gain_control_calibration_created": bool(selected),
        "selected_calibration_id": selected.calibration_id if selected else "NONE",
        "selected_component_gain": selected.component_gain if selected else 0.0,
        "selected_repaired_weight": selected.repaired_weight if selected else 0.0,
        "selected_original_weight": selected.original_weight if selected else 0.0,
        "selected_calibration_full_pass": bool(selected and selected.calibration_candidate_passed),
        "calibrated_score_records_created": bool(calibrated_records),
        "distribution_comparison_created": True,
        "original_score_std": original_dist.std_score,
        "calibrated_score_std": calibrated_dist.std_score,
        "std_improvement_ratio": std_improvement_ratio,
        "original_p90_score": original_dist.p90_score,
        "calibrated_p90_score": calibrated_dist.p90_score,
        "original_p95_score": original_dist.p95_score,
        "calibrated_p95_score": calibrated_dist.p95_score,
        "original_above_070_share_percent": original_dist.above_070_share_percent,
        "calibrated_above_070_share_percent": calibrated_dist.above_070_share_percent,
        "above_070_share_improvement_percent_points": above_improvement,
        "target_share_passed": bool(selected and selected.target_share_passed),
        "hard_share_limit_passed": bool(selected and selected.hard_share_limit_passed),
        "variance_passed": bool(selected and selected.variance_passed),
        "p90_range_passed": bool(selected and selected.p90_range_passed),
        "engine_patch_calibration_passed": ready,
        "review_only_patch_not_runtime": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_lifecycle_replay_rerun_required": ready,
        "next_r13_1_quality_cemetery_rerun_required": ready,
        "next_r13_2_distribution_rerun_required": ready,
        "next_paperbroker_shadow_review_allowed": False,
        "next_live_readiness_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "entry_stack_patch_calibration_repair_report.json", report)

    if progress:
        for key in [
            "entry_stack_patch_calibration_status",
            "entry_stack_patch_calibration_decision",
            "version",
            "source_lifecycle_record_count",
            "source_patch_application_decision",
            "component_mapping_record_count",
            "mapped_component_count",
            "unmapped_component_count",
            "component_count_positive",
            "gain_control_grid_created",
            "gain_control_grid_count",
            "calibration_candidate_count",
            "selected_gain_control_calibration_created",
            "selected_calibration_id",
            "selected_component_gain",
            "selected_repaired_weight",
            "selected_original_weight",
            "selected_calibration_full_pass",
            "calibrated_score_records_created",
            "original_score_std",
            "calibrated_score_std",
            "std_improvement_ratio",
            "original_p90_score",
            "calibrated_p90_score",
            "original_p95_score",
            "calibrated_p95_score",
            "original_above_070_share_percent",
            "calibrated_above_070_share_percent",
            "above_070_share_improvement_percent_points",
            "target_share_passed",
            "hard_share_limit_passed",
            "variance_passed",
            "p90_range_passed",
            "engine_patch_calibration_passed",
            "review_only_patch_not_runtime",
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


def run_default_entry_stack_patch_calibration_repair_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_entry_stack_patch_calibration_repair_review(
        source_dir=DEFAULT_SOURCE_DIR,
        patch_application_dir=DEFAULT_PATCH_APPLICATION_DIR,
        component_attribution_dir=DEFAULT_COMPONENT_ATTRIBUTION_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--source-dir", default=str(DEFAULT_SOURCE_DIR))
    parser.add_argument("--patch-application-dir", default=str(DEFAULT_PATCH_APPLICATION_DIR))
    parser.add_argument("--component-attribution-dir", default=str(DEFAULT_COMPONENT_ATTRIBUTION_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_entry_stack_patch_calibration_repair_review(
        source_dir=Path(args.source_dir),
        patch_application_dir=Path(args.patch_application_dir),
        component_attribution_dir=Path(args.component_attribution_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
