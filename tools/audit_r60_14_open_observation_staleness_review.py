from __future__ import annotations

import ast
from pathlib import Path

REQUIRED_FILES = [
    "data/live_public_paper_observation_staleness_review_r60_14.py",
    "tools/audit_r60_14_open_observation_staleness_review.py",
    "tests/test_live_public_paper_observation_staleness_review_r60_14.py",
]

REQUIRED_TERMS = [
    "R60_14_OPEN_OBSERVATION_STALENESS_DIAGNOSTIC_COMPLETED",
    "NO_CLOSURE_AFTER_60_CYCLES",
    "EXIT_NON_CLOSURE_CONFIRMED",
    "R60_15_EXIT_CANDIDATE_REPAIR_CONTRACT_NO_PARAMETER_PUBLISH",
    "continue_blind_collection_allowed",
    "parameter_change_applied",
    "private_endpoint_used",
    "signed_request_used",
    "order_endpoint_used",
    "real_order_submitted",
    "live_trading",
]

FORBIDDEN_TERMS = [
    ".create_order(",
    ".submit_order(",
    "signed_request_used=True",
    "private_endpoint_used=True",
    "order_endpoint_used=True",
    "real_order_submitted=True",
    "live_trading=True",
    "runtime_publish_allowed=True",
    "config_write_allowed=True",
]


def run_audit() -> dict:
    findings = []

    def add(check: str, detail: str, ok: bool):
        findings.append({"check": check, "detail": detail, "status": "PASS" if ok else "FAIL"})

    root = Path.cwd()
    for rel in REQUIRED_FILES:
        add("REQUIRED_FILE", rel, (root / rel).exists())

    module_path = root / "data/live_public_paper_observation_staleness_review_r60_14.py"
    text = module_path.read_text(encoding="utf-8") if module_path.exists() else ""

    try:
        ast.parse(text)
        add("AST_PARSE", str(module_path), True)
    except Exception as exc:
        add("AST_PARSE", repr(exc), False)

    for term in REQUIRED_TERMS:
        add(f"REQUIRED_TERM::{term}", term, term in text)

    for term in FORBIDDEN_TERMS:
        add(f"FORBIDDEN_TERM::{term}", term, term not in text)

    fail_count = sum(1 for f in findings if f["status"] == "FAIL")
    return {
        "audit_name": "R60_14_OPEN_OBSERVATION_STALENESS_REVIEW_AUDIT",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "pass_count": len(findings) - fail_count,
        "fail_count": fail_count,
        "findings": findings,
    }


def main() -> None:
    report = run_audit()
    print(f"r60_14_open_observation_staleness_review_audit_status={report['overall_status']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    print(f"failures={[f for f in report['findings'] if f['status'] == 'FAIL']}")


if __name__ == "__main__":
    main()
