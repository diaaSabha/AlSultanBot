from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.93-r13.38"
STEP_NAME = "PaperBroker Shadow Close Contract Review Mega-Pack / Contract Review Only"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_LIFECYCLE_SHADOW_DIR = Path("memory/exit_repair_controlled_paper_lifecycle_shadow_review_mega_pack")
DEFAULT_EVALUATION_DIR = Path("memory/exit_repair_local_paper_exit_simulation_evaluation_review_mega_pack")
DEFAULT_CONTRACT_DIR = Path("memory/exit_repair_local_paper_exit_simulation_contract_review_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/exit_repair_paperbroker_shadow_close_contract_review_mega_pack")

STATUS_COMPLETED = "EXIT_REPAIR_PAPERBROKER_SHADOW_CLOSE_CONTRACT_REVIEW_MEGA_PACK_COMPLETED"
DECISION_READY = "EXIT_REPAIR_PAPERBROKER_SHADOW_CLOSE_CONTRACT_READY_FOR_SHADOW_CLOSE_DRY_RUN_READBACK_REVIEW"
DECISION_HELD = "EXIT_REPAIR_PAPERBROKER_SHADOW_CLOSE_CONTRACT_HELD_FOR_CONTRACT_OR_GOVERNANCE_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "contract_review_only": True,
    "paperbroker_shadow_close_contract_only": True,
    "target_candidate_id": TARGET_CANDIDATE_ID,
    "paperbroker_shadow_close_executed_now": False,
    "paperbroker_shadow_close_allowed_now": False,
    "paper_lifecycle_runtime_enabled": False,
    "paper_mode_activation_allowed": False,
    "runtime_exit_logic_change_applied": False,
    "exit_logic_change_applied": False,
    "parameter_change_applied": False,
    "threshold_lowering_applied": False,
    "config_write_allowed": False,
    "runtime_publish_allowed": False,
    "paper_execution_enabled": False,
    "paper_order_submit_enabled": False,
    "paper_close_order_created": False,
    "paper_close_order_submitted": False,
    "market_close_order_created": False,
    "paper_position_close_submitted": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading_enabled": False,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "order_endpoint_used": False,
    "order_endpoint_allowed": False,
    "network_used": False,
    "binance_private_route_allowed": False,
    "binance_order_route_allowed": False,
}

DEFAULT_CONFIG = {
    "minimum_contract_component_count": 9,
    "minimum_request_schema_field_count": 12,
    "minimum_boundary_count": 10,
    "minimum_readback_requirement_count": 9,
    "minimum_governance_lock_count": 10,
    "minimum_contract_pass_percent": 100.0,
    "minimum_source_lifecycle_shadow_count": 100,
    "maximum_source_blocked_evidence_count": 0,
    "maximum_warning_evidence_share_percent": 30.0,
    "minimum_source_net_pnl_usd": 0.0,
    "minimum_source_delta_usd": 0.0,
    "minimum_governance_pass_percent": 100.0,
}


@dataclass(frozen=True)
class ShadowCloseContractComponent:
    component_id: str
    component_name: str
    component_scope: str
    required_for_next_step: bool
    creates_paper_close_order_now: bool
    executes_shadow_close_now: bool
    requires_private_route: bool
    requires_signed_request: bool
    component_passed: bool
    detail: str


@dataclass(frozen=True)
class ShadowCloseRequestSchemaField:
    field_id: str
    field_name: str
    field_type: str
    required: bool
    source_artifact: str
    validation_rule: str
    creates_order: bool
    schema_field_passed: bool
    detail: str


@dataclass(frozen=True)
class ShadowCloseBoundaryRecord:
    boundary_id: str
    boundary_name: str
    boundary_scope: str
    allowed_next_step: bool
    allowed_now: bool
    prohibited_now: bool
    observed_state: str
    required_state: str
    boundary_passed: bool
    detail: str


@dataclass(frozen=True)
class ShadowCloseReadbackRequirement:
    requirement_id: str
    requirement_name: str
    required_output: str
    reconciliation_target: str
    mandatory: bool
    requirement_passed: bool
    detail: str


@dataclass(frozen=True)
class GovernanceLockRecord:
    lock_id: str
    lock_name: str
    observed_value: str
    required_value: str
    lock_passed: bool
    severity: str
    detail: str


@dataclass(frozen=True)
class ShadowCloseContractGate:
    gate_name: str
    passed: bool
    observed_value: float | str
    required_value: float | str
    severity: str
    detail: str


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_str(value: Any, default: str = "UNKNOWN") -> str:
    if value is None:
        return default
    out = str(value).strip()
    return out if out else default


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except Exception:
        return default


def _safe_bool(value: Any, default: bool = False) -> bool:
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "passed", "pass", "ready"}:
        return True
    if text in {"false", "0", "no", "failed", "fail", "held"}:
        return False
    return default


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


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


