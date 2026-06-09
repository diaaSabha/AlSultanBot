from __future__ import annotations

import json
import tempfile
from pathlib import Path
import unittest

import pandas as pd

from research.institutional_atr_geometry_on_extended_information_bars import (
    BANNED_KLINE_COLUMNS,
    RiskGeometryConfig,
    compute_atr_geometry,
    run_institutional_atr_geometry_on_information_bars,
    validate_information_bars,
    validate_source_report,
)


def make_bars(n: int = 180) -> pd.DataFrame:
    rows = []
    bar_types = ["dollar", "dollar_imbalance", "tick", "tick_imbalance", "volume", "volume_imbalance"]
    for symbol, price0 in [("BTCUSDT", 65000.0), ("ETHUSDT", 3500.0)]:
        for bar_type in bar_types:
            for i in range(n):
                price = price0 * (1.0 + 0.00015 * i)
                span = price * (0.006 if "imbalance" in bar_type else 0.004)
                rows.append({
                    "symbol": symbol,
                    "bar_type": bar_type,
                    "bar_id": i,
                    "start_time_ms": 1700000000000 + i * 10000,
                    "end_time_ms": 1700000000000 + (i + 1) * 10000,
                    "duration_ms": 10000 + (i % 7) * 100,
                    "trade_count": 75 + (i % 5),
                    "open": price,
                    "high": price + span,
                    "low": price - span,
                    "close": price + span * 0.1,
                    "volume": 10 + i * 0.01,
                    "dollar_value": 100000 + i * 100,
                    "vwap": price,
                    "source_timeframe_used": False,
                    "event_clock_valid": True,
                })
    return pd.DataFrame(rows)


def make_source_report(path: Path, ready: bool = True) -> None:
    payload = {
        "r48_9_r8_r3_status": "EXTENDED_IMBALANCE_BAR_COVERAGE_EXPANSION_COMPLETED" if ready else "BAD",
        "r48_9_r8_r3_decision": "EXTENDED_IMBALANCE_BAR_COVERAGE_READY_FOR_R9_R1_ATR_GEOMETRY_NO_REPLAY" if ready else "BAD",
        "r9_r1_atr_geometry_allowed_for_review": ready,
        "coverage_failure_count": 0 if ready else 1,
        "r9_readiness_failure_count": 0 if ready else 1,
        "strict_kline_rejection_enforced": True,
        "source_quality_contract_passed": True,
        "public_endpoint_used": "/api/v3/aggTrades",
        "fixed_timeframe_klines_used": False,
        "kline_timeframe_dependency_removed": True,
        "information_bar_engine_only": True,
        "replay_validation_executed": False,
        "runtime_parameters_published": False,
        "paper_trading_started": False,
        "live_trading": False,
        "timeframe_contract_failure_count": 0,
        "source_trade_count": 450000,
        "information_bar_count": 65386,
    }
    path.write_text(json.dumps(payload), encoding="utf-8")


class R48R9R1ExtendedInformationBarATRTests(unittest.TestCase):
    def test_source_report_requires_r8_r3_readiness(self) -> None:
        ready = json.loads(Path(tempfile.gettempdir()).joinpath("dummy.json").write_text("{}") if False else "{}")
        payload = {
            "r48_9_r8_r3_status": "EXTENDED_IMBALANCE_BAR_COVERAGE_EXPANSION_COMPLETED",
            "r48_9_r8_r3_decision": "EXTENDED_IMBALANCE_BAR_COVERAGE_READY_FOR_R9_R1_ATR_GEOMETRY_NO_REPLAY",
            "r9_r1_atr_geometry_allowed_for_review": True,
            "coverage_failure_count": 0,
            "r9_readiness_failure_count": 0,
            "strict_kline_rejection_enforced": True,
            "source_quality_contract_passed": True,
            "public_endpoint_used": "/api/v3/aggTrades",
            "fixed_timeframe_klines_used": False,
            "kline_timeframe_dependency_removed": True,
            "information_bar_engine_only": True,
            "replay_validation_executed": False,
            "runtime_parameters_published": False,
            "paper_trading_started": False,
            "live_trading": False,
            "timeframe_contract_failure_count": 0,
            "source_trade_count": 450000,
            "information_bar_count": 65386,
        }
        ok, failures = validate_source_report(payload)
        self.assertTrue(ok, failures)
        payload["coverage_failure_count"] = 1
        ok, failures = validate_source_report(payload)
        self.assertFalse(ok)
        self.assertIn("SOURCE_INFORMATION_BAR_COVERAGE_FAILURES_PRESENT", failures)

    def test_rejects_kline_columns(self) -> None:
        df = make_bars(10)
        df["interval"] = "1h"
        ok, failures = validate_information_bars(df)
        self.assertFalse(ok)
        self.assertTrue(any("BANNED_KLINE_COLUMNS" in item for item in failures))
        self.assertIn("interval", BANNED_KLINE_COLUMNS)


    def test_zero_duration_event_bars_allowed_but_negative_duration_rejected(self) -> None:
        df = make_bars(60)
        df.loc[df.index[0], "duration_ms"] = 0
        ok, failures = validate_information_bars(df)
        self.assertTrue(ok, failures)
        df.loc[df.index[1], "duration_ms"] = -1
        ok, failures = validate_information_bars(df)
        self.assertFalse(ok)
        self.assertIn("NEGATIVE_DURATION_MS_VALUES_PRESENT", failures)

    def test_computes_atr_geometry_without_replay_or_orders(self) -> None:
        rows = compute_atr_geometry(make_bars(180), config=RiskGeometryConfig(round_trip_cost_bps=20.0))
        self.assertIn("event_true_range", rows.columns)
        self.assertIn("causal_capped_true_range", rows.columns)
        self.assertIn("adaptive_atr", rows.columns)
        self.assertIn("cost_r", rows.columns)
        self.assertFalse(rows["replay_validation_executed"].any())
        self.assertFalse(rows["order_signal_created"].any())
        self.assertGreater(rows["warmup_complete"].sum(), 0)

    def test_run_creates_report_and_candidates_review_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            out = root / "out"
            source.mkdir()
            make_source_report(source / "r48_9_r8_r3_extended_imbalance_coverage_report.json")
            make_bars(180).to_csv(source / "r48_9_r8_r3_extended_information_bars.csv", index=False)
            report = run_institutional_atr_geometry_on_information_bars(source, out, overwrite_output=True)
            self.assertEqual(report["network_used"], False)
            self.assertEqual(report["replay_validation_executed"], False)
            self.assertEqual(report["paper_trading_started"], False)
            self.assertEqual(report["live_trading"], False)
            self.assertEqual(report["source_r9_r1_atr_geometry_allowed_for_review"], True)
            self.assertTrue((out / "r48_9_r9_r1_atr_extended_information_bar_geometry_report.json").exists())
            self.assertTrue((out / "r48_9_r9_r1_atr_extended_information_bar_geometry_rows.csv").exists())

    def test_invalid_source_report_forces_remediation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            out = root / "out"
            source.mkdir()
            make_source_report(source / "r48_9_r8_r3_extended_imbalance_coverage_report.json", ready=False)
            make_bars(180).to_csv(source / "r48_9_r8_r3_extended_information_bars.csv", index=False)
            report = run_institutional_atr_geometry_on_information_bars(source, out, overwrite_output=True)
            self.assertIn("REMEDIATION_REQUIRED", report["r48_9_r9_r1_decision"])
            self.assertFalse(report["r48_9_r9_r1_passed"])


if __name__ == "__main__":
    unittest.main()
