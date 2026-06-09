"""Static audit for r57.18 controlled regime-aware paper observation start review."""
from __future__ import annotations

import ast
from pathlib import Path
from typing import Dict, List

VERSION = "0.45.7.57-r57.18-audit"
REQUIRED_FILES = [
    Path("data/controlled_regime_aware_paper_observation_start_review_r57_18.py"),
    Path("tests/test_controlled_regime_aware_paper_observation_start_review_r57_18.py"),
    Path("docs/R57_18_CONTROLLED_REGIME_AWARE_PAPER_OBSERVATION_START_REVIEW.md"),
]
REQUIRED_TOKENS = [
    "REGIME_BEFORE_CANDIDATE_SELECTION",
    "EXTREME_BULL_SHORT_BLOCK",
    "HWM_PROFIT_LOCKING_READY",
    "REGIME_AWARE_CIRCUIT_BREAKER_READY",
    "NO_ORDER_REQUESTS_CREATED",
    "PUBLIC_DATA_PAPER_ONLY",
    "paper_observation_runtime_started",
    "runner_start_allowed",
    "private_endpoint_used",
    "signed_request_used",
    "order_endpoint_used",
]
FORBIDDEN_TOKENS = [
    "send_order(",
    "create_order(",
    "/api/v3/order",
    "fapi/v1/order",
    "apiKey",
    "secretKey",
]


def run_audit(root: Path | str = ".") -> Dict[str, object]:
    root = Path(root)
    findings: List[Dict[str, object]] = []

    for rel in REQUIRED_FILES:
        path = root / rel
        findings.append({"check": f"FILE_EXISTS:{rel.as_posix()}", "passed": path.exists()})
        if path.exists() and path.suffix == ".py":
            try:
                ast.parse(path.read_text(encoding="utf-8"))
                syntax_ok = True
            except SyntaxError:
                syntax_ok = False
            findings.append({"check": f"PYTHON_SYNTAX:{rel.as_posix()}", "passed": syntax_ok})

    module_path = root / REQUIRED_FILES[0]
    text = module_path.read_text(encoding="utf-8") if module_path.exists() else ""
    for token in REQUIRED_TOKENS:
        findings.append({"check": f"REQUIRED_TOKEN:{token}", "passed": token in text})
    for token in FORBIDDEN_TOKENS:
        findings.append({"check": f"FORBIDDEN_TOKEN_ABSENT:{token}", "passed": token not in text})

    safety_literals = [
        '"runner_start_allowed": False',
        '"activation_allowed": False',
        '"paper_order_request_created": False',
        '"real_order_request_created": False',
        '"live_trading": False',
    ]
    for literal in safety_literals:
        findings.append({"check": f"SAFETY_LITERAL:{literal}", "passed": literal in text})

    fail = [row for row in findings if not row["passed"]]
    return {
        "r57_18_controlled_regime_aware_paper_observation_start_review_audit_status": "PASS" if not fail else "FAIL",
        "overall_status": "PASS" if not fail else "FAIL",
        "version": VERSION,
        "finding_count": len(findings),
        "pass_count": len(findings) - len(fail),
        "fail_count": len(fail),
        "failures": [row["check"] for row in fail],
    }


def main() -> None:
    report = run_audit(Path("."))
    for key in [
        "r57_18_controlled_regime_aware_paper_observation_start_review_audit_status",
        "overall_status", "version", "finding_count", "pass_count", "fail_count", "failures",
    ]:
        print(f"{key}={report[key]}")


if __name__ == "__main__":
    main()
