"""Audit CleanFull v0.45.4.2 Market State Labeler Validation + State Transition Diagnostics."""
from __future__ import annotations

import ast
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Finding:
    status: str
    check: str
    detail: str = ""


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8", errors="ignore"))


def _contains(path: Path, term: str) -> bool:
    if not path.exists():
        return False
    return term in path.read_text(encoding="utf-8", errors="ignore")


def _ast_ok(path: Path) -> bool:
    try:
        ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
        return True
    except SyntaxError:
        return False


def run_audit() -> dict[str, object]:
    findings: list[Finding] = []
    required = [
        "config/market_state_labeler_validation_diagnostics.json",
        "research/market_state_labeler_validation_diagnostics.py",
        "tools/audit_market_state_labeler_validation_diagnostics.py",
        "tests/test_market_state_labeler_validation_diagnostics.py",
        "docs/MARKET_STATE_LABELER_VALIDATION_DIAGNOSTICS.md",
    ]
    for item in required:
        findings.append(Finding("PASS" if Path(item).exists() else "FAIL", "REQUIRED_FILE", item))

    settings = _read_json(Path("config/settings.json"))
    cfg = _read_json(Path("config/market_state_labeler_validation_diagnostics.json"))
    findings.append(Finding("PASS" if settings["project"]["version"] == "0.45.4.2" else "FAIL", "VERSION_SYNC", str(settings["project"].get("version"))))
    findings.append(Finding("PASS" if cfg.get("version") == "0.45.4.2" else "FAIL", "CONFIG_VERSION_SYNC", str(cfg.get("version"))))

    expected_required_files = {
        "adaptive_market_intelligence_report.json",
        "canonical_dataset_manifest.csv",
        "market_state_timeseries.csv",
        "strategy_regime_performance_matrix.csv",
        "adaptive_selector_decisions.csv",
        "online_strategy_health_monitor.csv",
        "risk_leverage_governor_review.csv",
        "recalibration_loop_plan.csv",
    }
    configured_required = set(cfg.get("required_source_files", []))
    findings.append(Finding("PASS" if expected_required_files.issubset(configured_required) else "FAIL", "SOURCE_REQUIRED_FILES_COMPLETE", str(sorted(configured_required))))

    for layer in [
        "source_adaptive_market_intelligence_directory",
        "validation_policy",
        "governance",
    ]:
        findings.append(Finding("PASS" if layer in cfg else "FAIL", "LABELER_VALIDATION_CONFIG", layer))

    policy = cfg["validation_policy"]
    for term in [
        "minimum_market_state_observations",
        "maximum_single_state_share_percent",
        "maximum_low_edge_share_percent_review",
        "minimum_transition_count",
        "maximum_transition_flip_rate_percent",
        "required_states",
        "allowed_cell_alignment_required",
        "defensive_states",
        "constructive_states",
    ]:
        findings.append(Finding("PASS" if term in policy else "FAIL", f"POLICY_TERM::{term}", term))

    gov = cfg["governance"]
    for key in [
        "api_key_required",
        "private_endpoint_used",
        "signed_request_used",
        "network_used",
        "strategy_runtime_enabled",
        "paper_trading_enabled",
        "real_order_request_created",
        "live_trading_enabled",
    ]:
        findings.append(Finding("PASS" if gov.get(key) is False else "FAIL", f"GOVERNANCE_FALSE::{key}", str(gov.get(key))))
    findings.append(Finding("PASS" if gov.get("risk_engine_final_authority") is True else "FAIL", "RISK_ENGINE_FINAL_AUTHORITY", str(gov.get("risk_engine_final_authority"))))

    module = Path("research/market_state_labeler_validation_diagnostics.py")
    for term in [
        "run_default_market_state_labeler_validation_diagnostics",
        "market_state_transition_matrix.csv",
        "market_state_run_length_summary.csv",
        "market_state_allowed_cell_alignment.csv",
        "market_state_timeseries_enriched.csv",
        "MARKET_STATE_LABELER_VALIDATION_READY_FOR_STATE_AWARE_SELECTOR_REVIEW",
        "next_state_aware_selector_review_allowed",
        "next_strategy_runtime_allowed",
        "next_paper_trading_allowed",
    ]:
        findings.append(Finding("PASS" if _contains(module, term) else "FAIL", f"MODULE_TERM::{term}", term))

    module_text = module.read_text(encoding="utf-8", errors="ignore") if module.exists() else ""
    runtime_call_terms = [".create_order(", ".submit_order(", "paper_broker.", "live_trading_enabled=True", "strategy_router_activated=True"]
    for term in runtime_call_terms:
        findings.append(Finding("PASS" if term not in module_text else "FAIL", f"NO_RUNTIME_CALL::{term}", term))

    for py_path in sorted(Path(".").rglob("*.py")):
        if "__pycache__" in str(py_path):
            continue
        findings.append(Finding("PASS" if _ast_ok(py_path) else "FAIL", "AST_PARSE", str(py_path)))

    fail_count = sum(1 for item in findings if item.status != "PASS")
    return {
        "audit_name": "ALSULTANBOT_MARKET_STATE_LABELER_VALIDATION_DIAGNOSTICS_AUDIT",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "pass_count": sum(1 for item in findings if item.status == "PASS"),
        "fail_count": fail_count,
        "findings": [item.__dict__ for item in findings],
    }


def main() -> None:
    result = run_audit()
    print(result["audit_name"])
    print("overall_status=" + str(result["overall_status"]))
    print("pass_count=" + str(result["pass_count"]))
    print("fail_count=" + str(result["fail_count"]))
    for item in result["findings"]:
        print(f"[{item['status']}] {item['check']} :: {item['detail']}")


if __name__ == "__main__":
    main()
