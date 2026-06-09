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


VERSION = "0.45.6.36-r13.8-r2"
STEP_NAME = "Real Runtime Component Calibration Rerun / Gain-Weight-Threshold Selection"

DEFAULT_R13_10_R1_DIR = Path("memory/runtime_component_telemetry_review_rerun_on_patched_source")
DEFAULT_R13_4_R1_DIR = Path("memory/real_runtime_component_attribution_rerun")
DEFAULT_OUTPUT_DIR = Path("memory/real_runtime_component_calibration_rerun")

STATUS_COMPLETED = "REAL_RUNTIME_COMPONENT_CALIBRATION_RERUN_COMPLETED"
DECISION_READY = "REAL_RUNTIME_COMPONENT_CALIBRATION_READY_FOR_LIFECYCLE_REPLAY_REVIEW"
DECISION_HELD = "REAL_RUNTIME_COMPONENT_CALIBRATION_HELD_FOR_REPAIR"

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

REQUIRED_REAL_COMPONENTS = [
    "momentum_score",
    "trend_score",
    "breakout_score",
    "volume_score",
    "liquidity_score",
    "volatility_score",
    "regime_score",
    "orderflow_proxy_score",
    "conviction_score",
    "risk_context_score",
    "rr_quality_score",
    "noise_penalty_score",
]

DEFAULT_CONFIG = {
    "expected_record_count": 5000,
    "minimum_record_count": 100,
    "minimum_component_count": 12,
    "target_above_threshold_min_percent": 2.0,
    "target_above_threshold_max_percent": 12.0,
    "hard_above_threshold_max_percent": 18.0,
    "minimum_calibrated_std": 0.03,
    "minimum_calibrated_p90": 0.60,
    "maximum_calibrated_p90": 0.90,
    "minimum_signal_component_count": 1,
    "maximum_noisy_component_weight": 0.05,
}

GAIN_GRID = [0.85, 1.0, 1.15, 1.30, 1.50, 1.75]
SIGNAL_WEIGHT_GRID = [0.55, 0.65, 0.75]
NOISY_WEIGHT_GRID = [0.00, 0.025, 0.05]
BASELINE_WEIGHT_GRID = [0.25, 0.35, 0.45]
THRESHOLD_GRID = [0.58, 0.60, 0.62, 0.64, 0.66, 0.68, 0.70]


@dataclass(frozen=True)
class CalibrationGridRecord:
    calibration_id: str
    component_gain: float
    signal_weight: float
    baseline_weight: float
    noisy_weight: float
    threshold: float
    calibrated_mean: float
    calibrated_median: float
    calibrated_std: float
    calibrated_p70: float
    calibrated_p90: float
    calibrated_p95: float
    above_threshold_count: int
    above_threshold_share_percent: float
    target_share_passed: bool
    hard_share_limit_passed: bool
    variance_passed: bool
    p90_range_passed: bool
    calibration_full_pass: bool
    calibration_score: float


@dataclass(frozen=True)
class CalibratedScoreRecord:
    lifecycle_id: str
    symbol: str
    timeframe: str
    market_state: str
    original_entry_stack_score: float
    calibrated_entry_score: float
    calibration_id: str
    threshold: float
    above_threshold: bool
    component_gain: float
    signal_weight: float
    baseline_weight: float
    noisy_weight: float


@dataclass(frozen=True)
class ComponentCalibrationWeightRecord:
    component_name: str
    attribution_tier: str
    abs_correlation_to_entry_score: float
    noisy_component_detected: bool
    component_weight: float
    component_role: str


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


def _bounded(value: float) -> float:
    return max(0.0, min(1.0, value))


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


def _quantile(values: List[float], q: float) -> float:
    if not values:
        return 0.0
    values = sorted(values)
    if len(values) == 1:
        return values[0]
    pos = (len(values) - 1) * q
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return values[lo]
    return values[lo] * (hi - pos) + values[hi] * (pos - lo)


def _load_runtime_records(r13_10_r1_dir: Path) -> List[Dict[str, Any]]:
    return _read_csv(r13_10_r1_dir / "runtime_component_telemetry_review_records.csv")


