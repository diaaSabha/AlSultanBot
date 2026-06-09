from __future__ import annotations

import ast
from pathlib import Path

REQUIRED_FILES = [
    "data/virtual_paper_observation_runner_r60_18.py",
    "data/official_dashboard_r60_18.py",
    "tools/audit_r60_18_hf6_strict_dashboard_repair.py",
    "tests/test_r60_18_hf6_strict_dashboard_repair.py",
]

REQUIRED_RUNNER_TERMS = [
    "STRICT_ONLY_MODE = True",
    "OBSERVATION_MODE_ALLOWED = False",
    "STRICT_ALLOCATION_USD = 29.4",
    "ENTRY_MODE_STRICT = \"STRICT_APPROVED\"",
    "observation_entry_count\": 0",
    "strict_approved",
    "real_order_submitted",
    "live_trading",
]

REQUIRED_DASHBOARD_TERMS = [
    "Official Al Sultan Trading Dashboard",
    "risk",
    "exit_engine",
    "calibration",
    "governance",
    "gate_decision_from",
    "BLOCKED",
    "SIGNAL_ONLY",
]

_FORBIDDEN_PARTS = [
    (".", "create_order", "("),
    (".", "submit_order", "("),
    ("real_order_submitted", "=", "True"),
    ("live_trading", "=", "True"),
    ("OBSERVATION_MODE_ALLOWED = True",),
]


def _forbidden_terms() -> list[str]:
    return ["".join(parts) for parts in _FORBIDDEN_PARTS]


def run_audit() -> dict:
    root = Path.cwd()
    findings = []

    def add(check, detail, passed):
        findings.append({"check": check, "detail": detail, "status": "PASS" if passed else "FAIL"})

    for rel in REQUIRED_FILES:
        add("REQUIRED_FILE", rel, (root / rel).exists())

    runner = root / "data/virtual_paper_observation_runner_r60_18.py"
    dash = root / "data/official_dashboard_r60_18.py"
    for p in [runner, dash]:
        text = p.read_text(encoding="utf-8") if p.exists() else ""
        try:
            ast.parse(text)
            add("AST_PARSE", str(p), True)
        except Exception as exc:
            add("AST_PARSE", repr(exc), False)

    runner_text = runner.read_text(encoding="utf-8") if runner.exists() else ""
    dash_text = dash.read_text(encoding="utf-8") if dash.exists() else ""
    for term in REQUIRED_RUNNER_TERMS:
        add(f"RUNNER_REQUIRED::{term}", term, term in runner_text)
    for term in REQUIRED_DASHBOARD_TERMS:
        add(f"DASH_REQUIRED::{term}", term, term in dash_text)
    all_text = runner_text + "\n" + dash_text
    for term in _forbidden_terms():
        add(f"FORBIDDEN::{term}", term, term not in all_text)

    fail_count = sum(1 for f in findings if f["status"] == "FAIL")
    return {"audit_name": "R60_18_HF6_STRICT_DASHBOARD_REPAIR_AUDIT", "overall_status": "PASS" if fail_count == 0 else "FAIL", "pass_count": len(findings)-fail_count, "fail_count": fail_count, "findings": findings}


def main():
    report = run_audit()
    print(f"r60_18_hf6_strict_dashboard_repair_audit_status={report['overall_status']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    print(f"failures={[f for f in report['findings'] if f['status'] == 'FAIL']}")


if __name__ == "__main__":
    main()
