"""Audit CleanFull v0.45.3.3 professional labeling architecture."""
from __future__ import annotations

import ast
import json
from dataclasses import dataclass
from pathlib import Path
from typing import List
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from research.professional_labeling_architecture import build_architecture_report


@dataclass(frozen=True)
class Finding:
    status: str
    code: str
    detail: str


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore") if path.exists() else ""


def run_audit() -> dict[str, object]:
    findings: List[Finding] = []
    required_files = [
        "docs/PROFESSIONAL_LABELING_EVALUATION_ARCHITECTURE.md",
        "config/professional_labeling_evaluation_architecture.json",
        "research/professional_labeling_architecture.py",
        "tests/test_professional_labeling_architecture.py",
    ]
    for rel in required_files:
        findings.append(Finding("PASS" if Path(rel).exists() else "FAIL", "REQUIRED_FILE", rel))

    settings = json.loads(Path("config/settings.json").read_text(encoding="utf-8", errors="ignore"))
    findings.append(Finding("PASS" if settings["project"]["version"] == "0.45.4.2" else "FAIL", "VERSION_SYNC", settings["project"].get("version", "")))

    architecture_cfg = settings.get("professional_labeling_architecture", {})
    for component in [
        "triple_barrier_event_labeling_policy",
        "contextual_trigger_filter_policy",
        "cross_sectional_ranking_policy",
        "cost_hurdle_rate_policy",
        "expectancy_evaluation_policy",
        "granular_symbol_timeframe_variant_reporting_policy",
        "measurement_integrity_policy",
    ]:
        findings.append(Finding("PASS" if component in architecture_cfg.get("required_components", []) else "FAIL", "REQUIRED_COMPONENT::" + component, component))

    triple = architecture_cfg.get("triple_barrier", {})
    findings.append(Finding("PASS" if triple.get("upper_barrier_source") == "ATR_ADAPTIVE_TAKE_PROFIT" else "FAIL", "TRIPLE_BARRIER_UPPER_ATR", str(triple.get("upper_barrier_source"))))
    findings.append(Finding("PASS" if triple.get("lower_barrier_source") == "ATR_ADAPTIVE_STOP_LOSS" else "FAIL", "TRIPLE_BARRIER_LOWER_ATR", str(triple.get("lower_barrier_source"))))
    findings.append(Finding("PASS" if triple.get("entry_price_policy") == "NEXT_BAR_OPEN_AFTER_SIGNAL_CLOSE" else "FAIL", "NO_LOOKAHEAD_ENTRY_POLICY", str(triple.get("entry_price_policy"))))
    findings.append(Finding("PASS" if triple.get("ambiguous_touch_policy") == "CONSERVATIVE_STOP_FIRST_OR_FLAG_FOR_REVIEW" else "FAIL", "AMBIGUOUS_TOUCH_POLICY", str(triple.get("ambiguous_touch_policy"))))

    hurdle = architecture_cfg.get("hurdle_rate", {})
    findings.append(Finding("PASS" if float(hurdle.get("round_trip_cost_bps", 0.0)) >= 20.0 else "FAIL", "CONSERVATIVE_HURDLE_20_BPS", str(hurdle.get("round_trip_cost_bps"))))
    findings.append(Finding("PASS" if hurdle.get("sub_hurdle_positive_gross_trade_is_failure") is True else "FAIL", "SUB_HURDLE_GROSS_POSITIVE_IS_FAILURE", str(hurdle.get("sub_hurdle_positive_gross_trade_is_failure"))))

    evaluation = architecture_cfg.get("evaluation", {})
    findings.append(Finding("PASS" if evaluation.get("disqualify_zero_trade_variants") is True else "FAIL", "ZERO_TRADE_VARIANTS_DISQUALIFIED", str(evaluation.get("disqualify_zero_trade_variants"))))
    findings.append(Finding("PASS" if evaluation.get("primary_metric") == "expectancy_over_drawdown" else "FAIL", "EXPECTANCY_PRIMARY_METRIC", str(evaluation.get("primary_metric"))))
    findings.append(Finding("PASS" if evaluation.get("required_reporting_granularity") == "symbol_x_timeframe_x_variant" else "FAIL", "GRANULARITY_REQUIRED", str(evaluation.get("required_reporting_granularity"))))

    integrity = architecture_cfg.get("measurement_integrity", {})
    findings.append(Finding("PASS" if integrity.get("all_window_denominator_required") is True else "FAIL", "ALL_WINDOW_DENOMINATOR_REQUIRED", str(integrity.get("all_window_denominator_required"))))
    findings.append(Finding("PASS" if integrity.get("fixture_data_cannot_unlock_real_data_review") is True else "FAIL", "FIXTURE_DATA_CANNOT_UNLOCK_REAL_REVIEW", str(integrity.get("fixture_data_cannot_unlock_real_data_review"))))
    findings.append(Finding("PASS" if integrity.get("primary_result_scaled_benchmark_disallowed") is True else "FAIL", "PRIMARY_SCALED_BENCHMARK_DISALLOWED", str(integrity.get("primary_result_scaled_benchmark_disallowed"))))

    report = build_architecture_report()
    findings.append(Finding("PASS" if report["architecture_status"] == "PASS" else "FAIL", "ARCHITECTURE_VALIDATION", str(report)))
    findings.append(Finding("PASS" if report["runtime_enabled"] is False else "FAIL", "NO_RUNTIME_ENABLED", str(report.get("runtime_enabled"))))
    findings.append(Finding("PASS" if report["live_trading_enabled"] is False else "FAIL", "NO_LIVE_TRADING", str(report.get("live_trading_enabled"))))

    py_files = [p for p in Path(".").rglob("*.py") if "__pycache__" not in str(p)]
    for path in py_files:
        try:
            ast.parse(_read(path))
            findings.append(Finding("PASS", "AST_PARSE", str(path)))
        except SyntaxError as exc:
            findings.append(Finding("FAIL", "AST_PARSE", f"{path}: {exc}"))

    fail_count = sum(1 for item in findings if item.status == "FAIL")
    pass_count = sum(1 for item in findings if item.status == "PASS")
    return {"overall_status": "PASS" if fail_count == 0 else "FAIL", "pass_count": pass_count, "fail_count": fail_count, "findings": findings}


def main() -> None:
    report = run_audit()
    print("ALSULTANBOT_CLEANFULL_4534_PROFESSIONAL_LABELING_ARCHITECTURE_AUDIT")
    print("overall_status=" + report["overall_status"])
    print("pass_count=" + str(report["pass_count"]))
    print("fail_count=" + str(report["fail_count"]))
    for finding in report["findings"]:
        print(f"[{finding.status}] {finding.code} :: {finding.detail}")


if __name__ == "__main__":
    main()
