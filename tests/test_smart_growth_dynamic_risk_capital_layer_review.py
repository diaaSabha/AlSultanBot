from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from research.smart_growth_dynamic_risk_capital_layer_review import (
    DECISION_READY,
    RISK_APPROVED,
    RISK_BLOCKED_DRAWDOWN,
    RISK_BLOCKED_MONTE_CARLO_FRAGILITY,
    RiskCapitalConfig,
    run_default_dynamic_risk_capital_layer_review,
)
from tools.audit_step_r11_dynamic_risk_capital_layer import run_audit


class DynamicRiskCapitalLayerReviewTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)
        self.assertFalse(report["paper_execution_enabled"])
        self.assertFalse(report["real_order_request_created"])
        self.assertFalse(report["live_trading_enabled"])

    def test_ready_when_source_monte_carlo_is_robust(self):
        with tempfile.TemporaryDirectory() as mc, tempfile.TemporaryDirectory() as ds, tempfile.TemporaryDirectory() as out:
            Path(mc, "decision_stack_monte_carlo_review_report.json").write_text(
                json.dumps({
                    "decision_stack_monte_carlo_decision": "DECISION_STACK_MONTE_CARLO_REVIEW_READY_FOR_RISK_CAPITAL_LAYER",
                    "monte_carlo_pass_share_percent": 100.0,
                    "average_decision_flip_percent": 5.0,
                    "blocker_summary": [],
                }),
                encoding="utf-8",
            )
            pd.DataFrame([
                {"decision_id": "A", "symbol": "BTCUSDT", "timeframe": "1h", "decision_action": "PAPER_TRADE_CANDIDATE", "stack_score": 0.82, "opportunity_score": 82, "win_probability_proxy": 0.62, "reward_risk_proxy": 1.8, "volatility_proxy": 0.35},
                {"decision_id": "B", "symbol": "ETHUSDT", "timeframe": "1h", "decision_action": "WATCH", "stack_score": 0.50, "opportunity_score": 50, "win_probability_proxy": 0.51, "reward_risk_proxy": 1.2, "volatility_proxy": 0.70},
            ]).to_csv(Path(ds, "smart_growth_orchestrator_virtual_trader_decisions.csv"), index=False)
            report = run_default_dynamic_risk_capital_layer_review(
                monte_carlo_dir=Path(mc), decision_stack_dir=Path(ds), output_dir=Path(out), overwrite=True
            )
            self.assertEqual(report["risk_capital_layer_decision"], DECISION_READY, report)
            self.assertTrue(report["risk_decision_created"])
            self.assertTrue(report["capital_decision_created"])
            self.assertTrue(report["capped_fractional_kelly_created"])
            self.assertTrue(report["risk_final_authority"])
            self.assertGreaterEqual(report["risk_approved_count"], 1)

    def test_blocks_when_monte_carlo_is_missing(self):
        with tempfile.TemporaryDirectory() as mc, tempfile.TemporaryDirectory() as ds, tempfile.TemporaryDirectory() as out:
            report = run_default_dynamic_risk_capital_layer_review(
                monte_carlo_dir=Path(mc), decision_stack_dir=Path(ds), output_dir=Path(out), overwrite=True
            )
            self.assertIn("SOURCE_MONTE_CARLO_NOT_READY", report["blocker_summary"])
            self.assertIn(RISK_BLOCKED_MONTE_CARLO_FRAGILITY, report["risk_decision_distribution"])

    def test_drawdown_and_heat_can_block_risk(self):
        with tempfile.TemporaryDirectory() as mc, tempfile.TemporaryDirectory() as ds, tempfile.TemporaryDirectory() as out:
            Path(mc, "decision_stack_monte_carlo_review_report.json").write_text(
                json.dumps({
                    "decision_stack_monte_carlo_decision": "DECISION_STACK_MONTE_CARLO_REVIEW_READY_FOR_RISK_CAPITAL_LAYER",
                    "monte_carlo_pass_share_percent": 100.0,
                    "average_decision_flip_percent": 1.0,
                    "blocker_summary": [],
                }),
                encoding="utf-8",
            )
            rows = []
            for idx in range(20):
                rows.append({"decision_id": f"H{idx}", "symbol": "BTCUSDT", "timeframe": "1h", "decision_action": "PAPER_TRADE_CANDIDATE", "stack_score": 0.9, "opportunity_score": 90, "win_probability_proxy": 0.75, "reward_risk_proxy": 3.0, "volatility_proxy": 0.20})
            pd.DataFrame(rows).to_csv(Path(ds, "smart_growth_orchestrator_virtual_trader_decisions.csv"), index=False)
            report = run_default_dynamic_risk_capital_layer_review(
                monte_carlo_dir=Path(mc),
                decision_stack_dir=Path(ds),
                output_dir=Path(out),
                overwrite=True,
                config=RiskCapitalConfig(max_symbol_heat_fraction=0.001, max_portfolio_heat_fraction=0.002),
            )
            distribution = report["risk_decision_distribution"]
            self.assertTrue(any(key in distribution for key in ["RISK_BLOCKED_SYMBOL_CONCENTRATION", "RISK_BLOCKED_PORTFOLIO_HEAT", RISK_BLOCKED_DRAWDOWN]), distribution)


if __name__ == "__main__":
    unittest.main()
