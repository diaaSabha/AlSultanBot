from __future__ import annotations

import ast
import importlib
from pathlib import Path

PY_FILES = [
    Path("data/read_only_exchange_adapter_boundary_review.py"),
    Path("tools/audit_step_r24_0_read_only_exchange_adapter_boundary.py"),
    Path("tests/test_read_only_exchange_adapter_boundary_review.py"),
]
DOC_FILES = [
    Path("docs/READ_ONLY_EXCHANGE_ADAPTER_BOUNDARY_REVIEW.md"),
    Path("STEP_R24_0_INSTALL_AND_RUN.md"),
]

REQUIRED_FLAG_FALSE = [
    "adapter_runtime_disabled",  # checked as true separately
]

REQUIRED_FALSE_FLAGS = [
    "credential_runtime_required",
    "credential_runtime_enabled",
    "real_credentials_loaded",
    "api_key_required",
    "api_key_input_allowed",
    "api_key_loaded",
    "read_only_account_endpoint_executed",
    "public_market_endpoint_execution_allowed",
    "private_endpoint_used",
    "private_endpoints_allowed",
    "signed_request_builder_created",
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

REQUIRED_TRUE_FLAGS = [
    "read_only_exchange_adapter_boundary_created",
    "adapter_contract_created",
    "adapter_runtime_disabled",
    "adapter_private_runtime_disabled",
    "read_only_account_adapter_designed",
]

FORBIDDEN_TEXT = [
    "client.create_order",
    "client.order_market",
    "client.order_limit",
    "create_test_order",
    "futures_create_order",
    "futures_account",
    "newClientOrderId",
]

REQUIRED_TESTS = [
    "test_boundary_passes_with_r23_source",
    "test_holds_when_r23_source_missing",
    "test_no_api_private_signed_orders_live",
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

    for token in FORBIDDEN_TEXT:
        findings.append((token not in module_text, f"FORBIDDEN_EXECUTION::{token}", str(PY_FILES[0])))

    for token in REQUIRED_TESTS:
        findings.append((token in test_text, f"TEST::{token}", str(PY_FILES[2])))

    try:
        mod = importlib.import_module("data.read_only_exchange_adapter_boundary_review")
        findings.append((True, "IMPORT_MODULE", "data.read_only_exchange_adapter_boundary_review"))
    except Exception as exc:
        mod = None
        findings.append((False, f"IMPORT_MODULE::{type(exc).__name__}", str(exc)))

    if mod is not None:
        findings.append((getattr(mod, "VERSION", "") == "0.45.7.22-r24.0", "VERSION_SYNC", getattr(mod, "VERSION", "")))
        flags = getattr(mod, "FLAGS", {})
        findings.append((isinstance(flags, dict), "FLAGS_DICT_PRESENT", "FLAGS"))

        for key in REQUIRED_FALSE_FLAGS:
            findings.append((flags.get(key) is False, f"FLAG_FALSE::{key}", str(flags.get(key))))

        for key in REQUIRED_TRUE_FLAGS:
            findings.append((flags.get(key) is True, f"FLAG_TRUE::{key}", str(flags.get(key))))

        for fn in [
            "build_adapter_contracts",
            "build_simulation_scenarios",
            "build_future_activation_gates",
            "build_checks",
            "run_read_only_exchange_adapter_boundary_review",
            "run_default_read_only_exchange_adapter_boundary_review",
        ]:
            findings.append((callable(getattr(mod, fn, None)), f"FUNCTION::{fn}", fn))

    fail = [f for f in findings if not f[0]]
    return {
        "audit_status": "STEP_R24_0_READ_ONLY_EXCHANGE_ADAPTER_BOUNDARY_AUDIT_COMPLETED",
        "audit_decision": "STEP_R24_0_AUDIT_PASS" if not fail else "STEP_R24_0_AUDIT_FAIL",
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
        "audit_status","audit_decision","overall_status","finding_count","pass_count","fail_count",
        "api_key_input_allowed","private_endpoint_used","signed_request_used","order_endpoint_used",
        "real_order_request_created","real_order_submitted","live_trading_enabled","blocker_summary",
    ]:
        print(f"{key}={report[key]}")

if __name__ == "__main__":
    main()
