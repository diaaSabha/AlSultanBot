"""Audit CleanFull v0.45.4.2 context filter calibration threshold sweep."""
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
        "docs/CONTEXT_FILTER_CALIBRATION_THRESHOLD_SWEEP.md",
        "config/context_filter_calibration_threshold_sweep.json",
        "research/context_filter_calibration_threshold_sweep.py",
        "tests/test_context_filter_calibration_threshold_sweep.py",
    ]
    for rel in required_files:
        findings.append(Finding("PASS" if Path(rel).exists() else "FAIL", "REQUIRED_FILE", rel))

    settings = json.loads(Path("config/settings.json").read_text(encoding="utf-8"))
    cfg = json.loads(Path("config/context_filter_calibration_threshold_sweep.json").read_text(encoding="utf-8"))
    findings.append(Finding("PASS" if settings["project"]["version"] == "0.45.4.2" else "FAIL", "VERSION_SYNC", settings["project"].get("version", "")))
    findings.append(Finding("PASS" if cfg["version"] == "0.45.4.2" else "FAIL", "CONFIG_VERSION_SYNC", str(cfg.get("version"))))

    source_path = str(cfg["source_policy"].get("source_filtered_events_path", ""))
    findings.append(Finding("PASS" if "contextual_trigger_filtered_events.csv" in source_path else "FAIL", "USES_4535_FILTERED_EVENTS", source_path))
    settings_cal = settings.get("context_filter_calibration_threshold_sweep", {})
    findings.append(Finding("PASS" if settings_cal.get("uses_existing_contextual_filtered_events") is True else "FAIL", "USES_EXISTING_CONTEXT_EVENTS", str(settings_cal.get("uses_existing_contextual_filtered_events"))))
    findings.append(Finding("PASS" if settings_cal.get("primary_metric") == "expectancy_over_drawdown" else "FAIL", "PRIMARY_METRIC_EXPECTANCY_OVER_DRAWDOWN", str(settings_cal.get("primary_metric"))))
    findings.append(Finding("PASS" if settings_cal.get("threshold_sweep_only") is True else "FAIL", "THRESHOLD_SWEEP_ONLY", str(settings_cal.get("threshold_sweep_only"))))

    policy = cfg["calibration_policy"]
    checks = {
        "ROUND_TRIP_20_BPS": float(policy.get("round_trip_cost_bps", 0.0)) == 20.0,
        "REQUIRED_NET_25_BPS": float(policy.get("required_net_bps", 0.0)) == 25.0,
        "MINIMUM_EVENTS_PER_CANDIDATE_PRESENT": int(policy.get("minimum_events_per_candidate", 0)) > 0,
        "PROFIT_FACTOR_GATE_PRESENT": float(policy.get("minimum_profit_factor", 0.0)) >= 1.0,
        "CANDIDATE_GRID_PRESENT": bool(policy.get("candidate_grid")),
    }
    for code, ok in checks.items():
        findings.append(Finding("PASS" if ok else "FAIL", code, str(ok)))

    required_families = [
        "WICK_LIQUIDITY_SWEEP",
        "BREAKOUT_VOLUME_CONFIRMATION",
        "COMPRESSION_BREAKOUT_SETUP",
        "CROSS_SECTIONAL_TOP_GAINER",
        "RANGE_MEAN_REVERSION_CONTEXT",
    ]
    grid = policy.get("candidate_grid", {})
    for family in required_families:
        findings.append(Finding("PASS" if family in grid else "FAIL", "REQUIRED_CALIBRATION_FAMILY", family))

    governance = cfg["governance"]
    false_flags = [
        "runtime_enabled",
        "strategy_runtime_enabled",
        "backtest_engine_enabled",
        "network_used",
        "public_network_requests_executed",
        "api_key_required",
        "private_endpoints_allowed",
        "signed_requests_allowed",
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

    module_text = _read(Path("research/context_filter_calibration_threshold_sweep.py"))
    required_markers = [
        "CONTEXT_FILTER_CALIBRATION_THRESHOLD_SWEEP_COMPLETED",
        "candidate_threshold_set_count",
        "KEEP_CALIBRATED_FILTER",
        "NO_THRESHOLD_CANDIDATE_WITH_POSITIVE_EXPECTANCY",
        "context_filter_calibration_candidate_sweep.csv",
        "context_filter_calibration_family_decision_map.csv",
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
        "audit_name": "ALSULTANBOT_CLEANFULL_4539_CONTEXT_FILTER_CALIBRATION_AUDIT",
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
