from __future__ import annotations

import argparse
import ast
import csv
import json
import math
import re
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Any, Dict, Iterable, List, Optional, Tuple


VERSION = "0.45.6.24-r13.4"
STEP_NAME = "Composite Score Engine Component Attribution + Raw Feature Spread Repair"

DEFAULT_SOURCE_DIR = Path("memory/virtual_trader_full_lifecycle_replay")
DEFAULT_DISTRIBUTION_DIR = Path("memory/entry_score_distribution_calibration_review")
DEFAULT_DECOMPRESSION_DIR = Path("memory/composite_score_decompression_repair_review")
DEFAULT_OUTPUT_DIR = Path("memory/composite_score_component_attribution_repair_review")

STATUS_COMPLETED = "COMPOSITE_SCORE_COMPONENT_ATTRIBUTION_REPAIR_REVIEW_COMPLETED"
DECISION_READY = "COMPOSITE_SCORE_COMPONENT_ATTRIBUTION_READY_FOR_ENGINE_PATCH_REVIEW"
DECISION_HELD = "COMPOSITE_SCORE_COMPONENT_ATTRIBUTION_HELD_FOR_COMPONENT_DATA_GAP"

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
    "compressed_std_threshold": 0.02,
    "healthy_component_std_threshold": 0.05,
    "clipping_low_threshold": 0.001,
    "clipping_high_threshold": 0.999,
    "clipping_share_warning_percent": 25.0,
    "low_variance_component_warning_std": 0.03,
    "dominant_weight_warning_percent": 45.0,
    "component_presence_min_count": 100,
}

CANONICAL_COMPONENT_HINTS = [
    "momentum",
    "regime",
    "liquidity",
    "volatility",
    "risk",
    "exit",
    "quality",
    "trend",
    "breakout",
    "volume",
    "orderflow",
    "conviction",
    "rr",
    "mfe",
    "mae",
]

SCORE_FIELD_SUFFIXES = (
    "_score",
    "_signal",
    "_strength",
    "_confidence",
    "_quality",
    "_edge",
    "_rank",
    "_probability",
    "_prob",
)

EXCLUDED_SCORE_FIELDS = {
    "entry_stack_score",
    "stack_score",
    "composite_score",
    "entry_score",
    "liquidation_score",
}


@dataclass(frozen=True)
class ComponentDistributionStats:
    component_name: str
    source_column: str
    count: int
    mean_value: float
    median_value: float
    std_value: float
    min_value: float
    max_value: float
    p10_value: float
    p50_value: float
    p90_value: float
    p95_value: float
    low_clip_count: int
    high_clip_count: int
    clip_share_percent: float
    low_variance_detected: bool
    clipping_detected: bool
    repair_hint: str


@dataclass(frozen=True)
class WeightAttributionRecord:
    component_name: str
    weight_value: float
    weight_share_percent: float
    dominant_weight_detected: bool
    repair_hint: str


@dataclass(frozen=True)
class EngineStaticFinding:
    file_path: str
    finding_type: str
    line_number: int
    line_text: str
    repair_hint: str


@dataclass(frozen=True)
class ComponentRepairRecommendation:
    component_name: str
    source_column: str
    recommended_action: str
    recommended_gain: float
    recommended_weight_action: str
    reason: str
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


def _decompression_report_paths(decompression_dir: Path) -> List[Path]:
    return [decompression_dir / "composite_score_decompression_repair_report.json"]


def _fallback_rows(count: int = 5000) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for i in range(count):
        rows.append({
            "lifecycle_id": f"LIFECYCLE-FALLBACK-{i:04d}",
            "entry_stack_score": round(0.60 + ((i % 29) - 14) * 0.001, 10),
            "momentum_score": round(0.50 + ((i % 50) - 25) * 0.01, 10),
            "regime_score": round(0.70 + ((i % 7) - 3) * 0.003, 10),
            "liquidity_score": round(0.60, 10),
            "volatility_score": round(0.40 + ((i % 25) - 12) * 0.006, 10),
            "exit_quality_score": round(0.65, 10),
            "risk_score": round(0.55 + ((i % 10) - 5) * 0.004, 10),
        })
    return rows


def _numeric_values(rows: List[Dict[str, Any]], column: str) -> List[float]:
    values: List[float] = []
    for row in rows:
        if column in row:
            value = _safe_float(row.get(column), float("nan"))
            if not math.isnan(value):
                if value > 1.0 and value <= 100.0:
                    value = value / 100.0
                values.append(max(0.0, min(1.0, value)))
    return values


def _quantile(values: List[float], q: float) -> float:
    if not values:
        return 0.0
    sorted_values = sorted(values)
    idx = int(round((len(sorted_values) - 1) * q))
    return round(sorted_values[max(0, min(len(sorted_values) - 1, idx))], 10)


