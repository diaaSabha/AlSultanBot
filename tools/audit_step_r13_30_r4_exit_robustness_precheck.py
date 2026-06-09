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
    Path("research/exit_repair_robustness_precheck_review.py"),
    Path("tools/audit_step_r13_30_r4_exit_robustness_precheck.py"),
    Path("tests/test_exit_repair_robustness_precheck_review.py"),
    Path("docs/EXIT_REPAIR_ROBUSTNESS_PRECHECK_REVIEW.md"),
    Path("STEP_R13_30_R4_INSTALL_AND_RUN.md"),
]

RESEARCH_FILE = Path("research/exit_repair_robustness_precheck_review.py")
TEST_FILE = Path("tests/test_exit_repair_robustness_precheck_review.py")

REQUIRED_TOKENS = [
    "EXIT_REPAIR_ROBUSTNESS_PRECHECK_REVIEW_COMPLETED",
    "EXIT_REPAIR_ROBUSTNESS_PRECHECK_READY_FOR_LIMITED_MONTE_CARLO_WALK_FORWARD_REVIEW",
    "COMBINED_BALANCED_BREATHING_ROOM",
    "exit_repair_robustness_precheck_buckets.csv",
    "exit_repair_robustness_precheck_windows.csv",
    "exit_repair_robustness_precheck_stress.csv",
    "exit_repair_robustness_precheck_gates.csv",
    "exit_repair_robustness_precheck_report.json",
    "robustness_precheck_only",
    "positive_bucket_share_percent",
    "positive_window_share_percent",
    "stress_pass_share_percent",
    "top_symbol_pnl_concentration_percent",
    "next_limited_monte_carlo_walk_forward_review_allowed",
    "next_runtime_exit_logic_change_allowed",
    "paper_close_order_created",
    "real_order_request_created",
    "runtime_publish_allowed",
    "config_write_allowed",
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
    "real_order_request_created=True",
    "real_order_submitted=True",
    "live_trading_enabled=True",
    "runtime_publish_allowed=True",
    "config_write_allowed=True",
    "runtime_exit_logic_change_applied=True",
    "parameter_change_applied=True",
]

TEST_TOKENS = [
    "test_robustness_precheck_passes_with_combined_candidate_source",
    "test_holds_when_source_missing",
    "test_no_runtime_or_order_flags",
    "test_audit_passes",
    "run_default_exit_repair_robustness_precheck_review",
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
        "audit_status": "STEP_R13_30_R4_EXIT_ROBUSTNESS_PRECHECK_AUDIT_COMPLETED",
        "audit_decision": "STEP_R13_30_R4_AUDIT_PASS" if fail_count == 0 else "STEP_R13_30_R4_AUDIT_FAIL",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "finding_count": len(findings),
        "pass_count": pass_count,
        "fail_count": fail_count,
        "findings_as_dicts": [asdict(item) for item in findings],
        "real_data_only": True,
        "virtual_trader_only": True,
        "robustness_precheck_only": True,
        "runtime_exit_logic_change_applied": False,
        "parameter_change_applied": False,
        "paper_close_order_created": False,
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
        "robustness_precheck_only", "runtime_exit_logic_change_applied",
        "parameter_change_applied", "paper_close_order_created", "real_order_request_created",
        "real_order_submitted", "live_trading_enabled", "runtime_publish_allowed",
        "config_write_allowed", "blocker_summary",
    ]:
        print(f"{key}={report[key]}")


if __name__ == "__main__":
    main()
