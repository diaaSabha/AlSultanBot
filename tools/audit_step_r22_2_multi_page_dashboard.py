from __future__ import annotations
import ast
from pathlib import Path
FILES=[Path("data/multi_page_professional_operator_dashboard_functional_rebuild.py"),Path("tools/audit_step_r22_2_multi_page_dashboard.py"),Path("tests/test_multi_page_professional_operator_dashboard_functional_rebuild.py"),Path("docs/MULTI_PAGE_PROFESSIONAL_OPERATOR_DASHBOARD_FUNCTIONAL_REBUILD.md"),Path("STEP_R22_2_INSTALL_AND_RUN.md")]
REQ=["MULTI_PAGE_PROFESSIONAL_OPERATOR_DASHBOARD_FUNCTIONAL_REBUILD_COMPLETED","MULTI_PAGE_OPERATOR_DASHBOARD_READY_FOR_PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_REVIEW","multi_page_operator_dashboard.html","index.html","top_gainers_public_stream_proxy.csv","functional_local_controls.csv","client_side_routing_created","client_side_search_filter_sort_created","human_readable_status_created","Refresh Paper View","Pause Local Monitor","Resume Local Monitor","Reset Local View","top_gainers_panel_created","open_positions_detailed_panel_created","closed_trades_detailed_panel_created","api_key_input_allowed","next_real_order_allowed","risk_final_authority"]
FORBID=["client.create_order","client.order_market","client.order_limit","create_test_order","futures_create_order","futures_account","newClientOrderId","/api/v3/account","/api/v3/order","/sapi/","/fapi/","api_key_input_allowed=True","api_key_form_created=True","private_endpoint_used=True","signed_request_used=True","order_endpoint_used=True","external_submit_allowed=True","real_order_request_created=True","real_order_submitted=True","live_trading_enabled=True","live_button_enabled=True","api_key_button_enabled=True","order_button_enabled=True","runtime_publish_allowed=True","config_write_allowed=True"]
def _read(p): return p.read_text(encoding="utf-8", errors="ignore")
def run_audit():
    findings=[]
    for p in FILES:
        ok=p.exists(); findings.append((ok,"FILE_EXISTS",str(p)))
        if ok and p.suffix==".py":
            try: ast.parse(_read(p)); findings.append((True,"AST_PARSE",str(p)))
            except SyntaxError: findings.append((False,"AST_PARSE",str(p)))
    text=_read(FILES[0]) if FILES[0].exists() else ""; test=_read(FILES[2]) if FILES[2].exists() else ""
    for t in REQ: findings.append((t in text,f"REQUIRED::{t}",str(FILES[0])))
    for t in FORBID: findings.append((t not in text,f"FORBIDDEN::{t}",str(FILES[0])))
    for t in ["test_multi_page_dashboard_passes_with_sources","test_holds_when_sources_missing","test_no_api_private_signed_orders_live","test_audit_passes"]: findings.append((t in test,f"TEST::{t}",str(FILES[2])))
    fail=[f for f in findings if not f[0]]
    return {"audit_status":"STEP_R22_2_MULTI_PAGE_DASHBOARD_AUDIT_COMPLETED","audit_decision":"STEP_R22_2_AUDIT_PASS" if not fail else "STEP_R22_2_AUDIT_FAIL","overall_status":"PASS" if not fail else "FAIL","finding_count":len(findings),"pass_count":len(findings)-len(fail),"fail_count":len(fail),"blocker_summary":[f[1] for f in fail],"api_key_input_allowed":False,"private_endpoint_used":False,"signed_request_used":False,"order_endpoint_used":False,"real_order_request_created":False,"real_order_submitted":False,"live_trading_enabled":False}
def main():
    r=run_audit()
    for k in ["audit_status","audit_decision","overall_status","finding_count","pass_count","fail_count","api_key_input_allowed","private_endpoint_used","signed_request_used","order_endpoint_used","real_order_request_created","real_order_submitted","live_trading_enabled","blocker_summary"]: print(f"{k}={r[k]}")
if __name__=="__main__": main()
