from __future__ import annotations
import ast, importlib
from pathlib import Path
PY_FILES=[Path("data/controlled_micro_sizing_policy_review_candidate_freeze.py"),Path("tools/audit_step_r42_0_controlled_micro_sizing_policy.py"),Path("tests/test_controlled_micro_sizing_policy_review_candidate_freeze.py")]
DOC_FILES=[Path("docs/CONTROLLED_MICRO_SIZING_POLICY_REVIEW_CANDIDATE_FREEZE.md"),Path("STEP_R42_0_INSTALL_AND_RUN.md")]
REQUIRED_FALSE_FLAGS=["candidate_policy_runtime_activated","candidate_policy_runtime_published","capital_runtime_change_allowed","private_runtime_activation_allowed","real_runtime_activation_allowed","live_activation_allowed","real_credentials_loaded","api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used","private_endpoints_allowed","signed_request_builder_created","signed_request_used","signed_requests_allowed","read_only_account_endpoint_executed","order_endpoint_used","order_endpoint_allowed","real_order_request_created","real_order_submitted","live_trading_enabled","runtime_publish_allowed","config_write_allowed"]
REQUIRED_TRUE_FLAGS=["mega_step_created","controlled_micro_sizing_policy_review_created","paper_runtime_sizing_candidate_freeze_created","eligible_symbol_policy_map_created","symbol_position_caps_created","risk_fraction_policy_created","kill_switch_rules_created","rollback_rules_created","operator_approval_boundary_created","risk_engine_final_authority_review_created","candidate_policy_frozen_for_review","paper_runtime_only","public_live_data_evidence_only","no_runtime_activation"]
FORBIDDEN_RUNTIME_TEXT=["urllib.request.urlopen","/api/v3/klines","/api/v3/order","/api/v3/account","/sapi/","/fapi/","hmac.new","client.create_order","futures_create_order"]
REQUIRED_TEXT=["R42-MICRO-SIZING-CANDIDATE-0001","build_micro_sizing_policy_rows","build_kill_switch_rules","build_rollback_rules","build_candidate_freeze_record"]
REQUIRED_TESTS=["test_ready_with_valid_r41_r2_source","test_holds_when_source_missing","test_policy_is_frozen_not_activated","test_no_credentials_private_signed_orders_live","test_audit_passes"]
def _read(p): return p.read_text(encoding="utf-8",errors="ignore")
def _parse_ok(p):
    try: ast.parse(_read(p)); return True
    except SyntaxError: return False
def run_audit():
    findings=[]
    for p in PY_FILES+DOC_FILES: findings.append((p.exists(),"FILE_EXISTS",str(p)))
    for p in PY_FILES:
        if p.exists(): findings.append((_parse_ok(p),"AST_PARSE",str(p)))
    txt=_read(PY_FILES[0]) if PY_FILES[0].exists() else ""; ttxt=_read(PY_FILES[2]) if PY_FILES[2].exists() else ""
    for x in FORBIDDEN_RUNTIME_TEXT: findings.append((x not in txt,f"FORBIDDEN_RUNTIME::{x}",str(PY_FILES[0])))
    for x in REQUIRED_TEXT: findings.append((x in txt,f"REQUIRED_TEXT::{x}",str(PY_FILES[0])))
    for x in REQUIRED_TESTS: findings.append((x in ttxt,f"TEST::{x}",str(PY_FILES[2])))
    try:
        mod=importlib.import_module("data.controlled_micro_sizing_policy_review_candidate_freeze"); findings.append((True,"IMPORT_MODULE","data.controlled_micro_sizing_policy_review_candidate_freeze"))
    except Exception as e:
        mod=None; findings.append((False,f"IMPORT_MODULE::{type(e).__name__}",str(e)))
    if mod:
        findings.append((getattr(mod,"VERSION","")=="0.45.7.40-r42.0","VERSION_SYNC",getattr(mod,"VERSION","")))
        flags=getattr(mod,"FLAGS",{})
        for k in REQUIRED_FALSE_FLAGS: findings.append((flags.get(k) is False,f"FLAG_FALSE::{k}",str(flags.get(k))))
        for k in REQUIRED_TRUE_FLAGS: findings.append((flags.get(k) is True,f"FLAG_TRUE::{k}",str(flags.get(k))))
        for fn in ["build_micro_sizing_policy_rows","build_kill_switch_rules","build_rollback_rules","build_candidate_freeze_record","build_review_gates","build_operator_decisions","build_blockers","run_controlled_micro_sizing_policy_review_candidate_freeze"]:
            findings.append((callable(getattr(mod,fn,None)),f"FUNCTION::{fn}",fn))
    fail=[f for f in findings if not f[0]]
    return {"audit_status":"STEP_R42_0_CONTROLLED_MICRO_SIZING_POLICY_AUDIT_COMPLETED","audit_decision":"STEP_R42_0_AUDIT_PASS" if not fail else "STEP_R42_0_AUDIT_FAIL","overall_status":"PASS" if not fail else "FAIL","finding_count":len(findings),"pass_count":len(findings)-len(fail),"fail_count":len(fail),"blocker_summary":[f"{f[1]}::{f[2]}" for f in fail],"real_credentials_loaded":False,"api_key_input_allowed":False,"private_endpoint_used":False,"signed_request_used":False,"order_endpoint_used":False,"real_order_request_created":False,"real_order_submitted":False,"live_trading_enabled":False}
def main():
    r=run_audit()
    for k in ["audit_status","audit_decision","overall_status","finding_count","pass_count","fail_count","real_credentials_loaded","api_key_input_allowed","private_endpoint_used","signed_request_used","order_endpoint_used","real_order_request_created","real_order_submitted","live_trading_enabled","blocker_summary"]:
        print(f"{k}={r[k]}")
if __name__=="__main__": main()
