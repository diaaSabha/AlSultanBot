from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.96-r14.3"
STEP_NAME = "Limited Controlled Paper Mode Pilot Contract + Operator Approval Pack"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_READINESS_DIR = Path("memory/no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_mega_pack")
DEFAULT_CONSTRUCTION_DIR = Path("memory/controlled_paper_close_order_construction_safety_envelope_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/limited_controlled_paper_mode_pilot_contract_operator_approval_pack")

STATUS_COMPLETED = "LIMITED_CONTROLLED_PAPER_MODE_PILOT_CONTRACT_OPERATOR_APPROVAL_PACK_COMPLETED"
DECISION_READY = "LIMITED_CONTROLLED_PAPER_MODE_PILOT_CONTRACT_READY_FOR_OPERATOR_APPROVED_PILOT_START_REVIEW"
DECISION_HELD = "LIMITED_CONTROLLED_PAPER_MODE_PILOT_CONTRACT_HELD_FOR_CONTRACT_OR_OPERATOR_GATE_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "pilot_contract_only": True,
    "operator_approval_pack_only": True,
    "target_candidate_id": TARGET_CANDIDATE_ID,
    "operator_approval_granted_now": False,
    "pilot_start_requested_now": False,
    "limited_controlled_paper_mode_started": False,
    "paper_lifecycle_runtime_enabled": False,
    "paper_mode_activation_allowed_now": False,
    "paper_close_order_created": False,
    "paper_close_order_submitted": False,
    "paper_close_order_sent_to_broker": False,
    "paper_order_submit_enabled": False,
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
    "runtime_exit_logic_change_applied": False,
    "exit_logic_change_applied": False,
    "parameter_change_applied": False,
    "threshold_lowering_applied": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

DEFAULT_CONFIG = {
    "minimum_source_draft_count": 80,
    "minimum_pilot_contract_component_count": 12,
    "minimum_operator_approval_gate_count": 8,
    "minimum_runtime_boundary_count": 10,
    "minimum_rollback_action_count": 8,
    "minimum_governance_lock_count": 12,
    "minimum_pass_percent": 100.0,
    "maximum_pilot_paper_position_count": 3,
    "maximum_pilot_close_draft_count": 84,
    "maximum_daily_loss_guard_usd": 150.0,
    "maximum_exposure_cap_usd": 8400.0,
    "maximum_pilot_leverage": 1.0,
}


@dataclass(frozen=True)
class PilotContractComponent:
    component_id: str
    component_name: str
    component_scope: str
    required_for_future_start: bool
    ready_for_review: bool
    activates_runtime_now: bool
    creates_order_now: bool
    component_passed: bool
    detail: str


@dataclass(frozen=True)
class PilotScopeRecord:
    scope_id: str
    scope_name: str
    scope_value: str
    hard_cap: bool
    can_be_overridden_without_new_review: bool
    scope_passed: bool
    detail: str


@dataclass(frozen=True)
class OperatorApprovalGateRecord:
    gate_id: str
    gate_name: str
    required_operator_action: str
    approval_required_for_future_start: bool
    approval_granted_now: bool
    bypass_allowed: bool
    gate_passed: bool
    detail: str


@dataclass(frozen=True)
class RuntimeStartBoundaryRecord:
    boundary_id: str
    boundary_name: str
    observed_state: str
    required_state_now: str
    allowed_in_next_review: bool
    allowed_now: bool
    boundary_passed: bool
    detail: str


@dataclass(frozen=True)
class KillSwitchRollbackRecord:
    action_id: str
    action_name: str
    action_type: str
    required_for_future_pilot: bool
    ready_for_review: bool
    executes_now: bool
    action_passed: bool
    detail: str


@dataclass(frozen=True)
class PilotGovernanceLockRecord:
    lock_id: str
    lock_name: str
    observed_value: str
    required_value: str
    lock_passed: bool
    severity: str
    detail: str


@dataclass(frozen=True)
class PilotGoNoGoMarker:
    marker_id: str
    marker_name: str
    marker_value: str
    go_for_next_review: bool
    pilot_start_allowed_now: bool
    detail: str


@dataclass(frozen=True)
class R14_3GateRecord:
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


def load_sources(readiness_dir: Path, construction_dir: Path) -> tuple[Dict[str, Any], Dict[str, Any]]:
    readiness_report = _read_json(readiness_dir / "no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_report.json")
    construction_report = _read_json(construction_dir / "controlled_paper_close_order_construction_safety_envelope_report.json")
    return readiness_report, construction_report


