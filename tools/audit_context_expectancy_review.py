"""Audit CleanFull v0.45.4.2 context expectancy review."""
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
        "docs/CONTEXT_EXPECTANCY_REVIEW.md",
        "config/context_expectancy_review.json",
        "research/context_expectancy_review.py",
        "tests/test_context_expectancy_review.py",
    ]
    for rel in required_files:
        findings.append(Finding("PASS" if Path(rel).exists() else "FAIL", "REQUIRED_FILE", rel))

    settings = json.loads(Path("config/settings.json").read_text(encoding="utf-8"))
    cfg = json.loads(Path("config/context_expectancy_review.json").read_text(encoding="utf-8"))
    findings.append(Finding("PASS" if settings["project"]["version"] == "0.45.4.2" else "FAIL", "VERSION_SYNC", settings["project"].get("version", "")))
    findings.append(Finding("PASS" if cfg["version"] == "0.45.4.2" else "FAIL", "CONFIG_VERSION_SYNC", str(cfg.get("version"))))

    source_path = str(cfg["source_policy"].get("source_filtered_events_path", ""))
    findings.append(Finding("PASS" if "contextual_trigger_filtered_events.csv" in source_path else "FAIL", "USES_4535_FILTERED_EVENTS", source_path))
    settings_review = settings.get("context_expectancy_review", {})
    findings.append(Finding("PASS" if settings_review.get("uses_existing_contextual_filtered_events") is True else "FAIL", "USES_EXISTING_CONTEXT_EVENTS", str(settings_review.get("uses_existing_contextual_filtered_events"))))
    findings.append(Finding("PASS" if settings_review.get("primary_metric") == "expectancy_over_drawdown" else "FAIL", "PRIMARY_METRIC_EXPECTANCY_OVER_DRAWDOWN", str(settings_review.get("primary_metric"))))

    review_policy = cfg["review_policy"]
    checks = {
        "ROUND_TRIP_20_BPS": float(review_policy.get("round_trip_cost_bps", 0.0)) == 20.0,
        "REQUIRED_NET_25_BPS": float(review_policy.get("required_net_bps", 0.0)) == 25.0,
        "MINIMUM_FAMILY_EVENTS_PRESENT": int(review_policy.get("minimum_family_events", 0)) > 0,
        "MINIMUM_STF_EVENTS_PRESENT": int(review_policy.get("minimum_symbol_timeframe_family_events", 0)) > 0,
        "QUALITY_GATE_ACCEPTED_VS_REJECTED": review_policy.get("quality_gate_requires_accepted_better_than_rejected") is True,
        "QUALITY_GATE_FAMILY_POSITIVE_EXPECTANCY": review_policy.get("quality_gate_requires_at_least_one_family_positive_expectancy") is True,
    }
    for code, ok in checks.items():
        findings.append(Finding("PASS" if ok else "FAIL", code, str(ok)))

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

    module_text = _read(Path("research/context_expectancy_review.py"))
    required_markers = [
        "CONTEXT_EXPECTANCY_REVIEW_COMPLETED",
        "accepted_better_than_rejected",
        "positive_share_lift_passed",
        "family_positive_expectancy_found",
        "context_family_quality_attribution.csv",
        "context_symbol_timeframe_family_quality.csv",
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
        "audit_name": "ALSULTANBOT_CLEANFULL_4539_CONTEXT_EXPECTANCY_REVIEW_AUDIT",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "pass_count": sum(1 for item in findings if item.status == "PASS"),
        "fail_count": fail_count,
        "findings": [item.__dict__ for item in findings],
    }


def main() -> int:
    report = run_audit()
    print(report["audit_name"])
    print(f"overall_status={report['overall_status']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    for item in report["findings"]:
        print(f"[{item['status']}] {item['code']} :: {item['detail']}")
    return 0 if report["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
