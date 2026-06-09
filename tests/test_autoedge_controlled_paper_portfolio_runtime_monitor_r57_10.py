from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from data.autoedge_controlled_paper_portfolio_runtime_monitor_r57_10 import (
    OUTPUT_DIR,
    REPORT_JSON,
    MONITOR_SNAPSHOT_JSON,
    SOURCE_R57_9_REPORT,
    SOURCE_R57_9_RUNTIME_STATE,
    run_review,
)


class R57ControlledPaperPortfolioRuntimeMonitorTests(unittest.TestCase):
    def _write_source(self, root: Path, **overrides):
        memory = root / OUTPUT_DIR
        memory.mkdir(parents=True, exist_ok=True)
        report = {
            "r57_9_passed": True,
            "controlled_paper_portfolio_started": True,
            "paper_portfolio_started": True,
            "ledger_initialized": True,
            "start_mode": "NEW_SESSION_PRESERVE_HISTORY",
            "portfolio_edge_count": 3,
            "short_edge_count": 2,
            "long_edge_count": 1,
            "selected_candidate_id": "R57_2_LONG_R57_2_MARKET_BREADTH_UPSIDE_Q90",
            "selected_mechanism": "MARKET_WIDE_UPSIDE_BREADTH",
            "max_paper_positions": 5,
            "max_paper_capital_usd": 10000.0,
            "open_position_count": 0,
            "closed_position_count": 0,
            "prior_artifacts_preserved": True,
            "legacy_open_positions_carried_forward": False,
            "runner_execution_started": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "live_trading": False,
            "network_used": False,
        }
        report.update(overrides)
        state = {
            "session_id": "R57_9_TEST_SESSION",
            "ledger_initialized": report.get("ledger_initialized"),
            "start_mode": report.get("start_mode"),
            "max_paper_positions": report.get("max_paper_positions"),
            "max_paper_capital_usd": report.get("max_paper_capital_usd"),
            "open_position_count": report.get("open_position_count"),
            "closed_position_count": report.get("closed_position_count"),
        }
        (memory / SOURCE_R57_9_REPORT.name).write_text(json.dumps(report), encoding="utf-8")
        (memory / SOURCE_R57_9_RUNTIME_STATE.name).write_text(json.dumps(state), encoding="utf-8")
        return memory

    def test_monitor_passes_with_valid_r57_9_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = self._write_source(root)
            report = run_review(root, memory, overwrite=True)
            self.assertTrue(report["r57_10_passed"])
            self.assertEqual(report["monitor_mode"], "LOCAL_READ_ONLY_RUNTIME_MONITOR_NO_NETWORK_NO_ORDERS")
            self.assertTrue(report["runtime_monitor_armed"])
            self.assertTrue(report["price_integrity_monitor_ready"])
            self.assertTrue(report["kill_switch_monitor_armed"])
            self.assertEqual(report["open_position_count"], 0)
            self.assertTrue((memory / REPORT_JSON.name).exists())
            self.assertTrue((memory / MONITOR_SNAPSHOT_JSON.name).exists())

    def test_blocks_when_source_report_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / OUTPUT_DIR
            memory.mkdir(parents=True, exist_ok=True)
            report = run_review(root, memory, overwrite=True)
            self.assertFalse(report["r57_10_passed"])
            self.assertIn("SOURCE_R57_9_REPORT_MISSING", report["blocker_summary"])

    def test_blocks_when_r57_9_not_passed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = self._write_source(root, r57_9_passed=False)
            report = run_review(root, memory, overwrite=True)
            self.assertFalse(report["r57_10_passed"])
            self.assertIn("SOURCE_R57_9_NOT_PASSED", report["blocker_summary"])

    def test_blocks_when_open_positions_above_cap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = self._write_source(root, open_position_count=6)
            report = run_review(root, memory, overwrite=True)
            self.assertFalse(report["r57_10_passed"])
            self.assertIn("OPEN_POSITION_COUNT_ABOVE_APPROVED_CAP", report["blocker_summary"])

    def test_safety_flags_stay_false(self):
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
            self.assertFalse(report["signal_pump_started"])
            self.assertFalse(report["runtime_activation_created"])


if __name__ == "__main__":
    unittest.main()
