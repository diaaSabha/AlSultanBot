
import unittest

from data.regime_evidence_audit_r59_0_r7b import _classify_regime, build_evidence

class RegimeEvidenceCalibrationR590R7BTests(unittest.TestCase):
    def test_current_market_sample_classifies_bull(self):
        sample = {
            "BTCUSDT": 1.907,
            "ETHUSDT": 4.569,
            "BNBUSDT": 3.353,
            "SOLUSDT": 4.593,
            "XRPUSDT": 4.22,
            "ADAUSDT": 2.098,
            "DOGEUSDT": 4.082,
            "LINKUSDT": 4.805,
        }
        regime, metrics = _classify_regime(sample)
        self.assertEqual(regime, "BULL")
        self.assertIn("BTC_24H_GT_1", metrics["reason_codes"])
        self.assertGreaterEqual(metrics["market_breadth_up_ratio"], 0.65)

    def test_known_regime_samples(self):
        self.assertEqual(_classify_regime({"BTCUSDT": 2.5, "ETHUSDT": 3.0, "BNBUSDT": 2.4, "SOLUSDT": 3.2, "XRPUSDT": 2.1})[0], "EXTREME_BULL")
        self.assertEqual(_classify_regime({"BTCUSDT": -2.0, "ETHUSDT": -2.5, "BNBUSDT": -1.0, "SOLUSDT": -1.7, "XRPUSDT": 0.0})[0], "BEAR")
        self.assertEqual(_classify_regime({"BTCUSDT": -3.5, "ETHUSDT": -4.0, "BNBUSDT": -2.5, "SOLUSDT": -3.0, "XRPUSDT": -5.0})[0], "EXTREME_BEAR")
        self.assertEqual(_classify_regime({"BTCUSDT": 0.2, "ETHUSDT": 5.5, "BNBUSDT": -5.1, "SOLUSDT": 4.9, "XRPUSDT": -4.8})[0], "HIGH_VOLATILITY")
        self.assertEqual(_classify_regime({"BTCUSDT": 0.2, "ETHUSDT": 0.7, "BNBUSDT": -0.5, "SOLUSDT": 0.8, "XRPUSDT": -0.4})[0], "SIDEWAYS")

    def test_contract_safety(self):
        out = build_evidence(allow_public_network=False)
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