def _load_attribution_rows(r13_4_r1_dir: Path) -> List[Dict[str, Any]]:
    return _read_csv(r13_4_r1_dir / "real_runtime_component_attribution.csv")


def build_component_weights(
    attribution_rows: List[Dict[str, Any]],
    signal_weight: float,
    noisy_weight: float,
    baseline_weight: float,
) -> List[ComponentCalibrationWeightRecord]:
    rows_by_component = {row.get("component_name"): row for row in attribution_rows}
    raw_weights: Dict[str, float] = {}
    roles: Dict[str, str] = {}

    for component in REQUIRED_REAL_COMPONENTS:
        row = rows_by_component.get(component, {})
        abs_corr = _safe_float(row.get("abs_correlation_to_entry_score"), 0.0)
        noisy = str(row.get("noisy_component_detected", "")).lower() == "true"
        tier = _safe_str(row.get("attribution_tier"), "NEUTRAL")
        if noisy:
            raw = noisy_weight
            role = "NOISY_NEUTRALIZED"
        elif abs_corr >= 0.20:
            raw = signal_weight * max(abs_corr, 0.01)
            role = "PRIMARY_SIGNAL"
        elif abs_corr >= 0.05:
            raw = baseline_weight * max(abs_corr, 0.01)
            role = "SECONDARY_SIGNAL"
        else:
            raw = noisy_weight
            role = "LOW_SIGNAL_GUARD_ONLY"
        raw_weights[component] = raw
        roles[component] = role

    total = sum(raw_weights.values())
    if total <= 0:
        raw_weights = {component: 1.0 / len(REQUIRED_REAL_COMPONENTS) for component in REQUIRED_REAL_COMPONENTS}
        total = sum(raw_weights.values())

    records: List[ComponentCalibrationWeightRecord] = []
    for component in REQUIRED_REAL_COMPONENTS:
        row = rows_by_component.get(component, {})
        records.append(ComponentCalibrationWeightRecord(
            component_name=component,
            attribution_tier=_safe_str(row.get("attribution_tier"), "NEUTRAL"),
            abs_correlation_to_entry_score=round(_safe_float(row.get("abs_correlation_to_entry_score"), 0.0), 10),
            noisy_component_detected=str(row.get("noisy_component_detected", "")).lower() == "true",
            component_weight=round(raw_weights[component] / total, 10),
            component_role=roles[component],
        ))
    return records


def _weighted_component_score(row: Dict[str, Any], weights: List[ComponentCalibrationWeightRecord]) -> float:
    total = 0.0
    for weight in weights:
        total += _safe_float(row.get(weight.component_name), 0.0) * weight.component_weight
    return _bounded(total)


def _calibrated_scores(
    rows: List[Dict[str, Any]],
    weights: List[ComponentCalibrationWeightRecord],
    component_gain: float,
    baseline_weight: float,
) -> List[float]:
    out: List[float] = []
    for row in rows:
        original = _safe_float(row.get("entry_stack_score"), 0.0)
        component_score = _weighted_component_score(row, weights)
        blended = baseline_weight * original + (1.0 - baseline_weight) * component_score
        centered = 0.5 + (blended - 0.5) * component_gain
        out.append(_bounded(centered))
    return out


