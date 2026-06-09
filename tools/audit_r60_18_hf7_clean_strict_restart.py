from __future__ import annotations

import ast
from pathlib import Path

REQUIRED_FILES = [
    "data/virtual_paper_observation_runner_r60_18.py",
    "data/official_dashboard_r60_18.py",
    "tools/audit_r60_18_hf7_clean_strict_restart.py",
    "tests/test_r60_18_hf7_clean_strict_restart.py",
]

REQUIRED_RUNNER_TERMS = [
    "DEFAULT_ALLOCATION_USD = 29.4",
    "STRICT_ONLY_MODE = True",
    "OBSERVATION_MODE_ALLOWED = False",
    "--strict-only",
    "--allocation-usd",
    "archive_and_clean_state",
    "HALTED_INVALID_STALE_POSITION_REQUIRES_RESET",
    "ENTRY_MODE_STRICT",
]

REQUIRED_DASH_TERMS = [
    "Official Al Sultan Trading Dashboard",
    "ENTRY_BLOCKED_REVIEW_ONLY",
    "SIGNAL_ONLY",
    "risk",
    "exit_engine",
    "calibration",
    "governance",
]

FORBIDDEN_TERMS = [
    ".create_order(",
    ".submit_order(",
    "OBSERVATION_MODE_ALLOWED = True",
    "live_trading = True",
    "real_order_submitted = True",
]


def run_audit() -> dict:
    root = Path.cwd()
    findings = []
    def add(check: str, detail: str, passed: bool):
        findings.append({"check": check, "detail": detail, "status": "PASS" if passed else "FAIL"})
    for rel in REQUIRED_FILES:
        add("REQUIRED_FILE", rel, (root / rel).exists())
    runner = root / "data/virtual_paper_observation_runner_r60_18.py"
    dash = root / "data/official_dashboard_r60_18.py"
    texts = {}
    for p in [runner, dash]:
        text = p.read_text(encoding="utf-8") if p.exists() else ""
        texts[str(p)] = text
        try:
            ast.parse(text)
            add("AST_PARSE", str(p), True)
        except Exception as exc:
            add("AST_PARSE", repr(exc), False)
    runner_text = texts.get(str(runner), "")
    dash_text = texts.get(str(dash), "")
    for term in REQUIRED_RUNNER_TERMS:
        add(f"RUNNER_REQUIRED::{term}", term, term in runner_text)
    for term in REQUIRED_DASH_TERMS:
        add(f"DASH_REQUIRED::{term}", term, term in dash_text)
    all_text = runner_text + "\n" + dash_text
    for term in FORBIDDEN_TERMS:
        add(f"FORBIDDEN::{term}", term, term not in all_text)
    fail_count = sum(1 for f in findings if f["status"] == "FAIL")
    return {"audit_name": "R60_18_HF7_CLEAN_STRICT_RESTART_AUDIT", "overall_status": "PASS" if fail_count == 0 else "FAIL", "pass_count": len(findings)-fail_count, "fail_count": fail_count, "findings": findings}


def main() -> None:
    report = run_audit()
    print(f"r60_18_hf7_clean_strict_restart_audit_status={report['overall_status']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    print(f"failures={[f for f in report['findings'] if f['status'] == 'FAIL']}")


if __name__ == "__main__":
    main()
