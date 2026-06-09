"""Static audit for r57.7 Controlled Paper Portfolio Start Review."""
from __future__ import annotations

import json
from pathlib import Path

VERSION = "0.45.7.57-r57.7-audit"

REQUIRED_FILES = [
    "data/autoedge_controlled_paper_portfolio_start_review_r57_7.py",
    "tests/test_autoedge_controlled_paper_portfolio_start_review_r57_7.py",
    "docs/R57_7_CONTROLLED_PAPER_PORTFOLIO_START_REVIEW.md",
    "README_R57_7.txt",
]

REQUIRED_TOKENS = [
    "SOURCE_R57_6_REPORT_JSON",
    "r57_7_controlled_paper_portfolio_start_review_report.json",
    "controlled_paper_portfolio_start_review_passed",
    "portfolio_start_readiness_passed",
    "operator_approval_required",
    "operator_approval_granted",
    "controlled_paper_portfolio_start_allowed",
    "paper_portfolio_start_allowed",
    "runtime_activation_created",
    "runner_execution_started",
    "risk_engine_final_authority",
    "No Orders / No Live Trading / No Runtime Activation",
]

FORBIDDEN_TOKENS = [
    "requests.post(",
    "requests.put(",
    "requests.delete(",
    "create_order(",
    "place_order(",
    "/api/v3/order",
    "/fapi/v1/order",
    "signed_request(",
    "PRIVATE_ENDPOINT",
    "API_SECRET",
]


def audit(root: Path) -> dict:
    findings = []

    def add(name: str, passed: bool, detail: str = "") -> None:
        findings.append({"name": name, "passed": bool(passed), "detail": detail})

    for rel in REQUIRED_FILES:
        add(f"FILE_EXISTS:{rel}", (root / rel).exists(), rel)

    module_path = root / REQUIRED_FILES[0]
    module_text = module_path.read_text(encoding="utf-8") if module_path.exists() else ""
    for token in REQUIRED_TOKENS:
        add(f"TOKEN_PRESENT:{token}", token in module_text, token)

    for token in FORBIDDEN_TOKENS:
        add(f"FORBIDDEN_TOKEN_ABSENT:{token}", token not in module_text, token)

    # Ensure the step cannot approve runtime activation by construction.
    add(
        "RUNTIME_ACTIVATION_FALSE_LITERAL_PRESENT",
        "runtime_activation_created = False" in module_text,
        "runtime activation must remain false in this review-only step",
    )
    add(
        "RUNNER_EXECUTION_FALSE_LITERAL_PRESENT",
        "runner_execution_started = False" in module_text,
        "runner execution must remain false in this review-only step",
    )
    add(
        "START_ALLOWED_FALSE_LITERAL_PRESENT",
        "controlled_paper_portfolio_start_allowed = False" in module_text,
        "start allowed must remain false in r57.7",
    )

    pass_count = sum(1 for item in findings if item["passed"])
    fail_count = len(findings) - pass_count
    return {
        "r57_7_audit_status": "PASS" if fail_count == 0 else "FAIL",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "version": VERSION,
        "finding_count": len(findings),
        "pass_count": pass_count,
        "fail_count": fail_count,
        "failures": [item for item in findings if not item["passed"]],
    }


def main() -> int:
    result = audit(Path.cwd())
    for key in ["r57_7_audit_status", "overall_status", "version", "finding_count", "pass_count", "fail_count", "failures"]:
        print(f"{key}={result[key]}")
    return 0 if result["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