def run_grid_search(
    rows: List[Dict[str, Any]],
    attribution_rows: List[Dict[str, Any]],
    config: Dict[str, float],
) -> Tuple[List[CalibrationGridRecord], Dict[str, List[ComponentCalibrationWeightRecord]]]:
    grid: List[CalibrationGridRecord] = []
    weight_map: Dict[str, List[ComponentCalibrationWeightRecord]] = {}
    idx = 0

    for gain in GAIN_GRID:
        for signal_weight in SIGNAL_WEIGHT_GRID:
            for baseline_weight in BASELINE_WEIGHT_GRID:
                for noisy_weight in NOISY_WEIGHT_GRID:
                    weights = build_component_weights(attribution_rows, signal_weight, noisy_weight, baseline_weight)
                    scores = _calibrated_scores(rows, weights, gain, baseline_weight)
                    if not scores:
                        continue

                    std = pstdev(scores) if len(scores) > 1 else 0.0
                    p70 = _quantile(scores, 0.70)
                    p90 = _quantile(scores, 0.90)
                    p95 = _quantile(scores, 0.95)
                    for threshold in THRESHOLD_GRID:
                        above = sum(1 for score in scores if score >= threshold)
                        share = above / max(len(scores), 1) * 100.0
                        target = config["target_above_threshold_min_percent"] <= share <= config["target_above_threshold_max_percent"]
                        hard = share <= config["hard_above_threshold_max_percent"]
                        variance = std >= config["minimum_calibrated_std"]
                        p90_ok = config["minimum_calibrated_p90"] <= p90 <= config["maximum_calibrated_p90"]
                        full = target and hard and variance and p90_ok
                        score_value = 0.0
                        if hard:
                            score_value += 20.0
                        if variance:
                            score_value += min(30.0, std * 300.0)
                        if p90_ok:
                            score_value += 20.0
                        score_value += max(0.0, 30.0 - abs(share - 6.0) * 3.0)

                        calibration_id = f"R13_8_R2_CAL_{idx:04d}"
                        grid.append(CalibrationGridRecord(
                            calibration_id=calibration_id,
                            component_gain=round(gain, 10),
                            signal_weight=round(signal_weight, 10),
                            baseline_weight=round(baseline_weight, 10),
                            noisy_weight=round(noisy_weight, 10),
                            threshold=round(threshold, 10),
                            calibrated_mean=round(mean(scores), 10),
                            calibrated_median=round(median(scores), 10),
                            calibrated_std=round(std, 10),
                            calibrated_p70=round(p70, 10),
                            calibrated_p90=round(p90, 10),
                            calibrated_p95=round(p95, 10),
                            above_threshold_count=above,
                            above_threshold_share_percent=round(share, 10),
                            target_share_passed=target,
                            hard_share_limit_passed=hard,
                            variance_passed=variance,
                            p90_range_passed=p90_ok,
                            calibration_full_pass=full,
                            calibration_score=round(score_value, 10),
                        ))
                        weight_map[calibration_id] = weights
                        idx += 1

    return grid, weight_map


def select_calibration(grid: List[CalibrationGridRecord]) -> Optional[CalibrationGridRecord]:
    full = [item for item in grid if item.calibration_full_pass]
    if full:
        return sorted(full, key=lambda x: (-x.calibration_score, abs(x.above_threshold_share_percent - 6.0), -x.calibrated_std))[0]
    safe_partial = [item for item in grid if item.hard_share_limit_passed and item.variance_passed and item.p90_range_passed]
    if safe_partial:
        return sorted(safe_partial, key=lambda x: (-x.calibration_score, abs(x.above_threshold_share_percent - 6.0), -x.calibrated_std))[0]
    return None


def build_calibrated_score_records(
    rows: List[Dict[str, Any]],
    selected: CalibrationGridRecord,
    weights: List[ComponentCalibrationWeightRecord],
) -> List[CalibratedScoreRecord]:
    scores = _calibrated_scores(rows, weights, selected.component_gain, selected.baseline_weight)
    out: List[CalibratedScoreRecord] = []
    for idx, (row, score) in enumerate(zip(rows, scores)):
        out.append(CalibratedScoreRecord(
            lifecycle_id=_safe_str(row.get("lifecycle_id"), f"LIFECYCLE-{idx:04d}"),
            symbol=_safe_str(row.get("symbol"), "UNKNOWN_SYMBOL"),
            timeframe=_safe_str(row.get("timeframe"), "UNKNOWN_TIMEFRAME"),
            market_state=_safe_str(row.get("market_state"), "UNKNOWN_STATE"),
            original_entry_stack_score=round(_safe_float(row.get("entry_stack_score"), 0.0), 10),
            calibrated_entry_score=round(score, 10),
            calibration_id=selected.calibration_id,
            threshold=selected.threshold,
            above_threshold=score >= selected.threshold,
            component_gain=selected.component_gain,
            signal_weight=selected.signal_weight,
            baseline_weight=selected.baseline_weight,
            noisy_weight=selected.noisy_weight,
        ))
    return out


