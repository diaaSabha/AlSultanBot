import unittest
from pathlib import Path

from tools.audit_exit_concentration_hard_exit_recalibration import run_audit

ROOT = Path(__file__).resolve().parents[1]


class ExitConcentrationHardExitRecalibrationStaticTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_engine_contains_no_real_order_routes(self):
        text = (ROOT / "research/exit_concentration_hard_exit_recalibration_engine.py").read_text(encoding="utf-8")
        self.assertNotIn("send_order", text)
        self.assertNotIn("create_order", text)
        self.assertIn("virtual_trader_only", text)

    def test_recalibration_outputs_declared(self):
        text = (ROOT / "research/exit_concentration_hard_exit_recalibration_engine.py").read_text(encoding="utf-8")
        self.assertIn("exit_concentration_recalibrated_decisions.csv", text)
        self.assertIn("exit_symbol_concentration_report.csv", text)
        self.assertIn("exit_concentration_hard_exit_recalibration_report.json", text)

    def test_hard_exit_and_concentration_rules_present(self):
        text = (ROOT / "research/exit_concentration_hard_exit_recalibration_engine.py").read_text(encoding="utf-8")
        self.assertIn("TARGET_HARD_EXIT_SHARE_PERCENT", text)
        self.assertIn("TARGET_SINGLE_SYMBOL_PNL_CONCENTRATION_PERCENT", text)
        self.assertIn("HARD_EXIT_CONVERTED_TO_STAGED_EXIT", text)


if __name__ == "__main__":
    unittest.main()
