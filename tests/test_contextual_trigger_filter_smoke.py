import unittest

from research.contextual_trigger_filter_smoke import Candle, _evaluate_context


class TestContextualTriggerFilterSmoke(unittest.TestCase):
    def policy(self):
        return {
            "recent_volume_window": 3,
            "range_window": 5,
            "compression_window": 5,
            "wick_min_ratio": 0.45,
            "sweep_close_recovery_ratio": 0.35,
            "breakout_min_volume_ratio": 1.25,
            "compression_max_range_percent": 1.8,
            "compression_max_atr_ratio": 1.50,
            "cross_sectional_z_threshold": 1.50,
            "range_max_directional_efficiency": 0.42,
            "range_max_width_percent": 4.5,
            "range_min_width_percent": 0.35,
            "range_edge_zone": 0.22,
        }

    def make_candles(self):
        return [
            Candle("SOLUSDT", "15m", i, str(i), 100.0, 101.0, 99.0, 100.0, 100.0)
            for i in range(10)
        ]

    def test_wick_liquidity_sweep_accepts_long_recovery(self):
        candles = self.make_candles()
        candles.append(Candle("SOLUSDT", "15m", 10, "10", 100.0, 100.4, 97.0, 99.9, 200.0))
        row = {"direction": "LONG", "z_score": "0", "label": "1", "net_return_bps": "35"}
        result = _evaluate_context(row, candles, 10, self.policy())
        self.assertTrue(result["context_accepted"])
        self.assertIn("WICK_LIQUIDITY_SWEEP", result["context_tags"])

    def test_breakout_volume_confirmation_accepts(self):
        candles = self.make_candles()
        candles.append(Candle("SOLUSDT", "15m", 10, "10", 100.0, 103.0, 99.5, 102.5, 200.0))
        row = {"direction": "LONG", "z_score": "0", "label": "1", "net_return_bps": "35"}
        result = _evaluate_context(row, candles, 10, self.policy())
        self.assertTrue(result["context_accepted"])
        self.assertIn("BREAKOUT_VOLUME_CONFIRMATION", result["context_tags"])

    def test_cross_sectional_top_gainer_accepts(self):
        candles = self.make_candles()
        candles.append(Candle("SOLUSDT", "15m", 10, "10", 100.0, 100.5, 99.5, 100.2, 100.0))
        row = {"direction": "LONG", "z_score": "2.1", "label": "1", "net_return_bps": "35"}
        result = _evaluate_context(row, candles, 10, self.policy())
        self.assertTrue(result["context_accepted"])
        self.assertIn("CROSS_SECTIONAL_TOP_GAINER", result["context_tags"])

    def test_blind_event_is_rejected(self):
        candles = self.make_candles()
        candles.append(Candle("SOLUSDT", "15m", 10, "10", 100.0, 100.3, 99.7, 100.05, 90.0))
        row = {"direction": "LONG", "z_score": "0.1", "label": "-1", "net_return_bps": "-40"}
        result = _evaluate_context(row, candles, 10, self.policy())
        self.assertFalse(result["context_accepted"])
        self.assertIn("NO_CROSS_SECTIONAL_STRENGTH", result["context_rejection_reasons"])


if __name__ == "__main__":
    unittest.main()
