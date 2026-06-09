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


VERSION = "0.45.6.35-r13.4-r1"
STEP_NAME = "Real Runtime Component Attribution Rerun / Patched Source Components"

DEFAULT_R13_10_R1_DIR = Path("memory/runtime_component_telemetry_review_rerun_on_patched_source")
DEFAULT_OUTPUT_DIR = Path("memory/real_runtime_component_attribution_rerun")

STATUS_COMPLETED = "REAL_RUNTIME_COMPONENT_ATTRIBUTION_RERUN_COMPLETED"
DECISION_READY = "REAL_RUNTIME_COMPONENT_ATTRIBUTION_READY_FOR_CALIBRATION_RERUN"
DECISION_HELD = "REAL_RUNTIME_COMPONENT_ATTRIBUTION_HELD_FOR_COMPONENT_REPAIR"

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
    "minimum_component_coverage_percent": 100.0,
    "minimum_component_variance_count": 6,
    "minimum_nonzero_component_std": 0.000001,
    "minimum_abs_correlation_for_signal": 0.05,
    "maximum_component_pair_abs_correlation": 0.98,
    "maximum_noisy_component_share_percent": 50.0,
}


@dataclass(frozen=True)
class ComponentAttributionRecord:
    component_name: str
    coverage_count: int
    coverage_percent: float
    mean_value: float
    median_value: float
    std_value: float
    min_value: float
    max_value: float
    p10_value: float
    p90_value: float
    spread_p90_p10: float
    correlation_to_entry_score: float
    abs_correlation_to_entry_score: float
    variance_present: bool
    attribution_signal_present: bool
    compression_detected: bool
    noisy_component_detected: bool
    attribution_tier: str


@dataclass(frozen=True)
class ComponentPairCorrelationRecord:
    component_a: str
    component_b: str
    correlation: float
    abs_correlation: float
    redundancy_risk_detected: bool


@dataclass(frozen=True)
class AttributionSummaryRecord:
    metric_name: str
    metric_value: float
    passed: bool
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
    sorted_values = sorted(values)
    if len(sorted_values) == 1:
        return sorted_values[0]
    pos = (len(sorted_values) - 1) * q
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_values[lo]
    return sorted_values[lo] * (hi - pos) + sorted_values[hi] * (pos - lo)


def _corr(xs: List[float], ys: List[float]) -> float:
    if len(xs) != len(ys) or len(xs) < 2:
        return 0.0
    mx = mean(xs)
    my = mean(ys)
    dx = [x - mx for x in xs]
    dy = [y - my for y in ys]
    sx = math.sqrt(sum(v * v for v in dx))
    sy = math.sqrt(sum(v * v for v in dy))
    if sx == 0.0 or sy == 0.0:
        return 0.0
    return sum(a * b for a, b in zip(dx, dy)) / (sx * sy)


def _score_values(rows: List[Dict[str, Any]]) -> List[float]:
    return [_safe_float(row.get("entry_stack_score"), 0.0) for row in rows]


def _component_values(rows: List[Dict[str, Any]], component: str) -> List[float]:
    return [_safe_float(row.get(component), float("nan")) for row in rows if component in row and not math.isnan(_safe_float(row.get(component), float("nan")))]


def build_component_attribution(
    rows: List[Dict[str, Any]],
    config: Dict[str, float],
) -> List[ComponentAttributionRecord]:
    score = _score_values(rows)
    total = max(len(rows), 1)
    records: List[ComponentAttributionRecord] = []

    for component in REQUIRED_REAL_COMPONENTS:
        values = _component_values(rows, component)
        coverage = round(len(values) / total * 100.0, 10)
        std = round(pstdev(values), 10) if len(values) > 1 else 0.0
        p10 = round(_quantile(values, 0.10), 10) if values else 0.0
        p90 = round(_quantile(values, 0.90), 10) if values else 0.0
        spread = round(p90 - p10, 10)
        corr = round(_corr(values, score[:len(values)]), 10) if values else 0.0
        abs_corr = round(abs(corr), 10)

        variance_present = std >= config["minimum_nonzero_component_std"]
        signal_present = abs_corr >= config["minimum_abs_correlation_for_signal"]
        compression = spread < 0.01 or std < config["minimum_nonzero_component_std"]
        noisy = variance_present and abs_corr < config["minimum_abs_correlation_for_signal"]

        if compression:
            tier = "COMPRESSED"
        elif signal_present and abs_corr >= 0.20:
            tier = "STRONG_ATTRIBUTION"
        elif signal_present:
            tier = "WEAK_ATTRIBUTION"
        elif noisy:
            tier = "NOISY_LOW_ATTRIBUTION"
        else:
            tier = "NEUTRAL"

        records.append(ComponentAttributionRecord(
            component_name=component,
            coverage_count=len(values),
            coverage_percent=coverage,
            mean_value=round(mean(values), 10) if values else 0.0,
            median_value=round(median(values), 10) if values else 0.0,
            std_value=std,
            min_value=round(min(values), 10) if values else 0.0,
            max_value=round(max(values), 10) if values else 0.0,
            p10_value=p10,
            p90_value=p90,
            spread_p90_p10=spread,
            correlation_to_entry_score=corr,
            abs_correlation_to_entry_score=abs_corr,
            variance_present=variance_present,
            attribution_signal_present=signal_present,
            compression_detected=compression,
            noisy_component_detected=noisy,
            attribution_tier=tier,
        ))

    return records


