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
    Path("research/paper_exit_decision_performance_review_mega.py"),
    Path("tools/audit_step_r13_30_mega_paper_exit_performance.py"),
    Path("tests/test_paper_exit_decision_performance_review_mega.py"),
    Path("docs/PAPER_EXIT_DECISION_PERFORMANCE_REVIEW_MEGA.md"),
    Path("STEP_R13_30_MEGA_INSTALL_AND_RUN.md"),
]

RESEARCH_FILE = Path("research/paper_exit_decision_performance_review_mega.py")
TEST_FILE = Path("tests/test_paper_exit_decision_performance_review_mega.py")

REQUIRED_TOKENS = [
    "PAPER_EXIT_DECISION_PERFORMANCE_REVIEW_MEGA_COMPLETED",
    "PAPER_EXIT_DECISION_PERFORMANCE_REVIEW_MEGA_READY_FOR_ROBUSTNESS_MONTE_CARLO_WALK_FORWARD_REVIEW",
    "paper_exit_decision_records.csv",
    "paper_exit_decision_readback.csv",
    "paper_trading_performance_buckets.csv",
    "paper_exit_no_close_safety_reconciliation.csv",
    "paper_exit_decision_performance_review_mega_report.json",
    "exit_decision_simulation_only",
    "realized_paper_pnl_review_only",
    "net_realized_pnl_usd",
    "profit_factor",
    "win_rate_percent",
    "max_drawdown_proxy_percent",
    "paper_close_order_created",
    "paper_close_order_submitted",
    "market_close_order_created",
    "real_order_request_created",
    "next_robustness_monte_carlo_walk_forward_review_allowed",
    "next_paper_close_order_allowed",
    "next_real_order_allowed",
    "runtime_publish_allowed",
    "config_write_allowed",
    "risk_final_authority",
    "full_realized_pnl_coverage_repair_applied",
    "losses_included_in_realized_pnl",
    "exit_quality_is_diagnostic_only",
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
    "market_close_order_created=True",
    "real_order_request_created=True",
    "real_order_submitted=True",
    "live_trading_enabled=True",
    "runtime_publish_allowed=True",
    "config_write_allowed=True",
]

TEST_TOKENS = [
    "test_exit_performance_passes_with_position_source",
    "test_holds_when_source_missing",
    "test_no_close_or_real_order_created",
    "test_audit_passes",
    "run_default_paper_exit_decision_performance_review_mega",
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
        "audit_status": "STEP_R13_30_R1_PAPER_EXIT_PERFORMANCE_AUDIT_COMPLETED",
        "audit_decision": "STEP_R13_30_R1_AUDIT_PASS" if fail_count == 0 else "STEP_R13_30_R1_AUDIT_FAIL",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "finding_count": len(findings),
        "pass_count": pass_count,
        "fail_count": fail_count,
        "findings_as_dicts": [asdict(item) for item in findings],
        "real_data_only": True,
        "virtual_trader_only": True,
        "exit_decision_simulation_only": True,
        "realized_paper_pnl_review_only": True,
        "paper_close_order_created": False,
        "paper_close_order_submitted": False,
        "market_close_order_created": False,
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
        "exit_decision_simulation_only", "realized_paper_pnl_review_only",
        "paper_close_order_created", "paper_close_order_submitted", "market_close_order_created",
        "real_order_request_created", "real_order_submitted", "live_trading_enabled",
        "runtime_publish_allowed", "config_write_allowed", "blocker_summary",
    ]:
        print(f"{key}={report[key]}")


if __name__ == "__main__":
    main()
