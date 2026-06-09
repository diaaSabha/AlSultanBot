from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.local_read_only_paper_runner_dry_run_r56_11 import (
    R56_11_DASHBOARD_STATUS,
    R56_11_DRY_RUN_LEDGER,
    R56_11_HEALTH_SNAPSHOT,
    R56_11_REPORT,
    run_local_read_only_paper_runner_dry_run_review,
)


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


class LocalReadOnlyPaperRunnerDryRunR56Tests(unittest.TestCase):
    def make_ready_sources(self, root: Path) -> None:
        write_json(root / "r56_6_portfolio_manifest.json", {
            "edge_count": 2,
            "portfolio_kelly_fraction": 0.03259594,
            "max_concurrent_positions": 2,
            "quarter_kelly_applied": True,
        })
        write_json(root / "r56_10_report.json", {
            "r56_10_passed": True,
            "source_edge_count": 2,
            "operator_approval_valid": True,
            "paper_runtime_manual_start_allowed": True,
            "local_read_only_paper_runner_bootstrap_ready": True,
            "paper_runtime_started": False,
            "paper_runtime_autostart_enabled": False,
            "runner_execution_started": False,
            "paper_only": True,
            "real_credentials_loaded": False,
            "api_key_required": False,
            "private_endpoint_used": False,
            "signed_request_used": False,
            "order_endpoint_used": False,
            "paper_order_request_created": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "live_trading": False,
            "network_used": False,
        })
        write_json(root / "r56_10_local_read_only_runner_bootstrap_contract.json", {
            "local_input_allowed": True,
            "public_input_allowed": True,
            "public_network_requests_executed": False,
            "manual_start_required": True,
            "paper_runtime_started": False,
            "paper_runtime_autostart_enabled": False,
            "runner_execution_started": False,
        })
        write_json(root / "r56_10_runner_bootstrap_manifest.json", {
            "operator_approval_valid": True,
            "local_read_only_paper_runner_bootstrap_ready": True,
            "paper_runtime_started": False,
            "runner_execution_started": False,
        })
        write_json(root / "r56_10_dashboard_status.json", {
            "local_read_only_paper_runner_bootstrap_ready": True,
            "paper_runtime_started": False,
            "runner_execution_started": False,
        })

    def test_ready_sources_pass_dry_run_without_starting_runtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "memory" / "auto_edge_discovery_engine_r56"
            self.make_ready_sources(root)
            report = run_local_read_only_paper_runner_dry_run_review(input_dir=root, output_dir=root, overwrite_output=True)
            self.assertTrue(report["r56_11_passed"])
            self.assertTrue(report["dry_run_review_executed"])
            self.assertTrue(report["dry_run_review_passed"])
            self.assertFalse(report["paper_runtime_started"])
            self.assertFalse(report["paper_runtime_autostart_enabled"])
            self.assertFalse(report["runner_execution_started"])
            self.assertFalse(report["paper_order_request_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertTrue((root / R56_11_REPORT).exists())
            self.assertTrue((root / R56_11_DRY_RUN_LEDGER).exists())
            self.assertTrue((root / R56_11_HEALTH_SNAPSHOT).exists())

    def test_missing_r56_10_holds_dry_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "memory" / "auto_edge_discovery_engine_r56"
            root.mkdir(parents=True)
            report = run_local_read_only_paper_runner_dry_run_review(input_dir=root, output_dir=root, overwrite_output=True)
            self.assertFalse(report["r56_11_passed"])
            self.assertIn("SOURCE_R56_10_REPORT_LOADED", report["blocker_summary"])
            self.assertFalse(report["paper_runtime_started"])
            self.assertFalse(report["paper_order_request_created"])

    def test_local_ledgers_are_normalized_and_metrics_are_computed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "memory" / "auto_edge_discovery_engine_r56"
            edge1 = Path(tmp) / "edge1.csv"
            edge2 = Path(tmp) / "edge2.csv"
            self.make_ready_sources(root)
            write_csv(edge1, [
                {"time": "2026-01-01T00:00:00Z", "symbol": "BTCUSDT", "direction": "SHORT", "entry": "100", "exit": "98", "net_r": "1.25"},
                {"time": "2026-01-01T01:00:00Z", "symbol": "ETHUSDT", "direction": "SHORT", "entry": "100", "exit": "101", "net_r": "-0.50"},
            ])
            write_csv(edge2, [
                {"time": "2026-01-01T02:00:00Z", "symbol": "SOLUSDT", "direction": "SHORT", "entry": "100", "exit": "96", "net_r": "2.00"},
            ])
            report = run_local_read_only_paper_runner_dry_run_review(
                input_dir=root,
                output_dir=root,
                edge1_ledger=edge1,
                edge2_ledger=edge2,
                overwrite_output=True,
            )
            self.assertTrue(report["r56_11_passed"])
            self.assertEqual(report["total_signal_count"], 3)
            self.assertEqual(report["edge1_signal_count"], 2)
            self.assertEqual(report["edge2_signal_count"], 1)
            self.assertAlmostEqual(report["portfolio_net_r_total"], 2.75)
            self.assertAlmostEqual(report["portfolio_win_rate_percent"], 66.666667)

    def test_empty_ledgers_are_safe_pending_state_when_sources_are_ready(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "memory" / "auto_edge_discovery_engine_r56"
            self.make_ready_sources(root)
            report = run_local_read_only_paper_runner_dry_run_review(input_dir=root, output_dir=root, overwrite_output=True)
            self.assertTrue(report["r56_11_passed"])
            self.assertEqual(report["total_signal_count"], 0)
            self.assertIsNone(report["portfolio_win_rate_percent"])
            self.assertEqual(report["portfolio_net_r_total"], 0.0)

    def test_dashboard_status_and_boundary_flags_remain_safe(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "memory" / "auto_edge_discovery_engine_r56"
            self.make_ready_sources(root)
            report = run_local_read_only_paper_runner_dry_run_review(input_dir=root, output_dir=root, overwrite_output=True)
            status = json.loads((root / R56_11_DASHBOARD_STATUS).read_text(encoding="utf-8"))
            self.assertTrue(status["dry_run_review_executed"])
            self.assertTrue(status["dry_run_review_passed"])
            self.assertFalse(status["paper_runtime_started"])
            self.assertFalse(status["runner_execution_started"])
            for key in [
                "real_credentials_loaded",
                "api_key_required",
                "private_endpoint_used",
                "signed_request_used",
                "order_endpoint_used",
                "paper_order_request_created",
                "real_order_request_created",
                "real_order_submitted",
                "live_trading",
                "network_used",
                "runtime_publish_allowed",
                "config_write_allowed",
            ]:
                self.assertFalse(report[key], key)

    def test_overwrite_protection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "memory" / "auto_edge_discovery_engine_r56"
            self.make_ready_sources(root)
            run_local_read_only_paper_runner_dry_run_review(input_dir=root, output_dir=root, overwrite_output=True)
            with self.assertRaises(FileExistsError):
                run_local_read_only_paper_runner_dry_run_review(input_dir=root, output_dir=root, overwrite_output=False)


if __name__ == "__main__":
    unittest.main()
