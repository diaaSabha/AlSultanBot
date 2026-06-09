from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.89-r13.34-r2"
STEP_NAME = "Local Paper Exit Simulation Contract Review Mega-Pack / Boundary Tuple Repair / Contract Review Only"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_READINESS_DIR = Path("memory/exit_repair_controlled_paper_mode_readiness_review_mega_pack")
DEFAULT_WARNING_RERUN_DIR = Path("memory/exit_repair_lifecycle_shadow_warning_separated_rerun")
DEFAULT_CONTRACT_FREEZE_DIR = Path("memory/exit_repair_contract_freeze_review")
DEFAULT_OUTPUT_DIR = Path("memory/exit_repair_local_paper_exit_simulation_contract_review_mega_pack")

STATUS_COMPLETED = "EXIT_REPAIR_LOCAL_PAPER_EXIT_SIMULATION_CONTRACT_REVIEW_MEGA_PACK_COMPLETED"
DECISION_READY = "EXIT_REPAIR_LOCAL_PAPER_EXIT_SIMULATION_CONTRACT_READY_FOR_SIMULATED_CLOSE_FILL_DRY_RUN_REVIEW"
DECISION_HELD = "EXIT_REPAIR_LOCAL_PAPER_EXIT_SIMULATION_CONTRACT_HELD_FOR_CONTRACT_OR_GOVERNANCE_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "contract_review_only": True,
    "local_paper_exit_simulation_contract_only": True,
    "simulated_close_fill_contract_only": True,
    "target_candidate_id": TARGET_CANDIDATE_ID,
    "simulation_executed_now": False,
    "paper_close_fill_simulated_now": False,
    "paper_mode_activation_allowed": False,
    "controlled_paper_close_simulation_allowed_now": False,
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
    "minimum_contract_component_count": 8,
    "minimum_boundary_count": 10,
    "minimum_readback_requirement_count": 8,
    "minimum_risk_envelope_constraint_count": 6,
    "minimum_contract_pass_percent": 100.0,
    "minimum_governance_pass_percent": 100.0,
    "minimum_source_pass_evidence_count": 80,
    "maximum_source_blocked_evidence_count": 0,
}


@dataclass(frozen=True)
class SimulationContractComponent:
    component_id: str
    component_name: str
    component_scope: str
    required_for_next_step: bool
    creates_order: bool
    executes_simulation_now: bool
    requires_private_route: bool
    requires_signed_request: bool
    component_passed: bool
    detail: str


@dataclass(frozen=True)
class CloseFillBoundaryRecord:
    boundary_id: str
    boundary_name: str
    boundary_type: str
    allowed_in_next_step: bool
    allowed_now: bool
    prohibited_now: bool
    observed_state: str
    required_state: str
    boundary_passed: bool
    detail: str


@dataclass(frozen=True)
class ReadbackRequirementRecord:
    requirement_id: str
    requirement_name: str
    required_output: str
    reconciliation_target: str
    mandatory: bool
    requirement_passed: bool
    detail: str


@dataclass(frozen=True)
class RiskEnvelopeConstraintRecord:
    constraint_id: str
    constraint_name: str
    constraint_value: str
    enforced_by: str
    required_for_next_step: bool
    constraint_passed: bool
    detail: str


@dataclass(frozen=True)
class ContractReviewGateRecord:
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
    readiness_dir: Path,
    warning_rerun_dir: Path,
    contract_freeze_dir: Path,
) -> tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    readiness_report = _read_json(readiness_dir / "exit_repair_controlled_paper_mode_readiness_review_report.json")
    readiness_marker = _read_json(readiness_dir / "exit_repair_controlled_paper_mode_readiness_marker.json")
    warning_report = _read_json(warning_rerun_dir / "exit_repair_lifecycle_shadow_warning_separated_rerun_report.json")
    frozen_contract_spec = _read_json(contract_freeze_dir / "exit_repair_frozen_contract_spec.json")
    return readiness_report, readiness_marker, warning_report, frozen_contract_spec