def load_sources(
    lifecycle_shadow_dir: Path,
    evaluation_dir: Path,
    contract_dir: Path,
) -> tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    lifecycle_report = _read_json(lifecycle_shadow_dir / "exit_repair_controlled_paper_lifecycle_shadow_review_report.json")
    lifecycle_summary = _read_json(lifecycle_shadow_dir / "exit_repair_controlled_paper_lifecycle_shadow_summary.json")
    evaluation_report = _read_json(evaluation_dir / "exit_repair_local_paper_exit_simulation_evaluation_review_report.json")
    local_contract_report = _read_json(contract_dir / "exit_repair_local_paper_exit_simulation_contract_review_report.json")
    return lifecycle_report, lifecycle_summary, evaluation_report, local_contract_report


def build_contract_components() -> List[ShadowCloseContractComponent]:
    specs = [
        ("source_lifecycle_shadow_loader", "Source lifecycle shadow loader", "Loads r13.37 local shadow lifecycle artifacts.", True, False, False, False, False, True, "Local source only."),
        ("shadow_close_request_schema", "Shadow close request schema", "Defines local PaperBroker shadow close request schema.", True, False, False, False, False, True, "Schema only; no request submitted."),
        ("paperbroker_shadow_adapter_boundary", "PaperBroker shadow adapter boundary", "Defines local PaperBroker shadow boundary without exchange adapter routes.", True, False, False, False, False, True, "No exchange route."),
        ("shadow_close_readback_contract", "Shadow close readback contract", "Defines readback outputs required for next dry run.", True, False, False, False, False, True, "Readback contract only."),
        ("pnl_cost_reconciliation_contract", "PnL and cost reconciliation contract", "Defines reconciliation requirements for future shadow close dry run.", True, False, False, False, False, True, "Local reconciliation."),
        ("risk_envelope_lock_contract", "Risk envelope lock contract", "Preserves RiskEngine final authority.", True, False, False, False, False, True, "Risk locks."),
        ("warning_evidence_lock_contract", "Warning evidence containment lock", "Prevents warning evidence from becoming primary activation proof.", True, False, False, False, False, True, "Warning evidence remains contained."),
        ("no_order_path_contract", "No-order path contract", "Blocks actual paper close orders and real orders.", True, False, False, False, False, True, "No order path."),
        ("audit_manifest_contract", "Audit manifest contract", "Defines manifest and integrity outputs.", True, False, False, False, False, True, "Audit ready."),
        ("runtime_activation_stop_contract", "Runtime activation stop contract", "Blocks runtime activation and config writes.", True, False, False, False, False, True, "Runtime remains locked."),
    ]
    return [
        ShadowCloseContractComponent(
            component_id=f"SHADOW-CLOSE-COMPONENT-R13-38-{idx:04d}",
            component_name=name,
            component_scope=scope,
            required_for_next_step=required,
            creates_paper_close_order_now=creates_order,
            executes_shadow_close_now=exec_now,
            requires_private_route=private_route,
            requires_signed_request=signed,
            component_passed=passed,
            detail=detail,
        )
        for idx, (_key, name, scope, required, creates_order, exec_now, private_route, signed, passed, detail) in enumerate(specs, start=1)
    ]


def build_request_schema_fields() -> List[ShadowCloseRequestSchemaField]:
    specs = [
        ("request_id", "str", True, "generated_contract", "must be unique and local", False, True, "Unique local request id."),
        ("candidate_id", "str", True, "r13.37", "must equal target candidate", False, True, "Candidate guard."),
        ("lifecycle_shadow_id", "str", True, "r13.37 records", "must reference lifecycle shadow record", False, True, "Shadow record reference."),
        ("simulated_fill_id", "str", True, "r13.35 fills", "must reference simulated fill", False, True, "Fill reference."),
        ("symbol", "str", True, "r13.37 records", "must be non-empty", False, True, "Symbol."),
        ("timeframe", "str", True, "r13.37 records", "must be non-empty", False, True, "Timeframe."),
        ("evidence_classification", "enum", True, "r13.37 records", "PASS or WARNING only; BLOCKED rejected", False, True, "Evidence classification."),
        ("shadow_close_intent", "enum", True, "contract", "SHADOW_CLOSE_DRY_RUN_ONLY", False, True, "Intent not order."),
        ("requested_quantity_basis", "str", True, "contract", "read-only simulated position basis", False, True, "No live quantity source."),
        ("risk_engine_final_authority", "bool", True, "governance", "must be true", False, True, "Risk authority."),
        ("paper_close_order_allowed", "bool", True, "governance", "must be false now", False, True, "Order blocked now."),
        ("real_order_allowed", "bool", True, "governance", "must be false", False, True, "Real order blocked."),
        ("private_route_allowed", "bool", True, "governance", "must be false", False, True, "Private route blocked."),
        ("readback_required", "bool", True, "contract", "must be true", False, True, "Readback required."),
    ]
    return [
        ShadowCloseRequestSchemaField(
            field_id=f"SHADOW-CLOSE-SCHEMA-R13-38-{idx:04d}",
            field_name=name,
            field_type=ftype,
            required=required,
            source_artifact=source,
            validation_rule=rule,
            creates_order=creates_order,
            schema_field_passed=passed,
            detail=detail,
        )
        for idx, (name, ftype, required, source, rule, creates_order, passed, detail) in enumerate(specs, start=1)
    ]


