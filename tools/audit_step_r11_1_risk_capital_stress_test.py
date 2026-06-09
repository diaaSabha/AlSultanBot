"""Static audit for Step r11.1 Risk & Capital Stress Test Review."""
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
    Path("research/smart_growth_risk_capital_stress_test_review.py"),
    Path("tools/audit_step_r11_1_risk_capital_stress_test.py"),
    Path("tests/test_smart_growth_risk_capital_stress_test_review.py"),
    Path("docs/SMART_GROWTH_RISK_CAPITAL_STRESS_TEST_REVIEW.md"),
    Path("STEP_R11_1_INSTALL_AND_RUN.md"),
]

REQUIRED_RESEARCH_TOKENS = [
    "RISK_CAPITAL_STRESS_TEST_COMPLETED",
    "RISK_CAPITAL_STRESS_TEST_READY_FOR_PORTFOLIO_GUARD_REVIEW",
    "risk_blocks_bad_conditions",
    "capital_reduces_under_stress",
    "drawdown_throttle_passed",
    "portfolio_heat_guard_passed",
    "kelly_cap_guard_passed",
    "risk_final_authority",
    "paper_execution_enabled",
    "paper_order_request_created",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading_enabled",
    "leverage_activation_allowed",
]

FORBIDDEN_RESEARCH_TOKENS = [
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
    "leverage_activation_allowed=True",
]

TEST_TOKENS = [
    "test_ready_when_stress_controls_pass",
    "test_blocks_when_source_risk_capital_missing",
    "test_combined_shock_is_blocked",
    "test_audit_passes",
    "run_default_risk_capital_stress_test_review",
]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


def _parse(path: Path) -> bool:
    try:
        ast.parse(_read(path))
        return True
    except SyntaxError:
        return False


def run_audit() -> Dict[str, object]:
    findings: List[AuditFinding] = []
    for file_path in REQUIRED_FILES:
        if file_path.exists():
            findings.append(AuditFinding("PASS", "FILE_EXISTS", str(file_path)))
            if file_path.suffix == ".py":
                findings.append(AuditFinding("PASS" if _parse(file_path) else "FAIL", "AST_PARSE", str(file_path)))
        else:
            findings.append(AuditFinding("FAIL", "FILE_EXISTS", str(file_path)))

    research_file = REQUIRED_FILES[0]
    research_text = _read(research_file) if research_file.exists() else ""
    for token in REQUIRED_RESEARCH_TOKENS:
        findings.append(AuditFinding("PASS" if token in research_text else "FAIL", f"REQUIRED_TOKEN::{token}", str(research_file)))
    for token in FORBIDDEN_RESEARCH_TOKENS:
        findings.append(AuditFinding("FAIL" if token in research_text else "PASS", f"FORBIDDEN_TOKEN::{token}", str(research_file)))

    test_file = REQUIRED_FILES[2]
    test_text = _read(test_file) if test_file.exists() else ""
    for token in TEST_TOKENS:
        findings.append(AuditFinding("PASS" if token in test_text else "FAIL", f"TEST_TOKEN::{token}", str(test_file)))

    fail_count = sum(1 for f in findings if f.status == "FAIL")
    report = {
        "audit_status": "STEP_R11_1_RISK_CAPITAL_STRESS_TEST_AUDIT_COMPLETED",
        "audit_decision": "STEP_R11_1_AUDIT_PASS" if fail_count == 0 else "STEP_R11_1_AUDIT_FAIL",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "finding_count": len(findings),
        "pass_count": len(findings) - fail_count,
        "fail_count": fail_count,
        "findings": findings,
        "findings_as_dicts": [asdict(f) for f in findings],
        "real_data_only": True,
        "virtual_trader_only": True,
        "paper_execution_enabled": False,
        "paperbroker_enabled": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "leverage_activation_allowed": False,
        "blocker_summary": sorted({f.code for f in findings if f.status == "FAIL"}),
    }
    return report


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
        "leverage_activation_allowed",
        "blocker_summary",
    ]:
        print(f"{key}={report[key]}")


if __name__ == "__main__":
    main()
