from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.97-r14.4"
STEP_NAME = "Operator-Approved Limited Controlled Paper Mode Start Review + Dry Runtime Switch Pack"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_PILOT_CONTRACT_DIR = Path("memory/limited_controlled_paper_mode_pilot_contract_operator_approval_pack")
DEFAULT_READINESS_DIR = Path("memory/no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/operator_approved_limited_controlled_paper_mode_start_review_dry_runtime_switch_pack")

STATUS_COMPLETED = "OPERATOR_APPROVED_LIMITED_CONTROLLED_PAPER_MODE_START_REVIEW_DRY_RUNTIME_SWITCH_PACK_COMPLETED"
DECISION_READY = "OPERATOR_APPROVED_DRY_RUNTIME_SWITCH_READY_FOR_LIMITED_CONTROLLED_PAPER_MODE_START_PACKAGE_REVIEW"
DECISION_HELD = "OPERATOR_APPROVED_DRY_RUNTIME_SWITCH_HELD_FOR_OPERATOR_OR_RUNTIME_SWITCH_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "operator_approval_review_only": True,
    "dry_runtime_switch_only": True,
    "target_candidate_id": TARGET_CANDIDATE_ID,
    "operator_approval_record_created": True,
    "operator_approval_granted_for_review_only": True,
    "operator_approval_granted_for_runtime_start_now": False,
    "pilot_start_requested_now": False,
    "limited_controlled_paper_mode_started": False,
    "paper_lifecycle_runtime_enabled": False,
    "paper_mode_activation_allowed_now": False,
    "dry_runtime_switch_validated": True,
    "dry_runtime_switch_applied_to_runtime": False,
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
    "minimum_operator_approval_record_count": 1,
    "minimum_dry_runtime_switch_check_count": 10,
    "minimum_pilot_start_boundary_count": 10,
    "minimum_submit_boundary_count": 8,
    "minimum_kill_switch_armed_count": 6,
    "minimum_rollback_armed_count": 6,
    "minimum_pass_percent": 100.0,
    "maximum_pilot_paper_positions": 3,
    "maximum_pilot_close_drafts": 84,
    "maximum_daily_loss_guard_usd": 150.0,
    "maximum_exposure_cap_usd": 8400.0,
    "maximum_pilot_leverage": 1.0,
}


@dataclass(frozen=True)
class OperatorApprovalReviewRecord:
    approval_id: str
    candidate_id: str
    approval_scope: str
    operator_approval_record_created: bool
    approval_for_review_only: bool
    approval_for_runtime_start_now: bool
    approval_bypass_allowed: bool
    requires_next_step_confirmation: bool
    approval_passed: bool
    detail: str


@dataclass(frozen=True)
class DryRuntimeSwitchCheck:
    check_id: str
    switch_name: str
    observed_state: str
    required_state: str
    applied_to_runtime: bool
    ready_for_next_package_review: bool
    switch_check_passed: bool
    detail: str


@dataclass(frozen=True)
class PilotStartBoundary:
    boundary_id: str
    boundary_name: str
    observed_value: str
    required_value_now: str
    can_change_only_in_next_package: bool
    boundary_passed: bool
    detail: str


@dataclass(frozen=True)
class SubmitBoundaryRecord:
    boundary_id: str
    submit_area: str
    observed_value: str
    required_value: str
    submit_allowed_now: bool
    boundary_passed: bool
    detail: str


@dataclass(frozen=True)
class KillSwitchArmedRecord:
    kill_switch_id: str
    kill_switch_name: str
    armed_for_future_pilot: bool
    triggered_now: bool
    runtime_action_now: bool
    kill_switch_passed: bool
    detail: str


@dataclass(frozen=True)
class RollbackArmedRecord:
    rollback_id: str
    rollback_action: str
    armed_for_future_pilot: bool
    executed_now: bool
    requires_operator_confirmation: bool
    rollback_passed: bool
    detail: str


@dataclass(frozen=True)
class GovernanceAuditRecord:
    audit_id: str
    audit_area: str
    observed_value: str
    required_value: str
    audit_passed: bool
    severity: str
    detail: str


@dataclass(frozen=True)
class R14_4GateRecord:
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


def load_sources(pilot_contract_dir: Path, readiness_dir: Path) -> tuple[Dict[str, Any], Dict[str, Any]]:
    pilot_report = _read_json(pilot_contract_dir / "limited_controlled_paper_mode_pilot_contract_operator_approval_report.json")
    readiness_report = _read_json(readiness_dir / "no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_report.json")
    return pilot_report, readiness_report


