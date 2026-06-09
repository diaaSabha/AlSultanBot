"""Static audit for r57.8 Operator Approval + Manual Start Package."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List

VERSION = "0.45.7.57-r57.8-audit"
MODULE = Path("data/autoedge_operator_approval_manual_start_package_r57_8.py")
TEST = Path("tests/test_autoedge_operator_approval_manual_start_package_r57_8.py")
DOC = Path("docs/R57_8_OPERATOR_APPROVAL_MANUAL_START_PACKAGE.md")
README = Path("README_R57_8.txt")

REQUIRED_FILES = [MODULE, TEST, DOC, README]
REQUIRED_SNIPPETS = [
    "OPERATOR_APPROVAL_MANUAL_START_PACKAGE_COMPLETED",
    "operator_approval_required",
    "operator_approval_granted",
    "manual_start_package_created",
    "paper_portfolio_start_allowed",
    "auto_start_blocked",
    "runner_execution_started",
    "runtime_activation_created",
    "risk_engine_final_authority",
    "R57_9_MANUAL_CONTROLLED_PAPER_PORTFOLIO_START_PACKAGE_NO_REAL_ORDERS",
]
FORBIDDEN_PATTERNS = [
    r"requests\.post\s*\(",
    r"requests\.put\s*\(",
    r"create_order\s*\(",
    r"fapiPrivate",
    r"/api/v3/order",
    r"/fapi/v1/order",
    r"private_endpoint_used\s*=\s*True",
    r"signed_request_used\s*=\s*True",
    r"real_order_submitted\s*=\s*True",
    r"live_trading\s*=\s*True",
    r"runner_execution_started\s*=\s*True",
    r"runtime_activation_created\s*=\s*True",
]


def add_finding(findings: List[Dict[str, str]], name: str, passed: bool, detail: str = "") -> None:
    findings.append({"name": name, "passed": bool(passed), "detail": detail})


def main() -> int:
    findings: List[Dict[str, str]] = []

    for path in REQUIRED_FILES:
        add_finding(findings, f"FILE_EXISTS:{path.as_posix()}", path.exists(), str(path))

    module_text = MODULE.read_text(encoding="utf-8") if MODULE.exists() else ""
    for snippet in REQUIRED_SNIPPETS:
        add_finding(findings, f"REQUIRED_SNIPPET:{snippet}", snippet in module_text, snippet)

    for pattern in FORBIDDEN_PATTERNS:
        found = re.search(pattern, module_text, flags=re.IGNORECASE) is not None
        add_finding(findings, f"FORBIDDEN_PATTERN_ABSENT:{pattern}", not found, pattern)

    # Make sure the step is explicitly an approval/package step, not a runtime step.
    add_finding(findings, "NO_AUTO_START_DEFAULT_FALSE", '"auto_start_allowed": False' in module_text or '"auto_start_allowed", False' in module_text)
    add_finding(findings, "PAPER_START_ALLOWED_FALSE", '"paper_portfolio_start_allowed": False' in module_text)
    add_finding(findings, "NEXT_STEP_SEPARATE_MANUAL_START", "R57_9_MANUAL_CONTROLLED_PAPER_PORTFOLIO_START_PACKAGE_NO_REAL_ORDERS" in module_text)

    fail = [f for f in findings if not f["passed"]]
    status = "PASS" if not fail else "FAIL"
    print(f"r57_8_audit_status={status}")
    print(f"overall_status={status}")
    print(f"version={VERSION}")
    print(f"finding_count={len(findings)}")
    print(f"pass_count={len(findings) - len(fail)}")
    print(f"fail_count={len(fail)}")
    print("failures=" + json.dumps(fail, ensure_ascii=False))
    return 0 if not fail else 1


if __name__ == "__main__":
    raise SystemExit(main())