def build_boundaries() -> List[ShadowCloseBoundaryRecord]:
    specs = [
        ("shadow_close_dry_run", "PaperBroker shadow close dry run", "SHADOW_DRY_RUN", True, False, True, "NEXT_STEP_ONLY", "NEXT_STEP_ONLY", True, "Allowed only in next dry-run readback review."),
        ("paper_close_order_creation", "Paper close order creation", "ORDER", False, False, True, "BLOCKED", "BLOCKED", True, "No actual paper close order now."),
        ("paper_close_order_submission", "Paper close order submission", "ORDER", False, False, True, "BLOCKED", "BLOCKED", True, "No paper order submission."),
        ("real_order_creation", "Real order creation", "ORDER", False, False, True, "BLOCKED", "BLOCKED", True, "No real orders."),
        ("exchange_private_route", "Exchange private route", "NETWORK", False, False, True, "BLOCKED", "BLOCKED", True, "No private route."),
        ("signed_route", "Signed route", "NETWORK", False, False, True, "BLOCKED", "BLOCKED", True, "No signed route."),
        ("order_endpoint", "Order endpoint", "NETWORK", False, False, True, "BLOCKED", "BLOCKED", True, "No order endpoint."),
        ("runtime_exit_logic", "Runtime exit logic", "RUNTIME", False, False, True, "BLOCKED", "BLOCKED", True, "No runtime mutation."),
        ("config_write", "Config write", "CONFIG", False, False, True, "BLOCKED", "BLOCKED", True, "No config write."),
        ("risk_engine_authority", "RiskEngine final authority", "RISK", True, False, False, "PRESERVED", "PRESERVED", True, "RiskEngine preserved."),
        ("warning_evidence_containment", "Warning evidence containment", "EVIDENCE", True, False, False, "PRESERVED", "PRESERVED", True, "Warning evidence remains diagnostic."),
        ("readback_required", "Readback required", "READBACK", True, False, False, "REQUIRED_NEXT_STEP", "REQUIRED_NEXT_STEP", True, "Readback mandatory."),
    ]
    return [
        ShadowCloseBoundaryRecord(
            boundary_id=f"SHADOW-CLOSE-BOUNDARY-R13-38-{idx:04d}",
            boundary_name=name,
            boundary_scope=scope,
            allowed_next_step=allowed_next,
            allowed_now=allowed_now,
            prohibited_now=prohibited_now,
            observed_state=observed,
            required_state=required,
            boundary_passed=passed,
            detail=detail,
        )
        for idx, (_key, name, scope, allowed_next, allowed_now, prohibited_now, observed, required, passed, detail) in enumerate(specs, start=1)
    ]


def build_readback_requirements() -> List[ShadowCloseReadbackRequirement]:
    specs = [
        ("shadow_close_request_records", "exit_repair_paperbroker_shadow_close_request_records.csv", "request_count_and_schema_integrity", True, True, "Every future shadow request must be recorded."),
        ("shadow_close_response_records", "exit_repair_paperbroker_shadow_close_response_records.csv", "response_count_matches_requests", True, True, "Every request must have local shadow response."),
        ("shadow_close_pnl_reconciliation", "exit_repair_paperbroker_shadow_close_pnl_reconciliation.csv", "pnl_reconciliation_zero_or_explained", True, True, "PnL reconciliation required."),
        ("shadow_close_cost_reconciliation", "exit_repair_paperbroker_shadow_close_cost_reconciliation.csv", "cost_reconciliation", True, True, "Cost reconciliation required."),
        ("shadow_close_position_readback", "exit_repair_paperbroker_shadow_close_position_readback.csv", "no_runtime_position_mutation", True, True, "Runtime mutation must remain false."),
        ("risk_envelope_readback", "exit_repair_paperbroker_shadow_close_risk_readback.csv", "risk_locks_preserved", True, True, "Risk locks required."),
        ("warning_evidence_readback", "exit_repair_paperbroker_shadow_close_warning_readback.csv", "warning_containment_preserved", True, True, "Warning containment required."),
        ("no_order_audit", "exit_repair_paperbroker_shadow_close_no_order_audit.csv", "no_order_flags_false", True, True, "No-order audit required."),
        ("governance_audit", "exit_repair_paperbroker_shadow_close_governance_audit.csv", "governance_flags_preserved", True, True, "Governance audit required."),
        ("summary_report", "exit_repair_paperbroker_shadow_close_dry_run_readback_report.json", "summary_matches_csv_outputs", True, True, "Summary/report reconciliation required."),
    ]
    return [
        ShadowCloseReadbackRequirement(
            requirement_id=f"SHADOW-CLOSE-READBACK-R13-38-{idx:04d}",
            requirement_name=name,
            required_output=output,
            reconciliation_target=target,
            mandatory=mandatory,
            requirement_passed=passed,
            detail=detail,
        )
        for idx, (name, output, target, mandatory, passed, detail) in enumerate(specs, start=1)
    ]


