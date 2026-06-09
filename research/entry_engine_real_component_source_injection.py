from __future__ import annotations

import argparse
import ast
import csv
import json
import math
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Any, Dict, Iterable, List, Optional


VERSION = "0.45.6.30-r13.9"
STEP_NAME = "Entry Engine Real Component Source Injection / Runtime Telemetry Contract"

DEFAULT_R13_8_DIR = Path("memory/expanded_telemetry_component_calibration_rerun")
DEFAULT_R13_7_DIR = Path("memory/entry_stack_component_telemetry_expansion_review")
DEFAULT_OUTPUT_DIR = Path("memory/entry_engine_real_component_source_injection")

STATUS_COMPLETED = "ENTRY_ENGINE_REAL_COMPONENT_SOURCE_INJECTION_REVIEW_COMPLETED"
DECISION_READY = "ENTRY_ENGINE_REAL_COMPONENT_CONTRACT_READY_FOR_RUNTIME_PATCH_REVIEW"
DECISION_HELD = "ENTRY_ENGINE_REAL_COMPONENT_CONTRACT_HELD_FOR_ENGINE_SOURCE_REPAIR"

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

SEARCH_ROOTS = [Path("research"), Path("core"), Path("strategy"), Path("data")]
EXCLUDE_PARTS = [".venv", "__pycache__", "tests"]

DEFAULT_CONFIG = {
    "minimum_required_component_contract_count": 12,
    "minimum_engine_source_component_mentions": 6,
    "minimum_patch_plan_record_count": 1,
}


@dataclass(frozen=True)
class ComponentContractField:
    field_name: str
    field_type: str
    required: bool
    min_value: float
    max_value: float
    description: str


@dataclass(frozen=True)
class EngineSourceFinding:
    file_path: str
    line_number: int
    finding_type: str
    component_name: str
    line_text: str


@dataclass(frozen=True)
class PatchPlanRecord:
    patch_id: str
    patch_type: str
    target_file_hint: str
    target_function_hint: str
    required_component: str
    proposed_contract_field: str
    proposed_logic_hint: str
    patch_status: str
    runtime_publish_allowed: bool
    config_write_allowed: bool


@dataclass(frozen=True)
class RuntimeTelemetrySchemaPreview:
    lifecycle_id: str
    source_decision_id: str
    symbol: str
    timeframe: str
    market_state: str
    entry_stack_score: float
    component_count: int
    telemetry_contract_version: str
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
    return max(0.0, min(1.0, value if value <= 1.0 else value / 100.0))


def build_component_contract() -> List[ComponentContractField]:
    descriptions = {
        "momentum_score": "Directional speed/impulse component from recent price movement.",
        "trend_score": "Trend alignment component.",
        "breakout_score": "Breakout/range expansion confirmation component.",
        "volume_score": "Volume participation confirmation component.",
        "liquidity_score": "Liquidity/spread/wall proxy component.",
        "volatility_score": "Volatility suitability component.",
        "regime_score": "Market regime compatibility component.",
        "orderflow_proxy_score": "Orderflow/pressure proxy component.",
        "conviction_score": "Aggregated conviction before final entry score.",
        "risk_context_score": "Risk context compatibility before risk engine approval.",
        "rr_quality_score": "Reward-risk quality preview component.",
        "noise_penalty_score": "Noise/false-break penalty component.",
    }
    return [
        ComponentContractField(
            field_name=name,
            field_type="float_0_1",
            required=True,
            min_value=0.0,
            max_value=1.0,
            description=descriptions[name],
        )
        for name in REQUIRED_REAL_COMPONENTS
    ]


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


def scan_engine_sources_for_components() -> List[EngineSourceFinding]:
    findings: List[EngineSourceFinding] = []
    patterns = {name: re.compile(rf"\b{name}\b", re.IGNORECASE) for name in REQUIRED_REAL_COMPONENTS}
    entry_patterns = {
        "entry_stack_score": re.compile(r"\bentry_stack_score\b", re.IGNORECASE),
        "composite_score": re.compile(r"\bcomposite_score\b", re.IGNORECASE),
        "entry_score": re.compile(r"\bentry_score\b", re.IGNORECASE),
    }

    for path in _scan_files():
        try:
            lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        except Exception:
            continue
        for idx, line in enumerate(lines, start=1):
            for component, pattern in patterns.items():
                if pattern.search(line):
                    findings.append(EngineSourceFinding(
                        file_path=str(path),
                        line_number=idx,
                        finding_type="REAL_COMPONENT_NAME_REFERENCE",
                        component_name=component,
                        line_text=line.strip()[:240],
                    ))
            for label, pattern in entry_patterns.items():
                if pattern.search(line):
                    findings.append(EngineSourceFinding(
                        file_path=str(path),
                        line_number=idx,
                        finding_type="ENTRY_SCORE_REFERENCE",
                        component_name=label,
                        line_text=line.strip()[:240],
                    ))
    return findings


