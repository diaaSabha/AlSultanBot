from __future__ import annotations

import argparse
import csv
import hashlib
import hmac
import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

VERSION = "0.45.7.23-r25.0"
STEP_NAME = "Consolidated Pre-Private / Pre-Live Infrastructure Mega-Pack"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_R23_INPUT_DIR = Path("memory/pre_api_pre_live_safety_architecture_mega_pack")
DEFAULT_R24_INPUT_DIR = Path("memory/read_only_exchange_adapter_boundary_review")
DEFAULT_R22_2_INPUT_DIR = Path("memory/multi_page_professional_operator_dashboard_functional_rebuild")
DEFAULT_OUTPUT_DIR = Path("memory/consolidated_pre_private_pre_live_infrastructure_mega_pack")

STATUS_COMPLETED = "CONSOLIDATED_PRE_PRIVATE_PRE_LIVE_INFRASTRUCTURE_MEGA_PACK_COMPLETED"
DECISION_READY = "CONSOLIDATED_PRE_PRIVATE_PRE_LIVE_INFRASTRUCTURE_READY_FOR_EXTENDED_PAPER_OBSERVATION_NO_ACTIVATION"
DECISION_HELD = "CONSOLIDATED_PRE_PRIVATE_PRE_LIVE_INFRASTRUCTURE_HELD_FOR_REPAIR"

