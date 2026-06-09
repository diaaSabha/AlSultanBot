from __future__ import annotations
import ast
from pathlib import Path

FILES = [
    Path("dashboard/read_only_live_public_paper_dashboard_control_center.py"),
    Path("tools/audit_step_r18_1_read_only_dashboard.py"),
    Path("tests/test_read_only_live_public_paper_dashboard_control_center.py"),
    Path("docs/READ_ONLY_LIVE_PUBLIC_PAPER_DASHBOARD_CONTROL_CENTER.md"),
    Path("STEP_R18_1_R1_INSTALL_AND_RUN.md"),
]
REQ = [
    "0.45.7.07-r18.1-r1",
    "from dataclasses import asdict, dataclass",
    "READ_ONLY_LIVE_PUBLIC_PAPER_DASHBOARD_CONTROL_CENTER_COMPLETED",
    "READ_ONLY_LIVE_PUBLIC_PAPER_DASHBOARD_READY_FOR_OPERATOR_SAFE_CONTROLS_REVIEW",
    "COMBINED_BALANCED_BREATHING_ROOM",
    "index.html",
    "dashboard_api_payload.json",
    "Refresh Now",
    "Pause Auto Refresh",
    "Wallet 1000",
    "Wallet 10000",
    "LIVE Mode",
    "Start Live Trading",
    "Submit Order",
    "API Key Input",
    "read_only_dashboard",
    "no_live_buttons_enabled",
    "live_mode_locked",
    "next_real_order_allowed",
]
FORBID = [
    "new" + "_order",
    "submit" + "_order",
    "send" + "_order",
    "place" + "_order",
    "/api/v3/account",
    "/api/v3/order",
    "api_key_input_allowed=True",
    "api_key_form_created=True",
    "private_endpoint_used=True",
    "signed_request_used=True",
    "order_endpoint_used=True",
    "external_submit_allowed=True",
    "real_order_request_created=True",
    "real_order_submitted=True",
    "live_trading_enabled=True",
    "runtime_publish_allowed=True",
    "config_write_allowed=True",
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
    for token in ["test_dashboard_build_passes_with_r18_source","test_holds_when_source_missing","test_locked_buttons_and_no_unsafe_actions","test_audit_passes"]:
        findings.append((token in test, f"TEST::{token}", str(FILES[2])))
    fail = [f for f in findings if not f[0]]
    return {
        "audit_status": "STEP_R18_1_R1_READ_ONLY_DASHBOARD_AUDIT_COMPLETED",
        "audit_decision": "STEP_R18_1_R1_AUDIT_PASS" if not fail else "STEP_R18_1_R1_AUDIT_FAIL",
        "overall_status": "PASS" if not fail else "FAIL",
        "finding_count": len(findings),
        "pass_count": len(findings)-len(fail),
        "fail_count": len(fail),
        "blocker_summary": [f[1] for f in fail],
        "api_key_input_allowed": False,
        "external_submit_allowed": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
    }
def main():
    report = run_audit()
    for key in ["audit_status","audit_decision","overall_status","finding_count","pass_count","fail_count","api_key_input_allowed","external_submit_allowed","real_order_request_created","real_order_submitted","live_trading_enabled","blocker_summary"]:
        print(f"{key}={report[key]}")
if __name__ == "__main__":
    main()