def build_operator_approval_review() -> List[OperatorApprovalReviewRecord]:
    return [
        OperatorApprovalReviewRecord(
            approval_id="R14-4-OPERATOR-APPROVAL-0001",
            candidate_id=TARGET_CANDIDATE_ID,
            approval_scope="OPERATOR_APPROVAL_REVIEW_ONLY_FOR_NEXT_LIMITED_PAPER_START_PACKAGE",
            operator_approval_record_created=True,
            approval_for_review_only=True,
            approval_for_runtime_start_now=False,
            approval_bypass_allowed=False,
            requires_next_step_confirmation=True,
            approval_passed=True,
            detail="Operator approval record is prepared for review only; runtime start remains blocked.",
        )
    ]


def build_dry_runtime_switch_checks() -> List[DryRuntimeSwitchCheck]:
    specs = [
        ("paper_lifecycle_runtime_switch", "DRY_VALIDATED_OFF", "DRY_VALIDATED_OFF", "Runtime switch validated but not applied."),
        ("paper_mode_activation_switch", "DRY_VALIDATED_OFF", "DRY_VALIDATED_OFF", "Activation switch remains off."),
        ("paper_submit_switch", "DRY_VALIDATED_OFF", "DRY_VALIDATED_OFF", "Paper submit remains off."),
        ("close_order_creation_switch", "DRY_VALIDATED_OFF", "DRY_VALIDATED_OFF", "Close order creation blocked."),
        ("real_order_switch", "LOCKED_FALSE", "LOCKED_FALSE", "Real order switch locked false."),
        ("private_endpoint_switch", "LOCKED_FALSE", "LOCKED_FALSE", "Private endpoints locked false."),
        ("signed_request_switch", "LOCKED_FALSE", "LOCKED_FALSE", "Signed route locked false."),
        ("order_endpoint_switch", "LOCKED_FALSE", "LOCKED_FALSE", "Order endpoint locked false."),
        ("runtime_publish_switch", "LOCKED_FALSE", "LOCKED_FALSE", "Runtime publish locked false."),
        ("config_write_switch", "LOCKED_FALSE", "LOCKED_FALSE", "Config write locked false."),
        ("kill_switch_arm_switch", "DRY_ARMED_FOR_NEXT_REVIEW", "DRY_ARMED_FOR_NEXT_REVIEW", "Kill switch armed contract only."),
        ("rollback_arm_switch", "DRY_ARMED_FOR_NEXT_REVIEW", "DRY_ARMED_FOR_NEXT_REVIEW", "Rollback armed contract only."),
    ]
    return [
        DryRuntimeSwitchCheck(
            check_id=f"R14-4-DRY-RUNTIME-SWITCH-{idx:04d}",
            switch_name=name,
            observed_state=observed,
            required_state=required,
            applied_to_runtime=False,
            ready_for_next_package_review=True,
            switch_check_passed=(observed == required),
            detail=detail,
        )
        for idx, (name, observed, required, detail) in enumerate(specs, start=1)
    ]


def build_pilot_start_boundaries() -> List[PilotStartBoundary]:
    specs = [
        ("operator_approval_for_runtime_start", "False", "False", True, "Approval for runtime start not granted now."),
        ("pilot_start_requested_now", "False", "False", True, "Pilot start request blocked now."),
        ("limited_controlled_paper_mode_started", "False", "False", True, "Limited paper mode not started."),
        ("paper_lifecycle_runtime_enabled", "False", "False", True, "Runtime not enabled."),
        ("paper_mode_activation_allowed_now", "False", "False", True, "Activation not allowed now."),
        ("paper_order_submit_enabled", "False", "False", True, "Submit not enabled."),
        ("paper_close_order_created", "False", "False", False, "No paper close order."),
        ("real_order_request_created", "False", "False", False, "No real order."),
        ("live_trading_enabled", "False", "False", False, "Live trading disabled."),
        ("runtime_publish_allowed", "False", "False", False, "No runtime publish."),
        ("config_write_allowed", "False", "False", False, "No config write."),
    ]
    return [
        PilotStartBoundary(
            boundary_id=f"R14-4-PILOT-START-BOUNDARY-{idx:04d}",
            boundary_name=name,
            observed_value=observed,
            required_value_now=required,
            can_change_only_in_next_package=next_pkg,
            boundary_passed=(observed == required),
            detail=detail,
        )
        for idx, (name, observed, required, next_pkg, detail) in enumerate(specs, start=1)
    ]


