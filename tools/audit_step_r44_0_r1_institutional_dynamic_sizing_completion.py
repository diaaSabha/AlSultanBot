from __future__ import annotations
import ast
import importlib
from pathlib import Path

PY_FILES = [
    Path("data/institutional_dynamic_sizing_engine_completion_pack.py"),
    Path("tools/audit_step_r44_0_r1_institutional_dynamic_sizing_completion.py"),
    Path("tests/test_institutional_dynamic_sizing_engine_completion_pack.py"),
]
DOC_FILES = [
    Path("docs/INSTITUTIONAL_DYNAMIC_SIZING_ENGINE_COMPLETION_PACK.md"),
    Path("STEP_R44_0_R1_INSTALL_AND_RUN.md"),
]
FALSE_FLAGS = [
    "candidate_policy_runtime_activated","candidate_policy_runtime_published","capital_runtime_change_allowed",
    "private_runtime_activation_allowed","real_runtime_activation_allowed","live_activation_allowed",
    "real_credentials_loaded","api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used",
    "private_endpoints_allowed","signed_request_builder_created","signed_request_used","signed_requests_allowed",
    "read_only_account_endpoint_executed","order_endpoint_used","order_endpoint_allowed","real_order_request_created",
    "real_order_submitted","live_trading_enabled","runtime_publish_allowed","config_write_allowed",
]
TRUE_FLAGS = [
    "r44_0_draft_cleaned_and_not_used_as_baseline","institutional_dynamic_sizing_engine_completion_created",
    "nav_total_equity_source_from_paper_wallet_created","fractional_risk_capped_kelly_created","atr_stop_distance_created",
    "volatility_scaled_position_size_created","real_correlation_matrix_from_returns_created",
    "open_position_correlation_penalty_created","official_market_state_regime_adapter_created",
    "liquidity_ceiling_from_adv_created","cost_floor_minimum_viable_position_created",
    "break_even_return_per_symbol_created","expected_move_vs_required_move_gate_created",
    "final_trade_skip_watch_decision_created","pipeline_class_based_architecture_created",
    "fixed_micro_sizing_rejected_as_runtime_policy","paper_runtime_only","public_live_data_evidence_only",
    "shadow_validation_only","no_runtime_activation",
]
REQUIRED_TEXT = [
    "class PaperWalletNAVSource",
    "class CoreRiskFractionalKellyLayer",
    "class ATRStopDistanceLayer",
    "class VolatilityScaledPositionSizingLayer",
    "class CorrelationMatrixEngine",
    "class OpenPositionCorrelationPenaltyGuard",
    "class OfficialMarketStateRegimeAdapter",
    "class MarketStateRegimeMultiplierLayer",
    "class LiquidityCeilingADVLayer",
    "class CostFloorMinimumViablePositionLayer",
    "class FinalTradeSkipWatchDecisionLayer",
    "Risk Amount = Total Equity * Risk %",
    "Minimum Viable Position = Minimum Net Edge / (Expected Return Rate - Variable Cost Rate)",
]
FORBIDDEN = ["/api/v3/order","/api/v3/account","/sapi/","/fapi/","hmac.new","client.create_order","futures_create_order","SIGNED"]
TESTS = [
    "test_all_required_professional_layers_exist",
    "test_nav_must_load_from_paper_wallet",
    "test_real_correlation_matrix_from_returns_created",
    "test_expected_move_vs_required_move_skip_logic",
    "test_ready_with_public_network_and_wallet_source",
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
    for item in REQUIRED_TEXT:
        findings.append((item in module_text, f"REQUIRED_TEXT::{item}", str(PY_FILES[0])))
    for item in FORBIDDEN:
        findings.append((item not in module_text, f"FORBIDDEN_RUNTIME::{item}", str(PY_FILES[0])))
    for item in TESTS:
        findings.append((item in test_text, f"TEST::{item}", str(PY_FILES[2])))
    try:
        mod = importlib.import_module("data.institutional_dynamic_sizing_engine_completion_pack")
        findings.append((True, "IMPORT_MODULE", "ok"))
    except Exception as exc:
        mod = None
        findings.append((False, f"IMPORT_MODULE::{type(exc).__name__}", str(exc)))
    if mod is not None:
        findings.append((getattr(mod, "VERSION", "") == "0.45.7.42-r44.0-r1", "VERSION_SYNC", getattr(mod, "VERSION", "")))
        flags = getattr(mod, "FLAGS", {})
        for key in FALSE_FLAGS:
            findings.append((flags.get(key) is False, f"FLAG_FALSE::{key}", str(flags.get(key))))
        for key in TRUE_FLAGS:
            findings.append((flags.get(key) is True, f"FLAG_TRUE::{key}", str(flags.get(key))))
    failed = [x for x in findings if not x[0]]
    return {
        "audit_status": "STEP_R44_0_R1_INSTITUTIONAL_DYNAMIC_SIZING_COMPLETION_AUDIT_COMPLETED",
        "audit_decision": "STEP_R44_0_R1_AUDIT_PASS" if not failed else "STEP_R44_0_R1_AUDIT_FAIL",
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