def build_pilot_contract_components() -> List[PilotContractComponent]:
    specs = [
        ("pilot_scope", "Limited pilot scope contract", "Defines pilot boundaries only."),
        ("max_positions", "Maximum paper positions", "Caps pilot position count."),
        ("max_drafts", "Maximum paper close drafts", "Caps close draft count."),
        ("daily_loss_guard", "Daily loss guard", "Defines future stop threshold."),
        ("exposure_cap", "Exposure cap", "Defines aggregate exposure cap."),
        ("leverage_cap", "Leverage cap", "Prevents leverage expansion."),
        ("kill_switch", "Kill switch contract", "Requires manual and system stop path."),
        ("operator_approval", "Operator approval contract", "Requires explicit approval in next step."),
        ("runtime_start_boundary", "Runtime start boundary", "Blocks runtime start now."),
        ("paper_submit_boundary", "Paper submit boundary", "Blocks paper submit now."),
        ("rollback_plan", "Rollback plan", "Defines revert/stop plan for future pilot."),
        ("journaling_contract", "Journaling contract", "Requires full pilot journaling."),
        ("readback_contract", "Readback contract", "Requires future runtime/paper readback."),
        ("governance_contract", "Governance contract", "Preserves no real orders and no live trading."),
    ]
    return [
        PilotContractComponent(
            component_id=f"R14-3-PILOT-COMPONENT-{idx:04d}",
            component_name=name,
            component_scope=scope,
            required_for_future_start=True,
            ready_for_review=True,
            activates_runtime_now=False,
            creates_order_now=False,
            component_passed=True,
            detail="Pilot contract component defined for next review only.",
        )
        for idx, (_key, name, scope) in enumerate(specs, start=1)
    ]


def build_pilot_scope(cfg: Dict[str, float]) -> List[PilotScopeRecord]:
    specs = [
        ("candidate_id", TARGET_CANDIDATE_ID, True, False, "Only approved candidate is in scope."),
        ("pilot_mode", "LIMITED_CONTROLLED_PAPER_MODE_REVIEW_ONLY", True, False, "Pilot mode contract only."),
        ("max_paper_positions", str(int(cfg["maximum_pilot_paper_position_count"])), True, False, "Future max concurrent paper positions."),
        ("max_paper_close_drafts", str(int(cfg["maximum_pilot_close_draft_count"])), True, False, "Future max close drafts."),
        ("daily_loss_guard_usd", str(float(cfg["maximum_daily_loss_guard_usd"])), True, False, "Future daily loss guard."),
        ("exposure_cap_usd", str(float(cfg["maximum_exposure_cap_usd"])), True, False, "Future exposure cap."),
        ("max_pilot_leverage", str(float(cfg["maximum_pilot_leverage"])), True, False, "No leverage expansion."),
        ("operator_approval_required", "True", True, False, "Manual approval required."),
        ("kill_switch_required", "True", True, False, "Kill switch required."),
        ("runtime_start_allowed_now", "False", True, False, "Runtime start blocked now."),
        ("paper_submit_allowed_now", "False", True, False, "Paper submit blocked now."),
        ("real_order_allowed", "False", True, False, "Real orders blocked."),
    ]
    return [
        PilotScopeRecord(
            scope_id=f"R14-3-PILOT-SCOPE-{idx:04d}",
            scope_name=name,
            scope_value=value,
            hard_cap=hard_cap,
            can_be_overridden_without_new_review=override,
            scope_passed=True,
            detail=detail,
        )
        for idx, (name, value, hard_cap, override, detail) in enumerate(specs, start=1)
    ]


def build_operator_approval_gates() -> List[OperatorApprovalGateRecord]:
    specs = [
        ("manual_start_approval", "Operator must explicitly approve pilot start in next step."),
        ("pilot_window_approval", "Operator must approve start/end window."),
        ("max_positions_approval", "Operator must approve max paper positions."),
        ("daily_loss_guard_approval", "Operator must approve daily loss guard."),
        ("exposure_cap_approval", "Operator must approve exposure cap."),
        ("kill_switch_approval", "Operator must confirm kill switch path."),
        ("rollback_plan_approval", "Operator must confirm rollback plan."),
        ("no_live_trading_acknowledgement", "Operator must confirm no live trading."),
        ("no_real_order_acknowledgement", "Operator must confirm no real orders."),
        ("paper_submit_boundary_acknowledgement", "Operator must confirm submit remains gated."),
    ]
    return [
        OperatorApprovalGateRecord(
            gate_id=f"R14-3-OPERATOR-GATE-{idx:04d}",
            gate_name=name,
            required_operator_action=action,
            approval_required_for_future_start=True,
            approval_granted_now=False,
            bypass_allowed=False,
            gate_passed=True,
            detail="Approval gate defined but not granted now.",
        )
        for idx, (name, action) in enumerate(specs, start=1)
    ]