def create_patch_plan(findings: List[EngineSourceFinding], contract: List[ComponentContractField]) -> List[PatchPlanRecord]:
    source_components = {finding.component_name for finding in findings if finding.finding_type == "REAL_COMPONENT_NAME_REFERENCE"}
    entry_score_files = [finding.file_path for finding in findings if finding.finding_type == "ENTRY_SCORE_REFERENCE"]
    target_hint = entry_score_files[0] if entry_score_files else "strategy/fast_decision_engine.py or active entry engine module"

    records: List[PatchPlanRecord] = []
    idx = 0

    for field in contract:
        if field.field_name in source_components:
            continue
        records.append(PatchPlanRecord(
            patch_id=f"PATCH-{idx:04d}",
            patch_type="ADD_REAL_COMPONENT_TO_ENTRY_TELEMETRY_CONTRACT",
            target_file_hint=target_hint,
            target_function_hint="function that computes entry_stack_score / composite entry score",
            required_component=field.field_name,
            proposed_contract_field=f"{field.field_name}: float  # normalized 0..1, required",
            proposed_logic_hint=f"Compute {field.field_name} before final entry_stack_score and persist it into every lifecycle decision record.",
            patch_status="REVIEW_ONLY_NOT_APPLIED",
            runtime_publish_allowed=False,
            config_write_allowed=False,
        ))
        idx += 1

    records.append(PatchPlanRecord(
        patch_id=f"PATCH-{idx:04d}",
        patch_type="ADD_ENTRY_COMPONENT_TELEMETRY_DATACLASS",
        target_file_hint=target_hint,
        target_function_hint="entry decision return object / lifecycle replay serializer",
        required_component="EntryComponentTelemetry",
        proposed_contract_field="entry_component_telemetry: dict[str, float]",
        proposed_logic_hint="Return final score plus all required component fields in the decision object; fail validation if any required component is missing.",
        patch_status="REVIEW_ONLY_NOT_APPLIED",
        runtime_publish_allowed=False,
        config_write_allowed=False,
    ))
    idx += 1

    records.append(PatchPlanRecord(
        patch_id=f"PATCH-{idx:04d}",
        patch_type="ADD_FINAL_SCORE_ONLY_REJECTION_GATE",
        target_file_hint=target_hint,
        target_function_hint="entry decision validation / lifecycle record writer",
        required_component="NO_FINAL_SCORE_ONLY",
        proposed_contract_field="final_score_only_dependency_allowed=False",
        proposed_logic_hint="Reject lifecycle replay readiness when entry_stack_score exists without the 12 required component fields.",
        patch_status="REVIEW_ONLY_NOT_APPLIED",
        runtime_publish_allowed=False,
        config_write_allowed=False,
    ))

    return records


def _source_preview_rows(r13_7_dir: Path) -> List[Dict[str, Any]]:
    rows = _read_csv(r13_7_dir / "expanded_entry_stack_component_telemetry_records.csv")
    return rows[:25]


