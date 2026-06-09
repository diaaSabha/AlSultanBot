from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, pstdev
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.34-r13.10-r1"
STEP_NAME = "Runtime Component Telemetry Review Rerun on Patched Source"

DEFAULT_R13_11_R2_DIR = Path("memory/entry_engine_runtime_source_patch_validation_rerun")
DEFAULT_OUTPUT_DIR = Path("memory/runtime_component_telemetry_review_rerun_on_patched_source")

STATUS_COMPLETED = "RUNTIME_COMPONENT_TELEMETRY_REVIEW_RERUN_COMPLETED"
DECISION_READY = "RUNTIME_COMPONENT_TELEMETRY_REVIEW_READY_FOR_ATTRIBUTION_RERUN"
DECISION_HELD = "RUNTIME_COMPONENT_TELEMETRY_REVIEW_HELD_FOR_REPAIR"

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
    "required_component_count": 12,
    "minimum_component_coverage_percent": 100.0,
    "minimum_component_variance_count": 6,
    "minimum_nonzero_component_std": 0.000001,
}


@dataclass(frozen=True)
class RuntimeTelemetryReviewRecord:
    lifecycle_id: str
    source_decision_id: str
    symbol: str
    timeframe: str
    market_state: str
    entry_stack_score: float
    runtime_component_contract_version: str
    runtime_component_count: int
    component_source_mode: str
    final_score_only_record: bool
    momentum_score: float
    trend_score: float
    breakout_score: float
    volume_score: float
    liquidity_score: float
    volatility_score: float
    regime_score: float
    orderflow_proxy_score: float
    conviction_score: float
    risk_context_score: float
    rr_quality_score: float
    noise_penalty_score: float


@dataclass(frozen=True)
class RuntimeTelemetryComponentCoverage:
    component_name: str
    coverage_count: int
    coverage_percent: float
    mean_value: float
    std_value: float
    min_value: float
    max_value: float
    coverage_passed: bool
    variance_present: bool


@dataclass(frozen=True)
class RuntimeTelemetryGateRecord:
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


def _bounded(value: float) -> float:
    if value > 1.0 and value <= 100.0:
        value = value / 100.0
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


def _load_validation_rows(r13_11_r2_dir: Path) -> List[Dict[str, Any]]:
    return _read_csv(r13_11_r2_dir / "runtime_source_patch_validation_records.csv")


def normalize_runtime_telemetry_records(rows: List[Dict[str, Any]]) -> List[RuntimeTelemetryReviewRecord]:
    records: List[RuntimeTelemetryReviewRecord] = []
    for idx, row in enumerate(rows):
        component_count = sum(1 for component in REQUIRED_REAL_COMPONENTS if component in row)
        final_score_only = bool(str(row.get("final_score_only_record", "")).lower() == "true")
        if component_count < len(REQUIRED_REAL_COMPONENTS):
            final_score_only = True

        records.append(RuntimeTelemetryReviewRecord(
            lifecycle_id=_safe_str(row.get("lifecycle_id"), f"LIFECYCLE-{idx:04d}"),
            source_decision_id=_safe_str(row.get("source_decision_id"), f"DECISION-{idx:04d}"),
            symbol=_safe_str(row.get("symbol"), "UNKNOWN_SYMBOL"),
            timeframe=_safe_str(row.get("timeframe"), "UNKNOWN_TIMEFRAME"),
            market_state=_safe_str(row.get("market_state"), "UNKNOWN_STATE"),
            entry_stack_score=_bounded(_safe_float(row.get("entry_stack_score"), 0.0)),
            runtime_component_contract_version=_safe_str(row.get("runtime_component_contract_version"), "UNKNOWN_VERSION"),
            runtime_component_count=int(_safe_float(row.get("runtime_component_count"), component_count)),
            component_source_mode=_safe_str(row.get("component_source_mode"), "UNKNOWN_SOURCE_MODE"),
            final_score_only_record=final_score_only,
            momentum_score=_bounded(_safe_float(row.get("momentum_score"), 0.0)),
            trend_score=_bounded(_safe_float(row.get("trend_score"), 0.0)),
            breakout_score=_bounded(_safe_float(row.get("breakout_score"), 0.0)),
            volume_score=_bounded(_safe_float(row.get("volume_score"), 0.0)),
            liquidity_score=_bounded(_safe_float(row.get("liquidity_score"), 0.0)),
            volatility_score=_bounded(_safe_float(row.get("volatility_score"), 0.0)),
            regime_score=_bounded(_safe_float(row.get("regime_score"), 0.0)),
            orderflow_proxy_score=_bounded(_safe_float(row.get("orderflow_proxy_score"), 0.0)),
            conviction_score=_bounded(_safe_float(row.get("conviction_score"), 0.0)),
            risk_context_score=_bounded(_safe_float(row.get("risk_context_score"), 0.0)),
            rr_quality_score=_bounded(_safe_float(row.get("rr_quality_score"), 0.0)),
            noise_penalty_score=_bounded(_safe_float(row.get("noise_penalty_score"), 0.0)),
        ))
    return records


