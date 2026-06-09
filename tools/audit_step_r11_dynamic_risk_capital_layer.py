"""Static audit for Step r11 Dynamic Risk & Capital Decision Layer Review."""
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
    Path("research/smart_growth_dynamic_risk_capital_layer_review.py"),
    Path("tools/audit_step_r11_dynamic_risk_capital_layer.py"),
    Path("tests/test_smart_growth_dynamic_risk_capital_layer_review.py"),
    Path("docs/SMART_GROWTH_DYNAMIC_RISK_CAPITAL_LAYER_REVIEW.md"),
    Path("STEP_R11_INSTALL_AND_RUN.md"),
]

REQUIRED_TOKENS = [
    "DYNAMIC_RISK_CAPITAL_DECISION_LAYER_REVIEW_COMPLETED",
    "DYNAMIC_RISK_CAPITAL_LAYER_READY_FOR_STRESS_TEST",
    "capped_fractional_kelly_created",
    "volatility_scaling_created",
    "drawdown_penalty_created",
    "portfolio_heat_guard_created",
    "risk_final_authority",
    "risk_decision_created",
    "capital_decision_created",
    "paper_execution_enabled",
    "paper_order_request_created",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading_enabled",
    "next_risk_capital_stress_test_required",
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
    "test_ready_when_source_monte_carlo_is_robust",
    "test_blocks_when_monte_carlo_is_missing",
    "test_drawdown_and_heat_can_block_risk",
    "test_audit_passes",
    "run_default_dynamic_risk_capital_layer_review",
]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


def _ast_ok(path: Path) -> bool:
    ast.parse(_read(path), filename=str(path))
    return True


def run_audit() -> Dict[str, object]:
    findings: List[AuditFinding] = []
    for path in REQUIRED_FILES:
        exists = path.exists()
        findings.append(AuditFinding("PASS" if exists else "FAIL", "FILE_EXISTS", str(path)))
        if exists and path.suffix == ".py":
            try:
                _ast_ok(path)
                findings.append(AuditFinding("PASS", "AST_PARSE", str(path)))
            except SyntaxError as exc:
                findings.append(AuditFinding("FAIL", "AST_PARSE", f"{path}: {exc}"))

    engine = Path("research/smart_growth_dynamic_risk_capital_layer_review.py")
    engine_text = _read(engine) if engine.exists() else ""
    for token in REQUIRED_TOKENS:
        findings.append(AuditFinding("PASS" if token in engine_text else "FAIL", f"REQUIRED_TOKEN::{token}", str(engine)))
    for token in FORBIDDEN_TOKENS:
        findings.append(AuditFinding("FAIL" if token in engine_text else "PASS", f"FORBIDDEN_TOKEN::{token}", str(engine)))

    test_path = Path("tests/test_smart_growth_dynamic_risk_capital_layer_review.py")
    test_text = _read(test_path) if test_path.exists() else ""
    for token in TEST_TOKENS:
        findings.append(AuditFinding("PASS" if token in test_text else "FAIL", f"TEST_TOKEN::{token}", str(test_path)))

    fail_count = sum(1 for item in findings if item.status == "FAIL")
    report = {
        "audit_status": "STEP_R11_DYNAMIC_RISK_CAPITAL_LAYER_AUDIT_COMPLETED",
        "audit_decision": "STEP_R11_AUDIT_PASS" if fail_count == 0 else "STEP_R11_AUDIT_FAIL",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "finding_count": len(findings),
        "pass_count": len(findings) - fail_count,
        "fail_count": fail_count,
        "findings": findings,
        "findings_as_dicts": [asdict(item) for item in findings],
        "real_data_only": True,
        "virtual_trader_only": True,
        "paper_execution_enabled": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "blocker_summary": sorted({item.code for item in findings if item.status == "FAIL"}),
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
        "paper_order_request_created",
        "real_order_request_created",
        "real_order_submitted",
        "live_trading_enabled",
        "blocker_summary",
    ]:
        print(f"{key}={report[key]}")
    return 0 if report["overall_status"] == "PASS" else 1

if __name__ == "__main__":
    raise SystemExit(main())
