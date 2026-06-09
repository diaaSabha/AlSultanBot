"""Static audit for r57.17-r1 controlled regime-aware paper runner review hotfix.

This hotfix repairs the malformed audit script only. It does not change the
runner-review engine, budget logic, regime logic, or safety boundaries.
"""
from __future__ import annotations

import ast
from pathlib import Path
from typing import Dict, List, Tuple

VERSION = "0.45.7.57-r57.17-r1-audit"

REQUIRED_FILES = [
    Path("data/controlled_regime_aware_paper_runner_review_r57_17.py"),
    Path("tests/test_controlled_regime_aware_paper_runner_review_r57_17.py"),
    Path("docs/R57_17_CONTROLLED_REGIME_AWARE_PAPER_RUNNER_REVIEW.md"),
]

REQUIRED_TOKENS = [
    'VERSION = "0.45.7.57-r57.17"',
    "REGIME_BEFORE_CANDIDATE_SELECTION",
    "EXTREME_BULL_NO_NEW_SHORT_RULE",
    "confidence_budget_tiers_applied",
    "profit_locking_hwm_evaluated",
    "paper_order_request_created",
    "real_order_request_created",
    "live_trading",
    "runner_start_allowed",
]

FORBIDDEN_RUNTIME_TRUE_TOKENS = [
    "paper_order_request_created=True",
    "real_order_request_created=True",
    "real_order_submitted=True",
    "live_trading=True",
    "order_endpoint_used=True",
    "signed_request_used=True",
    "private_endpoint_used=True",
]


def _syntax_ok(path: Path) -> bool:
    try:
        ast.parse(path.read_text(encoding="utf-8"))
        return True
    except SyntaxError:
        return False


def run_audit() -> Dict[str, object]:
    findings: List[Tuple[str, bool]] = []

    for file_path in REQUIRED_FILES:
        findings.append((f"FILE_EXISTS:{file_path}", file_path.exists()))

    module_path = Path("data/controlled_regime_aware_paper_runner_review_r57_17.py")
    module_text = module_path.read_text(encoding="utf-8") if module_path.exists() else ""

    for token in REQUIRED_TOKENS:
        findings.append((f"TOKEN_PRESENT:{token}", token in module_text))

    for py_path in [path for path in REQUIRED_FILES if path.suffix == ".py"]:
        findings.append((f"SYNTAX_OK:{py_path}", py_path.exists() and _syntax_ok(py_path)))

    for token in FORBIDDEN_RUNTIME_TRUE_TOKENS:
        findings.append((f"FORBIDDEN_RUNTIME_TRUE_ABSENT:{token}", token not in module_text))

    failures = [name for name, passed in findings if not passed]
    return {
        "r57_17_controlled_regime_aware_paper_runner_review_audit_status": "PASS" if not failures else "FAIL",
        "overall_status": "PASS" if not failures else "FAIL",
        "version": VERSION,
        "finding_count": len(findings),
        "pass_count": len(findings) - len(failures),
        "fail_count": len(failures),
        "failures": failures,
    }


def main() -> int:
    report = run_audit()
    for key, value in report.items():
        print(f"{key}={value}")
    return 0 if report["overall_status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
