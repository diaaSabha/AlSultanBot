from __future__ import annotations
import ast
from pathlib import Path

FILES = [
    Path("research/multi_session_paper_runtime_hardening_mega_pack.py"),
    Path("tools/audit_step_r16_0_multi_session_paper_runtime_hardening.py"),
    Path("tests/test_multi_session_paper_runtime_hardening_mega_pack.py"),
    Path("docs/MULTI_SESSION_PAPER_RUNTIME_HARDENING_MEGA_PACK.md"),
    Path("STEP_R16_0_INSTALL_AND_RUN.md"),
]
REQ = [
    "MULTI_SESSION_PAPER_RUNTIME_HARDENING_MEGA_PACK_COMPLETED",
    "MULTI_SESSION_5_POSITION_PAPER_RUNTIME_HARDENED_READY_FOR_PRE_LIVE_BLOCKER_MATRIX_REVIEW",
    "COMBINED_BALANCED_BREATHING_ROOM",
    "multi_session_paper_runtime_sessions.csv",
    "multi_session_kill_switch_drills.csv",
    "multi_session_rollback_drills.csv",
    "multi_session_persistence_readback.csv",
    "kill_switch_drill_executed_local_only",
    "rollback_drill_executed_local_only",
    "next_pre_live_blocker_matrix_review_allowed",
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
    findings = []
    for p in FILES:
        ok = p.exists()
        findings.append((ok, "FILE_EXISTS", str(p)))
        if ok and p.suffix == ".py":
            try:
                ast.parse(_read(p))
                findings.append((True, "AST_PARSE", str(p)))
            except SyntaxError:
                findings.append((False, "AST_PARSE", str(p)))
    text = _read(FILES[0]) if FILES[0].exists() else ""
    test = _read(FILES[2]) if FILES[2].exists() else ""
    for token in REQ:
        findings.append((token in text, f"REQUIRED::{token}", str(FILES[0])))
    for token in FORBID:
        findings.append((token not in text, f"FORBIDDEN::{token}", str(FILES[0])))
    for token in ["test_multi_session_runtime_passes_with_r15_0_source","test_holds_when_source_missing","test_no_real_orders_no_external_submit","test_audit_passes"]:
        findings.append((token in test, f"TEST::{token}", str(FILES[2])))
    fail = [f for f in findings if not f[0]]
    return {
        "audit_status": "STEP_R16_0_MULTI_SESSION_PAPER_RUNTIME_HARDENING_AUDIT_COMPLETED",
        "audit_decision": "STEP_R16_0_AUDIT_PASS" if not fail else "STEP_R16_0_AUDIT_FAIL",
        "overall_status": "PASS" if not fail else "FAIL",
        "finding_count": len(findings),
        "pass_count": len(findings) - len(fail),
        "fail_count": len(fail),
        "blocker_summary": [f[1] for f in fail],
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "network_used": False,
    }
def main():
    report = run_audit()
    for key in ["audit_status","audit_decision","overall_status","finding_count","pass_count","fail_count","real_order_request_created","real_order_submitted","live_trading_enabled","network_used","blocker_summary"]:
        print(f"{key}={report[key]}")
if __name__ == "__main__":
    main()
