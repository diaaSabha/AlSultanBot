import unittest

from tools.audit_dynamic_zone_opportunity_scorer import run_audit
from research.dynamic_zone_opportunity_scorer_engine import OpportunityScorer


class DynamicZoneOpportunityScorerStaticTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_long_efficiency_math(self):
        scorer = OpportunityScorer(eps=0.05)
        mfe_ratio, mae_ratio, e_score = scorer.calculate_historical_efficiency(
            entry=100.0, max_high=112.0, min_low=98.0, tp1=110.0, dsl=95.0, is_long=True
        )
        self.assertAlmostEqual(mfe_ratio, 1.2)
        self.assertAlmostEqual(mae_ratio, 0.4)
        self.assertAlmostEqual(e_score, 1.2 / 0.45)

    def test_short_efficiency_math(self):
        scorer = OpportunityScorer(eps=0.05)
        mfe_ratio, mae_ratio, e_score = scorer.calculate_historical_efficiency(
            entry=100.0, max_high=103.0, min_low=90.0, tp1=92.0, dsl=105.0, is_long=False
        )
        self.assertAlmostEqual(mfe_ratio, 10.0 / 8.0)
        self.assertAlmostEqual(mae_ratio, 3.0 / 5.0)
        self.assertGreater(e_score, 0.0)

    def test_score_bounds(self):
        class FakeDB:
            def get_avg_mfe(self, state, row=None): return 1.4
            def get_avg_mae(self, state, row=None): return 0.4
        score = OpportunityScorer().predict_opportunity_score(0.8, "QUIET_RANGE", FakeDB(), volatility_penalty=0.1)
        self.assertGreaterEqual(score, 0.0)
        self.assertLessEqual(score, 100.0)


if __name__ == "__main__":
    unittest.main()
