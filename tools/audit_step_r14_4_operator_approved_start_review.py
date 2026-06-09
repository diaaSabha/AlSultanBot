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
    Path("research/operator_approved_limited_controlled_paper_mode_start_review_dry_runtime_switch_pack.py"),
    Path("tools/audit_step_r14_4_operator_approved_start_review.py"),
    Path("tests/test_operator_approved_limited_controlled_paper_mode_start_review_dry_runtime_switch_pack.py"),
    Path("docs/OPERATOR_APPROVED_LIMITED_CONTROLLED_PAPER_MODE_START_REVIEW_DRY_RUNTIME_SWITCH_PACK.md"),
    Path("STEP_R14_4_INSTALL_AND_RUN.md"),
]

RESEARCH_FILE = Path("research/operator_approved_limited_controlled_paper_mode_start_review_dry_runtime_switch_pack.py")
TEST_FILE = Path("tests/test_operator_approved_limited_controlled_paper_mode_start_review_dry_runtime_switch_pack.py")

REQUIRED_TOKENS = [
    "OPERATOR_APPROVED_LIMITED_CONTROLLED_PAPER_MODE_START_REVIEW_DRY_RUNTIME_SWITCH_PACK_COMPLETED",
    "OPERATOR_APPROVED_DRY_RUNTIME_SWITCH_READY_FOR_LIMITED_CONTROLLED_PAPER_MODE_START_PACKAGE_REVIEW",
    "COMBINED_BALANCED_BREATHING_ROOM",
    "operator_approval_review_records.csv",
    "dry_runtime_switch_validation.csv",
    "pilot_start_boundaries.csv",
    "paper_submit_boundaries.csv",
    "kill_switch_armed_records.csv",
    "rollback_armed_records.csv",
    "operator_approved_start_governance_audit.csv",
    "operator_approved_start_review_gates.csv",
    "operator_approved_limited_controlled_paper_mode_start_review_report.json",
    "operator_approval_review_only",
    "dry_runtime_switch_only",
    "operator_approval_granted_for_runtime_start_now",
    "next_limited_controlled_paper_mode_start_package_review_allowed",
    "next_limited_controlled_paper_mode_start_allowed",
    "dry_runtime_switch_applied_to_runtime",
    "paper_lifecycle_runtime_enabled",
    "paper_close_order_submitted",
    "real_order_request_created",
    "risk_final_authority",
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
    "operator_approval_granted_for_runtime_start_now=True",
    "pilot_start_requested_now=True",
    "limited_controlled_paper_mode_started=True",
    "paper_lifecycle_runtime_enabled=True",
    "paper_mode_activation_allowed_now=True",
    "dry_runtime_switch_applied_to_runtime=True",
    "paper_close_order_created=True",
    "paper_close_order_submitted=True",
    "paper_close_order_sent_to_broker=True",
    "real_order_request_created=True",
    "real_order_submitted=True",
    "live_trading_enabled=True",
    "runtime_publish_allowed=True",
    "config_write_allowed=True",
]

TEST_TOKENS = [
    "test_start_review_passes_with_sources",
    "test_holds_when_source_missing",
    "test_no_runtime_or_order_flags",
    "test_audit_passes",
    "run_default_operator_approved_limited_controlled_paper_mode_start_review_dry_runtime_switch_pack",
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
        "audit_status": "STEP_R14_4_OPERATOR_APPROVED_START_REVIEW_AUDIT_COMPLETED",
        "audit_decision": "STEP_R14_4_AUDIT_PASS" if fail_count == 0 else "STEP_R14_4_AUDIT_FAIL",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "finding_count": len(findings),
        "pass_count": pass_count,
        "fail_count": fail_count,
        "findings_as_dicts": [asdict(item) for item in findings],
        "real_data_only": True,
        "virtual_trader_only": True,
        "operator_approval_review_only": True,
        "dry_runtime_switch_only": True,
        "paper_lifecycle_runtime_enabled": False,
        "limited_controlled_paper_mode_started": False,
        "paper_close_order_submitted": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "blocker_summary": sorted({item.code for item in findings if item.status == "FAIL"}),
    }


def main() -> None:
    report = run_audit()
    for key in [
        "audit_status", "audit_decision", "overall_status", "finding_count",
        "pass_count", "fail_count", "real_data_only", "virtual_trader_only",
        "operator_approval_review_only", "dry_runtime_switch_only",
        "paper_lifecycle_runtime_enabled", "limited_controlled_paper_mode_started",
        "paper_close_order_submitted", "real_order_request_created", "real_order_submitted",
        "live_trading_enabled", "runtime_publish_allowed", "config_write_allowed", "blocker_summary",
    ]:
        print(f"{key}={report[key]}")


if __name__ == "__main__":
    main()
