from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from data.operations_cycle_inspector_r58_1_r5 import main


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields: list[str] = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


class OperationsCycleInspectorR58R5Tests(unittest.TestCase):
    def make_fixture(self, root: Path) -> tuple[Path, Path, Path]:
        source = root / "latest"
        r4 = root / "r4"
        out = root / "out"
        write_json(source / "latest_runtime_status.json", {
            "r58_1_r4_runtime_status": "RUNNING_LEGACY_OBSERVATION_HEARTBEAT_ACTIVE",
            "paper_only": True,
            "public_data_only": True,
            "live_public_market_data_used": True,
            "private_endpoint_used": False,
            "signed_request_used": False,
            "order_endpoint_used": False,
            "real_order_submitted": False,
            "live_trading": False,
            "accounting_invariant_passed": True,
            "heartbeat_count": 3,
            "last_heartbeat_cycle": 3,
            "last_heartbeat_state": "ACTIVE",
            "last_heartbeat_utc": "2999-01-01T00:00:00+00:00",
        })
        write_json(source / "latest_supervised_heartbeat.json", {
            "heartbeat_state": "ACTIVE",
            "cycle_id": 3,
            "timestamp_utc": "2999-01-01T00:00:00+00:00",
            "runner_status": "RUNNING_LEGACY_OBSERVATION_HEARTBEAT_ACTIVE",
            "paper_only": True,
            "public_data_only": True,
            "network_used": True,
        })
        write_csv(source / "latest_portfolio_pnl_timeseries.csv", [
            {"cycle_id": 1, "timestamp_utc": "2999-01-01T00:00:00+00:00", "open_observation_count": 4, "closed_observation_count": 0, "open_paper_pnl_usd": 0, "closed_paper_pnl_usd": 0, "total_public_price_pnl_usd": 0, "return_on_allocated_percent": 0, "paper_order_request_created": False, "real_order_request_created": False},
            {"cycle_id": 2, "timestamp_utc": "2999-01-01T00:01:00+00:00", "open_observation_count": 4, "closed_observation_count": 2, "open_paper_pnl_usd": 0, "closed_paper_pnl_usd": 0.2, "total_public_price_pnl_usd": 0.2, "return_on_allocated_percent": 0.04, "paper_order_request_created": False, "real_order_request_created": False},
            {"cycle_id": 3, "timestamp_utc": "2999-01-01T00:02:00+00:00", "open_observation_count": 4, "closed_observation_count": 4, "open_paper_pnl_usd": 0, "closed_paper_pnl_usd": 0.1, "total_public_price_pnl_usd": 0.1, "return_on_allocated_percent": 0.02, "paper_order_request_created": False, "real_order_request_created": False},
        ])
        write_csv(source / "latest_closed_observations.csv", [
            {"observation_id": "O1", "edge_id": "Edge #1", "symbol": "BTCUSDT", "direction": "LONG", "entry_cycle": 1, "exit_cycle": 2, "closed_paper_pnl_usd": 0.3, "net_r": 0.2, "win": True, "loss": False, "paper_order_request_created": False, "real_order_request_created": False},
            {"observation_id": "O2", "edge_id": "Edge #2", "symbol": "ETHUSDT", "direction": "SHORT", "entry_cycle": 1, "exit_cycle": 2, "closed_paper_pnl_usd": -0.1, "net_r": -0.05, "win": False, "loss": True, "paper_order_request_created": False, "real_order_request_created": False},
            {"observation_id": "O3", "edge_id": "Edge #3", "symbol": "SOLUSDT", "direction": "LONG", "entry_cycle": 2, "exit_cycle": 3, "closed_paper_pnl_usd": 0.2, "net_r": 0.1, "win": True, "loss": False, "paper_order_request_created": False, "real_order_request_created": False},
            {"observation_id": "O4", "edge_id": "Edge #1", "symbol": "BNBUSDT", "direction": "LONG", "entry_cycle": 2, "exit_cycle": 3, "closed_paper_pnl_usd": -0.3, "net_r": -0.2, "win": False, "loss": True, "paper_order_request_created": False, "real_order_request_created": False},
        ])
        write_csv(source / "latest_open_observations.csv", [
            {"observation_id": "O5", "edge_id": "Edge #1", "symbol": "BTCUSDT", "direction": "LONG", "entry_cycle": 3, "entry_price": 100, "applied_budget_usd": 125, "paper_order_request_created": False, "real_order_request_created": False},
        ])
        write_csv(source / "latest_public_fetch_manifest.csv", [
            {"cycle_id": 2, "symbol": "BTCUSDT", "route": "public", "status": "OK", "price": 100, "error": ""},
            {"cycle_id": 3, "symbol": "ETHUSDT", "route": "public", "status": "OK", "price": 50, "error": ""},
        ])
        return source, r4, out

    def test_last_cycles_inspection_writes_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, r4, out = self.make_fixture(Path(tmp))
            summary = main(["--source-dir", str(source), "--r4-output-dir", str(r4), "--output-dir", str(out), "--last-cycles", "2", "--write-html", "--overwrite"])
            self.assertTrue(summary["r58_1_r5_passed"])
            self.assertEqual(summary["selected_from_cycle"], 2)
            self.assertEqual(summary["selected_to_cycle"], 3)
            self.assertEqual(summary["selected_closed_observation_count"], 4)
            self.assertTrue((out / "r58_1_r5_operations_inspection_summary.json").exists())
            self.assertTrue((out / "r58_1_r5_selected_cycle_summary.csv").exists())
            self.assertTrue((out / "operations_inspection_dashboard.html").exists())

    def test_cycle_range_filter(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, r4, out = self.make_fixture(Path(tmp))
            summary = main(["--source-dir", str(source), "--r4-output-dir", str(r4), "--output-dir", str(out), "--from-cycle", "3", "--to-cycle", "3", "--overwrite"])
            self.assertEqual(summary["selected_cycle_row_count"], 1)
            self.assertEqual(summary["selected_closed_observation_count"], 2)
            self.assertEqual(summary["selected_metrics"]["wins"], 1)
            self.assertEqual(summary["selected_metrics"]["losses"], 1)

    def test_detects_accounting_problem(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, r4, out = self.make_fixture(Path(tmp))
            with (source / "latest_portfolio_pnl_timeseries.csv").open("r", encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            rows[-1]["total_public_price_pnl_usd"] = "999"
            write_csv(source / "latest_portfolio_pnl_timeseries.csv", rows)
            summary = main(["--source-dir", str(source), "--r4-output-dir", str(r4), "--output-dir", str(out), "--overwrite"])
            self.assertFalse(summary["r58_1_r5_passed"])
            self.assertIn("ACCOUNTING_INVARIANT_FAILED", summary["warnings"])

    def test_detects_execution_lock_violation(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, r4, out = self.make_fixture(Path(tmp))
            runtime = json.loads((source / "latest_runtime_status.json").read_text(encoding="utf-8"))
            runtime["order_endpoint_used"] = True
            write_json(source / "latest_runtime_status.json", runtime)
            summary = main(["--source-dir", str(source), "--r4-output-dir", str(r4), "--output-dir", str(out), "--overwrite"])
            self.assertFalse(summary["r58_1_r5_passed"])
            self.assertIn("EXECUTION_LOCK_VIOLATION", summary["warnings"])


if __name__ == "__main__":
    unittest.main()
