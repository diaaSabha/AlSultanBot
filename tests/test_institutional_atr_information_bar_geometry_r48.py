from __future__ import annotations

import json
import tempfile
from pathlib import Path
import unittest

import pandas as pd

from research.institutional_atr_geometry_on_information_bars import (
    BANNED_KLINE_COLUMNS,
    RiskGeometryConfig,
    compute_atr_geometry,
    run_institutional_atr_geometry_on_information_bars,
    validate_information_bars,
)


def make_bars(n: int = 90) -> pd.DataFrame:
    rows = []
    for symbol, price0 in [("BTCUSDT", 65000.0), ("ETHUSDT", 3500.0)]:
        for i in range(n):
            price = price0 * (1.0 + 0.0005 * i)
            span = price * 0.004
            rows.append({
                "symbol": symbol,
                "bar_type": "dollar",
                "bar_id": i,
                "start_time_ms": 1700000000000 + i * 10000,
                "end_time_ms": 1700000000000 + (i + 1) * 10000,
                "duration_ms": 10000,
                "trade_count": 75,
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


def make_source_report(path: Path) -> None:
    payload = {
        "r48_9_r8_r1_status": "STRICT_INSTITUTIONAL_EVENT_TIME_INFORMATION_BAR_REBUILD_COMPLETED",
        "r48_9_r8_r1_decision": "INSTITUTIONAL_TIME_ENGINE_READY_FOR_ATR_GEOMETRY_ON_INFORMATION_BARS_REVIEW_NO_REPLAY",
        "institutional_time_engine_verdict": "READY",
        "strict_kline_rejection_enforced": True,
        "source_quality_contract_passed": True,
        "trade_level_source_used": True,
        "fixed_timeframe_klines_used": False,
        "kline_timeframe_dependency_removed": True,
        "information_bar_engine_only": True,
        "replay_validation_executed": False,
        "runtime_parameters_published": False,
        "paper_trading_started": False,
        "live_trading": False,
        "timeframe_contract_failure_count": 0,
    }
    path.write_text(json.dumps(payload), encoding="utf-8")


class R48R9InformationBarATRTests(unittest.TestCase):
    def test_rejects_kline_columns(self) -> None:
        df = make_bars(10)
        df["interval"] = "1h"
        ok, failures = validate_information_bars(df)
        self.assertFalse(ok)
        self.assertTrue(any("BANNED_KLINE_COLUMNS" in item for item in failures))
        self.assertIn("interval", BANNED_KLINE_COLUMNS)

    def test_computes_atr_geometry_without_replay_or_orders(self) -> None:
        rows = compute_atr_geometry(make_bars(90), config=RiskGeometryConfig(round_trip_cost_bps=20.0))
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
            make_source_report(source / "r48_9_r8_r1_event_time_strict_report.json")
            make_bars(90).to_csv(source / "r48_9_r8_r1_information_bars.csv", index=False)
            pd.DataFrame([
                {"symbol": "BTCUSDT", "expected_cost_ema_bps": 0.5},
                {"symbol": "ETHUSDT", "expected_cost_ema_bps": 0.7},
            ]).to_csv(source / "r48_9_r8_r1_adaptive_tca_review.csv", index=False)
            report = run_institutional_atr_geometry_on_information_bars(source, out, overwrite_output=True)
            self.assertEqual(report["network_used"], False)
            self.assertEqual(report["replay_validation_executed"], False)
            self.assertEqual(report["paper_trading_started"], False)
            self.assertEqual(report["live_trading"], False)
            self.assertTrue((out / "r48_9_r9_atr_information_bar_geometry_report.json").exists())
            self.assertTrue((out / "r48_9_r9_atr_information_bar_geometry_rows.csv").exists())

    def test_invalid_source_report_forces_remediation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            out = root / "out"
            source.mkdir()
            bad = {"r48_9_r8_r1_status": "BAD", "fixed_timeframe_klines_used": True}
            (source / "r48_9_r8_r1_event_time_strict_report.json").write_text(json.dumps(bad), encoding="utf-8")
            make_bars(90).to_csv(source / "r48_9_r8_r1_information_bars.csv", index=False)
            report = run_institutional_atr_geometry_on_information_bars(source, out, overwrite_output=True)
            self.assertIn("REMEDIATION_REQUIRED", report["r48_9_r9_decision"])
            self.assertFalse(report["r48_9_r9_passed"])


if __name__ == "__main__":
    unittest.main()
