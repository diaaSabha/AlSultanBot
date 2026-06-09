from __future__ import annotations

import ast
from pathlib import Path

TARGET = Path("data/r60_18_hf10_continuous_supervisor.py")

REQUIRED = [
    "HF10C_SYSTEM_PYTHON_KILL_SWITCH_APPLIED",
    "HF10C_REFUSED_SYSTEM_PYTHON",
    "EXPECTED_PROJECT_VENV_PYTHON",
    "CURRENT_PYTHON_EXECUTABLE",
    "sys.exit(88)",
]

FORBIDDEN = [
    ".create_order(",
    ".submit_order(",
    "real_order_submitted = True",
    "live_trading = True",
    "private_endpoint_used = True",
    "signed_request_used = True",
]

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

    for term in REQUIRED:
        add(f"REQUIRED::{term}", term, term in text)

    for term in FORBIDDEN:
        add(f"FORBIDDEN::{term}", term, term not in text)

    fail_count = sum(1 for f in findings if f["status"] == "FAIL")
    return {
        "audit_name": "R60_18_HF10C_SYSTEM_PYTHON_KILL_SWITCH_AUDIT",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "pass_count": len(findings) - fail_count,
        "fail_count": fail_count,
        "findings": findings,
    }

def main() -> None:
    report = run_audit()
    print(f"r60_18_hf10c_system_python_kill_switch_audit_status={report['overall_status']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    print(f"failures={[f for f in report['findings'] if f['status'] == 'FAIL']}")

if __name__ == "__main__":
    main()
