from __future__ import annotations

import ast
from pathlib import Path

TARGET = Path("data/r60_18_hf10_continuous_supervisor.py")

REQUIRED = [
    "HF10D_CHILD_LAUNCH_REPAIR_APPLIED",
    "HF10D_CHILD_RUNNER_MODULE",
    "data.virtual_paper_observation_runner_r60_18",
    "_hf10d_rewrite_child_command",
    "subprocess.run = _hf10d_subprocess_run",
    "subprocess.Popen = _hf10d_subprocess_popen",
    "EXPECTED_PROJECT_VENV_PYTHON",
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
        "audit_name": "R60_18_HF10D_CHILD_LAUNCH_REPAIR_AUDIT",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "pass_count": len(findings) - fail_count,
        "fail_count": fail_count,
        "findings": findings,
    }

def main() -> None:
    report = run_audit()
    print(f"r60_18_hf10d_child_launch_repair_audit_status={report['overall_status']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    print(f"failures={[f for f in report['findings'] if f['status'] == 'FAIL']}")

if __name__ == "__main__":
    main()
