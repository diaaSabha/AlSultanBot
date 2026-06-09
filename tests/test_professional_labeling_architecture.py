import unittest

from research.professional_labeling_architecture import (
    BarrierTouchPolicy,
    CrossSectionalRankingPolicy,
    ExpectancyEvaluationPolicy,
    HurdleRatePolicy,
    ProfessionalLabelingArchitecture,
    TripleBarrierPolicy,
    build_architecture_report,
)
from tools.audit_professional_labeling_architecture import run_audit


class TestProfessionalLabelingArchitecture(unittest.TestCase):
    def test_architecture_report_passes(self):
        report = build_architecture_report()
        self.assertEqual(report["architecture_status"], "PASS")
        self.assertEqual(report["issue_count"], 0)
        self.assertFalse(report["runtime_enabled"])
        self.assertFalse(report["live_trading_enabled"])

    def test_triple_barrier_rejects_lookahead_entry_bar(self):
        policy = TripleBarrierPolicy(start_barrier_check_after_entry_bar=False)
        self.assertIn("ENTRY_BAR_INTRABAR_LOOKAHEAD_RISK", policy.validate())

    def test_triple_barrier_requires_atr_take_profit_above_stop(self):
        policy = TripleBarrierPolicy(upper_atr_multiplier=1.0, lower_atr_multiplier=1.5)
        self.assertIn("TAKE_PROFIT_ATR_MUST_EXCEED_STOP_ATR", policy.validate())

    def test_hurdle_rate_is_conservative(self):
        policy = HurdleRatePolicy(round_trip_cost_bps=20.0, minimum_extra_edge_bps=5.0)
        self.assertEqual(policy.required_net_bps(), 25.0)
        self.assertEqual(policy.validate(), [])

    def test_zero_trade_variants_must_be_disqualified(self):
        policy = ExpectancyEvaluationPolicy(disqualify_zero_trade_variants=False)
        self.assertIn("ZERO_TRADE_VARIANTS_MUST_BE_DISQUALIFIED", policy.validate())

    def test_cross_sectional_requires_timestamp_alignment(self):
        policy = CrossSectionalRankingPolicy(align_on_close_time=False)
        self.assertIn("TIMESTAMP_ALIGNMENT_REQUIRED", policy.validate())

    def test_architecture_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS")
        self.assertEqual(report["fail_count"], 0)


if __name__ == "__main__":
    unittest.main()
