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
    Path("research/limited_controlled_paper_mode_start_package_first_pilot_cycle.py"),
    Path("tools/audit_step_r14_5_limited_paper_start.py"),
    Path("tests/test_limited_controlled_paper_mode_start_package_first_pilot_cycle.py"),
    Path("docs/LIMITED_CONTROLLED_PAPER_MODE_START_PACKAGE_FIRST_PILOT_CYCLE.md"),
    Path("STEP_R14_5_INSTALL_AND_RUN.md"),
]

RESEARCH_FILE = Path("research/limited_controlled_paper_mode_start_package_first_pilot_cycle.py")
TEST_FILE = Path("tests/test_limited_controlled_paper_mode_start_package_first_pilot_cycle.py")

REQUIRED_TOKENS = [
    "LIMITED_CONTROLLED_PAPER_MODE_START_PACKAGE_FIRST_PILOT_CYCLE_COMPLETED",
    "LIMITED_CONTROLLED_PAPER_MODE_FIRST_PILOT_CYCLE_COMPLETED_READY_FOR_OBSERVATION_REVIEW",
    "COMBINED_BALANCED_BREATHING_ROOM",
    "limited_paper_mode_start_gates.csv",
    "limited_paper_pilot_position_records.csv",
    "limited_paper_pilot_close_order_records.csv",
    "limited_paper_pilot_close_fill_records.csv",
    "limited_paper_first_pilot_cycle_events.csv",
    "limited_paper_first_pilot_observation_metrics.csv",
    "limited_controlled_paper_mode_start_package_first_pilot_cycle_report.json",
    "limited_controlled_paper_mode_started",
    "paper_lifecycle_runtime_enabled",
    "local_paper_runtime_only",
    "paper_close_order_submitted_to_external_broker",
    "next_limited_paper_observation_review_allowed",
    "next_real_order_allowed",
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
    "paper_close_order_submitted_to_external_broker=True",
    "paper_close_order_sent_to_broker=True",
    "external_broker_used=True",
    "real_order_request_created=True",
    "real_order_submitted=True",
    "live_trading_enabled=True",
    "private_endpoint_used=True",
    "signed_request_used=True",
    "order_endpoint_used=True",
    "network_used=True",
    "runtime_publish_allowed=True",
    "config_write_allowed=True",
    "runtime_exit_logic_change_applied=True",
    "parameter_change_applied=True",
]

TEST_TOKENS = [
    "test_first_pilot_cycle_passes_with_sources",
    "test_holds_when_source_missing",
    "test_paper_mode_started_but_no_real_orders",
    "test_audit_passes",
    "run_default_limited_controlled_paper_mode_start_package_first_pilot_cycle",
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
        "audit_status": "STEP_R14_5_LIMITED_PAPER_START_AUDIT_COMPLETED",
        "audit_decision": "STEP_R14_5_AUDIT_PASS" if fail_count == 0 else "STEP_R14_5_AUDIT_FAIL",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "finding_count": len(findings),
        "pass_count": pass_count,
        "fail_count": fail_count,
        "findings_as_dicts": [asdict(item) for item in findings],
        "paper_only": True,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "network_used": False,
        "blocker_summary": sorted({item.code for item in findings if item.status == "FAIL"}),
    }


def main() -> None:
    report = run_audit()
    for key in [
        "audit_status", "audit_decision", "overall_status", "finding_count",
        "pass_count", "fail_count", "paper_only", "real_order_request_created",
        "real_order_submitted", "live_trading_enabled", "private_endpoint_used",
        "signed_request_used", "order_endpoint_used", "network_used", "blocker_summary",
    ]:
        print(f"{key}={report[key]}")


if __name__ == "__main__":
    main()
