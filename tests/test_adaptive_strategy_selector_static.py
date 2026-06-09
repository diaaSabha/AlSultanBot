from __future__ import annotations

import unittest
from pathlib import Path

from tools.audit_adaptive_strategy_selector import run_audit
from research.adaptive_strategy_permission_matrix import build_strategy_permission_matrix
from research.adaptive_strategy_selector_constants import STATE_TO_PRIMARY_STRATEGY


class AdaptiveStrategySelectorStaticTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_permission_matrix_covers_all_states(self):
        matrix = build_strategy_permission_matrix()
        self.assertEqual(set(matrix["engine_market_state"]), set(STATE_TO_PRIMARY_STRATEGY))
        choppy = matrix[matrix["engine_market_state"] == "CHOPPY_RANDOM_WALK"].iloc[0]
        self.assertTrue(bool(choppy["kill_switch"]))
        self.assertEqual(choppy["allowed_strategies"], "NONE")

    def test_selector_engine_contains_required_outputs(self):
        text = Path("research/adaptive_strategy_selector_engine.py").read_text(encoding="utf-8")
        self.assertIn("adaptive_strategy_selector_report.json", text)
        self.assertIn("adaptive_strategy_selector_decisions.csv", text)
        self.assertIn("adaptive_strategy_virtual_trader_decisions.csv", text)
        self.assertIn("ADAPTIVE_STRATEGY_SELECTOR_READY_FOR_OPPORTUNITY_SCORING_REVIEW", text)

    def test_no_real_money_execution_tokens(self):
        text = Path("research/adaptive_strategy_selector_engine.py").read_text(encoding="utf-8")
        self.assertIn('"real_money_execution_enabled": False', text)
        self.assertIn('"real_order_request_created": False', text)
        self.assertIn('"live_trading_enabled": False', text)


if __name__ == "__main__":
    unittest.main()