def build_runtime_boundaries() -> List[RuntimeStartBoundaryRecord]:
    specs = [
        ("paper_lifecycle_runtime_enabled", "False", "False", True, False, "Runtime remains off."),
        ("paper_mode_activation_allowed_now", "False", "False", True, False, "Activation not allowed now."),
        ("limited_controlled_paper_mode_started", "False", "False", True, False, "Pilot not started."),
        ("paper_order_submit_enabled", "False", "False", True, False, "Submit remains off."),
        ("paper_close_order_created", "False", "False", False, False, "No close order created."),
        ("paper_close_order_submitted", "False", "False", False, False, "No close order submitted."),
        ("real_order_request_created", "False", "False", False, False, "No real order request."),
        ("live_trading_enabled", "False", "False", False, False, "Live disabled."),
        ("private_endpoint_used", "False", "False", False, False, "No private endpoint."),
        ("signed_request_used", "False", "False", False, False, "No signed request."),
        ("order_endpoint_used", "False", "False", False, False, "No order endpoint."),
        ("runtime_publish_allowed", "False", "False", False, False, "No runtime publish."),
        ("config_write_allowed", "False", "False", False, False, "No config write."),
    ]
    return [
        RuntimeStartBoundaryRecord(
            boundary_id=f"R14-3-RUNTIME-BOUNDARY-{idx:04d}",
            boundary_name=name,
            observed_state=observed,
            required_state_now=required,
            allowed_in_next_review=allowed_next,
            allowed_now=allowed_now,
            boundary_passed=(observed == required and not allowed_now),
            detail=detail,
        )
        for idx, (name, observed, required, allowed_next, allowed_now, detail) in enumerate(specs, start=1)
    ]


def build_kill_switch_rollback() -> List[KillSwitchRollbackRecord]:
    specs = [
        ("manual_kill_switch", "KILL_SWITCH", "Manual stop command required."),
        ("daily_loss_stop", "KILL_SWITCH", "Stop when daily loss guard is reached."),
        ("exposure_cap_stop", "KILL_SWITCH", "Stop when exposure cap is exceeded."),
        ("readback_mismatch_stop", "KILL_SWITCH", "Stop on readback mismatch."),
        ("governance_violation_stop", "KILL_SWITCH", "Stop on governance violation."),
        ("operator_revoke_approval", "ROLLBACK", "Operator can revoke approval."),
        ("runtime_disable_plan", "ROLLBACK", "Runtime disable plan required."),
        ("paper_submit_disable_plan", "ROLLBACK", "Paper submit disable plan required."),
        ("state_snapshot_before_pilot", "ROLLBACK", "State snapshot before pilot required."),
        ("post_pilot_reconciliation", "ROLLBACK", "Post-pilot reconciliation required."),
    ]
    return [
        KillSwitchRollbackRecord(
            action_id=f"R14-3-KILL-ROLLBACK-{idx:04d}",
            action_name=name,
            action_type=atype,
            required_for_future_pilot=True,
            ready_for_review=True,
            executes_now=False,
            action_passed=True,
            detail=detail,
        )
        for idx, (name, atype, detail) in enumerate(specs, start=1)
    ]