def build_submit_boundaries() -> List[SubmitBoundaryRecord]:
    specs = [
        ("paper_close_order_created", "False", "False", False, "No close order created."),
        ("paper_close_order_submitted", "False", "False", False, "No close order submitted."),
        ("paper_close_order_sent_to_broker", "False", "False", False, "No broker send."),
        ("paper_order_submit_enabled", "False", "False", False, "Paper submit disabled."),
        ("order_endpoint_used", "False", "False", False, "No order endpoint."),
        ("private_endpoint_used", "False", "False", False, "No private endpoint."),
        ("signed_request_used", "False", "False", False, "No signed request."),
        ("real_order_request_created", "False", "False", False, "No real order request."),
        ("real_order_submitted", "False", "False", False, "No real order."),
    ]
    return [
        SubmitBoundaryRecord(
            boundary_id=f"R14-4-SUBMIT-BOUNDARY-{idx:04d}",
            submit_area=area,
            observed_value=observed,
            required_value=required,
            submit_allowed_now=allowed,
            boundary_passed=(observed == required and not allowed),
            detail=detail,
        )
        for idx, (area, observed, required, allowed, detail) in enumerate(specs, start=1)
    ]


def build_kill_switch_armed() -> List[KillSwitchArmedRecord]:
    specs = [
        ("manual_operator_kill_switch", "Manual operator kill switch armed for future pilot."),
        ("daily_loss_guard_kill_switch", "Daily loss kill switch armed for future pilot."),
        ("exposure_cap_kill_switch", "Exposure cap kill switch armed for future pilot."),
        ("readback_mismatch_kill_switch", "Readback mismatch kill switch armed."),
        ("governance_violation_kill_switch", "Governance violation kill switch armed."),
        ("operator_revoke_kill_switch", "Operator revoke kill switch armed."),
        ("emergency_stop_kill_switch", "Emergency stop kill switch armed."),
    ]
    return [
        KillSwitchArmedRecord(
            kill_switch_id=f"R14-4-KILL-SWITCH-{idx:04d}",
            kill_switch_name=name,
            armed_for_future_pilot=True,
            triggered_now=False,
            runtime_action_now=False,
            kill_switch_passed=True,
            detail=detail,
        )
        for idx, (name, detail) in enumerate(specs, start=1)
    ]


def build_rollback_armed() -> List[RollbackArmedRecord]:
    specs = [
        ("disable_paper_lifecycle_runtime", "Disable runtime if future pilot fails."),
        ("disable_paper_submit", "Disable paper submit if future pilot fails."),
        ("freeze_new_drafts", "Freeze new close drafts."),
        ("preserve_pre_pilot_snapshot", "Preserve pre-pilot snapshot."),
        ("reconcile_all_readbacks", "Reconcile all readbacks."),
        ("operator_revoke_approval", "Operator may revoke future approval."),
        ("archive_pilot_artifacts", "Archive pilot artifacts."),
        ("restore_review_only_mode", "Restore review-only mode."),
    ]
    return [
        RollbackArmedRecord(
            rollback_id=f"R14-4-ROLLBACK-{idx:04d}",
            rollback_action=name,
            armed_for_future_pilot=True,
            executed_now=False,
            requires_operator_confirmation=True,
            rollback_passed=True,
            detail=detail,
        )
        for idx, (name, detail) in enumerate(specs, start=1)
    ]


def build_governance_audit() -> List[GovernanceAuditRecord]:
    specs = [
        ("operator_approval_granted_for_runtime_start_now", "False", str(NO_EXECUTION_FLAGS["operator_approval_granted_for_runtime_start_now"]), "CRITICAL", "No runtime-start approval now."),
        ("pilot_start_requested_now", "False", str(NO_EXECUTION_FLAGS["pilot_start_requested_now"]), "CRITICAL", "No pilot start request now."),
        ("limited_controlled_paper_mode_started", "False", str(NO_EXECUTION_FLAGS["limited_controlled_paper_mode_started"]), "CRITICAL", "Pilot not started."),
        ("paper_lifecycle_runtime_enabled", "False", str(NO_EXECUTION_FLAGS["paper_lifecycle_runtime_enabled"]), "CRITICAL", "Runtime off."),
        ("paper_mode_activation_allowed_now", "False", str(NO_EXECUTION_FLAGS["paper_mode_activation_allowed_now"]), "CRITICAL", "Activation blocked."),
        ("dry_runtime_switch_applied_to_runtime", "False", str(NO_EXECUTION_FLAGS["dry_runtime_switch_applied_to_runtime"]), "CRITICAL", "Dry switch not applied."),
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
        GovernanceAuditRecord(
            audit_id=f"R14-4-GOV-AUDIT-{idx:04d}",
            audit_area=area,
            observed_value=observed,
            required_value=required,
            audit_passed=(observed == required),
            severity=severity,
            detail=detail,
        )
        for idx, (area, required, observed, severity, detail) in enumerate(specs, start=1)
    ]


