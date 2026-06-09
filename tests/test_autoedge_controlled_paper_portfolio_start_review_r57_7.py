from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from data.autoedge_controlled_paper_portfolio_start_review_r57_7 import (
    REPORT_JSON,
    SOURCE_R57_6_REPORT_JSON,
    START_CONTRACT_JSON,
    run_review,
)


def valid_r57_6_report() -> dict:
    return {
        "r57_6_passed": True,
        "source_r57_5_passed": True,
        "source_shadow_observation_passed": True,
        "portfolio_integration_contract_passed": True,
        "allocation_contract_passed": True,
        "exposure_caps_passed": True,
        "conflict_handling_passed": True,
        "kill_switch_contract_passed": True,
        "safety_review_passed": True,
        "risk_engine_final_authority": True,
        "selected_candidate_id": "R57_2_LONG_R57_2_MARKET_BREADTH_UPSIDE_Q90",
        "selected_mechanism": "MARKET_WIDE_UPSIDE_BREADTH",
        "portfolio_edge_count": 3,
        "short_edge_count": 2,
        "long_edge_count": 1,
        "gross_risk_budget_cap_percent": 100.0,
        "short_total_risk_budget_percent": 80.0,
        "long_hedge_risk_budget_percent": 20.0,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "network_used": False,
        "runner_execution_started": False,
        "runtime_activation_created": False,
    }


class R57ControlledPaperPortfolioStartReviewTests(unittest.TestCase):
    def make_root(self) -> tuple[Path, Path]:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        memory = root / "memory" / "auto_edge_discovery_engine_r56"
        memory.mkdir(parents=True)
        return root, memory

    def write_source(self, memory: Path, payload: dict) -> None:
        (memory / SOURCE_R57_6_REPORT_JSON).write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def test_ready_source_passes_start_readiness_but_does_not_activate(self) -> None:
        root, memory = self.make_root()
        self.write_source(memory, valid_r57_6_report())
        report = run_review(root, memory, overwrite=True)
        self.assertTrue(report["r57_7_passed"])
        self.assertTrue(report["portfolio_start_readiness_passed"])
        self.assertTrue(report["operator_approval_required"])
        self.assertFalse(report["operator_approval_granted"])
        self.assertFalse(report["controlled_paper_portfolio_start_allowed"])
        self.assertFalse(report["paper_portfolio_start_allowed"])
        self.assertFalse(report["runtime_activation_created"])
        self.assertFalse(report["runner_execution_started"])

    def test_missing_source_blocks_review(self) -> None:
        root, memory = self.make_root()
        report = run_review(root, memory, overwrite=True)
        self.assertFalse(report["r57_7_passed"])
        self.assertIn("SOURCE_R57_6_REPORT_MISSING", report["blocker_summary"])

    def test_failed_integration_contract_blocks_review(self) -> None:
        root, memory = self.make_root()
        payload = valid_r57_6_report()
        payload["portfolio_integration_contract_passed"] = False
        self.write_source(memory, payload)
        report = run_review(root, memory, overwrite=True)
        self.assertFalse(report["r57_7_passed"])
        self.assertIn("SOURCE_TRUE_FIELD:portfolio_integration_contract_passed", report["blocker_summary"])

    def test_wrong_budget_blocks_review(self) -> None:
        root, memory = self.make_root()
        payload = valid_r57_6_report()
        payload["long_hedge_risk_budget_percent"] = 30.0
        self.write_source(memory, payload)
        report = run_review(root, memory, overwrite=True)
        self.assertFalse(report["r57_7_passed"])
        self.assertIn("LONG_HEDGE_RISK_BUDGET_20_PERCENT", report["blocker_summary"])
        self.assertIn("BUDGETS_SUM_TO_100_PERCENT", report["blocker_summary"])

    def test_outputs_are_written(self) -> None:
        root, memory = self.make_root()
        self.write_source(memory, valid_r57_6_report())
        report = run_review(root, memory, overwrite=True)
        self.assertTrue((memory / REPORT_JSON).exists())
        self.assertTrue((memory / START_CONTRACT_JSON).exists())
        stored = json.loads((memory / REPORT_JSON).read_text(encoding="utf-8"))
        self.assertEqual(stored["selected_candidate_id"], "R57_2_LONG_R57_2_MARKET_BREADTH_UPSIDE_Q90")
        self.assertEqual(stored["short_total_risk_budget_percent"], 80.0)


if __name__ == "__main__":
    unittest.main()
