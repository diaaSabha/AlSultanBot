from __future__ import annotations

import ast
import json
from pathlib import Path

REPORT_PATH = Path("memory/institutional_runner_v2/r60_18_hf9_ema_stack_soft_gate_repair_report.json")
TARGET_CODE = "TRUE_EMA_STACK_NOT_BULLISH"
SOFT_CODE = "TRUE_EMA_STACK_NOT_BULLISH_SOFT_WARNING"


def run_audit() -> dict:
    findings = []

    def add(check: str, detail: str, passed: bool):
        findings.append({"check": check, "detail": detail, "status": "PASS" if passed else "FAIL"})

    add("PATCH_REPORT_EXISTS", str(REPORT_PATH), REPORT_PATH.exists())
    report = {}
    if REPORT_PATH.exists():
        try:
            report = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
        except Exception:
            report = {}
    patched_files = report.get("patched_files", [])
    add("PATCHED_FILE_COUNT_GT_ZERO", str(len(patched_files)), len(patched_files) > 0)

    for item in patched_files:
        path = Path(item.get("path", ""))
        add("PATCHED_FILE_EXISTS", str(path), path.exists())
        text = path.read_text(encoding="utf-8", errors="ignore") if path.exists() else ""
        try:
            ast.parse(text)
            add("AST_PARSE", str(path), True)
        except Exception as exc:
            add("AST_PARSE", repr(exc), False)
        add("HF9_MARKER_PRESENT", str(path), "HF9_TRUE_EMA_STACK_5M_SOFT_GATE_REPAIR_APPLIED" in text)
        add("SOFT_CODE_PRESENT", str(path), SOFT_CODE in text)
        add("NO_CREATE_ORDER", str(path), ".create_order(" not in text)
        add("NO_SUBMIT_ORDER", str(path), ".submit_order(" not in text)
        add("NO_LIVE_TRADING_TRUE", str(path), "live_trading = True" not in text)
        add("NO_REAL_ORDER_TRUE", str(path), "real_order_submitted = True" not in text)

    fail_count = sum(1 for f in findings if f["status"] == "FAIL")
    return {
        "audit_name": "R60_18_HF9_EMA_STACK_SOFT_GATE_REPAIR_AUDIT",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "pass_count": len(findings) - fail_count,
        "fail_count": fail_count,
        "findings": findings,
    }


def main() -> None:
    report = run_audit()
    print(f"r60_18_hf9_ema_stack_soft_gate_repair_audit_status={report['overall_status']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    print(f"failures={[f for f in report['findings'] if f['status'] == 'FAIL']}")


if __name__ == "__main__":
    main()
