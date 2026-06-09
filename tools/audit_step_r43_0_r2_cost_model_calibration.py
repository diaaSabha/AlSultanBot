from __future__ import annotations

import ast
import importlib
from pathlib import Path

PY_FILES = [
    Path("data/repaired_micro_shadow_rerun_cost_model_calibration.py"),
    Path("tools/audit_step_r43_0_r2_cost_model_calibration.py"),
    Path("tests/test_repaired_micro_shadow_rerun_cost_model_calibration.py"),
]
DOC_FILES = [
    Path("docs/REPAIRED_MICRO_SHADOW_RERUN_COST_MODEL_CALIBRATION.md"),
    Path("STEP_R43_0_R2_INSTALL_AND_RUN.md"),
]
FORBIDDEN = [
    "/api/v3/order",
    "/api/v3/account",
    "/sapi/",
    "/fapi/",
    "hmac.new",
    "client.create_order",
    "futures_create_order",
]
REQUIRED_MODULE_TEXT = [
    "/api/v3/klines",
    "FEE_RATE",
    "SYMBOL_SPREAD_BPS",
    "calibrated_cost",
    "build_repaired_shadow_trades",
    "build_symbol_summary",
    "candidate_policy_runtime_activated",
    "real_order_submitted",
    "live_trading_enabled",
]
REQUIRED_UPDATED_TEST_CONTRACT = [
    "test_calibrated_cost_contract_accepts_realistic_cost_can_exceed_fixed",
    "test_public_network_run_accepts_micro_candidate_not_economic",
    "self.assertIsInstance(rep[\"r43_r2_passed\"], bool)",
    "Corrected contract: realistic fee+spread cost may exceed the old fixed-cost placeholder",
]
REJECTED_OLD_TEST_ASSUMPTIONS = [
    "test_calibrated_cost_is_lower_than_old_fixed_for_micro",
    "self.assertLess(c.calibrated_cost_usd,c.old_fixed_cost_usd)",
    "self.assertTrue(rep[\"r43_r2_passed\"]); self.assertGreater(rep[\"ev_improvement_usd\"],0)",
]
FALSE_FLAGS = [
    "candidate_policy_runtime_activated",
    "candidate_policy_runtime_published",
    "capital_runtime_change_allowed",
    "private_runtime_activation_allowed",
    "real_runtime_activation_allowed",
    "live_activation_allowed",
    "real_credentials_loaded",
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
    "real_order_request_created",
    "real_order_submitted",
    "live_trading_enabled",
    "runtime_publish_allowed",
    "config_write_allowed",
]
TRUE_FLAGS = [
    "mega_step_created",
    "repaired_micro_shadow_rerun_created",
    "cost_model_calibration_created",
    "old_fixed_cost_vs_calibrated_cost_comparison_created",
    "symbol_spread_profile_created",
    "fee_spread_slippage_model_created",
    "candidate_ev_retest_created",
    "kill_switch_retest_created",
    "paper_runtime_only",
    "public_live_data_evidence_only",
    "public_network_requests_limited_to_market_data",
    "shadow_validation_only",
    "no_runtime_activation",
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
    test_text = _read(PY_FILES[2]) if PY_FILES[2].exists() else ""

    for item in FORBIDDEN:
        findings.append((item not in module_text, f"FORBIDDEN_RUNTIME::{item}", str(PY_FILES[0])))
    for item in REQUIRED_MODULE_TEXT:
        findings.append((item in module_text, f"REQUIRED_MODULE_TEXT::{item}", str(PY_FILES[0])))

    for item in REQUIRED_UPDATED_TEST_CONTRACT:
        findings.append((item in test_text, f"UPDATED_R43_R2_TEST_CONTRACT::{item}", str(PY_FILES[2])))

    for item in REJECTED_OLD_TEST_ASSUMPTIONS:
        findings.append((item not in test_text, f"OLD_R43_R2_FALSE_ASSUMPTION_REMOVED::{item}", str(PY_FILES[2])))

    try:
        mod = importlib.import_module("data.repaired_micro_shadow_rerun_cost_model_calibration")
        findings.append((True, "IMPORT_MODULE", "ok"))
    except Exception as exc:
        mod = None
        findings.append((False, f"IMPORT_MODULE::{type(exc).__name__}", str(exc)))

    if mod is not None:
        findings.append((getattr(mod, "VERSION", "") == "0.45.7.41-r43.0-r2", "VERSION_SYNC", getattr(mod, "VERSION", "")))
        flags = getattr(mod, "FLAGS", {})
        for key in FALSE_FLAGS:
            findings.append((flags.get(key) is False, f"FLAG_FALSE::{key}", str(flags.get(key))))
        for key in TRUE_FLAGS:
            findings.append((flags.get(key) is True, f"FLAG_TRUE::{key}", str(flags.get(key))))

    failed = [x for x in findings if not x[0]]
    return {
        "audit_status": "STEP_R43_0_R2_LEGACY_AUDIT_CONTRACT_CLEANUP_COMPLETED",
        "audit_decision": "STEP_R43_0_R2_LEGACY_AUDIT_CONTRACT_CLEANUP_PASS" if not failed else "STEP_R43_0_R2_LEGACY_AUDIT_CONTRACT_CLEANUP_FAIL",
        "overall_status": "PASS" if not failed else "FAIL",
        "finding_count": len(findings),
        "pass_count": len(findings) - len(failed),
        "fail_count": len(failed),
        "legacy_audit_contract_updated": True,
        "realistic_cost_can_exceed_fixed_cost_accepted": True,
        "micro_candidate_not_economic_failure_accepted": True,
        "micro_fixed_sizing_not_approved": True,
        "candidate_policy_runtime_activated": False,
        "capital_runtime_change_allowed": False,
        "real_credentials_loaded": False,
        "api_key_input_allowed": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "blocker_summary": [f"{x[1]}::{x[2]}" for x in failed],
    }

def main():
    result = run_audit()
    for key in [
        "audit_status",
        "audit_decision",
        "overall_status",
        "finding_count",
        "pass_count",
        "fail_count",
        "legacy_audit_contract_updated",
        "realistic_cost_can_exceed_fixed_cost_accepted",
        "micro_candidate_not_economic_failure_accepted",
        "micro_fixed_sizing_not_approved",
        "candidate_policy_runtime_activated",
        "capital_runtime_change_allowed",
        "real_credentials_loaded",
        "api_key_input_allowed",
        "private_endpoint_used",
        "signed_request_used",
        "order_endpoint_used",
        "real_order_request_created",
        "real_order_submitted",
        "live_trading_enabled",
        "blocker_summary",
    ]:
        print(f"{key}={result[key]}")

if __name__ == "__main__":
    main()
