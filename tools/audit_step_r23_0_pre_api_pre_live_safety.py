from __future__ import annotations

import ast
import importlib
from pathlib import Path

PY_FILES = [
    Path("data/pre_api_pre_live_safety_architecture_mega_pack.py"),
    Path("tools/audit_step_r23_0_pre_api_pre_live_safety.py"),
    Path("tests/test_pre_api_pre_live_safety_architecture_mega_pack.py"),
]
DOC_FILES = [
    Path("docs/PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_MEGA_PACK.md"),
]

REQUIRED_FLAG_FALSE = [
    "real_credentials_stored",
    "api_key_required",
    "api_key_input_allowed",
    "api_key_form_created",
    "api_key_loaded",
    "read_only_account_endpoint_executed",
    "private_endpoint_used",
    "private_endpoints_allowed",
    "signed_request_used",
    "signed_requests_allowed",
    "order_endpoint_used",
    "order_endpoint_allowed",
    "external_submit_allowed",
    "order_submit_function_created",
    "real_order_request_created",
    "real_order_submitted",
    "paper_order_sent_to_external_broker",
    "paper_close_sent_to_external_broker",
    "live_trading_enabled",
    "live_button_enabled",
    "runtime_publish_allowed",
    "config_write_allowed",
]

REQUIRED_FLAG_TRUE = [
    "pre_api_pre_live_safety_architecture_created",
    "credential_vault_design_created",
    "credential_vault_runtime_disabled",
    "read_only_account_boundary_simulated",
    "private_endpoint_boundary_design_created",
    "signed_request_boundary_design_created",
    "order_endpoint_hard_block_matrix_created",
    "operator_approval_matrix_created",
    "kill_switch_matrix_created",
    "live_blocker_matrix_created",
    "pre_live_gap_audit_created",
    "audit_scope_repair",
    "robust_audit_scope_repair",
    "import_based_audit_repair",
]

REQUIRED_TESTS = [
    "test_safety_architecture_passes_with_r22_2_source",
    "test_holds_when_source_missing",
    "test_no_api_private_signed_orders_live",
    "test_audit_passes",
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
        mod = importlib.import_module("data.pre_api_pre_live_safety_architecture_mega_pack")
        findings.append((True, "IMPORT_MODULE", "data.pre_api_pre_live_safety_architecture_mega_pack"))
    except Exception as exc:
        mod = None
        findings.append((False, f"IMPORT_MODULE::{type(exc).__name__}", str(exc)))

    if mod is not None:
        findings.append((getattr(mod, "VERSION", "") == "0.45.7.21-r23.0-r3", "VERSION_SYNC", getattr(mod, "VERSION", "")))
        flags = getattr(mod, "FLAGS", {})
        findings.append((isinstance(flags, dict), "FLAGS_DICT_PRESENT", "FLAGS"))

        for key in REQUIRED_FLAG_FALSE:
            findings.append((flags.get(key) is False, f"FLAG_FALSE::{key}", str(flags.get(key))))

        for key in REQUIRED_FLAG_TRUE:
            findings.append((flags.get(key) is True, f"FLAG_TRUE::{key}", str(flags.get(key))))

        required_functions = [
            "build_vault_design",
            "build_endpoint_boundaries",
            "build_operator_approval_matrix",
            "build_kill_switch_matrix",
            "build_live_blockers",
            "build_pre_live_gaps",
            "build_checks",
            "run_pre_api_pre_live_safety_architecture_mega_pack",
            "run_default_pre_api_pre_live_safety_architecture_mega_pack",
        ]
        for fn in required_functions:
            findings.append((callable(getattr(mod, fn, None)), f"FUNCTION::{fn}", fn))

    fail = [f for f in findings if not f[0]]
    return {
        "audit_status": "STEP_R23_0_R3_PRE_API_PRE_LIVE_SAFETY_AUDIT_COMPLETED",
        "audit_decision": "STEP_R23_0_R3_AUDIT_PASS" if not fail else "STEP_R23_0_R3_AUDIT_FAIL",
        "overall_status": "PASS" if not fail else "FAIL",
        "finding_count": len(findings),
        "pass_count": len(findings) - len(fail),
        "fail_count": len(fail),
        "blocker_summary": [f"{f[1]}::{f[2]}" for f in fail],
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
        "audit_status", "audit_decision", "overall_status", "finding_count", "pass_count", "fail_count",
        "api_key_input_allowed", "private_endpoint_used", "signed_request_used", "order_endpoint_used",
        "real_order_request_created", "real_order_submitted", "live_trading_enabled", "blocker_summary",
    ]:
        print(f"{key}={report[key]}")

if __name__ == "__main__":
    main()
