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
    Path("research/no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_mega_pack.py"),
    Path("tools/audit_step_r14_2_no_submit_activation_readiness.py"),
    Path("tests/test_no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_mega_pack.py"),
    Path("docs/NO_SUBMIT_DRY_READBACK_CONTROLLED_PAPER_LIFECYCLE_ACTIVATION_READINESS_MEGA_PACK.md"),
    Path("STEP_R14_2_INSTALL_AND_RUN.md"),
]

RESEARCH_FILE = Path("research/no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_mega_pack.py")
TEST_FILE = Path("tests/test_no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_mega_pack.py")

REQUIRED_TOKENS = [
    "NO_SUBMIT_DRY_READBACK_CONTROLLED_PAPER_LIFECYCLE_ACTIVATION_READINESS_MEGA_PACK_COMPLETED",
    "NO_SUBMIT_DRY_READBACK_READY_FOR_LIMITED_CONTROLLED_PAPER_MODE_PILOT_REVIEW",
    "COMBINED_BALANCED_BREATHING_ROOM",
    "no_submit_dry_draft_readback.csv",
    "controlled_paper_lifecycle_monitor_readiness.csv",
    "controlled_paper_risk_capital_approval_chain.csv",
    "controlled_paper_operator_approval_gates.csv",
    "controlled_paper_activation_governance_audit.csv",
    "controlled_paper_activation_readiness_gates.csv",
    "controlled_paper_activation_readiness_markers.csv",
    "no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_report.json",
    "no_submit_dry_readback_only",
    "activation_readiness_only",
    "next_limited_controlled_paper_mode_pilot_review_allowed",
    "next_limited_controlled_paper_mode_start_allowed",
    "paper_close_order_submitted",
    "paper_lifecycle_runtime_enabled",
    "operator_manual_approval_required_for_next_pilot",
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
    "paper_lifecycle_runtime_enabled=True",
    "paper_mode_activation_allowed_now=True",
    "limited_controlled_paper_mode_started=True",
]

TEST_TOKENS = [
    "test_readback_and_readiness_pass_with_construction_source",
    "test_holds_when_source_missing",
    "test_no_runtime_or_order_flags",
    "test_audit_passes",
    "run_default_no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_mega_pack",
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
        "audit_status": "STEP_R14_2_NO_SUBMIT_ACTIVATION_READINESS_AUDIT_COMPLETED",
        "audit_decision": "STEP_R14_2_AUDIT_PASS" if fail_count == 0 else "STEP_R14_2_AUDIT_FAIL",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "finding_count": len(findings),
        "pass_count": pass_count,
        "fail_count": fail_count,
        "findings_as_dicts": [asdict(item) for item in findings],
        "real_data_only": True,
        "virtual_trader_only": True,
        "no_submit_dry_readback_only": True,
        "activation_readiness_only": True,
        "paper_lifecycle_runtime_enabled": False,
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
        "no_submit_dry_readback_only", "activation_readiness_only",
        "paper_lifecycle_runtime_enabled", "paper_close_order_submitted",
        "real_order_request_created", "real_order_submitted", "live_trading_enabled",
        "runtime_publish_allowed", "config_write_allowed", "blocker_summary",
    ]:
        print(f"{key}={report[key]}")


if __name__ == "__main__":
    main()
