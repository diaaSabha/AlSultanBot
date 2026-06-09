from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from research.exit_repair_paperbroker_shadow_close_contract_review_mega_pack import (
    run_default_exit_repair_paperbroker_shadow_close_contract_review_mega_pack,
    run_exit_repair_paperbroker_shadow_close_contract_review_mega_pack,
)
from tools.audit_step_r13_38_paperbroker_shadow_close_contract import run_audit


class ExitRepairPaperBrokerShadowCloseContractReviewMegaPackTests(unittest.TestCase):
    def _write_source(self, root: Path):
        lifecycle = root / "lifecycle"
        evaluation = root / "evaluation"
        contract = root / "contract"
        lifecycle.mkdir()
        evaluation.mkdir()
        contract.mkdir()
        (lifecycle / "exit_repair_controlled_paper_lifecycle_shadow_review_report.json").write_text(json.dumps({
            "exit_repair_controlled_paper_lifecycle_shadow_decision": "EXIT_REPAIR_CONTROLLED_PAPER_LIFECYCLE_SHADOW_READY_FOR_PAPERBROKER_SHADOW_CLOSE_CONTRACT_REVIEW",
            "lifecycle_shadow_record_count": 120,
            "lifecycle_shadow_total_net_pnl_usd": 30.3001626,
            "lifecycle_shadow_delta_total_usd": 36.529924,
            "warning_evidence_share_percent": 30.0,
            "blocked_evidence_lifecycle_shadow_count": 0,
        }), encoding="utf-8")
        (lifecycle / "exit_repair_controlled_paper_lifecycle_shadow_summary.json").write_text(json.dumps({
            "lifecycle_shadow_record_count": 120,
        }), encoding="utf-8")
        (evaluation / "exit_repair_local_paper_exit_simulation_evaluation_review_report.json").write_text(json.dumps({
            "exit_repair_local_paper_exit_simulation_evaluation_decision": "EXIT_REPAIR_LOCAL_PAPER_EXIT_SIMULATION_EVALUATION_READY_FOR_CONTROLLED_PAPER_LIFECYCLE_SHADOW_REVIEW",
        }), encoding="utf-8")
        (contract / "exit_repair_local_paper_exit_simulation_contract_review_report.json").write_text(json.dumps({
            "exit_repair_local_paper_exit_simulation_contract_decision": "EXIT_REPAIR_LOCAL_PAPER_EXIT_SIMULATION_CONTRACT_READY_FOR_SIMULATED_CLOSE_FILL_DRY_RUN_REVIEW",
        }), encoding="utf-8")
        return lifecycle, evaluation, contract

    def test_shadow_close_contract_passes_with_lifecycle_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lifecycle, evaluation, contract = self._write_source(root)
            report = run_exit_repair_paperbroker_shadow_close_contract_review_mega_pack(
                lifecycle_shadow_dir=lifecycle,
                evaluation_dir=evaluation,
                contract_dir=contract,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["paperbroker_shadow_close_contract_review_passed"], report)
            self.assertEqual(report["target_candidate_id"], "COMBINED_BALANCED_BREATHING_ROOM")
            self.assertTrue(report["paperbroker_shadow_close_contract_spec_created"])
            self.assertEqual(report["contract_component_pass_percent"], 100.0)
            self.assertEqual(report["request_schema_pass_percent"], 100.0)
            self.assertEqual(report["shadow_close_boundary_pass_percent"], 100.0)
            self.assertEqual(report["readback_requirement_pass_percent"], 100.0)
            self.assertEqual(report["governance_lock_pass_percent"], 100.0)
            self.assertTrue(report["next_shadow_close_dry_run_readback_review_allowed"])
            self.assertFalse(report["next_paperbroker_shadow_close_execution_allowed"])
            self.assertFalse(report["next_runtime_exit_logic_change_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_exit_repair_paperbroker_shadow_close_contract_review_mega_pack(
                lifecycle_shadow_dir=root / "missing_lifecycle",
                evaluation_dir=root / "missing_evaluation",
                contract_dir=root / "missing_contract",
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["paperbroker_shadow_close_contract_review_passed"])
            self.assertIn("SOURCE_LIFECYCLE_SHADOW_REPORT_MISSING", report["blocker_summary"])

    def test_no_runtime_or_order_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lifecycle, evaluation, contract = self._write_source(root)
            report = run_exit_repair_paperbroker_shadow_close_contract_review_mega_pack(
                lifecycle_shadow_dir=lifecycle,
                evaluation_dir=evaluation,
                contract_dir=contract,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["paperbroker_shadow_close_executed_now"])
            self.assertFalse(report["paperbroker_shadow_close_allowed_now"])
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
        self.assertTrue(callable(run_default_exit_repair_paperbroker_shadow_close_contract_review_mega_pack))


if __name__ == "__main__":
    unittest.main()
