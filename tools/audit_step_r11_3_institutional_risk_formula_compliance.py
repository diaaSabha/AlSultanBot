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
    Path("research/institutional_risk_formula_compliance_activation_calibration_review.py"),
    Path("tools/audit_step_r11_3_institutional_risk_formula_compliance.py"),
    Path("tests/test_institutional_risk_formula_compliance_activation_calibration_review.py"),
    Path("docs/INSTITUTIONAL_RISK_FORMULA_COMPLIANCE_ACTIVATION_CALIBRATION_REVIEW.md"),
    Path("STEP_R11_3_INSTALL_AND_RUN.md"),
]

RESEARCH_FILE = Path("research/institutional_risk_formula_compliance_activation_calibration_review.py")
TEST_FILE = Path("tests/test_institutional_risk_formula_compliance_activation_calibration_review.py")

REQUIRED_TOKENS = [
    "INSTITUTIONAL_RISK_FORMULA_COMPLIANCE_REVIEW_COMPLETED",
    "INSTITUTIONAL_RISK_FORMULA_COMPLIANCE_READY_FOR_EXIT_CONTRACT_REVIEW",
    "K = W - ((1 - W) / R)",
    "Allocated_Risk = Capital * (K * Fraction) * (OpScore / 100)",
    "Drawdown_Penalty = (Current_Equity / Peak_Equity) ** gamma",
    "Position_Size = Allocated_Risk_Amount / (sigma_current * Multiplier)",
    "kelly_raw",
    "kelly_capped",
    "fractional_kelly",
    "opportunity_score_used",
    "alpha_adjusted_risk_amount",
    "current_equity",
    "peak_equity",
    "drawdown_gamma",
    "drawdown_penalty",
    "sigma_current",
    "volatility_multiplier",
    "volatility_adjusted_position_size",
    "portfolio_heat_before",
    "portfolio_heat_after",
    "correlation_score",
    "correlation_action",
    "final_activation_band",
    "FORMULA_COMPLIANCE_FAILED",
    "ACTIVATION_CALIBRATION_ZERO_OR_TOO_LOW",
    "risk_final_authority",
    "next_paperbroker_activation_allowed",
    "next_live_readiness_allowed",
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
    "leverage_activation_allowed=True",
]

TEST_TOKENS = [
    "test_kelly_formula_is_exact",
    "test_drawdown_penalty_formula_is_exact",
    "test_volatility_position_size_formula_is_exact",
    "test_correlation_above_point_70_reduces_half",
    "test_correlation_above_point_90_vetoes",
    "test_review_ready_when_formula_compliant_and_activates",
    "test_audit_passes",
    "run_default_institutional_risk_formula_compliance_activation_calibration_review",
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
        "audit_status": "STEP_R11_3_INSTITUTIONAL_RISK_FORMULA_COMPLIANCE_AUDIT_COMPLETED",
        "audit_decision": "STEP_R11_3_AUDIT_PASS" if fail_count == 0 else "STEP_R11_3_AUDIT_FAIL",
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