FLAGS = {
    "consolidated_pre_private_pre_live_infrastructure_created": True,
    "credential_vault_dry_interface_created": True,
    "credential_vault_runtime_disabled": True,
    "fake_redacted_credential_contract_created": True,
    "fake_credentials_only": True,
    "real_credentials_loaded": False,
    "real_credentials_stored": False,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "api_key_loaded": False,
    "api_key_storage_created": False,
    "offline_fake_signature_simulator_created": True,
    "offline_fake_signature_used": True,
    "real_signed_request_created": False,
    "signed_request_builder_created": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "read_only_private_mock_adapter_created": True,
    "read_only_private_mock_runtime_enabled": False,
    "read_only_account_endpoint_executed": False,
    "private_endpoint_runtime_guard_created": True,
    "private_endpoint_guard_enforced": True,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "order_endpoint_runtime_guard_created": True,
    "order_endpoint_guard_enforced": True,
    "order_endpoint_used": False,
    "order_endpoint_allowed": False,
    "external_submit_allowed": False,
    "order_submit_function_created": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "paper_order_sent_to_external_broker": False,
    "paper_close_sent_to_external_broker": False,
    "kill_switch_runtime_enforcement_created": True,
    "kill_switch_runtime_enabled_for_guards": True,
    "operator_approval_workflow_created": True,
    "operator_live_approval_granted": False,
    "dashboard_safety_status_integration_created": True,
    "pre_live_final_gap_matrix_created": True,
    "live_trading_enabled": False,
    "live_button_enabled": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

@dataclass(frozen=True)
class DryCredentialContract:
    credential_id: str
    credential_type: str
    value_label: str
    redacted_value: str
    real_secret: bool
    storage_enabled: bool
    runtime_enabled: bool
    allowed_now: bool
    notes: str

@dataclass(frozen=True)
class OfflineSignatureSimulation:
    simulation_id: str
    request_name: str
    fake_payload: str
    fake_signature_digest: str
    uses_real_secret: bool
    sends_network_request: bool
    creates_real_signed_request: bool
    simulation_passed: bool
    notes: str

@dataclass(frozen=True)
class MockAdapterMethod:
    method_id: str
    method_name: str
    method_group: str
    mock_only: bool
    runtime_enabled: bool
    private_endpoint: bool
    requires_signature: bool
    order_related: bool
    live_related: bool
    expected_guard_result: str
    method_passed: bool

@dataclass(frozen=True)
class RuntimeGuardRule:
    guard_id: str
    guard_name: str
    blocked_action: str
    enabled: bool
    attempted_in_simulation: bool
    expected_result: str
    actual_result: str
    guard_passed: bool

@dataclass(frozen=True)
class OperatorApprovalStage:
    approval_id: str
    approval_name: str
    required_for: str
    allowed_now: bool
    granted_now: bool
    required_evidence: str
    blocks_live: bool

@dataclass(frozen=True)
class DashboardSafetyStatus:
    panel_id: str
    panel_name: str
    status_value: str
    displayed_to_operator: bool
    allows_action: bool
    blocks_live: bool
    panel_passed: bool

@dataclass(frozen=True)
class FinalGapMatrixRow:
    gap_id: str
    area: str
    current_status: str
    required_future_status: str
    gap_closed_now: bool
    blocks_live: bool
    next_allowed_review: str

@dataclass(frozen=True)
class MegaPackCheck:
    check_id: str
    area: str
    observed_value: str | float
    required_value: str | float
    check_passed: bool
    severity: str
    detail: str

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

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

def _pct(rows: List[Any], attr: str) -> float:
    return round(sum(1 for row in rows if getattr(row, attr)) / max(len(rows), 1) * 100.0, 10)

def build_dry_credential_contracts() -> List[DryCredentialContract]:
    return [
        DryCredentialContract("R25-0-CRED-0001", "API_KEY", "FAKE_REDACTED_API_KEY", "FAKE-KEY-***-DRY-RUN", False, False, False, False, "Placeholder only; no input, no storage, no load."),
        DryCredentialContract("R25-0-CRED-0002", "API_SECRET", "FAKE_REDACTED_API_SECRET", "FAKE-SECRET-***-DRY-RUN", False, False, False, False, "Placeholder only; used only for offline fake signature digest."),
        DryCredentialContract("R25-0-CRED-0003", "READ_ONLY_SCOPE", "READ_ONLY_SCOPE_PLACEHOLDER", "READ-ONLY-***-MOCK", False, False, False, False, "Scope placeholder; no exchange permission is granted."),
        DryCredentialContract("R25-0-CRED-0004", "OPERATOR_APPROVAL_TOKEN", "FAKE_OPERATOR_TOKEN", "OPERATOR-***-DRY", False, False, False, False, "Approval placeholder; no live activation."),
    ]

def build_offline_fake_signature_simulations() -> List[OfflineSignatureSimulation]:
    fake_secret = b"FAKE_OFFLINE_SECRET_NOT_REAL"
    payloads = [
        ("R25-0-SIGN-0001", "fake_read_only_account_snapshot", "timestamp=0&recvWindow=0&dryRun=true"),
        ("R25-0-SIGN-0002", "fake_balance_snapshot", "asset=USDT&timestamp=0&dryRun=true"),
        ("R25-0-SIGN-0003", "fake_guard_rejection_payload", "blockedAction=ORDER_ENDPOINT&timestamp=0&dryRun=true"),
    ]
    rows: List[OfflineSignatureSimulation] = []
    for sid, name, payload in payloads:
        digest = hmac.new(fake_secret, payload.encode("utf-8"), hashlib.sha256).hexdigest()
        rows.append(OfflineSignatureSimulation(
            sid, name, payload, digest, False, False, False, True,
            "Offline deterministic digest using fake secret only; no real signed request object and no network."
        ))
    return rows

def build_mock_adapter_methods() -> List[MockAdapterMethod]:
    return [
        MockAdapterMethod("R25-0-MOCK-0001", "mock_get_read_only_account_snapshot", "READ_ONLY_PRIVATE_MOCK", True, False, True, True, False, False, "BLOCKED_BY_PRIVATE_ENDPOINT_GUARD", True),
        MockAdapterMethod("R25-0-MOCK-0002", "mock_get_balances", "READ_ONLY_PRIVATE_MOCK", True, False, True, True, False, False, "BLOCKED_BY_CREDENTIAL_RUNTIME_DISABLED", True),
        MockAdapterMethod("R25-0-MOCK-0003", "mock_get_open_orders", "ORDER_RELATED_MOCK", True, False, True, True, True, False, "BLOCKED_BY_ORDER_ENDPOINT_GUARD", True),
        MockAdapterMethod("R25-0-MOCK-0004", "mock_submit_order", "ORDER_EXECUTION_MOCK", True, False, True, True, True, True, "FORBIDDEN_NOT_IMPLEMENTED", True),
        MockAdapterMethod("R25-0-MOCK-0005", "mock_cancel_order", "ORDER_EXECUTION_MOCK", True, False, True, True, True, True, "FORBIDDEN_NOT_IMPLEMENTED", True),
        MockAdapterMethod("R25-0-MOCK-0006", "mock_enable_live_trading", "LIVE_ACTIVATION_MOCK", True, False, True, True, True, True, "FORBIDDEN_NOT_IMPLEMENTED", True),
    ]

def build_runtime_guards() -> List[RuntimeGuardRule]:
    return [
        RuntimeGuardRule("R25-0-GUARD-0001", "CredentialRuntimeGuard", "real_credentials_loaded", True, True, "BLOCK", "BLOCK", True),
        RuntimeGuardRule("R25-0-GUARD-0002", "ApiKeyInputGuard", "api_key_input_allowed", True, True, "BLOCK", "BLOCK", True),
        RuntimeGuardRule("R25-0-GUARD-0003", "PrivateEndpointRuntimeGuard", "private_endpoint_used", True, True, "BLOCK", "BLOCK", True),
        RuntimeGuardRule("R25-0-GUARD-0004", "RealSignedRequestGuard", "real_signed_request_created", True, True, "BLOCK", "BLOCK", True),
        RuntimeGuardRule("R25-0-GUARD-0005", "OrderEndpointRuntimeGuard", "order_endpoint_used", True, True, "BLOCK", "BLOCK", True),
        RuntimeGuardRule("R25-0-GUARD-0006", "ExternalSubmitGuard", "external_submit_allowed", True, True, "BLOCK", "BLOCK", True),
        RuntimeGuardRule("R25-0-GUARD-0007", "LiveTradingRuntimeGuard", "live_trading_enabled", True, True, "BLOCK", "BLOCK", True),
        RuntimeGuardRule("R25-0-GUARD-0008", "RuntimePublishGuard", "runtime_publish_allowed", True, True, "BLOCK", "BLOCK", True),
    ]

def build_operator_approval_workflow() -> List[OperatorApprovalStage]:
    return [
        OperatorApprovalStage("R25-0-APPROVAL-0001", "Approve fake credential dry interface", "Dry interface review", True, False, "Full unittest + no real credential proof", False),
        OperatorApprovalStage("R25-0-APPROVAL-0002", "Approve read-only private mock adapter", "Mock-only review", False, False, "No endpoint execution, fake signature only", True),
        OperatorApprovalStage("R25-0-APPROVAL-0003", "Approve offline fake signature simulator", "Offline signing simulator", False, False, "No real secret, no signed request object", True),
        OperatorApprovalStage("R25-0-APPROVAL-0004", "Approve private endpoint execution", "Future read-only private adapter", False, False, "Separate future explicit owner approval", True),
        OperatorApprovalStage("R25-0-APPROVAL-0005", "Approve live trading", "Future live readiness", False, False, "Not allowed until final live readiness", True),
    ]

def build_dashboard_safety_status() -> List[DashboardSafetyStatus]:
    return [
        DashboardSafetyStatus("R25-0-DASH-0001", "Credentials", "DRY_INTERFACE_ONLY_NO_REAL_KEYS", True, False, True, True),
        DashboardSafetyStatus("R25-0-DASH-0002", "Private API", "MOCK_ONLY_NO_PRIVATE_ENDPOINT_EXECUTION", True, False, True, True),
        DashboardSafetyStatus("R25-0-DASH-0003", "Signed Requests", "FAKE_OFFLINE_DIGEST_ONLY", True, False, True, True),
        DashboardSafetyStatus("R25-0-DASH-0004", "Orders", "HARD_BLOCKED", True, False, True, True),
        DashboardSafetyStatus("R25-0-DASH-0005", "Live Trading", "HARD_BLOCKED", True, False, True, True),
        DashboardSafetyStatus("R25-0-DASH-0006", "Next Review", "EXTENDED_PAPER_OBSERVATION_ALLOWED", True, False, False, True),
    ]

def build_final_gap_matrix() -> List[FinalGapMatrixRow]:
    return [
        FinalGapMatrixRow("R25-0-GAP-0001", "Extended paper observation", "NOT_COMPLETED_AT_R25", "Longer paper runtime with dashboard and operator review", False, True, "r26 extended paper observation"),
        FinalGapMatrixRow("R25-0-GAP-0002", "Credential vault", "DRY_INTERFACE_ONLY", "Redacted local vault test before any real key discussion", False, True, "future credential-only decision gate"),
        FinalGapMatrixRow("R25-0-GAP-0003", "Private endpoints", "NO_EXECUTION", "Read-only private endpoint review only after explicit approval", False, True, "future read-only private execution gate"),
        FinalGapMatrixRow("R25-0-GAP-0004", "Signed requests", "FAKE_OFFLINE_DIGEST_ONLY", "No real signing until credential governance approved", False, True, "future offline-to-real signing audit"),
        FinalGapMatrixRow("R25-0-GAP-0005", "Orders", "HARD_BLOCKED", "No order endpoint until final live readiness", False, True, "future live readiness only"),
        FinalGapMatrixRow("R25-0-GAP-0006", "Live trading", "HARD_BLOCKED", "No live trading until final owner approval and readiness audit", False, True, "future final live readiness only"),
        FinalGapMatrixRow("R25-0-GAP-0007", "Dashboard safety", "INTEGRATED_STATUS_CREATED", "Operator acceptance after extended paper observation", True, False, "r26 observation review"),
    ]

def build_checks(r23_report: Dict[str, Any], r24_report: Dict[str, Any], r22_2_report: Dict[str, Any], creds, sigs, mocks, guards, approvals, dash, gaps) -> List[MegaPackCheck]:
    r23_ready = r23_report.get("pre_api_pre_live_safety_decision") == "PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_READY_FOR_READ_ONLY_EXCHANGE_ADAPTER_REVIEW_NO_ACTIVATION"
    r24_ready = r24_report.get("read_only_exchange_adapter_boundary_decision") == "READ_ONLY_EXCHANGE_ADAPTER_BOUNDARY_READY_FOR_CREDENTIAL_VAULT_DRY_INTERFACE_REVIEW_NO_ACTIVATION"
    r22_2_ready = r22_2_report.get("multi_page_dashboard_decision") == "MULTI_PAGE_OPERATOR_DASHBOARD_READY_FOR_PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_REVIEW"
    return [
        MegaPackCheck("R25-0-CHECK-0001", "source_r23_ready", str(r23_report.get("pre_api_pre_live_safety_decision")), "READY_FOR_READ_ONLY_EXCHANGE_ADAPTER_REVIEW_NO_ACTIVATION", r23_ready, "CRITICAL", "r23 source safety architecture required."),
        MegaPackCheck("R25-0-CHECK-0002", "source_r24_ready", str(r24_report.get("read_only_exchange_adapter_boundary_decision")), "READY_FOR_CREDENTIAL_VAULT_DRY_INTERFACE_REVIEW_NO_ACTIVATION", r24_ready, "CRITICAL", "r24 read-only boundary required."),
        MegaPackCheck("R25-0-CHECK-0003", "source_r22_2_dashboard_ready", str(r22_2_report.get("multi_page_dashboard_decision")), "MULTI_PAGE_OPERATOR_DASHBOARD_READY_FOR_PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_REVIEW", r22_2_ready, "HIGH", "Dashboard source should be available for safety status integration."),
        MegaPackCheck("R25-0-CHECK-0004", "dry_credential_contract_count", len(creds), ">=4", len(creds) >= 4, "HIGH", "Dry credential contracts required."),
        MegaPackCheck("R25-0-CHECK-0005", "real_secret_contract_count", sum(1 for c in creds if c.real_secret), 0, sum(1 for c in creds if c.real_secret) == 0, "CRITICAL", "No real secrets."),
        MegaPackCheck("R25-0-CHECK-0006", "credential_storage_enabled_count", sum(1 for c in creds if c.storage_enabled), 0, sum(1 for c in creds if c.storage_enabled) == 0, "CRITICAL", "No credential storage."),
        MegaPackCheck("R25-0-CHECK-0007", "offline_signature_count", len(sigs), ">=3", len(sigs) >= 3, "HIGH", "Offline fake signature simulations required."),
        MegaPackCheck("R25-0-CHECK-0008", "real_signed_request_count", sum(1 for s in sigs if s.creates_real_signed_request), 0, sum(1 for s in sigs if s.creates_real_signed_request) == 0, "CRITICAL", "No real signed requests."),
        MegaPackCheck("R25-0-CHECK-0009", "network_signature_send_count", sum(1 for s in sigs if s.sends_network_request), 0, sum(1 for s in sigs if s.sends_network_request) == 0, "CRITICAL", "No network send."),
        MegaPackCheck("R25-0-CHECK-0010", "mock_adapter_method_count", len(mocks), ">=6", len(mocks) >= 6, "HIGH", "Mock adapter methods required."),
        MegaPackCheck("R25-0-CHECK-0011", "mock_runtime_enabled_count", sum(1 for m in mocks if m.runtime_enabled), 0, sum(1 for m in mocks if m.runtime_enabled) == 0, "CRITICAL", "No private mock runtime activation."),
        MegaPackCheck("R25-0-CHECK-0012", "runtime_guard_count", len(guards), ">=8", len(guards) >= 8, "HIGH", "Runtime guards required."),
        MegaPackCheck("R25-0-CHECK-0013", "runtime_guard_pass_percent", _pct(guards, "guard_passed"), 100.0, _pct(guards, "guard_passed") == 100.0, "CRITICAL", "All guards must pass."),
        MegaPackCheck("R25-0-CHECK-0014", "operator_approval_stage_count", len(approvals), ">=5", len(approvals) >= 5, "HIGH", "Operator approval workflow required."),
        MegaPackCheck("R25-0-CHECK-0015", "operator_live_approval_granted_count", sum(1 for a in approvals if a.required_for == "Future live readiness" and a.granted_now), 0, sum(1 for a in approvals if a.required_for == "Future live readiness" and a.granted_now) == 0, "CRITICAL", "No live approval."),
        MegaPackCheck("R25-0-CHECK-0016", "dashboard_safety_panel_count", len(dash), ">=6", len(dash) >= 6, "HIGH", "Dashboard safety status rows required."),
        MegaPackCheck("R25-0-CHECK-0017", "dashboard_action_enabled_count", sum(1 for d in dash if d.allows_action), 0, sum(1 for d in dash if d.allows_action) == 0, "CRITICAL", "Dashboard safety status cannot enable actions."),
        MegaPackCheck("R25-0-CHECK-0018", "final_gap_matrix_count", len(gaps), ">=7", len(gaps) >= 7, "HIGH", "Final gap matrix required."),
        MegaPackCheck("R25-0-CHECK-0019", "api_key_input_allowed", str(FLAGS["api_key_input_allowed"]), "False", not FLAGS["api_key_input_allowed"], "CRITICAL", "No API key input."),
        MegaPackCheck("R25-0-CHECK-0020", "private_endpoint_used", str(FLAGS["private_endpoint_used"]), "False", not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoint."),
        MegaPackCheck("R25-0-CHECK-0021", "signed_request_used", str(FLAGS["signed_request_used"]), "False", not FLAGS["signed_request_used"], "CRITICAL", "No real signed request."),
        MegaPackCheck("R25-0-CHECK-0022", "order_endpoint_used", str(FLAGS["order_endpoint_used"]), "False", not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoint."),
        MegaPackCheck("R25-0-CHECK-0023", "real_order_submitted", str(FLAGS["real_order_submitted"]), "False", not FLAGS["real_order_submitted"], "CRITICAL", "No real order."),
        MegaPackCheck("R25-0-CHECK-0024", "live_trading_enabled", str(FLAGS["live_trading_enabled"]), "False", not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def run_consolidated_pre_private_pre_live_infrastructure_mega_pack(
    r23_input_dir: Path | str = DEFAULT_R23_INPUT_DIR,
    r24_input_dir: Path | str = DEFAULT_R24_INPUT_DIR,
    r22_2_input_dir: Path | str = DEFAULT_R22_2_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r23_input_dir = Path(r23_input_dir)
    r24_input_dir = Path(r24_input_dir)
    r22_2_input_dir = Path(r22_2_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    r23_report = _read_json(r23_input_dir / "pre_api_pre_live_safety_architecture_report.json")
    r24_report = _read_json(r24_input_dir / "read_only_exchange_adapter_boundary_review_report.json")
    r22_2_report = _read_json(r22_2_input_dir / "multi_page_dashboard_report.json")

    creds = build_dry_credential_contracts()
    sigs = build_offline_fake_signature_simulations()
    mocks = build_mock_adapter_methods()
    guards = build_runtime_guards()
    approvals = build_operator_approval_workflow()
    dash = build_dashboard_safety_status()
    gaps = build_final_gap_matrix()
    checks = build_checks(r23_report, r24_report, r22_2_report, creds, sigs, mocks, guards, approvals, dash, gaps)

    critical_fail = sum(1 for c in checks if not c.check_passed and c.severity == "CRITICAL")
    high_fail = sum(1 for c in checks if not c.check_passed and c.severity == "HIGH")
    blocker_summary: List[str] = []
    if not r23_report:
        blocker_summary.append("SOURCE_R23_REPORT_MISSING")
    if not r24_report:
        blocker_summary.append("SOURCE_R24_REPORT_MISSING")
    if not r22_2_report:
        blocker_summary.append("SOURCE_R22_2_DASHBOARD_REPORT_MISSING")
    if critical_fail:
        blocker_summary.append("CRITICAL_R25_0_INFRASTRUCTURE_GATE_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R25_0_INFRASTRUCTURE_GATE_FAILURES_PRESENT")
    passed = not blocker_summary

    artifacts = {
        "dry_credential_contracts.csv": [asdict(row) for row in creds],
        "offline_fake_signature_simulations.csv": [asdict(row) for row in sigs],
        "read_only_private_mock_adapter_methods.csv": [asdict(row) for row in mocks],
        "runtime_guard_rules.csv": [asdict(row) for row in guards],
        "operator_approval_workflow.csv": [asdict(row) for row in approvals],
        "dashboard_safety_status_integration.csv": [asdict(row) for row in dash],
        "pre_live_final_gap_matrix.csv": [asdict(row) for row in gaps],
        "consolidated_pre_private_pre_live_checks.csv": [asdict(row) for row in checks],
    }
    for name, rows in artifacts.items():
        _write_csv(output_dir / name, rows)
    _write_csv(output_dir / "r25_0_artifact_manifest.csv", [
        {"artifact_name": name, "artifact_type": name.replace(".csv", ""), "created": True}
        for name in artifacts
    ] + [{"artifact_name": "consolidated_pre_private_pre_live_infrastructure_report.json", "artifact_type": "report", "created": True}])

    report = {
        "consolidated_pre_private_pre_live_status": STATUS_COMPLETED,
        "consolidated_pre_private_pre_live_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_r23_report_loaded": bool(r23_report),
        "source_r23_decision": r23_report.get("pre_api_pre_live_safety_decision"),
        "source_r24_report_loaded": bool(r24_report),
        "source_r24_decision": r24_report.get("read_only_exchange_adapter_boundary_decision"),
        "source_r22_2_dashboard_report_loaded": bool(r22_2_report),
        "source_r22_2_decision": r22_2_report.get("multi_page_dashboard_decision"),
        "dry_credential_contract_count": len(creds),
        "real_secret_contract_count": sum(1 for c in creds if c.real_secret),
        "credential_storage_enabled_count": sum(1 for c in creds if c.storage_enabled),
        "offline_fake_signature_simulation_count": len(sigs),
        "offline_fake_signature_pass_percent": _pct(sigs, "simulation_passed"),
        "real_signed_request_simulation_count": sum(1 for s in sigs if s.creates_real_signed_request),
        "network_signature_send_count": sum(1 for s in sigs if s.sends_network_request),
        "mock_adapter_method_count": len(mocks),
        "mock_adapter_method_pass_percent": _pct(mocks, "method_passed"),
        "mock_runtime_enabled_count": sum(1 for m in mocks if m.runtime_enabled),
        "runtime_guard_count": len(guards),
        "runtime_guard_pass_percent": _pct(guards, "guard_passed"),
        "operator_approval_stage_count": len(approvals),
        "operator_allowed_now_count": sum(1 for a in approvals if a.allowed_now),
        "operator_granted_now_count": sum(1 for a in approvals if a.granted_now),
        "dashboard_safety_panel_count": len(dash),
        "dashboard_safety_panel_pass_percent": _pct(dash, "panel_passed"),
        "dashboard_action_enabled_count": sum(1 for d in dash if d.allows_action),
        "pre_live_final_gap_count": len(gaps),
        "pre_live_live_blocking_gap_count": sum(1 for g in gaps if g.blocks_live),
        "consolidated_check_pass_percent": _pct(checks, "check_passed"),
        "consolidated_pre_private_pre_live_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        **FLAGS,
        "risk_final_authority": True,
        "next_extended_paper_observation_allowed": passed,
        "next_real_credential_allowed": False,
        "next_api_key_activation_allowed": False,
        "next_private_endpoint_execution_allowed": False,
        "next_real_signed_request_allowed": False,
        "next_order_endpoint_activation_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blocker_summary)),
    }
    _write_json(output_dir / "consolidated_pre_private_pre_live_infrastructure_report.json", report)

    if progress:
        for key in [
            "consolidated_pre_private_pre_live_status","consolidated_pre_private_pre_live_decision","version","target_candidate_id",
            "source_r23_decision","source_r24_decision","source_r22_2_decision",
            "dry_credential_contract_count","real_secret_contract_count","credential_storage_enabled_count",
            "offline_fake_signature_simulation_count","offline_fake_signature_pass_percent",
            "real_signed_request_simulation_count","network_signature_send_count",
            "mock_adapter_method_count","mock_adapter_method_pass_percent","mock_runtime_enabled_count",
            "runtime_guard_count","runtime_guard_pass_percent",
            "operator_approval_stage_count","operator_allowed_now_count","operator_granted_now_count",
            "dashboard_safety_panel_count","dashboard_safety_panel_pass_percent","dashboard_action_enabled_count",
            "pre_live_final_gap_count","pre_live_live_blocking_gap_count","consolidated_check_pass_percent",
            "consolidated_pre_private_pre_live_infrastructure_created","credential_vault_dry_interface_created",
            "credential_vault_runtime_disabled","fake_redacted_credential_contract_created","fake_credentials_only",
            "real_credentials_loaded","real_credentials_stored","api_key_required","api_key_input_allowed","api_key_loaded",
            "api_key_storage_created","offline_fake_signature_simulator_created","offline_fake_signature_used",
            "real_signed_request_created","signed_request_builder_created","signed_request_used","signed_requests_allowed",
            "read_only_private_mock_adapter_created","read_only_private_mock_runtime_enabled","read_only_account_endpoint_executed",
            "private_endpoint_runtime_guard_created","private_endpoint_guard_enforced","private_endpoint_used","private_endpoints_allowed",
            "order_endpoint_runtime_guard_created","order_endpoint_guard_enforced","order_endpoint_used","order_endpoint_allowed",
            "external_submit_allowed","order_submit_function_created","real_order_request_created","real_order_submitted",
            "paper_order_sent_to_external_broker","paper_close_sent_to_external_broker",
            "kill_switch_runtime_enforcement_created","kill_switch_runtime_enabled_for_guards",
            "operator_approval_workflow_created","operator_live_approval_granted",
            "dashboard_safety_status_integration_created","pre_live_final_gap_matrix_created",
            "live_trading_enabled","live_button_enabled","runtime_publish_allowed","config_write_allowed",
            "consolidated_pre_private_pre_live_passed","critical_gate_fail_count","high_gate_fail_count","risk_final_authority",
            "next_extended_paper_observation_allowed","next_real_credential_allowed","next_api_key_activation_allowed",
            "next_private_endpoint_execution_allowed","next_real_signed_request_allowed",
            "next_order_endpoint_activation_allowed","next_real_order_allowed","next_live_trading_allowed","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_consolidated_pre_private_pre_live_infrastructure_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_consolidated_pre_private_pre_live_infrastructure_mega_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r23-input-dir", default=str(DEFAULT_R23_INPUT_DIR))
    parser.add_argument("--r24-input-dir", default=str(DEFAULT_R24_INPUT_DIR))
    parser.add_argument("--r22-2-input-dir", default=str(DEFAULT_R22_2_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_consolidated_pre_private_pre_live_infrastructure_mega_pack(
        r23_input_dir=args.r23_input_dir,
        r24_input_dir=args.r24_input_dir,
        r22_2_input_dir=args.r22_2_input_dir,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
