from __future__ import annotations
import ast, importlib
from pathlib import Path
PY_FILES=[Path("data/edge_exit_candidate_hardening_shadow_replay_eligibility.py"),Path("tools/audit_step_r46_0_edge_exit_shadow_replay_eligibility.py"),Path("tests/test_edge_exit_candidate_hardening_shadow_replay_eligibility.py")]
DOC_FILES=[Path("docs/EDGE_EXIT_CANDIDATE_HARDENING_SHADOW_REPLAY_ELIGIBILITY.md"),Path("STEP_R46_0_INSTALL_AND_RUN.md")]
REQ=["class HardenedEntry","class HardenedExit","class HardenedKelly","class ShadowEligibility","class CandidateReplayContract","strict_entry_passed","strict_exit_passed","expected_move_after_cost_passed","next_candidate_shadow_replay_allowed","risk_increase_blocked_until_shadow_replay_passes"]
FORB=["/api/v3/order","/api/v3/account","/sapi/","/fapi/","hmac.new","client.create_order","futures_create_order"]
FALSE=["candidate_policy_runtime_activated","candidate_policy_runtime_published","capital_runtime_change_allowed","risk_percent_increase_applied","kelly_parameter_published","half_kelly_runtime_activated","shadow_replay_runtime_activated","private_runtime_activation_allowed","real_runtime_activation_allowed","live_activation_allowed","real_credentials_loaded","api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used","private_endpoints_allowed","signed_request_builder_created","signed_request_used","signed_requests_allowed","order_endpoint_used","order_endpoint_allowed","real_order_request_created","real_order_submitted","live_trading_enabled","runtime_publish_allowed","config_write_allowed"]
TRUE=["edge_exit_candidate_hardening_created","entry_filter_hardening_created","exit_policy_hardening_created","kelly_requalification_hardening_created","half_kelly_shadow_candidate_gate_created","shadow_replay_eligibility_created","range_edge_strict_filter_created","momentum_reversal_strict_filter_created","hurst_choppiness_strict_filter_created","volume_confirmation_strict_filter_created","regime_alignment_strict_filter_created","tp1_1_3r_hardening_review_created","runner_extension_symbol_specific_review_created","early_exit_suppression_review_created","expected_move_after_cost_gate_created","break_even_recheck_created","candidate_replay_contract_created","risk_increase_blocked_until_shadow_replay_passes","paper_runtime_only","public_live_data_evidence_only","shadow_validation_only","diagnostic_only"]
TESTS=["test_hardening_builds_shadow_eligibility_and_blocks_runtime","test_ready_with_public_network_and_r45_source","test_offline_mode_blocks_network","test_no_credentials_private_signed_orders_live","test_audit_passes"]
def _read(p): return p.read_text(encoding="utf-8",errors="ignore")
def _parse(p):
    try: ast.parse(_read(p)); return True
    except SyntaxError: return False
def run_audit():
    f=[]
    for p in PY_FILES+DOC_FILES: f.append((p.exists(),"FILE_EXISTS",str(p)))
    for p in PY_FILES:
        if p.exists(): f.append((_parse(p),"AST_PARSE",str(p)))
    mt=_read(PY_FILES[0]) if PY_FILES[0].exists() else ""; tt=_read(PY_FILES[2]) if PY_FILES[2].exists() else ""
    for x in REQ: f.append((x in mt,"REQUIRED_TEXT::"+x,str(PY_FILES[0])))
    for x in FORB: f.append((x not in mt,"FORBIDDEN_RUNTIME::"+x,str(PY_FILES[0])))
    for x in TESTS: f.append((x in tt,"TEST::"+x,str(PY_FILES[2])))
    try:
        m=importlib.import_module("data.edge_exit_candidate_hardening_shadow_replay_eligibility"); f.append((True,"IMPORT_MODULE","ok"))
    except Exception as e:
        m=None; f.append((False,"IMPORT_MODULE::"+type(e).__name__,str(e)))
    if m:
        f.append((getattr(m,"VERSION","")=="0.45.7.46-r46.0","VERSION_SYNC",getattr(m,"VERSION","")))
        flags=getattr(m,"FLAGS",{})
        for k in FALSE: f.append((flags.get(k) is False,"FLAG_FALSE::"+k,str(flags.get(k))))
        for k in TRUE: f.append((flags.get(k) is True,"FLAG_TRUE::"+k,str(flags.get(k))))
    failed=[x for x in f if not x[0]]
    return {"audit_status":"STEP_R46_0_EDGE_EXIT_SHADOW_REPLAY_ELIGIBILITY_AUDIT_COMPLETED","audit_decision":"STEP_R46_0_AUDIT_PASS" if not failed else "STEP_R46_0_AUDIT_FAIL","overall_status":"PASS" if not failed else "FAIL","finding_count":len(f),"pass_count":len(f)-len(failed),"fail_count":len(failed),"blocker_summary":[x[1]+"::"+x[2] for x in failed],"real_credentials_loaded":False,"api_key_input_allowed":False,"private_endpoint_used":False,"signed_request_used":False,"order_endpoint_used":False,"real_order_request_created":False,"real_order_submitted":False,"live_trading_enabled":False}
def main():
    r=run_audit()
    for k in ["audit_status","audit_decision","overall_status","finding_count","pass_count","fail_count","real_credentials_loaded","api_key_input_allowed","private_endpoint_used","signed_request_used","order_endpoint_used","real_order_request_created","real_order_submitted","live_trading_enabled","blocker_summary"]:
        print(f"{k}={r[k]}")
if __name__=="__main__": main()
