from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.institutional_risk_formula_compliance_activation_calibration_review import (
    CORRELATION_REDUCE_50_PERCENT,
    CORRELATION_VETO,
    DECISION_READY,
    calculate_formula_outputs,
    run_default_institutional_risk_formula_compliance_activation_calibration_review,
    run_institutional_risk_formula_compliance_activation_calibration_review,
)
from tools.audit_step_r11_3_institutional_risk_formula_compliance import run_audit


class InstitutionalRiskFormulaComplianceTests(unittest.TestCase):
    def test_kelly_formula_is_exact(self):
        row = {
            "decision_id": "A",
            "win_probability": "0.60",
            "reward_risk": "2.0",
            "opportunity_score": "80",
            "sigma_current": "0.02",
            "correlation_score": "0.10",
        }
        result = calculate_formula_outputs(row, 0.0, {
            "capital_base": 1000.0,
            "kelly_fraction": 0.25,
            "max_kelly_cap": 1.0,
            "current_equity": 1000.0,
            "peak_equity": 1000.0,
        })
        expected_kelly = 0.60 - ((1.0 - 0.60) / 2.0)
        self.assertAlmostEqual(result.kelly_raw, expected_kelly)
        self.assertAlmostEqual(result.fractional_kelly, expected_kelly * 0.25)
        self.assertAlmostEqual(result.alpha_adjusted_risk_amount, 1000.0 * (expected_kelly * 0.25) * 0.80)

    def test_drawdown_penalty_formula_is_exact(self):
        row = {
            "decision_id": "A",
            "win_probability": "0.60",
            "reward_risk": "2.0",
            "opportunity_score": "80",
            "sigma_current": "0.02",
        }
        result = calculate_formula_outputs(row, 0.0, {
            "current_equity": 900.0,
            "peak_equity": 1000.0,
            "drawdown_gamma": 2.0,
            "max_kelly_cap": 1.0,
        })
        self.assertAlmostEqual(result.drawdown_penalty, (900.0 / 1000.0) ** 2.0)

    def test_volatility_position_size_formula_is_exact(self):
        row = {
            "decision_id": "A",
            "win_probability": "0.60",
            "reward_risk": "2.0",
            "opportunity_score": "80",
            "sigma_current": "0.04",
        }
        result = calculate_formula_outputs(row, 0.0, {
            "capital_base": 1000.0,
            "kelly_fraction": 0.25,
            "max_kelly_cap": 1.0,
            "volatility_multiplier": 2.0,
        })
        expected_position_size = result.drawdown_adjusted_risk_amount / (0.04 * 2.0)
        self.assertAlmostEqual(result.volatility_adjusted_position_size, expected_position_size)

    def test_correlation_above_point_70_reduces_half(self):
        row = {
            "decision_id": "A",
            "win_probability": "0.60",
            "reward_risk": "2.0",
            "opportunity_score": "80",
            "sigma_current": "0.02",
            "correlation_score": "0.75",
        }
        result = calculate_formula_outputs(row, 0.0, {"max_kelly_cap": 1.0})
        self.assertEqual(result.correlation_action, CORRELATION_REDUCE_50_PERCENT)
        self.assertAlmostEqual(result.correlation_multiplier, 0.5)

    def test_correlation_above_point_90_vetoes(self):
        row = {
            "decision_id": "A",
            "win_probability": "0.60",
            "reward_risk": "2.0",
            "opportunity_score": "80",
            "sigma_current": "0.02",
            "correlation_score": "0.95",
        }
        result = calculate_formula_outputs(row, 0.0, {"max_kelly_cap": 1.0})
        self.assertEqual(result.correlation_action, CORRELATION_VETO)
        self.assertEqual(result.final_risk_amount, 0.0)

    def _write_source(self, root: Path) -> tuple[Path, Path]:
        risk = root / "risk"
        portfolio = root / "portfolio"
        risk.mkdir()
        portfolio.mkdir()
        (risk / "risk_capital_layer_report.json").write_text(
            json.dumps({
                "risk_capital_layer_decision": "DYNAMIC_RISK_CAPITAL_LAYER_READY_FOR_STRESS_TEST",
                "risk_decision_created": True,
            }),
            encoding="utf-8",
        )
        (portfolio / "portfolio_exposure_correlation_guard_report.json").write_text(
            json.dumps({
                "portfolio_guard_decision": "PORTFOLIO_EXPOSURE_CORRELATION_GUARD_READY_FOR_EXIT_CONTRACT_REVIEW",
                "portfolio_exposure_guard_passed": True,
            }),
            encoding="utf-8",
        )
        rows = [
            {"decision_id": "A", "symbol": "BTCUSDT", "timeframe": "1h", "market_state": "BREAKOUT_EXPANSION", "rule_family": "RSO_A", "win_probability": "0.62", "reward_risk": "2.0", "opportunity_score": "85", "sigma_current": "0.02", "correlation_score": "0.10"},
            {"decision_id": "B", "symbol": "ETHUSDT", "timeframe": "4h", "market_state": "RANGE_ROTATION", "rule_family": "RSO_B", "win_probability": "0.58", "reward_risk": "1.8", "opportunity_score": "70", "sigma_current": "0.03", "correlation_score": "0.75"},
        ]
        with (risk / "risk_capital_decisions.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return risk, portfolio

    def test_review_ready_when_formula_compliant_and_activates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            risk, portfolio = self._write_source(root)
            report = run_institutional_risk_formula_compliance_activation_calibration_review(
                risk_source_dir=risk,
                portfolio_source_dir=portfolio,
                output_dir=root / "out",
                overwrite=True,
                config={
                    "max_kelly_cap": 1.0,
                    "micro_size_floor_amount": 0.01,
                    "reduced_size_threshold_amount": 0.20,
                    "full_size_threshold_amount": 0.50,
                    "minimum_activation_share_percent": 1.0,
                },
            )
            self.assertEqual(report["institutional_risk_formula_decision"], DECISION_READY)
            self.assertTrue(report["formula_compliance_passed"])
            self.assertTrue(report["activation_calibration_passed"])
            self.assertGreater(report["positive_activation_count"], 0)
            self.assertTrue(report["kelly_formula_created"])
            self.assertTrue(report["volatility_position_size_formula_created"])
            self.assertFalse(report["real_order_submitted"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_institutional_risk_formula_compliance_activation_calibration_review))


if __name__ == "__main__":
    unittest.main()
