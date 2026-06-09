import unittest

from tools.audit_institutional_composite_score_engine import run_audit
from research.institutional_composite_score_engine import CompositeScoreEngine


class InstitutionalCompositeScoreEngineStaticTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_weights_sum_to_one(self):
        engine = CompositeScoreEngine(lookback_window=5)
        for state in ["VOLATILE_BREAKOUT", "QUIET_TREND", "MEAN_REVERTING", "UNKNOWN"]:
            weights = engine.get_dynamic_weights(state)
            self.assertAlmostEqual(sum(weights.values()), 1.0, places=6)

    def test_kill_switch_weights_zero(self):
        engine = CompositeScoreEngine(lookback_window=5)
        weights = engine.get_dynamic_weights("CHOPPY_RANDOM_WALK")
        self.assertEqual(sum(weights.values()), 0.0)

    def test_sigmoid_score_bounds(self):
        engine = CompositeScoreEngine(lookback_window=3)
        score, z, weights, raw = engine.generate_score(
            10.0, 5.0, 2.0, 1.0,
            {"momentum": [1, 2, 3], "volume_liquidity": [1, 2, 3], "volatility": [1, 2, 3], "inertia": [1, 2, 3]},
            "QUIET_TREND",
        )
        self.assertGreaterEqual(score, 0.0)
        self.assertLessEqual(score, 100.0)
        self.assertIn("momentum", z)
        self.assertIn("momentum", weights)


if __name__ == "__main__":
    unittest.main()
