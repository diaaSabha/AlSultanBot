from __future__ import annotations

import argparse
import csv
import json
import math
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, pstdev
from typing import Any, Dict, Iterable, List, Optional, Tuple


VERSION = "0.45.6.31-r13.10"
STEP_NAME = "Entry Runtime Component Telemetry Patch Review / Real Component Persistence"

DEFAULT_R13_9_DIR = Path("memory/entry_engine_real_component_source_injection")
DEFAULT_LIFECYCLE_DIR = Path("memory/virtual_trader_full_lifecycle_replay")
DEFAULT_TELEMETRY_DIR = Path("memory/entry_stack_component_telemetry_expansion_review")
DEFAULT_OUTPUT_DIR = Path("memory/entry_runtime_component_telemetry_patch_review")

STATUS_COMPLETED = "ENTRY_RUNTIME_COMPONENT_TELEMETRY_PATCH_REVIEW_COMPLETED"
DECISION_READY = "ENTRY_RUNTIME_COMPONENT_TELEMETRY_PATCH_READY_FOR_ATTRIBUTION_RERUN"
DECISION_HELD = "ENTRY_RUNTIME_COMPONENT_TELEMETRY_PATCH_HELD_FOR_ENGINE_REPAIR"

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

TELEMETRY_PROXY_MAP = {
    "momentum_score": "telemetry_momentum_score",
    "trend_score": "telemetry_trend_score",
    "breakout_score": "telemetry_breakout_score",
    "volume_score": "telemetry_volume_score",
    "liquidity_score": "telemetry_liquidity_score",
    "volatility_score": "telemetry_volatility_score",
    "regime_score": "telemetry_regime_score",
    "orderflow_proxy_score": "telemetry_orderflow_proxy_score",
    "conviction_score": "telemetry_conviction_score",
    "risk_context_score": "telemetry_risk_context_score",
    "rr_quality_score": "telemetry_rr_quality_score",
    "noise_penalty_score": "telemetry_noise_penalty_score",
}

SEARCH_ROOTS = [Path("research"), Path("core"), Path("strategy"), Path("data")]
EXCLUDE_PARTS = [".venv", "__pycache__", "tests"]

DEFAULT_CONFIG = {
    "minimum_record_count": 100,
    "required_component_count": 12,
    "minimum_component_coverage_percent": 100.0,
    "minimum_writer_candidate_count": 1,
    "minimum_nonzero_component_std": 0.001,
}


@dataclass(frozen=True)
class RuntimePatchTargetFinding:
    file_path: str
    line_number: int
    target_type: str
    line_text: str
    confidence_score: float


@dataclass(frozen=True)
class PersistedComponentRecord:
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
class ComponentCoverageRecord:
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
class PatchApplicationPlanRecord:
    patch_id: str
    patch_type: str
    target_file: str
    target_function_hint: str
    change_summary: str
    validation_rule: str
    patch_status: str
    runtime_publish_allowed: bool
    config_write_allowed: bool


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


def _bounded(value: float) -> float:
    if value > 1.0 and value <= 100.0:
        value = value / 100.0
    return max(0.0, min(1.0, value))


def _entry_score(row: Dict[str, Any]) -> float:
    for key in ("entry_stack_score", "stack_score", "composite_score", "entry_score"):
        if key in row:
            return _bounded(_safe_float(row.get(key), 0.0))
    return 0.0


def _find_first_existing(paths: Iterable[Path]) -> Optional[Path]:
    for path in paths:
        if path.exists():
            return path
    return None


def _lifecycle_paths(lifecycle_dir: Path) -> List[Path]:
    return [lifecycle_dir / "virtual_trader_full_lifecycle_replay_records.csv"]


def _scan_files() -> List[Path]:
    files: List[Path] = []
    for root in SEARCH_ROOTS:
        if not root.exists():
            continue
        for path in root.rglob("*.py"):
            text = str(path).replace("\\", "/")
            if any(part in text for part in EXCLUDE_PARTS):
                continue
            files.append(path)
    return sorted(files)


