from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.exit_repair_controlled_paper_mode_readiness_review_mega_pack import (
    run_default_exit_repair_controlled_paper_mode_readiness_review_mega_pack,
    run_exit_repair_controlled_paper_mode_readiness_review_mega_pack,
)
from tools.audit_step_r13_33_controlled_paper_readiness import run_audit


class ExitRepairControlledPaperModeReadinessReviewMegaPackTests(unittest.TestCase):
    def _write_source(self, root: Path):
        warning = root / "warning"
        freeze = root / "freeze"
        bridge = root / "bridge"
        warning.mkdir()
        freeze.mkdir()
        bridge.mkdir()

        (warning / "exit_repair_lifecycle_shadow_warning_separated_rerun_report.json").write_text(json.dumps({
            "exit_repair_lifecycle_shadow_warning_separated_rerun_decision": "EXIT_REPAIR_LIFECYCLE_SHADOW_WARNING_SEPARATED_RERUN_READY_FOR_CONTROLLED_PAPER_MODE_READINESS_REVIEW",
            "warning_separated_record_count": 120,
            "pass_evidence_count": 84,
            "warning_evidence_count": 36,
            "blocked_evidence_count": 0,
            "false_improvement_percent": 30.0,
            "readiness_bucket_count": 14,
            "readonly_guard_pass_percent": 100.0,
            "no_influence_guard_pass_percent": 100.0,
            "paper_close_order_created": False,
            "real_order_request_created": False,
            "runtime_publish_allowed": False,
            "config_write_allowed": False,
        }), encoding="utf-8")
        (warning / "exit_repair_warning_separated_evidence_summary.json").write_text(json.dumps({
            "record_count": 120,
            "pass_evidence_count": 84,
            "warning_evidence_count": 36,
            "blocked_evidence_count": 0,
        }), encoding="utf-8")
        with (warning / "exit_repair_warning_separated_attribution_buckets.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["bucket_id", "readiness_evidence_allowed"])
            writer.writeheader()
            writer.writerow({"bucket_id": "B1", "readiness_evidence_allowed": "True"})
        (freeze / "exit_repair_contract_freeze_report.json").write_text(json.dumps({
            "exit_repair_contract_freeze_decision": "EXIT_REPAIR_CONTRACT_FREEZE_READY_FOR_SHADOW_REPLAY_CONTRACT_VALIDATION",
        }), encoding="utf-8")
        (freeze / "exit_repair_frozen_contract_spec.json").write_text(json.dumps({
            "contract_id": "EXIT-REPAIR-CONTRACT-R13-30-R6-COMBINED-BALANCED-BREATHING-ROOM",
            "candidate_id": "COMBINED_BALANCED_BREATHING_ROOM",
            "activation_state": {
                "runtime_exit_logic_change_allowed": False,
                "paper_close_order_allowed": False,
                "real_order_allowed": False,
            },
        }), encoding="utf-8")
        (bridge / "exit_repair_virtual_trader_readonly_bridge_report.json").write_text(json.dumps({
            "exit_repair_virtual_trader_readonly_bridge_decision": "EXIT_REPAIR_VIRTUAL_TRADER_READONLY_BRIDGE_READY_FOR_OBSERVATION_ONLY_INTEGRATION_REVIEW",
        }), encoding="utf-8")
        return warning, freeze, bridge

    def test_readiness_review_passes_with_warning_rerun_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            warning, freeze, bridge = self._write_source(root)
            report = run_exit_repair_controlled_paper_mode_readiness_review_mega_pack(
                warning_rerun_dir=warning,
                contract_freeze_dir=freeze,
                bridge_dir=bridge,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["controlled_paper_mode_readiness_review_passed"], report)
            self.assertEqual(report["target_candidate_id"], "COMBINED_BALANCED_BREATHING_ROOM")
            self.assertTrue(report["readiness_marker_created"])
            self.assertEqual(report["readiness_checklist_critical_fail_count"], 0)
            self.assertEqual(report["readiness_checklist_high_fail_count"], 0)
            self.assertEqual(report["contract_boundary_pass_percent"], 100.0)
            self.assertTrue(report["next_local_paper_exit_simulation_contract_review_allowed"])
            self.assertFalse(report["next_controlled_paper_close_simulation_allowed"])
            self.assertFalse(report["next_runtime_exit_logic_change_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_exit_repair_controlled_paper_mode_readiness_review_mega_pack(
                warning_rerun_dir=root / "missing_warning",
                contract_freeze_dir=root / "missing_freeze",
                bridge_dir=root / "missing_bridge",
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["controlled_paper_mode_readiness_review_passed"])
            self.assertIn("SOURCE_WARNING_SEPARATED_RERUN_REPORT_MISSING", report["blocker_summary"])

    def test_no_runtime_or_order_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            warning, freeze, bridge = self._write_source(root)
            report = run_exit_repair_controlled_paper_mode_readiness_review_mega_pack(
                warning_rerun_dir=warning,
                contract_freeze_dir=freeze,
                bridge_dir=bridge,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["paper_mode_activation_allowed"])
            self.assertFalse(report["controlled_paper_close_simulation_allowed_now"])
            self.assertFalse(report["paper_close_order_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["private_endpoint_used"])
            self.assertFalse(report["signed_request_used"])
            self.assertFalse(report["order_endpoint_used"])
            self.assertFalse(report["runtime_publish_allowed"])
            self.assertFalse(report["config_write_allowed"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_exit_repair_controlled_paper_mode_readiness_review_mega_pack))


if __name__ == "__main__":
    unittest.main()
