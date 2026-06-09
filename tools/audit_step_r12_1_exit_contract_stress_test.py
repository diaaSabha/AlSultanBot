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
    Path("research/exit_contract_stress_test_review.py"),
    Path("tools/audit_step_r12_1_exit_contract_stress_test.py"),
    Path("tests/test_exit_contract_stress_test_review.py"),
    Path("docs/EXIT_CONTRACT_STRESS_TEST_REVIEW.md"),
    Path("STEP_R12_1_INSTALL_AND_RUN.md"),
]

RESEARCH_FILE = Path("research/exit_contract_stress_test_review.py")
TEST_FILE = Path("tests/test_exit_contract_stress_test_review.py")

REQUIRED_TOKENS = [
    "EXIT_CONTRACT_STRESS_TEST_COMPLETED",
    "EXIT_CONTRACT_STRESS_TEST_READY_FOR_FULL_LIFECYCLE_REPLAY",
    "TIME_DECAY_FAILURE",
    "VOLATILITY_SHOCK",
    "LIQUIDITY_COLLAPSE",
    "FALSE_BREACH_WHIPSAW",
    "CONVICTION_DROP",
    "ORDERFLOW_REVERSAL_PROXY",
    "time_decay_failure_tested",
    "volatility_shock_tested",
    "liquidity_collapse_tested",
    "false_breach_whipsaw_tested",
    "conviction_drop_tested",
    "orderflow_reversal_proxy_tested",
    "arbitration_consistency_passed",
    "verdict_coverage_passed",
    "no_market_close_created",
    "market_close_order_created",
    "paper_execution_enabled",
    "paper_order_request_created",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading_enabled",
    "risk_final_authority",
    "next_full_lifecycle_replay_required",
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
    "test_time_decay_failure_scenario_passes",
    "test_volatility_shock_scenario_passes",
    "test_false_breach_whipsaw_veto_scenario_passes",
    "test_full_review_ready_and_no_execution",
    "test_audit_passes",
    "run_default_exit_contract_stress_test_review",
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
        "audit_status": "STEP_R12_1_EXIT_CONTRACT_STRESS_TEST_AUDIT_COMPLETED",
        "audit_decision": "STEP_R12_1_AUDIT_PASS" if fail_count == 0 else "STEP_R12_1_AUDIT_FAIL",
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
