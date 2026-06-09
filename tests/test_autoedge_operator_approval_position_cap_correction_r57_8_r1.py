from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from data.autoedge_operator_approval_position_cap_correction_r57_8_r1 import (
    CORRECTED_APPROVAL_JSON,
    CORRECTED_MANUAL_START_JSON,
    REPORT_NAME,
    REQUIRED_CORRECTED_MAX_POSITIONS,
    SOURCE_R57_8_REPORT,
    run_review,
    main,
)


class R578R1PositionCapCorrectionTests(unittest.TestCase):
    def _write_source(self, memory: Path, **overrides):
        source = {
            "r57_8_passed": True,
            "operator_approval_granted": True,
            "operator_id": "LOCAL_OPERATOR",
            "operator_decision": "APPROVED",
            "operator_signed_off": True,
            "operator_acknowledgements_complete": True,
            "paper_portfolio_approved_now": True,
            "max_paper_capital_usd": 10000.0,
            "max_paper_positions": 3,
            "portfolio_edge_count": 3,
            "short_edge_count": 2,
            "long_edge_count": 1,
            "gross_risk_budget_cap_percent": 100.0,
            "short_total_risk_budget_percent": 80.0,
            "long_hedge_risk_budget_percent": 20.0,
            "selected_candidate_id": "R57_2_LONG_R57_2_MARKET_BREADTH_UPSIDE_Q90",
            "selected_mechanism": "MARKET_WIDE_UPSIDE_BREADTH",
            "risk_engine_final_authority": True,
            "paper_order_request_created": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "live_trading": False,
            "network_used": False,
            "runner_execution_started": False,
            "runtime_activation_created": False,
        }
        source.update(overrides)
        memory.mkdir(parents=True, exist_ok=True)
        with (memory / SOURCE_R57_8_REPORT).open("w", encoding="utf-8") as handle:
            json.dump(source, handle)
        return source

    def test_run_review_corrects_position_cap_from_3_to_5_without_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory" / "auto_edge_discovery_engine_r56"
            self._write_source(memory)
            report = run_review(root, memory, overwrite=True, corrected_max_positions=5)
            self.assertTrue(report["r57_8_r1_passed"])
            self.assertEqual(report["source_max_paper_positions"], 3)
            self.assertEqual(report["corrected_max_paper_positions"], REQUIRED_CORRECTED_MAX_POSITIONS)
            self.assertEqual(report["max_paper_positions"], 5)
            self.assertTrue(report["position_cap_correction_applied"])
            self.assertFalse(report["controlled_paper_portfolio_start_allowed"])
            self.assertFalse(report["paper_portfolio_start_allowed"])
            self.assertTrue(report["auto_start_blocked"])
            self.assertTrue(report["next_manual_start_allowed"])
            self.assertFalse(report["paper_order_request_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["live_trading"])
            self.assertTrue((memory / REPORT_NAME).exists())
            self.assertTrue((memory / CORRECTED_APPROVAL_JSON).exists())
            self.assertTrue((memory / CORRECTED_MANUAL_START_JSON).exists())

    def test_run_review_blocks_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory" / "auto_edge_discovery_engine_r56"
            report = run_review(root, memory, overwrite=True, corrected_max_positions=5)
            self.assertFalse(report["r57_8_r1_passed"])
            self.assertIn("SOURCE_R57_8_REPORT_MISSING", report["blocker_summary"])
            self.assertFalse(report["controlled_paper_portfolio_start_allowed"])
            self.assertFalse(report["runner_execution_started"])

    def test_run_review_requires_operator_approval_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory" / "auto_edge_discovery_engine_r56"
            self._write_source(memory, operator_approval_granted=False)
            report = run_review(root, memory, overwrite=True, corrected_max_positions=5)
            self.assertFalse(report["r57_8_r1_passed"])
            self.assertIn("SOURCE_OPERATOR_APPROVAL_NOT_GRANTED", report["blocker_summary"])

    def test_run_review_requires_position_cap_5(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory" / "auto_edge_discovery_engine_r56"
            self._write_source(memory)
            report = run_review(root, memory, overwrite=True, corrected_max_positions=4)
            self.assertFalse(report["r57_8_r1_passed"])
            self.assertIn("CORRECTED_MAX_PAPER_POSITIONS_MUST_BE_5", report["blocker_summary"])

    def test_main_requires_acknowledgement_before_correction(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory" / "auto_edge_discovery_engine_r56"
            self._write_source(memory)
            code = main(["--project-root", str(root), "--memory-dir", str(memory), "--overwrite"])
            self.assertEqual(code, 0)
            report = json.loads((memory / REPORT_NAME).read_text(encoding="utf-8"))
            self.assertFalse(report["r57_8_r1_passed"])
            self.assertIn("POSITION_CAP_CORRECTION_ACKNOWLEDGEMENT_REQUIRED", report["blocker_summary"])


if __name__ == "__main__":
    unittest.main()
