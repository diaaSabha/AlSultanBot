"""Audit CleanFull v0.45.4.2 contextual trigger filter smoke."""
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
        "docs/CONTEXTUAL_TRIGGER_FILTER_SMOKE.md",
        "config/contextual_trigger_filter_smoke.json",
        "research/contextual_trigger_filter_smoke.py",
        "tests/test_contextual_trigger_filter_smoke.py",
    ]
    for rel in required_files:
        findings.append(Finding("PASS" if Path(rel).exists() else "FAIL", "REQUIRED_FILE", rel))

    settings = json.loads(Path("config/settings.json").read_text(encoding="utf-8"))
    cfg = json.loads(Path("config/contextual_trigger_filter_smoke.json").read_text(encoding="utf-8"))
    findings.append(Finding("PASS" if settings["project"]["version"] == "0.45.4.2" else "FAIL", "VERSION_SYNC", settings["project"].get("version", "")))
    findings.append(Finding("PASS" if cfg["version"] == "0.45.4.2" else "FAIL", "CONFIG_VERSION_SYNC", str(cfg.get("version"))))

    required_filters = [
        "wick_liquidity_sweep",
        "breakout_volume_confirmation",
        "compression_breakout_setup",
        "cross_sectional_top_gainer",
        "range_mean_reversion_context",
    ]
    settings_filters = settings.get("contextual_trigger_filter", {}).get("context_filters", [])
    for item in required_filters:
        findings.append(Finding("PASS" if item in settings_filters else "FAIL", "REQUIRED_CONTEXT_FILTER", item))

    source_path = str(cfg["source_policy"].get("source_event_labels_path", ""))
    findings.append(Finding("PASS" if "professional_triple_barrier_event_labels.csv" in source_path else "FAIL", "USES_4534_EVENT_LABELS", source_path))

    policy = cfg["filter_policy"]
    checks = {
        "ROUND_TRIP_20_BPS": float(policy.get("round_trip_cost_bps", 0.0)) == 20.0,
        "REQUIRED_NET_25_BPS": float(policy.get("min_required_net_bps", 0.0)) == 25.0,
        "CROSS_SECTIONAL_Z_PRESENT": "cross_sectional_z_threshold" in policy,
        "WICK_CONTEXT_PRESENT": "wick_min_ratio" in policy,
        "VOLUME_CONTEXT_PRESENT": "breakout_min_volume_ratio" in policy,
        "COMPRESSION_CONTEXT_PRESENT": "compression_max_range_percent" in policy,
        "RANGE_CONTEXT_PRESENT": "range_edge_zone" in policy,
    }
    for code, ok in checks.items():
        findings.append(Finding("PASS" if ok else "FAIL", code, str(policy.get(code.lower(), ""))))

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

    module_text = _read(Path("research/contextual_trigger_filter_smoke.py"))
    required_markers = [
        "WICK_LIQUIDITY_SWEEP",
        "BREAKOUT_VOLUME_CONFIRMATION",
        "COMPRESSION_BREAKOUT_SETUP",
        "CROSS_SECTIONAL_TOP_GAINER",
        "RANGE_MEAN_REVERSION_CONTEXT",
        "CONTEXTUAL_TRIGGER_FILTER_SMOKE_COMPLETED",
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
        "audit_name": "ALSULTANBOT_CLEANFULL_4539_CONTEXTUAL_TRIGGER_FILTER_SMOKE_AUDIT",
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
