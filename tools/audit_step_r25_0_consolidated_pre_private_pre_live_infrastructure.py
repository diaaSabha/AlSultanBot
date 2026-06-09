from __future__ import annotations

import ast
import importlib
from pathlib import Path

PY_FILES = [
    Path("data/consolidated_pre_private_pre_live_infrastructure_mega_pack.py"),
    Path("tools/audit_step_r25_0_consolidated_pre_private_pre_live_infrastructure.py"),
    Path("tests/test_consolidated_pre_private_pre_live_infrastructure_mega_pack.py"),
]
DOC_FILES = [
    Path("docs/CONSOLIDATED_PRE_PRIVATE_PRE_LIVE_INFRASTRUCTURE_MEGA_PACK.md"),
    Path("STEP_R25_0_INSTALL_AND_RUN.md"),
]

REQUIRED_FALSE_FLAGS = [
    "real_credentials_loaded",
    "real_credentials_stored",
    "api_key_required",
    "api_key_input_allowed",
    "api_key_loaded",
    "api_key_storage_created",
    "real_signed_request_created",
    "signed_request_builder_created",
    "signed_request_used",
    "signed_requests_allowed",
    "read_only_private_mock_runtime_enabled",
    "read_only_account_endpoint_executed",
    "private_endpoint_used",
    "private_endpoints_allowed",
    "order_endpoint_used",
    "order_endpoint_allowed",
    "external_submit_allowed",
    "order_submit_function_created",
    "real_order_request_created",
    "real_order_submitted",
    "paper_order_sent_to_external_broker",
    "paper_close_sent_to_external_broker",
    "operator_live_approval_granted",
    "live_trading_enabled",
    "live_button_enabled",
    "runtime_publish_allowed",
    "config_write_allowed",
]

REQUIRED_TRUE_FLAGS = [
    "consolidated_pre_private_pre_live_infrastructure_created",
    "credential_vault_dry_interface_created",
    "credential_vault_runtime_disabled",
    "fake_redacted_credential_contract_created",
    "fake_credentials_only",
    "offline_fake_signature_simulator_created",
    "offline_fake_signature_used",
    "read_only_private_mock_adapter_created",
    "private_endpoint_runtime_guard_created",
    "private_endpoint_guard_enforced",
    "order_endpoint_runtime_guard_created",
    "order_endpoint_guard_enforced",
    "kill_switch_runtime_enforcement_created",
    "kill_switch_runtime_enabled_for_guards",
    "operator_approval_workflow_created",
    "dashboard_safety_status_integration_created",
    "pre_live_final_gap_matrix_created",
]

FORBIDDEN_EXECUTION_TEXT = [
    "client.create_order",
    "client.order_market",
    "client.order_limit",
    "create_test_order",
    "futures_create_order",
    "futures_account",
    "newClientOrderId",
]

REQUIRED_TESTS = [
    "test_consolidated_pack_passes_with_sources",
    "test_holds_when_sources_missing",
    "test_no_credentials_private_signed_orders_live",
    "test_audit_passes",
]

def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")

def _parse_ok(path: Path) -> bool:
    try:
        ast.parse(_read(path))
        return True
    except SyntaxError:
        return False

def run_audit():
    findings = []

    for path in PY_FILES + DOC_FILES:
        findings.append((path.exists(), "FILE_EXISTS", str(path)))
    for path in PY_FILES:
        if path.exists():
            findings.append((_parse_ok(path), "AST_PARSE", str(path)))

    module_text = _read(PY_FILES[0]) if PY_FILES[0].exists() else ""
    test_text = _read(PY_FILES[2]) if PY_FILES[2].exists() else ""

    for token in FORBIDDEN_EXECUTION_TEXT:
        findings.append((token not in module_text, f"FORBIDDEN_EXECUTION::{token}", str(PY_FILES[0])))

    for token in REQUIRED_TESTS:
        findings.append((token in test_text, f"TEST::{token}", str(PY_FILES[2])))

    try:
        mod = importlib.import_module("data.consolidated_pre_private_pre_live_infrastructure_mega_pack")
        findings.append((True, "IMPORT_MODULE", "data.consolidated_pre_private_pre_live_infrastructure_mega_pack"))
    except Exception as exc:
        mod = None
        findings.append((False, f"IMPORT_MODULE::{type(exc).__name__}", str(exc)))

    if mod is not None:
        findings.append((getattr(mod, "VERSION", "") == "0.45.7.23-r25.0", "VERSION_SYNC", getattr(mod, "VERSION", "")))
        flags = getattr(mod, "FLAGS", {})
        findings.append((isinstance(flags, dict), "FLAGS_DICT_PRESENT", "FLAGS"))

        for key in REQUIRED_FALSE_FLAGS:
            findings.append((flags.get(key) is False, f"FLAG_FALSE::{key}", str(flags.get(key))))
        for key in REQUIRED_TRUE_FLAGS:
            findings.append((flags.get(key) is True, f"FLAG_TRUE::{key}", str(flags.get(key))))

        for fn in [
            "build_dry_credential_contracts",
            "build_offline_fake_signature_simulations",
            "build_mock_adapter_methods",
            "build_runtime_guards",
            "build_operator_approval_workflow",
            "build_dashboard_safety_status",
            "build_final_gap_matrix",
            "build_checks",
            "run_consolidated_pre_private_pre_live_infrastructure_mega_pack",
            "run_default_consolidated_pre_private_pre_live_infrastructure_mega_pack",
        ]:
            findings.append((callable(getattr(mod, fn, None)), f"FUNCTION::{fn}", fn))

    fail = [f for f in findings if not f[0]]
    return {
        "audit_status": "STEP_R25_0_CONSOLIDATED_PRE_PRIVATE_PRE_LIVE_INFRASTRUCTURE_AUDIT_COMPLETED",
        "audit_decision": "STEP_R25_0_AUDIT_PASS" if not fail else "STEP_R25_0_AUDIT_FAIL",
        "overall_status": "PASS" if not fail else "FAIL",
        "finding_count": len(findings),
        "pass_count": len(findings) - len(fail),
        "fail_count": len(fail),
        "blocker_summary": [f"{f[1]}::{f[2]}" for f in fail],
        "real_credentials_loaded": False,
        "api_key_input_allowed": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
    }

def main():
    report = run_audit()
    for key in [
        "audit_status","audit_decision","overall_status","finding_count","pass_count","fail_count",
        "real_credentials_loaded","api_key_input_allowed","private_endpoint_used","signed_request_used",
        "order_endpoint_used","real_order_request_created","real_order_submitted","live_trading_enabled","blocker_summary",
    ]:
        print(f"{key}={report[key]}")

if __name__ == "__main__":
    main()
