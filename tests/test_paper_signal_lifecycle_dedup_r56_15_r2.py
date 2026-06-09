from __future__ import annotations

import csv
import json
import os
import tempfile
import unittest
from pathlib import Path

from research import paper_signal_lifecycle_dedup_r56_15_r2 as mod


class R5615R2LifecycleDedupTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.old = Path.cwd()
        os.chdir(self.root)
        self.addCleanup(self._cleanup)
        mem = self.root / mod.MEMORY_DIR
        mem.mkdir(parents=True, exist_ok=True)
        (mem / "r56_14_report.json").write_text(json.dumps({"r56_14_passed": True}), encoding="utf-8")
        (mem / "r56_15_report.json").write_text(
            json.dumps(
                {
                    "r56_15_passed": True,
                    "source_r56_14_passed": True,
                    "pilot_runtime_started": True,
                    "runner_execution_started": True,
                }
            ),
            encoding="utf-8",
        )
        (mem / "r56_15_dashboard_status.json").write_text(
            json.dumps(
                {
                    "paper_runtime_started": True,
                    "pilot_runtime_started": True,
                    "runner_execution_started": True,
                    "signal_pump_started": True,
                }
            ),
            encoding="utf-8",
        )
        (mem / "r56_15_supervised_heartbeat.json").write_text(json.dumps({"cycle_count": 2}), encoding="utf-8")
        (mem / "r56_15_r1_live_public_paper_signal_pump_report.json").write_text(
            json.dumps(
                {
                    "r56_15_r1_passed": True,
                    "source_r56_15_pilot_started": True,
                    "source_r56_14_passed": True,
                    "pilot_runtime_started": True,
                    "runner_execution_started": True,
                    "total_signal_count": 24,
                }
            ),
            encoding="utf-8",
        )

    def _cleanup(self) -> None:
        os.chdir(self.old)
        self.tmp.cleanup()

    def _write_snapshot(self, path: Path, rows: list[dict[str, str]]) -> None:
        with path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=["symbol", "price", "change_pct_24h", "quote_volume"])
            writer.writeheader()
            writer.writerows(rows)

    def test_first_cycle_opens_observations_without_immediate_pnl(self) -> None:
        report = mod.main(["--overwrite-output", "--progress", "--once", "--local-public-fallback"])
        self.assertTrue(report["r56_15_r2_passed"])
        self.assertGreater(report["new_open_observation_count_this_cycle"], 0)
        self.assertEqual(report["closed_observation_count_this_cycle"], 0)
        self.assertGreater(report["open_observation_count"], 0)
        self.assertEqual(report["closed_observation_count"], 0)
        self.assertIsNone(report["portfolio_win_rate_percent"])
        self.assertEqual(report["portfolio_net_r_total"], 0.0)
        self.assertFalse(report["paper_order_request_created"])
        self.assertFalse(report["real_order_request_created"])
        self.assertFalse(report["real_order_submitted"])
        self.assertFalse(report["live_trading"])
        with (self.root / mod.R56_15_R2_OPEN_OBSERVATIONS).open(encoding="utf-8") as fh:
            open_rows = list(csv.DictReader(fh))
        self.assertTrue(open_rows)
        self.assertTrue(all(row["status"] == "OPEN" for row in open_rows))
        with (self.root / mod.R56_15_LEDGER).open(encoding="utf-8") as fh:
            legacy_rows = list(csv.DictReader(fh))
        self.assertEqual(legacy_rows, [])

    def test_repeated_cycle_dedups_open_symbols_and_does_not_duplicate_positions(self) -> None:
        first = mod.main(["--overwrite-output", "--once", "--local-public-fallback"])
        open_count_first = first["open_observation_count"]
        second = mod.main(["--once", "--local-public-fallback"])
        self.assertTrue(second["r56_15_r2_passed"])
        self.assertEqual(second["open_observation_count"], open_count_first)
        self.assertEqual(second["closed_observation_count"], 0)
        self.assertGreater(second["deduped_signal_count_this_cycle"], 0)
        with (self.root / mod.R56_15_R2_OPEN_OBSERVATIONS).open(encoding="utf-8") as fh:
            open_rows = list(csv.DictReader(fh))
        keys = {(row["edge_id"], row["symbol"]) for row in open_rows}
        self.assertEqual(len(keys), len(open_rows))

    def test_later_price_move_closes_with_real_exit_not_equal_entry(self) -> None:
        snap1 = self.root / "snapshot1.csv"
        snap2 = self.root / "snapshot2.csv"
        self._write_snapshot(
            snap1,
            [
                {"symbol": "ADAUSDT", "price": "0.2000", "change_pct_24h": "2.0", "quote_volume": "100000000"},
                {"symbol": "ETHUSDT", "price": "2000", "change_pct_24h": "1.5", "quote_volume": "200000000"},
            ],
        )
        self._write_snapshot(
            snap2,
            [
                {"symbol": "ADAUSDT", "price": "0.1900", "change_pct_24h": "2.1", "quote_volume": "100000000"},
                {"symbol": "ETHUSDT", "price": "1900", "change_pct_24h": "1.6", "quote_volume": "200000000"},
            ],
        )
        first = mod.main(["--overwrite-output", "--once", "--market-snapshot-csv", str(snap1)])
        self.assertGreater(first["open_observation_count"], 0)
        second = mod.main(["--once", "--market-snapshot-csv", str(snap2), "--take-profit-r", "0.10"])
        self.assertGreater(second["closed_observation_count_this_cycle"], 0)
        self.assertGreater(second["closed_observation_count"], 0)
        self.assertGreater(second["portfolio_net_r_total"], 0.0)
        with (self.root / mod.R56_15_R2_CLOSED_OBSERVATIONS).open(encoding="utf-8") as fh:
            closed_rows = list(csv.DictReader(fh))
        self.assertTrue(closed_rows)
        self.assertTrue(any(row["entry_price"] != row["exit_price"] for row in closed_rows))
        self.assertTrue(all(row["outcome"].startswith("PAPER_OBSERVATION_CLOSED_") for row in closed_rows))
        with (self.root / mod.R56_15_LEDGER).open(encoding="utf-8") as fh:
            legacy_rows = list(csv.DictReader(fh))
        self.assertEqual(len(legacy_rows), len(closed_rows))

    def test_same_cycle_cross_edge_symbol_lock_prevents_double_counting(self) -> None:
        report = mod.main(["--overwrite-output", "--once", "--local-public-fallback"])
        self.assertTrue(report["same_cycle_cross_edge_symbol_lock_created"])
        with (self.root / mod.R56_15_R2_OPEN_OBSERVATIONS).open(encoding="utf-8") as fh:
            open_rows = list(csv.DictReader(fh))
        symbols = [row["symbol"] for row in open_rows]
        self.assertEqual(len(symbols), len(set(symbols)))

    def test_missing_pilot_source_blocks(self) -> None:
        (self.root / mod.R56_15_REPORT).unlink()
        (self.root / mod.R56_15_DASHBOARD_STATUS).unlink()
        report = mod.main(["--overwrite-output", "--once", "--local-public-fallback"])
        self.assertFalse(report["r56_15_r2_passed"])
        self.assertIn("SOURCE_R56_15_STATE_NOT_LOADED", report["blocker_summary"])

    def test_runtime_loop_module_has_main(self) -> None:
        from runtime import paper_signal_lifecycle_dedup_r56_15_r2 as runtime_mod
        self.assertTrue(callable(runtime_mod.main))


if __name__ == "__main__":
    unittest.main()
