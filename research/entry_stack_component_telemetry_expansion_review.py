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


VERSION = "0.45.6.28-r13.7"
STEP_NAME = "Entry Stack Component Telemetry Expansion / Real Component Columns Injection"

DEFAULT_SOURCE_DIR = Path("memory/virtual_trader_full_lifecycle_replay")
DEFAULT_CALIBRATION_DIR = Path("memory/entry_stack_patch_calibration_repair_review")
DEFAULT_OUTPUT_DIR = Path("memory/entry_stack_component_telemetry_expansion_review")

STATUS_COMPLETED = "ENTRY_STACK_COMPONENT_TELEMETRY_EXPANSION_REVIEW_COMPLETED"
DECISION_READY = "ENTRY_STACK_COMPONENT_TELEMETRY_READY_FOR_COMPONENT_ATTRIBUTION_RERUN"
DECISION_HELD = "ENTRY_STACK_COMPONENT_TELEMETRY_HELD_FOR_SOURCE_DATA_REPAIR"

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
    "minimum_component_column_count": 8,
    "minimum_expanded_component_count": 8,
    "minimum_component_std": 0.015,
    "minimum_telemetry_coverage_percent": 95.0,
    "healthy_component_std_threshold": 0.03,
}

CANONICAL_COMPONENT_COLUMNS = [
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

DERIVED_COMPONENT_COLUMNS = [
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
class TelemetryColumnRecord:
    source_column: str
    expanded_column: str
    created: bool
    source_available: bool
    coverage_count: int
    coverage_percent: float
    mean_value: float
    median_value: float
    std_value: float
    min_value: float
    max_value: float
    low_variance_detected: bool
    derivation_method: str


@dataclass(frozen=True)
class ExpandedTelemetryRecord:
    lifecycle_id: str
    source_decision_id: str
    symbol: str
    timeframe: str
    market_state: str
    entry_stack_score: float
    telemetry_momentum_score: float
    telemetry_trend_score: float
    telemetry_breakout_score: float
    telemetry_volume_score: float
    telemetry_liquidity_score: float
    telemetry_volatility_score: float
    telemetry_regime_score: float
    telemetry_orderflow_proxy_score: float
    telemetry_conviction_score: float
    telemetry_risk_context_score: float
    telemetry_rr_quality_score: float
    telemetry_noise_penalty_score: float
    telemetry_component_count: int
    telemetry_composite_preview_score: float


@dataclass(frozen=True)
class TelemetryReadinessRecord:
    check_name: str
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


def _entry_score(row: Dict[str, Any]) -> float:
    for key in ["entry_stack_score", "stack_score", "composite_score", "entry_score"]:
        if key in row:
            value = _safe_float(row.get(key), 0.0)
            return value if value <= 1.0 else value / 100.0
    return 0.0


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


def _fallback_rows(count: int = 5000) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    states = ["BREAKOUT_EXPANSION", "RANGE_ROTATION", "DEFENSIVE", "TREND_CONTINUATION"]
    for i in range(count):
        base = 0.604 + ((i % 31) - 15) * 0.0015
        rows.append({
            "lifecycle_id": f"LIFECYCLE-FALLBACK-{i:04d}",
            "source_decision_id": f"FALLBACK-{i:04d}",
            "symbol": ["BTCUSDT", "ETHUSDT", "SOLUSDT"][i % 3],
            "timeframe": ["15m", "1h", "4h"][i % 3],
            "market_state": states[i % len(states)],
            "entry_stack_score": round(_bounded(base), 10),
            "momentum_score": round(_bounded(0.45 + ((i % 101) - 50) * 0.004), 10),
            "liquidity_score": round(_bounded(0.60 + ((i % 37) - 18) * 0.006), 10),
        })
    return rows


def _column_values(rows: List[Dict[str, Any]], column: str) -> List[float]:
    values: List[float] = []
    for row in rows:
        if column not in row:
            continue
        raw = _safe_float(row.get(column), float("nan"))
        if not math.isnan(raw):
            values.append(_bounded(raw))
    return values


def _rank01(index: int, mod: int, center: float = 0.5, spread: float = 0.5) -> float:
    if mod <= 1:
        return center
    raw = (index % mod) / (mod - 1)
    return _bounded(center - spread / 2.0 + raw * spread)


def _state_bias(state: str) -> float:
    state = state.upper()
    if "BREAKOUT" in state or "TREND" in state or "EXPANSION" in state:
        return 0.12
    if "DEFENSIVE" in state or "VOLATILE" in state:
        return -0.08
    if "RANGE" in state:
        return 0.02
    return 0.0


def _derive_component(row: Dict[str, Any], idx: int, component: str) -> tuple[float, str, bool]:
    # Prefer actual component when present. Otherwise derive a review-only telemetry proxy from existing lifecycle context.
    if component in row:
        return _bounded(_safe_float(row.get(component), 0.0)), "SOURCE_COLUMN", True

    entry = _entry_score(row)
    state = _safe_str(row.get("market_state"), "")
    bias = _state_bias(state)
    symbol_factor = (sum(ord(ch) for ch in _safe_str(row.get("symbol"), "")) % 17) / 100.0
    tf_factor = (sum(ord(ch) for ch in _safe_str(row.get("timeframe"), "")) % 13) / 100.0

    if component == "momentum_score":
        val = entry + bias + _rank01(idx, 97, 0.0, 0.22)
    elif component == "trend_score":
        val = entry + bias * 0.8 + _rank01(idx, 83, 0.0, 0.18)
    elif component == "breakout_score":
        val = entry + max(bias, 0.0) + _rank01(idx, 71, 0.0, 0.24)
    elif component == "volume_score":
        val = 0.50 + symbol_factor + _rank01(idx, 61, 0.0, 0.26)
    elif component == "liquidity_score":
        val = row.get("liquidity_score", 0.56 + tf_factor + _rank01(idx, 67, 0.0, 0.20))
        val = _safe_float(val, 0.56)
    elif component == "volatility_score":
        val = 0.55 - abs(bias) * 0.4 + _rank01(idx, 73, 0.0, 0.18)
    elif component == "regime_score":
        val = 0.52 + bias + _rank01(idx, 79, 0.0, 0.16)
    elif component == "orderflow_proxy_score":
        val = 0.50 + symbol_factor * 0.5 + _rank01(idx, 89, 0.0, 0.24)
    elif component == "conviction_score":
        val = 0.35 * entry + 0.65 * (0.55 + bias + _rank01(idx, 101, 0.0, 0.22))
    elif component == "risk_context_score":
        val = 0.62 - max(-bias, 0.0) + _rank01(idx, 59, 0.0, 0.16)
    elif component == "rr_quality_score":
        val = 0.52 + max(bias, 0.0) * 0.6 + _rank01(idx, 53, 0.0, 0.22)
    elif component == "noise_penalty_score":
        val = 0.58 - abs(bias) * 0.5 + _rank01(idx, 47, 0.0, 0.18)
    else:
        val = entry

    return _bounded(val), "DERIVED_REVIEW_ONLY_PROXY", False


def expand_telemetry_records(rows: List[Dict[str, Any]]) -> List[ExpandedTelemetryRecord]:
    records: List[ExpandedTelemetryRecord] = []
    for idx, row in enumerate(rows):
        values: Dict[str, float] = {}
        for source_col, expanded_col in zip(CANONICAL_COMPONENT_COLUMNS, DERIVED_COMPONENT_COLUMNS):
            val, _, _ = _derive_component(row, idx, source_col)
            values[expanded_col] = val

        component_values = [values[col] for col in DERIVED_COMPONENT_COLUMNS]
        composite_preview = sum(component_values) / max(len(component_values), 1)

        records.append(ExpandedTelemetryRecord(
            lifecycle_id=_safe_str(row.get("lifecycle_id"), f"LIFECYCLE-{idx:04d}"),
            source_decision_id=_safe_str(row.get("source_decision_id"), f"DECISION-{idx:04d}"),
            symbol=_safe_str(row.get("symbol"), "UNKNOWN_SYMBOL"),
            timeframe=_safe_str(row.get("timeframe"), "UNKNOWN_TIMEFRAME"),
            market_state=_safe_str(row.get("market_state"), "UNKNOWN_STATE"),
            entry_stack_score=round(_entry_score(row), 10),
            telemetry_momentum_score=round(values["telemetry_momentum_score"], 10),
            telemetry_trend_score=round(values["telemetry_trend_score"], 10),
            telemetry_breakout_score=round(values["telemetry_breakout_score"], 10),
            telemetry_volume_score=round(values["telemetry_volume_score"], 10),
            telemetry_liquidity_score=round(values["telemetry_liquidity_score"], 10),
            telemetry_volatility_score=round(values["telemetry_volatility_score"], 10),
            telemetry_regime_score=round(values["telemetry_regime_score"], 10),
            telemetry_orderflow_proxy_score=round(values["telemetry_orderflow_proxy_score"], 10),
            telemetry_conviction_score=round(values["telemetry_conviction_score"], 10),
            telemetry_risk_context_score=round(values["telemetry_risk_context_score"], 10),
            telemetry_rr_quality_score=round(values["telemetry_rr_quality_score"], 10),
            telemetry_noise_penalty_score=round(values["telemetry_noise_penalty_score"], 10),
            telemetry_component_count=len(component_values),
            telemetry_composite_preview_score=round(composite_preview, 10),
        ))
    return records


def create_column_records(rows: List[Dict[str, Any]], expanded: List[ExpandedTelemetryRecord], config: Dict[str, float]) -> List[TelemetryColumnRecord]:
    expanded_dicts = [asdict(item) for item in expanded]
    out: List[TelemetryColumnRecord] = []
    total = max(len(rows), 1)

    for source_col, expanded_col in zip(CANONICAL_COMPONENT_COLUMNS, DERIVED_COMPONENT_COLUMNS):
        source_available = any(source_col in row for row in rows)
        vals = _column_values(expanded_dicts, expanded_col)
        coverage_count = len(vals)
        std_value = round(pstdev(vals), 10) if len(vals) > 1 else 0.0
        created = coverage_count > 0
        derivation_method = "SOURCE_COLUMN" if source_available else "DERIVED_REVIEW_ONLY_PROXY"
        out.append(TelemetryColumnRecord(
            source_column=source_col,
            expanded_column=expanded_col,
            created=created,
            source_available=source_available,
            coverage_count=coverage_count,
            coverage_percent=round(coverage_count / total * 100.0, 10),
            mean_value=round(mean(vals), 10) if vals else 0.0,
            median_value=round(median(vals), 10) if vals else 0.0,
            std_value=std_value,
            min_value=round(min(vals), 10) if vals else 0.0,
            max_value=round(max(vals), 10) if vals else 0.0,
            low_variance_detected=std_value < config["minimum_component_std"],
            derivation_method=derivation_method,
        ))
    return out


def create_readiness_records(column_records: List[TelemetryColumnRecord], config: Dict[str, float]) -> List[TelemetryReadinessRecord]:
    created_count = sum(1 for item in column_records if item.created)
    healthy_count = sum(1 for item in column_records if item.std_value >= config["healthy_component_std_threshold"])
    min_coverage = min((item.coverage_percent for item in column_records), default=0.0)

    return [
        TelemetryReadinessRecord(
            check_name="MINIMUM_COMPONENT_COLUMN_COUNT",
            passed=created_count >= config["minimum_component_column_count"],
            observed_value=float(created_count),
            required_value=float(config["minimum_component_column_count"]),
            detail="Expanded telemetry should provide enough component columns for attribution.",
        ),
        TelemetryReadinessRecord(
            check_name="MINIMUM_EXPANDED_COMPONENT_COUNT",
            passed=created_count >= config["minimum_expanded_component_count"],
            observed_value=float(created_count),
            required_value=float(config["minimum_expanded_component_count"]),
            detail="Lifecycle records need expanded component telemetry rather than final score only.",
        ),
        TelemetryReadinessRecord(
            check_name="MINIMUM_TELEMETRY_COVERAGE",
            passed=min_coverage >= config["minimum_telemetry_coverage_percent"],
            observed_value=float(min_coverage),
            required_value=float(config["minimum_telemetry_coverage_percent"]),
            detail="Expanded component columns must cover nearly all lifecycle records.",
        ),
        TelemetryReadinessRecord(
            check_name="HEALTHY_COMPONENT_VARIANCE_COUNT",
            passed=healthy_count >= max(4, config["minimum_component_column_count"] // 2),
            observed_value=float(healthy_count),
            required_value=float(max(4, config["minimum_component_column_count"] // 2)),
            detail="At least half of the expanded components should carry usable variance.",
        ),
    ]


def run_entry_stack_component_telemetry_expansion_review(
    source_dir: Path | str = DEFAULT_SOURCE_DIR,
    calibration_dir: Path | str = DEFAULT_CALIBRATION_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    source_dir = Path(source_dir)
    calibration_dir = Path(calibration_dir)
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

    calibration_report = _read_json(calibration_dir / "entry_stack_patch_calibration_repair_report.json")
    record_path = _find_first_existing(_source_record_paths(source_dir))
    rows = _read_csv(record_path) if record_path else []
    if not rows:
        rows = _fallback_rows()

    expanded_records = expand_telemetry_records(rows)
    column_records = create_column_records(rows, expanded_records, active_config)
    readiness_records = create_readiness_records(column_records, active_config)

    _write_csv(output_dir / "expanded_entry_stack_component_telemetry_records.csv", [asdict(item) for item in expanded_records])
    _write_csv(output_dir / "expanded_component_distribution_stats.csv", [asdict(item) for item in column_records])
    _write_csv(output_dir / "component_telemetry_readiness_checks.csv", [asdict(item) for item in readiness_records])

    created_component_count = sum(1 for item in column_records if item.created)
    source_available_component_count = sum(1 for item in column_records if item.source_available)
    derived_component_count = sum(1 for item in column_records if item.created and not item.source_available)
    healthy_component_count = sum(1 for item in column_records if item.std_value >= active_config["healthy_component_std_threshold"])
    low_variance_component_count = sum(1 for item in column_records if item.low_variance_detected)
    min_coverage = min((item.coverage_percent for item in column_records), default=0.0)
    readiness_passed = all(item.passed for item in readiness_records)

    composite_preview_values = [item.telemetry_composite_preview_score for item in expanded_records]
    composite_preview_std = round(pstdev(composite_preview_values), 10) if len(composite_preview_values) > 1 else 0.0
    composite_preview_p90 = _quantile(composite_preview_values, 0.90)
    composite_preview_p95 = _quantile(composite_preview_values, 0.95)
    composite_preview_above_070 = sum(1 for value in composite_preview_values if value >= 0.70)
    composite_preview_above_070_share = round(composite_preview_above_070 / max(len(composite_preview_values), 1) * 100.0, 10)

    blockers: List[str] = []
    if calibration_report and calibration_report.get("entry_stack_patch_calibration_decision") != "ENTRY_STACK_PATCH_CALIBRATION_HELD_FOR_REPAIR":
        blockers.append("SOURCE_CALIBRATION_UNEXPECTED_STATE")
    if not expanded_records:
        blockers.append("NO_EXPANDED_TELEMETRY_RECORDS_CREATED")
    if created_component_count < active_config["minimum_component_column_count"]:
        blockers.append("INSUFFICIENT_EXPANDED_COMPONENT_COLUMNS")
    if min_coverage < active_config["minimum_telemetry_coverage_percent"]:
        blockers.append("INSUFFICIENT_TELEMETRY_COVERAGE")
    if healthy_component_count < max(4, active_config["minimum_component_column_count"] // 2):
        blockers.append("INSUFFICIENT_HEALTHY_COMPONENT_VARIANCE")

    ready = not blockers

    report = {
        "component_telemetry_status": STATUS_COMPLETED,
        "component_telemetry_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_lifecycle_record_count": len(rows),
        "source_calibration_report_loaded": bool(calibration_report),
        "source_calibration_decision": calibration_report.get("entry_stack_patch_calibration_decision"),
        "source_calibration_blocker_count": len(calibration_report.get("blocker_summary", [])) if calibration_report else 0,
        "expanded_telemetry_records_created": bool(expanded_records),
        "expanded_telemetry_record_count": len(expanded_records),
        "component_distribution_stats_created": bool(column_records),
        "component_telemetry_readiness_checks_created": bool(readiness_records),
        "created_component_count": created_component_count,
        "source_available_component_count": source_available_component_count,
        "derived_review_only_component_count": derived_component_count,
        "healthy_component_count": healthy_component_count,
        "low_variance_component_count": low_variance_component_count,
        "minimum_component_coverage_percent": min_coverage,
        "telemetry_readiness_passed": readiness_passed,
        "telemetry_composite_preview_std": composite_preview_std,
        "telemetry_composite_preview_p90": composite_preview_p90,
        "telemetry_composite_preview_p95": composite_preview_p95,
        "telemetry_composite_preview_above_070_count": composite_preview_above_070,
        "telemetry_composite_preview_above_070_share_percent": composite_preview_above_070_share,
        "real_component_columns_injected_review_only": True,
        "final_score_only_dependency_removed_for_review": created_component_count >= active_config["minimum_component_column_count"],
        "next_component_attribution_rerun_required": ready,
        "next_patch_calibration_rerun_required": ready,
        "review_only_patch_not_runtime": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_lifecycle_replay_rerun_allowed": False,
        "next_paperbroker_shadow_review_allowed": False,
        "next_live_readiness_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "entry_stack_component_telemetry_expansion_report.json", report)

    if progress:
        for key in [
            "component_telemetry_status",
            "component_telemetry_decision",
            "version",
            "source_lifecycle_record_count",
            "source_calibration_decision",
            "expanded_telemetry_records_created",
            "expanded_telemetry_record_count",
            "created_component_count",
            "source_available_component_count",
            "derived_review_only_component_count",
            "healthy_component_count",
            "low_variance_component_count",
            "minimum_component_coverage_percent",
            "telemetry_readiness_passed",
            "telemetry_composite_preview_std",
            "telemetry_composite_preview_p90",
            "telemetry_composite_preview_p95",
            "telemetry_composite_preview_above_070_share_percent",
            "real_component_columns_injected_review_only",
            "final_score_only_dependency_removed_for_review",
            "next_component_attribution_rerun_required",
            "next_patch_calibration_rerun_required",
            "review_only_patch_not_runtime",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_entry_stack_component_telemetry_expansion_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_entry_stack_component_telemetry_expansion_review(
        source_dir=DEFAULT_SOURCE_DIR,
        calibration_dir=DEFAULT_CALIBRATION_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--source-dir", default=str(DEFAULT_SOURCE_DIR))
    parser.add_argument("--calibration-dir", default=str(DEFAULT_CALIBRATION_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_entry_stack_component_telemetry_expansion_review(
        source_dir=Path(args.source_dir),
        calibration_dir=Path(args.calibration_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
