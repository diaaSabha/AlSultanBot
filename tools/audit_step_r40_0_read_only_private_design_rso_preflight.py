from __future__ import annotations

import ast
import importlib
from pathlib import Path

PY_FILES = [
    Path("data/read_only_private_design_contract_regime_policy_rso_preflight_hardening.py"),
    Path("tools/audit_step_r40_0_read_only_private_design_rso_preflight.py"),
    Path("tests/test_read_only_private_design_contract_regime_policy_rso_preflight_hardening.py"),
]
DOC_FILES = [
    Path("docs/READ_ONLY_PRIVATE_DESIGN_CONTRACT_REGIME_POLICY_RSO_PREFLIGHT_HARDENING.md"),
    Path("STEP_R40_0_INSTALL_AND_RUN.md"),
]

REQUIRED_FALSE_FLAGS = [
    "read_only_private_runtime_activation_allowed",
    "private_runtime_activation_allowed",
    "real_runtime_activation_allowed",
    "live_activation_allowed",
    "real_credentials_loaded",
    "credential_vault_activated",
    "api_key_required",
    "api_key_input_allowed",
    "api_key_loaded",
    "private_endpoint_used",
    "private_endpoints_allowed",
    "private_endpoint_runtime_enabled",
    "signed_request_builder_created",
    "signed_request_used",
    "signed_requests_allowed",
    "signed_request_runtime_enabled",
    "read_only_account_endpoint_executed",
    "read_only_account_endpoint_allowed_now",
    "order_endpoint_used",
    "order_endpoint_allowed",
    "order_endpoint_runtime_enabled",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading_enabled",
    "runtime_publish_allowed",
    "config_write_allowed",
]
REQUIRED_TRUE_FLAGS = [
    "mega_step_created",
    "read_only_private_design_contract_created",
    "credential_contract_created",
    "read_only_private_adapter_contract_created",
    "no_signed_request_runtime_contract_created",
    "no_order_endpoint_contract_created",
    "operator_approval_contract_created",
    "risk_engine_final_authority_contract_created",
    "regime_specific_policy_review_created",
    "failed_regime_policy_action_created",
    "rso_dependency_preflight_created",
    "rso_checkpoint_order_hardening_created",
    "artifact_dependency_manifest_hardened",
    "architecture_review_only",
    "design_review_only",
    "public_live_data_evidence_only",
    "paper_runtime_evidence_only",
    "paper_runtime_only",
    "read_only_private_design_allowed",
]
FORBIDDEN_RUNTIME_TEXT = [
    "urllib.request.urlopen",
    "/api/v3/klines",
    "/api/v3/order",
    "/api/v3/account",
    "/sapi/",
    "/fapi/",
    "hmac.new",
    "client.create_order",
    "futures_create_order",
]
REQUIRED_TESTS = [
    "test_ready_with_valid_r39_source",
    "test_holds_when_r39_missing",
    "test_failed_regime_gets_policy_action",
    "test_rso_preflight_rules_are_created",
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
    for token in FORBIDDEN_RUNTIME_TEXT:
        findings.append((token not in module_text, f"FORBIDDEN_RUNTIME::{token}", str(PY_FILES[0])))
    for token in REQUIRED_TESTS:
        findings.append((token in test_text, f"TEST::{token}", str(PY_FILES[2])))
    try:
        mod = importlib.import_module("data.read_only_private_design_contract_regime_policy_rso_preflight_hardening")
        findings.append((True, "IMPORT_MODULE", "data.read_only_private_design_contract_regime_policy_rso_preflight_hardening"))
    except Exception as exc:
        mod = None
        findings.append((False, f"IMPORT_MODULE::{type(exc).__name__}", str(exc)))
    if mod is not None:
        findings.append((getattr(mod, "VERSION", "") == "0.45.7.38-r40.0", "VERSION_SYNC", getattr(mod, "VERSION", "")))
        flags = getattr(mod, "FLAGS", {})
        for key in REQUIRED_FALSE_FLAGS:
            findings.append((flags.get(key) is False, f"FLAG_FALSE::{key}", str(flags.get(key))))
        for key in REQUIRED_TRUE_FLAGS:
            findings.append((flags.get(key) is True, f"FLAG_TRUE::{key}", str(flags.get(key))))
        for fn in [
            "build_read_only_private_design_contracts","build_regime_specific_policy_review","build_rso_preflight_rules",
            "build_checkpoint_order_rules","build_gates","build_operator_decisions","build_blockers",
            "run_read_only_private_design_contract_regime_policy_rso_preflight_hardening",
        ]:
            findings.append((callable(getattr(mod, fn, None)), f"FUNCTION::{fn}", fn))
    fail = [f for f in findings if not f[0]]
    return {
        "audit_status": "STEP_R40_0_READ_ONLY_PRIVATE_DESIGN_RSO_PREFLIGHT_AUDIT_COMPLETED",
        "audit_decision": "STEP_R40_0_AUDIT_PASS" if not fail else "STEP_R40_0_AUDIT_FAIL",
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
