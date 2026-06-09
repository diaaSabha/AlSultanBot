from __future__ import annotations
import ast
from pathlib import Path

FILES = [
    Path("research/controlled_5_position_paper_pilot_mega_pack.py"),
    Path("tools/audit_step_r15_0_controlled_5_position_paper_pilot.py"),
    Path("tests/test_controlled_5_position_paper_pilot_mega_pack.py"),
    Path("docs/CONTROLLED_5_POSITION_PAPER_PILOT_MEGA_PACK.md"),
    Path("STEP_R15_0_INSTALL_AND_RUN.md"),
]
REQ = [
    "CONTROLLED_5_POSITION_PAPER_PILOT_MEGA_PACK_COMPLETED",
    "CONTROLLED_5_POSITION_PAPER_PILOT_READY_FOR_MULTI_SESSION_RUNTIME_HARDENING_REVIEW",
    "COMBINED_BALANCED_BREATHING_ROOM",
    "controlled_5_position_paper_cycles.csv",
    "controlled_5_position_exposure_review.csv",
    "controlled_5_position_correlation_review.csv",
    "controlled_5_position_paper_cap_applied",
    "external_submit_allowed",
    "next_multi_session_paper_runtime_hardening_allowed",
    "next_real_order_allowed",
    "risk_final_authority",
]
FORBID = [
    "requests" + ".", "httpx" + ".", "Client" + "(", "new" + "_order",
    "submit" + "_order", "send" + "_order", "place" + "_order",
    "external_submit_allowed=True", "paper_close_external_submit_allowed=True",
    "paper_close_order_submitted_to_external_broker=True", "paper_close_order_sent_to_broker=True",
    "real_order_request_created=True", "real_order_submitted=True", "live_trading_enabled=True",
    "private_endpoint_used=True", "signed_request_used=True", "order_endpoint_used=True",
    "network_used=True", "runtime_publish_allowed=True", "config_write_allowed=True",
]
def _read(p): return p.read_text(encoding="utf-8", errors="ignore")
def run_audit():
    findings=[]
    for p in FILES:
        ok=p.exists(); findings.append((ok,"FILE_EXISTS",str(p)))
        if ok and p.suffix==".py":
            try: ast.parse(_read(p)); findings.append((True,"AST_PARSE",str(p)))
            except SyntaxError: findings.append((False,"AST_PARSE",str(p)))
    text=_read(FILES[0]) if FILES[0].exists() else ""
    test=_read(FILES[2]) if FILES[2].exists() else ""
    for t in REQ: findings.append((t in text, f"REQUIRED::{t}", str(FILES[0])))
    for t in FORBID: findings.append((t not in text, f"FORBIDDEN::{t}", str(FILES[0])))
    for t in ["test_5_position_pilot_passes_with_r14_9_source","test_holds_when_source_missing","test_no_real_orders_no_external_submit","test_audit_passes"]:
        findings.append((t in test, f"TEST::{t}", str(FILES[2])))
    fail=[f for f in findings if not f[0]]
    return {"audit_status":"STEP_R15_0_CONTROLLED_5_POSITION_PAPER_PILOT_AUDIT_COMPLETED","audit_decision":"STEP_R15_0_AUDIT_PASS" if not fail else "STEP_R15_0_AUDIT_FAIL","overall_status":"PASS" if not fail else "FAIL","finding_count":len(findings),"pass_count":len(findings)-len(fail),"fail_count":len(fail),"blocker_summary":[f[1] for f in fail],"real_order_request_created":False,"real_order_submitted":False,"live_trading_enabled":False,"network_used":False}
def main():
    r=run_audit()
    for k in ["audit_status","audit_decision","overall_status","finding_count","pass_count","fail_count","real_order_request_created","real_order_submitted","live_trading_enabled","network_used","blocker_summary"]:
        print(f"{k}={r[k]}")
if __name__=="__main__": main()
