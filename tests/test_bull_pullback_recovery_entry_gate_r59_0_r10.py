
import unittest

from data.bull_entry_timing_r59_0_r9 import evaluate_bull_entry_quality

def payload(last="97", high="100", low="90", change="2.0", quote="100000000"):
    return {"lastPrice": last, "highPrice": high, "lowPrice": low, "priceChangePercent": change, "quoteVolume": quote, "count": "10000"}

class BullPullbackRecoveryEntryGateR590R10Tests(unittest.TestCase):
    def test_sideways_disables_gate(self):
        out = evaluate_bull_entry_quality("SIDEWAYS", {}, {}, btc_24h_change_percent=2.0)
        self.assertFalse(out["bull_entry_timing_active"])
        self.assertEqual(out["allowed_symbol_count"], 0)
        for item in out["symbol_timing"].values():
            self.assertEqual(item["reason"], "BULL_ENTRY_TIMING_DISABLED_NOT_BULL_REGIME")

    def test_snapshot_pending_blocks_first_sample(self):
        payloads = {s: payload() for s in ["BTCUSDT", "BNBUSDT", "SOLUSDT"]}
        out = evaluate_bull_entry_quality("BULL", payloads, {}, btc_24h_change_percent=2.0)
        self.assertEqual(out["allowed_symbol_count"], 0)
        for item in out["symbol_timing"].values():
            self.assertEqual(item["reason"], "BULL_RECOVERY_SNAPSHOT_PENDING")

    def test_recovery_confirmed_allows_healthy_entries(self):
        payloads = {
            "BTCUSDT": payload(change="2.0"),
            "BNBUSDT": payload(change="1.5"),
            "SOLUSDT": payload(change="1.6"),
        }
        previous = {"symbol_timing": {s: {"last_price": 96.0} for s in payloads}}
        out = evaluate_bull_entry_quality("EXTREME_BULL", payloads, previous, btc_24h_change_percent=2.0)
        self.assertEqual(out["allowed_symbol_count"], 3)
        for item in out["symbol_timing"].values():
            self.assertTrue(item["entry_allowed"])
            self.assertEqual(item["reason"], "BULL_PULLBACK_RECOVERY_CONFIRMED")

    def test_still_falling_blocks(self):
        payloads = {s: payload() for s in ["BTCUSDT", "BNBUSDT", "SOLUSDT"]}
        previous = {"symbol_timing": {s: {"last_price": 98.0} for s in payloads}}
        out = evaluate_bull_entry_quality("BULL", payloads, previous, btc_24h_change_percent=2.0)
        self.assertEqual(out["allowed_symbol_count"], 0)
        for item in out["symbol_timing"].values():
            self.assertEqual(item["reason"], "BULL_PULLBACK_STILL_FALLING_WAIT")

    def test_relative_strength_blocks_weak_alt(self):
        payloads = {
            "BTCUSDT": payload(change="2.0"),
            "BNBUSDT": payload(change="0.5"),
            "SOLUSDT": payload(change="0.4"),
        }
        previous = {"symbol_timing": {s: {"last_price": 96.0} for s in payloads}}
        out = evaluate_bull_entry_quality("BULL", payloads, previous, btc_24h_change_percent=2.0)
        self.assertTrue(out["symbol_timing"]["BTCUSDT"]["entry_allowed"])
        self.assertEqual(out["symbol_timing"]["BNBUSDT"]["reason"], "BULL_RELATIVE_STRENGTH_TOO_WEAK")
        self.assertEqual(out["symbol_timing"]["SOLUSDT"]["reason"], "BULL_RELATIVE_STRENGTH_TOO_WEAK")

    def test_liquidity_blocks(self):
        payloads = {s: payload(quote="1000") for s in ["BTCUSDT", "BNBUSDT", "SOLUSDT"]}
        previous = {"symbol_timing": {s: {"last_price": 96.0} for s in payloads}}
        out = evaluate_bull_entry_quality("BULL", payloads, previous, btc_24h_change_percent=2.0)
        self.assertEqual(out["allowed_symbol_count"], 0)
        for item in out["symbol_timing"].values():
            self.assertEqual(item["reason"], "BULL_LIQUIDITY_TOO_LOW")

    def test_safety_flags(self):
        out = evaluate_bull_entry_quality("SIDEWAYS", {}, {}, btc_24h_change_percent=2.0)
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
