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
    Path("research/entry_runtime_component_telemetry_patch_review.py"),
    Path("tools/audit_step_r13_10_entry_runtime_component_telemetry.py"),
    Path("tests/test_entry_runtime_component_telemetry_patch_review.py"),
    Path("docs/ENTRY_RUNTIME_COMPONENT_TELEMETRY_PATCH_REVIEW.md"),
    Path("STEP_R13_10_INSTALL_AND_RUN.md"),
]

RESEARCH_FILE = Path("research/entry_runtime_component_telemetry_patch_review.py")
TEST_FILE = Path("tests/test_entry_runtime_component_telemetry_patch_review.py")

REQUIRED_TOKENS = [
    "ENTRY_RUNTIME_COMPONENT_TELEMETRY_PATCH_REVIEW_COMPLETED",
    "ENTRY_RUNTIME_COMPONENT_TELEMETRY_PATCH_READY_FOR_ATTRIBUTION_RERUN",
    "ENTRY_RUNTIME_COMPONENT_TELEMETRY_PATCH_HELD_FOR_ENGINE_REPAIR",
    "find_runtime_writer_targets",
    "create_persisted_component_records",
    "create_component_coverage",
    "create_patch_application_plan",
    "runtime_writer_target_findings.csv",
    "entry_runtime_component_patch_application_plan.csv",
    "lifecycle_records_with_runtime_components_review.csv",
    "runtime_component_coverage_validation.csv",
    "final_score_only_guard_created",
    "final_score_only_record_count",
    "real_runtime_component_record_count",
    "review_source_component_record_count",
    "schema_fallback_record_count",
    "review_only_patch_not_runtime",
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

REQUIRED_COMPONENTS = [
    "momentum_score",
    "trend_score",
    "breakout_score",
    "volume_score",
    "liquidity_score",
    "volatility_score",
    "regime_score",
    "orderflow_proxy_score",
    "conviction_score",
    "risk_context_score",
    "rr_quality_score",
    "noise_penalty_score",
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
    "test_persisted_records_include_required_components",
    "test_component_coverage_validates_complete_records",
    "test_patch_application_plan_is_review_only",
    "test_review_outputs_runtime_component_records",
    "test_audit_passes",
    "run_default_entry_runtime_component_telemetry_patch_review",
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

    for component in REQUIRED_COMPONENTS:
        findings.append(AuditFinding("PASS" if component in research_text else "FAIL", f"REQUIRED_COMPONENT::{component}", str(RESEARCH_FILE)))

    for token in FORBIDDEN_TOKENS:
        findings.append(AuditFinding("FAIL" if token in research_text else "PASS", f"FORBIDDEN_TOKEN::{token}", str(RESEARCH_FILE)))

    for token in TEST_TOKENS:
        findings.append(AuditFinding("PASS" if token in test_text else "FAIL", f"TEST_TOKEN::{token}", str(TEST_FILE)))

    fail_count = sum(1 for item in findings if item.status == "FAIL")
    pass_count = sum(1 for item in findings if item.status == "PASS")

    return {
        "audit_status": "STEP_R13_10_ENTRY_RUNTIME_COMPONENT_TELEMETRY_AUDIT_COMPLETED",
        "audit_decision": "STEP_R13_10_AUDIT_PASS" if fail_count == 0 else "STEP_R13_10_AUDIT_FAIL",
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