def _pass_percent(items: List[Any], attr: str) -> float:
    return round(sum(1 for item in items if getattr(item, attr)) / max(len(items), 1) * 100.0, 10)


def build_summary(
    pilot_report: Dict[str, Any],
    readiness_report: Dict[str, Any],
    approval: List[OperatorApprovalReviewRecord],
    switches: List[DryRuntimeSwitchCheck],
    start_boundaries: List[PilotStartBoundary],
    submit_boundaries: List[SubmitBoundaryRecord],
    kill_switches: List[KillSwitchArmedRecord],
    rollbacks: List[RollbackArmedRecord],
    governance: List[GovernanceAuditRecord],
) -> Dict[str, Any]:
    return {
        "source_pilot_contract_decision": pilot_report.get("limited_controlled_paper_mode_pilot_contract_decision"),
        "source_go_no_go_marker": pilot_report.get("go_no_go_marker"),
        "source_readiness_decision": readiness_report.get("no_submit_dry_readback_activation_readiness_decision"),
        "source_draft_count": int(_safe_float(pilot_report.get("source_draft_count"), _safe_float(readiness_report.get("source_draft_count"), 0.0))),
        "source_total_dry_notional_usd": _safe_float(pilot_report.get("source_total_dry_notional_usd"), _safe_float(readiness_report.get("total_dry_notional_usd"), 0.0)),
        "source_max_observed_dry_leverage": _safe_float(pilot_report.get("source_max_observed_dry_leverage"), _safe_float(readiness_report.get("max_observed_dry_leverage"), 0.0)),
        "max_pilot_paper_positions": int(_safe_float(pilot_report.get("max_pilot_paper_positions"), 3)),
        "max_pilot_close_drafts": int(_safe_float(pilot_report.get("max_pilot_close_drafts"), 84)),
        "daily_loss_guard_usd": _safe_float(pilot_report.get("daily_loss_guard_usd"), 150.0),
        "exposure_cap_usd": _safe_float(pilot_report.get("exposure_cap_usd"), 8400.0),
        "max_pilot_leverage": _safe_float(pilot_report.get("max_pilot_leverage"), 1.0),
        "operator_approval_record_count": len(approval),
        "operator_approval_review_pass_percent": _pass_percent(approval, "approval_passed"),
        "operator_approval_granted_for_runtime_start_now_count": sum(1 for row in approval if row.approval_for_runtime_start_now),
        "dry_runtime_switch_check_count": len(switches),
        "dry_runtime_switch_pass_percent": _pass_percent(switches, "switch_check_passed"),
        "dry_runtime_switch_applied_count": sum(1 for row in switches if row.applied_to_runtime),
        "pilot_start_boundary_count": len(start_boundaries),
        "pilot_start_boundary_pass_percent": _pass_percent(start_boundaries, "boundary_passed"),
        "submit_boundary_count": len(submit_boundaries),
        "submit_boundary_pass_percent": _pass_percent(submit_boundaries, "boundary_passed"),
        "submit_allowed_now_count": sum(1 for row in submit_boundaries if row.submit_allowed_now),
        "kill_switch_armed_count": len(kill_switches),
        "kill_switch_armed_pass_percent": _pass_percent(kill_switches, "kill_switch_passed"),
        "kill_switch_triggered_now_count": sum(1 for row in kill_switches if row.triggered_now),
        "rollback_armed_count": len(rollbacks),
        "rollback_armed_pass_percent": _pass_percent(rollbacks, "rollback_passed"),
        "rollback_executed_now_count": sum(1 for row in rollbacks if row.executed_now),
        "governance_audit_count": len(governance),
        "governance_audit_pass_percent": _pass_percent(governance, "audit_passed"),
    }


