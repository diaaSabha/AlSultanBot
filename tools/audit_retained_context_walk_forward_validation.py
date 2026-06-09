"""Audit CleanFull v0.45.4.2 retained-context walk-forward validation."""
from __future__ import annotations

import ast
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Finding:
    status: str
    code: str
    detail: str


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def run_audit() -> dict[str, object]:
    findings: list[Finding] = []
    required_files = [
        "docs/RETAINED_CONTEXT_WALK_FORWARD_VALIDATION.md",
        "config/retained_context_walk_forward_validation.json",
        "research/retained_context_walk_forward_validation.py",
        "tests/test_retained_context_walk_forward_validation.py",
    ]
    for rel in required_files:
        findings.append(Finding("PASS" if Path(rel).exists() else "FAIL", "REQUIRED_FILE", rel))

    settings = _load_json(Path("config/settings.json"))
    cfg = _load_json(Path("config/retained_context_walk_forward_validation.json"))
    findings.append(Finding("PASS" if settings["project"]["version"] == "0.45.4.2" else "FAIL", "VERSION_SYNC", settings["project"].get("version", "")))
    findings.append(Finding("PASS" if cfg.get("version") == "0.45.4.2" else "FAIL", "CONFIG_VERSION_SYNC", str(cfg.get("version"))))

    source = cfg["source_policy"]
    wf = cfg["walk_forward_policy"]
    gov = cfg["governance"]
    findings.append(Finding("PASS" if source.get("required_best_context_family") == "BREAKOUT_VOLUME_CONFIRMATION" else "FAIL", "RETAINED_CONTEXT_FAMILY_REQUIRED", str(source.get("required_best_context_family"))))
    findings.append(Finding("PASS" if int(wf.get("window_days")) == int(wf.get("step_days")) else "FAIL", "NON_OVERLAPPING_WINDOWS", f"window_days={wf.get('window_days')} step_days={wf.get('step_days')}"))
    findings.append(Finding("PASS" if wf.get("use_all_window_denominator") is True else "FAIL", "ALL_WINDOW_DENOMINATOR_REQUIRED", str(wf.get("use_all_window_denominator"))))
    findings.append(Finding("PASS" if wf.get("zero_trade_windows_disqualified") is True else "FAIL", "ZERO_TRADE_WINDOWS_DISQUALIFIED", str(wf.get("zero_trade_windows_disqualified"))))
    findings.append(Finding("PASS" if gov.get("heavy_backtest_executed") is False else "FAIL", "NO_HEAVY_BACKTEST", str(gov.get("heavy_backtest_executed"))))
    findings.append(Finding("PASS" if gov.get("strategy_runtime_enabled") is False else "FAIL", "NO_STRATEGY_RUNTIME", str(gov.get("strategy_runtime_enabled"))))
    findings.append(Finding("PASS" if gov.get("strategy_router_activated") is False else "FAIL", "NO_STRATEGY_ROUTER", str(gov.get("strategy_router_activated"))))
    findings.append(Finding("PASS" if gov.get("real_order_request_created") is False else "FAIL", "NO_REAL_ORDERS", str(gov.get("real_order_request_created"))))
    findings.append(Finding("PASS" if gov.get("live_trading_enabled") is False else "FAIL", "NO_LIVE_TRADING", str(gov.get("live_trading_enabled"))))

    module_text = _read(Path("research/retained_context_walk_forward_validation.py"))
    required_markers = [
        "PREP_BEST_CONTEXT_FAMILY_FALLBACK",
        "CLEANFULL_4539_RETAINED_CONTEXT_WALK_FORWARD_VALIDATION",
        "passing_window_percent_all_windows",
        "zero_event_window_percent",
        "RETAINED_CONTEXT_ONLY_EXISTING_LABELS_NO_STRATEGY_RUNTIME",
        "next_heavy_backtest_required_now",
    ]
    for marker in required_markers:
        findings.append(Finding("PASS" if marker in module_text else "FAIL", "MODULE_MARKER", marker))

    forbidden = [
        "api/v3/" + "order",
        "create_" + "order(",
        "futures_create_" + "order",
        "margin_create_" + "order",
        "paper_broker." + "execute_order",
        "live_trading_enabled" + "=True",
        "strategy_router_activated" + "=True",
    ]
    code_files = [p for p in Path(".").rglob("*.py") if "__pycache__" not in str(p) and not str(p).startswith("tools")]
    for pattern in forbidden:
        offenders = [str(path) for path in code_files if pattern in _read(path)]
        findings.append(Finding("PASS" if not offenders else "FAIL", "NO_FORBIDDEN_TEXT::" + pattern, ",".join(offenders)))

    for path in code_files:
        try:
            ast.parse(_read(path))
            findings.append(Finding("PASS", "AST_PARSE", str(path)))
        except SyntaxError as exc:
            findings.append(Finding("FAIL", "AST_PARSE", f"{path}: {exc}"))

    fail_count = sum(1 for f in findings if f.status == "FAIL")
    pass_count = sum(1 for f in findings if f.status == "PASS")
    return {"overall_status": "PASS" if fail_count == 0 else "FAIL", "pass_count": pass_count, "fail_count": fail_count, "findings": findings}


def main() -> None:
    report = run_audit()
    print("ALSULTANBOT_CLEANFULL_4539_RETAINED_CONTEXT_WALK_FORWARD_VALIDATION_AUDIT")
    print("overall_status=" + str(report["overall_status"]))
    print("pass_count=" + str(report["pass_count"]))
    print("fail_count=" + str(report["fail_count"]))
    for finding in report["findings"]:
        print(f"[{finding.status}] {finding.code} :: {finding.detail}")


if __name__ == "__main__":
    main()