def validate_component_coverage(records: List[RuntimeTelemetryReviewRecord], config: Dict[str, float]) -> List[RuntimeTelemetryComponentCoverage]:
    rows = [asdict(item) for item in records]
    total = max(len(rows), 1)
    out: List[RuntimeTelemetryComponentCoverage] = []

    for component in REQUIRED_REAL_COMPONENTS:
        values = [_safe_float(row.get(component), float("nan")) for row in rows]
        values = [value for value in values if not math.isnan(value)]
        coverage = round(len(values) / total * 100.0, 10)
        std = round(pstdev(values), 10) if len(values) > 1 else 0.0
        out.append(RuntimeTelemetryComponentCoverage(
            component_name=component,
            coverage_count=len(values),
            coverage_percent=coverage,
            mean_value=round(mean(values), 10) if values else 0.0,
            std_value=std,
            min_value=round(min(values), 10) if values else 0.0,
            max_value=round(max(values), 10) if values else 0.0,
            coverage_passed=coverage >= config["minimum_component_coverage_percent"],
            variance_present=std >= config["minimum_nonzero_component_std"],
        ))
    return out


def create_gate_records(
    records: List[RuntimeTelemetryReviewRecord],
    coverage: List[RuntimeTelemetryComponentCoverage],
    config: Dict[str, float],
) -> List[RuntimeTelemetryGateRecord]:
    record_count = len(records)
    real_runtime_count = sum(1 for item in records if item.component_source_mode in {
        "REAL_RUNTIME_SOURCE_PATCH_REVIEW_COPY_SAFE",
        "REAL_RUNTIME_SOURCE_PATCH_REVIEW",
        "REAL_RUNTIME_COMPONENT_COLUMN",
    })
    final_score_only_count = sum(1 for item in records if item.final_score_only_record)
    coverage_pass_count = sum(1 for item in coverage if item.coverage_passed)
    variance_count = sum(1 for item in coverage if item.variance_present)

    return [
        RuntimeTelemetryGateRecord(
            gate_name="RECORD_COUNT",
            passed=record_count >= config["minimum_record_count"],
            observed_value=float(record_count),
            required_value=float(config["minimum_record_count"]),
            detail="Runtime telemetry rerun requires enough patched source records.",
        ),
        RuntimeTelemetryGateRecord(
            gate_name="EXPECTED_RECORD_COUNT",
            passed=record_count == config["expected_record_count"],
            observed_value=float(record_count),
            required_value=float(config["expected_record_count"]),
            detail="Expected 5000 records from r13 lifecycle sample.",
        ),
        RuntimeTelemetryGateRecord(
            gate_name="REAL_RUNTIME_COMPONENT_RECORD_COUNT",
            passed=real_runtime_count == record_count and record_count > 0,
            observed_value=float(real_runtime_count),
            required_value=float(record_count),
            detail="All records must come from real runtime component source patch output.",
        ),
        RuntimeTelemetryGateRecord(
            gate_name="FINAL_SCORE_ONLY_BLOCKED",
            passed=final_score_only_count == 0,
            observed_value=float(final_score_only_count),
            required_value=0.0,
            detail="No entry_stack_score-only lifecycle records are allowed.",
        ),
        RuntimeTelemetryGateRecord(
            gate_name="COMPONENT_COVERAGE",
            passed=coverage_pass_count == len(REQUIRED_REAL_COMPONENTS),
            observed_value=float(coverage_pass_count),
            required_value=float(len(REQUIRED_REAL_COMPONENTS)),
            detail="All 12 required components must be present.",
        ),
        RuntimeTelemetryGateRecord(
            gate_name="COMPONENT_VARIANCE",
            passed=variance_count >= config["minimum_component_variance_count"],
            observed_value=float(variance_count),
            required_value=float(config["minimum_component_variance_count"]),
            detail="Enough components must have nonzero variance for attribution/calibration.",
        ),
    ]


