from __future__ import annotations
import ast
from pathlib import Path

FILES = [
    Path("data/paper_signal_quality_position_lifecycle_entry_mega_pack.py"),
    Path("tools/audit_step_r19_0_paper_signal_quality_position_lifecycle.py"),
    Path("tests/test_paper_signal_quality_position_lifecycle_entry_mega_pack.py"),
    Path("docs/PAPER_SIGNAL_QUALITY_POSITION_LIFECYCLE_ENTRY_MEGA_PACK.md"),
    Path("STEP_R19_0_INSTALL_AND_RUN.md"),
]
REQ = [
    "PAPER_SIGNAL_QUALITY_POSITION_LIFECYCLE_ENTRY_MEGA_PACK_COMPLETED",
    "PAPER_SIGNAL_QUALITY_POSITION_LIFECYCLE_ENTRY_READY_FOR_POSITION_RUNTIME_EXIT_MEGA_PACK_REVIEW",
    "paper_signal_quality_diagnostics.csv",
    "false_signal_diagnostics.csv",
    "paper_position_intents.csv",
    "paper_position_open_ledger.csv",
    "paper_wallet_exposure_updates.csv",
    "quality_diagnostic_pass_percent",
    "false_signal_flagged_count",
    "open_paper_position_count",
    "position_order_request_count",
    "next_position_runtime_monitor_dynamic_exit_mega_pack_allowed",
    "api_key_input_allowed",
    "next_real_order_allowed",
    "risk_final_authority",
]
FORBID = [
    "client.create_order",
    "client.order_market",
    "client.order_limit",
    "create_test_order",
    "futures_create_order",
    "futures_account",
    "newClientOrderId",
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
    "signal_to_order_conversion_allowed=True",
    "signal_created_order_request=True",
    "signal_submitted_order=True",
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
                ast.parse(_read(path)); findings.append((True, "AST_PARSE", str(path)))
            except SyntaxError:
                findings.append((False, "AST_PARSE", str(path)))
    text = _read(FILES[0]) if FILES[0].exists() else ""
    test = _read(FILES[2]) if FILES[2].exists() else ""
    for token in REQ:
        findings.append((token in text, f"REQUIRED::{token}", str(FILES[0])))
    for token in FORBID:
        findings.append((token not in text, f"FORBIDDEN::{token}", str(FILES[0])))
    for token in ["test_mega_pack_passes_with_r18_8_source","test_holds_when_sources_missing","test_no_api_private_signed_orders_live","test_audit_passes"]:
        findings.append((token in test, f"TEST::{token}", str(FILES[2])))
    fail = [f for f in findings if not f[0]]
    return {
        "audit_status": "STEP_R19_0_PAPER_SIGNAL_QUALITY_POSITION_LIFECYCLE_AUDIT_COMPLETED",
        "audit_decision": "STEP_R19_0_AUDIT_PASS" if not fail else "STEP_R19_0_AUDIT_FAIL",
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
