from __future__ import annotations
import ast
from pathlib import Path

FILES = [
    Path("dashboard/dashboard_stream_integration_health_panel.py"),
    Path("tools/audit_step_r18_4_dashboard_stream_integration.py"),
    Path("tests/test_dashboard_stream_integration_health_panel.py"),
    Path("docs/DASHBOARD_STREAM_INTEGRATION_HEALTH_PANEL.md"),
    Path("STEP_R18_4_INSTALL_AND_RUN.md"),
]
REQ = [
    "DASHBOARD_STREAM_INTEGRATION_HEALTH_PANEL_COMPLETED",
    "DASHBOARD_STREAM_INTEGRATION_READY_FOR_PUBLIC_STREAM_RUNTIME_PILOT_REVIEW",
    "Stream Health Panel",
    "Public Stream Cache Display",
    "REST Fallback",
    "Mark Price Updates",
    "dashboard_stream_api_payload.json",
    "dashboard_stream_integration_health_panel_report.json",
    "stream_health_panel_created",
    "stream_cache_display_created",
    "mark_price_updates_display_created",
    "next_real_order_allowed",
    "risk_final_authority",
]
FORBID = [
    "new" + "_order",
    "submit" + "_order",
    "send" + "_order",
    "place" + "_order",
    "/api/v3/account",
    "/api/v3/order",
    "/sapi/",
    "/fapi/",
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
    for token in ["test_integration_passes_with_sources","test_holds_when_sources_missing","test_no_api_private_signed_orders_live","test_audit_passes"]:
        findings.append((token in test, f"TEST::{token}", str(FILES[2])))
    fail = [f for f in findings if not f[0]]
    return {
        "audit_status": "STEP_R18_4_DASHBOARD_STREAM_INTEGRATION_AUDIT_COMPLETED",
        "audit_decision": "STEP_R18_4_AUDIT_PASS" if not fail else "STEP_R18_4_AUDIT_FAIL",
        "overall_status": "PASS" if not fail else "FAIL",
        "finding_count": len(findings),
        "pass_count": len(findings) - len(fail),
        "fail_count": len(fail),
        "blocker_summary": [f[1] for f in fail],
        "api_key_input_allowed": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
    }
def main():
    report = run_audit()
    for key in ["audit_status","audit_decision","overall_status","finding_count","pass_count","fail_count","api_key_input_allowed","private_endpoint_used","signed_request_used","order_endpoint_used","real_order_request_created","real_order_submitted","live_trading_enabled","blocker_summary"]:
        print(f"{key}={report[key]}")
if __name__ == "__main__":
    main()