def create_runtime_schema_preview(r13_7_dir: Path) -> List[RuntimeTelemetrySchemaPreview]:
    rows = _source_preview_rows(r13_7_dir)
    previews: List[RuntimeTelemetrySchemaPreview] = []
    for idx, row in enumerate(rows):
        # This is a schema preview. Values are read from telemetry if available, but output columns are real contract names.
        previews.append(RuntimeTelemetrySchemaPreview(
            lifecycle_id=_safe_str(row.get("lifecycle_id"), f"LIFECYCLE-{idx:04d}"),
            source_decision_id=_safe_str(row.get("source_decision_id"), f"DECISION-{idx:04d}"),
            symbol=_safe_str(row.get("symbol"), "UNKNOWN_SYMBOL"),
            timeframe=_safe_str(row.get("timeframe"), "UNKNOWN_TIMEFRAME"),
            market_state=_safe_str(row.get("market_state"), "UNKNOWN_STATE"),
            entry_stack_score=_bounded(_safe_float(row.get("entry_stack_score"), 0.0)),
            component_count=len(REQUIRED_REAL_COMPONENTS),
            telemetry_contract_version=VERSION,
            momentum_score=_bounded(_safe_float(row.get("telemetry_momentum_score"), 0.0)),
            trend_score=_bounded(_safe_float(row.get("telemetry_trend_score"), 0.0)),
            breakout_score=_bounded(_safe_float(row.get("telemetry_breakout_score"), 0.0)),
            volume_score=_bounded(_safe_float(row.get("telemetry_volume_score"), 0.0)),
            liquidity_score=_bounded(_safe_float(row.get("telemetry_liquidity_score"), 0.0)),
            volatility_score=_bounded(_safe_float(row.get("telemetry_volatility_score"), 0.0)),
            regime_score=_bounded(_safe_float(row.get("telemetry_regime_score"), 0.0)),
            orderflow_proxy_score=_bounded(_safe_float(row.get("telemetry_orderflow_proxy_score"), 0.0)),
            conviction_score=_bounded(_safe_float(row.get("telemetry_conviction_score"), 0.0)),
            risk_context_score=_bounded(_safe_float(row.get("telemetry_risk_context_score"), 0.0)),
            rr_quality_score=_bounded(_safe_float(row.get("telemetry_rr_quality_score"), 0.0)),
            noise_penalty_score=_bounded(_safe_float(row.get("telemetry_noise_penalty_score"), 0.0)),
        ))
    return previews


def _component_stats_from_preview(previews: List[RuntimeTelemetrySchemaPreview]) -> Dict[str, float]:
    output: Dict[str, float] = {}
    rows = [asdict(item) for item in previews]
    for component in REQUIRED_REAL_COMPONENTS:
        values = [_safe_float(row.get(component), 0.0) for row in rows]
        output[f"{component}_coverage_count"] = len(values)
        output[f"{component}_std"] = round(pstdev(values), 10) if len(values) > 1 else 0.0
    return output