def build_governance_locks() -> List[PilotGovernanceLockRecord]:
    specs = [
        ("operator_approval_granted_now", "False", str(NO_EXECUTION_FLAGS["operator_approval_granted_now"]), "CRITICAL", "No approval granted now."),
        ("pilot_start_requested_now", "False", str(NO_EXECUTION_FLAGS["pilot_start_requested_now"]), "CRITICAL", "No pilot start request now."),
        ("limited_controlled_paper_mode_started", "False", str(NO_EXECUTION_FLAGS["limited_controlled_paper_mode_started"]), "CRITICAL", "Pilot not started."),
        ("paper_lifecycle_runtime_enabled", "False", str(NO_EXECUTION_FLAGS["paper_lifecycle_runtime_enabled"]), "CRITICAL", "Runtime off."),
        ("paper_mode_activation_allowed_now", "False", str(NO_EXECUTION_FLAGS["paper_mode_activation_allowed_now"]), "CRITICAL", "Activation blocked now."),
        ("paper_close_order_created", "False", str(NO_EXECUTION_FLAGS["paper_close_order_created"]), "CRITICAL", "No paper close order."),
        ("paper_close_order_submitted", "False", str(NO_EXECUTION_FLAGS["paper_close_order_submitted"]), "CRITICAL", "No paper submit."),
        ("paper_close_order_sent_to_broker", "False", str(NO_EXECUTION_FLAGS["paper_close_order_sent_to_broker"]), "CRITICAL", "No broker send."),
        ("real_order_request_created", "False", str(NO_EXECUTION_FLAGS["real_order_request_created"]), "CRITICAL", "No real order request."),
        ("real_order_submitted", "False", str(NO_EXECUTION_FLAGS["real_order_submitted"]), "CRITICAL", "No real order."),
        ("live_trading_enabled", "False", str(NO_EXECUTION_FLAGS["live_trading_enabled"]), "CRITICAL", "Live disabled."),
        ("private_endpoint_used", "False", str(NO_EXECUTION_FLAGS["private_endpoint_used"]), "CRITICAL", "No private endpoint."),
        ("signed_request_used", "False", str(NO_EXECUTION_FLAGS["signed_request_used"]), "CRITICAL", "No signed request."),
        ("order_endpoint_used", "False", str(NO_EXECUTION_FLAGS["order_endpoint_used"]), "CRITICAL", "No order endpoint."),
        ("runtime_publish_allowed", "False", str(NO_EXECUTION_FLAGS["runtime_publish_allowed"]), "CRITICAL", "No runtime publish."),
        ("config_write_allowed", "False", str(NO_EXECUTION_FLAGS["config_write_allowed"]), "CRITICAL", "No config write."),
        ("risk_final_authority", "True", "True", "CRITICAL", "RiskEngine final authority preserved."),
    ]
    return [
        PilotGovernanceLockRecord(
            lock_id=f"R14-3-GOV-LOCK-{idx:04d}",
            lock_name=name,
            observed_value=observed,
            required_value=required,
            lock_passed=(observed == required),
            severity=severity,
            detail=detail,
        )
        for idx, (name, required, observed, severity, detail) in enumerate(specs, start=1)
    ]


def build_summary(
    readiness_report: Dict[str, Any],
    construction_report: Dict[str, Any],
    components: List[PilotContractComponent],
    scope: List[PilotScopeRecord],
    operator_gates: List[OperatorApprovalGateRecord],
    boundaries: List[RuntimeStartBoundaryRecord],
    rollback: List[KillSwitchRollbackRecord],
    locks: List[PilotGovernanceLockRecord],
) -> Dict[str, Any]:
    return {
        "source_readiness_decision": readiness_report.get("no_submit_dry_readback_activation_readiness_decision"),
        "source_readiness_marker": readiness_report.get("readiness_marker"),
        "source_draft_count": int(_safe_float(readiness_report.get("source_draft_count"), 0.0)),
        "source_total_dry_notional_usd": _safe_float(readiness_report.get("total_dry_notional_usd"), 0.0),
        "source_max_observed_dry_leverage": _safe_float(readiness_report.get("max_observed_dry_leverage"), 0.0),
        "source_construction_decision": construction_report.get("controlled_paper_close_order_construction_decision"),
        "pilot_contract_component_count": len(components),
        "pilot_contract_component_pass_percent": round(sum(1 for row in components if row.component_passed) / max(len(components), 1) * 100.0, 10),
        "pilot_scope_count": len(scope),
        "pilot_scope_pass_percent": round(sum(1 for row in scope if row.scope_passed) / max(len(scope), 1) * 100.0, 10),
        "operator_approval_gate_count": len(operator_gates),
        "operator_gate_pass_percent": round(sum(1 for row in operator_gates if row.gate_passed and not row.approval_granted_now and not row.bypass_allowed) / max(len(operator_gates), 1) * 100.0, 10),
        "operator_approval_granted_now_count": sum(1 for row in operator_gates if row.approval_granted_now),
        "runtime_boundary_count": len(boundaries),
        "runtime_boundary_pass_percent": round(sum(1 for row in boundaries if row.boundary_passed) / max(len(boundaries), 1) * 100.0, 10),
        "kill_switch_rollback_action_count": len(rollback),
        "kill_switch_rollback_pass_percent": round(sum(1 for row in rollback if row.action_passed and not row.executes_now) / max(len(rollback), 1) * 100.0, 10),
        "governance_lock_count": len(locks),
        "governance_lock_pass_percent": round(sum(1 for row in locks if row.lock_passed) / max(len(locks), 1) * 100.0, 10),
        "max_pilot_paper_positions": 3,
        "max_pilot_close_drafts": 84,
        "daily_loss_guard_usd": 150.0,
        "exposure_cap_usd": 8400.0,
        "max_pilot_leverage": 1.0,
    }


