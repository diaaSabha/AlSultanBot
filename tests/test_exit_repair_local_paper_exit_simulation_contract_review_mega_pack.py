from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from research.exit_repair_local_paper_exit_simulation_contract_review_mega_pack import (
    run_default_exit_repair_local_paper_exit_simulation_contract_review_mega_pack,
    run_exit_repair_local_paper_exit_simulation_contract_review_mega_pack,
)
from tools.audit_step_r13_34_local_paper_exit_simulation_contract import run_audit


class ExitRepairLocalPaperExitSimulationContractReviewMegaPackTests(unittest.TestCase):
    def _write_source(self, root: Path):
        readiness = root / "readiness"
        warning = root / "warning"
        freeze = root / "freeze"
        readiness.mkdir()
        warning.mkdir()
        freeze.mkdir()

        (readiness / "exit_repair_controlled_paper_mode_readiness_review_report.json").write_text(json.dumps({
            "exit_repair_controlled_paper_mode_readiness_decision": "EXIT_REPAIR_CONTROLLED_PAPER_MODE_READINESS_READY_FOR_LOCAL_PAPER_EXIT_SIMULATION_CONTRACT_REVIEW",
        }), encoding="utf-8")
        (readiness / "exit_repair_controlled_paper_mode_readiness_marker.json").write_text(json.dumps({
            "readiness_marker_type": "LOCAL_PAPER_EXIT_SIMULATION_CONTRACT_REVIEW_ONLY",
        }), encoding="utf-8")
        (warning / "exit_repair_lifecycle_shadow_warning_separated_rerun_report.json").write_text(json.dumps({
            "exit_repair_lifecycle_shadow_warning_separated_rerun_decision": "EXIT_REPAIR_LIFECYCLE_SHADOW_WARNING_SEPARATED_RERUN_READY_FOR_CONTROLLED_PAPER_MODE_READINESS_REVIEW",
            "pass_evidence_count": 84,
            "warning_evidence_count": 36,
            "blocked_evidence_count": 0,
        }), encoding="utf-8")
        (freeze / "exit_repair_frozen_contract_spec.json").write_text(json.dumps({
            "contract_id": "EXIT-REPAIR-CONTRACT-R13-30-R6-COMBINED-BALANCED-BREATHING-ROOM",
            "candidate_id": "COMBINED_BALANCED_BREATHING_ROOM",
        }), encoding="utf-8")
        return readiness, warning, freeze

    def test_contract_review_passes_with_readiness_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            readiness, warning, freeze = self._write_source(root)
            report = run_exit_repair_local_paper_exit_simulation_contract_review_mega_pack(
                readiness_dir=readiness,
                warning_rerun_dir=warning,
                contract_freeze_dir=freeze,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["local_paper_exit_simulation_contract_review_passed"], report)
            self.assertEqual(report["target_candidate_id"], "COMBINED_BALANCED_BREATHING_ROOM")
            self.assertTrue(report["local_simulation_contract_spec_created"])
            self.assertEqual(report["simulation_contract_component_pass_percent"], 100.0)
            self.assertEqual(report["close_fill_boundary_pass_percent"], 100.0)
            self.assertEqual(report["readback_requirement_pass_percent"], 100.0)
            self.assertEqual(report["risk_envelope_constraint_pass_percent"], 100.0)
            self.assertTrue(report["next_simulated_close_fill_dry_run_review_allowed"])
            self.assertFalse(report["next_local_paper_exit_simulation_execution_allowed"])
            self.assertFalse(report["next_runtime_exit_logic_change_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_exit_repair_local_paper_exit_simulation_contract_review_mega_pack(
                readiness_dir=root / "missing_readiness",
                warning_rerun_dir=root / "missing_warning",
                contract_freeze_dir=root / "missing_freeze",
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["local_paper_exit_simulation_contract_review_passed"])
            self.assertIn("SOURCE_READINESS_REPORT_MISSING", report["blocker_summary"])

    def test_no_runtime_or_order_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            readiness, warning, freeze = self._write_source(root)
            report = run_exit_repair_local_paper_exit_simulation_contract_review_mega_pack(
                readiness_dir=readiness,
                warning_rerun_dir=warning,
                contract_freeze_dir=freeze,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["simulation_executed_now"])
            self.assertFalse(report["paper_close_fill_simulated_now"])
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
        self.assertTrue(callable(run_default_exit_repair_local_paper_exit_simulation_contract_review_mega_pack))


if __name__ == "__main__":
    unittest.main()
