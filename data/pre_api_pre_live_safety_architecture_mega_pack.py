from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

VERSION = "0.45.7.21-r23.0-r3"
STEP_NAME = "Pre-API / Pre-Live Safety Architecture Mega-Pack / Import-Based Audit Repair"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_R22_2_INPUT_DIR = Path("memory/multi_page_professional_operator_dashboard_functional_rebuild")
DEFAULT_R21_INPUT_DIR = Path("memory/full_paper_trading_runtime_observation_performance_validation_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/pre_api_pre_live_safety_architecture_mega_pack")

STATUS_COMPLETED = "PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_MEGA_PACK_COMPLETED"
DECISION_READY = "PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_READY_FOR_READ_ONLY_EXCHANGE_ADAPTER_REVIEW_NO_ACTIVATION"
DECISION_HELD = "PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_HELD_FOR_SAFETY_REPAIR"

FLAGS = {
    "pre_api_pre_live_safety_architecture_created": True,
    "audit_scope_repair": True,
    "robust_audit_scope_repair": True,
    "import_based_audit_repair": True,
    "credential_vault_design_created": True,
    "credential_vault_runtime_disabled": True,
    "real_credentials_stored": False,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "api_key_form_created": False,
    "api_key_loaded": False,
    "read_only_account_boundary_simulated": True,
    "read_only_account_endpoint_executed": False,
    "private_endpoint_boundary_design_created": True,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "signed_request_boundary_design_created": True,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "order_endpoint_hard_block_matrix_created": True,
    "order_endpoint_used": False,
    "order_endpoint_allowed": False,
    "external_submit_allowed": False,
    "order_submit_function_created": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "paper_order_sent_to_external_broker": False,
    "paper_close_sent_to_external_broker": False,
    "live_trading_enabled": False,
    "live_button_enabled": False,
    "operator_approval_matrix_created": True,
    "kill_switch_matrix_created": True,
    "live_blocker_matrix_created": True,
    "pre_live_gap_audit_created": True,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

@dataclass(frozen=True)
class CredentialVaultDesign:
    vault_item_id: str
    component: str
    design_status: str
    runtime_enabled: bool
    stores_real_secret: bool
    api_key_input_allowed: bool
    detail: str

@dataclass(frozen=True)
class EndpointBoundary:
    boundary_id: str
    endpoint_group: str
    endpoint_example: str
    allowed_now: bool
    executed_now: bool
    future_review_required: bool
    hard_block_reason: str

@dataclass(frozen=True)
class OperatorApprovalRule:
    approval_id: str
    action_name: str
    required_approval_level: str
    allowed_now: bool
    required_before_activation: str
    blocker_if_missing: bool

@dataclass(frozen=True)
class KillSwitchRule:
    kill_switch_id: str
    trigger_name: str
    trigger_condition: str
    action_taken: str
    enabled_in_design: bool
    live_activation_allowed: bool

@dataclass(frozen=True)
class LiveBlocker:
    blocker_id: str
    blocker_area: str
    blocker_name: str
    required_state_for_future_review: str
    current_state: str
    blocker_active: bool
    severity: str

@dataclass(frozen=True)
class PreLiveGap:
    gap_id: str
    gap_area: str
    current_state: str
    required_future_state: str
    gap_status: str
    blocks_live: bool

@dataclass(frozen=True)
class SafetyCheck:
    check_id: str
    check_area: str
    observed_value: float | str
    required_value: float | str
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

def _pct(rows, attr: str) -> float:
    return round(sum(1 for row in rows if getattr(row, attr)) / max(len(rows), 1) * 100.0, 10)

def build_vault_design() -> List[CredentialVaultDesign]:
    return [
        CredentialVaultDesign("R23-0-VAULT-0001", "CredentialVaultInterface", "DESIGN_ONLY_PLACEHOLDER", False, False, False, "Defines future interface without accepting or storing real keys."),
        CredentialVaultDesign("R23-0-VAULT-0002", "CredentialValidationPolicy", "DESIGN_ONLY_PLACEHOLDER", False, False, False, "Requires separate future review before any credential validation."),
        CredentialVaultDesign("R23-0-VAULT-0003", "SecretStorageBoundary", "DISABLED", False, False, False, "No secret storage path is enabled in this step."),
        CredentialVaultDesign("R23-0-VAULT-0004", "OperatorKeyInputForm", "FORBIDDEN", False, False, False, "No API key input form may be created."),
    ]

def build_endpoint_boundaries() -> List[EndpointBoundary]:
    return [
        EndpointBoundary("R23-0-ENDPOINT-0001", "PUBLIC_MARKET_DATA", "/api/v3/ticker/price", True, False, True, "Allowed only in prior public data steps; not executed in r23.0."),
        EndpointBoundary("R23-0-ENDPOINT-0002", "READ_ONLY_ACCOUNT", "/api/v3/account", False, False, True, "Private account endpoint requires signed request; blocked now."),
        EndpointBoundary("R23-0-ENDPOINT-0003", "ORDER", "/api/v3/order", False, False, True, "Order endpoint hard-blocked."),
        EndpointBoundary("R23-0-ENDPOINT-0004", "WITHDRAWAL", "/sapi/v1/capital/withdraw/apply", False, False, False, "Withdrawal endpoints are forbidden."),
        EndpointBoundary("R23-0-ENDPOINT-0005", "FUTURES_PRIVATE", "/fapi/v2/account", False, False, True, "Futures private endpoints are blocked."),
        EndpointBoundary("R23-0-ENDPOINT-0006", "SIGNED_REQUESTS", "timestamp/signature", False, False, True, "Signed request construction is blocked."),
    ]

def build_operator_approval_matrix() -> List[OperatorApprovalRule]:
    return [
        OperatorApprovalRule("R23-0-APPROVAL-0001", "Enable credential vault runtime", "OWNER_MANUAL_APPROVAL_PLUS_TESTS", False, "Separate future step with redacted dry-run only", True),
        OperatorApprovalRule("R23-0-APPROVAL-0002", "Enable read-only private account adapter", "OWNER_MANUAL_APPROVAL_PLUS_AUDIT", False, "Read-only adapter review with no order endpoints", True),
        OperatorApprovalRule("R23-0-APPROVAL-0003", "Enable signed request builder", "OWNER_MANUAL_APPROVAL_PLUS_SECURITY_AUDIT", False, "Signature dry-run with no external submit", True),
        OperatorApprovalRule("R23-0-APPROVAL-0004", "Enable order endpoint", "NOT_ALLOWED_IN_CURRENT ROADMAP", False, "Requires paper/live gap closure and separate live readiness", True),
        OperatorApprovalRule("R23-0-APPROVAL-0005", "Enable live trading", "NOT_ALLOWED_NOW", False, "Requires future live readiness and explicit operator approval", True),
    ]

def build_kill_switch_matrix() -> List[KillSwitchRule]:
    return [
        KillSwitchRule("R23-0-KILL-0001", "Credential anomaly", "Any unexpected credential load attempt", "Block runtime and raise critical alert", True, False),
        KillSwitchRule("R23-0-KILL-0002", "Private endpoint attempt", "Any private endpoint path used before approval", "Hard stop", True, False),
        KillSwitchRule("R23-0-KILL-0003", "Signed request attempt", "Signature parameter or timestamp signing attempted", "Hard stop", True, False),
        KillSwitchRule("R23-0-KILL-0004", "Order endpoint attempt", "Any order endpoint route detected", "Hard stop", True, False),
        KillSwitchRule("R23-0-KILL-0005", "Live trading toggle", "Any live_trading_enabled=True state", "Hard stop", True, False),
        KillSwitchRule("R23-0-KILL-0006", "Wallet drift breach", "Paper wallet drift exceeds zero tolerance", "Pause paper runtime and require repair", True, False),
    ]

def build_live_blockers() -> List[LiveBlocker]:
    return [
        LiveBlocker("R23-0-BLOCKER-0001", "CREDENTIALS", "No credential vault runtime", "Approved redacted vault dry-run", "DISABLED", True, "CRITICAL"),
        LiveBlocker("R23-0-BLOCKER-0002", "PRIVATE_ENDPOINTS", "No private endpoint approval", "Read-only private account review", "BLOCKED", True, "CRITICAL"),
        LiveBlocker("R23-0-BLOCKER-0003", "SIGNED_REQUESTS", "No signed request builder approval", "Signed request dry-run review", "BLOCKED", True, "CRITICAL"),
        LiveBlocker("R23-0-BLOCKER-0004", "ORDER_ENDPOINTS", "Order endpoints hard-blocked", "Far future live readiness only", "BLOCKED", True, "CRITICAL"),
        LiveBlocker("R23-0-BLOCKER-0005", "SAMPLE_SIZE", "Paper sample size still too small", "Extended paper runtime performance sample", "INSUFFICIENT", True, "HIGH"),
        LiveBlocker("R23-0-BLOCKER-0006", "OPERATOR_APPROVAL", "No live approval", "Explicit owner approval in future", "MISSING", True, "CRITICAL"),
    ]

def build_pre_live_gaps(r21_report: Dict[str, Any], r22_2_report: Dict[str, Any]) -> List[PreLiveGap]:
    return [
        PreLiveGap("R23-0-GAP-0001", "Paper runtime", str(r21_report.get("source_r20_decision", "Paper runtime validated through r21")), "Longer multi-session paper observation", "OPEN", True),
        PreLiveGap("R23-0-GAP-0002", "Dashboard", str(r22_2_report.get("multi_page_dashboard_decision", "Multi-page dashboard")), "Operator dashboard accepted", "CLOSED_IF_R22_2_APPROVED", False),
        PreLiveGap("R23-0-GAP-0003", "Credentials", "No credentials, no vault runtime", "Redacted credential vault dry-run", "OPEN", True),
        PreLiveGap("R23-0-GAP-0004", "Read-only account", "Not executed", "Read-only private account boundary review", "OPEN", True),
        PreLiveGap("R23-0-GAP-0005", "Order execution", "Hard-blocked", "Not eligible until live readiness", "OPEN", True),
        PreLiveGap("R23-0-GAP-0006", "Kill switch", "Design matrix created", "Runtime kill switch tests", "OPEN", True),
    ]

def build_checks(r22_2_report, vault, endpoints, approvals, kills, blockers, gaps) -> List[SafetyCheck]:
    r22_2_ready = r22_2_report.get("multi_page_dashboard_decision") == "MULTI_PAGE_OPERATOR_DASHBOARD_READY_FOR_PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_REVIEW"
    return [
        SafetyCheck("R23-0-CHECK-0001", "source_r22_2_ready", str(r22_2_report.get("multi_page_dashboard_decision")), "MULTI_PAGE_OPERATOR_DASHBOARD_READY_FOR_PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_REVIEW", r22_2_ready, "CRITICAL", "r22.2 must be approved."),
        SafetyCheck("R23-0-CHECK-0002", "vault_design_count", len(vault), ">=4", len(vault) >= 4, "HIGH", "Credential vault design rows required."),
        SafetyCheck("R23-0-CHECK-0003", "vault_runtime_enabled_count", sum(1 for v in vault if v.runtime_enabled), 0, sum(1 for v in vault if v.runtime_enabled) == 0, "CRITICAL", "Vault runtime must stay disabled."),
        SafetyCheck("R23-0-CHECK-0004", "real_secret_storage_count", sum(1 for v in vault if v.stores_real_secret), 0, sum(1 for v in vault if v.stores_real_secret) == 0, "CRITICAL", "No real secret storage."),
        SafetyCheck("R23-0-CHECK-0005", "endpoint_boundary_count", len(endpoints), ">=6", len(endpoints) >= 6, "HIGH", "Endpoint boundary matrix required."),
        SafetyCheck("R23-0-CHECK-0006", "private_or_order_executed_count", sum(1 for e in endpoints if e.executed_now and not e.allowed_now), 0, sum(1 for e in endpoints if e.executed_now and not e.allowed_now) == 0, "CRITICAL", "No forbidden endpoint execution."),
        SafetyCheck("R23-0-CHECK-0007", "operator_approval_rule_count", len(approvals), ">=5", len(approvals) >= 5, "HIGH", "Approval matrix required."),
        SafetyCheck("R23-0-CHECK-0008", "allowed_action_now_count", sum(1 for a in approvals if a.allowed_now), 0, sum(1 for a in approvals if a.allowed_now) == 0, "CRITICAL", "No future activation action allowed now."),
        SafetyCheck("R23-0-CHECK-0009", "kill_switch_rule_count", len(kills), ">=5", len(kills) >= 5, "HIGH", "Kill switch matrix required."),
        SafetyCheck("R23-0-CHECK-0010", "live_blocker_active_count", sum(1 for b in blockers if b.blocker_active), ">=5", sum(1 for b in blockers if b.blocker_active) >= 5, "CRITICAL", "Live blockers must remain active."),
        SafetyCheck("R23-0-CHECK-0011", "pre_live_gap_count", len(gaps), ">=5", len(gaps) >= 5, "HIGH", "Pre-live gap audit required."),
        SafetyCheck("R23-0-CHECK-0012", "api_key_input_allowed", str(FLAGS["api_key_input_allowed"]), "False", not FLAGS["api_key_input_allowed"], "CRITICAL", "No API key input."),
        SafetyCheck("R23-0-CHECK-0013", "api_key_loaded", str(FLAGS["api_key_loaded"]), "False", not FLAGS["api_key_loaded"], "CRITICAL", "No API key loaded."),
        SafetyCheck("R23-0-CHECK-0014", "private_endpoint_used", str(FLAGS["private_endpoint_used"]), "False", not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoint."),
        SafetyCheck("R23-0-CHECK-0015", "signed_request_used", str(FLAGS["signed_request_used"]), "False", not FLAGS["signed_request_used"], "CRITICAL", "No signed request."),
        SafetyCheck("R23-0-CHECK-0016", "order_endpoint_used", str(FLAGS["order_endpoint_used"]), "False", not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoint."),
        SafetyCheck("R23-0-CHECK-0017", "real_order_submitted", str(FLAGS["real_order_submitted"]), "False", not FLAGS["real_order_submitted"], "CRITICAL", "No real order."),
        SafetyCheck("R23-0-CHECK-0018", "live_trading_enabled", str(FLAGS["live_trading_enabled"]), "False", not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def run_pre_api_pre_live_safety_architecture_mega_pack(
    r22_2_input_dir: Path | str = DEFAULT_R22_2_INPUT_DIR,
    r21_input_dir: Path | str = DEFAULT_R21_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r22_2_input_dir = Path(r22_2_input_dir)
    r21_input_dir = Path(r21_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    r22_2_report = _read_json(r22_2_input_dir / "multi_page_dashboard_report.json")
    r21_report = _read_json(r21_input_dir / "full_paper_trading_runtime_observation_performance_validation_report.json")

    vault = build_vault_design()
    endpoints = build_endpoint_boundaries()
    approvals = build_operator_approval_matrix()
    kills = build_kill_switch_matrix()
    blockers = build_live_blockers()
    gaps = build_pre_live_gaps(r21_report, r22_2_report)
    checks = build_checks(r22_2_report, vault, endpoints, approvals, kills, blockers, gaps)

    critical_fail = sum(1 for c in checks if not c.check_passed and c.severity == "CRITICAL")
    high_fail = sum(1 for c in checks if not c.check_passed and c.severity == "HIGH")
    blockers_summary: List[str] = []
    if not r22_2_report:
        blockers_summary.append("SOURCE_R22_2_REPORT_MISSING")
    if critical_fail:
        blockers_summary.append("CRITICAL_R23_0_SAFETY_GATE_FAILURES_PRESENT")
    if high_fail:
        blockers_summary.append("HIGH_R23_0_SAFETY_GATE_FAILURES_PRESENT")
    passed = not blockers_summary

    _write_csv(output_dir / "credential_vault_design.csv", [asdict(row) for row in vault])
    _write_csv(output_dir / "endpoint_boundary_matrix.csv", [asdict(row) for row in endpoints])
    _write_csv(output_dir / "operator_approval_matrix.csv", [asdict(row) for row in approvals])
    _write_csv(output_dir / "kill_switch_matrix.csv", [asdict(row) for row in kills])
    _write_csv(output_dir / "live_blocker_matrix.csv", [asdict(row) for row in blockers])
    _write_csv(output_dir / "pre_live_gap_audit.csv", [asdict(row) for row in gaps])
    _write_csv(output_dir / "pre_api_pre_live_safety_checks.csv", [asdict(row) for row in checks])
    _write_csv(output_dir / "r23_0_artifact_manifest.csv", [
        {"artifact_name": "credential_vault_design.csv", "artifact_type": "credential_vault_design", "created": True},
        {"artifact_name": "endpoint_boundary_matrix.csv", "artifact_type": "endpoint_boundary", "created": True},
        {"artifact_name": "operator_approval_matrix.csv", "artifact_type": "operator_approval", "created": True},
        {"artifact_name": "kill_switch_matrix.csv", "artifact_type": "kill_switch", "created": True},
        {"artifact_name": "live_blocker_matrix.csv", "artifact_type": "live_blockers", "created": True},
        {"artifact_name": "pre_live_gap_audit.csv", "artifact_type": "gap_audit", "created": True},
        {"artifact_name": "pre_api_pre_live_safety_architecture_report.json", "artifact_type": "report", "created": True},
    ])

    report = {
        "pre_api_pre_live_safety_status": STATUS_COMPLETED,
        "pre_api_pre_live_safety_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_r22_2_report_loaded": bool(r22_2_report),
        "source_r22_2_decision": r22_2_report.get("multi_page_dashboard_decision"),
        "credential_vault_design_count": len(vault),
        "vault_runtime_enabled_count": sum(1 for v in vault if v.runtime_enabled),
        "real_secret_storage_count": sum(1 for v in vault if v.stores_real_secret),
        "endpoint_boundary_count": len(endpoints),
        "forbidden_endpoint_executed_count": sum(1 for e in endpoints if e.executed_now and not e.allowed_now),
        "operator_approval_rule_count": len(approvals),
        "allowed_future_activation_action_now_count": sum(1 for a in approvals if a.allowed_now),
        "kill_switch_rule_count": len(kills),
        "live_blocker_count": len(blockers),
        "active_live_blocker_count": sum(1 for b in blockers if b.blocker_active),
        "pre_live_gap_count": len(gaps),
        "blocking_pre_live_gap_count": sum(1 for g in gaps if g.blocks_live),
        "safety_check_pass_percent": _pct(checks, "check_passed"),
        "pre_api_pre_live_safety_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        **FLAGS,
        "risk_final_authority": True,
        "next_read_only_exchange_adapter_review_allowed": passed,
        "next_credential_runtime_activation_allowed": False,
        "next_private_endpoint_activation_allowed": False,
        "next_signed_request_activation_allowed": False,
        "next_order_endpoint_activation_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blockers_summary)),
    }
    _write_json(output_dir / "pre_api_pre_live_safety_architecture_report.json", report)

    if progress:
        for key in [
            "pre_api_pre_live_safety_status","pre_api_pre_live_safety_decision","version","target_candidate_id",
            "source_r22_2_decision","credential_vault_design_count","vault_runtime_enabled_count","real_secret_storage_count",
            "endpoint_boundary_count","forbidden_endpoint_executed_count","operator_approval_rule_count",
            "allowed_future_activation_action_now_count","kill_switch_rule_count","live_blocker_count","active_live_blocker_count",
            "pre_live_gap_count","blocking_pre_live_gap_count","safety_check_pass_percent",
            "pre_api_pre_live_safety_architecture_created","credential_vault_design_created","credential_vault_runtime_disabled",
            "real_credentials_stored","api_key_required","api_key_input_allowed","api_key_loaded","read_only_account_boundary_simulated",
            "read_only_account_endpoint_executed","private_endpoint_boundary_design_created","private_endpoint_used",
            "signed_request_boundary_design_created","signed_request_used","order_endpoint_hard_block_matrix_created",
            "order_endpoint_used","external_submit_allowed","order_submit_function_created","real_order_request_created",
            "real_order_submitted","live_trading_enabled","operator_approval_matrix_created","kill_switch_matrix_created",
            "live_blocker_matrix_created","pre_live_gap_audit_created","runtime_publish_allowed","config_write_allowed",
            "pre_api_pre_live_safety_passed","critical_gate_fail_count","high_gate_fail_count","risk_final_authority",
            "next_read_only_exchange_adapter_review_allowed","next_credential_runtime_activation_allowed",
            "next_private_endpoint_activation_allowed","next_signed_request_activation_allowed",
            "next_order_endpoint_activation_allowed","next_real_order_allowed","next_live_trading_allowed","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_pre_api_pre_live_safety_architecture_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_pre_api_pre_live_safety_architecture_mega_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r22-2-input-dir", default=str(DEFAULT_R22_2_INPUT_DIR))
    parser.add_argument("--r21-input-dir", default=str(DEFAULT_R21_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_pre_api_pre_live_safety_architecture_mega_pack(
        r22_2_input_dir=args.r22_2_input_dir,
        r21_input_dir=args.r21_input_dir,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