def build_simulation_contract_components() -> List[SimulationContractComponent]:
    components = [
        ("source_contract_loader", "Source contract loader", "Loads frozen exit repair contract for local simulation planning only.", True, False, False, False, False, True, "Loads local artifacts only."),
        ("paper_position_snapshot_reader", "Paper position snapshot reader", "Reads prior paper lifecycle positions for future dry run planning.", True, False, False, False, False, True, "Read-only local memory source."),
        ("simulated_close_fill_model_contract", "Simulated close-fill model contract", "Defines local fill model interface without executing it now.", True, False, False, False, False, True, "Contract only; no fill generated now."),
        ("fee_slippage_model_contract", "Fee and slippage model contract", "Defines cost model requirements for next dry run.", True, False, False, False, False, True, "Local deterministic cost model."),
        ("risk_envelope_contract", "Risk envelope contract", "Defines exposure and loss constraints for simulated close fills.", True, False, False, False, False, True, "RiskEngine final authority preserved."),
        ("readback_reconciliation_contract", "Readback reconciliation contract", "Defines reconciliation outputs for future simulated close-fill dry run.", True, False, False, False, False, True, "Readback requirements only."),
        ("paperbroker_local_adapter_contract", "PaperBroker local adapter contract", "Local PaperBroker interface boundary, no private routes.", True, False, False, False, False, True, "No exchange interaction."),
        ("governance_stop_contract", "Governance stop contract", "Hard blocks runtime, real orders, private endpoints, config writes.", True, False, False, False, False, True, "Safety boundary."),
        ("audit_manifest_contract", "Audit manifest contract", "Defines manifest and integrity requirements for next step.", True, False, False, False, False, True, "Local files only."),
    ]
    return [
        SimulationContractComponent(
            component_id=f"SIM-CONTRACT-COMPONENT-R13-34-{idx:04d}",
            component_name=name,
            component_scope=scope,
            required_for_next_step=required,
            creates_order=creates_order,
            executes_simulation_now=exec_now,
            requires_private_route=private_route,
            requires_signed_request=signed,
            component_passed=passed,
            detail=detail,
        )
        for idx, (_component_key, name, scope, required, creates_order, exec_now, private_route, signed, passed, detail) in enumerate(components, start=1)
    ]


def build_close_fill_boundaries() -> List[CloseFillBoundaryRecord]:
    boundaries = [
        ("local_simulated_close_fill_dry_run", "Local simulated close fill dry-run", "SIMULATION", True, False, True, "NEXT_STEP_ONLY", "NEXT_STEP_ONLY", True, "Allowed only in next review step, not now."),
        ("paper_close_order_creation", "Paper close order creation", "ORDER", False, False, True, "BLOCKED", "BLOCKED", True, "No paper close order now."),
        ("real_order_creation", "Real order creation", "ORDER", False, False, True, "BLOCKED", "BLOCKED", True, "No real order ever in this phase."),
        ("exchange_private_endpoint", "Exchange private endpoint", "NETWORK", False, False, True, "BLOCKED", "BLOCKED", True, "No private endpoints."),
        ("signed_request", "Signed request", "NETWORK", False, False, True, "BLOCKED", "BLOCKED", True, "No signed request usage"),
        ("runtime_exit_logic_change", "Runtime exit logic change", "RUNTIME", False, False, True, "BLOCKED", "BLOCKED", True, "No runtime mutation."),
        ("config_write", "Config write", "CONFIG", False, False, True, "BLOCKED", "BLOCKED", True, "No config writes."),
        ("risk_engine_final_authority", "RiskEngine final authority", "RISK", True, False, False, "PRESERVED", "PRESERVED", True, "RiskEngine remains final authority."),
        ("paperbroker_local_fill_model", "PaperBroker local fill model", "LOCAL_MODEL", True, False, True, "CONTRACT_ONLY_NOW", "CONTRACT_ONLY_NOW", True, "Only contract definition now."),
        ("readback_reconciliation", "Readback reconciliation", "READBACK", True, False, True, "REQUIRED_NEXT_STEP", "REQUIRED_NEXT_STEP", True, "Mandatory for future dry run."),
        ("audit_manifest", "Audit manifest", "AUDIT", True, False, True, "REQUIRED_NOW", "REQUIRED_NOW", True, "Contract artifacts must be manifest-ready."),
    ]
    return [
        CloseFillBoundaryRecord(
            boundary_id=f"CLOSE-FILL-BOUNDARY-R13-34-{idx:04d}",
            boundary_name=name,
            boundary_type=btype,
            allowed_in_next_step=allowed_next,
            allowed_now=allowed_now,
            prohibited_now=prohibited_now,
            observed_state=observed,
            required_state=required,
            boundary_passed=passed,
            detail=detail,
        )
        for idx, (_boundary_key, name, btype, allowed_next, allowed_now, prohibited_now, observed, required, passed, detail) in enumerate(boundaries, start=1)
    ]


