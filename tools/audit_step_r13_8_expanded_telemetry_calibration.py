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
    Path("research/expanded_telemetry_component_calibration_rerun.py"),
    Path("tools/audit_step_r13_8_expanded_telemetry_calibration.py"),
    Path("tests/test_expanded_telemetry_component_calibration_rerun.py"),
    Path("docs/EXPANDED_TELEMETRY_COMPONENT_CALIBRATION_RERUN.md"),
    Path("STEP_R13_8_INSTALL_AND_RUN.md"),
]

RESEARCH_FILE = Path("research/expanded_telemetry_component_calibration_rerun.py")
TEST_FILE = Path("tests/test_expanded_telemetry_component_calibration_rerun.py")

REQUIRED_TOKENS = [
    "EXPANDED_TELEMETRY_COMPONENT_CALIBRATION_RERUN_COMPLETED",
    "EXPANDED_TELEMETRY_CALIBRATION_READY_FOR_LIFECYCLE_REPLAY_RERUN",
    "EXPANDED_TELEMETRY_CALIBRATION_HELD_FOR_ENGINE_REPAIR",
    "create_expanded_component_attribution",
    "run_expanded_calibration_grid",
    "compute_expanded_calibrated_score",
    "SAFE_PARTIAL_DIAGNOSTIC",
    "FALLBACK_DIAGNOSTIC_NOT_FULL_PASS",
    "selected_calibration_partial_only",
    "selected_calibration_tier",
    "next_engine_real_component_source_required",
    "expanded_component_attribution_stats.csv",
    "expanded_telemetry_gain_calibration_grid.csv",
    "expanded_telemetry_calibrated_score_records.csv",
    "expanded_telemetry_distribution_comparison.csv",
    "selected_expanded_telemetry_calibration.json",
    "runtime_publish_allowed",
    "config_write_allowed",
    "no_execution_preserved",
    "paper_execution_enabled",
    "paper_order_request_created",
    "market_close_order_created",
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
    "test_component_attribution_uses_expanded_telemetry",
    "test_expanded_calibrated_score_uses_components",
    "test_calibration_grid_selects_candidate",
    "test_review_outputs_expanded_calibration",
    "test_audit_passes",
    "run_default_expanded_telemetry_component_calibration_rerun",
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
        "audit_status": "STEP_R13_8_EXPANDED_TELEMETRY_CALIBRATION_AUDIT_COMPLETED",
        "audit_decision": "STEP_R13_8_AUDIT_PASS" if fail_count == 0 else "STEP_R13_8_AUDIT_FAIL",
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