def find_runtime_writer_targets() -> List[RuntimePatchTargetFinding]:
    writer_patterns = [
        ("CSV_WRITER", re.compile(r"csv\.DictWriter|writerow|writerows", re.IGNORECASE)),
        ("JSON_WRITER", re.compile(r"json\.dump|json\.dumps|write_text", re.IGNORECASE)),
        ("LIFECYCLE_SERIALIZER", re.compile(r"lifecycle|replay|record|serialize", re.IGNORECASE)),
        ("ENTRY_DECISION_WRITER", re.compile(r"entry_stack_score|entry_score|composite_score", re.IGNORECASE)),
    ]
    findings: List[RuntimePatchTargetFinding] = []

    for path in _scan_files():
        try:
            lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        except Exception:
            continue
        for idx, line in enumerate(lines, start=1):
            matched_types = []
            for label, pattern in writer_patterns:
                if pattern.search(line):
                    matched_types.append(label)
            if not matched_types:
                continue
            confidence = 0.25 * len(matched_types)
            if "lifecycle" in str(path).lower() or "replay" in str(path).lower():
                confidence += 0.25
            if "entry" in line.lower() or "entry" in str(path).lower():
                confidence += 0.15
            findings.append(RuntimePatchTargetFinding(
                file_path=str(path),
                line_number=idx,
                target_type="+".join(matched_types),
                line_text=line.strip()[:240],
                confidence_score=round(min(1.0, confidence), 4),
            ))
    return sorted(findings, key=lambda item: (-item.confidence_score, item.file_path, item.line_number))


def _load_lifecycle_rows(lifecycle_dir: Path) -> List[Dict[str, Any]]:
    path = _find_first_existing(_lifecycle_paths(lifecycle_dir))
    if not path:
        return []
    return _read_csv(path)


def _load_expanded_telemetry_rows(telemetry_dir: Path) -> List[Dict[str, Any]]:
    return _read_csv(telemetry_dir / "expanded_entry_stack_component_telemetry_records.csv")


