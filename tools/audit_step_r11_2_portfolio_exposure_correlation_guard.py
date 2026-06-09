from __future__ import annotations

import ast
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List


@dataclass(frozen=True)
class AuditFinding:
    status: str
    code: str
    detail: str


REQUIRED_FILES = [
    Path("research/smart_growth_portfolio_exposure_correlation_guard_review.py"),
    Path("tools/audit_step_r11_2_portfolio_exposure_correlation_guard.py"),
    Path("tests/test_smart_growth_portfolio_exposure_correlation_guard_review.py"),
    Path("docs/SMART_GROWTH_PORTFOLIO_EXPOSURE_CORRELATION_GUARD_REVIEW.md"),
    Path("STEP_R11_2_INSTALL_AND_RUN.md"),
]

RESEARCH_FILE = Path("research/smart_growth_portfolio_exposure_correlation_guard_review.py")
TEST_FILE = Path("tests/test_smart_growth_portfolio_exposure_correlation_guard_review.py")

REQUIRED_TOKENS = [
    "PORTFOLIO_EXPOSURE_CORRELATION_GUARD_REVIEW_COMPLETED",
    "PORTFOLIO_EXPOSURE_CORRELATION_GUARD_READY_FOR_EXIT_CONTRACT_REVIEW",
    "portfolio_exposure_guard_created",
    "portfolio_exposure_guard_passed",
    "correlation_proxy_created",
    "correlation_risk_guard_passed",
    "concentration_guard_created",
    "symbol_exposure_guard_created",
    "timeframe_exposure_guard_created",
    "market_state_exposure_guard_created",
    "rule_family_exposure_guard_created",
    "risk_final_authority",
    "next_exit_contract_review_required",
    "paper_execution_enabled",
    "paper_order_request_created",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading_enabled",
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
    "paper_order_request_created=True",
    "real_order_request_created=True",
    "real_order_submitted=True",
    "live_trading_enabled=True",
]

TEST_TOKENS = [
    "test_ready_when_portfolio_exposure_is_controlled",
    "test_blocks_when_portfolio_heat_exceeds_limit",
    "test_reduces_when_correlation_proxy_is_high",
    "test_audit_passes",
    "run_default_portfolio_exposure_correlation_guard_review",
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

    fail_count = sum(1 for f in findings if f.status == "FAIL")
    pass_count = sum(1 for f in findings if f.status == "PASS")
    return {
        "audit_status": "STEP_R11_2_PORTFOLIO_EXPOSURE_CORRELATION_GUARD_AUDIT_COMPLETED",
        "audit_decision": "STEP_R11_2_AUDIT_PASS" if fail_count == 0 else "STEP_R11_2_AUDIT_FAIL",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "finding_count": len(findings),
        "pass_count": pass_count,
        "fail_count": fail_count,
        "findings": findings,
        "findings_as_dicts": [asdict(f) for f in findings],
        "real_data_only": True,
        "virtual_trader_only": True,
        "paper_execution_enabled": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "blocker_summary": sorted({f.code for f in findings if f.status == "FAIL"}),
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