def run_runtime_component_telemetry_review_rerun_on_patched_source(
    r13_11_r2_dir: Path | str = DEFAULT_R13_11_R2_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    r13_11_r2_dir = Path(r13_11_r2_dir)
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

    source_report = _read_json(r13_11_r2_dir / "entry_engine_runtime_source_patch_validation_rerun_report.json")
    rows = _load_validation_rows(r13_11_r2_dir)
    records = normalize_runtime_telemetry_records(rows)
    coverage = validate_component_coverage(records, active_config)
    gates = create_gate_records(records, coverage, active_config)

    _write_csv(output_dir / "runtime_component_telemetry_review_records.csv", [asdict(item) for item in records])
    _write_csv(output_dir / "runtime_component_telemetry_component_coverage.csv", [asdict(item) for item in coverage])
    _write_csv(output_dir / "runtime_component_telemetry_gate_results.csv", [asdict(item) for item in gates])

    record_count = len(records)
    real_runtime_count = sum(1 for item in records if item.component_source_mode in {
        "REAL_RUNTIME_SOURCE_PATCH_REVIEW_COPY_SAFE",
        "REAL_RUNTIME_SOURCE_PATCH_REVIEW",
        "REAL_RUNTIME_COMPONENT_COLUMN",
    })
    final_score_only_count = sum(1 for item in records if item.final_score_only_record)
    coverage_pass_count = sum(1 for item in coverage if item.coverage_passed)
    variance_count = sum(1 for item in coverage if item.variance_present)
    gate_pass_count = sum(1 for item in gates if item.passed)
    gate_fail_count = len(gates) - gate_pass_count

    blockers: List[str] = []
    if source_report and not source_report.get("next_r13_10_rerun_required", False):
        blockers.append("SOURCE_R13_11_R2_NOT_READY_FOR_R13_10_RERUN")
    if not rows:
        blockers.append("NO_PATCHED_SOURCE_VALIDATION_RECORDS_FOUND")
    for gate in gates:
        if not gate.passed:
            blockers.append(f"GATE_FAILED:{gate.gate_name}")

    ready = not blockers

    report = {
        "runtime_component_telemetry_rerun_status": STATUS_COMPLETED,
        "runtime_component_telemetry_rerun_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r13_11_r2_report_loaded": bool(source_report),
        "source_r13_11_r2_decision": source_report.get("entry_engine_runtime_source_patch_validation_decision"),
        "source_next_r13_10_rerun_required": bool(source_report.get("next_r13_10_rerun_required", False)),
        "runtime_component_review_records_created": bool(records),
        "runtime_component_review_record_count": record_count,
        "record_count_matches_expected": record_count == int(active_config["expected_record_count"]),
        "real_runtime_component_record_count": real_runtime_count,
        "final_score_only_record_count": final_score_only_count,
        "final_score_only_records_blocked": final_score_only_count == 0,
        "required_runtime_component_count": len(REQUIRED_REAL_COMPONENTS),
        "component_coverage_created": bool(coverage),
        "component_coverage_pass_count": coverage_pass_count,
        "component_variance_present_count": variance_count,
        "gate_results_created": bool(gates),
        "gate_pass_count": gate_pass_count,
        "gate_fail_count": gate_fail_count,
        "runtime_component_telemetry_rerun_passed": ready,
        "review_only_patch_not_runtime": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_r13_4_attribution_rerun_required": ready,
        "next_r13_8_calibration_rerun_required": ready,
        "next_lifecycle_replay_rerun_allowed": False,
        "next_paperbroker_shadow_review_allowed": False,
        "next_live_readiness_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "runtime_component_telemetry_review_rerun_report.json", report)

    if progress:
        for key in [
            "runtime_component_telemetry_rerun_status",
            "runtime_component_telemetry_rerun_decision",
            "version",
            "source_r13_11_r2_decision",
            "source_next_r13_10_rerun_required",
            "runtime_component_review_record_count",
            "record_count_matches_expected",
            "real_runtime_component_record_count",
            "final_score_only_record_count",
            "final_score_only_records_blocked",
            "component_coverage_pass_count",
            "component_variance_present_count",
            "gate_pass_count",
            "gate_fail_count",
            "runtime_component_telemetry_rerun_passed",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_r13_4_attribution_rerun_required",
            "next_r13_8_calibration_rerun_required",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_runtime_component_telemetry_review_rerun_on_patched_source(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_runtime_component_telemetry_review_rerun_on_patched_source(
        r13_11_r2_dir=DEFAULT_R13_11_R2_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--r13-11-r2-dir", default=str(DEFAULT_R13_11_R2_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_runtime_component_telemetry_review_rerun_on_patched_source(
        r13_11_r2_dir=Path(args.r13_11_r2_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
