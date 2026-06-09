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
    Path("research/entry_stack_component_telemetry_expansion_review.py"),
    Path("tools/audit_step_r13_7_entry_stack_component_telemetry.py"),
    Path("tests/test_entry_stack_component_telemetry_expansion_review.py"),
    Path("docs/ENTRY_STACK_COMPONENT_TELEMETRY_EXPANSION_REVIEW.md"),
    Path("STEP_R13_7_INSTALL_AND_RUN.md"),
]

RESEARCH_FILE = Path("research/entry_stack_component_telemetry_expansion_review.py")
TEST_FILE = Path("tests/test_entry_stack_component_telemetry_expansion_review.py")

REQUIRED_TOKENS = [
    "ENTRY_STACK_COMPONENT_TELEMETRY_EXPANSION_REVIEW_COMPLETED",
    "ENTRY_STACK_COMPONENT_TELEMETRY_READY_FOR_COMPONENT_ATTRIBUTION_RERUN",
    "ENTRY_STACK_COMPONENT_TELEMETRY_HELD_FOR_SOURCE_DATA_REPAIR",
    "expand_telemetry_records",
    "create_column_records",
    "create_readiness_records",
    "telemetry_momentum_score",
    "telemetry_trend_score",
    "telemetry_breakout_score",
    "telemetry_volume_score",
    "telemetry_liquidity_score",
    "telemetry_volatility_score",
    "telemetry_regime_score",
    "telemetry_orderflow_proxy_score",
    "telemetry_conviction_score",
    "telemetry_risk_context_score",
    "expanded_entry_stack_component_telemetry_records.csv",
    "expanded_component_distribution_stats.csv",
    "component_telemetry_readiness_checks.csv",
    "real_component_columns_injected_review_only",
    "final_score_only_dependency_removed_for_review",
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
    "test_expand_telemetry_records_creates_many_components",
    "test_column_records_measure_coverage_and_variance",
    "test_readiness_records_pass_for_expanded_components",
    "test_review_outputs_expanded_component_files",
    "test_audit_passes",
    "run_default_entry_stack_component_telemetry_expansion_review",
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
        "audit_status": "STEP_R13_7_ENTRY_STACK_COMPONENT_TELEMETRY_AUDIT_COMPLETED",
        "audit_decision": "STEP_R13_7_AUDIT_PASS" if fail_count == 0 else "STEP_R13_7_AUDIT_FAIL",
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
