from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from data.autoedge_operator_approval_manual_start_package_r57_8 import (
    ACK_CHECKLIST_CSV,
    APPROVAL_ARTIFACT_JSON,
    MANUAL_START_CONTRACT_JSON,
    REPORT_JSON,
    SOURCE_R57_7_REPORT,
    run_review,
)


class R57OperatorApprovalManualStartPackageTests(unittest.TestCase):
    def make_root(self):
        tmp = tempfile.TemporaryDirectory()
        root = Path(tmp.name)
        memory = root / "memory" / "auto_edge_discovery_engine_r56"
        memory.mkdir(parents=True, exist_ok=True)
        return tmp, root, memory

    def write_source(self, memory: Path, overrides=None):
        payload = {
            "r57_7_passed": True,
            "controlled_paper_portfolio_start_review_passed": True,
            "portfolio_start_readiness_passed": True,
            "controlled_paper_portfolio_start_ready": True,
            "paper_portfolio_start_allowed": False,
            "runner_execution_started": False,
            "runtime_activation_created": False,
            "risk_engine_final_authority": True,
            "selected_candidate_id": "R57_2_LONG_R57_2_MARKET_BREADTH_UPSIDE_Q90",
            "selected_mechanism": "MARKET_WIDE_UPSIDE_BREADTH",
            "portfolio_edge_count": 3,
            "short_edge_count": 2,
            "long_edge_count": 1,
            "gross_risk_budget_cap_percent": 100.0,
            "short_total_risk_budget_percent": 80.0,
            "long_hedge_risk_budget_percent": 20.0,
        }
        if overrides:
            payload.update(overrides)
        (memory / SOURCE_R57_7_REPORT).write_text(json.dumps(payload), encoding="utf-8")

    def test_approved_operator_creates_manual_start_package_but_no_start(self):
        tmp, root, memory = self.make_root()
        self.addCleanup(tmp.cleanup)
        self.write_source(memory)
        report = run_review(
            root,
            memory,
            operator_id="LOCAL_OPERATOR",
            decision="APPROVED",
            acknowledge_all=True,
            max_paper_capital_usd=10000,
            max_paper_positions=3,
            overwrite=True,
        )
        self.assertTrue(report["r57_8_passed"])
        self.assertTrue(report["operator_approval_granted"])
        self.assertTrue(report["manual_start_package_created"])
        self.assertTrue(report["next_manual_start_allowed"])
        self.assertFalse(report["paper_portfolio_start_allowed"])
        self.assertFalse(report["controlled_paper_portfolio_start_allowed"])
        self.assertFalse(report["runner_execution_started"])
        self.assertFalse(report["runtime_activation_created"])
        self.assertFalse(report["real_order_submitted"])
        self.assertTrue((memory / REPORT_JSON).exists())
        self.assertTrue((memory / APPROVAL_ARTIFACT_JSON).exists())
        self.assertTrue((memory / MANUAL_START_CONTRACT_JSON).exists())
        self.assertTrue((memory / ACK_CHECKLIST_CSV).exists())

    def test_approval_requires_acknowledgements(self):
        tmp, root, memory = self.make_root()
        self.addCleanup(tmp.cleanup)
        self.write_source(memory)
        report = run_review(
            root,
            memory,
            operator_id="LOCAL_OPERATOR",
            decision="APPROVED",
            acknowledge_all=False,
            max_paper_capital_usd=10000,
            max_paper_positions=3,
            overwrite=True,
        )
        self.assertFalse(report["r57_8_passed"])
        self.assertFalse(report["operator_approval_granted"])
        self.assertIn("OPERATOR_ACKNOWLEDGEMENTS_INCOMPLETE", report["blocker_summary"])
        self.assertFalse(report["paper_portfolio_start_allowed"])

    def test_rejects_invalid_source_start_allowed(self):
        tmp, root, memory = self.make_root()
        self.addCleanup(tmp.cleanup)
        self.write_source(memory, {"paper_portfolio_start_allowed": True})
        report = run_review(
            root,
            memory,
            operator_id="LOCAL_OPERATOR",
            decision="APPROVED",
            acknowledge_all=True,
            max_paper_capital_usd=10000,
            max_paper_positions=3,
            overwrite=True,
        )
        self.assertFalse(report["r57_8_passed"])
        self.assertIn("SOURCE_UNEXPECTED_START_ALLOWED", report["blocker_summary"])

    def test_limits_must_cover_three_edge_portfolio(self):
        tmp, root, memory = self.make_root()
        self.addCleanup(tmp.cleanup)
        self.write_source(memory)
        report = run_review(
            root,
            memory,
            operator_id="LOCAL_OPERATOR",
            decision="APPROVED",
            acknowledge_all=True,
            max_paper_capital_usd=10000,
            max_paper_positions=2,
            overwrite=True,
        )
        self.assertFalse(report["r57_8_passed"])
        self.assertIn("MAX_PAPER_POSITIONS_OUT_OF_RANGE", report["blocker_summary"])
        self.assertIn("MAX_PAPER_POSITIONS_DO_NOT_COVER_PORTFOLIO_EDGES", report["blocker_summary"])

    def test_missing_source_blocks_approval(self):
        tmp, root, memory = self.make_root()
        self.addCleanup(tmp.cleanup)
        report = run_review(
            root,
            memory,
            operator_id="LOCAL_OPERATOR",
            decision="APPROVED",
            acknowledge_all=True,
            max_paper_capital_usd=10000,
            max_paper_positions=3,
            overwrite=True,
        )
        self.assertFalse(report["r57_8_passed"])
        self.assertIn("SOURCE_R57_7_REPORT_MISSING", report["blocker_summary"])


if __name__ == "__main__":
    unittest.main()
