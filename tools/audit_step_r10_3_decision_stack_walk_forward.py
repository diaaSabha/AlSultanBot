from __future__ import annotations

import ast
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = [
    Path("research/smart_growth_decision_stack_walk_forward_review.py"),
    Path("tools/audit_step_r10_3_decision_stack_walk_forward.py"),
    Path("tests/test_smart_growth_decision_stack_walk_forward_review.py"),
    Path("docs/SMART_GROWTH_DECISION_STACK_WALK_FORWARD_REVIEW.md"),
    Path("STEP_R10_3_INSTALL_AND_RUN.md"),
]

REQUIRED_TOKENS = [
    "DECISION_STACK_WALK_FORWARD_REVIEW_COMPLETED",
    "DECISION_STACK_WALK_FORWARD_REVIEW_READY_FOR_MONTE_CARLO",
    "decision_stability_review_created",
    "decision_stability_passed",
    "window_distribution_created",
    "oos_degradation_review_created",
    "positive_trade_candidate_window_share_percent",
    "average_oos_degradation_percent",
    "next_decision_stack_monte_carlo_review_required",
    "paper_execution_enabled",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading_enabled",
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
    "test_ready_when_source_windows_are_stable",
    "test_blocks_when_integrity_report_is_missing",
    "test_blocks_when_window_stability_fails",
    "test_audit_passes",
    "run_default_decision_stack_walk_forward_review",
]


@dataclass(frozen=True)
class AuditFinding:
    status: str
    code: str
    detail: str


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return ""


def run_audit() -> Dict[str, object]:
    findings: List[AuditFinding] = []

    for rel_path in REQUIRED_FILES:
        path = ROOT / rel_path
        if path.exists():
            findings.append(AuditFinding("PASS", "FILE_EXISTS", str(rel_path)))
            if path.suffix == ".py":
                try:
                    ast.parse(_read(path))
                    findings.append(AuditFinding("PASS", "AST_PARSE", str(rel_path)))
                except SyntaxError as exc:
                    findings.append(AuditFinding("FAIL", "AST_PARSE", f"{rel_path}: {exc}"))
        else:
            findings.append(AuditFinding("FAIL", "FILE_EXISTS", str(rel_path)))

    module_path = ROOT / "research/smart_growth_decision_stack_walk_forward_review.py"
    module_text = _read(module_path)
    for token in REQUIRED_TOKENS:
        findings.append(AuditFinding("PASS" if token in module_text else "FAIL", f"REQUIRED_TOKEN::{token}", str(module_path.relative_to(ROOT))))
    for token in FORBIDDEN_TOKENS:
        findings.append(AuditFinding("PASS" if token not in module_text else "FAIL", f"FORBIDDEN_TOKEN::{token}", str(module_path.relative_to(ROOT))))

    test_path = ROOT / "tests/test_smart_growth_decision_stack_walk_forward_review.py"
    test_text = _read(test_path)
    for token in TEST_TOKENS:
        findings.append(AuditFinding("PASS" if token in test_text else "FAIL", f"TEST_TOKEN::{token}", str(test_path.relative_to(ROOT))))

    fail_count = sum(1 for item in findings if item.status == "FAIL")
    report = {
        "audit_status": "STEP_R10_3_DECISION_STACK_WALK_FORWARD_AUDIT_COMPLETED",
        "audit_decision": "STEP_R10_3_AUDIT_PASS" if fail_count == 0 else "STEP_R10_3_AUDIT_FAIL",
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
        "blocker_summary": [item.code for item in findings if item.status == "FAIL"],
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
