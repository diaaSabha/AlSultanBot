from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.controlled_paper_runtime_start_safety_monitor_r56_12_13 import (
    MEMORY_DIR,
    R55_EDGE1_LEDGER,
    R56_11_REPORT,
    R56_6_TTL,
    OUT_REPORT,
    OUT_SAFETY_POLICY,
    OUT_SAFETY_SNAPSHOT,
    run_controlled_paper_runtime_start_safety_monitor,
)


class R561213ControlledPaperRuntimeSafetyMonitorTests(unittest.TestCase):
    def _root(self):
        td = tempfile.TemporaryDirectory()
        root = Path(td.name)
        self.addCleanup(td.cleanup)
        (root / MEMORY_DIR).mkdir(parents=True, exist_ok=True)
        return root

    def _write_json(self, root: Path, rel: Path, payload: dict) -> None:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload), encoding="utf-8")

    def _write_csv(self, root: Path, rel: Path, rows: list[dict], fieldnames: list[str]) -> None:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    def _write_good_source(self, root: Path) -> None:
        self._write_json(root, R56_11_REPORT, {
            "r56_11_passed": True,
            "dry_run_review_passed": True,
            "local_read_only_paper_runner_bootstrap_ready": True,
            "operator_approval_valid": True,
        })
        self._write_csv(root, R56_6_TTL, [
            {"edge_id": "EDGE_1_R55_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT", "alpha_remaining_percent": "88"},
            {"edge_id": "EDGE_2_R56_ADX_ATR_FUNDING_HIGH_SHORT", "alpha_remaining_percent": "91"},
        ], ["edge_id", "alpha_remaining_percent"])

    def test_passes_with_valid_r56_11_source_and_no_signals(self):
        root = self._root()
        self._write_good_source(root)
        report = run_controlled_paper_runtime_start_safety_monitor(root=root, overwrite_output=True)
        self.assertTrue(report["r56_12_13_passed"])
        self.assertTrue(report["controlled_paper_start_review_passed"])
        self.assertTrue(report["safety_monitor_ready"])
        self.assertTrue(report["kill_switch_armed"])
        self.assertFalse(report["paper_runtime_started"])
        self.assertFalse(report["runner_execution_started"])
        self.assertFalse(report["paper_order_request_created"])
        self.assertEqual(report["next_step_allowed"], "PAPER_RUNTIME_24H_PILOT_REVIEW_NO_REAL_ORDERS")
        self.assertTrue((root / OUT_REPORT).exists())
        self.assertTrue((root / OUT_SAFETY_POLICY).exists())
        self.assertTrue((root / OUT_SAFETY_SNAPSHOT).exists())

    def test_missing_source_blocks_start_review(self):
        root = self._root()
        report = run_controlled_paper_runtime_start_safety_monitor(root=root, overwrite_output=True)
        self.assertFalse(report["r56_12_13_passed"])
        self.assertIn("SOURCE_R56_11_REPORT_MISSING", report["blocker_summary"])
        self.assertFalse(report["paper_runtime_started"])

    def test_edge_loss_halt_blocks_even_when_source_is_valid(self):
        root = self._root()
        self._write_good_source(root)
        rows = []
        for i in range(8):
            rows.append({"time": str(i), "symbol": "BTCUSDT", "direction": "SHORT", "short_net_r": "-1", "outcome": "LOSS"})
        self._write_csv(root, R55_EDGE1_LEDGER, rows, ["time", "symbol", "direction", "short_net_r", "outcome"])
        report = run_controlled_paper_runtime_start_safety_monitor(root=root, overwrite_output=True)
        self.assertFalse(report["r56_12_13_passed"])
        self.assertEqual(report["edge_1_safety_status"], "HALT")
        self.assertIn("EDGE_1_SAFETY_MONITOR_HALT", report["blocker_summary"])

    def test_ttl_deprecated_blocks_edge_2(self):
        root = self._root()
        self._write_json(root, R56_11_REPORT, {
            "r56_11_passed": True,
            "dry_run_review_passed": True,
            "local_read_only_paper_runner_bootstrap_ready": True,
            "operator_approval_valid": True,
        })
        self._write_csv(root, R56_6_TTL, [
            {"edge_id": "EDGE_1_R55_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT", "alpha_remaining_percent": "90"},
            {"edge_id": "EDGE_2_R56_ADX_ATR_FUNDING_HIGH_SHORT", "alpha_remaining_percent": "39"},
        ], ["edge_id", "alpha_remaining_percent"])
        report = run_controlled_paper_runtime_start_safety_monitor(root=root, overwrite_output=True)
        self.assertFalse(report["r56_12_13_passed"])
        self.assertEqual(report["edge_2_safety_status"], "HALT")
        self.assertIn("EDGE_2_SAFETY_MONITOR_HALT", report["blocker_summary"])

    def test_outputs_keep_all_execution_boundaries_false(self):
        root = self._root()
        self._write_good_source(root)
        report = run_controlled_paper_runtime_start_safety_monitor(root=root, overwrite_output=True)
        boundary_fields = [
            "real_credentials_loaded", "api_key_required", "private_endpoint_used", "signed_request_used",
            "order_endpoint_used", "paper_order_request_created", "real_order_request_created",
            "real_order_submitted", "live_trading", "network_used", "runtime_publish_allowed", "config_write_allowed",
        ]
        for field in boundary_fields:
            self.assertFalse(report[field], field)

    def test_written_dashboard_status_matches_pass_state(self):
        root = self._root()
        self._write_good_source(root)
        report = run_controlled_paper_runtime_start_safety_monitor(root=root, overwrite_output=True)
        dashboard = json.loads((root / MEMORY_DIR / "r56_12_13_dashboard_status.json").read_text(encoding="utf-8"))
        self.assertEqual(dashboard["controlled_paper_start_review_passed"], report["controlled_paper_start_review_passed"])
        self.assertFalse(dashboard["paper_runtime_started"])
        self.assertFalse(dashboard["runner_execution_started"])


if __name__ == "__main__":
    unittest.main()
