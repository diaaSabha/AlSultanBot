from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from data.autoedge_manual_controlled_paper_portfolio_start_r57_9 import (
    OUTPUT_DIR,
    REPORT_JSON,
    RUNTIME_STATE_JSON,
    SOURCE_R57_8_R1_REPORT,
    run_review,
)


class R57ManualControlledPaperPortfolioStartTests(unittest.TestCase):
    def _write_source(self, root: Path, **overrides):
        memory = root / OUTPUT_DIR
        memory.mkdir(parents=True, exist_ok=True)
        payload = {
            "r57_8_r1_passed": True,
            "operator_approval_granted": True,
            "next_manual_start_allowed": True,
            "auto_start_blocked": True,
            "max_paper_positions": 5,
            "max_paper_capital_usd": 10000.0,
            "selected_candidate_id": "R57_2_LONG_R57_2_MARKET_BREADTH_UPSIDE_Q90",
            "selected_mechanism": "MARKET_WIDE_UPSIDE_BREADTH",
        }
        payload.update(overrides)
        (memory / SOURCE_R57_8_R1_REPORT.name).write_text(json.dumps(payload), encoding="utf-8")
        return memory

    def test_start_creates_new_session_preserving_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = self._write_source(root)
            report = run_review(root, memory, overwrite=True)
            self.assertTrue(report["r57_9_passed"])
            self.assertTrue(report["new_portfolio_session_created"])
            self.assertTrue(report["prior_artifacts_preserved"])
            self.assertFalse(report["previous_runtime_state_reset"])
            self.assertFalse(report["legacy_runtime_state_continued"])
            self.assertFalse(report["legacy_open_positions_carried_forward"])
            self.assertEqual(report["open_position_count"], 0)
            self.assertTrue((memory / REPORT_JSON.name).exists())
            self.assertTrue((memory / RUNTIME_STATE_JSON.name).exists())

    def test_uses_corrected_position_cap_five(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = self._write_source(root)
            report = run_review(root, memory, overwrite=True, max_paper_positions=5)
            self.assertTrue(report["r57_9_passed"])
            self.assertEqual(report["max_paper_positions"], 5)
            self.assertEqual(report["source_max_paper_positions"], 5)

    def test_blocks_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / OUTPUT_DIR
            memory.mkdir(parents=True, exist_ok=True)
            report = run_review(root, memory, overwrite=True)
            self.assertFalse(report["r57_9_passed"])
            self.assertIn("SOURCE_R57_8_R1_OR_R57_8_REPORT_MISSING", report["blocker_summary"])

    def test_blocks_if_operator_approval_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = self._write_source(root, operator_approval_granted=False)
            report = run_review(root, memory, overwrite=True)
            self.assertFalse(report["r57_9_passed"])
            self.assertIn("SOURCE_OPERATOR_APPROVAL_NOT_GRANTED", report["blocker_summary"])

    def test_safety_flags_are_never_activated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = self._write_source(root)
            report = run_review(root, memory, overwrite=True)
            self.assertFalse(report["paper_order_request_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading"])
            self.assertFalse(report["network_used"])
            self.assertFalse(report["runner_execution_started"])
            self.assertFalse(report["runtime_activation_created"])


if __name__ == "__main__":
    unittest.main()