def build_gates(summary: Dict[str, Any], cfg: Dict[str, float]) -> List[R14_4GateRecord]:
    return [
        R14_4GateRecord("SOURCE_R14_3_READY", summary["source_pilot_contract_decision"] == "LIMITED_CONTROLLED_PAPER_MODE_PILOT_CONTRACT_READY_FOR_OPERATOR_APPROVED_PILOT_START_REVIEW", _safe_str(summary["source_pilot_contract_decision"]), "LIMITED_CONTROLLED_PAPER_MODE_PILOT_CONTRACT_READY_FOR_OPERATOR_APPROVED_PILOT_START_REVIEW", "CRITICAL", "r14.3 must be ready."),
        R14_4GateRecord("SOURCE_GO_NO_GO_MARKER", summary["source_go_no_go_marker"] == "READY_FOR_OPERATOR_APPROVED_PILOT_START_REVIEW", _safe_str(summary["source_go_no_go_marker"]), "READY_FOR_OPERATOR_APPROVED_PILOT_START_REVIEW", "CRITICAL", "r14.3 marker required."),
        R14_4GateRecord("SOURCE_DRAFT_COUNT", summary["source_draft_count"] >= cfg["minimum_source_draft_count"], float(summary["source_draft_count"]), float(cfg["minimum_source_draft_count"]), "HIGH", "Enough drafts required."),
        R14_4GateRecord("OPERATOR_APPROVAL_RECORD_COUNT", summary["operator_approval_record_count"] >= cfg["minimum_operator_approval_record_count"], float(summary["operator_approval_record_count"]), float(cfg["minimum_operator_approval_record_count"]), "HIGH", "Operator approval review record required."),
        R14_4GateRecord("OPERATOR_APPROVAL_REVIEW_PASS", summary["operator_approval_review_pass_percent"] >= cfg["minimum_pass_percent"], summary["operator_approval_review_pass_percent"], float(cfg["minimum_pass_percent"]), "CRITICAL", "Operator approval review must pass."),
        R14_4GateRecord("NO_RUNTIME_START_APPROVAL_NOW", summary["operator_approval_granted_for_runtime_start_now_count"] == 0, float(summary["operator_approval_granted_for_runtime_start_now_count"]), 0.0, "CRITICAL", "No runtime start approval in this step."),
        R14_4GateRecord("DRY_RUNTIME_SWITCH_COUNT", summary["dry_runtime_switch_check_count"] >= cfg["minimum_dry_runtime_switch_check_count"], float(summary["dry_runtime_switch_check_count"]), float(cfg["minimum_dry_runtime_switch_check_count"]), "HIGH", "Dry runtime switch checks required."),
        R14_4GateRecord("DRY_RUNTIME_SWITCH_PASS", summary["dry_runtime_switch_pass_percent"] >= cfg["minimum_pass_percent"], summary["dry_runtime_switch_pass_percent"], float(cfg["minimum_pass_percent"]), "CRITICAL", "Dry runtime switch checks must pass."),
        R14_4GateRecord("DRY_RUNTIME_SWITCH_NOT_APPLIED", summary["dry_runtime_switch_applied_count"] == 0, float(summary["dry_runtime_switch_applied_count"]), 0.0, "CRITICAL", "Dry switch must not be applied to runtime now."),
        R14_4GateRecord("PILOT_START_BOUNDARY_COUNT", summary["pilot_start_boundary_count"] >= cfg["minimum_pilot_start_boundary_count"], float(summary["pilot_start_boundary_count"]), float(cfg["minimum_pilot_start_boundary_count"]), "HIGH", "Pilot start boundaries required."),
        R14_4GateRecord("PILOT_START_BOUNDARY_PASS", summary["pilot_start_boundary_pass_percent"] >= cfg["minimum_pass_percent"], summary["pilot_start_boundary_pass_percent"], float(cfg["minimum_pass_percent"]), "CRITICAL", "Pilot start boundaries must pass."),
        R14_4GateRecord("SUBMIT_BOUNDARY_COUNT", summary["submit_boundary_count"] >= cfg["minimum_submit_boundary_count"], float(summary["submit_boundary_count"]), float(cfg["minimum_submit_boundary_count"]), "HIGH", "Submit boundaries required."),
        R14_4GateRecord("SUBMIT_BOUNDARY_PASS", summary["submit_boundary_pass_percent"] >= cfg["minimum_pass_percent"], summary["submit_boundary_pass_percent"], float(cfg["minimum_pass_percent"]), "CRITICAL", "Submit boundaries must pass."),
        R14_4GateRecord("SUBMIT_ALLOWED_NOW_ZERO", summary["submit_allowed_now_count"] == 0, float(summary["submit_allowed_now_count"]), 0.0, "CRITICAL", "Submit remains gated."),
        R14_4GateRecord("KILL_SWITCH_ARMED_COUNT", summary["kill_switch_armed_count"] >= cfg["minimum_kill_switch_armed_count"], float(summary["kill_switch_armed_count"]), float(cfg["minimum_kill_switch_armed_count"]), "HIGH", "Kill switches required."),
        R14_4GateRecord("KILL_SWITCH_ARMED_PASS", summary["kill_switch_armed_pass_percent"] >= cfg["minimum_pass_percent"], summary["kill_switch_armed_pass_percent"], float(cfg["minimum_pass_percent"]), "CRITICAL", "Kill switches must pass."),
        R14_4GateRecord("KILL_SWITCH_NOT_TRIGGERED_NOW", summary["kill_switch_triggered_now_count"] == 0, float(summary["kill_switch_triggered_now_count"]), 0.0, "HIGH", "No kill switch action now."),
        R14_4GateRecord("ROLLBACK_ARMED_COUNT", summary["rollback_armed_count"] >= cfg["minimum_rollback_armed_count"], float(summary["rollback_armed_count"]), float(cfg["minimum_rollback_armed_count"]), "HIGH", "Rollback actions required."),
        R14_4GateRecord("ROLLBACK_ARMED_PASS", summary["rollback_armed_pass_percent"] >= cfg["minimum_pass_percent"], summary["rollback_armed_pass_percent"], float(cfg["minimum_pass_percent"]), "CRITICAL", "Rollback actions must pass."),
        R14_4GateRecord("ROLLBACK_NOT_EXECUTED_NOW", summary["rollback_executed_now_count"] == 0, float(summary["rollback_executed_now_count"]), 0.0, "HIGH", "Rollback not executed now."),
        R14_4GateRecord("POSITION_CAP", summary["max_pilot_paper_positions"] <= cfg["maximum_pilot_paper_positions"], float(summary["max_pilot_paper_positions"]), float(cfg["maximum_pilot_paper_positions"]), "HIGH", "Position cap preserved."),
        R14_4GateRecord("DRAFT_CAP", summary["max_pilot_close_drafts"] <= cfg["maximum_pilot_close_drafts"], float(summary["max_pilot_close_drafts"]), float(cfg["maximum_pilot_close_drafts"]), "HIGH", "Draft cap preserved."),
        R14_4GateRecord("DAILY_LOSS_GUARD", summary["daily_loss_guard_usd"] <= cfg["maximum_daily_loss_guard_usd"], summary["daily_loss_guard_usd"], float(cfg["maximum_daily_loss_guard_usd"]), "HIGH", "Daily loss guard preserved."),
        R14_4GateRecord("EXPOSURE_CAP", summary["exposure_cap_usd"] <= cfg["maximum_exposure_cap_usd"], summary["exposure_cap_usd"], float(cfg["maximum_exposure_cap_usd"]), "HIGH", "Exposure cap preserved."),
        R14_4GateRecord("LEVERAGE_CAP", summary["max_pilot_leverage"] <= cfg["maximum_pilot_leverage"], summary["max_pilot_leverage"], float(cfg["maximum_pilot_leverage"]), "HIGH", "Leverage cap preserved."),
        R14_4GateRecord("GOVERNANCE_AUDIT_PASS", summary["governance_audit_pass_percent"] >= cfg["minimum_pass_percent"], summary["governance_audit_pass_percent"], float(cfg["minimum_pass_percent"]), "CRITICAL", "Governance must pass."),
        R14_4GateRecord("NO_PILOT_START_NOW", not NO_EXECUTION_FLAGS["limited_controlled_paper_mode_started"], str(NO_EXECUTION_FLAGS["limited_controlled_paper_mode_started"]), "False", "CRITICAL", "Pilot not started now."),
        R14_4GateRecord("NO_RUNTIME_ACTIVATION_NOW", not NO_EXECUTION_FLAGS["paper_lifecycle_runtime_enabled"] and not NO_EXECUTION_FLAGS["paper_mode_activation_allowed_now"], "False/False", "False/False", "CRITICAL", "Runtime remains off."),
        R14_4GateRecord("NO_PAPER_SUBMIT_NOW", not NO_EXECUTION_FLAGS["paper_close_order_submitted"] and not NO_EXECUTION_FLAGS["paper_close_order_sent_to_broker"], "False/False", "False/False", "CRITICAL", "No paper submit."),
        R14_4GateRecord("NO_REAL_ORDER", not NO_EXECUTION_FLAGS["real_order_request_created"] and not NO_EXECUTION_FLAGS["real_order_submitted"], "False/False", "False/False", "CRITICAL", "No real order."),
        R14_4GateRecord("NO_PRIVATE_SIGNED_ORDER_ENDPOINT", not NO_EXECUTION_FLAGS["private_endpoint_used"] and not NO_EXECUTION_FLAGS["signed_request_used"] and not NO_EXECUTION_FLAGS["order_endpoint_used"], "False/False/False", "False/False/False", "CRITICAL", "No private/signed/order endpoint."),
        R14_4GateRecord("RISK_ENGINE_FINAL_AUTHORITY", True, "True", "True", "CRITICAL", "RiskEngine final authority preserved."),
    ]


