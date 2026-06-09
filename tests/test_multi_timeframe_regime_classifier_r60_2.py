
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data.institutional_regime_classifier_r60_2 import (
    classify_regime_from_snapshot,
    governance_locks,
    run_regime_classifier,
)

def make_snapshot(btc, breadth_vals, btc_returns=(0.1, 0.2, 1.0, 2.0), book=0.7, taker=0.7, natr=1.1):
    symbols = ["BNBUSDT", "ETHUSDT", "SOLUSDT"]
    snap = {
        "r60_1_passed": True,
        "market_data_engine_status": "MARKET_DATA_ENGINE_V2_PUBLIC_SNAPSHOT_COMPLETED",
        "symbol_snapshots": {
            "BTCUSDT": {
                "feature_summary": {
                    "price_change_percent_24h": btc,
                    "return_1m_window_percent": btc_returns[0],
                    "return_5m_window_percent": btc_returns[1],
                    "return_15m_window_percent": btc_returns[2],
                    "return_1h_window_percent": btc_returns[3],
                    "natr_1m_percent": 0.1,
                    "natr_5m_percent": 0.2,
                    "natr_1h_percent": natr,
                    "book_imbalance": book,
                    "taker_buy_ratio": taker,
                    "spread_bps": 0.1,
                    "valid_timeframe_count": 6,
                }
            }
        },
    }
    for s, val in zip(symbols, breadth_vals):
        snap["symbol_snapshots"][s] = {"feature_summary": {"price_change_percent_24h": val, "valid_timeframe_count": 6}}
    return snap

class MultiTimeframeRegimeClassifierR602Tests(unittest.TestCase):
    def test_bull_classification(self):
        out = classify_regime_from_snapshot(make_snapshot(2.0, [1.4, 2.1, 1.7]))
        self.assertIn(out["resolved_regime"], {"BULL", "EXTREME_BULL"})
        self.assertGreater(out["scores"]["bull_score"], out["scores"]["bear_score"])
        self.assertTrue(out["market_metrics"]["mtf_bull_alignment"])

    def test_bear_classification(self):
        out = classify_regime_from_snapshot(make_snapshot(-3.0, [-1.4, -2.1, -1.7], btc_returns=(-0.1, -0.2, -1.0, -2.0), book=0.3, taker=0.3))
        self.assertIn(out["resolved_regime"], {"BEAR", "EXTREME_BEAR"})
        self.assertGreater(out["scores"]["bear_score"], out["scores"]["bull_score"])
        self.assertTrue(out["market_metrics"]["mtf_bear_alignment"])

    def test_sideways_default(self):
        out = classify_regime_from_snapshot(make_snapshot(0.2, [0.1, -0.1, 0.0], btc_returns=(0.1, -0.1, 0.2, -0.2), book=0.5, taker=0.5, natr=0.5))
        self.assertEqual(out["resolved_regime"], "SIDEWAYS")
        self.assertIn("NO_FULL_MTF_DIRECTION_ALIGNMENT", out["score_reason_codes"]["sideways"])

    def test_high_volatility(self):
        out = classify_regime_from_snapshot(make_snapshot(0.2, [4.5, -4.2, 3.8], btc_returns=(0.1, -0.1, 0.2, -0.2), book=0.5, taker=0.5, natr=2.5))
        self.assertEqual(out["resolved_regime"], "HIGH_VOLATILITY")

    def test_missing_snapshot_blocks(self):
        out = classify_regime_from_snapshot({})
        self.assertEqual(out["resolved_regime"], "SIDEWAYS")
        self.assertFalse(out["source_snapshot_valid"])
        self.assertIn("SOURCE_R60_1_SNAPSHOT_MISSING", out["reason_codes"])

    def test_locks_closed(self):
        locks = governance_locks()
        for key in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "network_used"]:
            self.assertFalse(locks[key], key)

    def test_run_writes_outputs_with_mocked_paths(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            snap = make_snapshot(2.0, [1.5, 1.2, 1.1])
            with mock.patch("data.institutional_regime_classifier_r60_2.R60_1_SNAPSHOT_PATH", tmp / "r60_1_market_snapshot_latest.json"), \
                 mock.patch("data.institutional_regime_classifier_r60_2.REGIME_SNAPSHOT_PATH", tmp / "r60_2_regime_snapshot_latest.json"), \
                 mock.patch("data.institutional_regime_classifier_r60_2.REGIME_HISTORY_CSV_PATH", tmp / "r60_2_regime_history.csv"), \
                 mock.patch("data.institutional_regime_classifier_r60_2.SYMBOL_REGIME_CSV_PATH", tmp / "r60_2_symbol_regime_metrics_latest.csv"), \
                 mock.patch("data.institutional_regime_classifier_r60_2.SOURCE_OF_TRUTH_PATH", tmp / "r60_2_source_of_truth.json"), \
                 mock.patch("data.institutional_regime_classifier_r60_2._read_json", side_effect=lambda p: snap if "r60_1" in str(p) else {}):
                out = run_regime_classifier(overwrite=True, progress=False)
                self.assertTrue(out["r60_2_passed"])
                self.assertTrue((tmp / "r60_2_regime_snapshot_latest.json").exists())
                self.assertTrue((tmp / "r60_2_regime_history.csv").exists())
                self.assertTrue((tmp / "r60_2_symbol_regime_metrics_latest.csv").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
