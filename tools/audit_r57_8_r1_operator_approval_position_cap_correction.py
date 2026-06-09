"""Audit for r57.8-r1 Operator Approval Position Cap Correction."""
from __future__ import annotations

import ast
from pathlib import Path
from typing import Any, Dict, List

VERSION = "0.45.7.57-r57.8-r1-audit"
MODULE_PATH = Path("data/autoedge_operator_approval_position_cap_correction_r57_8_r1.py")
TEST_PATH = Path("tests/test_autoedge_operator_approval_position_cap_correction_r57_8_r1.py")
DOC_PATH = Path("docs/R57_8_R1_OPERATOR_APPROVAL_POSITION_CAP_CORRECTION.md")
README_PATH = Path("README_R57_8_R1.txt")

REQUIRED_STRINGS = [
    "REQUIRED_CORRECTED_MAX_POSITIONS = 5",
    "EXPECTED_SOURCE_MAX_POSITIONS = 3",
    "POSITION_CAP_CORRECTION_ACKNOWLEDGEMENT_REQUIRED",
    "controlled_paper_portfolio_start_allowed",
    "paper_portfolio_start_allowed",
    "auto_start_blocked",
    "next_manual_start_allowed",
    "runner_execution_started",
    "runtime_activation_created",
    "R57_8_R1_OPERATOR_APPROVAL_POSITION_CAP_CORRECTION_PASSED_READY_FOR_R57_9_MANUAL_START_NO_AUTO_START",
]

FORBIDDEN_RUNTIME_PATTERNS = [
    "requests.post(",
    "requests.put(",
    "requests.delete(",
    "create_order",
    "futures_create_order",
    "private_post",
    "/api/v3/order",
    "/fapi/v1/order",
    "signed_request(",
    "api_secret",
    "live_trading = True",
    "runtime_activation_created\": True",
    "runner_execution_started\": True",
]


def audit_file_exists(path: Path) -> Dict[str, Any]:
    return {"finding": f"FILE_EXISTS:{path.as_posix()}", "passed": path.exists(), "detail": str(path)}


def main() -> int:
    findings: List[Dict[str, Any]] = []
    for path in [MODULE_PATH, TEST_PATH, DOC_PATH, README_PATH]:
        findings.append(audit_file_exists(path))

    module_text = MODULE_PATH.read_text(encoding="utf-8") if MODULE_PATH.exists() else ""
    for required in REQUIRED_STRINGS:
        findings.append({
            "finding": f"REQUIRED_STRING:{required}",
            "passed": required in module_text,
            "detail": required,
        })

    for forbidden in FORBIDDEN_RUNTIME_PATTERNS:
        findings.append({
            "finding": f"FORBIDDEN_RUNTIME_PATTERN_ABSENT:{forbidden}",
            "passed": forbidden not in module_text,
            "detail": forbidden,
        })

    try:
        ast.parse(module_text)
        syntax_ok = True
        syntax_detail = "OK"
    except SyntaxError as exc:
        syntax_ok = False
        syntax_detail = str(exc)
    findings.append({"finding": "MODULE_AST_PARSE_OK", "passed": syntax_ok, "detail": syntax_detail})

    try:
        ast.parse(TEST_PATH.read_text(encoding="utf-8"))
        test_syntax_ok = True
        test_syntax_detail = "OK"
    except Exception as exc:
        test_syntax_ok = False
        test_syntax_detail = str(exc)
    findings.append({"finding": "TEST_AST_PARSE_OK", "passed": test_syntax_ok, "detail": test_syntax_detail})

    fail = [finding for finding in findings if not finding["passed"]]
    status = "PASS" if not fail else "FAIL"
    print(f"r57_8_r1_audit_status={status}")
    print(f"overall_status={status}")
    print(f"version={VERSION}")
    print(f"finding_count={len(findings)}")
    print(f"pass_count={len(findings) - len(fail)}")
    print(f"fail_count={len(fail)}")
    print(f"failures={[item['finding'] for item in fail]}")
    return 0 if not fail else 1


if __name__ == "__main__":
    raise SystemExit(main())
