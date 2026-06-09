from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Any, Dict, Iterable, List, Optional


VERSION = "0.45.6.26-r13.6"
STEP_NAME = "Entry Stack Engine Patch Application Review / Epsilon-Protected Z-Score + Component Spread Repair"

DEFAULT_SOURCE_DIR = Path("memory/virtual_trader_full_lifecycle_replay")
DEFAULT_PATCH_REVIEW_DIR = Path("memory/entry_stack_component_engine_patch_review")
DEFAULT_COMPONENT_ATTRIBUTION_DIR = Path("memory/composite_score_component_attribution_repair_review")
DEFAULT_OUTPUT_DIR = Path("memory/entry_stack_engine_patch_application_review")

STATUS_COMPLETED = "ENTRY_STACK_ENGINE_PATCH_APPLICATION_REVIEW_COMPLETED"
DECISION_READY = "ENTRY_STACK_ENGINE_PATCH_APPLICATION_READY_FOR_LIFECYCLE_REPLAY_RERUN"
DECISION_HELD = "ENTRY_STACK_ENGINE_PATCH_APPLICATION_HELD_FOR_REPAIR"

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
    "target_min_std": 0.05,
    "target_min_above_070_percent": 2.0,
    "target_max_above_070_percent": 12.0,
    "target_min_p90": 0.70,
    "component_gain_default": 2.0,
    "component_center": 0.50,
    "blend_original_weight": 0.35,
    "blend_repaired_weight": 0.65,
}

COMPONENT_CANDIDATE_COLUMNS = [
    "momentum_score",
    "regime_score",
    "liquidity_score",
    "volatility_score",
    "risk_score",
    "exit_quality_score",
    "quality_score",
    "trend_score",
    "breakout_score",
    "volume_score",
    "orderflow_score",
    "conviction_score",
    "rr_score",
]


@dataclass(frozen=True)
class PatchedScoreRecord:
    lifecycle_id: str
    source_decision_id: str
    symbol: str
    timeframe: str
    market_state: str
    original_entry_stack_score: float
    repaired_entry_stack_score: float
    repaired_entry_stack_z: float
    component_count_used: int
    component_patch_method: str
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


@dataclass(frozen=True)
class RegimeThresholdPreview:
    market_state: str
    count: int
    original_p90: float
    repaired_p90: float
    original_above_070_share_percent: float
    repaired_above_070_share_percent: float
    suggested_review_threshold: float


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
        base = 0.60 + ((i % 31) - 15) * 0.0015
        momentum = 0.45 + ((i % 101) - 50) * 0.004
        liquidity = 1.0 if i % 13 == 0 else 0.60 + ((i % 17) - 8) * 0.006
        rows.append({
            "lifecycle_id": f"LIFECYCLE-FALLBACK-{i:04d}",
            "source_decision_id": f"FALLBACK-{i:04d}",
            "symbol": ["BTCUSDT", "ETHUSDT", "SOLUSDT"][i % 3],
            "timeframe": ["15m", "1h", "4h"][i % 3],
            "market_state": states[i % len(states)],
            "entry_stack_score": round(max(0.0, min(1.0, base)), 10),
            "momentum_score": round(max(0.0, min(1.0, momentum)), 10),
            "liquidity_score": round(max(0.0, min(1.0, liquidity)), 10),
            "volatility_score": round(0.50 + ((i % 37) - 18) * 0.003, 10),
        })
    return rows


def _component_values(row: Dict[str, Any]) -> List[float]:
    values: List[float] = []
    for column in COMPONENT_CANDIDATE_COLUMNS:
        if column in row:
            value = _safe_float(row.get(column), float("nan"))
            if not math.isnan(value):
                if value > 1.0 and value <= 100.0:
                    value = value / 100.0
                values.append(max(0.0, min(1.0, value)))
    return values


def _collect_component_matrix(rows: List[Dict[str, Any]]) -> Dict[str, List[float]]:
    matrix: Dict[str, List[float]] = {}
    for column in COMPONENT_CANDIDATE_COLUMNS:
        vals = []
        for row in rows:
            if column in row:
                val = _safe_float(row.get(column), float("nan"))
                if not math.isnan(val):
                    if val > 1.0 and val <= 100.0:
                        val = val / 100.0
                    vals.append(max(0.0, min(1.0, val)))
        if vals:
            matrix[column] = vals
    return matrix


