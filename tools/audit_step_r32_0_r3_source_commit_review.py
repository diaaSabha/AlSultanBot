from __future__ import annotations

import ast
import importlib
from pathlib import Path

PY_FILES = [
    Path("data/calibrated_repair_candidate_source_commit_review.py"),
    Path("tools/audit_step_r32_0_r3_source_commit_review.py"),
    Path("tests/test_calibrated_repair_candidate_source_commit_review.py"),
]
DOC_FILES = [
    Path("docs/CALIBRATED_REPAIR_CANDIDATE_SOURCE_COMMIT_REVIEW.md"),
    Path("STEP_R32_0_R3_INSTALL_AND_RUN.md"),
]

REQUIRED_FALSE_FLAGS = [
    "calibrated_candidate_activation_allowed",
    "calibrated_candidate_default_policy_activation",
    "runtime_policy_change_applied",
    "default_policy_change_applied",
    "rollback_execution_created",
    "rollback_execution_allowed",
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
    "source_commit_review_created",
    "calibrated_candidate_source_commit_review_only",
    "public_live_data_only",
    "paper_runtime_only",
    "default_paper_exit_policy_active",
    "calibrated_candidate_source_committed",
    "source_commit_allowed_now",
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
    "/api/v3/klines",
    "/sapi/",
    "/fapi/",
    "urllib.request.urlopen",
]
REQUIRED_TESTS = [
    "test_holds_when_source_missing",
    "test_no_activation_or_policy_change",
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
        findings.append((token not in module_text, f"FORBIDDEN_RUNTIME_OR_ENDPOINT::{token}", str(PY_FILES[0])))
    for token in REQUIRED_TESTS:
        findings.append((token in test_text, f"TEST::{token}", str(PY_FILES[2])))
    try:
        mod = importlib.import_module("data.calibrated_repair_candidate_source_commit_review")
        findings.append((True, "IMPORT_MODULE", "data.calibrated_repair_candidate_source_commit_review"))
    except Exception as exc:
        mod = None
        findings.append((False, f"IMPORT_MODULE::{type(exc).__name__}", str(exc)))
    if mod is not None:
        findings.append((getattr(mod, "VERSION", "") == "0.45.7.30-r32.0-r3", "VERSION_SYNC", getattr(mod, "VERSION", "")))
        findings.append((getattr(mod, "POLICY_ID", "") == "BREATHING_ROOM_TRAILING_CANDIDATE_R27_R2", "POLICY_ID_SYNC", getattr(mod, "POLICY_ID", "")))
        flags = getattr(mod, "FLAGS", {})
        for key in REQUIRED_FALSE_FLAGS:
            findings.append((flags.get(key) is False, f"FLAG_FALSE::{key}", str(flags.get(key))))
        for key in REQUIRED_TRUE_FLAGS:
            findings.append((flags.get(key) is True, f"FLAG_TRUE::{key}", str(flags.get(key))))
        target = getattr(mod, "TARGET", {})
        findings.append((target.get("calibrated_candidate_id") == "R32R2R1-CAL-0003", "TARGET_CANDIDATE_ID", str(target.get("calibrated_candidate_id"))))
        for fn in [
            "build_source_commit_records",
            "build_lineage",
            "build_locks",
            "build_checks",
            "build_blockers",
            "run_calibrated_repair_candidate_source_commit_review",
        ]:
            findings.append((callable(getattr(mod, fn, None)), f"FUNCTION::{fn}", fn))
    fail = [f for f in findings if not f[0]]
    return {
        "audit_status": "STEP_R32_0_R3_SOURCE_COMMIT_REVIEW_AUDIT_COMPLETED",
        "audit_decision": "STEP_R32_0_R3_AUDIT_PASS" if not fail else "STEP_R32_0_R3_AUDIT_FAIL",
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
