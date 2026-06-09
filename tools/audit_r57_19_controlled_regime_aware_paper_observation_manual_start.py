"""Static audit for r57.19 controlled regime-aware paper observation manual start."""
from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any, Dict, List

VERSION = "0.45.7.57-r57.19-audit"
MODULE = Path("data") / "controlled_regime_aware_paper_observation_manual_start_r57_19.py"
TEST = Path("tests") / "test_controlled_regime_aware_paper_observation_manual_start_r57_19.py"
DOC = Path("docs") / "R57_19_CONTROLLED_REGIME_AWARE_PAPER_OBSERVATION_MANUAL_START.md"

REQUIRED_STRINGS = [
    "CONTROLLED_REGIME_AWARE_PAPER_OBSERVATION_MANUAL_START_COMPLETED",
    "SOURCE_R57_18_PASSED",
    "EXTREME_BULL_SHORT_BUDGET_ZERO",
    "PAPER_OBSERVATION_POSITION_OPENED",
    "NO_ORDER_REQUESTS_CREATED",
    "NO_PRIVATE_SIGNED_OR_ORDER_ENDPOINTS",
    "NO_REAL_ORDERS_OR_LIVE_TRADING",
    "paper_observation_runtime_started",
    "paper_order_request_created",
    "real_order_request_created",
    "live_trading",
]

FORBIDDEN_RUNTIME_SNIPPETS = [
    "requests.post(",
    "requests.delete(",
    "create_order(",
    "submit_order(",
    "new_order(",
    "SIGNED_REQUEST_ENABLED = True",
    "LIVE_TRADING_ENABLED = True",
]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def run_audit() -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []

    for path in [MODULE, TEST, DOC]:
        findings.append({"check": f"exists:{path.as_posix()}", "passed": path.exists()})

    module_text = _read(MODULE)
    try:
        ast.parse(module_text)
        syntax_ok = True
    except SyntaxError:
        syntax_ok = False
    findings.append({"check": "module_python_syntax_valid", "passed": syntax_ok})

    for token in REQUIRED_STRINGS:
        findings.append({"check": f"required_string:{token}", "passed": token in module_text})

    for token in FORBIDDEN_RUNTIME_SNIPPETS:
        findings.append({"check": f"forbidden_runtime_absent:{token}", "passed": token not in module_text})

    findings.extend([
        {"check": "manual_start_not_live_trading", "passed": '"live_trading": False' in module_text},
        {"check": "no_real_order_submission_flag", "passed": '"real_order_submitted": False' in module_text},
        {"check": "network_io_not_used", "passed": 'network_used = False' in module_text},
        {"check": "source_r57_18_required", "passed": "r57_18_controlled_regime_aware_paper_observation_start_review" in module_text},
    ])

    pass_count = sum(1 for item in findings if item["passed"])
    fail_count = len(findings) - pass_count
    return {
        "r57_19_controlled_regime_aware_paper_observation_manual_start_audit_status": "PASS" if fail_count == 0 else "FAIL",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "version": VERSION,
        "finding_count": len(findings),
        "pass_count": pass_count,
        "fail_count": fail_count,
        "failures": [item["check"] for item in findings if not item["passed"]],
    }


def main() -> int:
    report = run_audit()
    for key in [
        "r57_19_controlled_regime_aware_paper_observation_manual_start_audit_status",
        "overall_status", "version", "finding_count", "pass_count", "fail_count", "failures",
    ]:
        print(f"{key}={report[key]}")
    return 0 if report["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
