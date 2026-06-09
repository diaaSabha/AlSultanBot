from __future__ import annotations
import ast
import importlib
from pathlib import Path

PY_FILES = [
    Path("data/dynamic_sizing_shadow_validation_trade_eligibility_diagnostics.py"),
    Path("tools/audit_step_r44_1_dynamic_sizing_diagnostics.py"),
    Path("tests/test_dynamic_sizing_shadow_validation_trade_eligibility_diagnostics.py"),
]
DOC_FILES = [
    Path("docs/DYNAMIC_SIZING_SHADOW_VALIDATION_TRADE_ELIGIBILITY_DIAGNOSTICS.md"),
    Path("STEP_R44_1_INSTALL_AND_RUN.md"),
]
REQUIRED = [
    "class EligibilityDiagnosticRow",
    "class SymbolLiveEvidenceRow",
    "class BlockerSummaryRow",
    "class CalibrationMapRow",
    "build_diagnostics",
    "expected_move_gap_percent",
    "MINIMUM_VIABLE_POSITION",
    "EXPECTED_MOVE_BREAK_EVEN",
    "trade_eligibility_diagnostics_created",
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
    "dynamic_sizing_shadow_validation_created","trade_eligibility_diagnostics_created",
    "skip_reason_attribution_created","kelly_eligibility_diagnostic_created","atr_stop_distance_diagnostic_created",
    "volatility_sizing_diagnostic_created","correlation_penalty_diagnostic_created","regime_multiplier_diagnostic_created",
    "liquidity_ceiling_diagnostic_created","cost_floor_minimum_viable_position_diagnostic_created",
    "break_even_return_diagnostic_created","expected_move_vs_required_move_diagnostic_created",
    "trade_watch_skip_shadow_validation_created","eligibility_calibration_map_created",
    "paper_runtime_only","public_live_data_evidence_only","shadow_validation_only","diagnostic_only",
]
TESTS = [
    "test_diagnostics_classify_expected_move_break_even",
    "test_ready_with_public_network_and_r44_r1_source",
    "test_offline_mode_blocks_network",
    "test_no_credentials_private_signed_orders_live",
    "test_audit_passes",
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
    for item in REQUIRED:
        findings.append((item in module_text, f"REQUIRED_TEXT::{item}", str(PY_FILES[0])))
    for item in FORBIDDEN:
        findings.append((item not in module_text, f"FORBIDDEN_RUNTIME::{item}", str(PY_FILES[0])))
    for item in TESTS:
        findings.append((item in test_text, f"TEST::{item}", str(PY_FILES[2])))
    try:
        mod = importlib.import_module("data.dynamic_sizing_shadow_validation_trade_eligibility_diagnostics")
        findings.append((True, "IMPORT_MODULE", "ok"))
    except Exception as exc:
        mod = None
        findings.append((False, f"IMPORT_MODULE::{type(exc).__name__}", str(exc)))
    if mod:
        findings.append((getattr(mod, "VERSION", "") == "0.45.7.43-r44.1", "VERSION_SYNC", getattr(mod, "VERSION", "")))
        flags = getattr(mod, "FLAGS", {})
        for key in FALSE_FLAGS:
            findings.append((flags.get(key) is False, f"FLAG_FALSE::{key}", str(flags.get(key))))
        for key in TRUE_FLAGS:
            findings.append((flags.get(key) is True, f"FLAG_TRUE::{key}", str(flags.get(key))))
    failed = [x for x in findings if not x[0]]
    return {
        "audit_status": "STEP_R44_1_DYNAMIC_SIZING_DIAGNOSTICS_AUDIT_COMPLETED",
        "audit_decision": "STEP_R44_1_AUDIT_PASS" if not failed else "STEP_R44_1_AUDIT_FAIL",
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