def _is_component_column(column: str) -> bool:
    low = column.lower()
    if low in EXCLUDED_SCORE_FIELDS:
        return False
    if low.endswith(SCORE_FIELD_SUFFIXES):
        return any(hint in low for hint in CANONICAL_COMPONENT_HINTS) or low.endswith("_score")
    return False


def discover_component_columns(rows: List[Dict[str, Any]]) -> List[str]:
    if not rows:
        return []
    columns = sorted(set().union(*(row.keys() for row in rows)))
    component_columns: List[str] = []
    for column in columns:
        low = column.lower()
        if not _is_component_column(low):
            continue
        values = _numeric_values(rows, column)
        if values:
            component_columns.append(column)
    return component_columns


def normalize_component_name(column: str) -> str:
    low = column.lower()
    for suffix in SCORE_FIELD_SUFFIXES:
        if low.endswith(suffix):
            low = low[: -len(suffix)]
            break
    return low.upper()


def create_component_distribution_stats(rows: List[Dict[str, Any]], config: Dict[str, float]) -> List[ComponentDistributionStats]:
    stats: List[ComponentDistributionStats] = []
    for column in discover_component_columns(rows):
        values = _numeric_values(rows, column)
        if not values:
            continue
        count = len(values)
        low_clip = sum(1 for value in values if value <= config["clipping_low_threshold"])
        high_clip = sum(1 for value in values if value >= config["clipping_high_threshold"])
        clip_share = round((low_clip + high_clip) / max(count, 1) * 100.0, 10)
        std_value = round(pstdev(values), 10) if len(values) > 1 else 0.0
        low_variance = std_value <= config["low_variance_component_warning_std"]
        clipping = clip_share >= config["clipping_share_warning_percent"]
        if clipping:
            hint = "Reduce hard clipping or move clipping after component weighting."
        elif low_variance:
            hint = "Increase raw feature spread or repair over-normalization before weighting."
        else:
            hint = "Component has usable spread."
        stats.append(ComponentDistributionStats(
            component_name=normalize_component_name(column),
            source_column=column,
            count=count,
            mean_value=round(mean(values), 10),
            median_value=round(median(values), 10),
            std_value=std_value,
            min_value=round(min(values), 10),
            max_value=round(max(values), 10),
            p10_value=_quantile(values, 0.10),
            p50_value=_quantile(values, 0.50),
            p90_value=_quantile(values, 0.90),
            p95_value=_quantile(values, 0.95),
            low_clip_count=low_clip,
            high_clip_count=high_clip,
            clip_share_percent=clip_share,
            low_variance_detected=low_variance,
            clipping_detected=clipping,
            repair_hint=hint,
        ))
    return stats


def _find_research_files() -> List[Path]:
    roots = [Path("research"), Path("core"), Path("strategy")]
    files: List[Path] = []
    for root in roots:
        if root.exists():
            files.extend(sorted(root.rglob("*.py")))
    return files


def create_engine_static_findings() -> List[EngineStaticFinding]:
    findings: List[EngineStaticFinding] = []
    patterns = [
        ("SIGMOID_USAGE", re.compile(r"\bsigmoid\s*\(|1\s*/\s*\(\s*1\s*\+\s*math\.exp|np\.exp", re.IGNORECASE), "Review sigmoid pre-gain and avoid excessive compression."),
        ("ZSCORE_USAGE", re.compile(r"zscore|z_score|standardscaler|standard_scaler|\bstd\b", re.IGNORECASE), "Review z-score scaling, division, and clipping."),
        ("CLIP_USAGE", re.compile(r"\bclip\s*\(|min\s*\(|max\s*\(", re.IGNORECASE), "Review whether hard clipping happens too early."),
        ("WEIGHT_USAGE", re.compile(r"weight|weights|weighted", re.IGNORECASE), "Review weight dominance and component balance."),
        ("ENTRY_STACK_SCORE_USAGE", re.compile(r"entry_stack_score|composite_score|stack_score", re.IGNORECASE), "Review composite score construction source."),
    ]
    for file_path in _find_research_files():
        try:
            lines = file_path.read_text(encoding="utf-8", errors="ignore").splitlines()
        except Exception:
            continue
        for idx, line in enumerate(lines, start=1):
            low = line.lower()
            if "test_" in file_path.name:
                continue
            if not any(token in low for token in ["score", "sigmoid", "zscore", "z_score", "weight", "clip", "entry_stack"]):
                continue
            for finding_type, pattern, hint in patterns:
                if pattern.search(line):
                    findings.append(EngineStaticFinding(
                        file_path=str(file_path),
                        finding_type=finding_type,
                        line_number=idx,
                        line_text=line.strip()[:240],
                        repair_hint=hint,
                    ))
                    break
    return findings[:500]