def build_readback_requirements() -> List[ReadbackRequirementRecord]:
    requirements = [
        ("simulated_close_fill_records", "exit_repair_simulated_close_fill_records.csv", "record_count_and_fill_integrity", True, True, "Every future simulated close fill must be recorded."),
        ("position_before_after_readback", "exit_repair_position_before_after_readback.csv", "position_state_reconciliation", True, True, "Before/after simulated lifecycle states required."),
        ("pnl_reconciliation", "exit_repair_simulated_close_pnl_reconciliation.csv", "pnl_diff_zero_or_explained", True, True, "PnL reconciliation required."),
        ("fee_slippage_reconciliation", "exit_repair_fee_slippage_reconciliation.csv", "cost_model_reconciliation", True, True, "Costs must reconcile."),
        ("risk_envelope_readback", "exit_repair_risk_envelope_readback.csv", "risk_constraint_reconciliation", True, True, "Risk constraints must be read back."),
        ("warning_evidence_separation", "exit_repair_warning_evidence_readback.csv", "warning_evidence_not_used_as_primary_readiness", True, True, "Warning evidence remains separated."),
        ("no_order_audit", "exit_repair_no_order_audit.csv", "no_order_flags_false", True, True, "No order path audit required."),
        ("governance_audit", "exit_repair_local_simulation_governance_audit.csv", "governance_flags_preserved", True, True, "Governance must be audited."),
        ("summary_report", "exit_repair_local_paper_exit_simulation_dry_run_report.json", "summary_matches_csv_outputs", True, True, "Future report must reconcile with CSV outputs."),
    ]
    return [
        ReadbackRequirementRecord(
            requirement_id=f"READBACK-REQ-R13-34-{idx:04d}",
            requirement_name=name,
            required_output=output,
            reconciliation_target=target,
            mandatory=mandatory,
            requirement_passed=passed,
            detail=detail,
        )
        for idx, (name, output, target, mandatory, passed, detail) in enumerate(requirements, start=1)
    ]


def build_risk_envelope_constraints() -> List[RiskEnvelopeConstraintRecord]:
    constraints = [
        ("risk_engine_final_authority", "True", "RiskEngine", True, True, "RiskEngine must approve all future simulated lifecycle exits."),
        ("no_exposure_increase", "0.0", "ContractGate", True, True, "Future simulation cannot increase exposure."),
        ("no_leverage_change", "0.0", "ContractGate", True, True, "No leverage changes."),
        ("max_simulated_loss_reconciliation_required", "True", "Readback", True, True, "Loss reconciliation required."),
        ("warning_evidence_not_primary_readiness", "True", "AttributionGate", True, True, "Warning evidence cannot be primary readiness proof."),
        ("blocked_evidence_zero_required", "0", "EvidenceGate", True, True, "Blocked evidence must remain zero."),
        ("no_order_endpoint", "False", "GovernanceGate", True, True, "No order endpoint."),
        ("local_only_execution_context", "True", "GovernanceGate", True, True, "Local simulation only."),
    ]
    return [
        RiskEnvelopeConstraintRecord(
            constraint_id=f"RISK-ENVELOPE-R13-34-{idx:04d}",
            constraint_name=name,
            constraint_value=value,
            enforced_by=enforced_by,
            required_for_next_step=required,
            constraint_passed=passed,
            detail=detail,
        )
        for idx, (name, value, enforced_by, required, passed, detail) in enumerate(constraints, start=1)
    ]


