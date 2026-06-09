from __future__ import annotations

import ast
import importlib
from pathlib import Path

PY_FILES = [
    Path("execution/cost_aware_exit_candidate_policy.py"),
    Path("data/cost_aware_exit_candidate_source_commit_review.py"),
    Path("tools/audit_step_r29_0_cost_aware_exit_candidate_source_commit.py"),
    Path("tests/test_cost_aware_exit_candidate_source_commit_review.py"),
]
DOC_FILES = [
    Path("docs/COST_AWARE_EXIT_CANDIDATE_SOURCE_COMMIT_REVIEW.md"),
    Path("STEP_R29_0_INSTALL_AND_RUN.md"),
]

REQUIRED_FALSE_FLAGS = [
    "candidate_live_activation_allowed",
    "live_runtime_enabled",
    "real_order_enabled",
    "public_network_requests_executed",
    "network_used",
    "real_credentials_loaded",
    "real_credentials_stored",
    "api_key_required",
    "api_key_input_allowed",
    "api_key_loaded",
    "private_endpoint_used",
    "private_endpoints_allowed",
    "signed_request_builder_created",
    "signed_request_used",
    "signed_requests_allowed",
    "read_only_account_endpoint_executed",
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

REQUIRED_TRUE_FLAGS = [
    "source_commit_review_created",
    "cost_aware_exit_policy_module_created",
    "paper_runtime_default_candidate_activation_created",
    "paper_runtime_default_candidate_activation_allowed",
    "candidate_shadow_only_released_for_paper_default",
    "candidate_default_paper_runtime_activation",
    "source_commit_contract_created",
    "rollback_contract_created",
    "dashboard_commit_status_created",
    "operator_commit_review_created",
    "risk_engine_final_authority",
]

FORBIDDEN_EXECUTION_TEXT = [
    "client.create_order",
    "client.order_market",
    "client.order_limit",
    "create_test_order",
    "futures_create_order",
    "futures_account",
    "newClientOrderId",
    "/api/v3/order",
    "/api/v3/account",
    "/sapi/",
    "/fapi/",
    "urllib.request.urlopen",
]

REQUIRED_TESTS = [
    "test_source_commit_passes_with_r28_source",
    "test_holds_when_r28_source_missing",
    "test_policy_contract_and_probes",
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

    module_text = "\n".join(_read(path) for path in PY_FILES[:2] if path.exists())
    test_text = _read(PY_FILES[3]) if PY_FILES[3].exists() else ""

    for token in FORBIDDEN_EXECUTION_TEXT:
        findings.append((token not in module_text, f"FORBIDDEN_EXECUTION::{token}", "source_modules"))

    for token in REQUIRED_TESTS:
        findings.append((token in test_text, f"TEST::{token}", str(PY_FILES[3])))

    try:
        mod = importlib.import_module("data.cost_aware_exit_candidate_source_commit_review")
        policy = importlib.import_module("execution.cost_aware_exit_candidate_policy")
        findings.append((True, "IMPORT_MODULE", "r29 modules"))
    except Exception as exc:
        mod = None
        policy = None
        findings.append((False, f"IMPORT_MODULE::{type(exc).__name__}", str(exc)))

    if mod is not None and policy is not None:
        findings.append((getattr(mod, "VERSION", "") == "0.45.7.27-r29.0", "VERSION_SYNC", getattr(mod, "VERSION", "")))
        findings.append((getattr(policy, "POLICY_ID", "") == "BREATHING_ROOM_TRAILING_CANDIDATE_R27_R2", "POLICY_ID_SYNC", getattr(policy, "POLICY_ID", "")))
        contract = policy.get_cost_aware_exit_policy_contract()
        findings.append((contract.get("paper_runtime_default_enabled") is True, "POLICY_PAPER_DEFAULT_TRUE", str(contract.get("paper_runtime_default_enabled"))))
        findings.append((contract.get("live_runtime_enabled") is False, "POLICY_LIVE_FALSE", str(contract.get("live_runtime_enabled"))))
        findings.append((contract.get("real_order_enabled") is False, "POLICY_REAL_ORDER_FALSE", str(contract.get("real_order_enabled"))))
        flags = getattr(mod, "FLAGS", {})
        findings.append((isinstance(flags, dict), "FLAGS_DICT_PRESENT", "FLAGS"))
        for key in REQUIRED_FALSE_FLAGS:
            findings.append((flags.get(key) is False, f"FLAG_FALSE::{key}", str(flags.get(key))))
        for key in REQUIRED_TRUE_FLAGS:
            findings.append((flags.get(key) is True, f"FLAG_TRUE::{key}", str(flags.get(key))))
        for fn in [
            "build_source_commit_contract",
            "build_activation_rules",
            "build_rollback_rules",
            "build_dashboard_status",
            "build_policy_evaluation_probes",
            "build_checks",
            "run_cost_aware_exit_candidate_source_commit_review",
            "run_default_cost_aware_exit_candidate_source_commit_review",
        ]:
            findings.append((callable(getattr(mod, fn, None)), f"FUNCTION::{fn}", fn))

    fail = [f for f in findings if not f[0]]
    return {
        "audit_status": "STEP_R29_0_COST_AWARE_EXIT_CANDIDATE_SOURCE_COMMIT_AUDIT_COMPLETED",
        "audit_decision": "STEP_R29_0_AUDIT_PASS" if not fail else "STEP_R29_0_AUDIT_FAIL",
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
