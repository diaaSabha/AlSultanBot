"""Static audit for Step r10.4 Decision Stack Monte Carlo Review."""
from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = [
    Path("research/smart_growth_decision_stack_monte_carlo_review.py"),
    Path("tools/audit_step_r10_4_decision_stack_monte_carlo.py"),
    Path("tests/test_smart_growth_decision_stack_monte_carlo_review.py"),
    Path("docs/SMART_GROWTH_DECISION_STACK_MONTE_CARLO_REVIEW.md"),
    Path("STEP_R10_4_INSTALL_AND_RUN.md"),
]

RUNTIME_FILE = Path("research/smart_growth_decision_stack_monte_carlo_review.py")
TEST_FILE = Path("tests/test_smart_growth_decision_stack_monte_carlo_review.py")

REQUIRED_TOKENS = [
    "DECISION_STACK_MONTE_CARLO_REVIEW_COMPLETED",
    "DECISION_STACK_MONTE_CARLO_REVIEW_READY_FOR_RISK_CAPITAL_LAYER",
    "monte_carlo_pass_share_percent",
    "average_decision_flip_percent",
    "candidate_survival_rate_created",
    "noise_robustness_review_created",
    "decision_flip_review_created",
    "degradation_review_created",
    "paper_execution_enabled",
    "paper_order_request_created",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading_enabled",
    "next_risk_capital_layer_review_required",
]

FORBIDDEN_TOKENS = [
    "requests.",
    "httpx.",
    "Client(",
    "AsyncClient(",
    "futures_create",
    "margin_create",
    "new_order",
    "submit_order",
    "send_order",
    "place_order",
    "paper_order_request_created=True",
    "real_order_request_created=True",
    "real_order_submitted=True",
    "live_trading_enabled=True",
]

TEST_TOKENS = [
    "test_ready_when_decision_stack_is_noise_robust",
    "test_blocks_when_walk_forward_report_missing",
    "test_blocks_when_run_count_below_minimum",
    "test_audit_passes",
    "run_default_decision_stack_monte_carlo_review",
]


@dataclass(frozen=True)
class AuditFinding:
    status: str
    code: str
    detail: str


def _read(path: Path) -> str:
    return (ROOT / path).read_text(encoding="utf-8", errors="ignore")


def _ast(path: Path) -> bool:
    try:
        ast.parse(_read(path))
        return True
    except SyntaxError:
        return False


def run_audit() -> Dict[str, object]:
    findings: List[AuditFinding] = []
    for path in REQUIRED_FILES:
        exists = (ROOT / path).exists()
        findings.append(AuditFinding("PASS" if exists else "FAIL", "FILE_EXISTS", str(path)))
        if exists and path.suffix == ".py":
            findings.append(AuditFinding("PASS" if _ast(path) else "FAIL", "AST_PARSE", str(path)))

    runtime_text = _read(RUNTIME_FILE) if (ROOT / RUNTIME_FILE).exists() else ""
    for token in REQUIRED_TOKENS:
        findings.append(AuditFinding("PASS" if token in runtime_text else "FAIL", f"REQUIRED_TOKEN::{token}", str(RUNTIME_FILE)))
    for token in FORBIDDEN_TOKENS:
        findings.append(AuditFinding("PASS" if token not in runtime_text else "FAIL", f"FORBIDDEN_TOKEN::{token}", str(RUNTIME_FILE)))

    test_text = _read(TEST_FILE) if (ROOT / TEST_FILE).exists() else ""
    for token in TEST_TOKENS:
        findings.append(AuditFinding("PASS" if token in test_text else "FAIL", f"TEST_TOKEN::{token}", str(TEST_FILE)))

    fail_count = sum(1 for item in findings if item.status != "PASS")
    report = {
        "audit_status": "STEP_R10_4_DECISION_STACK_MONTE_CARLO_AUDIT_COMPLETED",
        "audit_decision": "STEP_R10_4_AUDIT_PASS" if fail_count == 0 else "STEP_R10_4_AUDIT_FAIL",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "finding_count": len(findings),
        "pass_count": len(findings) - fail_count,
        "fail_count": fail_count,
        "findings": findings,
        "findings_as_dicts": [item.__dict__ for item in findings],
        "real_data_only": True,
        "virtual_trader_only": True,
        "paper_execution_enabled": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "blocker_summary": sorted({item.code for item in findings if item.status != "PASS"}),
    }
    return report


def main() -> int:
    report = run_audit()
    for key in [
        "audit_status",
        "audit_decision",
        "overall_status",
        "finding_count",
        "pass_count",
        "fail_count",
        "real_data_only",
        "virtual_trader_only",
        "paper_execution_enabled",
        "real_order_request_created",
        "real_order_submitted",
        "live_trading_enabled",
        "blocker_summary",
    ]:
        print(f"{key}={report[key]}")
    return 0 if report["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