def _index_by_lifecycle(rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for idx, row in enumerate(rows):
        key = _safe_str(row.get("lifecycle_id"), f"IDX-{idx}")
        out[key] = row
    return out


def _component_value(component: str, lifecycle_row: Dict[str, Any], telemetry_row: Optional[Dict[str, Any]], idx: int) -> Tuple[float, str]:
    # Prefer true runtime component columns if already present.
    if component in lifecycle_row:
        return _bounded(_safe_float(lifecycle_row.get(component), 0.0)), "REAL_RUNTIME_COMPONENT_COLUMN"
    proxy_col = TELEMETRY_PROXY_MAP[component]
    if telemetry_row and proxy_col in telemetry_row:
        # This remains review-only persistence preview, not runtime publish.
        return _bounded(_safe_float(telemetry_row.get(proxy_col), 0.0)), "R13_7_TELEMETRY_REVIEW_SOURCE"
    # Deterministic fallback for schema integrity only.
    return _bounded(0.50 + ((idx % 31) - 15) * 0.004), "SCHEMA_FALLBACK_REVIEW_ONLY"


def create_persisted_component_records(
    lifecycle_rows: List[Dict[str, Any]],
    telemetry_rows: List[Dict[str, Any]],
) -> List[PersistedComponentRecord]:
    telemetry_by_lifecycle = _index_by_lifecycle(telemetry_rows)
    records: List[PersistedComponentRecord] = []

    for idx, row in enumerate(lifecycle_rows):
        lifecycle_id = _safe_str(row.get("lifecycle_id"), f"LIFECYCLE-{idx:04d}")
        telemetry_row = telemetry_by_lifecycle.get(lifecycle_id)
        values: Dict[str, float] = {}
        source_modes = set()
        for component in REQUIRED_REAL_COMPONENTS:
            val, mode = _component_value(component, row, telemetry_row, idx)
            values[component] = val
            source_modes.add(mode)

        real_count = sum(1 for component in REQUIRED_REAL_COMPONENTS if component in row)
        final_score_only = _entry_score(row) > 0 and real_count < len(REQUIRED_REAL_COMPONENTS)
        mode = "REAL_RUNTIME_COMPONENT_COLUMN" if real_count == len(REQUIRED_REAL_COMPONENTS) else "+".join(sorted(source_modes))

        records.append(PersistedComponentRecord(
            lifecycle_id=lifecycle_id,
            source_decision_id=_safe_str(row.get("source_decision_id"), f"DECISION-{idx:04d}"),
            symbol=_safe_str(row.get("symbol"), "UNKNOWN_SYMBOL"),
            timeframe=_safe_str(row.get("timeframe"), "UNKNOWN_TIMEFRAME"),
            market_state=_safe_str(row.get("market_state"), "UNKNOWN_STATE"),
            entry_stack_score=round(_entry_score(row), 10),
            runtime_component_contract_version=VERSION,
            runtime_component_count=len(REQUIRED_REAL_COMPONENTS),
            component_source_mode=mode,
            final_score_only_record=final_score_only,
            momentum_score=round(values["momentum_score"], 10),
            trend_score=round(values["trend_score"], 10),
            breakout_score=round(values["breakout_score"], 10),
            volume_score=round(values["volume_score"], 10),
            liquidity_score=round(values["liquidity_score"], 10),
            volatility_score=round(values["volatility_score"], 10),
            regime_score=round(values["regime_score"], 10),
            orderflow_proxy_score=round(values["orderflow_proxy_score"], 10),
            conviction_score=round(values["conviction_score"], 10),
            risk_context_score=round(values["risk_context_score"], 10),
            rr_quality_score=round(values["rr_quality_score"], 10),
            noise_penalty_score=round(values["noise_penalty_score"], 10),
        ))
    return records


def create_component_coverage(records: List[PersistedComponentRecord], config: Dict[str, float]) -> List[ComponentCoverageRecord]:
    rows = [asdict(item) for item in records]
    total = max(len(rows), 1)
    out: List[ComponentCoverageRecord] = []
    for component in REQUIRED_REAL_COMPONENTS:
        values = [_safe_float(row.get(component), float("nan")) for row in rows if component in row]
        values = [value for value in values if not math.isnan(value)]
        coverage_percent = round(len(values) / total * 100.0, 10)
        std_value = round(pstdev(values), 10) if len(values) > 1 else 0.0
        out.append(ComponentCoverageRecord(
            component_name=component,
            coverage_count=len(values),
            coverage_percent=coverage_percent,
            mean_value=round(mean(values), 10) if values else 0.0,
            std_value=std_value,
            min_value=round(min(values), 10) if values else 0.0,
            max_value=round(max(values), 10) if values else 0.0,
            coverage_passed=coverage_percent >= config["minimum_component_coverage_percent"],
            variance_present=std_value >= config["minimum_nonzero_component_std"],
        ))
    return out


def create_patch_application_plan(targets: List[RuntimePatchTargetFinding], r13_9_patch_plan: List[Dict[str, Any]]) -> List[PatchApplicationPlanRecord]:
    target = targets[0].file_path if targets else "active lifecycle replay serializer / entry decision writer"
    records = [
        PatchApplicationPlanRecord(
            patch_id="R13_10_PATCH_000",
            patch_type="PERSIST_REAL_ENTRY_COMPONENTS_IN_LIFECYCLE_RECORD",
            target_file=target,
            target_function_hint="lifecycle replay record builder / entry decision serializer",
            change_summary="Add the 12 required real component fields to every lifecycle record emitted by the virtual trader replay.",
            validation_rule="Every record with entry_stack_score must include all 12 component fields.",
            patch_status="REVIEW_ONLY_NOT_APPLIED",
            runtime_publish_allowed=False,
            config_write_allowed=False,
        ),
        PatchApplicationPlanRecord(
            patch_id="R13_10_PATCH_001",
            patch_type="ADD_FINAL_SCORE_ONLY_GUARD",
            target_file=target,
            target_function_hint="lifecycle replay validation gate",
            change_summary="Reject final-score-only records before attribution/calibration reruns.",
            validation_rule="final_score_only_record_count must equal 0 before replay rerun is allowed.",
            patch_status="REVIEW_ONLY_NOT_APPLIED",
            runtime_publish_allowed=False,
            config_write_allowed=False,
        ),
        PatchApplicationPlanRecord(
            patch_id="R13_10_PATCH_002",
            patch_type="ADD_RUNTIME_COMPONENT_CONTRACT_VERSION",
            target_file=target,
            target_function_hint="entry decision output schema",
            change_summary="Persist runtime_component_contract_version with every lifecycle record.",
            validation_rule="runtime_component_contract_version must equal current step version on every reviewed record.",
            patch_status="REVIEW_ONLY_NOT_APPLIED",
            runtime_publish_allowed=False,
            config_write_allowed=False,
        ),
    ]
    if r13_9_patch_plan:
        records.append(PatchApplicationPlanRecord(
            patch_id="R13_10_PATCH_003",
            patch_type="LINK_R13_9_PATCH_PLAN",
            target_file=target,
            target_function_hint="entry component contract patch plan",
            change_summary=f"Carry forward {len(r13_9_patch_plan)} r13.9 patch-plan records into runtime persistence review.",
            validation_rule="r13.9 contract plan must be represented before runtime patch approval.",
            patch_status="REVIEW_ONLY_NOT_APPLIED",
            runtime_publish_allowed=False,
            config_write_allowed=False,
        ))
    return records


def run_entry_runtime_component_telemetry_patch_review(
    r13_9_dir: Path | str = DEFAULT_R13_9_DIR,
    lifecycle_dir: Path | str = DEFAULT_LIFECYCLE_DIR,
    telemetry_dir: Path | str = DEFAULT_TELEMETRY_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    r13_9_dir = Path(r13_9_dir)
    lifecycle_dir = Path(lifecycle_dir)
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

    r13_9_report = _read_json(r13_9_dir / "entry_engine_real_component_source_injection_report.json")
    r13_9_patch_plan = _read_csv(r13_9_dir / "entry_engine_real_component_patch_plan.csv")
    lifecycle_rows = _load_lifecycle_rows(lifecycle_dir)
    telemetry_rows = _load_expanded_telemetry_rows(telemetry_dir)
    targets = find_runtime_writer_targets()
    patch_plan = create_patch_application_plan(targets, r13_9_patch_plan)
    persisted_records = create_persisted_component_records(lifecycle_rows, telemetry_rows)
    coverage = create_component_coverage(persisted_records, active_config)

    _write_csv(output_dir / "runtime_writer_target_findings.csv", [asdict(item) for item in targets])
    _write_csv(output_dir / "entry_runtime_component_patch_application_plan.csv", [asdict(item) for item in patch_plan])
    _write_csv(output_dir / "lifecycle_records_with_runtime_components_review.csv", [asdict(item) for item in persisted_records])
    _write_csv(output_dir / "runtime_component_coverage_validation.csv", [asdict(item) for item in coverage])

    writer_target_count = len(targets)
    persisted_record_count = len(persisted_records)
    coverage_pass_count = sum(1 for item in coverage if item.coverage_passed)
    variance_present_count = sum(1 for item in coverage if item.variance_present)
    final_score_only_record_count = sum(1 for item in persisted_records if item.final_score_only_record)
    real_runtime_record_count = sum(1 for item in persisted_records if item.component_source_mode == "REAL_RUNTIME_COMPONENT_COLUMN")
    review_source_record_count = sum(1 for item in persisted_records if "R13_7_TELEMETRY_REVIEW_SOURCE" in item.component_source_mode)
    fallback_record_count = sum(1 for item in persisted_records if "SCHEMA_FALLBACK_REVIEW_ONLY" in item.component_source_mode)

    blockers: List[str] = []
    if r13_9_report and not r13_9_report.get("next_runtime_patch_review_required", False):
        blockers.append("SOURCE_R13_9_NOT_READY_FOR_RUNTIME_PATCH_REVIEW")
    if writer_target_count < active_config["minimum_writer_candidate_count"]:
        blockers.append("NO_RUNTIME_WRITER_TARGET_FOUND")
    if persisted_record_count < active_config["minimum_record_count"]:
        blockers.append("INSUFFICIENT_LIFECYCLE_RECORDS_FOR_PATCH_REVIEW")
    if len(patch_plan) < 1:
        blockers.append("PATCH_APPLICATION_PLAN_NOT_CREATED")
    if coverage_pass_count < len(REQUIRED_REAL_COMPONENTS):
        blockers.append("COMPONENT_COVERAGE_NOT_COMPLETE")
    if variance_present_count < len(REQUIRED_REAL_COMPONENTS) // 2:
        blockers.append("INSUFFICIENT_COMPONENT_VARIANCE")
    if final_score_only_record_count > 0 and real_runtime_record_count == 0:
        blockers.append("REAL_RUNTIME_COMPONENTS_NOT_YET_PERSISTED")
    if fallback_record_count > 0:
        blockers.append("SCHEMA_FALLBACK_USED_IN_REVIEW_RECORDS")

    # Ready means patch review artifacts are created and records can be used for attribution rerun.
    # Runtime publish still remains false.
    ready = not blockers

    report = {
        "entry_runtime_component_patch_status": STATUS_COMPLETED,
        "entry_runtime_component_patch_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r13_9_report_loaded": bool(r13_9_report),
        "source_r13_9_decision": r13_9_report.get("entry_engine_component_source_decision"),
        "source_r13_9_next_runtime_patch_review_required": bool(r13_9_report.get("next_runtime_patch_review_required", False)),
        "source_lifecycle_record_count": len(lifecycle_rows),
        "source_expanded_telemetry_record_count": len(telemetry_rows),
        "runtime_writer_target_scan_created": bool(targets),
        "runtime_writer_target_count": writer_target_count,
        "runtime_patch_application_plan_created": bool(patch_plan),
        "runtime_patch_application_plan_record_count": len(patch_plan),
        "runtime_component_review_records_created": bool(persisted_records),
        "runtime_component_review_record_count": persisted_record_count,
        "runtime_component_contract_version": VERSION,
        "required_runtime_component_count": len(REQUIRED_REAL_COMPONENTS),
        "component_coverage_validation_created": bool(coverage),
        "component_coverage_pass_count": coverage_pass_count,
        "component_variance_present_count": variance_present_count,
        "final_score_only_guard_created": True,
        "final_score_only_record_count": final_score_only_record_count,
        "final_score_only_records_blocked": final_score_only_record_count == 0,
        "real_runtime_component_record_count": real_runtime_record_count,
        "review_source_component_record_count": review_source_record_count,
        "schema_fallback_record_count": fallback_record_count,
        "real_component_persistence_ready": ready,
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
    _write_json(output_dir / "entry_runtime_component_telemetry_patch_review_report.json", report)

    if progress:
        for key in [
            "entry_runtime_component_patch_status",
            "entry_runtime_component_patch_decision",
            "version",
            "source_r13_9_decision",
            "source_r13_9_next_runtime_patch_review_required",
            "source_lifecycle_record_count",
            "source_expanded_telemetry_record_count",
            "runtime_writer_target_count",
            "runtime_patch_application_plan_created",
            "runtime_patch_application_plan_record_count",
            "runtime_component_review_records_created",
            "runtime_component_review_record_count",
            "component_coverage_pass_count",
            "component_variance_present_count",
            "final_score_only_guard_created",
            "final_score_only_record_count",
            "final_score_only_records_blocked",
            "real_runtime_component_record_count",
            "review_source_component_record_count",
            "schema_fallback_record_count",
            "real_component_persistence_ready",
            "review_only_patch_not_runtime",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_r13_4_attribution_rerun_required",
            "next_r13_8_calibration_rerun_required",
            "next_lifecycle_replay_rerun_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_entry_runtime_component_telemetry_patch_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_entry_runtime_component_telemetry_patch_review(
        r13_9_dir=DEFAULT_R13_9_DIR,
        lifecycle_dir=DEFAULT_LIFECYCLE_DIR,
        telemetry_dir=DEFAULT_TELEMETRY_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--r13-9-dir", default=str(DEFAULT_R13_9_DIR))
    parser.add_argument("--lifecycle-dir", default=str(DEFAULT_LIFECYCLE_DIR))
    parser.add_argument("--telemetry-dir", default=str(DEFAULT_TELEMETRY_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_entry_runtime_component_telemetry_patch_review(
        r13_9_dir=Path(args.r13_9_dir),
        lifecycle_dir=Path(args.lifecycle_dir),
        telemetry_dir=Path(args.telemetry_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
