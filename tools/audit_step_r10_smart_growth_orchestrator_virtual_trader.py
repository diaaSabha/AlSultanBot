from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Dict, List

REQUIRED_FILES = [
    Path("research/smart_growth_orchestrator_virtual_trader_review.py"),
    Path("tests/test_smart_growth_orchestrator_virtual_trader_review.py"),
    Path("tools/audit_step_r10_smart_growth_orchestrator_virtual_trader.py"),
    Path("tools/audit_step_r10_upstream_candidate_inputs.py"),
    Path("docs/SMART_GROWTH_ORCHESTRATOR_VIRTUAL_TRADER_DECISION_STACK_REVIEW.md"),
]

R10_TEXT_FILES = [
    Path("research/smart_growth_orchestrator_virtual_trader_review.py"),
    Path("tests/test_smart_growth_orchestrator_virtual_trader_review.py"),
    Path("docs/SMART_GROWTH_ORCHESTRATOR_VIRTUAL_TRADER_DECISION_STACK_REVIEW.md"),
]
FORBIDDEN_SNIPPETS = [
    "create_order(",
    "futures_create_order",
    "private_endpoint_used = True",
    "signed_request_used = True",
    "real_order_submitted = True",
    "live_trading_enabled = True",
    "api_key_required = True",
]
REQUIRED_SOURCE_SNIPPETS = [
    "DecisionStackPolicy",
    "load_candidate_records",
    "evaluate_candidate",
    "run_smart_growth_orchestrator_virtual_trader_review",
]


def _safe_read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except Exception:
        return ""


def run_audit() -> Dict[str, object]:
    passes: List[str] = []
    failures: List[str] = []

    for path in REQUIRED_FILES:
        if path.exists() and path.is_file():
            passes.append(f"FILE_EXISTS::{path}")
        else:
            failures.append(f"MISSING_FILE::{path}")

    for path in [p for p in REQUIRED_FILES if p.suffix == ".py" and p.exists()]:
        try:
            ast.parse(_safe_read(path), filename=str(path))
            passes.append(f"AST_PARSE::{path}")
        except SyntaxError as exc:
            failures.append(f"AST_PARSE_FAILED::{path}::{exc}")

    source_path = Path("research/smart_growth_orchestrator_virtual_trader_review.py")
    source = _safe_read(source_path)
    required_pairs = {
        "DecisionStackPolicy": "POLICY_PRESENT",
        "load_candidate_records": "LOADER_PRESENT",
        "evaluate_candidate": "EVALUATOR_PRESENT",
        "run_smart_growth_orchestrator_virtual_trader_review": "RUNNER_PRESENT",
        '"next_paperbroker_activation_allowed": False': "NO_PAPERBROKER_ACTIVATION_PRESENT",
        '"next_live_readiness_allowed": False': "NO_LIVE_READINESS_PRESENT",
        '"real_order_request_created": False': "NO_REAL_ORDER_REQUEST_PRESENT",
        '"real_order_submitted": False': "NO_REAL_ORDER_SUBMISSION_PRESENT",
        '"network_used": False': "NO_NETWORK_USED_PRESENT",
    }
    for snippet, code in required_pairs.items():
        if snippet in source:
            passes.append(code)
        else:
            failures.append(f"MISSING_REQUIRED_SNIPPET::{code}")

    for path in R10_TEXT_FILES:
        text = _safe_read(path)
        for snippet in FORBIDDEN_SNIPPETS:
            if snippet in text:
                failures.append(f"FORBIDDEN_SNIPPET::{snippet}::{path}")
            else:
                passes.append(f"FORBIDDEN_SNIPPET_ABSENT::{snippet}::{path}")

    report = {
        "audit_name": "audit_step_r10_smart_growth_orchestrator_virtual_trader",
        "overall_status": "PASS" if not failures else "FAIL",
        "pass_count": len(passes),
        "fail_count": len(failures),
        "failures": failures,
    }
    return report


if __name__ == "__main__":
    print(json.dumps(run_audit(), indent=2, ensure_ascii=False))
