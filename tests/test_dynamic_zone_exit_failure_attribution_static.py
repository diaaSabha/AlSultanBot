import unittest

from tools.audit_dynamic_zone_exit_failure_attribution import run_audit
from research.dynamic_zone_exit_failure_attribution_constants import OUTPUT_FILES, OFFICIAL_PNL_COLUMN, OFFICIAL_R_COLUMN


class DynamicZoneExitFailureAttributionStaticTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_official_trade_level_columns_are_declared(self):
        self.assertEqual(OFFICIAL_PNL_COLUMN, "exit_rr_realized_pnl_points")
        self.assertEqual(OFFICIAL_R_COLUMN, "exit_rr_realized_pnl_r")

    def test_required_outputs_are_declared(self):
        required = {
            "trade_integrity",
            "symbol_attribution",
            "timeframe_attribution",
            "market_state_attribution",
            "strategy_attribution",
            "cell_attribution",
            "exit_reason_attribution",
            "tp_progress_attribution",
            "probability_band_attribution",
            "failure_candidates",
            "report",
        }
        self.assertTrue(required.issubset(set(OUTPUT_FILES)))

    def test_no_optimization_output_is_declared(self):
        names = "\n".join(OUTPUT_FILES.values()).lower()
        self.assertNotIn("optimization", names)
        self.assertNotIn("recalibrated_decisions", names)


if __name__ == "__main__":
    unittest.main()
