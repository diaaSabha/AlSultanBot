from __future__ import annotations

import ast
import json
from pathlib import Path

TARGET = Path("data/institutional_entry_refinement_r60_4_r2.py")
REPORT_PATH = Path("memory/institutional_runner_v2/r60_18_hf9b_soft_variable_fix_report.json")
BAD_LINE = 'entry_soft_block_codes.append("TRUE_EMA_STACK_NOT_BULLISH_SOFT_WARNING")'
GOOD_LINE = 'soft.append("TRUE_EMA_STACK_NOT_BULLISH_SOFT_WARNING")'
MARKER = "HF9B_TRUE_EMA_STACK_SOFT_VARIABLE_FIX_APPLIED = True"


def run_audit() -> dict:
    findings = []

    def add(check: str, detail: str, passed: bool):
        findings.append({"check": check, "detail": detail, "status": "PASS" if passed else "FAIL"})

    add("TARGET_EXISTS", str(TARGET), TARGET.exists())
    text = TARGET.read_text(encoding="utf-8") if TARGET.exists() else ""

    try:
        ast.parse(text)
        add("AST_PARSE", str(TARGET), True)
    except Exception as exc:
        add("AST_PARSE", repr(exc), False)

    add("BAD_LINE_REMOVED", BAD_LINE, BAD_LINE not in text)
    add("GOOD_LINE_PRESENT", GOOD_LINE, GOOD_LINE in text)
    add("HF9B_MARKER_PRESENT", MARKER, MARKER in text)
    add("PATCH_REPORT_EXISTS", str(REPORT_PATH), REPORT_PATH.exists())

    if REPORT_PATH.exists():
        try:
            report = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
        except Exception:
            report = {}
        add("REPORT_GOOD_LINE_PRESENT", str(report.get("good_line_present")), report.get("good_line_present") is True)
        add("REPORT_BAD_LINE_REMAINING_FALSE", str(report.get("bad_line_remaining")), report.get("bad_line_remaining") is False)

    add("NO_CREATE_ORDER", ".create_order(", ".create_order(" not in text)
    add("NO_SUBMIT_ORDER", ".submit_order(", ".submit_order(" not in text)
    add("NO_REAL_ORDER_TRUE", "real_order_submitted = True", "real_order_submitted = True" not in text)
    add("NO_LIVE_TRADING_TRUE", "live_trading = True", "live_trading = True" not in text)

    fail_count = sum(1 for f in findings if f["status"] == "FAIL")
    return {
        "audit_name": "R60_18_HF9B_SOFT_VARIABLE_FIX_AUDIT",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "pass_count": len(findings) - fail_count,
        "fail_count": fail_count,
        "findings": findings,
    }


def main() -> None:
    report = run_audit()
    print(f"r60_18_hf9b_soft_variable_fix_audit_status={report['overall_status']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    print(f"failures={[f for f in report['findings'] if f['status'] == 'FAIL']}")


if __name__ == "__main__":
    main()
