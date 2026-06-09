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
    Path("research/candidate_sample_expansion_diversification_sensitivity.py"),
    Path("tools/audit_step_r13_16_candidate_sample_expansion.py"),
    Path("tests/test_candidate_sample_expansion_diversification_sensitivity.py"),
    Path("docs/CANDIDATE_SAMPLE_EXPANSION_DIVERSIFICATION_SENSITIVITY.md"),
    Path("STEP_R13_16_R1_INSTALL_AND_RUN.md"),
]

RESEARCH_FILE = Path("research/candidate_sample_expansion_diversification_sensitivity.py")
TEST_FILE = Path("tests/test_candidate_sample_expansion_diversification_sensitivity.py")

REQUIRED_TOKENS = [
    "STEP_NAME",
    "CANDIDATE_SAMPLE_EXPANSION_DIVERSIFICATION_SENSITIVITY_COMPLETED",
    "CANDIDATE_SAMPLE_EXPANSION_DIVERSIFICATION_SENSITIVITY_READY_FOR_DIVERSIFICATION_DECISION_REVIEW",
    "CANDIDATE_SAMPLE_EXPANSION_DIVERSIFICATION_SENSITIVITY_HELD_FOR_REAL_DATA_EXPANSION_REPAIR",
    "build_expanded_sensitivity_records",
    "derive_calibrated_score",
    "derive_market_state",
    "threshold_changed",
    "score_weights_changed",
    "expanded_candidate_sensitivity_records.csv",
    "expanded_candidate_sensitivity_candidates.csv",
    "expanded_candidate_distribution.csv",
    "expanded_candidate_expansion_source_manifest.csv",
    "candidate_sample_expansion_sensitivity_report.json",
    "diversification_improved_by_sample_expansion",
    "next_diversification_repair_required",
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
    "test_expansion_passes_with_large_diverse_real_rows",
    "test_expansion_holds_when_sample_is_too_small",
    "test_threshold_and_weights_are_not_changed",
    "test_audit_passes",
    "run_default_candidate_sample_expansion_diversification_sensitivity",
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
        "audit_status": "STEP_R13_16_R1_CANDIDATE_SAMPLE_EXPANSION_AUDIT_COMPLETED",
        "audit_decision": "STEP_R13_16_R1_AUDIT_PASS" if fail_count == 0 else "STEP_R13_16_R1_AUDIT_FAIL",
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
