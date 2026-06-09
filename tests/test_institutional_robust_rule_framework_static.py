import unittest
from tools.audit_institutional_robust_rule_framework import run_audit

class InstitutionalRobustRuleFrameworkStaticTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit(".")
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_scope_tokens_present(self):
        text = open("research/institutional_robust_rule_engine.py", encoding="utf-8").read()
        self.assertIn("Zero-Based Parameter Assessment", text)
        self.assertIn("_walk_forward", text)
        self.assertIn("_monte_carlo", text)
        self.assertIn("institutional_composite_score", text)

    def test_no_real_trading_flags(self):
        text = open("research/institutional_robust_rule_constants.py", encoding="utf-8").read()
        self.assertIn("REAL_MONEY_EXECUTION_ENABLED = False", text)
        self.assertIn("LIVE_TRADING_ENABLED = False", text)
        self.assertIn("ORDER_ENDPOINT_USED = False", text)

    def test_distribution_not_static_rules(self):
        text = open("research/institutional_robust_rule_engine.py", encoding="utf-8").read()
        self.assertIn("_rolling_percentile_threshold", text)
        self.assertIn("PERCENTILE_CANDIDATES", text)
        self.assertIn("CHOPPY_KILL_REGIMES", text)

if __name__ == "__main__":
    unittest.main()