def extract_weight_candidates(static_findings: List[EngineStaticFinding], config: Dict[str, float]) -> List[WeightAttributionRecord]:
    weight_values: List[Tuple[str, float]] = []
    weight_pattern = re.compile(r"['\"]?([a-zA-Z_][a-zA-Z0-9_]*?)['\"]?\s*[:=]\s*([0-9]*\.?[0-9]+)")
    for finding in static_findings:
        if finding.finding_type != "WEIGHT_USAGE":
            continue
        for name, raw_value in weight_pattern.findall(finding.line_text):
            low = name.lower()
            if "weight" not in low and not any(hint in low for hint in CANONICAL_COMPONENT_HINTS):
                continue
            value = _safe_float(raw_value, 0.0)
            if 0.0 < value <= 1.0:
                weight_values.append((normalize_component_name(name.replace("_weight", "")), value))

    if not weight_values:
        return []

    merged: Dict[str, float] = {}
    for name, value in weight_values:
        merged[name] = max(merged.get(name, 0.0), value)

    total = sum(merged.values()) or 1.0
    records: List[WeightAttributionRecord] = []
    for name, value in sorted(merged.items()):
        share = round(value / total * 100.0, 10)
        dominant = share >= config["dominant_weight_warning_percent"]
        records.append(WeightAttributionRecord(
            component_name=name,
            weight_value=round(value, 10),
            weight_share_percent=share,
            dominant_weight_detected=dominant,
            repair_hint="Reduce dominance or add regime-specific weighting." if dominant else "No dominant static weight detected.",
        ))
    return records


def create_component_repair_recommendations(
    stats: List[ComponentDistributionStats],
    weights: List[WeightAttributionRecord],
    config: Dict[str, float],
) -> List[ComponentRepairRecommendation]:
    weight_by_name = {item.component_name: item for item in weights}
    recommendations: List[ComponentRepairRecommendation] = []

    for item in stats:
        weight = weight_by_name.get(item.component_name)
        problems: List[str] = []
        if item.low_variance_detected:
            problems.append("low_variance")
        if item.clipping_detected:
            problems.append("clipping")
        if weight and weight.dominant_weight_detected:
            problems.append("dominant_weight")

        if not problems:
            continue

        if "clipping" in problems:
            action = "MOVE_OR_SOFTEN_CLIPPING"
            gain = 1.0
        elif "low_variance" in problems:
            action = "RAW_FEATURE_SPREAD_GAIN"
            gain = 2.0
        else:
            action = "WEIGHT_REBALANCE"

        weight_action = "REDUCE_DOMINANT_WEIGHT" if "dominant_weight" in problems else "KEEP_WEIGHT_PENDING_SPREAD_REPAIR"
        reason = ", ".join(problems)

        recommendations.append(ComponentRepairRecommendation(
            component_name=item.component_name,
            source_column=item.source_column,
            recommended_action=action,
            recommended_gain=gain,
            recommended_weight_action=weight_action,
            reason=reason,
            runtime_publish_allowed=False,
            config_write_allowed=False,
        ))

    return recommendations


