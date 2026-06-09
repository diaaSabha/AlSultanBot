from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from data.autoedge_long_short_portfolio_integration_contract_review_r57_6 import (
    ALLOCATION_CONTRACT_CSV,
    CONFLICT_RULES_CSV,
    EDGE_RULES_CSV,
    EXPOSURE_CAPS_CSV,
    INTEGRATION_CONTRACT_JSON,
    KILL_SWITCH_RULES_CSV,
    REPORT_JSON,
    SOURCE_R57_5_REPORT_JSON,
    run_review,
)


class R57PortfolioIntegrationContractReviewTests(unittest.TestCase):
    def _write_source(self, memory: Path, **overrides):
        source = {
            "r57_5_passed": True,
            "shadow_observation_passed": True,
            "source_portfolio_hedge_replay_passed": True,
            "source_long_counter_edge_candidate_found": True,
            "source_short_delta_exposure_detected": True,
            "source_long_counter_edge_required": True,
            "source_max_drawdown_r": 35.956781,
            "selected_candidate_id": "R57_2_LONG_R57_2_MARKET_BREADTH_UPSIDE_Q90",
            "selected_mechanism": "MARKET_WIDE_UPSIDE_BREADTH",
            "selected_hedge_fit_score": 84.0,
            "selected_candidate_avg_net_r": 0.07790029,
            "short_only_net_r": 59.530622,
            "long_overlay_net_r": 47.285476,
            "hedged_net_r": 106.816098,
            "short_only_max_drawdown_r": 35.956781,
            "hedged_max_drawdown_r": 25.596042,
            "drawdown_reduction_percent": 28.814423,
            "net_r_preservation_percent": 179.430509,
        }
        source.update(overrides)
        memory.mkdir(parents=True, exist_ok=True)
        (memory / SOURCE_R57_5_REPORT_JSON).write_text(json.dumps(source), encoding="utf-8")
        return source

    def test_contract_passes_with_valid_r57_5_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory" / "auto_edge_discovery_engine_r56"
            self._write_source(memory)
            report = run_review(root, memory, overwrite=True)
            self.assertTrue(report["r57_6_passed"])
            self.assertTrue(report["integration_contract_created"])
            self.assertEqual(report["portfolio_edge_count"], 3)
            self.assertEqual(report["short_edge_count"], 2)
            self.assertEqual(report["long_edge_count"], 1)
            self.assertEqual(report["long_hedge_risk_budget_percent"], 20.0)
            self.assertEqual(report["short_total_risk_budget_percent"], 80.0)
            self.assertTrue((memory / REPORT_JSON).exists())
            self.assertTrue((memory / INTEGRATION_CONTRACT_JSON).exists())
            self.assertTrue((memory / EDGE_RULES_CSV).exists())
            self.assertTrue((memory / ALLOCATION_CONTRACT_CSV).exists())
            self.assertTrue((memory / EXPOSURE_CAPS_CSV).exists())
            self.assertTrue((memory / CONFLICT_RULES_CSV).exists())
            self.assertTrue((memory / KILL_SWITCH_RULES_CSV).exists())

    def test_allocation_contract_sums_to_100(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory" / "auto_edge_discovery_engine_r56"
            self._write_source(memory)
            run_review(root, memory, overwrite=True)
            with (memory / ALLOCATION_CONTRACT_CSV).open(encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 3)
            total = sum(float(row["risk_budget_percent"]) for row in rows)
            self.assertAlmostEqual(total, 100.0)
            self.assertEqual(sum(1 for row in rows if row["direction"] == "LONG"), 1)
            self.assertEqual(sum(1 for row in rows if row["direction"] == "SHORT"), 2)

    def test_blocks_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory" / "auto_edge_discovery_engine_r56"
            report = run_review(root, memory, overwrite=True)
            self.assertFalse(report["r57_6_passed"])
            self.assertIn("SOURCE_R57_5_REPORT_MISSING", report["blocker_summary"])
            self.assertFalse(report["integration_contract_created"])

    def test_blocks_when_shadow_source_not_passed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory" / "auto_edge_discovery_engine_r56"
            self._write_source(memory, r57_5_passed=False, shadow_observation_passed=False)
            report = run_review(root, memory, overwrite=True)
            self.assertFalse(report["r57_6_passed"])
            self.assertIn("SOURCE_R57_5_NOT_PASSED", report["blocker_summary"])
            self.assertIn("SOURCE_SHADOW_OBSERVATION_NOT_PASSED", report["blocker_summary"])

    def test_safety_flags_remain_disabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory" / "auto_edge_discovery_engine_r56"
            self._write_source(memory)
            report = run_review(root, memory, overwrite=True)
            self.assertFalse(report["paper_order_request_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading"])
            self.assertFalse(report["network_used"])
            self.assertFalse(report["runner_execution_started"])
            self.assertFalse(report["runtime_activation_created"])
            self.assertTrue(report["risk_engine_final_authority"])


if __name__ == "__main__":
    unittest.main()
