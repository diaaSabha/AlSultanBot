from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from research.operator_approved_limited_controlled_paper_mode_start_review_dry_runtime_switch_pack import (
    run_default_operator_approved_limited_controlled_paper_mode_start_review_dry_runtime_switch_pack,
    run_operator_approved_limited_controlled_paper_mode_start_review_dry_runtime_switch_pack,
)
from tools.audit_step_r14_4_operator_approved_start_review import run_audit


class OperatorApprovedLimitedControlledPaperModeStartReviewDryRuntimeSwitchPackTests(unittest.TestCase):
    def _write_source(self, root: Path):
        pilot = root / "pilot"
        ready = root / "ready"
        pilot.mkdir()
        ready.mkdir()
        (pilot / "limited_controlled_paper_mode_pilot_contract_operator_approval_report.json").write_text(json.dumps({
            "limited_controlled_paper_mode_pilot_contract_decision": "LIMITED_CONTROLLED_PAPER_MODE_PILOT_CONTRACT_READY_FOR_OPERATOR_APPROVED_PILOT_START_REVIEW",
            "go_no_go_marker": "READY_FOR_OPERATOR_APPROVED_PILOT_START_REVIEW",
            "source_draft_count": 84,
            "source_total_dry_notional_usd": 8400.0,
            "source_max_observed_dry_leverage": 1.0,
            "max_pilot_paper_positions": 3,
            "max_pilot_close_drafts": 84,
            "daily_loss_guard_usd": 150.0,
            "exposure_cap_usd": 8400.0,
            "max_pilot_leverage": 1.0,
        }), encoding="utf-8")
        (ready / "no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_report.json").write_text(json.dumps({
            "no_submit_dry_readback_activation_readiness_decision": "NO_SUBMIT_DRY_READBACK_READY_FOR_LIMITED_CONTROLLED_PAPER_MODE_PILOT_REVIEW",
            "source_draft_count": 84,
            "total_dry_notional_usd": 8400.0,
            "max_observed_dry_leverage": 1.0,
        }), encoding="utf-8")
        return pilot, ready

    def test_start_review_passes_with_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pilot, ready = self._write_source(root)
            report = run_operator_approved_limited_controlled_paper_mode_start_review_dry_runtime_switch_pack(
                pilot_contract_dir=pilot,
                readiness_dir=ready,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["operator_approved_start_review_passed"], report)
            self.assertEqual(report["target_candidate_id"], "COMBINED_BALANCED_BREATHING_ROOM")
            self.assertEqual(report["source_draft_count"], 84)
            self.assertEqual(report["operator_approval_review_pass_percent"], 100.0)
            self.assertEqual(report["operator_approval_granted_for_runtime_start_now_count"], 0)
            self.assertEqual(report["dry_runtime_switch_pass_percent"], 100.0)
            self.assertEqual(report["dry_runtime_switch_applied_count"], 0)
            self.assertEqual(report["pilot_start_boundary_pass_percent"], 100.0)
            self.assertEqual(report["submit_boundary_pass_percent"], 100.0)
            self.assertEqual(report["submit_allowed_now_count"], 0)
            self.assertEqual(report["kill_switch_armed_pass_percent"], 100.0)
            self.assertEqual(report["rollback_armed_pass_percent"], 100.0)
            self.assertEqual(report["governance_audit_pass_percent"], 100.0)
            self.assertTrue(report["next_limited_controlled_paper_mode_start_package_review_allowed"])
            self.assertFalse(report["next_limited_controlled_paper_mode_start_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_operator_approved_limited_controlled_paper_mode_start_review_dry_runtime_switch_pack(
                pilot_contract_dir=root / "missing_pilot",
                readiness_dir=root / "missing_ready",
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["operator_approved_start_review_passed"])
            self.assertIn("SOURCE_R14_3_PILOT_CONTRACT_REPORT_MISSING", report["blocker_summary"])

    def test_no_runtime_or_order_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pilot, ready = self._write_source(root)
            report = run_operator_approved_limited_controlled_paper_mode_start_review_dry_runtime_switch_pack(
                pilot_contract_dir=pilot,
                readiness_dir=ready,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["operator_approval_granted_for_runtime_start_now"])
            self.assertFalse(report["pilot_start_requested_now"])
            self.assertFalse(report["limited_controlled_paper_mode_started"])
            self.assertFalse(report["paper_lifecycle_runtime_enabled"])
            self.assertFalse(report["paper_mode_activation_allowed_now"])
            self.assertFalse(report["dry_runtime_switch_applied_to_runtime"])
            self.assertFalse(report["paper_close_order_submitted"])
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
        self.assertTrue(callable(run_default_operator_approved_limited_controlled_paper_mode_start_review_dry_runtime_switch_pack))


if __name__ == "__main__":
    unittest.main()
