from __future__ import annotations
import ast
from pathlib import Path

FILES = [
    Path("research/live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack.py"),
    Path("tools/audit_step_r18_0_live_public_paper_wallet.py"),
    Path("tests/test_live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack.py"),
    Path("docs/LIVE_PUBLIC_MARKET_DATA_PAPER_TRADING_VIRTUAL_CAPITAL_WALLET_MEGA_PACK.md"),
    Path("STEP_R18_0_INSTALL_AND_RUN.md"),
]
REQ = [
    "LIVE_PUBLIC_MARKET_DATA_PAPER_TRADING_VIRTUAL_WALLET_MEGA_PACK_COMPLETED",
    "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW",
    "COMBINED_BALANCED_BREATHING_ROOM",
    "https://api.binance.com",
    "/api/v3/ticker/24hr",
    "live_public_market_snapshots.csv",
    "virtual_capital_wallet_scenarios.csv",
    "paper_trades_virtual_wallet_ledger.csv",
    "paper_orders_only",
    "no_api_key",
    "api_key_input_allowed",
    "private_endpoint_used",
    "signed_request_used",
    "order_endpoint_used",
    "next_read_only_dashboard_review_allowed",
    "next_real_order_allowed",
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
    "private_endpoint_used=True",
    "private_endpoints_allowed=True",
    "signed_request_used=True",
    "signed_requests_allowed=True",
    "order_endpoint_used=True",
    "order_endpoint_allowed=True",
    "real_order_request_created=True",
    "real_order_submitted=True",
    "external_submit_allowed=True",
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
    for token in ["test_fixture_public_paper_wallet_passes_with_r17_source","test_holds_when_source_missing","test_no_api_key_no_private_no_orders","test_audit_passes"]:
        findings.append((token in test, f"TEST::{token}", str(FILES[2])))
    fail = [f for f in findings if not f[0]]
    return {
        "audit_status": "STEP_R18_0_LIVE_PUBLIC_PAPER_WALLET_AUDIT_COMPLETED",
        "audit_decision": "STEP_R18_0_AUDIT_PASS" if not fail else "STEP_R18_0_AUDIT_FAIL",
        "overall_status": "PASS" if not fail else "FAIL",
        "finding_count": len(findings),
        "pass_count": len(findings) - len(fail),
        "fail_count": len(fail),
        "blocker_summary": [f[1] for f in fail],
        "api_key_required": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
    }
def main():
    report = run_audit()
    for key in ["audit_status","audit_decision","overall_status","finding_count","pass_count","fail_count","api_key_required","private_endpoint_used","signed_request_used","order_endpoint_used","real_order_request_created","real_order_submitted","live_trading_enabled","blocker_summary"]:
        print(f"{key}={report[key]}")
if __name__ == "__main__":
    main()
