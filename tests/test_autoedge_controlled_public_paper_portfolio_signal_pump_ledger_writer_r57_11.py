from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from data.autoedge_controlled_public_paper_portfolio_signal_pump_ledger_writer_r57_11 import (
    ACCEPTED_SIGNALS_CSV,
    LEDGER_CSV,
    OUTPUT_DIR,
    REPORT_JSON,
    RUNTIME_STATE_JSON,
    SOURCE_R57_10_MONITOR_SNAPSHOT,
    SOURCE_R57_10_REPORT,
    SOURCE_R57_9_RUNTIME_STATE,
    run_review,
)


class R57ControlledPublicPaperSignalPumpLedgerWriterTests(unittest.TestCase):
    def _write_source(self, root: Path, **overrides):
        memory = root / OUTPUT_DIR
        memory.mkdir(parents=True, exist_ok=True)
        report = {
            "r57_10_passed": True,
            "runtime_monitor_armed": True,
            "price_integrity_monitor_ready": True,
            "exposure_monitor_ready": True,
            "position_cap_monitor_ready": True,
            "ledger_integrity_monitor_ready": True,
            "kill_switch_monitor_armed": True,
            "max_paper_positions": 5,
            "max_paper_capital_usd": 10000.0,
            "portfolio_edge_count": 3,
            "short_edge_count": 2,
            "long_edge_count": 1,
        }
        report.update(overrides)
        snapshot = {"monitor_session_id": "R57_10_TEST_MONITOR", "runtime_monitor_armed": report["runtime_monitor_armed"]}
        state = {
            "session_id": "R57_9_TEST_SESSION",
            "paper_portfolio_started": True,
            "max_paper_positions": report.get("max_paper_positions"),
            "max_paper_capital_usd": report.get("max_paper_capital_usd"),
            "portfolio_edge_count": report.get("portfolio_edge_count"),
            "short_edge_count": report.get("short_edge_count"),
            "long_edge_count": report.get("long_edge_count"),
        }
        (memory / SOURCE_R57_10_REPORT.name).write_text(json.dumps(report), encoding="utf-8")
        (memory / SOURCE_R57_10_MONITOR_SNAPSHOT.name).write_text(json.dumps(snapshot), encoding="utf-8")
        (memory / SOURCE_R57_9_RUNTIME_STATE.name).write_text(json.dumps(state), encoding="utf-8")
        return memory

    def test_signal_pump_passes_with_valid_runtime_monitor(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = self._write_source(root)
            report = run_review(root, memory, overwrite=True, allow_public_network=False)
            self.assertTrue(report["r57_11_passed"])
            self.assertEqual(report["market_source"], "LOCAL_PUBLIC_SNAPSHOT_FALLBACK")
            self.assertFalse(report["network_used"])
            self.assertTrue(report["signal_pump_started"])
            self.assertTrue(report["ledger_writer_started"])
            self.assertGreater(report["accepted_signal_count_this_cycle"], 0)
            self.assertLessEqual(report["open_position_count"], 5)
            self.assertTrue((memory / REPORT_JSON.name).exists())
            self.assertTrue((memory / RUNTIME_STATE_JSON.name).exists())
            self.assertTrue((memory / ACCEPTED_SIGNALS_CSV.name).exists())
            self.assertTrue((memory / LEDGER_CSV.name).exists())

    def test_blocks_when_r57_10_report_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / OUTPUT_DIR
            memory.mkdir(parents=True, exist_ok=True)
            report = run_review(root, memory, overwrite=True)
            self.assertFalse(report["r57_11_passed"])
            self.assertIn("SOURCE_R57_10_REPORT_MISSING", report["blocker_summary"])

    def test_blocks_when_runtime_monitor_not_armed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = self._write_source(root, runtime_monitor_armed=False)
            report = run_review(root, memory, overwrite=True)
            self.assertFalse(report["r57_11_passed"])
            self.assertIn("SOURCE_RUNTIME_MONITOR_NOT_ARMED", report["blocker_summary"])

    def test_blocks_on_position_cap_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = self._write_source(root, max_paper_positions=3)
            report = run_review(root, memory, overwrite=True, max_paper_positions=5)
            self.assertFalse(report["r57_11_passed"])
            self.assertIn("REQUESTED_MAX_POSITIONS_DOES_NOT_MATCH_SOURCE_CAP", report["blocker_summary"])

    def test_safety_flags_stay_false(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = self._write_source(root)
            report = run_review(root, memory, overwrite=True)
            self.assertFalse(report["paper_order_request_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading"])
            self.assertFalse(report["runtime_activation_created"])


if __name__ == "__main__":
    unittest.main()
