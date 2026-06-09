from __future__ import annotations

import ast
import importlib
from pathlib import Path

PY_FILES = [
    Path("data/calibrated_candidate_paper_policy_commit_live_public_validation_runtime_readiness.py"),
    Path("tools/audit_step_r33_0_mega_policy_commit_runtime_readiness.py"),
    Path("tests/test_calibrated_candidate_paper_policy_commit_live_public_validation_runtime_readiness.py"),
]
DOC_FILES = [
    Path("docs/CALIBRATED_CANDIDATE_PAPER_POLICY_COMMIT_LIVE_PUBLIC_VALIDATION_RUNTIME_READINESS.md"),
    Path("STEP_R33_0_INSTALL_AND_RUN.md"),
]

REQUIRED_FALSE_FLAGS = [
    "candidate_activation_allowed_now",
    "candidate_live_activation_allowed",
    "default_policy_change_applied",
    "runtime_policy_change_applied",
    "source_commit_allowed_now",
    "real_credentials_loaded",
    "api_key_required",
    "api_key_input_allowed",
    "api_key_loaded",
    "private_endpoint_used",
    "signed_request_used",
    "order_endpoint_used",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading_enabled",
    "runtime_publish_allowed",
    "config_write_allowed",
]
REQUIRED_TRUE_FLAGS = [
    "mega_step_created",
    "source_commit_verification_created",
    "default_paper_policy_commit_review_created",
    "live_public_multi_window_validation_created",
    "controlled_default_paper_runtime_readiness_created",
    "rollback_guard_created",
    "dashboard_operator_status_created",
    "public_live_data_only",
    "paper_runtime_only",
    "candidate_committed_for_default_paper_policy_review",
    "candidate_default_paper_runtime_ready_candidate",
    "operator_review_required_before_activation",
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
    "test_holds_when_source_missing",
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
        mod = importlib.import_module("data.calibrated_candidate_paper_policy_commit_live_public_validation_runtime_readiness")
        findings.append((True, "IMPORT_MODULE", "data.calibrated_candidate_paper_policy_commit_live_public_validation_runtime_readiness"))
    except Exception as exc:
        mod = None
        findings.append((False, f"IMPORT_MODULE::{type(exc).__name__}", str(exc)))
    if mod is not None:
        findings.append((getattr(mod, "VERSION", "") == "0.45.7.31-r33.0", "VERSION_SYNC", getattr(mod, "VERSION", "")))
        flags = getattr(mod, "FLAGS", {})
        for key in REQUIRED_FALSE_FLAGS:
            findings.append((flags.get(key) is False, f"FLAG_FALSE::{key}", str(flags.get(key))))
        for key in REQUIRED_TRUE_FLAGS:
            findings.append((flags.get(key) is True, f"FLAG_TRUE::{key}", str(flags.get(key))))
        candidate = getattr(mod, "CANDIDATE", {})
        findings.append((candidate.get("candidate_id") == "R32R2R1-CAL-0003", "CANDIDATE_ID", str(candidate.get("candidate_id"))))
        for fn in [
            "fetch_live_public_klines","build_sessions","build_trades","summarize_runtime",
            "build_window_validation","build_symbol_validation","build_gates","build_rollback",
            "run_calibrated_candidate_paper_policy_commit_live_public_validation_runtime_readiness",
        ]:
            findings.append((callable(getattr(mod, fn, None)), f"FUNCTION::{fn}", fn))
    fail = [f for f in findings if not f[0]]
    return {
        "audit_status": "STEP_R33_0_MEGA_POLICY_COMMIT_RUNTIME_READINESS_AUDIT_COMPLETED",
        "audit_decision": "STEP_R33_0_AUDIT_PASS" if not fail else "STEP_R33_0_AUDIT_FAIL",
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
