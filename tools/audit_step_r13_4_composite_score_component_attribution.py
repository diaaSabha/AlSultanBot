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
    Path("research/composite_score_component_attribution_repair_review.py"),
    Path("tools/audit_step_r13_4_composite_score_component_attribution.py"),
    Path("tests/test_composite_score_component_attribution_repair_review.py"),
    Path("docs/COMPOSITE_SCORE_COMPONENT_ATTRIBUTION_REPAIR_REVIEW.md"),
    Path("STEP_R13_4_INSTALL_AND_RUN.md"),
]

RESEARCH_FILE = Path("research/composite_score_component_attribution_repair_review.py")
TEST_FILE = Path("tests/test_composite_score_component_attribution_repair_review.py")

REQUIRED_TOKENS = [
    "COMPOSITE_SCORE_COMPONENT_ATTRIBUTION_REPAIR_REVIEW_COMPLETED",
    "COMPOSITE_SCORE_COMPONENT_ATTRIBUTION_READY_FOR_ENGINE_PATCH_REVIEW",
    "COMPOSITE_SCORE_COMPONENT_ATTRIBUTION_HELD_FOR_COMPONENT_DATA_GAP",
    "discover_component_columns",
    "create_component_distribution_stats",
    "create_engine_static_findings",
    "extract_weight_candidates",
    "create_component_repair_recommendations",
    "component_distribution_review_created",
    "low_variance_component_count",
    "clipping_component_count",
    "engine_static_scan_created",
    "sigmoid_static_finding_count",
    "zscore_static_finding_count",
    "clip_static_finding_count",
    "weight_static_finding_count",
    "component_weight_attribution_created",
    "component_repair_recommendation_created",
    "raw_feature_spread_repair_required",
    "clipping_repair_required",
    "weight_rebalance_review_required",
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
    "test_discovers_component_score_columns",
    "test_component_distribution_detects_low_variance_and_clipping",
    "test_component_repair_recommendations_created",
    "test_review_outputs_component_attribution",
    "test_audit_passes",
    "run_default_composite_score_component_attribution_repair_review",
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
        "audit_status": "STEP_R13_4_COMPOSITE_SCORE_COMPONENT_ATTRIBUTION_AUDIT_COMPLETED",
        "audit_decision": "STEP_R13_4_AUDIT_PASS" if fail_count == 0 else "STEP_R13_4_AUDIT_FAIL",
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
