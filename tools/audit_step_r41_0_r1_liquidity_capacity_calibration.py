from __future__ import annotations

import ast
import importlib
from pathlib import Path

PY_FILES = [
    Path("data/liquidity_capacity_calibration_sizing_gate_repair.py"),
    Path("tools/audit_step_r41_0_r1_liquidity_capacity_calibration.py"),
    Path("tests/test_liquidity_capacity_calibration_sizing_gate_repair.py"),
]
DOC_FILES = [
    Path("docs/LIQUIDITY_CAPACITY_CALIBRATION_SIZING_GATE_REPAIR.md"),
    Path("STEP_R41_0_R1_INSTALL_AND_RUN.md"),
]

REQUIRED_FALSE_FLAGS = [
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
REQUIRED_TRUE_FLAGS = [
    "mega_step_created",
    "liquidity_capacity_calibration_created",
    "sizing_gate_repair_created",
    "watch_micro_mini_normal_tiers_created",
    "symbol_liquidity_gate_decoupled_from_capital_scaling",
    "conditional_scaling_scenarios_created",
    "micro_tier_allowed_for_thin_symbols",
    "normal_tier_requires_deeper_liquidity",
    "paper_runtime_only",
    "public_live_data_evidence_only",
    "public_network_requests_limited_to_market_data",
]
FORBIDDEN_RUNTIME_TEXT = [
    "/api/v3/order",
    "/api/v3/account",
    "/sapi/",
    "/fapi/",
    "hmac.new",
    "client.create_order",
    "futures_create_order",
]
REQUIRED_TEXT = [
    "/api/v3/klines",
    "WATCH",
    "MICRO",
    "MINI",
    "NORMAL",
    "build_conditional_scaling_scenarios",
]
REQUIRED_TESTS = [
    "test_offline_mode_holds_without_live_public_liquidity",
    "test_ready_with_valid_sources_and_public_liquidity",
    "test_liquidity_gate_is_tier_aware",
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
    for token in REQUIRED_TEXT:
        findings.append((token in module_text, f"REQUIRED_TEXT::{token}", str(PY_FILES[0])))
    for token in REQUIRED_TESTS:
        findings.append((token in test_text, f"TEST::{token}", str(PY_FILES[2])))
    try:
        mod = importlib.import_module("data.liquidity_capacity_calibration_sizing_gate_repair")
        findings.append((True, "IMPORT_MODULE", "data.liquidity_capacity_calibration_sizing_gate_repair"))
    except Exception as exc:
        mod = None
        findings.append((False, f"IMPORT_MODULE::{type(exc).__name__}", str(exc)))
    if mod is not None:
        findings.append((getattr(mod, "VERSION", "") == "0.45.7.39-r41.0-r1", "VERSION_SYNC", getattr(mod, "VERSION", "")))
        flags = getattr(mod, "FLAGS", {})
        for key in REQUIRED_FALSE_FLAGS:
            findings.append((flags.get(key) is False, f"FLAG_FALSE::{key}", str(flags.get(key))))
        for key in REQUIRED_TRUE_FLAGS:
            findings.append((flags.get(key) is True, f"FLAG_TRUE::{key}", str(flags.get(key))))
        for fn in [
            "build_liquidity_calibration","build_regime_sizing_repair","build_conditional_scaling_scenarios",
            "build_gate_repair_review","build_gates","build_operator_decisions","build_blockers",
            "run_liquidity_capacity_calibration_sizing_gate_repair",
        ]:
            findings.append((callable(getattr(mod, fn, None)), f"FUNCTION::{fn}", fn))
    fail = [f for f in findings if not f[0]]
    return {
        "audit_status": "STEP_R41_0_R1_LIQUIDITY_CAPACITY_CALIBRATION_AUDIT_COMPLETED",
        "audit_decision": "STEP_R41_0_R1_AUDIT_PASS" if not fail else "STEP_R41_0_R1_AUDIT_FAIL",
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
