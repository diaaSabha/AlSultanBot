from __future__ import annotations
import ast, importlib
from pathlib import Path
PY_FILES=[Path("data/paper_runtime_shadow_validation_controlled_micro_sizing_candidate.py"),Path("tools/audit_step_r43_0_shadow_validation_micro_sizing.py"),Path("tests/test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate.py")]
DOC_FILES=[Path("docs/PAPER_RUNTIME_SHADOW_VALIDATION_CONTROLLED_MICRO_SIZING_CANDIDATE.md"),Path("STEP_R43_0_INSTALL_AND_RUN.md")]
REQUIRED_FALSE_FLAGS=["candidate_policy_runtime_activated","candidate_policy_runtime_published","capital_runtime_change_allowed","private_runtime_activation_allowed","real_runtime_activation_allowed","live_activation_allowed","real_credentials_loaded","api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used","private_endpoints_allowed","signed_request_builder_created","signed_request_used","signed_requests_allowed","read_only_account_endpoint_executed","order_endpoint_used","order_endpoint_allowed","real_order_request_created","real_order_submitted","live_trading_enabled","runtime_publish_allowed","config_write_allowed"]
REQUIRED_TRUE_FLAGS=["mega_step_created","paper_runtime_shadow_validation_created","candidate_vs_active_policy_comparison_created","shadow_trade_replay_created","kill_switch_shadow_review_created","rollback_shadow_review_created","ev_pnl_drawdown_comparison_created","symbol_concentration_review_created","paper_runtime_only","public_live_data_evidence_only","public_network_requests_limited_to_market_data","shadow_validation_only"]
FORBIDDEN=["/api/v3/order","/api/v3/account","/sapi/","/fapi/","hmac.new","client.create_order","futures_create_order"]
REQUIRED=["/api/v3/klines","build_shadow_trades","build_symbol_summaries","build_gates"]
TESTS=["test_ready_with_valid_r42_source","test_offline_mode_holds","test_no_credentials_private_signed_orders_live","test_audit_passes"]
def _read(p): return p.read_text(encoding="utf-8",errors="ignore")
def _parse(p):
    try: ast.parse(_read(p)); return True
    except SyntaxError: return False
def run_audit():
    f=[]
    for p in PY_FILES+DOC_FILES: f.append((p.exists(),"FILE_EXISTS",str(p)))
    for p in PY_FILES:
        if p.exists(): f.append((_parse(p),"AST_PARSE",str(p)))
    txt=_read(PY_FILES[0]) if PY_FILES[0].exists() else ""; t=_read(PY_FILES[2]) if PY_FILES[2].exists() else ""
    for x in FORBIDDEN: f.append((x not in txt,f"FORBIDDEN_RUNTIME::{x}",str(PY_FILES[0])))
    for x in REQUIRED: f.append((x in txt,f"REQUIRED_TEXT::{x}",str(PY_FILES[0])))
    for x in TESTS: f.append((x in t,f"TEST::{x}",str(PY_FILES[2])))
    try:
        mod=importlib.import_module("data.paper_runtime_shadow_validation_controlled_micro_sizing_candidate"); f.append((True,"IMPORT_MODULE","ok"))
    except Exception as e:
        mod=None; f.append((False,f"IMPORT_MODULE::{type(e).__name__}",str(e)))
    if mod:
        f.append((getattr(mod,"VERSION","")=="0.45.7.41-r43.0","VERSION_SYNC",getattr(mod,"VERSION","")))
        flags=getattr(mod,"FLAGS",{})
        for k in REQUIRED_FALSE_FLAGS: f.append((flags.get(k) is False,f"FLAG_FALSE::{k}",str(flags.get(k))))
        for k in REQUIRED_TRUE_FLAGS: f.append((flags.get(k) is True,f"FLAG_TRUE::{k}",str(flags.get(k))))
    fail=[x for x in f if not x[0]]
    return {"audit_status":"STEP_R43_0_SHADOW_VALIDATION_AUDIT_COMPLETED","audit_decision":"STEP_R43_0_AUDIT_PASS" if not fail else "STEP_R43_0_AUDIT_FAIL","overall_status":"PASS" if not fail else "FAIL","finding_count":len(f),"pass_count":len(f)-len(fail),"fail_count":len(fail),"blocker_summary":[f"{x[1]}::{x[2]}" for x in fail],"real_credentials_loaded":False,"api_key_input_allowed":False,"private_endpoint_used":False,"signed_request_used":False,"order_endpoint_used":False,"real_order_request_created":False,"real_order_submitted":False,"live_trading_enabled":False}
def main():
    r=run_audit()
    for k in ["audit_status","audit_decision","overall_status","finding_count","pass_count","fail_count","real_credentials_loaded","api_key_input_allowed","private_endpoint_used","signed_request_used","order_endpoint_used","real_order_request_created","real_order_submitted","live_trading_enabled","blocker_summary"]:
        print(f"{k}={r[k]}")
if __name__=="__main__": main()
