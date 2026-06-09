from __future__ import annotations
import ast
import importlib
from pathlib import Path

PY_FILES = [
    Path("data/edge_exit_kelly_half_kelly_candidate_review.py"),
    Path("tools/audit_step_r45_0_edge_exit_kelly_half_kelly_review.py"),
    Path("tests/test_edge_exit_kelly_half_kelly_candidate_review.py"),
]
DOC_FILES = [
    Path("docs/EDGE_EXIT_KELLY_HALF_KELLY_CANDIDATE_REVIEW.md"),
    Path("STEP_R45_0_INSTALL_AND_RUN.md"),
]
REQUIRED = [
    "class EntryEdgeCandidateRow",
    "class ExitRMultipleCandidateRow",
    "class KellyRequalificationRow",
    "class HalfKellyCandidateRow",
    "range_position_filter_created",
    "momentum_reversal_filter_created",
    "hurst_choppiness_filter_created",
    "tp1_1_3r_review_created",
    "runner_extension_review_created",
    "half_kelly_candidate_not_runtime_policy",
    "next_risk_percent_increase_allowed",
]
FORBIDDEN = ["/api/v3/order","/api/v3/account","/sapi/","/fapi/","hmac.new","client.create_order","futures_create_order"]
FALSE_FLAGS = [
    "candidate_policy_runtime_activated","candidate_policy_runtime_published","capital_runtime_change_allowed",
    "risk_percent_increase_applied","kelly_parameter_published","half_kelly_runtime_activated",
    "private_runtime_activation_allowed","real_runtime_activation_allowed","live_activation_allowed",
    "real_credentials_loaded","api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used",
    "private_endpoints_allowed","signed_request_builder_created","signed_request_used","signed_requests_allowed",
    "order_endpoint_used","order_endpoint_allowed","real_order_request_created","real_order_submitted",
    "live_trading_enabled","runtime_publish_allowed","config_write_allowed",
]
TRUE_FLAGS = [
    "entry_edge_remediation_review_created","exit_r_multiple_improvement_review_created",
    "kelly_requalification_review_created","half_kelly_candidate_review_created","range_position_filter_created",
    "momentum_reversal_filter_created","hurst_choppiness_filter_created","regime_alignment_filter_created",
    "volume_confirmation_filter_created","tp1_1_3r_review_created","runner_extension_review_created",
    "early_exit_reduction_review_created","cost_adjusted_expectancy_recheck_created",
    "risk_increase_blocked_until_positive_kelly","half_kelly_candidate_not_runtime_policy",
    "paper_runtime_only","public_live_data_evidence_only","shadow_validation_only","diagnostic_only",
]
TESTS = [
    "test_review_builds_candidates_and_blocks_runtime",
    "test_ready_with_public_network_and_r44_2_source",
    "test_offline_mode_blocks_network",
    "test_no_credentials_private_signed_orders_live",
    "test_audit_passes",
]

def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")

def _parse(path: Path) -> bool:
    try:
        ast.parse(_read(path)); return True
    except SyntaxError:
        return False

def run_audit():
    findings = []
    for path in PY_FILES + DOC_FILES:
        findings.append((path.exists(), "FILE_EXISTS", str(path)))
    for path in PY_FILES:
        if path.exists():
            findings.append((_parse(path), "AST_PARSE", str(path)))
    module_text = _read(PY_FILES[0]) if PY_FILES[0].exists() else ""
    test_text = _read(PY_FILES[2]) if PY_FILES[2].exists() else ""
    for item in REQUIRED:
        findings.append((item in module_text, f"REQUIRED_TEXT::{item}", str(PY_FILES[0])))
    for item in FORBIDDEN:
        findings.append((item not in module_text, f"FORBIDDEN_RUNTIME::{item}", str(PY_FILES[0])))
    for item in TESTS:
        findings.append((item in test_text, f"TEST::{item}", str(PY_FILES[2])))
    try:
        mod = importlib.import_module("data.edge_exit_kelly_half_kelly_candidate_review")
        findings.append((True, "IMPORT_MODULE", "ok"))
    except Exception as exc:
        mod = None
        findings.append((False, f"IMPORT_MODULE::{type(exc).__name__}", str(exc)))
    if mod:
        findings.append((getattr(mod, "VERSION", "") == "0.45.7.45-r45.0", "VERSION_SYNC", getattr(mod, "VERSION", "")))
        flags = getattr(mod, "FLAGS", {})
        for key in FALSE_FLAGS:
            findings.append((flags.get(key) is False, f"FLAG_FALSE::{key}", str(flags.get(key))))
        for key in TRUE_FLAGS:
            findings.append((flags.get(key) is True, f"FLAG_TRUE::{key}", str(flags.get(key))))
    failed = [x for x in findings if not x[0]]
    return {
        "audit_status": "STEP_R45_0_EDGE_EXIT_KELLY_HALF_KELLY_REVIEW_AUDIT_COMPLETED",
        "audit_decision": "STEP_R45_0_AUDIT_PASS" if not failed else "STEP_R45_0_AUDIT_FAIL",
        "overall_status": "PASS" if not failed else "FAIL",
        "finding_count": len(findings),
        "pass_count": len(findings) - len(failed),
        "fail_count": len(failed),
        "blocker_summary": [f"{x[1]}::{x[2]}" for x in failed],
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
    result = run_audit()
    for key in [
        "audit_status","audit_decision","overall_status","finding_count","pass_count","fail_count",
        "real_credentials_loaded","api_key_input_allowed","private_endpoint_used","signed_request_used",
        "order_endpoint_used","real_order_request_created","real_order_submitted","live_trading_enabled","blocker_summary",
    ]:
        print(f"{key}={result[key]}")

if __name__ == "__main__":
    main()
