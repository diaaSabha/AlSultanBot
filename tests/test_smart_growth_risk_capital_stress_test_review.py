from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from research.smart_growth_risk_capital_stress_test_review import run_default_risk_capital_stress_test_review
from tools.audit_step_r11_1_risk_capital_stress_test import run_audit


class RiskCapitalStressTestReviewTests(unittest.TestCase):
    def _write_source(self, src: Path, *, ready: bool = True, risk_final_authority: bool = True) -> None:
        src.mkdir(parents=True, exist_ok=True)
        report = {
            "risk_capital_layer_ready_for_stress_test": ready,
            "risk_final_authority": risk_final_authority,
            "average_final_capital_allocation_fraction": 0.015,
            "average_capped_fractional_kelly": 0.012,
            "average_portfolio_heat_after_trade": 0.065,
            "current_equity_ratio": 1.0,
        }
        (src / "smart_growth_dynamic_risk_capital_layer_report.json").write_text(json.dumps(report), encoding="utf-8")

    def test_audit_passes(self) -> None:
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)
        self.assertFalse(report["paper_execution_enabled"])
        self.assertFalse(report["live_trading_enabled"])
        self.assertFalse(report["leverage_activation_allowed"])

    def test_ready_when_stress_controls_pass(self) -> None:
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as out:
            self._write_source(Path(src))
            result = run_default_risk_capital_stress_test_review(source_dir=Path(src), output_dir=Path(out), overwrite=True)
            self.assertEqual(result["risk_capital_stress_test_decision"], "RISK_CAPITAL_STRESS_TEST_READY_FOR_PORTFOLIO_GUARD_REVIEW")
            self.assertTrue(result["risk_blocks_bad_conditions"])
            self.assertTrue(result["capital_reduces_under_stress"])
            self.assertTrue(result["drawdown_throttle_passed"])
            self.assertTrue(result["portfolio_heat_guard_passed"])
            self.assertTrue(result["kelly_cap_guard_passed"])
            self.assertTrue(result["risk_final_authority"])
            self.assertFalse(result["paper_execution_enabled"])
            self.assertFalse(result["real_order_submitted"])
            self.assertFalse(result["live_trading_enabled"])
            self.assertFalse(result["leverage_activation_allowed"])

    def test_blocks_when_source_risk_capital_missing(self) -> None:
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as out:
            result = run_default_risk_capital_stress_test_review(source_dir=Path(src), output_dir=Path(out), overwrite=True)
            self.assertEqual(result["risk_capital_stress_test_decision"], "RISK_CAPITAL_STRESS_TEST_HELD_FOR_REVIEW")
            self.assertIn("SOURCE_RISK_CAPITAL_LAYER_NOT_READY", result["blocker_summary"])

    def test_combined_shock_is_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as out:
            self._write_source(Path(src))
            result = run_default_risk_capital_stress_test_review(source_dir=Path(src), output_dir=Path(out), overwrite=True)
            observations = list(Path(out, "smart_growth_risk_capital_stress_observations.csv").read_text(encoding="utf-8").splitlines())
            self.assertTrue(any("COMBINED_SHOCK" in row and "True" in row for row in observations))
            self.assertGreaterEqual(result["risk_block_scenario_count"], 1)


if __name__ == "__main__":
    unittest.main()
