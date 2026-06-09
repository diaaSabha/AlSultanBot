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
    Path("research/extended_limited_paper_observation_window_multi_cycle_stability_review.py"),
    Path("tools/audit_step_r14_7_extended_limited_paper_observation.py"),
    Path("tests/test_extended_limited_paper_observation_window_multi_cycle_stability_review.py"),
    Path("docs/EXTENDED_LIMITED_PAPER_OBSERVATION_WINDOW_MULTI_CYCLE_STABILITY_REVIEW.md"),
    Path("STEP_R14_7_INSTALL_AND_RUN.md"),
]

RESEARCH_FILE = Path("research/extended_limited_paper_observation_window_multi_cycle_stability_review.py")
TEST_FILE = Path("tests/test_extended_limited_paper_observation_window_multi_cycle_stability_review.py")

REQUIRED_TOKENS = [
    "EXTENDED_LIMITED_PAPER_OBSERVATION_WINDOW_MULTI_CYCLE_STABILITY_REVIEW_COMPLETED",
    "EXTENDED_LIMITED_PAPER_OBSERVATION_STABLE_READY_FOR_PAPER_PILOT_CONTINUATION_REVIEW",
    "COMBINED_BALANCED_BREATHING_ROOM",
    "extended_limited_paper_observation_cycles.csv",
    "extended_limited_paper_pnl_stability.csv",
    "extended_limited_paper_ledger_drift_detection.csv",
    "extended_limited_paper_failed_close_rates.csv",
    "extended_limited_paper_kill_switch_readiness.csv",
    "extended_limited_paper_observation_governance_audit.csv",
    "extended_limited_paper_observation_window_multi_cycle_stability_review_report.json",
    "extended_paper_observation_only",
    "multi_cycle_observation_only",
    "no_expansion",
    "next_paper_pilot_continuation_review_allowed",
    "next_expand_paper_position_count_allowed",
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
    "new_paper_positions_created_now=True",
    "new_paper_close_orders_created_now=True",
    "paper_position_count_expanded=True",
    "paper_close_external_submit_allowed=True",
    "paper_close_order_submitted_to_external_broker=True",
    "paper_close_order_sent_to_broker=True",
    "real_order_request_created=True",
    "real_order_submitted=True",
    "live_trading_enabled=True",
    "private_endpoint_used=True",
    "signed_request_used=True",
    "order_endpoint_used=True",
    "network_used=True",
    "runtime_publish_allowed=True",
    "config_write_allowed=True",
    "parameter_change_applied=True",
]

TEST_TOKENS = [
    "test_extended_observation_passes_with_r14_6_source",
    "test_holds_when_source_missing",
    "test_no_expansion_no_real_orders",
    "test_audit_passes",
    "run_default_extended_limited_paper_observation_window_multi_cycle_stability_review",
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
        "audit_status": "STEP_R14_7_EXTENDED_LIMITED_PAPER_OBSERVATION_AUDIT_COMPLETED",
        "audit_decision": "STEP_R14_7_AUDIT_PASS" if fail_count == 0 else "STEP_R14_7_AUDIT_FAIL",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "finding_count": len(findings),
        "pass_count": pass_count,
        "fail_count": fail_count,
        "findings_as_dicts": [asdict(item) for item in findings],
        "extended_paper_observation_only": True,
        "no_expansion": True,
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
        "pass_count", "fail_count", "extended_paper_observation_only", "no_expansion",
        "real_order_request_created", "real_order_submitted", "live_trading_enabled",
        "private_endpoint_used", "signed_request_used", "order_endpoint_used", "network_used",
        "blocker_summary",
    ]:
        print(f"{key}={report[key]}")


if __name__ == "__main__":
    main()