def build_pair_correlations(
    rows: List[Dict[str, Any]],
    config: Dict[str, float],
) -> List[ComponentPairCorrelationRecord]:
    records: List[ComponentPairCorrelationRecord] = []
    value_map = {component: _component_values(rows, component) for component in REQUIRED_REAL_COMPONENTS}
    for i, a in enumerate(REQUIRED_REAL_COMPONENTS):
        for b in REQUIRED_REAL_COMPONENTS[i + 1:]:
            va = value_map[a]
            vb = value_map[b]
            n = min(len(va), len(vb))
            corr = round(_corr(va[:n], vb[:n]), 10) if n > 1 else 0.0
            abs_corr = round(abs(corr), 10)
            records.append(ComponentPairCorrelationRecord(
                component_a=a,
                component_b=b,
                correlation=corr,
                abs_correlation=abs_corr,
                redundancy_risk_detected=abs_corr >= config["maximum_component_pair_abs_correlation"],
            ))
    return records


def build_summary(
    rows: List[Dict[str, Any]],
    attribution: List[ComponentAttributionRecord],
    pairs: List[ComponentPairCorrelationRecord],
    config: Dict[str, float],
) -> List[AttributionSummaryRecord]:
    record_count = len(rows)
    coverage_pass_count = sum(1 for item in attribution if item.coverage_percent >= config["minimum_component_coverage_percent"])
    variance_count = sum(1 for item in attribution if item.variance_present)
    compressed_count = sum(1 for item in attribution if item.compression_detected)
    signal_count = sum(1 for item in attribution if item.attribution_signal_present)
    noisy_count = sum(1 for item in attribution if item.noisy_component_detected)
    redundant_pair_count = sum(1 for item in pairs if item.redundancy_risk_detected)
    final_score_only_count = sum(1 for row in rows if str(row.get("final_score_only_record", "")).lower() == "true")
    noisy_share = noisy_count / max(len(REQUIRED_REAL_COMPONENTS), 1) * 100.0

    return [
        AttributionSummaryRecord("record_count", float(record_count), record_count >= config["minimum_record_count"], "Enough runtime telemetry records exist."),
        AttributionSummaryRecord("expected_record_count_match", float(record_count), record_count == config["expected_record_count"], "Expected 5000 records."),
        AttributionSummaryRecord("coverage_pass_count", float(coverage_pass_count), coverage_pass_count == len(REQUIRED_REAL_COMPONENTS), "All components have full coverage."),
        AttributionSummaryRecord("variance_component_count", float(variance_count), variance_count >= config["minimum_component_variance_count"], "Enough components have nonzero variance."),
        AttributionSummaryRecord("compressed_component_count", float(compressed_count), compressed_count == 0, "No component should remain compressed."),
        AttributionSummaryRecord("attribution_signal_count", float(signal_count), signal_count >= 1, "At least one component should show attribution signal."),
        AttributionSummaryRecord("noisy_component_share_percent", round(noisy_share, 10), noisy_share <= config["maximum_noisy_component_share_percent"], "Noisy components must not dominate."),
        AttributionSummaryRecord("redundant_pair_count", float(redundant_pair_count), redundant_pair_count == 0, "No near-duplicate component pair should dominate attribution."),
        AttributionSummaryRecord("final_score_only_record_count", float(final_score_only_count), final_score_only_count == 0, "Final-score-only records must be removed."),
    ]


