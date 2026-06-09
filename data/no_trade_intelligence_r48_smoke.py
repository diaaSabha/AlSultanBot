"""Smoke runner for r48.3 No-Trade Intelligence Core."""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from research.no_trade_intelligence_core import (
    EdgeAssessment,
    NoTradeAnalytics,
    Position,
    VERSION,
    decision_to_dict,
    evaluate_no_trade_decision,
)

DEFAULT_OUTPUT_DIR = Path("memory/no_trade_intelligence_core")


@dataclass(frozen=True)
class DummyRegimeSnapshot:
    state: str
    confidence: float
    state_4h: str
    state_1h: str
    state_15m: str
    mtf_agreement_score: float


@dataclass(frozen=True)
class DummyDriftSnapshot:
    severity: str
    primary_drifted_feature: Optional[str]
    reference_available: bool = True
    size_multiplier: float = 1.0


def _load_source_report() -> Dict[str, Any]:
    candidates = [
        Path("memory/feature_drift_detector/r48_2_drift_detector_report.json"),
        Path("memory/feature_drift_detector/feature_drift_detector_report.json"),
    ]
    for path in candidates:
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                return {}
    return {}


def _source_passed(report: Dict[str, Any]) -> bool:
    return bool(report.get("r48_2_passed") or report.get("next_no_trade_intelligence_allowed"))


def _sample_cases() -> List[Dict[str, Any]]:
    good_edge = EdgeAssessment(kelly_fraction=0.08, expected_value_r=0.07, win_rate_ema=0.56, profit_factor=1.30, regime_win_rate=0.57)
    weak_edge = EdgeAssessment(kelly_fraction=-0.01, expected_value_r=0.01, win_rate_ema=0.44, profit_factor=0.95, regime_win_rate=0.43)
    return [
        {
            "symbol": "BTCUSDT",
            "direction": "LONG",
            "regime": DummyRegimeSnapshot("TREND_BULL", 0.82, "TREND_BULL", "TREND_BULL", "TREND_BULL", 1.0),
            "drift": DummyDriftSnapshot("SEVERE", "log_returns"),
            "edge": good_edge,
            "utc_hour": 13,
        },
        {
            "symbol": "ETHUSDT",
            "direction": "LONG",
            "regime": DummyRegimeSnapshot("CHAOS", 0.91, "CHAOS", "CHAOS", "CHAOS", 1.0),
            "drift": DummyDriftSnapshot("NONE", None),
            "edge": good_edge,
            "utc_hour": 13,
        },
        {
            "symbol": "BNBUSDT",
            "direction": "LONG",
            "regime": DummyRegimeSnapshot("TREND_BULL", 0.76, "TREND_BULL", "TREND_BULL", "RANGE", 0.67),
            "drift": DummyDriftSnapshot("MILD", "volume_zscore"),
            "edge": good_edge,
            "utc_hour": 9,
        },
        {
            "symbol": "XRPUSDT",
            "direction": "LONG",
            "regime": DummyRegimeSnapshot("UNCLEAR", 0.38, "TREND_BULL", "RANGE", "TREND_BEAR", 0.0),
            "drift": DummyDriftSnapshot("NONE", None),
            "edge": good_edge,
            "utc_hour": 13,
        },
        {
            "symbol": "ADAUSDT",
            "direction": "SHORT",
            "regime": DummyRegimeSnapshot("TREND_BULL", 0.71, "TREND_BULL", "TREND_BULL", "TREND_BULL", 1.0),
            "drift": DummyDriftSnapshot("NONE", None),
            "edge": good_edge,
            "utc_hour": 13,
        },
        {
            "symbol": "DOGEUSDT",
            "direction": "LONG",
            "regime": DummyRegimeSnapshot("RANGE", 0.62, "RANGE", "RANGE", "RANGE", 1.0),
            "drift": DummyDriftSnapshot("NONE", None),
            "edge": weak_edge,
            "utc_hour": 14,
        },
        {
            "symbol": "LINKUSDT",
            "direction": "LONG",
            "regime": DummyRegimeSnapshot("TREND_BULL", 0.80, "TREND_BULL", "TREND_BULL", "TREND_BULL", 1.0),
            "drift": DummyDriftSnapshot("NONE", None),
            "edge": good_edge,
            "open_positions": [
                Position("SOLUSDT", 15, "TREND_BULL"),
                Position("BNBUSDT", 10, "TREND_BULL"),
                Position("XRPUSDT", 8, "TREND_BULL"),
                Position("ADAUSDT", 8, "RANGE"),
            ],
            "proposed_risk_usd": 8.0,
            "utc_hour": 13,
        },
        {
            "symbol": "TRXUSDT",
            "direction": "LONG",
            "regime": DummyRegimeSnapshot("TREND_BULL", 0.82, "TREND_BULL", "TREND_BULL", "TREND_BULL", 1.0),
            "drift": DummyDriftSnapshot("NONE", None),
            "edge": good_edge,
            "current_equity": 790.0,
            "peak_equity": 1000.0,
            "consecutive_losses": 2,
            "utc_hour": 13,
        },
        {
            "symbol": "SOLUSDT",
            "direction": "LONG",
            "regime": DummyRegimeSnapshot("TREND_BULL", 0.82, "TREND_BULL", "TREND_BULL", "TREND_BULL", 1.0),
            "drift": DummyDriftSnapshot("NONE", None),
            "edge": good_edge,
            "utc_hour": 21,
        },
        {
            "symbol": "BNBUSDT",
            "direction": "LONG",
            "regime": DummyRegimeSnapshot("TREND_BULL", 0.82, "TREND_BULL", "TREND_BULL", "TREND_BULL", 1.0),
            "drift": DummyDriftSnapshot("NONE", None),
            "edge": good_edge,
            "utc_hour": 13,
        },
    ]