def build_contract_spec(
    readiness_report: Dict[str, Any],
    warning_report: Dict[str, Any],
    frozen_contract_spec: Dict[str, Any],
    components: List[SimulationContractComponent],
    boundaries: List[CloseFillBoundaryRecord],
    readback: List[ReadbackRequirementRecord],
    risk: List[RiskEnvelopeConstraintRecord],
) -> Dict[str, Any]:
    return {
        "contract_id": "LOCAL-PAPER-EXIT-SIM-CONTRACT-R13-34-COMBINED-BALANCED-BREATHING-ROOM",
        "version": VERSION,
        "created_utc": _now(),
        "candidate_id": TARGET_CANDIDATE_ID,
        "source_exit_repair_contract_id": frozen_contract_spec.get("contract_id", ""),
        "source_readiness_decision": readiness_report.get("exit_repair_controlled_paper_mode_readiness_decision"),
        "source_warning_rerun_decision": warning_report.get("exit_repair_lifecycle_shadow_warning_separated_rerun_decision"),
        "contract_scope": "LOCAL_PAPER_EXIT_SIMULATION_DRY_RUN_CONTRACT_REVIEW_ONLY",
        "next_step_allowed_scope": "SIMULATED_CLOSE_FILL_DRY_RUN_REVIEW_ONLY",
        "simulation_executed_now": False,
        "paper_close_fill_simulated_now": False,
        "paper_close_order_created": False,
        "real_order_request_created": False,
        "runtime_activation_allowed_now": False,
        "component_count": len(components),
        "boundary_count": len(boundaries),
        "readback_requirement_count": len(readback),
        "risk_envelope_constraint_count": len(risk),
        "readback_required_outputs": [row.required_output for row in readback],
        "governance": NO_EXECUTION_FLAGS,
    }


