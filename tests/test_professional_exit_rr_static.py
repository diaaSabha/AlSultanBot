import unittest

from tools.audit_professional_exit_rr_engine import run_audit


class TrueDynamicZoneEntryObjectiveAlignmentHardRepairStaticTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_dynamic_zone_class_token_present(self):
        text = open("research/professional_exit_rr_engine.py", encoding="utf-8").read()
        self.assertIn("class DynamicZoneExit", text)
        self.assertIn("def update_zone", text)
        self.assertIn("VirtualOrderMemoryState", text)

    def test_mfe_mae_objective_alignment_tokens_present(self):
        text = open("research/professional_exit_rr_engine.py", encoding="utf-8").read()
        self.assertIn("scorer_dsl_price", text)
        self.assertIn("scorer_tp1_price", text)
        self.assertIn("objective_alignment_passed", text)
        self.assertIn("BYPASS_DYNAMIC_ZONE_GEOMETRY_GATE_AFTER_MFE_MAE_PASS", text)
        self.assertIn("PREVENT_SAME_CANDLE_FLOOR_LOOKAHEAD_EXIT", text)
        self.assertIn("same-candle floor lookahead", text)
        self.assertIn("locked_tp1_price", text)
        self.assertIn("OBJECTIVE_ALIGNMENT_HARD_REPAIR_ENABLED", text)
        self.assertIn("COUNTER_SCOPE_INCONSISTENCY", text)

    def test_diagnostics_outputs_present(self):
        text = open("research/professional_exit_rr_constants.py", encoding="utf-8").read()
        self.assertIn("OBJECTIVE_ALIGNMENT_FILENAME", text)
        self.assertIn("LOWER_BOUND_DIAGNOSTICS_FILENAME", text)
        self.assertIn("GATE_REJECTION_DIAGNOSTICS_FILENAME", text)
        self.assertIn("ALIGNMENT_VARIANT_DIAGNOSTICS_FILENAME", text)

    def test_required_formulas_present(self):
        text = open("research/professional_exit_rr_engine.py", encoding="utf-8").read()
        self.assertIn("sigma * atr * BASE_VOLATILITY_MULTIPLIER * alpha_time * ai_factor", text)
        self.assertIn("_nearest_hvn", text)
        self.assertIn("DYNAMIC_LOWER_ZONE_HARD_EXIT", text)
        self.assertIn("UPPER_ZONE_EXHAUSTION_MARKET_EXIT", text)
        self.assertIn("vacuum_active", text)

    def test_no_execution_routes(self):
        text = open("research/professional_exit_rr_engine.py", encoding="utf-8").read()
        self.assertNotIn("send_order(", text)
        self.assertNotIn("create_" "order(", text)
        self.assertNotIn("place_order(", text)


if __name__ == "__main__":
    unittest.main()