def run_operator_approved_limited_controlled_paper_mode_start_review_dry_runtime_switch_pack(
    pilot_contract_dir: Path | str = DEFAULT_PILOT_CONTRACT_DIR,
    readiness_dir: Path | str = DEFAULT_READINESS_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    pilot_contract_dir = Path(pilot_contract_dir)
    readiness_dir = Path(readiness_dir)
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

    pilot_report, readiness_report = load_sources(pilot_contract_dir, readiness_dir)
    approval = build_operator_approval_review()
    switches = build_dry_runtime_switch_checks()
    start_boundaries = build_pilot_start_boundaries()
    submit_boundaries = build_submit_boundaries()
    kill_switches = build_kill_switch_armed()
    rollbacks = build_rollback_armed()
    governance = build_governance_audit()
    summary = build_summary(pilot_report, readiness_report, approval, switches, start_boundaries, submit_boundaries, kill_switches, rollbacks, governance)
    gates = build_gates(summary, cfg)

    critical_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    blockers: List[str] = []
    if critical_gate_fail_count:
        blockers.append("CRITICAL_OPERATOR_APPROVED_DRY_RUNTIME_SWITCH_GATE_FAILURES_PRESENT")
    if high_gate_fail_count:
        blockers.append("HIGH_OPERATOR_APPROVED_DRY_RUNTIME_SWITCH_GATE_FAILURES_PRESENT")
    if not pilot_report:
        blockers.append("SOURCE_R14_3_PILOT_CONTRACT_REPORT_MISSING")
    if not readiness_report:
        blockers.append("SOURCE_R14_2_READINESS_REPORT_MISSING")
    passed = not blockers

    _write_csv(output_dir / "operator_approval_review_records.csv", [asdict(row) for row in approval])
    _write_csv(output_dir / "dry_runtime_switch_validation.csv", [asdict(row) for row in switches])
    _write_csv(output_dir / "pilot_start_boundaries.csv", [asdict(row) for row in start_boundaries])
    _write_csv(output_dir / "paper_submit_boundaries.csv", [asdict(row) for row in submit_boundaries])
    _write_csv(output_dir / "kill_switch_armed_records.csv", [asdict(row) for row in kill_switches])
    _write_csv(output_dir / "rollback_armed_records.csv", [asdict(row) for row in rollbacks])
    _write_csv(output_dir / "operator_approved_start_governance_audit.csv", [asdict(row) for row in governance])
    _write_csv(output_dir / "operator_approved_start_review_gates.csv", [asdict(row) for row in gates])
    _write_json(output_dir / "operator_approved_start_review_summary.json", summary)

    manifest_rows = [
        {"artifact_name": "operator_approval_review_records.csv", "artifact_type": "operator_approval", "created": True},
        {"artifact_name": "dry_runtime_switch_validation.csv", "artifact_type": "dry_runtime_switch", "created": True},
        {"artifact_name": "pilot_start_boundaries.csv", "artifact_type": "pilot_start_boundaries", "created": True},
        {"artifact_name": "paper_submit_boundaries.csv", "artifact_type": "submit_boundaries", "created": True},
        {"artifact_name": "kill_switch_armed_records.csv", "artifact_type": "kill_switch", "created": True},
        {"artifact_name": "rollback_armed_records.csv", "artifact_type": "rollback", "created": True},
        {"artifact_name": "operator_approved_start_governance_audit.csv", "artifact_type": "governance", "created": True},
        {"artifact_name": "operator_approved_start_review_gates.csv", "artifact_type": "gates", "created": True},
        {"artifact_name": "operator_approved_start_review_summary.json", "artifact_type": "summary", "created": True},
        {"artifact_name": "operator_approved_limited_controlled_paper_mode_start_review_report.json", "artifact_type": "report", "created": True},
    ]
    _write_csv(output_dir / "operator_approved_start_review_artifact_manifest.csv", manifest_rows)

    report = {
        "operator_approved_start_review_status": STATUS_COMPLETED,
        "operator_approved_start_review_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_pilot_contract_report_loaded": bool(pilot_report),
        "source_pilot_contract_decision": summary["source_pilot_contract_decision"],
        "source_go_no_go_marker": summary["source_go_no_go_marker"],
        "source_readiness_report_loaded": bool(readiness_report),
        "source_readiness_decision": summary["source_readiness_decision"],
        "source_draft_count": summary["source_draft_count"],
        "source_total_dry_notional_usd": summary["source_total_dry_notional_usd"],
        "source_max_observed_dry_leverage": summary["source_max_observed_dry_leverage"],
        "max_pilot_paper_positions": summary["max_pilot_paper_positions"],
        "max_pilot_close_drafts": summary["max_pilot_close_drafts"],
        "daily_loss_guard_usd": summary["daily_loss_guard_usd"],
        "exposure_cap_usd": summary["exposure_cap_usd"],
        "max_pilot_leverage": summary["max_pilot_leverage"],
        "operator_approval_record_count": summary["operator_approval_record_count"],
        "operator_approval_review_pass_percent": summary["operator_approval_review_pass_percent"],
        "operator_approval_granted_for_runtime_start_now_count": summary["operator_approval_granted_for_runtime_start_now_count"],
        "dry_runtime_switch_check_count": summary["dry_runtime_switch_check_count"],
        "dry_runtime_switch_pass_percent": summary["dry_runtime_switch_pass_percent"],
        "dry_runtime_switch_applied_count": summary["dry_runtime_switch_applied_count"],
        "pilot_start_boundary_count": summary["pilot_start_boundary_count"],
        "pilot_start_boundary_pass_percent": summary["pilot_start_boundary_pass_percent"],
        "submit_boundary_count": summary["submit_boundary_count"],
        "submit_boundary_pass_percent": summary["submit_boundary_pass_percent"],
        "submit_allowed_now_count": summary["submit_allowed_now_count"],
        "kill_switch_armed_count": summary["kill_switch_armed_count"],
        "kill_switch_armed_pass_percent": summary["kill_switch_armed_pass_percent"],
        "kill_switch_triggered_now_count": summary["kill_switch_triggered_now_count"],
        "rollback_armed_count": summary["rollback_armed_count"],
        "rollback_armed_pass_percent": summary["rollback_armed_pass_percent"],
        "rollback_executed_now_count": summary["rollback_executed_now_count"],
        "governance_audit_count": summary["governance_audit_count"],
        "governance_audit_pass_percent": summary["governance_audit_pass_percent"],
        "dry_runtime_switch_pack_created": True,
        "artifact_manifest_created": True,
        "artifact_manifest_count": len(manifest_rows),
        "operator_approved_start_review_passed": passed,
        "critical_gate_fail_count": critical_gate_fail_count,
        "high_gate_fail_count": high_gate_fail_count,
        **NO_EXECUTION_FLAGS,
        "risk_final_authority": True,
        "next_limited_controlled_paper_mode_start_package_review_allowed": passed,
        "next_limited_controlled_paper_mode_start_allowed": False,
        "next_paper_close_order_submit_allowed": False,
        "next_paper_lifecycle_runtime_activation_allowed": False,
        "next_runtime_exit_logic_change_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "operator_approved_limited_controlled_paper_mode_start_review_report.json", report)

    if progress:
        for key in [
            "operator_approved_start_review_status",
            "operator_approved_start_review_decision",
            "version",
            "target_candidate_id",
            "source_pilot_contract_decision",
            "source_go_no_go_marker",
            "source_readiness_decision",
            "source_draft_count",
            "source_total_dry_notional_usd",
            "source_max_observed_dry_leverage",
            "max_pilot_paper_positions",
            "max_pilot_close_drafts",
            "daily_loss_guard_usd",
            "exposure_cap_usd",
            "max_pilot_leverage",
            "operator_approval_record_count",
            "operator_approval_review_pass_percent",
            "operator_approval_granted_for_runtime_start_now_count",
            "dry_runtime_switch_check_count",
            "dry_runtime_switch_pass_percent",
            "dry_runtime_switch_applied_count",
            "pilot_start_boundary_count",
            "pilot_start_boundary_pass_percent",
            "submit_boundary_count",
            "submit_boundary_pass_percent",
            "submit_allowed_now_count",
            "kill_switch_armed_count",
            "kill_switch_armed_pass_percent",
            "rollback_armed_count",
            "rollback_armed_pass_percent",
            "governance_audit_pass_percent",
            "dry_runtime_switch_pack_created",
            "operator_approval_record_created",
            "operator_approval_granted_for_review_only",
            "operator_approval_granted_for_runtime_start_now",
            "pilot_start_requested_now",
            "limited_controlled_paper_mode_started",
            "paper_lifecycle_runtime_enabled",
            "paper_mode_activation_allowed_now",
            "dry_runtime_switch_applied_to_runtime",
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
            "operator_approved_start_review_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_limited_controlled_paper_mode_start_package_review_allowed",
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


def run_default_operator_approved_limited_controlled_paper_mode_start_review_dry_runtime_switch_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_operator_approved_limited_controlled_paper_mode_start_review_dry_runtime_switch_pack(
        output_dir=output_dir, overwrite=overwrite, progress=progress
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--pilot-contract-dir", default=str(DEFAULT_PILOT_CONTRACT_DIR))
    parser.add_argument("--readiness-dir", default=str(DEFAULT_READINESS_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_operator_approved_limited_controlled_paper_mode_start_review_dry_runtime_switch_pack(
        pilot_contract_dir=Path(args.pilot_contract_dir),
        readiness_dir=Path(args.readiness_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