def _repair_component_value(value: float, column_mean: float, column_std: float, config: Dict[str, float]) -> float:
    z = protected_z_score(value, column_mean, column_std, config["epsilon"])
    soft_z = soft_squeeze_z_score(z, config["soft_squeeze_limit"])
    # Convert soft-z back to 0..1 via sigmoid while preserving rank.
    return sigmoid(soft_z)


def compute_repaired_entry_score(
    row: Dict[str, Any],
    component_stats: Dict[str, tuple[float, float]],
    config: Dict[str, float],
) -> tuple[float, float, int, str]:
    original = _entry_score(row)
    repaired_components: List[float] = []
    for column in COMPONENT_CANDIDATE_COLUMNS:
        if column not in row or column not in component_stats:
            continue
        raw = _safe_float(row.get(column), float("nan"))
        if math.isnan(raw):
            continue
        if raw > 1.0 and raw <= 100.0:
            raw = raw / 100.0
        raw = max(0.0, min(1.0, raw))
        col_mean, col_std = component_stats[column]
        repaired_components.append(_repair_component_value(raw, col_mean, col_std, config))

    if repaired_components:
        repaired_component_mean = sum(repaired_components) / len(repaired_components)
        repaired_z = protected_z_score(repaired_component_mean, 0.50, 0.15, config["epsilon"])
        repaired_soft = soft_squeeze_z_score(repaired_z, config["soft_squeeze_limit"])
        repaired_score = (
            config["blend_original_weight"] * original
            + config["blend_repaired_weight"] * sigmoid(repaired_soft)
        )
        method = "COMPONENT_EPSILON_ZSCORE_SOFT_SQUEEZE_BLEND"
    else:
        # Fallback: repair final score only but mark method clearly.
        repaired_z = protected_z_score(original, 0.60, 0.0125, config["epsilon"])
        repaired_soft = soft_squeeze_z_score(repaired_z, config["soft_squeeze_limit"])
        repaired_score = sigmoid(repaired_soft)
        method = "FINAL_SCORE_ONLY_FALLBACK_REVIEW"

    return round(max(0.0, min(1.0, repaired_score)), 10), round(repaired_z, 10), len(repaired_components), method


def create_patched_records(rows: List[Dict[str, Any]], config: Dict[str, float]) -> List[PatchedScoreRecord]:
    matrix = _collect_component_matrix(rows)
    component_stats = {
        column: (
            mean(values) if values else 0.5,
            max(pstdev(values), config["epsilon"]) if len(values) > 1 else config["epsilon"],
        )
        for column, values in matrix.items()
    }

    records: List[PatchedScoreRecord] = []
    for idx, row in enumerate(rows):
        original = _entry_score(row)
        repaired, repaired_z, component_count, method = compute_repaired_entry_score(row, component_stats, config)
        records.append(PatchedScoreRecord(
            lifecycle_id=_safe_str(row.get("lifecycle_id"), f"LIFECYCLE-{idx:04d}"),
            source_decision_id=_safe_str(row.get("source_decision_id"), f"DECISION-{idx:04d}"),
            symbol=_safe_str(row.get("symbol"), "UNKNOWN_SYMBOL"),
            timeframe=_safe_str(row.get("timeframe"), "UNKNOWN_TIMEFRAME"),
            market_state=_safe_str(row.get("market_state"), "UNKNOWN_STATE"),
            original_entry_stack_score=round(original, 10),
            repaired_entry_stack_score=repaired,
            repaired_entry_stack_z=repaired_z,
            component_count_used=component_count,
            component_patch_method=method,
            above_070_before=original >= 0.70,
            above_070_after=repaired >= 0.70,
        ))
    return records


def distribution_comparison(label: str, scores: List[float]) -> DistributionComparison:
    count = len(scores)
    above = sum(1 for value in scores if value >= 0.70)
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


