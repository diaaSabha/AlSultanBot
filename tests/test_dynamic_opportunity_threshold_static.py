from __future__ import annotations

import unittest
from pathlib import Path

from tools.audit_dynamic_opportunity_threshold_engine import run_audit

ROOT = Path(__file__).resolve().parents[1]

class DynamicOpportunityThresholdStaticTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_engine_defines_dynamic_guardrail_not_manual_trading_thresholds(self):
        text = (ROOT / "research" / "dynamic_opportunity_threshold_engine.py").read_text(encoding="utf-8")
        self.assertIn("manual_thresholds_used_for_trading", text)
        self.assertIn("manual_values_used_as_guardrails_only", text)
        self.assertIn("_candidate_thresholds_for_cell", text)
        self.assertIn("build_dynamic_threshold_matrix", text)

    def test_engine_blocks_choppy_random_walk(self):
        text = (ROOT / "research" / "dynamic_opportunity_threshold_engine.py").read_text(encoding="utf-8")
        self.assertIn("BLOCKED_STATES", text)
        self.assertIn("CHOPPY_RANDOM_WALK", (ROOT / "research" / "dynamic_opportunity_threshold_constants.py").read_text(encoding="utf-8"))

    def test_no_real_money_execution_tokens(self):
        text = (ROOT / "research" / "dynamic_opportunity_threshold_engine.py").read_text(encoding="utf-8")
        self.assertIn('"real_money_execution_enabled": False', text)
        self.assertIn('"real_order_request_created": False', text)
        self.assertIn('"live_trading_enabled": False', text)

if __name__ == "__main__":
    unittest.main()