def run_real_runtime_component_attribution_rerun(
    r13_10_r1_dir: Path | str = DEFAULT_R13_10_R1_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    r13_10_r1_dir = Path(r13_10_r1_dir)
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

    source_report = _read_json(r13_10_r1_dir / "runtime_component_telemetry_review_rerun_report.json")
    rows = _read_csv(r13_10_r1_dir / "runtime_component_telemetry_review_records.csv")

    attribution = build_component_attribution(rows, active_config)
    pairs = build_pair_correlations(rows, active_config)
    summary = build_summary(rows, attribution, pairs, active_config)

    _write_csv(output_dir / "real_runtime_component_attribution.csv", [asdict(item) for item in attribution])
    _write_csv(output_dir / "real_runtime_component_pair_correlation.csv", [asdict(item) for item in pairs])
    _write_csv(output_dir / "real_runtime_component_attribution_summary.csv", [asdict(item) for item in summary])

    coverage_pass_count = sum(1 for item in attribution if item.coverage_percent >= active_config["minimum_component_coverage_percent"])
    variance_count = sum(1 for item in attribution if item.variance_present)
    compressed_count = sum(1 for item in attribution if item.compression_detected)
    signal_count = sum(1 for item in attribution if item.attribution_signal_present)
    noisy_count = sum(1 for item in attribution if item.noisy_component_detected)
    redundant_pair_count = sum(1 for item in pairs if item.redundancy_risk_detected)
    final_score_only_count = sum(1 for row in rows if str(row.get("final_score_only_record", "")).lower() == "true")
    summary_fail_count = sum(1 for item in summary if not item.passed)

    strongest = max(attribution, key=lambda item: item.abs_correlation_to_entry_score, default=None)
    weakest = min(attribution, key=lambda item: item.abs_correlation_to_entry_score, default=None)

    blockers: List[str] = []
    if source_report and not source_report.get("next_r13_4_attribution_rerun_required", False):
        blockers.append("SOURCE_R13_10_R1_NOT_READY_FOR_ATTRIBUTION")
    if not rows:
        blockers.append("NO_RUNTIME_COMPONENT_TELEMETRY_RECORDS")
    if coverage_pass_count < len(REQUIRED_REAL_COMPONENTS):
        blockers.append("COMPONENT_COVERAGE_INCOMPLETE")
    if variance_count < active_config["minimum_component_variance_count"]:
        blockers.append("INSUFFICIENT_COMPONENT_VARIANCE")
    if compressed_count > 0:
        blockers.append("COMPRESSED_COMPONENTS_DETECTED")
    if final_score_only_count > 0:
        blockers.append("FINAL_SCORE_ONLY_RECORDS_PRESENT")
    if redundant_pair_count > 0:
        blockers.append("REDUNDANT_COMPONENT_PAIR_DETECTED")
    if summary_fail_count > 0:
        blockers.append("SUMMARY_GATE_FAILURES_PRESENT")

    ready = not blockers

    report = {
        "real_runtime_component_attribution_status": STATUS_COMPLETED,
        "real_runtime_component_attribution_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r13_10_r1_report_loaded": bool(source_report),
        "source_r13_10_r1_decision": source_report.get("runtime_component_telemetry_rerun_decision"),
        "source_next_r13_4_attribution_rerun_required": bool(source_report.get("next_r13_4_attribution_rerun_required", False)),
        "runtime_component_record_count": len(rows),
        "record_count_matches_expected": len(rows) == int(active_config["expected_record_count"]),
        "real_runtime_component_count": len(REQUIRED_REAL_COMPONENTS),
        "attribution_records_created": bool(attribution),
        "attribution_record_count": len(attribution),
        "component_pair_correlation_created": bool(pairs),
        "component_pair_correlation_count": len(pairs),
        "component_coverage_pass_count": coverage_pass_count,
        "component_variance_present_count": variance_count,
        "compressed_component_count": compressed_count,
        "attribution_signal_component_count": signal_count,
        "noisy_component_count": noisy_count,
        "redundant_component_pair_count": redundant_pair_count,
        "final_score_only_record_count": final_score_only_count,
        "summary_gate_count": len(summary),
        "summary_gate_fail_count": summary_fail_count,
        "strongest_component_name": strongest.component_name if strongest else "NONE",
        "strongest_component_abs_correlation": strongest.abs_correlation_to_entry_score if strongest else 0.0,
        "weakest_component_name": weakest.component_name if weakest else "NONE",
        "weakest_component_abs_correlation": weakest.abs_correlation_to_entry_score if weakest else 0.0,
        "real_runtime_component_attribution_passed": ready,
        "review_only_patch_not_runtime": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_r13_8_calibration_rerun_required": ready,
        "next_lifecycle_replay_rerun_allowed": False,
        "next_paperbroker_shadow_review_allowed": False,
        "next_live_readiness_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }

    _write_json(output_dir / "real_runtime_component_attribution_rerun_report.json", report)

    if progress:
        for key in [
            "real_runtime_component_attribution_status",
            "real_runtime_component_attribution_decision",
            "version",
            "source_r13_10_r1_decision",
            "runtime_component_record_count",
            "record_count_matches_expected",
            "attribution_record_count",
            "component_pair_correlation_count",
            "component_coverage_pass_count",
            "component_variance_present_count",
            "compressed_component_count",
            "attribution_signal_component_count",
            "noisy_component_count",
            "redundant_component_pair_count",
            "final_score_only_record_count",
            "summary_gate_fail_count",
            "strongest_component_name",
            "strongest_component_abs_correlation",
            "weakest_component_name",
            "weakest_component_abs_correlation",
            "real_runtime_component_attribution_passed",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_r13_8_calibration_rerun_required",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_real_runtime_component_attribution_rerun(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_real_runtime_component_attribution_rerun(
        r13_10_r1_dir=DEFAULT_R13_10_R1_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--r13-10-r1-dir", default=str(DEFAULT_R13_10_R1_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_real_runtime_component_attribution_rerun(
        r13_10_r1_dir=Path(args.r13_10_r1_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
