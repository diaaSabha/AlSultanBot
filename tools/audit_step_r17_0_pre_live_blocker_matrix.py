from __future__ import annotations
import ast
from pathlib import Path

FILES = [
    Path("research/pre_live_blocker_matrix_paper_to_live_gap_audit_mega_pack.py"),
    Path("tools/audit_step_r17_0_pre_live_blocker_matrix.py"),
    Path("tests/test_pre_live_blocker_matrix_paper_to_live_gap_audit_mega_pack.py"),
    Path("docs/PRE_LIVE_BLOCKER_MATRIX_PAPER_TO_LIVE_GAP_AUDIT_MEGA_PACK.md"),
    Path("STEP_R17_0_INSTALL_AND_RUN.md"),
]
REQ = [
    "PRE_LIVE_BLOCKER_MATRIX_PAPER_TO_LIVE_GAP_AUDIT_MEGA_PACK_COMPLETED",
    "PRE_LIVE_REVIEW_COMPLETED_LIVE_ACTIVATION_BLOCKED_EXTERNAL_SUBMIT_REVIEW_NOT_ALLOWED_YET",
    "COMBINED_BALANCED_BREATHING_ROOM",
    "pre_live_blocker_matrix.csv",
    "paper_to_live_gap_matrix.csv",
    "external_submit_boundary_review.csv",
    "operator_pre_live_approval_gates.csv",
    "minimum_paper_evidence_checklist.csv",
    "live_activation_blocked",
    "final_no_live_activation_freeze_created",
    "next_real_order_allowed",
    "risk_final_authority",
]
FORBID = [
    "requests" + ".", "httpx" + ".", "Client" + "(", "new" + "_order",
    "submit" + "_order", "send" + "_order", "place" + "_order",
    "external_submit_allowed=True", "external_submit_review_allowed_now=True",
    "paper_close_external_submit_allowed=True", "paper_close_order_submitted_to_external_broker=True",
    "paper_close_order_sent_to_broker=True", "real_order_request_created=True",
    "real_order_submitted=True", "live_trading_enabled=True", "api_key_input_allowed=True",
    "private_endpoint_used=True", "private_endpoints_allowed=True", "signed_request_used=True",
    "signed_requests_allowed=True", "order_endpoint_used=True", "order_endpoint_allowed=True",
    "network_used=True", "runtime_publish_allowed=True", "config_write_allowed=True",
    "production_switch_created=True", "live_runtime_route_created=True",
]
def _read(path): return path.read_text(encoding="utf-8", errors="ignore")
def run_audit():
    findings = []
    for path in FILES:
        ok = path.exists()
        findings.append((ok, "FILE_EXISTS", str(path)))
        if ok and path.suffix == ".py":
            try:
                ast.parse(_read(path))
                findings.append((True, "AST_PARSE", str(path)))
            except SyntaxError:
                findings.append((False, "AST_PARSE", str(path)))
    text = _read(FILES[0]) if FILES[0].exists() else ""
    test = _read(FILES[2]) if FILES[2].exists() else ""
    for token in REQ:
        findings.append((token in text, f"REQUIRED::{token}", str(FILES[0])))
    for token in FORBID:
        findings.append((token not in text, f"FORBIDDEN::{token}", str(FILES[0])))
    for token in ["test_pre_live_review_passes_with_r16_0_source","test_holds_when_source_missing","test_no_live_activation_no_real_orders","test_audit_passes"]:
        findings.append((token in test, f"TEST::{token}", str(FILES[2])))
    fail = [f for f in findings if not f[0]]
    return {
        "audit_status": "STEP_R17_0_PRE_LIVE_BLOCKER_MATRIX_AUDIT_COMPLETED",
        "audit_decision": "STEP_R17_0_AUDIT_PASS" if not fail else "STEP_R17_0_AUDIT_FAIL",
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