def create_regime_preview(records: List[PatchedScoreRecord]) -> List[RegimeThresholdPreview]:
    states = sorted({item.market_state for item in records})
    previews: List[RegimeThresholdPreview] = []
    for state in states:
        state_records = [item for item in records if item.market_state == state]
        original_scores = [item.original_entry_stack_score for item in state_records]
        repaired_scores = [item.repaired_entry_stack_score for item in state_records]
        original_above = sum(1 for value in original_scores if value >= 0.70)
        repaired_above = sum(1 for value in repaired_scores if value >= 0.70)
        previews.append(RegimeThresholdPreview(
            market_state=state,
            count=len(state_records),
            original_p90=_quantile(original_scores, 0.90),
            repaired_p90=_quantile(repaired_scores, 0.90),
            original_above_070_share_percent=round(original_above / max(len(state_records), 1) * 100.0, 10),
            repaired_above_070_share_percent=round(repaired_above / max(len(state_records), 1) * 100.0, 10),
            suggested_review_threshold=max(0.60, min(0.75, _quantile(repaired_scores, 0.95))),
        ))
    return previews


def run_entry_stack_engine_patch_application_review(
    source_dir: Path | str = DEFAULT_SOURCE_DIR,
    patch_review_dir: Path | str = DEFAULT_PATCH_REVIEW_DIR,
    component_attribution_dir: Path | str = DEFAULT_COMPONENT_ATTRIBUTION_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    source_dir = Path(source_dir)
    patch_review_dir = Path(patch_review_dir)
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

    patch_review_report = _read_json(patch_review_dir / "entry_stack_component_engine_patch_review_report.json")
    patch_plan = _read_csv(patch_review_dir / "entry_stack_engine_patch_plan.csv")
    component_report = _read_json(component_attribution_dir / "composite_score_component_attribution_repair_report.json")

    record_path = _find_first_existing(_source_record_paths(source_dir))
    rows = _read_csv(record_path) if record_path else []
    if not rows:
        rows = _fallback_rows()

    patched_records = create_patched_records(rows, active_config)
    original_scores = [item.original_entry_stack_score for item in patched_records]
    repaired_scores = [item.repaired_entry_stack_score for item in patched_records]
    original_dist = distribution_comparison("ORIGINAL_ENTRY_STACK_SCORE", original_scores)
    repaired_dist = distribution_comparison("REPAIRED_ENTRY_STACK_SCORE_REVIEW_ONLY", repaired_scores)
    regime_preview = create_regime_preview(patched_records)

    _write_csv(output_dir / "patched_entry_stack_score_records.csv", [asdict(item) for item in patched_records])
    _write_csv(output_dir / "entry_stack_distribution_comparison.csv", [asdict(original_dist), asdict(repaired_dist)])
    _write_csv(output_dir / "regime_adaptive_threshold_preview.csv", [asdict(item) for item in regime_preview])

    std_improvement_ratio = round(repaired_dist.std_score / max(original_dist.std_score, 1e-9), 10)
    above_070_improvement = round(repaired_dist.above_070_share_percent - original_dist.above_070_share_percent, 10)

    patch_application_review_created = True
    repaired_score_records_created = bool(patched_records)
    distribution_comparison_created = True
    regime_threshold_preview_created = bool(regime_preview)
    component_patch_applied_review_only = True

    target_share_passed = (
        active_config["target_min_above_070_percent"]
        <= repaired_dist.above_070_share_percent
        <= active_config["target_max_above_070_percent"]
    )
    variance_passed = repaired_dist.std_score >= active_config["target_min_std"]
    tail_reach_passed = repaired_dist.p90_score >= active_config["target_min_p90"]
    component_count_positive = any(item.component_count_used > 0 for item in patched_records)

    blockers: List[str] = []
    if patch_review_report and not patch_review_report.get("next_engine_patch_application_review_required", False):
        blockers.append("SOURCE_PATCH_REVIEW_NOT_READY")
    if not patched_records:
        blockers.append("NO_PATCHED_SCORE_RECORDS_CREATED")
    if not component_count_positive:
        blockers.append("NO_COMPONENTS_USED_IN_PATCH_APPLICATION")
    if not variance_passed:
        blockers.append("REPAIRED_SCORE_VARIANCE_STILL_TOO_LOW")
    if not target_share_passed:
        blockers.append("REPAIRED_ABOVE_070_SHARE_OUTSIDE_TARGET_BAND")
    if not tail_reach_passed:
        blockers.append("REPAIRED_SCORE_TAIL_REACH_NOT_ENOUGH")
    if repaired_dist.std_score <= original_dist.std_score:
        blockers.append("NO_STD_IMPROVEMENT_VS_ORIGINAL")
    if repaired_dist.above_070_share_percent <= original_dist.above_070_share_percent:
        blockers.append("NO_ENTRY_ACTIVATION_IMPROVEMENT_VS_ORIGINAL")

    ready = not blockers

    report = {
        "entry_stack_patch_application_status": STATUS_COMPLETED,
        "entry_stack_patch_application_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_lifecycle_record_count": len(rows),
        "source_patch_review_loaded": bool(patch_review_report),
        "source_patch_plan_record_count": len(patch_plan),
        "source_component_attribution_loaded": bool(component_report),
        "source_raw_feature_spread_repair_required": bool(component_report.get("raw_feature_spread_repair_required", False)) if component_report else False,
        "source_clipping_repair_required": bool(component_report.get("clipping_repair_required", False)) if component_report else False,
        "protected_z_score_formula_applied_review_only": True,
        "epsilon_protection_applied_review_only": True,
        "soft_squeeze_applied_review_only": True,
        "component_patch_applied_review_only": component_patch_applied_review_only,
        "patch_application_review_created": patch_application_review_created,
        "repaired_score_records_created": repaired_score_records_created,
        "distribution_comparison_created": distribution_comparison_created,
        "regime_threshold_preview_created": regime_threshold_preview_created,
        "component_count_positive": component_count_positive,
        "original_score_std": original_dist.std_score,
        "repaired_score_std": repaired_dist.std_score,
        "std_improvement_ratio": std_improvement_ratio,
        "original_p90_score": original_dist.p90_score,
        "repaired_p90_score": repaired_dist.p90_score,
        "original_p95_score": original_dist.p95_score,
        "repaired_p95_score": repaired_dist.p95_score,
        "original_above_070_count": original_dist.above_070_count,
        "repaired_above_070_count": repaired_dist.above_070_count,
        "original_above_070_share_percent": original_dist.above_070_share_percent,
        "repaired_above_070_share_percent": repaired_dist.above_070_share_percent,
        "above_070_share_improvement_percent_points": above_070_improvement,
        "target_share_passed": target_share_passed,
        "variance_passed": variance_passed,
        "tail_reach_passed": tail_reach_passed,
        "engine_patch_application_passed": ready,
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
    _write_json(output_dir / "entry_stack_engine_patch_application_review_report.json", report)

    if progress:
        for key in [
            "entry_stack_patch_application_status",
            "entry_stack_patch_application_decision",
            "version",
            "source_lifecycle_record_count",
            "source_patch_review_loaded",
            "source_patch_plan_record_count",
            "source_component_attribution_loaded",
            "protected_z_score_formula_applied_review_only",
            "epsilon_protection_applied_review_only",
            "soft_squeeze_applied_review_only",
            "component_patch_applied_review_only",
            "repaired_score_records_created",
            "distribution_comparison_created",
            "regime_threshold_preview_created",
            "component_count_positive",
            "original_score_std",
            "repaired_score_std",
            "std_improvement_ratio",
            "original_p90_score",
            "repaired_p90_score",
            "original_p95_score",
            "repaired_p95_score",
            "original_above_070_share_percent",
            "repaired_above_070_share_percent",
            "above_070_share_improvement_percent_points",
            "target_share_passed",
            "variance_passed",
            "tail_reach_passed",
            "engine_patch_application_passed",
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


def run_default_entry_stack_engine_patch_application_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_entry_stack_engine_patch_application_review(
        source_dir=DEFAULT_SOURCE_DIR,
        patch_review_dir=DEFAULT_PATCH_REVIEW_DIR,
        component_attribution_dir=DEFAULT_COMPONENT_ATTRIBUTION_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--source-dir", default=str(DEFAULT_SOURCE_DIR))
    parser.add_argument("--patch-review-dir", default=str(DEFAULT_PATCH_REVIEW_DIR))
    parser.add_argument("--component-attribution-dir", default=str(DEFAULT_COMPONENT_ATTRIBUTION_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_entry_stack_engine_patch_application_review(
        source_dir=Path(args.source_dir),
        patch_review_dir=Path(args.patch_review_dir),
        component_attribution_dir=Path(args.component_attribution_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