def run_default_no_trade_intelligence_core(output_dir: Path = DEFAULT_OUTPUT_DIR, overwrite: bool = False, progress: bool = False) -> Dict[str, Any]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / "r48_3_no_trade_intelligence_report.json"
    decisions_path = output_dir / "r48_3_no_trade_decisions.csv"
    reason_summary_path = output_dir / "r48_3_reason_summary.csv"
    layer_summary_path = output_dir / "r48_3_layer_summary.csv"
    analytics_path = output_dir / "r48_3_no_trade_analytics.json"
    if report_path.exists() and not overwrite:
        raise FileExistsError(f"output already exists: {report_path}")

    source_report = _load_source_report()
    source_loaded = bool(source_report)
    source_passed = _source_passed(source_report)
    if progress:
        print("r48_3_progress=loaded_source_r48_2")

    analytics = NoTradeAnalytics()
    rows: List[Dict[str, Any]] = []
    no_trade_streak = 0
    for index, case in enumerate(_sample_cases()):
        decision = evaluate_no_trade_decision(
            symbol=case["symbol"],
            proposed_direction=case["direction"],
            regime_snapshot=case["regime"],
            drift_snapshot=case["drift"],
            edge_assessment=case.get("edge"),
            open_positions=case.get("open_positions", []),
            proposed_risk_usd=float(case.get("proposed_risk_usd", 10.0)),
            nav_usd=float(case.get("nav_usd", 1000.0)),
            current_equity=float(case.get("current_equity", 1000.0)),
            peak_equity=float(case.get("peak_equity", 1000.0)),
            consecutive_losses=int(case.get("consecutive_losses", 0)),
            utc_hour=int(case.get("utc_hour", 13)),
            news_blackout_active=bool(case.get("news_blackout_active", False)),
            no_trade_streak=no_trade_streak,
            evaluation_timestamp=1700000000 + index,
        )
        no_trade_streak = 0 if decision.trade_allowed else decision.no_trade_streak
        analytics.update(decision)
        rows.append(decision_to_dict(decision))

    if progress:
        print("r48_3_progress=evaluated_no_trade_cases")

    with decisions_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    reason_counts: Dict[str, int] = analytics.reason_counts
    with reason_summary_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["reason", "count"])
        writer.writeheader()
        for reason, count in sorted(reason_counts.items()):
            writer.writerow({"reason": reason, "count": count})

    with layer_summary_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["layer", "count"])
        writer.writeheader()
        for layer, count in sorted(analytics.layer_block_counts.items()):
            writer.writerow({"layer": layer, "count": count})

    insights = analytics.get_insights()
    analytics_path.write_text(json.dumps(insights, indent=2, sort_keys=True), encoding="utf-8")

    required_reasons = {
        "SEVERE_DRIFT_MODEL_INVALID",
        "CHAOS_REGIME",
        "UNCLEAR_REGIME_CONFLICT",
        "DIRECTION_AGAINST_4H",
        "KELLY_NON_POSITIVE",
        "MAX_CONCURRENT_POSITIONS",
        "DRAWDOWN_HALT",
        "DEAD_ZONE_SESSION",
    }
    observed_reasons = set(reason_counts.keys())
    gate_layers = {"regime", "drift", "mtf", "edge", "portfolio", "drawdown", "session"}
    observed_layers = set(analytics.layer_block_counts.keys())
    trade_allowed_count = sum(1 for row in rows if row["trade_allowed"])
    no_trade_count = len(rows) - trade_allowed_count
    blockers: List[str] = []
    if not source_loaded:
        blockers.append("SOURCE_R48_2_REPORT_NOT_LOADED")
    if not source_passed:
        blockers.append("SOURCE_R48_2_NOT_PASSED")
    if not required_reasons.issubset(observed_reasons):
        blockers.append("REQUIRED_NO_TRADE_REASON_COVERAGE_MISSING")
    if not gate_layers.issubset(observed_layers | {"none"}):
        blockers.append("REQUIRED_GATE_LAYER_COVERAGE_MISSING")
    if trade_allowed_count < 1:
        blockers.append("NO_TRADE_INTELLIGENCE_ALLOWED_CASE_MISSING")
    if no_trade_count < 5:
        blockers.append("NO_TRADE_COVERAGE_TOO_LOW")

    passed = not blockers
    report = {
        "r48_3_status": "NO_TRADE_INTELLIGENCE_CORE_COMPLETED",
        "r48_3_decision": "NO_TRADE_INTELLIGENCE_READY_FOR_ADAPTIVE_ENTRY_MTF_REVIEW" if passed else "NO_TRADE_INTELLIGENCE_REPAIR_REQUIRED",
        "version": VERSION,
        "source_r48_2_report_loaded": source_loaded,
        "source_r48_2_passed": source_passed,
        "evaluated_decision_count": len(rows),
        "trade_allowed_count": trade_allowed_count,
        "no_trade_count": no_trade_count,
        "no_trade_rate_percent": round(no_trade_count / max(1, len(rows)) * 100.0, 6),
        "reason_taxonomy_coverage_passed": required_reasons.issubset(observed_reasons),
        "observed_reason_count": len(observed_reasons),
        "observed_reasons": sorted(observed_reasons),
        "gate_layer_coverage_passed": gate_layers.issubset(observed_layers | {"none"}),
        "observed_blocking_layers": sorted(observed_layers),
        "decision_outputs_created": True,
        "analytics_created": True,
        "next_adaptive_entry_mtf_allowed": passed,
        "entry_signal_created": False,
        "xgboost_created": False,
        "sizing_created": False,
        "order_created": False,
        "activation_created": False,
        "r48_3_passed": passed,
        "blocker_summary": blockers,
    }
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    report = run_default_no_trade_intelligence_core(Path(args.output_dir), overwrite=args.overwrite_output, progress=args.progress)
    fields = [
        "r48_3_status",
        "r48_3_decision",
        "version",
        "source_r48_2_report_loaded",
        "source_r48_2_passed",
        "evaluated_decision_count",
        "trade_allowed_count",
        "no_trade_count",
        "no_trade_rate_percent",
        "reason_taxonomy_coverage_passed",
        "observed_reason_count",
        "gate_layer_coverage_passed",
        "next_adaptive_entry_mtf_allowed",
        "entry_signal_created",
        "xgboost_created",
        "sizing_created",
        "order_created",
        "activation_created",
        "r48_3_passed",
        "blocker_summary",
    ]
    for field in fields:
        print(f"{field}={report[field]}")
    print(f"output_dir={args.output_dir}")
    print(f"r48_3_report_path={Path(args.output_dir) / 'r48_3_no_trade_intelligence_report.json'}")


if __name__ == "__main__":
    main()
