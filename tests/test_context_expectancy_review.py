import unittest

from research.context_expectancy_review import _accepted_vs_rejected, _context_family_rows, _decision_map, _quality_metrics


class TestContextExpectancyReview(unittest.TestCase):
    def rows(self):
        return [
            {"context_accepted": "True", "context_tags": "BREAKOUT_VOLUME_CONFIRMATION", "label": "1", "net_pnl_usd": "2.0", "net_return_bps": "40", "exit_reason": "TP_HIT", "symbol": "SOLUSDT", "timeframe": "15m"},
            {"context_accepted": "True", "context_tags": "BREAKOUT_VOLUME_CONFIRMATION", "label": "1", "net_pnl_usd": "1.0", "net_return_bps": "30", "exit_reason": "TP_HIT", "symbol": "SOLUSDT", "timeframe": "15m"},
            {"context_accepted": "True", "context_tags": "WICK_LIQUIDITY_SWEEP", "label": "-1", "net_pnl_usd": "-1.0", "net_return_bps": "-20", "exit_reason": "SL_HIT", "symbol": "ETHUSDT", "timeframe": "1h"},
            {"context_accepted": "False", "context_tags": "", "label": "-1", "net_pnl_usd": "-2.0", "net_return_bps": "-40", "exit_reason": "SL_HIT", "symbol": "BTCUSDT", "timeframe": "1h"},
        ]

    def test_quality_metrics_compute_expectancy(self):
        metrics = _quality_metrics(self.rows()[:3])
        self.assertEqual(metrics["event_count"], 3)
        self.assertGreater(metrics["expectancy_usd"], 0)
        self.assertEqual(metrics["tp_hit_count"], 2)
        self.assertEqual(metrics["sl_hit_count"], 1)

    def test_accepted_vs_rejected_has_two_buckets(self):
        result = _accepted_vs_rejected(self.rows())
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["quality_bucket"], "ACCEPTED_CONTEXT")
        self.assertEqual(result[1]["quality_bucket"], "REJECTED_CONTEXT")

    def test_context_family_rows_expand_multitag(self):
        rows = self.rows() + [{"context_accepted": "True", "context_tags": "BREAKOUT_VOLUME_CONFIRMATION,CROSS_SECTIONAL_TOP_GAINER", "label": "1", "net_pnl_usd": "1.5", "net_return_bps": "35", "exit_reason": "TP_HIT", "symbol": "SOLUSDT", "timeframe": "15m"}]
        result = _context_family_rows(rows, minimum_family_events=1)
        tags = {row["context_family"] for row in result}
        self.assertIn("BREAKOUT_VOLUME_CONFIRMATION", tags)
        self.assertIn("CROSS_SECTIONAL_TOP_GAINER", tags)

    def test_decision_map_keeps_positive_expectancy_family(self):
        family_rows = _context_family_rows(self.rows(), minimum_family_events=1)
        decisions = _decision_map(family_rows, minimum_family_events=1)
        self.assertTrue(any(row["decision"] == "KEEP_FOR_NEXT_FILTER_REVIEW" for row in decisions))


if __name__ == "__main__":
    unittest.main()