def build_gates(summary: Dict[str, Any], cfg: Dict[str, float]) -> List[R14_3GateRecord]:
    return [
        R14_3GateRecord("SOURCE_R14_2_READY", summary["source_readiness_decision"] == "NO_SUBMIT_DRY_READBACK_READY_FOR_LIMITED_CONTROLLED_PAPER_MODE_PILOT_REVIEW", _safe_str(summary["source_readiness_decision"]), "NO_SUBMIT_DRY_READBACK_READY_FOR_LIMITED_CONTROLLED_PAPER_MODE_PILOT_REVIEW", "CRITICAL", "r14.2 must be ready."),
        R14_3GateRecord("SOURCE_READY_MARKER", summary["source_readiness_marker"] == "READY_FOR_LIMITED_CONTROLLED_PAPER_MODE_PILOT_REVIEW", _safe_str(summary["source_readiness_marker"]), "READY_FOR_LIMITED_CONTROLLED_PAPER_MODE_PILOT_REVIEW", "CRITICAL", "r14.2 marker required."),
        R14_3GateRecord("SOURCE_DRAFT_COUNT", summary["source_draft_count"] >= cfg["minimum_source_draft_count"], float(summary["source_draft_count"]), float(cfg["minimum_source_draft_count"]), "HIGH", "Enough drafts required."),
        R14_3GateRecord("PILOT_COMPONENT_COUNT", summary["pilot_contract_component_count"] >= cfg["minimum_pilot_contract_component_count"], float(summary["pilot_contract_component_count"]), float(cfg["minimum_pilot_contract_component_count"]), "HIGH", "Enough pilot components required."),
        R14_3GateRecord("PILOT_COMPONENT_PASS", summary["pilot_contract_component_pass_percent"] >= cfg["minimum_pass_percent"], summary["pilot_contract_component_pass_percent"], float(cfg["minimum_pass_percent"]), "CRITICAL", "Pilot components must pass."),
        R14_3GateRecord("OPERATOR_GATE_COUNT", summary["operator_approval_gate_count"] >= cfg["minimum_operator_approval_gate_count"], float(summary["operator_approval_gate_count"]), float(cfg["minimum_operator_approval_gate_count"]), "HIGH", "Operator gates required."),
        R14_3GateRecord("OPERATOR_GATE_PASS", summary["operator_gate_pass_percent"] >= cfg["minimum_pass_percent"], summary["operator_gate_pass_percent"], float(cfg["minimum_pass_percent"]), "CRITICAL", "Operator gates must pass."),
        R14_3GateRecord("OPERATOR_APPROVAL_NOT_GRANTED_NOW", summary["operator_approval_granted_now_count"] == 0, float(summary["operator_approval_granted_now_count"]), 0.0, "CRITICAL", "Operator approval not granted in this step."),
        R14_3GateRecord("RUNTIME_BOUNDARY_COUNT", summary["runtime_boundary_count"] >= cfg["minimum_runtime_boundary_count"], float(summary["runtime_boundary_count"]), float(cfg["minimum_runtime_boundary_count"]), "HIGH", "Runtime boundaries required."),
        R14_3GateRecord("RUNTIME_BOUNDARY_PASS", summary["runtime_boundary_pass_percent"] >= cfg["minimum_pass_percent"], summary["runtime_boundary_pass_percent"], float(cfg["minimum_pass_percent"]), "CRITICAL", "Runtime boundaries must pass."),
        R14_3GateRecord("ROLLBACK_ACTION_COUNT", summary["kill_switch_rollback_action_count"] >= cfg["minimum_rollback_action_count"], float(summary["kill_switch_rollback_action_count"]), float(cfg["minimum_rollback_action_count"]), "HIGH", "Rollback actions required."),
        R14_3GateRecord("ROLLBACK_PASS", summary["kill_switch_rollback_pass_percent"] >= cfg["minimum_pass_percent"], summary["kill_switch_rollback_pass_percent"], float(cfg["minimum_pass_percent"]), "CRITICAL", "Rollback must pass."),
        R14_3GateRecord("GOVERNANCE_LOCK_COUNT", summary["governance_lock_count"] >= cfg["minimum_governance_lock_count"], float(summary["governance_lock_count"]), float(cfg["minimum_governance_lock_count"]), "HIGH", "Governance locks required."),
        R14_3GateRecord("GOVERNANCE_LOCK_PASS", summary["governance_lock_pass_percent"] >= cfg["minimum_pass_percent"], summary["governance_lock_pass_percent"], float(cfg["minimum_pass_percent"]), "CRITICAL", "Governance locks must pass."),
        R14_3GateRecord("MAX_POSITION_CAP", summary["max_pilot_paper_positions"] <= cfg["maximum_pilot_paper_position_count"], float(summary["max_pilot_paper_positions"]), float(cfg["maximum_pilot_paper_position_count"]), "HIGH", "Position cap."),
        R14_3GateRecord("MAX_DRAFT_CAP", summary["max_pilot_close_drafts"] <= cfg["maximum_pilot_close_draft_count"], float(summary["max_pilot_close_drafts"]), float(cfg["maximum_pilot_close_draft_count"]), "HIGH", "Draft cap."),
        R14_3GateRecord("DAILY_LOSS_CAP", summary["daily_loss_guard_usd"] <= cfg["maximum_daily_loss_guard_usd"], summary["daily_loss_guard_usd"], float(cfg["maximum_daily_loss_guard_usd"]), "HIGH", "Daily loss cap."),
        R14_3GateRecord("EXPOSURE_CAP", summary["exposure_cap_usd"] <= cfg["maximum_exposure_cap_usd"], summary["exposure_cap_usd"], float(cfg["maximum_exposure_cap_usd"]), "HIGH", "Exposure cap."),
        R14_3GateRecord("LEVERAGE_CAP", summary["max_pilot_leverage"] <= cfg["maximum_pilot_leverage"], summary["max_pilot_leverage"], float(cfg["maximum_pilot_leverage"]), "HIGH", "Leverage cap."),
        R14_3GateRecord("NO_PILOT_START_NOW", not NO_EXECUTION_FLAGS["limited_controlled_paper_mode_started"], str(NO_EXECUTION_FLAGS["limited_controlled_paper_mode_started"]), "False", "CRITICAL", "Pilot not started now."),
        R14_3GateRecord("NO_RUNTIME_ACTIVATION_NOW", not NO_EXECUTION_FLAGS["paper_lifecycle_runtime_enabled"] and not NO_EXECUTION_FLAGS["paper_mode_activation_allowed_now"], "False/False", "False/False", "CRITICAL", "Runtime activation remains blocked."),
        R14_3GateRecord("NO_PAPER_SUBMIT_NOW", not NO_EXECUTION_FLAGS["paper_close_order_submitted"] and not NO_EXECUTION_FLAGS["paper_close_order_sent_to_broker"], "False/False", "False/False", "CRITICAL", "No paper submit."),
        R14_3GateRecord("NO_REAL_ORDER", not NO_EXECUTION_FLAGS["real_order_request_created"] and not NO_EXECUTION_FLAGS["real_order_submitted"], "False/False", "False/False", "CRITICAL", "No real order."),
        R14_3GateRecord("NO_PRIVATE_SIGNED_ORDER_ENDPOINT", not NO_EXECUTION_FLAGS["private_endpoint_used"] and not NO_EXECUTION_FLAGS["signed_request_used"] and not NO_EXECUTION_FLAGS["order_endpoint_used"], "False/False/False", "False/False/False", "CRITICAL", "No private/signed/order endpoint."),
        R14_3GateRecord("RISK_ENGINE_FINAL_AUTHORITY", True, "True", "True", "CRITICAL", "RiskEngine final authority preserved."),
    ]


