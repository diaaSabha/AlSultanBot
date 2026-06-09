from __future__ import annotations

import ast
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = [
    "research/smart_growth_decision_stack_integrity_no_leakage_review.py",
    "tools/audit_step_r10_2_decision_stack_integrity_no_leakage.py",
    "tests/test_smart_growth_decision_stack_integrity_no_leakage_review.py",
    "docs/SMART_GROWTH_DECISION_STACK_INTEGRITY_NO_LEAKAGE_REVIEW.md",
    "STEP_R10_2_INSTALL_AND_RUN.md",
]

REQUIRED_RUNTIME_TOKENS = [
    "DECISION_STACK_INTEGRITY_NO_LEAKAGE_REVIEW_COMPLETED",
    "DECISION_STACK_INTEGRITY_NO_LEAKAGE_REVIEW_READY_FOR_WALK_FORWARD",
    "POST_TRADE_COLUMN_TOKENS",
    "decision_input_schema_passed",
    "leakage_column_audit_passed",
    "post_trade_column_used_for_decision",
    "future_outcome_column_used_for_decision",
    "realized_pnl_used_for_decision",
    "paper_execution_enabled",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading_enabled",
]

FORBIDDEN_RUNTIME_TOKENS = [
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


@dataclass(frozen=True)
class AuditFinding:
    status: str
    code: str
    detail: str


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


def _ast_ok(path: Path) -> bool:
    try:
        ast.parse(_read(path))
        return True
    except SyntaxError:
        return False


def run_audit() -> Dict[str, object]:
    findings: List[AuditFinding] = []

    for rel in REQUIRED_FILES:
        path = ROOT / rel
        findings.append(AuditFinding("PASS" if path.exists() else "FAIL", "FILE_EXISTS", rel))
        if path.suffix == ".py" and path.exists():
            findings.append(AuditFinding("PASS" if _ast_ok(path) else "FAIL", "AST_PARSE", rel))

    runtime = ROOT / "research/smart_growth_decision_stack_integrity_no_leakage_review.py"
    text = _read(runtime) if runtime.exists() else ""
    for token in REQUIRED_RUNTIME_TOKENS:
        findings.append(AuditFinding("PASS" if token in text else "FAIL", f"REQUIRED_TOKEN::{token}", str(runtime.relative_to(ROOT))))
    for token in FORBIDDEN_RUNTIME_TOKENS:
        findings.append(AuditFinding("PASS" if token not in text else "FAIL", f"FORBIDDEN_TOKEN::{token}", str(runtime.relative_to(ROOT))))

    test_file = ROOT / "tests/test_smart_growth_decision_stack_integrity_no_leakage_review.py"
    test_text = _read(test_file) if test_file.exists() else ""
    for token in [
        "test_ready_when_source_decision_stack_is_clean",
        "test_blocks_post_trade_or_future_columns",
        "test_audit_passes",
        "run_default_decision_stack_integrity_no_leakage_review",
    ]:
        findings.append(AuditFinding("PASS" if token in test_text else "FAIL", f"TEST_TOKEN::{token}", str(test_file.relative_to(ROOT))))

    fail_count = sum(1 for item in findings if item.status != "PASS")
    return {
        "audit_status": "STEP_R10_2_DECISION_STACK_INTEGRITY_NO_LEAKAGE_AUDIT_COMPLETED",
        "audit_decision": "STEP_R10_2_AUDIT_PASS" if fail_count == 0 else "STEP_R10_2_AUDIT_FAIL",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "finding_count": len(findings),
        "pass_count": len(findings) - fail_count,
        "fail_count": fail_count,
        "findings": findings,
        "findings_as_dicts": [asdict(item) for item in findings],
        "real_data_only": True,
        "virtual_trader_only": True,
        "paper_execution_enabled": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "blocker_summary": [item.code for item in findings if item.status != "PASS"],
    }


if __name__ == "__main__":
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
    raise SystemExit(0 if report["overall_status"] == "PASS" else 1)
