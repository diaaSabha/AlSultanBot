
import unittest

from data.bull_entry_timing_r59_0_r9 import evaluate_bull_timing

class BullEntryTimingActivationGuardR590R9BTests(unittest.TestCase):
    def test_sideways_disables_bull_timing(self):
        out = evaluate_bull_timing("SIDEWAYS", {}, 11, 25)
        self.assertFalse(out["bull_entry_timing_active"])
        self.assertEqual(out["allowed_symbol_count"], 0)
        for item in out["symbol_timing"].values():
            self.assertFalse(item["entry_allowed"])
            self.assertEqual(item["decision"], "BLOCKED")
            self.assertEqual(item["reason"], "BULL_ENTRY_TIMING_DISABLED_NOT_BULL_REGIME")

    def test_bear_highvol_unknown_disable_bull_timing(self):
        for regime in ["BEAR", "EXTREME_BEAR", "HIGH_VOLATILITY", "UNKNOWN"]:
            with self.subTest(regime=regime):
                out = evaluate_bull_timing(regime, {}, 11, 25)
                self.assertFalse(out["bull_entry_timing_active"])
                self.assertEqual(out["allowed_symbol_count"], 0)

    def test_bull_pullback_allows_entries(self):
        payloads = {
            "BTCUSDT": {"lastPrice": "97", "highPrice": "100", "lowPrice": "90", "priceChangePercent": "1.5"},
            "BNBUSDT": {"lastPrice": "97", "highPrice": "100", "lowPrice": "90", "priceChangePercent": "1.2"},
            "SOLUSDT": {"lastPrice": "97", "highPrice": "100", "lowPrice": "90", "priceChangePercent": "1.1"},
        }
        out = evaluate_bull_timing("BULL", payloads, 11, 25)
        self.assertTrue(out["bull_entry_timing_active"])
        self.assertEqual(out["allowed_symbol_count"], 3)
        for item in out["symbol_timing"].values():
            self.assertTrue(item["entry_allowed"])
            self.assertEqual(item["reason"], "BULL_PULLBACK_ENTRY_ALLOWED")

    def test_bull_no_pullback_waits(self):
        payloads = {
            "BTCUSDT": {"lastPrice": "99.9", "highPrice": "100", "lowPrice": "90", "priceChangePercent": "1.5"},
            "BNBUSDT": {"lastPrice": "99.9", "highPrice": "100", "lowPrice": "90", "priceChangePercent": "1.2"},
            "SOLUSDT": {"lastPrice": "99.9", "highPrice": "100", "lowPrice": "90", "priceChangePercent": "1.1"},
        }
        out = evaluate_bull_timing("BULL", payloads, 11, 25)
        self.assertTrue(out["bull_entry_timing_active"])
        self.assertEqual(out["allowed_symbol_count"], 0)
        for item in out["symbol_timing"].values():
            self.assertFalse(item["entry_allowed"])
            self.assertIn(item["reason"], {"BULL_ENTRY_WAITING_FOR_PULLBACK", "BULL_ENTRY_24H_MOVE_OVEREXTENDED"})

    def test_safety_flags(self):
        out = evaluate_bull_timing("SIDEWAYS", {}, 11, 25)
        self.assertTrue(out["dashboard_compatible"])
        self.assertFalse(out["dashboard_rebuild_required"])
        self.assertFalse(out["runner_logic_changed"])
        self.assertFalse(out["router_logic_changed"])
        self.assertFalse(out["private_endpoint_used"])
        self.assertFalse(out["signed_request_used"])
        self.assertFalse(out["order_endpoint_used"])
        self.assertFalse(out["real_order_submitted"])
        self.assertFalse(out["live_trading"])

if __name__ == "__main__":
    unittest.main()
