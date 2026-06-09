import unittest
from pathlib import Path

from tools.audit_expanded_robustness_loso_validation import run_audit

ROOT = Path(__file__).resolve().parents[1]

class ExpandedRobustnessLosoStaticTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_engine_tokens(self):
        text = (ROOT / "research" / "expanded_robustness_loso_engine.py").read_text(encoding="utf-8")
        self.assertIn("_loso", text)
        self.assertIn("pnl_without_leading_symbol_points", text)
        self.assertIn("WITHOUT_LEADING_SYMBOL_PNL_NOT_POSITIVE", text)

    def test_no_live_execution_tokens(self):
        text = (ROOT / "research" / "expanded_robustness_loso_engine.py").read_text(encoding="utf-8")
        self.assertNotIn("send_order", text)
        self.assertNotIn("create_order", text)
        self.assertIn("virtual_trader_only", text)

    def test_constants(self):
        text = (ROOT / "research" / "expanded_robustness_loso_constants.py").read_text(encoding="utf-8")
        self.assertIn("MAX_SINGLE_SYMBOL_CONCENTRATION_PERCENT", text)
        self.assertIn("MIN_LOSO_REMAINING_PNL_RATIO", text)

if __name__ == "__main__":
    unittest.main()
