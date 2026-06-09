from __future__ import annotations

import ast
import importlib
from pathlib import Path

PY_FILES = [
    Path("data/win_rate_overfit_boundary_stability_attribution_acceptance_review.py"),
    Path("tools/audit_step_r31_0_r1_win_rate_boundary_acceptance.py"),
    Path("tests/test_win_rate_overfit_boundary_stability_attribution_acceptance_review.py"),
]
DOC_FILES = [
    Path("docs/WIN_RATE_OVERFIT_BOUNDARY_STABILITY_ATTRIBUTION_ACCEPTANCE_REVIEW.md"),
    Path("STEP_R31_0_R1_INSTALL_AND_RUN.md"),
]

REQUIRED_FALSE_FLAGS = [
    "rollback_execution_created",
    "rollback_execution_allowed",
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
    "win_rate_boundary_acceptance_review_created",
    "public_live_data_only",
    "paper_runtime_only",
    "default_paper_exit_policy_active",
    "win_rate_tolerance_band_created",
    "conditional_acceptance_created",
    "symbol_concentration_analysis_created",
    "window_concentration_analysis_created",
    "profit_distribution_analysis_created",
    "rollback_guard_review_created",
    "dashboard_acceptance_status_created",
    "operator_review_required_before_any_next_activation",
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
]

REQUIRED_TESTS = [
    "test_offline_mode_holds_without_live_public_network",
    "test_holds_when_r31_source_missing",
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
    findings.append(("/api/v3/klines" in module_text, "PUBLIC_KLINES_ENDPOINT_PRESENT", str(PY_FILES[0])))

    for token in REQUIRED_TESTS:
        findings.append((token in test_text, f"TEST::{token}", str(PY_FILES[2])))

    try:
        mod = importlib.import_module("data.win_rate_overfit_boundary_stability_attribution_acceptance_review")
        findings.append((True, "IMPORT_MODULE", "data.win_rate_overfit_boundary_stability_attribution_acceptance_review"))
    except Exception as exc:
        mod = None
        findings.append((False, f"IMPORT_MODULE::{type(exc).__name__}", str(exc)))

    if mod is not None:
        findings.append((getattr(mod, "VERSION", "") == "0.45.7.29-r31.0-r1", "VERSION_SYNC", getattr(mod, "VERSION", "")))
        findings.append((getattr(mod, "POLICY_ID", "") == "BREATHING_ROOM_TRAILING_CANDIDATE_R27_R2", "POLICY_ID_SYNC", getattr(mod, "POLICY_ID", "")))
        flags = getattr(mod, "FLAGS", {})
        findings.append((isinstance(flags, dict), "FLAGS_DICT_PRESENT", "FLAGS"))
        for key in REQUIRED_FALSE_FLAGS:
            findings.append((flags.get(key) is False, f"FLAG_FALSE::{key}", str(flags.get(key))))
        for key in REQUIRED_TRUE_FLAGS:
            findings.append((flags.get(key) is True, f"FLAG_TRUE::{key}", str(flags.get(key))))
        for fn in [
            "fetch_live_public_klines",
            "build_sessions",
            "build_trades",
            "summarize_performance",
            "build_symbol_concentration",
            "build_window_concentration",
            "build_acceptance_rules",
            "build_rollback_review",
            "run_win_rate_overfit_boundary_stability_attribution_acceptance_review",
            "run_default_win_rate_overfit_boundary_stability_attribution_acceptance_review",
        ]:
            findings.append((callable(getattr(mod, fn, None)), f"FUNCTION::{fn}", fn))

    fail = [f for f in findings if not f[0]]
    return {
        "audit_status": "STEP_R31_0_R1_WIN_RATE_BOUNDARY_ACCEPTANCE_AUDIT_COMPLETED",
        "audit_decision": "STEP_R31_0_R1_AUDIT_PASS" if not fail else "STEP_R31_0_R1_AUDIT_FAIL",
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