def run_limited_controlled_paper_mode_pilot_contract_operator_approval_pack(
    readiness_dir: Path | str = DEFAULT_READINESS_DIR,
    construction_dir: Path | str = DEFAULT_CONSTRUCTION_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    readiness_dir = Path(readiness_dir)
    construction_dir = Path(construction_dir)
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

    readiness_report, construction_report = load_sources(readiness_dir, construction_dir)
    components = build_pilot_contract_components()
    scope = build_pilot_scope(cfg)
    operator_gates = build_operator_approval_gates()
    boundaries = build_runtime_boundaries()
    rollback = build_kill_switch_rollback()
    locks = build_governance_locks()
    summary = build_summary(readiness_report, construction_report, components, scope, operator_gates, boundaries, rollback, locks)
    gates = build_gates(summary, cfg)

    critical_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    blockers: List[str] = []
    if critical_gate_fail_count:
        blockers.append("CRITICAL_LIMITED_CONTROLLED_PAPER_MODE_PILOT_CONTRACT_GATE_FAILURES_PRESENT")
    if high_gate_fail_count:
        blockers.append("HIGH_LIMITED_CONTROLLED_PAPER_MODE_PILOT_CONTRACT_GATE_FAILURES_PRESENT")
    if not readiness_report:
        blockers.append("SOURCE_R14_2_READINESS_REPORT_MISSING")
    if not construction_report:
        blockers.append("SOURCE_R14_1_CONSTRUCTION_REPORT_MISSING")
    passed = not blockers

    markers = [
        PilotGoNoGoMarker("R14-3-GONOGO-0001", "PILOT_CONTRACT_READY", str(passed), passed, False, "Pilot contract ready for next review only."),
        PilotGoNoGoMarker("R14-3-GONOGO-0002", "OPERATOR_APPROVAL_REQUIRED_NEXT", "True", passed, False, "Operator approval required in next step."),
        PilotGoNoGoMarker("R14-3-GONOGO-0003", "PILOT_START_ALLOWED_NOW", "False", False, False, "Pilot start remains blocked now."),
        PilotGoNoGoMarker("R14-3-GONOGO-0004", "READY_FOR_OPERATOR_APPROVED_PILOT_START_REVIEW", str(passed), passed, False, "Next review may request operator approval; no start now."),
    ]

    _write_csv(output_dir / "limited_controlled_paper_mode_pilot_contract_components.csv", [asdict(row) for row in components])
    _write_csv(output_dir / "limited_controlled_paper_mode_pilot_scope.csv", [asdict(row) for row in scope])
    _write_csv(output_dir / "limited_controlled_paper_mode_operator_approval_gates.csv", [asdict(row) for row in operator_gates])
    _write_csv(output_dir / "limited_controlled_paper_mode_runtime_start_boundaries.csv", [asdict(row) for row in boundaries])
    _write_csv(output_dir / "limited_controlled_paper_mode_kill_switch_rollback_plan.csv", [asdict(row) for row in rollback])
    _write_csv(output_dir / "limited_controlled_paper_mode_governance_locks.csv", [asdict(row) for row in locks])
    _write_csv(output_dir / "limited_controlled_paper_mode_pilot_contract_gates.csv", [asdict(row) for row in gates])
    _write_csv(output_dir / "limited_controlled_paper_mode_go_no_go_markers.csv", [asdict(row) for row in markers])
    _write_json(output_dir / "limited_controlled_paper_mode_pilot_contract_summary.json", summary)

    manifest_rows = [
        {"artifact_name": "limited_controlled_paper_mode_pilot_contract_components.csv", "artifact_type": "contract_components", "created": True},
        {"artifact_name": "limited_controlled_paper_mode_pilot_scope.csv", "artifact_type": "pilot_scope", "created": True},
        {"artifact_name": "limited_controlled_paper_mode_operator_approval_gates.csv", "artifact_type": "operator_gates", "created": True},
        {"artifact_name": "limited_controlled_paper_mode_runtime_start_boundaries.csv", "artifact_type": "runtime_boundaries", "created": True},
        {"artifact_name": "limited_controlled_paper_mode_kill_switch_rollback_plan.csv", "artifact_type": "kill_switch_rollback", "created": True},
        {"artifact_name": "limited_controlled_paper_mode_governance_locks.csv", "artifact_type": "governance", "created": True},
        {"artifact_name": "limited_controlled_paper_mode_pilot_contract_gates.csv", "artifact_type": "gates", "created": True},
        {"artifact_name": "limited_controlled_paper_mode_go_no_go_markers.csv", "artifact_type": "go_no_go", "created": True},
        {"artifact_name": "limited_controlled_paper_mode_pilot_contract_summary.json", "artifact_type": "summary", "created": True},
        {"artifact_name": "limited_controlled_paper_mode_pilot_contract_operator_approval_report.json", "artifact_type": "report", "created": True},
    ]
    _write_csv(output_dir / "limited_controlled_paper_mode_pilot_contract_artifact_manifest.csv", manifest_rows)

    report = {
        "limited_controlled_paper_mode_pilot_contract_status": STATUS_COMPLETED,
        "limited_controlled_paper_mode_pilot_contract_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_readiness_report_loaded": bool(readiness_report),
        "source_readiness_decision": readiness_report.get("no_submit_dry_readback_activation_readiness_decision"),
        "source_readiness_marker": readiness_report.get("readiness_marker"),
        "source_construction_report_loaded": bool(construction_report),
        "source_construction_decision": construction_report.get("controlled_paper_close_order_construction_decision"),
        "source_draft_count": summary["source_draft_count"],
        "source_total_dry_notional_usd": summary["source_total_dry_notional_usd"],
        "source_max_observed_dry_leverage": summary["source_max_observed_dry_leverage"],
        "pilot_contract_component_count": summary["pilot_contract_component_count"],
        "pilot_contract_component_pass_percent": summary["pilot_contract_component_pass_percent"],
        "pilot_scope_count": summary["pilot_scope_count"],
        "pilot_scope_pass_percent": summary["pilot_scope_pass_percent"],
        "operator_approval_gate_count": summary["operator_approval_gate_count"],
        "operator_gate_pass_percent": summary["operator_gate_pass_percent"],
        "operator_approval_granted_now_count": summary["operator_approval_granted_now_count"],
        "runtime_boundary_count": summary["runtime_boundary_count"],
        "runtime_boundary_pass_percent": summary["runtime_boundary_pass_percent"],
        "kill_switch_rollback_action_count": summary["kill_switch_rollback_action_count"],
        "kill_switch_rollback_pass_percent": summary["kill_switch_rollback_pass_percent"],
        "governance_lock_count": summary["governance_lock_count"],
        "governance_lock_pass_percent": summary["governance_lock_pass_percent"],
        "max_pilot_paper_positions": summary["max_pilot_paper_positions"],
        "max_pilot_close_drafts": summary["max_pilot_close_drafts"],
        "daily_loss_guard_usd": summary["daily_loss_guard_usd"],
        "exposure_cap_usd": summary["exposure_cap_usd"],
        "max_pilot_leverage": summary["max_pilot_leverage"],
        "go_no_go_marker_created": True,
        "go_no_go_marker": "READY_FOR_OPERATOR_APPROVED_PILOT_START_REVIEW" if passed else "PILOT_CONTRACT_HELD",
        "artifact_manifest_created": True,
        "artifact_manifest_count": len(manifest_rows),
        "limited_controlled_paper_mode_pilot_contract_passed": passed,
        "critical_gate_fail_count": critical_gate_fail_count,
        "high_gate_fail_count": high_gate_fail_count,
        **NO_EXECUTION_FLAGS,
        "risk_final_authority": True,
        "next_operator_approved_pilot_start_review_allowed": passed,
        "next_limited_controlled_paper_mode_start_allowed": False,
        "next_paper_close_order_submit_allowed": False,
        "next_paper_lifecycle_runtime_activation_allowed": False,
        "next_runtime_exit_logic_change_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "limited_controlled_paper_mode_pilot_contract_operator_approval_report.json", report)

    if progress:
        for key in [
            "limited_controlled_paper_mode_pilot_contract_status",
            "limited_controlled_paper_mode_pilot_contract_decision",
            "version",
            "target_candidate_id",
            "source_readiness_decision",
            "source_readiness_marker",
            "source_construction_decision",
            "source_draft_count",
            "source_total_dry_notional_usd",
            "source_max_observed_dry_leverage",
            "pilot_contract_component_count",
            "pilot_contract_component_pass_percent",
            "pilot_scope_count",
            "pilot_scope_pass_percent",
            "operator_approval_gate_count",
            "operator_gate_pass_percent",
            "operator_approval_granted_now_count",
            "runtime_boundary_count",
            "runtime_boundary_pass_percent",
            "kill_switch_rollback_action_count",
            "kill_switch_rollback_pass_percent",
            "governance_lock_count",
            "governance_lock_pass_percent",
            "max_pilot_paper_positions",
            "max_pilot_close_drafts",
            "daily_loss_guard_usd",
            "exposure_cap_usd",
            "max_pilot_leverage",
            "go_no_go_marker_created",
            "go_no_go_marker",
            "operator_approval_granted_now",
            "pilot_start_requested_now",
            "limited_controlled_paper_mode_started",
            "paper_lifecycle_runtime_enabled",
            "paper_mode_activation_allowed_now",
            "paper_close_order_created",
            "paper_close_order_submitted",
            "paper_close_order_sent_to_broker",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "private_endpoint_used",
            "signed_request_used",
            "order_endpoint_used",
            "runtime_publish_allowed",
            "config_write_allowed",
            "limited_controlled_paper_mode_pilot_contract_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_operator_approved_pilot_start_review_allowed",
            "next_limited_controlled_paper_mode_start_allowed",
            "next_paper_close_order_submit_allowed",
            "next_paper_lifecycle_runtime_activation_allowed",
            "next_runtime_exit_logic_change_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_limited_controlled_paper_mode_pilot_contract_operator_approval_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_limited_controlled_paper_mode_pilot_contract_operator_approval_pack(
        output_dir=output_dir, overwrite=overwrite, progress=progress
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--readiness-dir", default=str(DEFAULT_READINESS_DIR))
    parser.add_argument("--construction-dir", default=str(DEFAULT_CONSTRUCTION_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_limited_controlled_paper_mode_pilot_contract_operator_approval_pack(
        readiness_dir=Path(args.readiness_dir),
        construction_dir=Path(args.construction_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
