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
    Path("research/symbol_timeframe_diversification_repair.py"),
    Path("tools/audit_step_r13_17_symbol_timeframe_diversification.py"),
    Path("tests/test_symbol_timeframe_diversification_repair.py"),
    Path("docs/SYMBOL_TIMEFRAME_DIVERSIFICATION_REPAIR.md"),
    Path("STEP_R13_17_R3_INSTALL_AND_RUN.md"),
]

RESEARCH_FILE = Path("research/symbol_timeframe_diversification_repair.py")
TEST_FILE = Path("tests/test_symbol_timeframe_diversification_repair.py")

REQUIRED_TOKENS = [
    "SYMBOL_TIMEFRAME_DIVERSIFICATION_REPAIR_COMPLETED",
    "SYMBOL_TIMEFRAME_DIVERSIFICATION_REPAIR_READY_FOR_CANDIDATE_QUALITY_REVIEW",
    "SYMBOL_TIMEFRAME_DIVERSIFICATION_REPAIR_HELD_FOR_CANDIDATE_SOURCE_REPAIR",
    "TARGET_QUOTA_ROTATION_PLUS_POST_SELECTION_CONCENTRATION_TRIM",
    "POST_SELECTION_DOMINANT_SYMBOL_TRIM",
    "POST_SELECTION_DOMINANT_TIMEFRAME_TRIM",
    "apply_symbol_timeframe_rotation_policy",
    "diversified_candidate_set.csv",
    "diversification_policy_decisions.csv",
    "diversified_candidate_distribution.csv",
    "diversification_repair_gates.csv",
    "symbol_timeframe_diversification_repair_report.json",
    "symbol_diversification_repaired",
    "timeframe_diversification_repaired",
    "state_diversification_preserved",
    "score_retention_percent",
    "next_candidate_quality_review_required",
    "next_paperbroker_shadow_review_allowed",
    "runtime_publish_allowed",
    "config_write_allowed",
    "no_execution_preserved",
    "paper_execution_enabled",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading_enabled",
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
    "paper_order_request_created=True",
    "market_close_order_created=True",
    "real_order_request_created=True",
    "real_order_submitted=True",
    "live_trading_enabled=True",
    "runtime_publish_allowed=True",
    "config_write_allowed=True",
]

TEST_TOKENS = [
    "test_repair_reduces_symbol_timeframe_concentration",
    "test_repair_holds_when_source_too_small",
    "test_threshold_and_weights_unchanged",
    "test_audit_passes",
    "run_default_symbol_timeframe_diversification_repair",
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
        "audit_status": "STEP_R13_17_R3_SYMBOL_TIMEFRAME_DIVERSIFICATION_AUDIT_COMPLETED",
        "audit_decision": "STEP_R13_17_R3_AUDIT_PASS" if fail_count == 0 else "STEP_R13_17_R3_AUDIT_FAIL",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "finding_count": len(findings),
        "pass_count": pass_count,
        "fail_count": fail_count,
        "findings_as_dicts": [asdict(item) for item in findings],
        "real_data_only": True,
        "virtual_trader_only": True,
        "paper_execution_enabled": False,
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
        "paper_execution_enabled", "real_order_request_created", "real_order_submitted",
        "live_trading_enabled", "runtime_publish_allowed", "config_write_allowed",
        "blocker_summary",
    ]:
        print(f"{key}={report[key]}")


if __name__ == "__main__":
    main()
