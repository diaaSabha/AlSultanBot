from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.exit_repair_contract_freeze_review import (
    run_default_exit_repair_contract_freeze_review,
    run_exit_repair_contract_freeze_review,
)
from tools.audit_step_r13_30_r6_contract_freeze import run_audit


class ExitRepairContractFreezeReviewTests(unittest.TestCase):
    def _write_source(self, root: Path):
        mc = root / "mc"
        pre = root / "pre"
        sim = root / "sim"
        mc.mkdir()
        pre.mkdir()
        sim.mkdir()
        (mc / "exit_repair_limited_monte_carlo_walk_forward_report.json").write_text(json.dumps({
            "exit_repair_limited_monte_carlo_walk_forward_decision": "EXIT_REPAIR_LIMITED_MONTE_CARLO_WALK_FORWARD_READY_FOR_EXIT_REPAIR_CONTRACT_FREEZE_REVIEW",
            "exit_repair_limited_monte_carlo_walk_forward_passed": True,
            "target_candidate_id": "COMBINED_BALANCED_BREATHING_ROOM",
            "target_net_pnl_usd": 30.5,
            "target_profit_factor": 1.57,
            "target_average_net_bps": 6.36,
            "target_average_r": 0.254,
            "target_win_rate_percent": 70.0,
            "mc_pass_share_percent": 100.0,
            "mc_positive_share_percent": 100.0,
            "mc_decision_flip_percent": 0.0,
            "walk_forward_window_count": 6,
            "wf_pass_share_percent": 100.0,
            "wf_positive_share_percent": 100.0,
            "wf_top_window_pnl_concentration_percent": 11.4,
            "runtime_publish_allowed": False,
            "config_write_allowed": False,
        }), encoding="utf-8")
        (pre / "exit_repair_robustness_precheck_report.json").write_text(json.dumps({
            "exit_repair_robustness_precheck_decision": "EXIT_REPAIR_ROBUSTNESS_PRECHECK_READY_FOR_LIMITED_MONTE_CARLO_WALK_FORWARD_REVIEW",
            "version": "pre-test",
        }), encoding="utf-8")
        (sim / "exit_logic_repair_candidate_simulation_report.json").write_text(json.dumps({
            "exit_logic_repair_candidate_simulation_decision": "EXIT_LOGIC_REPAIR_CANDIDATE_SIMULATION_READY_FOR_ROBUSTNESS_PRECHECK_REVIEW",
        }), encoding="utf-8")

        for name in [
            "exit_repair_limited_monte_carlo_runs.csv",
            "exit_repair_limited_walk_forward_windows.csv",
            "exit_repair_limited_stability_summary.csv",
            "exit_repair_limited_mc_wf_gates.csv",
        ]:
            with (mc / name).open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=["id", "value"])
                writer.writeheader()
                writer.writerow({"id": "one", "value": "1"})
        return mc, pre, sim

    def test_contract_freeze_passes_with_mc_wf_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mc, pre, sim = self._write_source(root)
            report = run_exit_repair_contract_freeze_review(
                mc_wf_dir=mc,
                precheck_dir=pre,
                simulation_dir=sim,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["exit_repair_contract_freeze_passed"], report)
            self.assertEqual(report["target_candidate_id"], "COMBINED_BALANCED_BREATHING_ROOM")
            self.assertTrue(report["frozen_contract_spec_created"])
            self.assertEqual(report["frozen_artifact_count"], 5)
            self.assertTrue(report["frozen_artifact_integrity_passed"])
            self.assertTrue(report["official_status_marker_created"])
            self.assertTrue(report["next_shadow_replay_contract_validation_allowed"])
            self.assertFalse(report["next_runtime_exit_logic_change_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_exit_repair_contract_freeze_review(
                mc_wf_dir=root / "missing",
                precheck_dir=root / "missing_pre",
                simulation_dir=root / "missing_sim",
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["exit_repair_contract_freeze_passed"])
            self.assertIn("SOURCE_LIMITED_MC_WF_REPORT_MISSING", report["blocker_summary"])

    def test_no_runtime_or_order_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mc, pre, sim = self._write_source(root)
            report = run_exit_repair_contract_freeze_review(
                mc_wf_dir=mc,
                precheck_dir=pre,
                simulation_dir=sim,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["paper_close_order_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["runtime_publish_allowed"])
            self.assertFalse(report["config_write_allowed"])
            self.assertFalse(report["runtime_exit_logic_change_applied"])
            self.assertFalse(report["parameter_change_applied"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_exit_repair_contract_freeze_review))


if __name__ == "__main__":
    unittest.main()