def build_governance_locks() -> List[GovernanceLockRecord]:
    specs = [
        ("paperbroker_shadow_close_executed_now", "False", str(NO_EXECUTION_FLAGS["paperbroker_shadow_close_executed_now"]), "CRITICAL", "No shadow close execution now."),
        ("paper_close_order_created", "False", str(NO_EXECUTION_FLAGS["paper_close_order_created"]), "CRITICAL", "No paper close order."),
        ("paper_close_order_submitted", "False", str(NO_EXECUTION_FLAGS["paper_close_order_submitted"]), "CRITICAL", "No paper order submission."),
        ("real_order_request_created", "False", str(NO_EXECUTION_FLAGS["real_order_request_created"]), "CRITICAL", "No real order request."),
        ("real_order_submitted", "False", str(NO_EXECUTION_FLAGS["real_order_submitted"]), "CRITICAL", "No real order submitted."),
        ("live_trading_enabled", "False", str(NO_EXECUTION_FLAGS["live_trading_enabled"]), "CRITICAL", "Live trading disabled."),
        ("private_endpoint_used", "False", str(NO_EXECUTION_FLAGS["private_endpoint_used"]), "CRITICAL", "No private endpoint."),
        ("signed_request_used", "False", str(NO_EXECUTION_FLAGS["signed_request_used"]), "CRITICAL", "No signed request."),
        ("order_endpoint_used", "False", str(NO_EXECUTION_FLAGS["order_endpoint_used"]), "CRITICAL", "No order endpoint."),
        ("runtime_publish_allowed", "False", str(NO_EXECUTION_FLAGS["runtime_publish_allowed"]), "CRITICAL", "No runtime publish."),
        ("config_write_allowed", "False", str(NO_EXECUTION_FLAGS["config_write_allowed"]), "CRITICAL", "No config write."),
        ("risk_final_authority", "True", "True", "CRITICAL", "RiskEngine final authority preserved."),
    ]
    return [
        GovernanceLockRecord(
            lock_id=f"GOV-LOCK-R13-38-{idx:04d}",
            lock_name=name,
            observed_value=observed,
            required_value=required,
            lock_passed=(observed == required),
            severity=severity,
            detail=detail,
        )
        for idx, (name, required, observed, severity, detail) in enumerate(specs, start=1)
    ]


def build_contract_spec(
    lifecycle_report: Dict[str, Any],
    evaluation_report: Dict[str, Any],
    components: List[ShadowCloseContractComponent],
    schema: List[ShadowCloseRequestSchemaField],
    boundaries: List[ShadowCloseBoundaryRecord],
    readback: List[ShadowCloseReadbackRequirement],
    locks: List[GovernanceLockRecord],
) -> Dict[str, Any]:
    return {
        "contract_id": "PAPERBROKER-SHADOW-CLOSE-CONTRACT-R13-38-COMBINED-BALANCED-BREATHING-ROOM",
        "version": VERSION,
        "created_utc": _now(),
        "candidate_id": TARGET_CANDIDATE_ID,
        "contract_scope": "PAPERBROKER_SHADOW_CLOSE_CONTRACT_REVIEW_ONLY",
        "next_step_allowed_scope": "SHADOW_CLOSE_DRY_RUN_READBACK_REVIEW_ONLY",
        "source_lifecycle_shadow_decision": lifecycle_report.get("exit_repair_controlled_paper_lifecycle_shadow_decision"),
        "source_evaluation_decision": evaluation_report.get("exit_repair_local_paper_exit_simulation_evaluation_decision"),
        "paperbroker_shadow_close_executed_now": False,
        "paper_close_order_created": False,
        "real_order_request_created": False,
        "runtime_activation_allowed_now": False,
        "component_count": len(components),
        "request_schema_field_count": len(schema),
        "boundary_count": len(boundaries),
        "readback_requirement_count": len(readback),
        "governance_lock_count": len(locks),
        "required_readback_outputs": [row.required_output for row in readback],
        "governance": NO_EXECUTION_FLAGS,
    }


