import unittest

from tools.audit_institutional_robust_rule_revalidation import audit


class InstitutionalRobustRuleRevalidationStaticTests(unittest.TestCase):
    def test_audit_passes(self):
        report = audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_scope_is_no_real_money_execution(self):
        with open("research/institutional_robust_rule_revalidation_constants.py", "r", encoding="utf-8") as f:
            text = f.read()
        self.assertIn("NO_REAL_MONEY_EXECUTION", text)
        self.assertIn("VIRTUAL_TRADER_ONLY", text)

    def test_uses_institutional_composite_score(self):
        with open("research/institutional_robust_rule_revalidation_engine.py", "r", encoding="utf-8") as f:
            text = f.read()
        self.assertIn("institutional_composite_score", text)
        self.assertIn("rolling_percentile_thresholds_used", text)

    def test_has_walk_forward_and_monte_carlo(self):
        with open("research/institutional_robust_rule_revalidation_engine.py", "r", encoding="utf-8") as f:
            text = f.read()
        self.assertIn("_walk_forward_candidate", text)
        self.assertIn("_monte_carlo", text)


if __name__ == "__main__":
    unittest.main()
