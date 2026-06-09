import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.paper_runtime_24h_manual_pilot_start_r56_15 import (
    MEMORY_DIR,
    R56_14_REPORT,
    R56_15_DASHBOARD,
    R56_15_HEARTBEAT,
    R56_15_LEDGER,
    R56_15_REPORT,
    run_paper_runtime_24h_manual_pilot_start,
)


class R56_15PaperRuntimeManualPilotStartTests(unittest.TestCase):
    def _root(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def _write_r56_14_ready(self, root: Path):
        path = root / R56_14_REPORT
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({
            "r56_14_passed": True,
            "controlled_paper_start_review_passed": True,
            "safety_monitor_ready": True,
            "paper_ledger_writer_ready": True,
            "kill_switch_armed": True,
            "pilot_manual_start_allowed": True,
            "paper_runtime_started": False,
            "paper_runtime_autostart_enabled": False,
            "pilot_runtime_started": False,
            "runner_execution_started": False,
            "network_used": False,
        }), encoding="utf-8")

    def test_held_without_manual_start_flag(self):
        root = self._root()
        self._write_r56_14_ready(root)
        report = run_paper_runtime_24h_manual_pilot_start(root=root, manual_start_pilot=False)
        self.assertFalse(report["r56_15_passed"])
        self.assertFalse(report["paper_runtime_started"])
        self.assertIn("MANUAL_START_PILOT_FLAG_REQUIRED", report["blocker_summary"])

    def test_manual_start_passes_without_orders(self):
        root = self._root()
        self._write_r56_14_ready(root)
        report = run_paper_runtime_24h_manual_pilot_start(root=root, manual_start_pilot=True)
        self.assertTrue(report["r56_15_passed"])
        self.assertTrue(report["paper_runtime_started"])
        self.assertTrue(report["pilot_runtime_started"])
        self.assertTrue(report["runner_execution_started"])
        self.assertFalse(report["paper_runtime_autostart_enabled"])
        self.assertFalse(report["paper_order_request_created"])
        self.assertFalse(report["real_order_request_created"])
        self.assertFalse(report["real_order_submitted"])
        self.assertFalse(report["live_trading"])
        self.assertFalse(report["network_used"])

    def test_outputs_ledger_heartbeat_dashboard(self):
        root = self._root()
        self._write_r56_14_ready(root)
        run_paper_runtime_24h_manual_pilot_start(root=root, manual_start_pilot=True)
        self.assertTrue((root / R56_15_LEDGER).exists())
        self.assertTrue((root / R56_15_HEARTBEAT).exists())
        self.assertTrue((root / R56_15_DASHBOARD).exists())
        self.assertTrue((root / R56_15_REPORT).exists())
        heartbeat = json.loads((root / R56_15_HEARTBEAT).read_text(encoding="utf-8"))
        self.assertTrue(heartbeat["supervised_heartbeat_active"])
        self.assertEqual(heartbeat["pilot_duration_hours"], 24)

    def test_pending_signal_candidates_are_counted(self):
        root = self._root()
        self._write_r56_14_ready(root)
        pending = root / MEMORY_DIR / "r56_15_pending_paper_signal_candidates.csv"
        pending.parent.mkdir(parents=True, exist_ok=True)
        with pending.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["time", "symbol", "direction", "entry", "exit", "outcome", "net_r"])
            writer.writeheader()
            writer.writerow({"time": "2026-06-05T00:00:00+00:00", "symbol": "BTCUSDT", "direction": "SHORT", "entry": "100", "exit": "99", "outcome": "WIN", "net_r": "1.25"})
            writer.writerow({"time": "2026-06-05T01:00:00+00:00", "symbol": "ETHUSDT", "direction": "SHORT", "entry": "100", "exit": "101", "outcome": "LOSS", "net_r": "-1"})
        report = run_paper_runtime_24h_manual_pilot_start(root=root, manual_start_pilot=True)
        self.assertEqual(report["total_signal_count"], 2)
        self.assertEqual(report["win_count"], 1)
        self.assertEqual(report["loss_count"], 1)
        self.assertAlmostEqual(report["portfolio_net_r_total"], 0.25)
        rows = list(csv.DictReader((root / R56_15_LEDGER).open(encoding="utf-8")))
        self.assertEqual(len(rows), 2)

    def test_missing_source_blocks_start(self):
        root = self._root()
        report = run_paper_runtime_24h_manual_pilot_start(root=root, manual_start_pilot=True)
        self.assertFalse(report["r56_15_passed"])
        self.assertIn("SOURCE_R56_14_REPORT_MISSING", report["blocker_summary"])
        self.assertFalse(report["paper_runtime_started"])

    def test_dashboard_status_reflects_metrics(self):
        root = self._root()
        self._write_r56_14_ready(root)
        report = run_paper_runtime_24h_manual_pilot_start(root=root, manual_start_pilot=True)
        dashboard = json.loads((root / R56_15_DASHBOARD).read_text(encoding="utf-8"))
        self.assertEqual(dashboard["total_signal_count"], report["total_signal_count"])
        self.assertTrue(dashboard["pilot_manual_start_accepted"])
        self.assertFalse(dashboard["paper_order_request_created"])


if __name__ == "__main__":
    unittest.main()
