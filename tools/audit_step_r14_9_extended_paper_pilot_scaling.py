from __future__ import annotations
import ast
from pathlib import Path

FILES = [
    Path("research/extended_paper_pilot_scaling_mega_pack.py"),
    Path("tools/audit_step_r14_9_extended_paper_pilot_scaling.py"),
    Path("tests/test_extended_paper_pilot_scaling_mega_pack.py"),
    Path("docs/EXTENDED_PAPER_PILOT_SCALING_MEGA_PACK.md"),
    Path("STEP_R14_9_R1_INSTALL_AND_RUN.md"),
]
REQ = [
    "0.45.7.02-r14.9-r1",
    "STEP_NAME",
    "EXTENDED_PAPER_PILOT_SCALING_MEGA_PACK_COMPLETED",
    "EXTENDED_PAPER_PILOT_14_CYCLE_OBSERVATION_READY_FOR_5_POSITION_PAPER_PILOT_REVIEW",
    "COMBINED_BALANCED_BREATHING_ROOM",
    "extended_paper_pilot_14_cycle_observation.csv",
    "no_position_expansion_applied",
    "next_5_position_paper_pilot_review_allowed",
    "next_real_order_allowed",
    "risk_final_authority",
]
FORBID = [
    "requests" + ".", "httpx" + ".", "Client" + "(", "new" + "_order",
    "submit" + "_order", "send" + "_order", "place" + "_order",
    "new_paper_positions_created_now=True", "paper_position_count_expanded=True",
    "paper_position_cap_changed=True", "paper_close_external_submit_allowed=True",
    "real_order_request_created=True", "real_order_submitted=True",
    "live_trading_enabled=True", "private_endpoint_used=True", "signed_request_used=True",
    "order_endpoint_used=True", "network_used=True", "runtime_publish_allowed=True",
    "config_write_allowed=True",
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
    for t in ["test_scaling_mega_pack_passes_with_r14_8_source","test_holds_when_source_missing","test_no_position_expansion_no_real_orders","test_audit_passes"]:
        findings.append((t in test, f"TEST::{t}", str(FILES[2])))
    fail=[f for f in findings if not f[0]]
    return {"audit_status":"STEP_R14_9_R1_EXTENDED_PAPER_PILOT_SCALING_AUDIT_COMPLETED","audit_decision":"STEP_R14_9_R1_AUDIT_PASS" if not fail else "STEP_R14_9_R1_AUDIT_FAIL","overall_status":"PASS" if not fail else "FAIL","finding_count":len(findings),"pass_count":len(findings)-len(fail),"fail_count":len(fail),"blocker_summary":[f[1] for f in fail],"real_order_request_created":False,"real_order_submitted":False,"live_trading_enabled":False,"network_used":False}
def main():
    r=run_audit()
    for k in ["audit_status","audit_decision","overall_status","finding_count","pass_count","fail_count","real_order_request_created","real_order_submitted","live_trading_enabled","network_used","blocker_summary"]:
        print(f"{k}={r[k]}")
if __name__=="__main__": main()