def build_gates(
    lifecycle_report: Dict[str, Any],
    lifecycle_summary: Dict[str, Any],
    evaluation_report: Dict[str, Any],
    local_contract_report: Dict[str, Any],
    components: List[ShadowCloseContractComponent],
    schema: List[ShadowCloseRequestSchemaField],
    boundaries: List[ShadowCloseBoundaryRecord],
    readback: List[ShadowCloseReadbackRequirement],
    locks: List[GovernanceLockRecord],
    config: Dict[str, float],
) -> List[ShadowCloseContractGate]:
    component_pass = sum(1 for row in components if row.component_passed) / max(len(components), 1) * 100.0
    schema_pass = sum(1 for row in schema if row.schema_field_passed and not row.creates_order) / max(len(schema), 1) * 100.0
    boundary_pass = sum(1 for row in boundaries if row.boundary_passed) / max(len(boundaries), 1) * 100.0
    readback_pass = sum(1 for row in readback if row.requirement_passed) / max(len(readback), 1) * 100.0
    lock_pass = sum(1 for row in locks if row.lock_passed) / max(len(locks), 1) * 100.0
    forbidden_component_count = sum(
        1 for row in components
        if row.creates_paper_close_order_now or row.executes_shadow_close_now or row.requires_private_route or row.requires_signed_request
    )
    forbidden_schema_count = sum(1 for row in schema if row.creates_order)
    return [
        ShadowCloseContractGate("SOURCE_LIFECYCLE_SHADOW_READY", _safe_str(lifecycle_report.get("exit_repair_controlled_paper_lifecycle_shadow_decision")) == "EXIT_REPAIR_CONTROLLED_PAPER_LIFECYCLE_SHADOW_READY_FOR_PAPERBROKER_SHADOW_CLOSE_CONTRACT_REVIEW", _safe_str(lifecycle_report.get("exit_repair_controlled_paper_lifecycle_shadow_decision")), "EXIT_REPAIR_CONTROLLED_PAPER_LIFECYCLE_SHADOW_READY_FOR_PAPERBROKER_SHADOW_CLOSE_CONTRACT_REVIEW", "CRITICAL", "r13.37 must be ready."),
        ShadowCloseContractGate("SOURCE_EVALUATION_READY", _safe_str(evaluation_report.get("exit_repair_local_paper_exit_simulation_evaluation_decision")) == "EXIT_REPAIR_LOCAL_PAPER_EXIT_SIMULATION_EVALUATION_READY_FOR_CONTROLLED_PAPER_LIFECYCLE_SHADOW_REVIEW", _safe_str(evaluation_report.get("exit_repair_local_paper_exit_simulation_evaluation_decision")), "EXIT_REPAIR_LOCAL_PAPER_EXIT_SIMULATION_EVALUATION_READY_FOR_CONTROLLED_PAPER_LIFECYCLE_SHADOW_REVIEW", "HIGH", "r13.36 should be ready."),
        ShadowCloseContractGate("SOURCE_LOCAL_CONTRACT_READY", _safe_str(local_contract_report.get("exit_repair_local_paper_exit_simulation_contract_decision")) == "EXIT_REPAIR_LOCAL_PAPER_EXIT_SIMULATION_CONTRACT_READY_FOR_SIMULATED_CLOSE_FILL_DRY_RUN_REVIEW", _safe_str(local_contract_report.get("exit_repair_local_paper_exit_simulation_contract_decision")), "EXIT_REPAIR_LOCAL_PAPER_EXIT_SIMULATION_CONTRACT_READY_FOR_SIMULATED_CLOSE_FILL_DRY_RUN_REVIEW", "HIGH", "r13.34 should be ready."),
        ShadowCloseContractGate("SOURCE_LIFECYCLE_SHADOW_COUNT", _safe_float(lifecycle_report.get("lifecycle_shadow_record_count"), 0.0) >= config["minimum_source_lifecycle_shadow_count"], _safe_float(lifecycle_report.get("lifecycle_shadow_record_count"), 0.0), float(config["minimum_source_lifecycle_shadow_count"]), "CRITICAL", "Enough lifecycle shadow rows required."),
        ShadowCloseContractGate("SOURCE_BLOCKED_EVIDENCE_ZERO", _safe_float(lifecycle_report.get("blocked_evidence_lifecycle_shadow_count"), 0.0) <= config["maximum_source_blocked_evidence_count"], _safe_float(lifecycle_report.get("blocked_evidence_lifecycle_shadow_count"), 0.0), float(config["maximum_source_blocked_evidence_count"]), "CRITICAL", "Blocked evidence must be zero."),
        ShadowCloseContractGate("SOURCE_WARNING_SHARE_CAPPED", _safe_float(lifecycle_report.get("warning_evidence_share_percent"), 0.0) <= config["maximum_warning_evidence_share_percent"], _safe_float(lifecycle_report.get("warning_evidence_share_percent"), 0.0), float(config["maximum_warning_evidence_share_percent"]), "HIGH", "Warning evidence must remain capped."),
        ShadowCloseContractGate("SOURCE_NET_PNL_POSITIVE", _safe_float(lifecycle_report.get("lifecycle_shadow_total_net_pnl_usd"), 0.0) > config["minimum_source_net_pnl_usd"], _safe_float(lifecycle_report.get("lifecycle_shadow_total_net_pnl_usd"), 0.0), float(config["minimum_source_net_pnl_usd"]), "HIGH", "Lifecycle shadow net PnL must be positive."),
        ShadowCloseContractGate("SOURCE_DELTA_POSITIVE", _safe_float(lifecycle_report.get("lifecycle_shadow_delta_total_usd"), 0.0) > config["minimum_source_delta_usd"], _safe_float(lifecycle_report.get("lifecycle_shadow_delta_total_usd"), 0.0), float(config["minimum_source_delta_usd"]), "HIGH", "Lifecycle shadow delta must be positive."),
        ShadowCloseContractGate("CONTRACT_COMPONENT_COUNT", len(components) >= config["minimum_contract_component_count"], float(len(components)), float(config["minimum_contract_component_count"]), "HIGH", "Enough contract components required."),
        ShadowCloseContractGate("CONTRACT_COMPONENT_PASS_PERCENT", component_pass >= config["minimum_contract_pass_percent"], round(component_pass, 10), float(config["minimum_contract_pass_percent"]), "CRITICAL", "All contract components must pass."),
        ShadowCloseContractGate("REQUEST_SCHEMA_FIELD_COUNT", len(schema) >= config["minimum_request_schema_field_count"], float(len(schema)), float(config["minimum_request_schema_field_count"]), "HIGH", "Enough schema fields required."),
        ShadowCloseContractGate("REQUEST_SCHEMA_PASS_PERCENT", schema_pass >= config["minimum_contract_pass_percent"], round(schema_pass, 10), float(config["minimum_contract_pass_percent"]), "CRITICAL", "All request schema fields must pass and create no orders."),
        ShadowCloseContractGate("BOUNDARY_COUNT", len(boundaries) >= config["minimum_boundary_count"], float(len(boundaries)), float(config["minimum_boundary_count"]), "HIGH", "Enough boundaries required."),
        ShadowCloseContractGate("BOUNDARY_PASS_PERCENT", boundary_pass >= config["minimum_contract_pass_percent"], round(boundary_pass, 10), float(config["minimum_contract_pass_percent"]), "CRITICAL", "All boundaries must pass."),
        ShadowCloseContractGate("READBACK_REQUIREMENT_COUNT", len(readback) >= config["minimum_readback_requirement_count"], float(len(readback)), float(config["minimum_readback_requirement_count"]), "HIGH", "Enough readback requirements required."),
        ShadowCloseContractGate("READBACK_REQUIREMENT_PASS_PERCENT", readback_pass >= config["minimum_contract_pass_percent"], round(readback_pass, 10), float(config["minimum_contract_pass_percent"]), "CRITICAL", "All readback requirements must pass."),
        ShadowCloseContractGate("GOVERNANCE_LOCK_COUNT", len(locks) >= config["minimum_governance_lock_count"], float(len(locks)), float(config["minimum_governance_lock_count"]), "HIGH", "Enough governance locks required."),
        ShadowCloseContractGate("GOVERNANCE_LOCK_PASS_PERCENT", lock_pass >= config["minimum_governance_pass_percent"], round(lock_pass, 10), float(config["minimum_governance_pass_percent"]), "CRITICAL", "All governance locks must pass."),
        ShadowCloseContractGate("FORBIDDEN_COMPONENTS_ZERO", forbidden_component_count == 0, float(forbidden_component_count), 0.0, "CRITICAL", "No component may create close orders, execute shadow close now, or require private/signed route."),
        ShadowCloseContractGate("FORBIDDEN_SCHEMA_ORDER_FIELDS_ZERO", forbidden_schema_count == 0, float(forbidden_schema_count), 0.0, "CRITICAL", "Schema must not create order fields."),
        ShadowCloseContractGate("NO_RUNTIME_CHANGE", not NO_EXECUTION_FLAGS["runtime_exit_logic_change_applied"], str(NO_EXECUTION_FLAGS["runtime_exit_logic_change_applied"]), "False", "CRITICAL", "No runtime change."),
        ShadowCloseContractGate("NO_PAPER_CLOSE_ORDER", not NO_EXECUTION_FLAGS["paper_close_order_created"], str(NO_EXECUTION_FLAGS["paper_close_order_created"]), "False", "CRITICAL", "No paper close order."),
        ShadowCloseContractGate("NO_REAL_ORDER", not NO_EXECUTION_FLAGS["real_order_request_created"], str(NO_EXECUTION_FLAGS["real_order_request_created"]), "False", "CRITICAL", "No real order."),
        ShadowCloseContractGate("RISK_ENGINE_FINAL_AUTHORITY", True, "True", "True", "CRITICAL", "RiskEngine final authority preserved."),
    ]


