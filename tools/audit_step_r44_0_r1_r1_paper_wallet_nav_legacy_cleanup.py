from __future__ import annotations
import ast
import importlib
from pathlib import Path

PY_FILES = [
    Path("data/paper_wallet_nav_source_legacy_r43_r2_test_contract_cleanup.py"),
    Path("tools/audit_step_r44_0_r1_r1_paper_wallet_nav_legacy_cleanup.py"),
    Path("tests/test_paper_wallet_nav_source_legacy_r43_r2_test_contract_cleanup.py"),
    Path("tests/test_repaired_micro_shadow_rerun_cost_model_calibration.py"),
]
DOC_FILES = [
    Path("docs/PAPER_WALLET_NAV_SOURCE_LEGACY_R43_R2_TEST_CONTRACT_CLEANUP.md"),
    Path("STEP_R44_0_R1_R1_INSTALL_AND_RUN.md"),
]
REQUIRED = [
    "class WalletSourceRow",
    "create_or_repair_paper_wallet_nav_source",
    "legacy_r43_r2_test_contract_cleanup_created",
    "r43_r2_realistic_cost_can_exceed_fixed_cost_accepted",
    "r43_r2_failure_on_micro_not_economic_accepted",
]
UPDATED_R43_TEST_REQUIRED = [
    "test_calibrated_cost_contract_accepts_realistic_cost_can_exceed_fixed",
    "test_public_network_run_accepts_micro_candidate_not_economic",
    "self.assertIsInstance(rep[\"r43_r2_passed\"], bool)",
]
FORBIDDEN = ["/api/v3/order","/api/v3/account","/sapi/","/fapi/","hmac.new","client.create_order","futures_create_order"]
FALSE_FLAGS = [
    "candidate_policy_runtime_activated","candidate_policy_runtime_published","capital_runtime_change_allowed",
    "private_runtime_activation_allowed","real_runtime_activation_allowed","live_activation_allowed",
    "real_credentials_loaded","api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used",
    "private_endpoints_allowed","signed_request_builder_created","signed_request_used","signed_requests_allowed",
    "order_endpoint_used","order_endpoint_allowed","real_order_request_created","real_order_submitted",
    "live_trading_enabled","runtime_publish_allowed","config_write_allowed",
]
TRUE_FLAGS = [
    "paper_wallet_nav_source_created","paper_wallet_nav_source_repair_created",
    "legacy_r43_r2_test_contract_cleanup_created","r43_r2_micro_fixed_cost_false_assumption_removed",
    "r43_r2_realistic_cost_can_exceed_fixed_cost_accepted","r43_r2_failure_on_micro_not_economic_accepted",
    "r44_r1_nav_gate_repair_created","paper_runtime_only","shadow_validation_only","no_runtime_activation",
]

def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")

def _parse(path: Path) -> bool:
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
            findings.append((_parse(path), "AST_PARSE", str(path)))
    module_text = _read(PY_FILES[0]) if PY_FILES[0].exists() else ""
    r43_test_text = _read(PY_FILES[3]) if PY_FILES[3].exists() else ""
    for item in REQUIRED:
        findings.append((item in module_text, f"REQUIRED_TEXT::{item}", str(PY_FILES[0])))
    for item in UPDATED_R43_TEST_REQUIRED:
        findings.append((item in r43_test_text, f"UPDATED_R43_TEST::{item}", str(PY_FILES[3])))
    for item in FORBIDDEN:
        findings.append((item not in module_text, f"FORBIDDEN_RUNTIME::{item}", str(PY_FILES[0])))
    try:
        mod = importlib.import_module("data.paper_wallet_nav_source_legacy_r43_r2_test_contract_cleanup")
        findings.append((True, "IMPORT_MODULE", "ok"))
    except Exception as exc:
        mod = None
        findings.append((False, f"IMPORT_MODULE::{type(exc).__name__}", str(exc)))
    if mod:
        findings.append((getattr(mod, "VERSION", "") == "0.45.7.42-r44.0-r1-r1", "VERSION_SYNC", getattr(mod, "VERSION", "")))
        flags = getattr(mod, "FLAGS", {})
        for key in FALSE_FLAGS:
            findings.append((flags.get(key) is False, f"FLAG_FALSE::{key}", str(flags.get(key))))
        for key in TRUE_FLAGS:
            findings.append((flags.get(key) is True, f"FLAG_TRUE::{key}", str(flags.get(key))))
    failed = [x for x in findings if not x[0]]
    return {
        "audit_status": "STEP_R44_0_R1_R1_PAPER_WALLET_NAV_LEGACY_CLEANUP_AUDIT_COMPLETED",
        "audit_decision": "STEP_R44_0_R1_R1_AUDIT_PASS" if not failed else "STEP_R44_0_R1_R1_AUDIT_FAIL",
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
        "order_endpoint_used","real_order_request_created","real_order_submitted","live_trading_enabled",
        "blocker_summary",
    ]:
        print(f"{key}={result[key]}")

if __name__ == "__main__":
    main()
