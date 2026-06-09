
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data.institutional_signal_generator_r60_3 import (
    build_signal_scores,
    governance_locks,
    rsi_from_returns,
    score_edge,
    signal_tier,
    run_signal_generator,
)

def sample_market():
    return {
        "r60_1_passed": True,
        "symbol_snapshots": {
            "BTCUSDT": {"feature_summary": {"return_1m_window_percent": 0.4, "return_5m_window_percent": 0.2, "return_15m_window_percent": 3.0, "return_1h_window_percent": 3.2, "natr_5m_percent": 0.2, "natr_1h_percent": 1.1, "book_imbalance": 0.8, "taker_buy_ratio": 0.8, "spread_bps": 0.1}},
            "BNBUSDT": {"feature_summary": {"return_1m_window_percent": 0.1, "return_5m_window_percent": -1.0, "return_15m_window_percent": 1.2, "return_1h_window_percent": 2.6, "natr_5m_percent": 0.2, "natr_1h_percent": 1.0, "book_imbalance": 0.5, "taker_buy_ratio": 0.04, "spread_bps": 0.2}},
            "ETHUSDT": {"feature_summary": {"return_1m_window_percent": 0.6, "return_5m_window_percent": -0.5, "return_15m_window_percent": 3.8, "return_1h_window_percent": 5.8, "natr_5m_percent": 0.25, "natr_1h_percent": 1.4, "book_imbalance": 0.62, "taker_buy_ratio": 0.59, "spread_bps": 0.1}},
            "SOLUSDT": {"feature_summary": {"return_1m_window_percent": 0.5, "return_5m_window_percent": -0.6, "return_15m_window_percent": 3.2, "return_1h_window_percent": 4.4, "natr_5m_percent": 0.3, "natr_1h_percent": 1.6, "book_imbalance": 0.5, "taker_buy_ratio": 0.62, "spread_bps": 1.5}},
        },
    }

def sample_regime(regime="EXTREME_BULL"):
    return {
        "r60_2_passed": True,
        "resolved_regime": regime,
        "regime_confidence": 1.0,
        "symbol_metrics": {
            "BTCUSDT": {"relative_strength_vs_btc_24h": 1.0},
            "BNBUSDT": {"relative_strength_vs_btc_24h": 0.75},
            "ETHUSDT": {"relative_strength_vs_btc_24h": 2.4},
            "SOLUSDT": {"relative_strength_vs_btc_24h": 1.1},
        }
    }

class SignalGeneratorV2R603Tests(unittest.TestCase):
    def test_signal_tier(self):
        self.assertEqual(signal_tier(8), "STRONG")
        self.assertEqual(signal_tier(5), "MODERATE")
        self.assertEqual(signal_tier(3), "WEAK")

    def test_btc_trend_long_scores(self):
        out = score_edge({"edge_id":"Edge #1","edge_name":"x","edge_type":"TREND_BULL_LONG","symbol":"BTCUSDT","direction":"LONG"}, sample_market(), sample_regime())
        self.assertGreaterEqual(out["signal_score"], 7)
        self.assertEqual(out["signal_tier"], "STRONG")
        self.assertFalse(out["paper_position_created"])
        self.assertFalse(out["real_order_submitted"])

    def test_eth_short_blocked_in_bull(self):
        out = score_edge({"edge_id":"Edge #2","edge_name":"x","edge_type":"FUNDING_SHORT","symbol":"ETHUSDT","direction":"SHORT"}, sample_market(), sample_regime())
        self.assertIn("FUNDING_SHORT_BLOCKED_IN_BULL_REGIME", out["signal_blocker_codes"])

    def test_sol_pullback_structure(self):
        out = score_edge({"edge_id":"Edge #3","edge_name":"x","edge_type":"VOLATILITY_PULLBACK","symbol":"SOLUSDT","direction":"LONG"}, sample_market(), sample_regime())
        self.assertIn("PULLBACK_RECOVERY_STRUCTURE_PRESENT", out["signal_reason_codes"])
        self.assertGreaterEqual(out["signal_score"], 5)

    def test_missing_sources_blocks(self):
        with mock.patch("data.institutional_signal_generator_r60_3._read_json", return_value={}):
            payload = build_signal_scores()
        self.assertFalse(payload["r60_3_passed"])
        self.assertIn("SOURCE_R60_1_MARKET_SNAPSHOT_MISSING", payload["blocker_summary"])
        self.assertIn("SOURCE_R60_2_REGIME_SNAPSHOT_MISSING", payload["blocker_summary"])

    def test_locks_closed(self):
        locks = governance_locks()
        for key in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "network_used"]:
            self.assertFalse(locks[key], key)

    def test_run_writes_outputs_with_mocked_paths(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            with mock.patch("data.institutional_signal_generator_r60_3.MARKET_SNAPSHOT_PATH", tmp / "r60_1.json"), \
                 mock.patch("data.institutional_signal_generator_r60_3.REGIME_SNAPSHOT_PATH", tmp / "r60_2.json"), \
                 mock.patch("data.institutional_signal_generator_r60_3.SIGNAL_SCORES_JSON_PATH", tmp / "r60_3_signal_scores_latest.json"), \
                 mock.patch("data.institutional_signal_generator_r60_3.SIGNAL_SCORES_CSV_PATH", tmp / "r60_3_signal_scores_latest.csv"), \
                 mock.patch("data.institutional_signal_generator_r60_3.SIGNAL_HISTORY_CSV_PATH", tmp / "r60_3_signal_score_history.csv"), \
                 mock.patch("data.institutional_signal_generator_r60_3.SOURCE_OF_TRUTH_PATH", tmp / "r60_3_source_of_truth.json"), \
                 mock.patch("data.institutional_signal_generator_r60_3._read_json", side_effect=lambda p: sample_market() if "r60_1" in str(p) else sample_regime()):
                out = run_signal_generator(overwrite=True, progress=False)
                self.assertTrue(out["r60_3_passed"])
                self.assertTrue((tmp / "r60_3_signal_scores_latest.json").exists())
                self.assertTrue((tmp / "r60_3_signal_scores_latest.csv").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