def run_real_runtime_component_calibration_rerun(
    r13_10_r1_dir: Path | str = DEFAULT_R13_10_R1_DIR,
    r13_4_r1_dir: Path | str = DEFAULT_R13_4_R1_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    r13_10_r1_dir = Path(r13_10_r1_dir)
    r13_4_r1_dir = Path(r13_4_r1_dir)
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

    source_r13_10 = _read_json(r13_10_r1_dir / "runtime_component_telemetry_review_rerun_report.json")
    source_r13_4 = _read_json(r13_4_r1_dir / "real_runtime_component_attribution_rerun_report.json")
    rows = _read_csv(r13_10_r1_dir / "runtime_component_telemetry_review_records.csv")
    attribution_rows = _load_attribution_rows(r13_4_r1_dir)

    grid, weight_map = run_grid_search(rows, attribution_rows, active_config)
    selected = select_calibration(grid)
    selected_weights = weight_map.get(selected.calibration_id, []) if selected else []
    score_records = build_calibrated_score_records(rows, selected, selected_weights) if selected else []

    _write_csv(output_dir / "real_runtime_component_calibration_grid.csv", [asdict(item) for item in grid])
    _write_csv(output_dir / "selected_component_calibration_weights.csv", [asdict(item) for item in selected_weights])
    _write_csv(output_dir / "real_runtime_component_calibrated_scores.csv", [asdict(item) for item in score_records])

    full_candidate_count = sum(1 for item in grid if item.calibration_full_pass)
    safe_partial_count = sum(1 for item in grid if item.hard_share_limit_passed and item.variance_passed and item.p90_range_passed)
    noisy_weight_max = max((item.component_weight for item in selected_weights if item.noisy_component_detected), default=0.0)
    selected_created = selected is not None
    selected_full_pass = bool(selected and selected.calibration_full_pass)
    selected_safe_partial = bool(selected and not selected.calibration_full_pass)
    calibrated_score_count = len(score_records)
    above_count = sum(1 for item in score_records if item.above_threshold)
    above_share = above_count / max(calibrated_score_count, 1) * 100.0

    blockers: List[str] = []
    if source_r13_10 and not source_r13_10.get("next_r13_8_calibration_rerun_required", False):
        blockers.append("SOURCE_R13_10_R1_NOT_READY_FOR_CALIBRATION")
    if source_r13_4 and not source_r13_4.get("next_r13_8_calibration_rerun_required", False):
        blockers.append("SOURCE_R13_4_R1_NOT_READY_FOR_CALIBRATION")
    if len(rows) < active_config["minimum_record_count"]:
        blockers.append("INSUFFICIENT_RUNTIME_COMPONENT_RECORDS")
    if len(attribution_rows) < active_config["minimum_component_count"]:
        blockers.append("INSUFFICIENT_ATTRIBUTION_COMPONENTS")
    if not selected_created:
        blockers.append("NO_SAFE_CALIBRATION_SELECTED")
    if selected_created and not selected.hard_share_limit_passed:
        blockers.append("CALIBRATION_OVERSHOOT_HARD_LIMIT")
    if selected_created and noisy_weight_max > active_config["maximum_noisy_component_weight"]:
        blockers.append("NOISY_COMPONENT_WEIGHT_TOO_HIGH")
    if selected_created and not selected.variance_passed:
        blockers.append("CALIBRATION_VARIANCE_TOO_LOW")

    ready = not blockers and selected_created and (selected_full_pass or selected_safe_partial)

    report = {
        "real_runtime_component_calibration_status": STATUS_COMPLETED,
        "real_runtime_component_calibration_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r13_10_r1_report_loaded": bool(source_r13_10),
        "source_r13_10_r1_decision": source_r13_10.get("runtime_component_telemetry_rerun_decision"),
        "source_r13_4_r1_report_loaded": bool(source_r13_4),
        "source_r13_4_r1_decision": source_r13_4.get("real_runtime_component_attribution_decision"),
        "runtime_component_record_count": len(rows),
        "record_count_matches_expected": len(rows) == int(active_config["expected_record_count"]),
        "attribution_component_count": len(attribution_rows),
        "calibration_grid_created": bool(grid),
        "calibration_grid_count": len(grid),
        "full_calibration_candidate_count": full_candidate_count,
        "safe_partial_calibration_candidate_count": safe_partial_count,
        "selected_calibration_created": selected_created,
        "selected_calibration_id": selected.calibration_id if selected else "NONE",
        "selected_calibration_full_pass": selected_full_pass,
        "selected_calibration_safe_partial": selected_safe_partial,
        "selected_component_gain": selected.component_gain if selected else 0.0,
        "selected_signal_weight": selected.signal_weight if selected else 0.0,
        "selected_baseline_weight": selected.baseline_weight if selected else 0.0,
        "selected_noisy_weight": selected.noisy_weight if selected else 0.0,
        "selected_threshold": selected.threshold if selected else 0.0,
        "selected_calibrated_std": selected.calibrated_std if selected else 0.0,
        "selected_calibrated_p90": selected.calibrated_p90 if selected else 0.0,
        "selected_above_threshold_count": above_count,
        "selected_above_threshold_share_percent": round(above_share, 10),
        "target_share_passed": bool(selected.target_share_passed) if selected else False,
        "hard_share_limit_passed": bool(selected.hard_share_limit_passed) if selected else False,
        "variance_passed": bool(selected.variance_passed) if selected else False,
        "p90_range_passed": bool(selected.p90_range_passed) if selected else False,
        "selected_weight_record_count": len(selected_weights),
        "max_noisy_component_weight": round(noisy_weight_max, 10),
        "calibrated_score_records_created": bool(score_records),
        "calibrated_score_record_count": calibrated_score_count,
        "overshoot_prevented": bool(selected and selected.hard_share_limit_passed),
        "real_runtime_component_calibration_passed": ready,
        "review_only_patch_not_runtime": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_lifecycle_replay_review_required": ready,
        "next_lifecycle_replay_rerun_allowed": False,
        "next_paperbroker_shadow_review_allowed": False,
        "next_live_readiness_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "real_runtime_component_calibration_rerun_report.json", report)

    if progress:
        for key in [
            "real_runtime_component_calibration_status",
            "real_runtime_component_calibration_decision",
            "version",
            "source_r13_10_r1_decision",
            "source_r13_4_r1_decision",
            "runtime_component_record_count",
            "record_count_matches_expected",
            "attribution_component_count",
            "calibration_grid_count",
            "full_calibration_candidate_count",
            "safe_partial_calibration_candidate_count",
            "selected_calibration_created",
            "selected_calibration_id",
            "selected_calibration_full_pass",
            "selected_calibration_safe_partial",
            "selected_component_gain",
            "selected_signal_weight",
            "selected_baseline_weight",
            "selected_noisy_weight",
            "selected_threshold",
            "selected_calibrated_std",
            "selected_calibrated_p90",
            "selected_above_threshold_share_percent",
            "target_share_passed",
            "hard_share_limit_passed",
            "variance_passed",
            "p90_range_passed",
            "max_noisy_component_weight",
            "calibrated_score_record_count",
            "overshoot_prevented",
            "real_runtime_component_calibration_passed",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_lifecycle_replay_review_required",
            "next_lifecycle_replay_rerun_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_real_runtime_component_calibration_rerun(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_real_runtime_component_calibration_rerun(
        r13_10_r1_dir=DEFAULT_R13_10_R1_DIR,
        r13_4_r1_dir=DEFAULT_R13_4_R1_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--r13-10-r1-dir", default=str(DEFAULT_R13_10_R1_DIR))
    parser.add_argument("--r13-4-r1-dir", default=str(DEFAULT_R13_4_R1_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_real_runtime_component_calibration_rerun(
        r13_10_r1_dir=Path(args.r13_10_r1_dir),
        r13_4_r1_dir=Path(args.r13_4_r1_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
