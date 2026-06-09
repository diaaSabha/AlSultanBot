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
    Path("research/entry_score_distribution_calibration_review.py"),
    Path("tools/audit_step_r13_2_entry_score_distribution_calibration.py"),
    Path("tests/test_entry_score_distribution_calibration_review.py"),
    Path("docs/ENTRY_SCORE_DISTRIBUTION_CALIBRATION_REVIEW.md"),
    Path("STEP_R13_2_INSTALL_AND_RUN.md"),
]

RESEARCH_FILE = Path("research/entry_score_distribution_calibration_review.py")
TEST_FILE = Path("tests/test_entry_score_distribution_calibration_review.py")

REQUIRED_TOKENS = [
    "ENTRY_SCORE_DISTRIBUTION_CALIBRATION_REVIEW_COMPLETED",
    "ENTRY_SCORE_DISTRIBUTION_READY_FOR_REGIME_ADAPTIVE_THRESHOLD_REPAIR",
    "ENTRY_SCORE_DISTRIBUTION_HELD_FOR_COMPOSITE_SCORE_REPAIR",
    "entry_score_mean",
    "entry_score_median",
    "entry_score_std",
    "entry_score_p70",
    "entry_score_p90",
    "entry_score_p95",
    "entry_score_p98",
    "centered_045_055_share_percent",
    "above_current_threshold_share_percent",
    "distribution_center_cluster_detected",
    "low_variance_score_detected",
    "threshold_statistically_too_high",
    "composite_score_compression_detected",
    "recommended_entry_threshold_quantile_95",
    "recommended_entry_threshold_quantile_98",
    "distribution_check_created",
    "composite_score_review_created",
    "threshold_sweep_created",
    "market_state_score_summary_created",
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
]

TEST_TOKENS = [
    "test_detects_composite_score_center_cluster",
    "test_threshold_sweep_counts_passing_scores",
    "test_market_state_summary_created",
    "test_review_outputs_distribution_diagnostics",
    "test_audit_passes",
    "run_default_entry_score_distribution_calibration_review",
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
        "audit_status": "STEP_R13_2_ENTRY_SCORE_DISTRIBUTION_CALIBRATION_AUDIT_COMPLETED",
        "audit_decision": "STEP_R13_2_AUDIT_PASS" if fail_count == 0 else "STEP_R13_2_AUDIT_FAIL",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "finding_count": len(findings),
        "pass_count": pass_count,
        "fail_count": fail_count,
        "findings": findings,
        "findings_as_dicts": [asdict(item) for item in findings],
        "real_data_only": True,
        "virtual_trader_only": True,
        "paper_execution_enabled": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "blocker_summary": sorted({item.code for item in findings if item.status == "FAIL"}),
    }


def main() -> None:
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


if __name__ == "__main__":
    main()