def run_entry_engine_real_component_source_injection_review(
    r13_8_dir: Path | str = DEFAULT_R13_8_DIR,
    r13_7_dir: Path | str = DEFAULT_R13_7_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    r13_8_dir = Path(r13_8_dir)
    r13_7_dir = Path(r13_7_dir)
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

    r13_8_report = _read_json(r13_8_dir / "expanded_telemetry_component_calibration_rerun_report.json")
    r13_7_report = _read_json(r13_7_dir / "entry_stack_component_telemetry_expansion_report.json")

    contract = build_component_contract()
    findings = scan_engine_sources_for_components()
    patch_plan = create_patch_plan(findings, contract)
    schema_preview = create_runtime_schema_preview(r13_7_dir)

    _write_csv(output_dir / "entry_component_runtime_contract.csv", [asdict(item) for item in contract])
    _write_csv(output_dir / "entry_engine_source_component_findings.csv", [asdict(item) for item in findings])
    _write_csv(output_dir / "entry_engine_real_component_patch_plan.csv", [asdict(item) for item in patch_plan])
    _write_csv(output_dir / "runtime_telemetry_schema_preview.csv", [asdict(item) for item in schema_preview])

    source_component_mentions = {
        finding.component_name
        for finding in findings
        if finding.finding_type == "REAL_COMPONENT_NAME_REFERENCE" and finding.component_name in REQUIRED_REAL_COMPONENTS
    }
    entry_score_reference_count = sum(1 for item in findings if item.finding_type == "ENTRY_SCORE_REFERENCE")
    final_score_only_risk_detected = entry_score_reference_count > 0 and len(source_component_mentions) < len(REQUIRED_REAL_COMPONENTS)

    contract_component_count = len(contract)
    missing_source_component_count = len([component for component in REQUIRED_REAL_COMPONENTS if component not in source_component_mentions])
    source_real_component_coverage_percent = round(len(source_component_mentions) / max(len(REQUIRED_REAL_COMPONENTS), 1) * 100.0, 10)

    runtime_contract_created = contract_component_count >= active_config["minimum_required_component_contract_count"]
    patch_plan_created = len(patch_plan) >= active_config["minimum_patch_plan_record_count"]
    schema_preview_created = bool(schema_preview)
    component_stats = _component_stats_from_preview(schema_preview)

    blockers: List[str] = []
    if r13_8_report and not r13_8_report.get("next_engine_real_component_source_required", False):
        blockers.append("SOURCE_R13_8_DID_NOT_REQUIRE_REAL_COMPONENT_SOURCE")
    if not runtime_contract_created:
        blockers.append("RUNTIME_COMPONENT_CONTRACT_NOT_CREATED")
    if not patch_plan_created:
        blockers.append("REAL_COMPONENT_PATCH_PLAN_NOT_CREATED")
    if not schema_preview_created:
        blockers.append("RUNTIME_TELEMETRY_SCHEMA_PREVIEW_NOT_CREATED")
    if len(source_component_mentions) < active_config["minimum_engine_source_component_mentions"]:
        blockers.append("INSUFFICIENT_EXISTING_ENGINE_COMPONENT_SOURCE_MENTIONS")
    if final_score_only_risk_detected:
        blockers.append("FINAL_SCORE_ONLY_RUNTIME_RISK_DETECTED")

    # This step is expected to be held if existing runtime code lacks real components.
    # Ready only means the contract/patch plan is created AND enough real source is already present.
    ready = not blockers

    report = {
        "entry_engine_component_source_status": STATUS_COMPLETED,
        "entry_engine_component_source_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r13_8_report_loaded": bool(r13_8_report),
        "source_r13_8_decision": r13_8_report.get("expanded_telemetry_calibration_decision"),
        "source_r13_8_next_engine_real_component_source_required": bool(r13_8_report.get("next_engine_real_component_source_required", False)),
        "source_r13_7_report_loaded": bool(r13_7_report),
        "source_r13_7_derived_review_only_component_count": r13_7_report.get("derived_review_only_component_count"),
        "runtime_component_contract_created": runtime_contract_created,
        "runtime_component_contract_count": contract_component_count,
        "required_real_component_count": len(REQUIRED_REAL_COMPONENTS),
        "engine_source_scan_created": bool(findings),
        "engine_source_finding_count": len(findings),
        "entry_score_reference_count": entry_score_reference_count,
        "existing_real_component_source_mention_count": len(source_component_mentions),
        "existing_real_component_source_coverage_percent": source_real_component_coverage_percent,
        "missing_real_component_source_count": missing_source_component_count,
        "final_score_only_runtime_risk_detected": final_score_only_risk_detected,
        "real_component_patch_plan_created": patch_plan_created,
        "real_component_patch_plan_record_count": len(patch_plan),
        "runtime_telemetry_schema_preview_created": schema_preview_created,
        "runtime_telemetry_schema_preview_count": len(schema_preview),
        "runtime_telemetry_contract_version": VERSION,
        "component_stats_preview_created": bool(component_stats),
        "real_component_columns_injection_required": True,
        "derived_proxy_not_acceptable_for_runtime": True,
        "final_score_only_dependency_allowed": False,
        "review_only_patch_not_runtime": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_runtime_patch_review_required": True,
        "next_lifecycle_replay_rerun_allowed": False,
        "next_r13_4_attribution_rerun_allowed": False,
        "next_paperbroker_shadow_review_allowed": False,
        "next_live_readiness_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "entry_engine_real_component_source_injection_report.json", report)

    if progress:
        for key in [
            "entry_engine_component_source_status",
            "entry_engine_component_source_decision",
            "version",
            "source_r13_8_decision",
            "source_r13_8_next_engine_real_component_source_required",
            "source_r13_7_derived_review_only_component_count",
            "runtime_component_contract_created",
            "runtime_component_contract_count",
            "engine_source_scan_created",
            "engine_source_finding_count",
            "entry_score_reference_count",
            "existing_real_component_source_mention_count",
            "existing_real_component_source_coverage_percent",
            "missing_real_component_source_count",
            "final_score_only_runtime_risk_detected",
            "real_component_patch_plan_created",
            "real_component_patch_plan_record_count",
            "runtime_telemetry_schema_preview_created",
            "real_component_columns_injection_required",
            "derived_proxy_not_acceptable_for_runtime",
            "final_score_only_dependency_allowed",
            "review_only_patch_not_runtime",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_runtime_patch_review_required",
            "next_lifecycle_replay_rerun_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_entry_engine_real_component_source_injection_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_entry_engine_real_component_source_injection_review(
        r13_8_dir=DEFAULT_R13_8_DIR,
        r13_7_dir=DEFAULT_R13_7_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--r13-8-dir", default=str(DEFAULT_R13_8_DIR))
    parser.add_argument("--r13-7-dir", default=str(DEFAULT_R13_7_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_entry_engine_real_component_source_injection_review(
        r13_8_dir=Path(args.r13_8_dir),
        r13_7_dir=Path(args.r13_7_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