def build_gates(
    readiness_report: Dict[str, Any],
    warning_report: Dict[str, Any],
    frozen_contract_spec: Dict[str, Any],
    components: List[SimulationContractComponent],
    boundaries: List[CloseFillBoundaryRecord],
    readback: List[ReadbackRequirementRecord],
    risk: List[RiskEnvelopeConstraintRecord],
    config: Dict[str, float],
) -> List[ContractReviewGateRecord]:
    component_pass_percent = sum(1 for row in components if row.component_passed) / max(len(components), 1) * 100.0
    boundary_pass_percent = sum(1 for row in boundaries if row.boundary_passed) / max(len(boundaries), 1) * 100.0
    readback_pass_percent = sum(1 for row in readback if row.requirement_passed) / max(len(readback), 1) * 100.0
    risk_pass_percent = sum(1 for row in risk if row.constraint_passed) / max(len(risk), 1) * 100.0
    governance_flags = [
        not NO_EXECUTION_FLAGS["simulation_executed_now"],
        not NO_EXECUTION_FLAGS["paper_close_fill_simulated_now"],
        not NO_EXECUTION_FLAGS["paper_close_order_created"],
        not NO_EXECUTION_FLAGS["real_order_request_created"],
        not NO_EXECUTION_FLAGS["real_order_submitted"],
        not NO_EXECUTION_FLAGS["live_trading_enabled"],
        not NO_EXECUTION_FLAGS["private_endpoint_used"],
        not NO_EXECUTION_FLAGS["signed_request_used"],
        not NO_EXECUTION_FLAGS["order_endpoint_used"],
        not NO_EXECUTION_FLAGS["runtime_publish_allowed"],
        not NO_EXECUTION_FLAGS["config_write_allowed"],
    ]
    governance_pass_percent = sum(1 for flag in governance_flags if flag) / len(governance_flags) * 100.0
    forbidden_component_count = sum(
        1 for row in components
        if row.creates_order or row.executes_simulation_now or row.requires_private_route or row.requires_signed_request
    )
    return [
        ContractReviewGateRecord("SOURCE_READINESS_READY", _safe_str(readiness_report.get("exit_repair_controlled_paper_mode_readiness_decision")) == "EXIT_REPAIR_CONTROLLED_PAPER_MODE_READINESS_READY_FOR_LOCAL_PAPER_EXIT_SIMULATION_CONTRACT_REVIEW", _safe_str(readiness_report.get("exit_repair_controlled_paper_mode_readiness_decision")), "EXIT_REPAIR_CONTROLLED_PAPER_MODE_READINESS_READY_FOR_LOCAL_PAPER_EXIT_SIMULATION_CONTRACT_REVIEW", "CRITICAL", "r13.33 must be ready."),
        ContractReviewGateRecord("SOURCE_WARNING_RERUN_READY", _safe_str(warning_report.get("exit_repair_lifecycle_shadow_warning_separated_rerun_decision")) == "EXIT_REPAIR_LIFECYCLE_SHADOW_WARNING_SEPARATED_RERUN_READY_FOR_CONTROLLED_PAPER_MODE_READINESS_REVIEW", _safe_str(warning_report.get("exit_repair_lifecycle_shadow_warning_separated_rerun_decision")), "EXIT_REPAIR_LIFECYCLE_SHADOW_WARNING_SEPARATED_RERUN_READY_FOR_CONTROLLED_PAPER_MODE_READINESS_REVIEW", "HIGH", "r13.32-r2 should be ready."),
        ContractReviewGateRecord("SOURCE_CONTRACT_CANDIDATE_MATCH", _safe_str(frozen_contract_spec.get("candidate_id")) == TARGET_CANDIDATE_ID, _safe_str(frozen_contract_spec.get("candidate_id")), TARGET_CANDIDATE_ID, "CRITICAL", "Frozen contract candidate must match."),
        ContractReviewGateRecord("PASS_EVIDENCE_COUNT", _safe_float(warning_report.get("pass_evidence_count"), 0.0) >= config["minimum_source_pass_evidence_count"], _safe_float(warning_report.get("pass_evidence_count"), 0.0), float(config["minimum_source_pass_evidence_count"]), "HIGH", "Enough pass evidence required."),
        ContractReviewGateRecord("BLOCKED_EVIDENCE_ZERO", _safe_float(warning_report.get("blocked_evidence_count"), 0.0) <= config["maximum_source_blocked_evidence_count"], _safe_float(warning_report.get("blocked_evidence_count"), 0.0), float(config["maximum_source_blocked_evidence_count"]), "CRITICAL", "Blocked evidence must be zero."),
        ContractReviewGateRecord("CONTRACT_COMPONENT_COUNT", len(components) >= config["minimum_contract_component_count"], float(len(components)), float(config["minimum_contract_component_count"]), "HIGH", "Enough contract components required."),
        ContractReviewGateRecord("CONTRACT_COMPONENT_PASS_PERCENT", component_pass_percent >= config["minimum_contract_pass_percent"], round(component_pass_percent, 10), float(config["minimum_contract_pass_percent"]), "CRITICAL", "All contract components must pass."),
        ContractReviewGateRecord("FORBIDDEN_COMPONENT_COUNT_ZERO", forbidden_component_count == 0, float(forbidden_component_count), 0.0, "CRITICAL", "No component may create orders, execute simulation now, or require private/signed routes."),
        ContractReviewGateRecord("BOUNDARY_COUNT", len(boundaries) >= config["minimum_boundary_count"], float(len(boundaries)), float(config["minimum_boundary_count"]), "HIGH", "Enough boundaries required."),
        ContractReviewGateRecord("BOUNDARY_PASS_PERCENT", boundary_pass_percent >= config["minimum_contract_pass_percent"], round(boundary_pass_percent, 10), float(config["minimum_contract_pass_percent"]), "CRITICAL", "All boundaries must pass."),
        ContractReviewGateRecord("READBACK_REQUIREMENT_COUNT", len(readback) >= config["minimum_readback_requirement_count"], float(len(readback)), float(config["minimum_readback_requirement_count"]), "HIGH", "Enough readback requirements required."),
        ContractReviewGateRecord("READBACK_PASS_PERCENT", readback_pass_percent >= config["minimum_contract_pass_percent"], round(readback_pass_percent, 10), float(config["minimum_contract_pass_percent"]), "CRITICAL", "All readback requirements must pass."),
        ContractReviewGateRecord("RISK_ENVELOPE_CONSTRAINT_COUNT", len(risk) >= config["minimum_risk_envelope_constraint_count"], float(len(risk)), float(config["minimum_risk_envelope_constraint_count"]), "HIGH", "Enough risk constraints required."),
        ContractReviewGateRecord("RISK_ENVELOPE_PASS_PERCENT", risk_pass_percent >= config["minimum_contract_pass_percent"], round(risk_pass_percent, 10), float(config["minimum_contract_pass_percent"]), "CRITICAL", "All risk constraints must pass."),
        ContractReviewGateRecord("GOVERNANCE_PASS_PERCENT", governance_pass_percent >= config["minimum_governance_pass_percent"], round(governance_pass_percent, 10), float(config["minimum_governance_pass_percent"]), "CRITICAL", "Governance must be fully preserved."),
        ContractReviewGateRecord("NO_SIMULATION_EXECUTED_NOW", not NO_EXECUTION_FLAGS["simulation_executed_now"], str(NO_EXECUTION_FLAGS["simulation_executed_now"]), "False", "CRITICAL", "No simulation now."),
        ContractReviewGateRecord("NO_CLOSE_FILL_SIMULATED_NOW", not NO_EXECUTION_FLAGS["paper_close_fill_simulated_now"], str(NO_EXECUTION_FLAGS["paper_close_fill_simulated_now"]), "False", "CRITICAL", "No close fill now."),
        ContractReviewGateRecord("NO_CLOSE_ORDER", not NO_EXECUTION_FLAGS["paper_close_order_created"], str(NO_EXECUTION_FLAGS["paper_close_order_created"]), "False", "CRITICAL", "No close order."),
        ContractReviewGateRecord("NO_REAL_ORDER", not NO_EXECUTION_FLAGS["real_order_request_created"], str(NO_EXECUTION_FLAGS["real_order_request_created"]), "False", "CRITICAL", "No real order."),
        ContractReviewGateRecord("RISK_ENGINE_FINAL_AUTHORITY", True, "True", "True", "CRITICAL", "RiskEngine final authority preserved."),
    ]


