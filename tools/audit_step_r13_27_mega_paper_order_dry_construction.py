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
    Path("research/paper_order_dry_construction_risk_envelope_mega.py"),
    Path("tools/audit_step_r13_27_mega_paper_order_dry_construction.py"),
    Path("tests/test_paper_order_dry_construction_risk_envelope_mega.py"),
    Path("docs/PAPER_ORDER_DRY_CONSTRUCTION_RISK_ENVELOPE_MEGA.md"),
    Path("STEP_R13_27_MEGA_INSTALL_AND_RUN.md"),
]

RESEARCH_FILE = Path("research/paper_order_dry_construction_risk_envelope_mega.py")
TEST_FILE = Path("tests/test_paper_order_dry_construction_risk_envelope_mega.py")

REQUIRED_TOKENS = [
    "PAPER_ORDER_DRY_CONSTRUCTION_RISK_ENVELOPE_MEGA_COMPLETED",
    "PAPER_ORDER_DRY_CONSTRUCTION_RISK_ENVELOPE_MEGA_READY_FOR_LOCAL_PAPER_FILL_SIMULATION_REVIEW",
    "paper_order_dry_candidates.csv",
    "paper_order_dry_candidate_readback.csv",
    "paper_order_risk_envelope_validation.csv",
    "paper_order_dry_construction_gates.csv",
    "paper_order_dry_construction_risk_envelope_mega_report.json",
    "paper_order_candidate_only",
    "paper_order_candidate_created",
    "paper_order_request_created",
    "paper_order_submitted",
    "paper_order_fill_created",
    "real_order_request_created",
    "next_local_paper_fill_simulation_review_allowed",
    "next_paper_order_submit_allowed",
    "next_paper_order_fill_allowed",
    "next_real_order_allowed",
    "runtime_publish_allowed",
    "config_write_allowed",
    "risk_final_authority",
    "per_candidate_notional_cap",
    "concurrent_exposure_model",
    "rounding_safety_haircut_applied",
    "rounding_tolerance_applied",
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
    "paper_order_submitted=True",
    "paper_order_fill_created=True",
    "market_close_order_created=True",
    "real_order_request_created=True",
    "real_order_submitted=True",
    "live_trading_enabled=True",
    "runtime_publish_allowed=True",
    "config_write_allowed=True",
]

TEST_TOKENS = [
    "test_dry_construction_passes_with_contract_source",
    "test_holds_when_source_missing",
    "test_no_submit_or_fill_created",
    "test_audit_passes",
    "run_default_paper_order_dry_construction_risk_envelope_mega",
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
        "audit_status": "STEP_R13_27_R2_PAPER_ORDER_DRY_CONSTRUCTION_AUDIT_COMPLETED",
        "audit_decision": "STEP_R13_27_R2_AUDIT_PASS" if fail_count == 0 else "STEP_R13_27_R2_AUDIT_FAIL",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "finding_count": len(findings),
        "pass_count": pass_count,
        "fail_count": fail_count,
        "findings_as_dicts": [asdict(item) for item in findings],
        "real_data_only": True,
        "virtual_trader_only": True,
        "paper_order_candidate_only": True,
        "paper_execution_enabled": False,
        "paper_order_request_created": False,
        "paper_order_submitted": False,
        "paper_order_fill_created": False,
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
        "pass_count", "fail_count", "real_data_only", "virtual_trader_only", "paper_order_candidate_only",
        "paper_execution_enabled", "paper_order_request_created", "paper_order_submitted",
        "paper_order_fill_created", "real_order_request_created", "real_order_submitted",
        "live_trading_enabled", "runtime_publish_allowed", "config_write_allowed", "blocker_summary",
    ]:
        print(f"{key}={report[key]}")


if __name__ == "__main__":
    main()
