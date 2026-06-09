from __future__ import annotations

import ast
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List


@dataclass(frozen=True)
class AuditFinding:
    status: str
    code: str
    detail: str


REQUIRED_FILES = [
    Path("research/dynamic_exit_plan_contract_arbitration_review.py"),
    Path("tools/audit_step_r12_dynamic_exit_plan_contract_arbitration.py"),
    Path("tests/test_dynamic_exit_plan_contract_arbitration_review.py"),
    Path("docs/DYNAMIC_EXIT_PLAN_CONTRACT_ARBITRATION_REVIEW.md"),
    Path("STEP_R12_INSTALL_AND_RUN.md"),
]

RESEARCH_FILE = Path("research/dynamic_exit_plan_contract_arbitration_review.py")
TEST_FILE = Path("tests/test_dynamic_exit_plan_contract_arbitration_review.py")

REQUIRED_TOKENS = [
    "DYNAMIC_EXIT_PLAN_CONTRACT_REVIEW_COMPLETED",
    "DYNAMIC_EXIT_CONTRACT_READY_FOR_EXIT_STRESS_TEST",
    "exit_contract_created",
    "time_decay_clause_created",
    "volatility_clause_created",
    "liquidity_clause_proxy_created",
    "exit_state_machine_created",
    "exit_arbitration_created",
    "liquidation_score_created",
    "VETO_EXIT",
    "PROBATION_TRAILING",
    "EXECUTION_REVIEW",
    "no_market_close_created",
    "market_close_order_created",
    "paper_execution_enabled",
    "paper_order_request_created",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading_enabled",
    "risk_final_authority",
    "conviction_score_proxy",
    "orderflow_imbalance_proxy",
    "time_penalty",
    "liquidation_score",
]

FORBIDDEN_TOKENS = [
    "requests" + ".",
    "httpx" + ".",
    "Client" + "(",
    "AsyncClient" + "(",
    "futures" + "_create",
    "margin" + "_create",
    "new" + "_order",
    "submit" + "_order",
    "send" + "_order",
    "place" + "_order",
    "market_close_order_created=True",
    "paper_order_request_created=True",
    "real_order_request_created=True",
    "real_order_submitted=True",
    "live_trading_enabled=True",
]

TEST_TOKENS = [
    "test_time_decay_clause_breaches_after_15_candles_without_1r",
    "test_volatility_clause_enters_emergency_above_2sigma",
    "test_arbitrator_vetoes_exit_when_conviction_and_orderflow_are_strong",
    "test_arbitrator_probation_when_score_is_middle",
    "test_arbitrator_execution_review_when_score_is_weak",
    "test_review_ready_and_no_execution",
    "test_audit_passes",
    "run_default_dynamic_exit_plan_contract_arbitration_review",
]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


def _ast_parse(path: Path) -> bool:
    try:
        ast.parse(_read(path))
        return True
    except SyntaxError:
        return False


def run_audit() -> Dict[str, object]:
    findings: List[AuditFinding] = []
    for file_path in REQUIRED_FILES:
        exists = file_path.exists()
        findings.append(AuditFinding("PASS" if exists else "FAIL", "FILE_EXISTS", str(file_path)))
        if exists and file_path.suffix == ".py":
            findings.append(AuditFinding("PASS" if _ast_parse(file_path) else "FAIL", "AST_PARSE", str(file_path)))

    research_text = _read(RESEARCH_FILE) if RESEARCH_FILE.exists() else ""
    test_text = _read(TEST_FILE) if TEST_FILE.exists() else ""

    for token in REQUIRED_TOKENS:
        findings.append(AuditFinding("PASS" if token in research_text else "FAIL", f"REQUIRED_TOKEN::{token}", str(RESEARCH_FILE)))

    for token in FORBIDDEN_TOKENS:
        findings.append(AuditFinding("FAIL" if token in research_text else "PASS", f"FORBIDDEN_TOKEN::{token}", str(RESEARCH_FILE)))

    for token in TEST_TOKENS:
        findings.append(AuditFinding("PASS" if token in test_text else "FAIL", f"TEST_TOKEN::{token}", str(TEST_FILE)))

    fail_count = sum(1 for item in findings if item.status == "FAIL")
    pass_count = sum(1 for item in findings if item.status == "PASS")

    return {
        "audit_status": "STEP_R12_DYNAMIC_EXIT_PLAN_CONTRACT_ARBITRATION_AUDIT_COMPLETED",
        "audit_decision": "STEP_R12_AUDIT_PASS" if fail_count == 0 else "STEP_R12_AUDIT_FAIL",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "finding_count": len(findings),
        "pass_count": pass_count,
        "fail_count": fail_count,
        "findings": findings,
        "findings_as_dicts": [asdict(item) for item in findings],
        "real_data_only": True,
        "virtual_trader_only": True,
        "paper_execution_enabled": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "blocker_summary": sorted({item.code for item in findings if item.status == "FAIL"}),
    }


def main() -> None:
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


if __name__ == "__main__":
    main()