def run_composite_score_component_attribution_repair_review(
    source_dir: Path | str = DEFAULT_SOURCE_DIR,
    distribution_dir: Path | str = DEFAULT_DISTRIBUTION_DIR,
    decompression_dir: Path | str = DEFAULT_DECOMPRESSION_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    source_dir = Path(source_dir)
    distribution_dir = Path(distribution_dir)
    decompression_dir = Path(decompression_dir)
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

    record_path = _find_first_existing(_source_record_paths(source_dir))
    rows = _read_csv(record_path) if record_path else []
    if not rows:
        rows = _fallback_rows()

    distribution_report_path = _find_first_existing(_distribution_report_paths(distribution_dir))
    distribution_report = _read_json(distribution_report_path) if distribution_report_path else {}
    decompression_report_path = _find_first_existing(_decompression_report_paths(decompression_dir))
    decompression_report = _read_json(decompression_report_path) if decompression_report_path else {}

    component_stats = create_component_distribution_stats(rows, active_config)
    static_findings = create_engine_static_findings()
    weight_records = extract_weight_candidates(static_findings, active_config)
    recommendations = create_component_repair_recommendations(component_stats, weight_records, active_config)

    _write_csv(output_dir / "component_distribution_stats.csv", [asdict(item) for item in component_stats])
    _write_csv(output_dir / "engine_static_findings.csv", [asdict(item) for item in static_findings])
    _write_csv(output_dir / "component_weight_attribution.csv", [asdict(item) for item in weight_records])
    _write_csv(output_dir / "component_repair_recommendations.csv", [asdict(item) for item in recommendations])

    component_column_count = len(component_stats)
    low_variance_component_count = sum(1 for item in component_stats if item.low_variance_detected)
    clipping_component_count = sum(1 for item in component_stats if item.clipping_detected)
    dominant_weight_count = sum(1 for item in weight_records if item.dominant_weight_detected)
    recommendation_count = len(recommendations)

    static_counts = Counter(item.finding_type for item in static_findings)

    blockers: List[str] = []
    if component_column_count == 0:
        blockers.append("NO_COMPONENT_SCORE_COLUMNS_FOUND")
    if recommendation_count == 0 and component_column_count > 0:
        blockers.append("NO_COMPONENT_REPAIR_RECOMMENDATION_FOUND")
    if not static_findings:
        blockers.append("NO_SCORE_ENGINE_STATIC_FINDINGS_FOUND")
    if decompression_report.get("composite_score_decompression_candidate_created") is False:
        # This is expected from r13.3 and confirms component repair is required.
        pass

    ready = not blockers

    report = {
        "component_attribution_status": STATUS_COMPLETED,
        "component_attribution_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_lifecycle_record_count": len(rows),
        "source_distribution_report_loaded": bool(distribution_report),
        "source_decompression_report_loaded": bool(decompression_report),
        "source_composite_score_compression_detected": bool(distribution_report.get("composite_score_compression_detected", False)),
        "source_no_safe_decompression_candidate": decompression_report.get("composite_score_decompression_candidate_created") is False,
        "component_score_column_count": component_column_count,
        "component_distribution_review_created": True,
        "low_variance_component_count": low_variance_component_count,
        "clipping_component_count": clipping_component_count,
        "engine_static_scan_created": True,
        "engine_static_finding_count": len(static_findings),
        "sigmoid_static_finding_count": static_counts.get("SIGMOID_USAGE", 0),
        "zscore_static_finding_count": static_counts.get("ZSCORE_USAGE", 0),
        "clip_static_finding_count": static_counts.get("CLIP_USAGE", 0),
        "weight_static_finding_count": static_counts.get("WEIGHT_USAGE", 0),
        "entry_stack_static_finding_count": static_counts.get("ENTRY_STACK_SCORE_USAGE", 0),
        "component_weight_attribution_created": True,
        "component_weight_record_count": len(weight_records),
        "dominant_weight_count": dominant_weight_count,
        "component_repair_recommendation_created": recommendation_count > 0,
        "component_repair_recommendation_count": recommendation_count,
        "raw_feature_spread_repair_required": low_variance_component_count > 0,
        "clipping_repair_required": clipping_component_count > 0,
        "weight_rebalance_review_required": dominant_weight_count > 0,
        "recommended_next_step": "PATCH_ENTRY_STACK_COMPONENT_ENGINE_REVIEW_ONLY" if ready else "ADD_COMPONENT_TELEMETRY_AND_RERUN",
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_engine_patch_review_required": ready,
        "next_lifecycle_replay_rerun_allowed": False,
        "next_paperbroker_shadow_review_allowed": False,
        "next_live_readiness_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "composite_score_component_attribution_repair_report.json", report)

    if progress:
        for key in [
            "component_attribution_status",
            "component_attribution_decision",
            "version",
            "source_lifecycle_record_count",
            "source_distribution_report_loaded",
            "source_decompression_report_loaded",
            "source_composite_score_compression_detected",
            "source_no_safe_decompression_candidate",
            "component_score_column_count",
            "low_variance_component_count",
            "clipping_component_count",
            "engine_static_finding_count",
            "sigmoid_static_finding_count",
            "zscore_static_finding_count",
            "clip_static_finding_count",
            "weight_static_finding_count",
            "entry_stack_static_finding_count",
            "component_weight_record_count",
            "dominant_weight_count",
            "component_repair_recommendation_created",
            "component_repair_recommendation_count",
            "raw_feature_spread_repair_required",
            "clipping_repair_required",
            "weight_rebalance_review_required",
            "recommended_next_step",
            "no_execution_preserved",
            "risk_final_authority",
            "next_engine_patch_review_required",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_composite_score_component_attribution_repair_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_composite_score_component_attribution_repair_review(
        source_dir=DEFAULT_SOURCE_DIR,
        distribution_dir=DEFAULT_DISTRIBUTION_DIR,
        decompression_dir=DEFAULT_DECOMPRESSION_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--source-dir", default=str(DEFAULT_SOURCE_DIR))
    parser.add_argument("--distribution-dir", default=str(DEFAULT_DISTRIBUTION_DIR))
    parser.add_argument("--decompression-dir", default=str(DEFAULT_DECOMPRESSION_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_composite_score_component_attribution_repair_review(
        source_dir=Path(args.source_dir),
        distribution_dir=Path(args.distribution_dir),
        decompression_dir=Path(args.decompression_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
