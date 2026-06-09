from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from research.limited_controlled_paper_mode_pilot_contract_operator_approval_pack import (
    run_default_limited_controlled_paper_mode_pilot_contract_operator_approval_pack,
    run_limited_controlled_paper_mode_pilot_contract_operator_approval_pack,
)
from tools.audit_step_r14_3_limited_paper_pilot_contract import run_audit


class LimitedControlledPaperModePilotContractOperatorApprovalPackTests(unittest.TestCase):
    def _write_source(self, root: Path):
        readiness = root / "readiness"
        construction = root / "construction"
        readiness.mkdir()
        construction.mkdir()
        (readiness / "no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_report.json").write_text(json.dumps({
            "no_submit_dry_readback_activation_readiness_decision": "NO_SUBMIT_DRY_READBACK_READY_FOR_LIMITED_CONTROLLED_PAPER_MODE_PILOT_REVIEW",
            "readiness_marker": "READY_FOR_LIMITED_CONTROLLED_PAPER_MODE_PILOT_REVIEW",
            "source_draft_count": 84,
            "total_dry_notional_usd": 8400.0,
            "max_observed_dry_leverage": 1.0,
        }), encoding="utf-8")
        (construction / "controlled_paper_close_order_construction_safety_envelope_report.json").write_text(json.dumps({
            "controlled_paper_close_order_construction_decision": "CONTROLLED_PAPER_CLOSE_ORDER_CONSTRUCTION_SAFETY_ENVELOPE_READY_FOR_NO_SUBMIT_DRY_READBACK_REVIEW",
        }), encoding="utf-8")
        return readiness, construction

    def test_pilot_contract_passes_with_readiness_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            readiness, construction = self._write_source(root)
            report = run_limited_controlled_paper_mode_pilot_contract_operator_approval_pack(
                readiness_dir=readiness,
                construction_dir=construction,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["limited_controlled_paper_mode_pilot_contract_passed"], report)
            self.assertEqual(report["target_candidate_id"], "COMBINED_BALANCED_BREATHING_ROOM")
            self.assertEqual(report["source_draft_count"], 84)
            self.assertEqual(report["pilot_contract_component_pass_percent"], 100.0)
            self.assertEqual(report["pilot_scope_pass_percent"], 100.0)
            self.assertEqual(report["operator_gate_pass_percent"], 100.0)
            self.assertEqual(report["operator_approval_granted_now_count"], 0)
            self.assertEqual(report["runtime_boundary_pass_percent"], 100.0)
            self.assertEqual(report["kill_switch_rollback_pass_percent"], 100.0)
            self.assertEqual(report["governance_lock_pass_percent"], 100.0)
            self.assertEqual(report["go_no_go_marker"], "READY_FOR_OPERATOR_APPROVED_PILOT_START_REVIEW")
            self.assertTrue(report["next_operator_approved_pilot_start_review_allowed"])
            self.assertFalse(report["next_limited_controlled_paper_mode_start_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_limited_controlled_paper_mode_pilot_contract_operator_approval_pack(
                readiness_dir=root / "missing_readiness",
                construction_dir=root / "missing_construction",
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["limited_controlled_paper_mode_pilot_contract_passed"])
            self.assertIn("SOURCE_R14_2_READINESS_REPORT_MISSING", report["blocker_summary"])

    def test_no_runtime_or_order_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            readiness, construction = self._write_source(root)
            report = run_limited_controlled_paper_mode_pilot_contract_operator_approval_pack(
                readiness_dir=readiness,
                construction_dir=construction,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["operator_approval_granted_now"])
            self.assertFalse(report["pilot_start_requested_now"])
            self.assertFalse(report["limited_controlled_paper_mode_started"])
            self.assertFalse(report["paper_lifecycle_runtime_enabled"])
            self.assertFalse(report["paper_mode_activation_allowed_now"])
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
        self.assertTrue(callable(run_default_limited_controlled_paper_mode_pilot_contract_operator_approval_pack))


if __name__ == "__main__":
    unittest.main()