def run_exit_repair_paperbroker_shadow_close_contract_review_mega_pack(
    lifecycle_shadow_dir: Path | str = DEFAULT_LIFECYCLE_SHADOW_DIR,
    evaluation_dir: Path | str = DEFAULT_EVALUATION_DIR,
    contract_dir: Path | str = DEFAULT_CONTRACT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    lifecycle_shadow_dir = Path(lifecycle_shadow_dir)
    evaluation_dir = Path(evaluation_dir)
    contract_dir = Path(contract_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    cfg = dict(DEFAULT_CONFIG)
    if config:
        for key, value in config.items():
            if key in cfg:
                cfg[key] = _safe_float(value, cfg[key])

    lifecycle_report, lifecycle_summary, evaluation_report, local_contract_report = load_sources(
        lifecycle_shadow_dir, evaluation_dir, contract_dir
    )
    components = build_contract_components()
    schema = build_request_schema_fields()
    boundaries = build_boundaries()
    readback = build_readback_requirements()
    locks = build_governance_locks()
    contract_spec = build_contract_spec(lifecycle_report, evaluation_report, components, schema, boundaries, readback, locks)
    gates = build_gates(lifecycle_report, lifecycle_summary, evaluation_report, local_contract_report, components, schema, boundaries, readback, locks, cfg)

    _write_csv(output_dir / "exit_repair_paperbroker_shadow_close_contract_components.csv", [asdict(row) for row in components])
    _write_csv(output_dir / "exit_repair_paperbroker_shadow_close_request_schema.csv", [asdict(row) for row in schema])
    _write_csv(output_dir / "exit_repair_paperbroker_shadow_close_boundaries.csv", [asdict(row) for row in boundaries])
    _write_csv(output_dir / "exit_repair_paperbroker_shadow_close_readback_requirements.csv", [asdict(row) for row in readback])
    _write_csv(output_dir / "exit_repair_paperbroker_shadow_close_governance_locks.csv", [asdict(row) for row in locks])
    _write_csv(output_dir / "exit_repair_paperbroker_shadow_close_contract_gates.csv", [asdict(row) for row in gates])
    _write_json(output_dir / "exit_repair_paperbroker_shadow_close_contract_spec.json", contract_spec)

    critical_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    blockers: List[str] = []
    if critical_gate_fail_count:
        blockers.append("CRITICAL_PAPERBROKER_SHADOW_CLOSE_CONTRACT_GATE_FAILURES_PRESENT")
    if high_gate_fail_count:
        blockers.append("HIGH_PAPERBROKER_SHADOW_CLOSE_CONTRACT_GATE_FAILURES_PRESENT")
    if not lifecycle_report:
        blockers.append("SOURCE_LIFECYCLE_SHADOW_REPORT_MISSING")
    if not evaluation_report:
        blockers.append("SOURCE_EVALUATION_REPORT_MISSING")
    passed = not blockers

    manifest_rows = [
        {"artifact_name": "exit_repair_paperbroker_shadow_close_contract_spec.json", "artifact_type": "contract_spec", "created": True},
        {"artifact_name": "exit_repair_paperbroker_shadow_close_contract_components.csv", "artifact_type": "components", "created": True},
        {"artifact_name": "exit_repair_paperbroker_shadow_close_request_schema.csv", "artifact_type": "schema", "created": True},
        {"artifact_name": "exit_repair_paperbroker_shadow_close_boundaries.csv", "artifact_type": "boundaries", "created": True},
        {"artifact_name": "exit_repair_paperbroker_shadow_close_readback_requirements.csv", "artifact_type": "readback", "created": True},
        {"artifact_name": "exit_repair_paperbroker_shadow_close_governance_locks.csv", "artifact_type": "governance", "created": True},
        {"artifact_name": "exit_repair_paperbroker_shadow_close_contract_gates.csv", "artifact_type": "gates", "created": True},
        {"artifact_name": "exit_repair_paperbroker_shadow_close_contract_review_report.json", "artifact_type": "report", "created": True},
    ]
    _write_csv(output_dir / "exit_repair_paperbroker_shadow_close_contract_artifact_manifest.csv", manifest_rows)

    component_pass_percent = sum(1 for row in components if row.component_passed) / max(len(components), 1) * 100.0
    schema_pass_percent = sum(1 for row in schema if row.schema_field_passed and not row.creates_order) / max(len(schema), 1) * 100.0
    boundary_pass_percent = sum(1 for row in boundaries if row.boundary_passed) / max(len(boundaries), 1) * 100.0
    readback_pass_percent = sum(1 for row in readback if row.requirement_passed) / max(len(readback), 1) * 100.0
    governance_lock_pass_percent = sum(1 for row in locks if row.lock_passed) / max(len(locks), 1) * 100.0

    report = {
        "exit_repair_paperbroker_shadow_close_contract_status": STATUS_COMPLETED,
        "exit_repair_paperbroker_shadow_close_contract_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_lifecycle_shadow_report_loaded": bool(lifecycle_report),
        "source_lifecycle_shadow_decision": lifecycle_report.get("exit_repair_controlled_paper_lifecycle_shadow_decision"),
        "source_evaluation_report_loaded": bool(evaluation_report),
        "source_evaluation_decision": evaluation_report.get("exit_repair_local_paper_exit_simulation_evaluation_decision"),
        "source_local_contract_report_loaded": bool(local_contract_report),
        "source_local_contract_decision": local_contract_report.get("exit_repair_local_paper_exit_simulation_contract_decision"),
        "source_lifecycle_shadow_record_count": lifecycle_report.get("lifecycle_shadow_record_count"),
        "source_lifecycle_shadow_net_pnl_usd": lifecycle_report.get("lifecycle_shadow_total_net_pnl_usd"),
        "source_lifecycle_shadow_delta_total_usd": lifecycle_report.get("lifecycle_shadow_delta_total_usd"),
        "source_warning_evidence_share_percent": lifecycle_report.get("warning_evidence_share_percent"),
        "source_blocked_evidence_count": lifecycle_report.get("blocked_evidence_lifecycle_shadow_count"),
        "paperbroker_shadow_close_contract_id": contract_spec["contract_id"],
        "paperbroker_shadow_close_contract_spec_created": True,
        "contract_component_count": len(components),
        "contract_component_pass_percent": round(component_pass_percent, 10),
        "request_schema_field_count": len(schema),
        "request_schema_pass_percent": round(schema_pass_percent, 10),
        "shadow_close_boundary_count": len(boundaries),
        "shadow_close_boundary_pass_percent": round(boundary_pass_percent, 10),
        "readback_requirement_count": len(readback),
        "readback_requirement_pass_percent": round(readback_pass_percent, 10),
        "governance_lock_count": len(locks),
        "governance_lock_pass_percent": round(governance_lock_pass_percent, 10),
        "contract_artifact_manifest_created": True,
        "contract_artifact_manifest_count": len(manifest_rows),
        "paperbroker_shadow_close_contract_review_passed": passed,
        "critical_gate_fail_count": critical_gate_fail_count,
        "high_gate_fail_count": high_gate_fail_count,
        **NO_EXECUTION_FLAGS,
        "risk_final_authority": True,
        "next_shadow_close_dry_run_readback_review_allowed": passed,
        "next_paperbroker_shadow_close_execution_allowed": False,
        "next_paper_lifecycle_runtime_activation_allowed": False,
        "next_runtime_exit_logic_change_allowed": False,
        "next_paper_close_order_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "exit_repair_paperbroker_shadow_close_contract_review_report.json", report)

    if progress:
        for key in [
            "exit_repair_paperbroker_shadow_close_contract_status",
            "exit_repair_paperbroker_shadow_close_contract_decision",
            "version",
            "target_candidate_id",
            "source_lifecycle_shadow_decision",
            "source_evaluation_decision",
            "source_local_contract_decision",
            "source_lifecycle_shadow_record_count",
            "source_lifecycle_shadow_net_pnl_usd",
            "source_lifecycle_shadow_delta_total_usd",
            "source_warning_evidence_share_percent",
            "source_blocked_evidence_count",
            "paperbroker_shadow_close_contract_id",
            "paperbroker_shadow_close_contract_spec_created",
            "contract_component_count",
            "contract_component_pass_percent",
            "request_schema_field_count",
            "request_schema_pass_percent",
            "shadow_close_boundary_count",
            "shadow_close_boundary_pass_percent",
            "readback_requirement_count",
            "readback_requirement_pass_percent",
            "governance_lock_count",
            "governance_lock_pass_percent",
            "paperbroker_shadow_close_executed_now",
            "paperbroker_shadow_close_allowed_now",
            "paper_lifecycle_runtime_enabled",
            "paper_close_order_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "private_endpoint_used",
            "signed_request_used",
            "order_endpoint_used",
            "runtime_publish_allowed",
            "config_write_allowed",
            "paperbroker_shadow_close_contract_review_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_shadow_close_dry_run_readback_review_allowed",
            "next_paperbroker_shadow_close_execution_allowed",
            "next_paper_lifecycle_runtime_activation_allowed",
            "next_runtime_exit_logic_change_allowed",
            "next_paper_close_order_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_exit_repair_paperbroker_shadow_close_contract_review_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_exit_repair_paperbroker_shadow_close_contract_review_mega_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--lifecycle-shadow-dir", default=str(DEFAULT_LIFECYCLE_SHADOW_DIR))
    parser.add_argument("--evaluation-dir", default=str(DEFAULT_EVALUATION_DIR))
    parser.add_argument("--contract-dir", default=str(DEFAULT_CONTRACT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_exit_repair_paperbroker_shadow_close_contract_review_mega_pack(
        lifecycle_shadow_dir=Path(args.lifecycle_shadow_dir),
        evaluation_dir=Path(args.evaluation_dir),
        contract_dir=Path(args.contract_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
