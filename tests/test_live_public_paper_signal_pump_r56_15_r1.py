from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from research import live_public_paper_signal_pump_r56_15_r1 as mod


class R5615R1SignalPumpTests(unittest.TestCase):
    """Full-suite-safe tests for r56.15-r1.

    This test module deliberately never calls os.chdir() and never patches os.getcwd().
    Earlier test isolation based on process-wide cwd could contaminate later legacy
    audit tests in the full unittest suite. All r56.15-r1 paths are patched to an
    absolute TemporaryDirectory instead.
    """

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.mem = self.root / "memory" / "auto_edge_discovery_engine_r56"
        self.dashboard_dir = self.root / "memory" / "read_only_live_public_paper_dashboard_control_center"
        self.mem.mkdir(parents=True, exist_ok=True)
        self.dashboard_dir.mkdir(parents=True, exist_ok=True)
        self._patch_paths()
        self._seed_source_state()
        self.addCleanup(self.tmp.cleanup)

    def _patch(self, name: str, value):
        p = patch.object(mod, name, value)
        p.start()
        self.addCleanup(p.stop)

    def _patch_paths(self) -> None:
        self._patch("MEMORY_DIR", self.mem)
        self._patch("READ_ONLY_DASHBOARD_DIR", self.dashboard_dir)
        self._patch("R56_14_REPORT", self.mem / "r56_14_report.json")
        self._patch("R56_15_REPORT", self.mem / "r56_15_report.json")
        self._patch("R56_15_DASHBOARD_STATUS", self.mem / "r56_15_dashboard_status.json")
        self._patch("R56_15_HEARTBEAT", self.mem / "r56_15_supervised_heartbeat.json")
        self._patch("R56_15_LEDGER", self.mem / "r56_15_paper_runtime_pilot_ledger.csv")
        self._patch("R56_15_R1_REPORT", self.mem / "r56_15_r1_live_public_paper_signal_pump_report.json")
        self._patch("R56_15_R1_DASHBOARD_STATUS", self.mem / "r56_15_r1_dashboard_status.json")
        self._patch("R56_15_R1_MARKET_SNAPSHOT", self.mem / "r56_15_r1_market_snapshot.csv")
        self._patch("R56_15_R1_SIGNAL_LEDGER", self.mem / "r56_15_r1_signal_pump_ledger.csv")
        self._patch("R56_15_R1_PID", self.mem / "r56_15_r1_signal_pump.pid")
        self._patch("R56_15_R1_NEXT_COMMANDS", self.mem / "r56_15_r1_next_review_commands.txt")
        self._patch("PORTFOLIO_MANIFEST", self.mem / "r56_6_portfolio_manifest.json")
        self._patch("DASHBOARD_API_PAYLOAD", self.dashboard_dir / "dashboard_api_payload.json")

    def _seed_source_state(self) -> None:
        (self.mem / "r56_14_report.json").write_text(json.dumps({"r56_14_passed": True}), encoding="utf-8")
        (self.mem / "r56_15_report.json").write_text(
            json.dumps({
                "r56_15_passed": True,
                "source_r56_14_passed": True,
                "pilot_runtime_started": True,
                "runner_execution_started": True,
            }),
            encoding="utf-8",
        )
        (self.mem / "r56_15_dashboard_status.json").write_text(
            json.dumps({
                "paper_runtime_started": True,
                "pilot_runtime_started": True,
                "runner_execution_started": True,
            }),
            encoding="utf-8",
        )
        (self.mem / "r56_15_supervised_heartbeat.json").write_text(
            json.dumps({"cycle_count": 2, "paper_runtime_started": True}),
            encoding="utf-8",
        )

    def test_run_once_writes_signal_ledger_without_orders(self) -> None:
        report = mod.main(["--overwrite-output", "--progress", "--once", "--local-public-fallback"])
        self.assertTrue(report["r56_15_r1_passed"])
        self.assertTrue(report["public_market_data_read"])
        self.assertGreater(report["market_snapshot_count"], 0)
        self.assertGreater(report["total_signal_count"], 0)
        self.assertFalse(report["paper_order_request_created"])
        self.assertFalse(report["real_order_request_created"])
        self.assertFalse(report["real_order_submitted"])
        self.assertFalse(report["live_trading"])
        self.assertFalse(report["private_endpoint_used"])
        self.assertFalse(report["signed_request_used"])
        self.assertFalse(report["order_endpoint_used"])
        with mod.R56_15_LEDGER.open(encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        self.assertGreater(len(rows), 0)
        self.assertIn("PAPER_SIGNAL_OBSERVATION", rows[0]["outcome"])

    def test_missing_pilot_state_blocks(self) -> None:
        mod.R56_15_DASHBOARD_STATUS.unlink()
        mod.R56_15_REPORT.unlink()
        report = mod.main(["--overwrite-output", "--once", "--local-public-fallback"])
        self.assertFalse(report["r56_15_r1_passed"])
        self.assertIn("SOURCE_R56_15_STATE_NOT_LOADED", report["blocker_summary"])

    def test_market_csv_input_is_supported_without_network(self) -> None:
        csv_path = self.root / "snapshot.csv"
        with csv_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=["symbol", "price", "change_pct_24h", "quote_volume"])
            writer.writeheader()
            writer.writerow({"symbol": "BNBUSDT", "price": "700", "change_pct_24h": "3.5", "quote_volume": "100000000"})
        report = mod.main(["--overwrite-output", "--once", "--market-snapshot-csv", str(csv_path)])
        self.assertEqual(report["market_source"], "LOCAL_MARKET_SNAPSHOT_CSV")
        self.assertFalse(report["network_used"])
        self.assertGreaterEqual(report["total_signal_count"], 1)

    def test_runtime_loop_module_has_main(self) -> None:
        from runtime import live_public_paper_signal_pump_r56_15_r1 as runtime_mod
        self.assertTrue(callable(runtime_mod.main))

    def test_dashboard_status_is_updated(self) -> None:
        report = mod.main(["--overwrite-output", "--once", "--local-public-fallback"])
        status = json.loads(mod.R56_15_DASHBOARD_STATUS.read_text(encoding="utf-8"))
        self.assertEqual(status["version"], mod.VERSION)
        self.assertTrue(status["signal_pump_started"])
        self.assertEqual(status["total_signal_count"], report["total_signal_count"])

    def test_no_forbidden_order_strings_in_report(self) -> None:
        report = mod.main(["--overwrite-output", "--once", "--local-public-fallback"])
        self.assertFalse(report["paper_order_request_created"])
        self.assertFalse(report["real_order_request_created"])
        self.assertFalse(report["live_trading"])


if __name__ == "__main__":
    unittest.main()
