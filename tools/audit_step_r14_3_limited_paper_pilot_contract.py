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
    Path("research/limited_controlled_paper_mode_pilot_contract_operator_approval_pack.py"),
    Path("tools/audit_step_r14_3_limited_paper_pilot_contract.py"),
    Path("tests/test_limited_controlled_paper_mode_pilot_contract_operator_approval_pack.py"),
    Path("docs/LIMITED_CONTROLLED_PAPER_MODE_PILOT_CONTRACT_OPERATOR_APPROVAL_PACK.md"),
    Path("STEP_R14_3_INSTALL_AND_RUN.md"),
]

RESEARCH_FILE = Path("research/limited_controlled_paper_mode_pilot_contract_operator_approval_pack.py")
TEST_FILE = Path("tests/test_limited_controlled_paper_mode_pilot_contract_operator_approval_pack.py")

REQUIRED_TOKENS = [
    "LIMITED_CONTROLLED_PAPER_MODE_PILOT_CONTRACT_OPERATOR_APPROVAL_PACK_COMPLETED",
    "LIMITED_CONTROLLED_PAPER_MODE_PILOT_CONTRACT_READY_FOR_OPERATOR_APPROVED_PILOT_START_REVIEW",
    "COMBINED_BALANCED_BREATHING_ROOM",
    "limited_controlled_paper_mode_pilot_contract_components.csv",
    "limited_controlled_paper_mode_pilot_scope.csv",
    "limited_controlled_paper_mode_operator_approval_gates.csv",
    "limited_controlled_paper_mode_runtime_start_boundaries.csv",
    "limited_controlled_paper_mode_kill_switch_rollback_plan.csv",
    "limited_controlled_paper_mode_governance_locks.csv",
    "limited_controlled_paper_mode_go_no_go_markers.csv",
    "limited_controlled_paper_mode_pilot_contract_operator_approval_report.json",
    "pilot_contract_only",
    "operator_approval_pack_only",
    "operator_approval_granted_now",
    "next_operator_approved_pilot_start_review_allowed",
    "next_limited_controlled_paper_mode_start_allowed",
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
    "operator_approval_granted_now=True",
    "limited_controlled_paper_mode_started=True",
    "paper_lifecycle_runtime_enabled=True",
    "paper_mode_activation_allowed_now=True",
    "paper_close_order_created=True",
    "paper_close_order_submitted=True",
    "paper_close_order_sent_to_broker=True",
    "real_order_request_created=True",
    "real_order_submitted=True",
    "live_trading_enabled=True",
    "runtime_publish_allowed=True",
    "config_write_allowed=True",
    "runtime_exit_logic_change_applied=True",
    "parameter_change_applied=True",
]

TEST_TOKENS = [
    "test_pilot_contract_passes_with_readiness_source",
    "test_holds_when_source_missing",
    "test_no_runtime_or_order_flags",
    "test_audit_passes",
    "run_default_limited_controlled_paper_mode_pilot_contract_operator_approval_pack",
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
        "audit_status": "STEP_R14_3_LIMITED_PAPER_PILOT_CONTRACT_AUDIT_COMPLETED",
        "audit_decision": "STEP_R14_3_AUDIT_PASS" if fail_count == 0 else "STEP_R14_3_AUDIT_FAIL",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "finding_count": len(findings),
        "pass_count": pass_count,
        "fail_count": fail_count,
        "findings_as_dicts": [asdict(item) for item in findings],
        "real_data_only": True,
        "virtual_trader_only": True,
        "pilot_contract_only": True,
        "operator_approval_pack_only": True,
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
        "pilot_contract_only", "operator_approval_pack_only",
        "paper_lifecycle_runtime_enabled", "limited_controlled_paper_mode_started",
        "paper_close_order_submitted", "real_order_request_created", "real_order_submitted",
        "live_trading_enabled", "runtime_publish_allowed", "config_write_allowed", "blocker_summary",
    ]:
        print(f"{key}={report[key]}")


if __name__ == "__main__":
    main()