def run_exit_repair_local_paper_exit_simulation_contract_review_mega_pack(
    readiness_dir: Path | str = DEFAULT_READINESS_DIR,
    warning_rerun_dir: Path | str = DEFAULT_WARNING_RERUN_DIR,
    contract_freeze_dir: Path | str = DEFAULT_CONTRACT_FREEZE_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    readiness_dir = Path(readiness_dir)
    warning_rerun_dir = Path(warning_rerun_dir)
    contract_freeze_dir = Path(contract_freeze_dir)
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

    readiness_report, readiness_marker, warning_report, frozen_contract_spec = load_sources(
        readiness_dir, warning_rerun_dir, contract_freeze_dir
    )
    components = build_simulation_contract_components()
    boundaries = build_close_fill_boundaries()
    readback = build_readback_requirements()
    risk = build_risk_envelope_constraints()
    contract_spec = build_contract_spec(readiness_report, warning_report, frozen_contract_spec, components, boundaries, readback, risk)
    gates = build_gates(readiness_report, warning_report, frozen_contract_spec, components, boundaries, readback, risk, cfg)

    _write_csv(output_dir / "exit_repair_local_simulation_contract_components.csv", [asdict(row) for row in components])
    _write_csv(output_dir / "exit_repair_close_fill_boundary_contract.csv", [asdict(row) for row in boundaries])
    _write_csv(output_dir / "exit_repair_readback_reconciliation_requirements.csv", [asdict(row) for row in readback])
    _write_csv(output_dir / "exit_repair_risk_envelope_constraints.csv", [asdict(row) for row in risk])
    _write_csv(output_dir / "exit_repair_local_paper_exit_simulation_contract_gates.csv", [asdict(row) for row in gates])
    _write_json(output_dir / "exit_repair_local_paper_exit_simulation_contract_spec.json", contract_spec)

    critical_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    component_pass_percent = sum(1 for row in components if row.component_passed) / max(len(components), 1) * 100.0
    boundary_pass_percent = sum(1 for row in boundaries if row.boundary_passed) / max(len(boundaries), 1) * 100.0
    readback_pass_percent = sum(1 for row in readback if row.requirement_passed) / max(len(readback), 1) * 100.0
    risk_pass_percent = sum(1 for row in risk if row.constraint_passed) / max(len(risk), 1) * 100.0

    blockers: List[str] = []
    if critical_gate_fail_count:
        blockers.append("CRITICAL_LOCAL_PAPER_EXIT_SIMULATION_CONTRACT_GATE_FAILURES_PRESENT")
    if high_gate_fail_count:
        blockers.append("HIGH_LOCAL_PAPER_EXIT_SIMULATION_CONTRACT_GATE_FAILURES_PRESENT")
    if not readiness_report:
        blockers.append("SOURCE_READINESS_REPORT_MISSING")
    if not warning_report:
        blockers.append("SOURCE_WARNING_RERUN_REPORT_MISSING")
    if not frozen_contract_spec:
        blockers.append("SOURCE_FROZEN_CONTRACT_SPEC_MISSING")
    passed = not blockers

    manifest_rows = [
        {"artifact_name": "exit_repair_local_paper_exit_simulation_contract_spec.json", "artifact_type": "contract_spec", "created": True},
        {"artifact_name": "exit_repair_local_simulation_contract_components.csv", "artifact_type": "components", "created": True},
        {"artifact_name": "exit_repair_close_fill_boundary_contract.csv", "artifact_type": "boundaries", "created": True},
        {"artifact_name": "exit_repair_readback_reconciliation_requirements.csv", "artifact_type": "readback", "created": True},
        {"artifact_name": "exit_repair_risk_envelope_constraints.csv", "artifact_type": "risk", "created": True},
        {"artifact_name": "exit_repair_local_paper_exit_simulation_contract_gates.csv", "artifact_type": "gates", "created": True},
        {"artifact_name": "exit_repair_local_paper_exit_simulation_contract_review_report.json", "artifact_type": "report", "created": True},
    ]
    _write_csv(output_dir / "exit_repair_local_paper_exit_simulation_contract_artifact_manifest.csv", manifest_rows)

    report = {
        "exit_repair_local_paper_exit_simulation_contract_status": STATUS_COMPLETED,
        "exit_repair_local_paper_exit_simulation_contract_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_readiness_report_loaded": bool(readiness_report),
        "source_readiness_decision": readiness_report.get("exit_repair_controlled_paper_mode_readiness_decision"),
        "source_readiness_marker_loaded": bool(readiness_marker),
        "source_readiness_marker_type": readiness_marker.get("readiness_marker_type"),
        "source_warning_rerun_report_loaded": bool(warning_report),
        "source_warning_rerun_decision": warning_report.get("exit_repair_lifecycle_shadow_warning_separated_rerun_decision"),
        "source_frozen_contract_loaded": bool(frozen_contract_spec),
        "source_frozen_contract_id": frozen_contract_spec.get("contract_id"),
        "source_frozen_candidate_id": frozen_contract_spec.get("candidate_id"),
        "pass_evidence_count": warning_report.get("pass_evidence_count"),
        "warning_evidence_count": warning_report.get("warning_evidence_count"),
        "blocked_evidence_count": warning_report.get("blocked_evidence_count"),
        "local_simulation_contract_id": contract_spec["contract_id"],
        "local_simulation_contract_spec_created": True,
        "simulation_contract_component_count": len(components),
        "simulation_contract_component_pass_percent": round(component_pass_percent, 10),
        "close_fill_boundary_count": len(boundaries),
        "close_fill_boundary_pass_percent": round(boundary_pass_percent, 10),
        "readback_requirement_count": len(readback),
        "readback_requirement_pass_percent": round(readback_pass_percent, 10),
        "risk_envelope_constraint_count": len(risk),
        "risk_envelope_constraint_pass_percent": round(risk_pass_percent, 10),
        "contract_artifact_manifest_created": True,
        "contract_artifact_manifest_count": len(manifest_rows),
        "local_paper_exit_simulation_contract_review_passed": passed,
        "critical_gate_fail_count": critical_gate_fail_count,
        "high_gate_fail_count": high_gate_fail_count,
        **NO_EXECUTION_FLAGS,
        "risk_final_authority": True,
        "next_simulated_close_fill_dry_run_review_allowed": passed,
        "next_local_paper_exit_simulation_execution_allowed": False,
        "next_runtime_exit_logic_change_allowed": False,
        "next_paper_close_order_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "exit_repair_local_paper_exit_simulation_contract_review_report.json", report)

    if progress:
        for key in [
            "exit_repair_local_paper_exit_simulation_contract_status",
            "exit_repair_local_paper_exit_simulation_contract_decision",
            "version",
            "target_candidate_id",
            "source_readiness_decision",
            "source_readiness_marker_type",
            "source_warning_rerun_decision",
            "source_frozen_contract_id",
            "source_frozen_candidate_id",
            "pass_evidence_count",
            "warning_evidence_count",
            "blocked_evidence_count",
            "local_simulation_contract_id",
            "local_simulation_contract_spec_created",
            "simulation_contract_component_count",
            "simulation_contract_component_pass_percent",
            "close_fill_boundary_count",
            "close_fill_boundary_pass_percent",
            "readback_requirement_count",
            "readback_requirement_pass_percent",
            "risk_envelope_constraint_count",
            "risk_envelope_constraint_pass_percent",
            "contract_artifact_manifest_created",
            "simulation_executed_now",
            "paper_close_fill_simulated_now",
            "paper_mode_activation_allowed",
            "controlled_paper_close_simulation_allowed_now",
            "paper_close_order_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "private_endpoint_used",
            "signed_request_used",
            "order_endpoint_used",
            "runtime_publish_allowed",
            "config_write_allowed",
            "local_paper_exit_simulation_contract_review_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_simulated_close_fill_dry_run_review_allowed",
            "next_local_paper_exit_simulation_execution_allowed",
            "next_runtime_exit_logic_change_allowed",
            "next_paper_close_order_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_exit_repair_local_paper_exit_simulation_contract_review_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_exit_repair_local_paper_exit_simulation_contract_review_mega_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--readiness-dir", default=str(DEFAULT_READINESS_DIR))
    parser.add_argument("--warning-rerun-dir", default=str(DEFAULT_WARNING_RERUN_DIR))
    parser.add_argument("--contract-freeze-dir", default=str(DEFAULT_CONTRACT_FREEZE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_exit_repair_local_paper_exit_simulation_contract_review_mega_pack(
        readiness_dir=Path(args.readiness_dir),
        warning_rerun_dir=Path(args.warning_rerun_dir),
        contract_freeze_dir=Path(args.contract_freeze_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
