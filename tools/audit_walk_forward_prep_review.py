"""Audit CleanFull v0.45.4.2 walk-forward prep review."""
from __future__ import annotations

import ast
import json
from dataclasses import dataclass
from pathlib import Path
from typing import List


@dataclass(frozen=True)
class Finding:
    status: str
    code: str
    detail: str


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def run_audit() -> dict[str, object]:
    findings: List[Finding] = []
    required_files = [
        "docs/WALK_FORWARD_PREP_REVIEW.md",
        "config/walk_forward_prep_review.json",
        "research/walk_forward_prep_review.py",
        "tests/test_walk_forward_prep_review.py",
    ]
    for rel in required_files:
        findings.append(Finding("PASS" if Path(rel).exists() else "FAIL", "REQUIRED_FILE", rel))

    settings = json.loads(Path("config/settings.json").read_text(encoding="utf-8"))
    cfg = json.loads(Path("config/walk_forward_prep_review.json").read_text(encoding="utf-8"))
    findings.append(Finding("PASS" if settings["project"]["version"] == "0.45.4.2" else "FAIL", "VERSION_SYNC", settings["project"].get("version", "")))
    findings.append(Finding("PASS" if cfg["version"] == "0.45.4.2" else "FAIL", "CONFIG_VERSION_SYNC", str(cfg.get("version"))))

    source_dir = str(cfg["source_policy"].get("source_calibration_directory", ""))
    findings.append(Finding("PASS" if "context_filter_calibration_threshold_sweep" in source_dir else "FAIL", "USES_4537_CALIBRATION_OUTPUTS", source_dir))
    settings_prep = settings.get("walk_forward_prep_review", {})
    findings.append(Finding("PASS" if settings_prep.get("uses_existing_calibration_outputs") is True else "FAIL", "USES_EXISTING_CALIBRATION_OUTPUTS", str(settings_prep.get("uses_existing_calibration_outputs"))))
    findings.append(Finding("PASS" if settings_prep.get("no_heavy_backtest") is True else "FAIL", "NO_HEAVY_BACKTEST_SETTING", str(settings_prep.get("no_heavy_backtest"))))
    findings.append(Finding("PASS" if settings_prep.get("no_strategy_runtime") is True else "FAIL", "NO_STRATEGY_RUNTIME_SETTING", str(settings_prep.get("no_strategy_runtime"))))

    source_policy = cfg["source_policy"]
    prep_policy = cfg["prep_policy"]
    checks = {
        "MIN_RETAINED_EVENTS_PRESENT": int(source_policy.get("minimum_retained_event_count", 0)) > 0,
        "REQUIRES_CALIBRATION_PASSED": source_policy.get("required_calibration_passed") is True,
        "EXPECTED_BREAKOUT_FAMILY": source_policy.get("required_best_context_family") == "BREAKOUT_VOLUME_CONFIRMATION",
        "MIN_SYMBOL_COVERAGE_PRESENT": int(prep_policy.get("minimum_symbol_count", 0)) >= 1,
        "MIN_TIMEFRAME_COVERAGE_PRESENT": int(prep_policy.get("minimum_timeframe_count", 0)) >= 1,
        "CONCENTRATION_GATES_PRESENT": "maximum_single_symbol_share_percent" in prep_policy and "maximum_single_symbol_timeframe_share_percent" in prep_policy,
        "WALK_FORWARD_CONFIG_ENABLED": prep_policy.get("create_walk_forward_candidate_config") is True,
    }
    for code, ok in checks.items():
        findings.append(Finding("PASS" if ok else "FAIL", code, str(ok)))

    governance = cfg["governance"]
    false_flags = [
        "runtime_enabled",
        "strategy_runtime_enabled",
        "backtest_engine_enabled",
        "heavy_backtest_executed",
        "walk_forward_executed",
        "network_used",
        "public_network_requests_executed",
        "api_key_required",
        "private_endpoints_allowed",
        "signed_requests_allowed",
        "account_route_allowed",
        "execution_route_allowed",
        "withdrawal_route_allowed",
        "real_order_request_created",
        "real_order_submitted",
        "paper_order_request_created",
        "paper_order_fill_created",
        "live_trading_enabled",
        "ml_introduced",
        "ev_introduced",
        "kelly_introduced",
        "leverage_execution_introduced",
        "strategy_router_activated",
        "orchestrator_bridge_created",
    ]
    for flag in false_flags:
        findings.append(Finding("PASS" if governance.get(flag) is False else "FAIL", f"GOVERNANCE_FALSE::{flag}", str(governance.get(flag))))

    module_text = _read(Path("research/walk_forward_prep_review.py"))
    required_markers = [
        "WALK_FORWARD_PREP_REVIEW_COMPLETED",
        "RETAINED_EVENTS_MATCH_BEST_CANDIDATE",
        "SINGLE_SYMBOL_CONCENTRATION_OK",
        "NO_HEAVY_BACKTEST_EXECUTED",
        "NO_WALK_FORWARD_EXECUTED",
        "walk_forward_candidate_config.json",
        "next_retained_context_walk_forward_allowed",
        "next_heavy_backtest_required_now",
    ]
    for marker in required_markers:
        findings.append(Finding("PASS" if marker in module_text else "FAIL", "MODULE_MARKER", marker))

    forbidden = [
        "api/v3/order",
        "create_order(",
        "futures_create_order",
        "margin_create_order",
        "paper_broker.execute_order",
        "live_trading_enabled=True",
        "strategy_router_activated=True",
        "backtest_engine_enabled=True",
    ]
    all_text = "\n".join(_read(path) for path in Path(".").rglob("*.py") if not path.name.startswith("audit_"))
    for marker in forbidden:
        findings.append(Finding("PASS" if marker not in all_text else "FAIL", f"NO_FORBIDDEN_TEXT::{marker}", ""))

    for path in sorted(Path(".").rglob("*.py")):
        try:
            ast.parse(path.read_text(encoding="utf-8"))
            findings.append(Finding("PASS", "AST_PARSE", str(path)))
        except SyntaxError as exc:
            findings.append(Finding("FAIL", "AST_PARSE", f"{path}: {exc}"))

    fail_count = sum(1 for item in findings if item.status != "PASS")
    return {
        "audit_name": "ALSULTANBOT_CLEANFULL_4539_WALK_FORWARD_PREP_REVIEW_AUDIT",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "pass_count": sum(1 for item in findings if item.status == "PASS"),
        "fail_count": fail_count,
        "findings": [item.__dict__ for item in findings],
    }


def main() -> int:
    result = run_audit()
    print(result["audit_name"])
    print(f"overall_status={result['overall_status']}")
    print(f"pass_count={result['pass_count']}")
    print(f"fail_count={result['fail_count']}")
    for finding in result["findings"]:
        print(f"[{finding['status']}] {finding['code']} :: {finding['detail']}")
    return 0 if result["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
