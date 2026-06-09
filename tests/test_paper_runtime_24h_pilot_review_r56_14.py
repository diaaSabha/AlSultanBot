from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from research.paper_runtime_24h_pilot_review_r56_14 import (
    MEMORY_DIR,
    R56_12_13_REPORT,
    R56_12_13_START_CONTRACT,
    R56_12_13_SAFETY_POLICY,
    R56_12_13_SAFETY_SNAPSHOT,
    R56_12_13_LEDGER_CONTRACT,
    R56_12_13_DASHBOARD,
    OUT_REPORT,
    OUT_CONTRACT,
    OUT_HEARTBEAT,
    run_paper_runtime_24h_pilot_review,
)
from runtime.paper_runtime_24h_pilot_harness_r56_14 import load_24h_pilot_contract


class R5614PaperRuntime24hPilotReviewTests(unittest.TestCase):
    def _root(self) -> Path:
        td = tempfile.TemporaryDirectory()
        root = Path(td.name)
        self.addCleanup(td.cleanup)
        (root / MEMORY_DIR).mkdir(parents=True, exist_ok=True)
        return root

    def _write_json(self, root: Path, rel: Path, payload: dict) -> None:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload), encoding="utf-8")

    def _write_good_sources(self, root: Path) -> None:
        self._write_json(root, R56_12_13_REPORT, {
            "r56_12_13_passed": True,
            "controlled_paper_start_review_passed": True,
            "safety_monitor_ready": True,
            "paper_ledger_writer_ready": True,
            "kill_switch_armed": True,
            "paper_runtime_started": False,
            "runner_execution_started": False,
            "network_used": False,
        })
        self._write_json(root, R56_12_13_START_CONTRACT, {
            "paper_runtime_started": False,
            "runner_execution_started": False,
            "paper_order_request_created": False,
            "real_order_request_created": False,
        })
        self._write_json(root, R56_12_13_SAFETY_POLICY, {"kill_switch_required": True})
        self._write_json(root, R56_12_13_SAFETY_SNAPSHOT, {"safety_monitor_ready": True, "kill_switch_armed": True})
        self._write_json(root, R56_12_13_LEDGER_CONTRACT, {"paper_ledger_only": True, "executable_order_output_allowed": False})
        self._write_json(root, R56_12_13_DASHBOARD, {"safety_monitor_ready": True})

    def test_passes_with_valid_r56_12_13_sources(self):
        root = self._root()
        self._write_good_sources(root)
        report = run_paper_runtime_24h_pilot_review(root=root, overwrite_output=True)
        self.assertTrue(report["r56_14_passed"])
        self.assertEqual(report["r56_14_decision"], "PAPER_RUNTIME_24H_PILOT_REVIEW_READY_FOR_MANUAL_PILOT_NO_AUTO_START")
        self.assertTrue(report["pilot_manual_start_ready"])
        self.assertTrue(report["pilot_manual_start_allowed"])
        self.assertEqual(report["pilot_duration_hours"], 24)
        self.assertFalse(report["paper_runtime_started"])
        self.assertFalse(report["pilot_runtime_started"])
        self.assertFalse(report["runner_execution_started"])
        self.assertFalse(report["paper_order_request_created"])
        self.assertTrue((root / OUT_REPORT).exists())
        self.assertTrue((root / OUT_CONTRACT).exists())
        self.assertTrue((root / OUT_HEARTBEAT).exists())

    def test_missing_r56_12_13_report_blocks(self):
        root = self._root()
        report = run_paper_runtime_24h_pilot_review(root=root, overwrite_output=True)
        self.assertFalse(report["r56_14_passed"])
        self.assertIn("SOURCE_R56_12_13_REPORT_MISSING", report["blocker_summary"])
        self.assertFalse(report["paper_runtime_started"])

    def test_failed_source_report_blocks(self):
        root = self._root()
        self._write_good_sources(root)
        self._write_json(root, R56_12_13_REPORT, {
            "r56_12_13_passed": False,
            "controlled_paper_start_review_passed": False,
            "safety_monitor_ready": True,
            "paper_ledger_writer_ready": True,
            "kill_switch_armed": True,
            "paper_runtime_started": False,
            "runner_execution_started": False,
            "network_used": False,
        })
        report = run_paper_runtime_24h_pilot_review(root=root, overwrite_output=True)
        self.assertFalse(report["r56_14_passed"])
        self.assertIn("SOURCE_R56_12_13_NOT_PASSED", report["blocker_summary"])

    def test_safety_monitor_not_ready_blocks(self):
        root = self._root()
        self._write_good_sources(root)
        self._write_json(root, R56_12_13_REPORT, {
            "r56_12_13_passed": True,
            "controlled_paper_start_review_passed": True,
            "safety_monitor_ready": False,
            "paper_ledger_writer_ready": True,
            "kill_switch_armed": True,
            "paper_runtime_started": False,
            "runner_execution_started": False,
            "network_used": False,
        })
        report = run_paper_runtime_24h_pilot_review(root=root, overwrite_output=True)
        self.assertFalse(report["r56_14_passed"])
        self.assertIn("SAFETY_MONITOR_NOT_READY", report["blocker_summary"])

    def test_unsafe_ledger_contract_blocks(self):
        root = self._root()
        self._write_good_sources(root)
        self._write_json(root, R56_12_13_LEDGER_CONTRACT, {"paper_ledger_only": False, "executable_order_output_allowed": True})
        report = run_paper_runtime_24h_pilot_review(root=root, overwrite_output=True)
        self.assertFalse(report["r56_14_passed"])
        self.assertIn("SOURCE_LEDGER_CONTRACT_UNSAFE", report["blocker_summary"])

    def test_harness_loader_never_starts_runtime(self):
        root = self._root()
        self._write_good_sources(root)
        run_paper_runtime_24h_pilot_review(root=root, overwrite_output=True)
        contract = load_24h_pilot_contract(root)
        self.assertTrue(contract["contract_loaded"])
        self.assertFalse(contract["paper_runtime_started"])
        self.assertFalse(contract["pilot_runtime_started"])
        self.assertFalse(contract["runner_execution_started"])
        self.assertFalse(contract["paper_order_request_created"])
        self.assertFalse(contract["real_order_request_created"])
        self.assertFalse(contract["live_trading"])
        self.assertFalse(contract["network_used"])


if __name__ == "__main__":
    unittest.main()
