from __future__ import annotations

import ast
from pathlib import Path

VERSION = "0.45.7.57-r57.12-dashboard-r3-session-pnl-split-audit"
TARGET = Path("dashboard/r57_12_read_only_dashboard.py")
REQUIRED_TEXT = [
    "R57_12_READ_ONLY_DASHBOARD_READY_SESSION_PNL_SPLIT",
    "Total Session PnL",
    "Open Unrealized PnL",
    "Total Session R",
    "Open Unrealized R",
    "total_session_pnl_usd",
    "open_unrealized_pnl_usd",
    "total_session_r",
    "open_unrealized_r",
    "closed_realized_r",
    "closed realized + open unrealized",
    "current open portfolio only",
    "closed_realized_r + open_unrealized_r",
    "realized_closed_pnl_usd + open_unrealized_pnl_usd",
    "dashboard_read_only",
    "payload_writer_enabled",
    "market_data_fetch_enabled",
    "order_endpoint_used",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading",
]
FORBIDDEN_TEXT = [
    "realized_r_from_rows * 200.0",
    "requests.post",
    "requests.delete",
    "api/v3/order",
    "fapi/v1/order",
    "sapi/",
    "X-MBX-APIKEY",
    "HMAC",
    "create_order",
    "real_order_submitted=True",
    "live_trading=True",
]


def audit() -> dict:
    failures = []
    findings = []
    if not TARGET.exists():
        failures.append(f"MISSING_FILE:{TARGET}")
        text = ""
    else:
        text = TARGET.read_text(encoding="utf-8")
        try:
            ast.parse(text)
            findings.append("PYTHON_AST_PARSE_PASS")
        except SyntaxError as exc:
            failures.append(f"PYTHON_AST_PARSE_FAIL:{exc}")

    for item in REQUIRED_TEXT:
        if item in text:
            findings.append(f"REQUIRED_TEXT_PRESENT:{item}")
        else:
            failures.append(f"REQUIRED_TEXT_MISSING:{item}")

    for item in FORBIDDEN_TEXT:
        if item in text:
            failures.append(f"FORBIDDEN_TEXT_PRESENT:{item}")
        else:
            findings.append(f"FORBIDDEN_TEXT_ABSENT:{item}")

    if "socketserver.TCPServer" in text:
        findings.append("LOCAL_HTTP_SERVER_PRESENT")
    else:
        failures.append("LOCAL_HTTP_SERVER_MISSING")

    return {
        "r57_12_dashboard_total_open_pnl_split_audit_status": "PASS" if not failures else "FAIL",
        "overall_status": "PASS" if not failures else "FAIL",
        "version": VERSION,
        "finding_count": len(findings) + len(failures),
        "pass_count": len(findings),
        "fail_count": len(failures),
        "failures": failures,
    }


def main() -> None:
    result = audit()
    for key, value in result.items():
        print(f"{key}={value}")
    if result["failures"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
