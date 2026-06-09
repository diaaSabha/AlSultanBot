from __future__ import annotations
import ast
from pathlib import Path

FILES = [
    Path("dashboard/refresh_based_dashboard_hardening.py"),
    Path("tools/audit_step_r18_2_refresh_based_dashboard_hardening.py"),
    Path("tests/test_refresh_based_dashboard_hardening.py"),
    Path("docs/REFRESH_BASED_DASHBOARD_HARDENING.md"),
    Path("STEP_R18_2_INSTALL_AND_RUN.md"),
]
REQ = [
    "REFRESH_BASED_DASHBOARD_HARDENING_COMPLETED",
    "REFRESH_BASED_DASHBOARD_HARDENED_READY_FOR_LIVE_PUBLIC_STREAM_LAYER_REVIEW",
    "Refresh Now",
    "Auto Refresh 5s",
    "Auto Refresh 10s",
    "Auto Refresh 30s",
    "Pause Refresh",
    "Resume Refresh",
    "Stale Data Check",
    "websocket_enabled",
    "live_stream_enabled",
    "next_websocket_stream_allowed_now",
    "next_real_order_allowed",
    "risk_final_authority",
]
FORBID = [
    "new" + "_order", "submit" + "_order", "send" + "_order", "place" + "_order",
    "/api/v3/account", "/api/v3/order", "websocket_enabled=True", "live_stream_enabled=True",
    "api_key_input_allowed=True", "api_key_form_created=True", "private_endpoint_used=True",
    "signed_request_used=True", "order_endpoint_used=True", "external_submit_allowed=True",
    "real_order_request_created=True", "real_order_submitted=True", "live_trading_enabled=True",
    "runtime_publish_allowed=True", "config_write_allowed=True",
]
def _read(p): return p.read_text(encoding="utf-8", errors="ignore")
def run_audit():
    findings = []
    for p in FILES:
        ok = p.exists()
        findings.append((ok, "FILE_EXISTS", str(p)))
        if ok and p.suffix == ".py":
            try:
                ast.parse(_read(p)); findings.append((True, "AST_PARSE", str(p)))
            except SyntaxError:
                findings.append((False, "AST_PARSE", str(p)))
    text = _read(FILES[0]) if FILES[0].exists() else ""
    test = _read(FILES[2]) if FILES[2].exists() else ""
    for t in REQ: findings.append((t in text, f"REQUIRED::{t}", str(FILES[0])))
    for t in FORBID: findings.append((t not in text, f"FORBIDDEN::{t}", str(FILES[0])))
    for t in ["test_refresh_hardening_passes_with_sources","test_holds_when_sources_missing","test_no_websocket_no_api_no_orders","test_audit_passes"]:
        findings.append((t in test, f"TEST::{t}", str(FILES[2])))
    fail = [f for f in findings if not f[0]]
    return {
        "audit_status": "STEP_R18_2_REFRESH_BASED_DASHBOARD_HARDENING_AUDIT_COMPLETED",
        "audit_decision": "STEP_R18_2_AUDIT_PASS" if not fail else "STEP_R18_2_AUDIT_FAIL",
        "overall_status": "PASS" if not fail else "FAIL",
        "finding_count": len(findings),
        "pass_count": len(findings)-len(fail),
        "fail_count": len(fail),
        "blocker_summary": [f[1] for f in fail],
        "websocket_enabled": False,
        "api_key_input_allowed": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
    }
def main():
    r = run_audit()
    for k in ["audit_status","audit_decision","overall_status","finding_count","pass_count","fail_count","websocket_enabled","api_key_input_allowed","real_order_request_created","real_order_submitted","live_trading_enabled","blocker_summary"]:
        print(f"{k}={r[k]}")
if __name__ == "__main__":
    main()
