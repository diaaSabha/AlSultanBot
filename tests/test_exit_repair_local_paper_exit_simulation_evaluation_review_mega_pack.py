from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.exit_repair_local_paper_exit_simulation_evaluation_review_mega_pack import (
    run_default_exit_repair_local_paper_exit_simulation_evaluation_review_mega_pack,
    run_exit_repair_local_paper_exit_simulation_evaluation_review_mega_pack,
)
from tools.audit_step_r13_36_local_paper_exit_simulation_evaluation import run_audit


class ExitRepairLocalPaperExitSimulationEvaluationReviewMegaPackTests(unittest.TestCase):
    def _write_source(self, root: Path):
        dry = root / "dry"
        contract = root / "contract"
        dry.mkdir()
        contract.mkdir()
        (dry / "exit_repair_simulated_close_fill_dry_run_review_report.json").write_text(json.dumps({
            "exit_repair_simulated_close_fill_dry_run_decision": "EXIT_REPAIR_SIMULATED_CLOSE_FILL_DRY_RUN_READY_FOR_LOCAL_PAPER_EXIT_SIMULATION_EVALUATION_REVIEW",
            "simulated_close_fill_total_net_pnl_usd": 30.3001626,
            "simulated_close_fill_delta_total_usd": 36.529924,
        }), encoding="utf-8")
        (dry / "exit_repair_simulated_close_fill_dry_run_summary.json").write_text(json.dumps({
            "repaired_shadow_total_net_pnl_usd": 30.5265626,
            "simulated_close_fill_total_net_pnl_usd": 30.3001626,
            "simulated_close_fill_delta_total_usd": 36.529924,
            "simulated_fee_slippage_total_usd": 0.234,
        }), encoding="utf-8")
        (contract / "exit_repair_local_paper_exit_simulation_contract_review_report.json").write_text(json.dumps({
            "exit_repair_local_paper_exit_simulation_contract_decision": "EXIT_REPAIR_LOCAL_PAPER_EXIT_SIMULATION_CONTRACT_READY_FOR_SIMULATED_CLOSE_FILL_DRY_RUN_REVIEW",
        }), encoding="utf-8")
        fills = []
        pnl = []
        risk = []
        no_order = []
        for i in range(120):
            is_warning = i < 36
            sim = -0.10 if is_warning else 0.3973
            original = sim - 0.25
            fill_id = f"SIM-{i}"
            fills.append({
                "simulated_fill_id": fill_id,
                "target_candidate_id": "COMBINED_BALANCED_BREATHING_ROOM",
                "evidence_classification": "WARNING_EVIDENCE" if is_warning else "PASS_EVIDENCE",
                "original_exit_net_pnl_usd": str(original),
                "repaired_shadow_net_pnl_usd": str(sim),
                "simulated_close_fill_net_pnl_usd": str(sim),
                "simulated_close_fill_delta_usd": "0.25",
                "simulated_fee_slippage_usd": "0.0" if is_warning else "0.0027",
                "local_simulation_only": "True",
            })
            pnl.append({"simulated_fill_id": fill_id, "pnl_reconciliation_passed": "True"})
            risk.append({"simulated_fill_id": fill_id, "risk_envelope_passed": "True"})
            no_order.append({"simulated_fill_id": fill_id, "no_order_audit_passed": "True"})
        with (dry / "exit_repair_simulated_close_fill_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(fills[0].keys()))
            writer.writeheader()
            writer.writerows(fills)
        for filename, rows in [
            ("exit_repair_simulated_close_pnl_reconciliation.csv", pnl),
            ("exit_repair_risk_envelope_readback.csv", risk),
            ("exit_repair_no_order_audit.csv", no_order),
        ]:
            with (dry / filename).open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)
        return dry, contract

    def test_evaluation_passes_with_dry_run_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dry, contract = self._write_source(root)
            report = run_exit_repair_local_paper_exit_simulation_evaluation_review_mega_pack(
                dry_run_dir=dry,
                contract_dir=contract,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["local_paper_exit_simulation_evaluation_review_passed"], report)
            self.assertEqual(report["target_candidate_id"], "COMBINED_BALANCED_BREATHING_ROOM")
            self.assertEqual(report["evaluation_record_count"], 120)
            self.assertEqual(report["warning_evidence_share_percent"], 30.0)
            self.assertEqual(report["blocked_evidence_count"], 0)
            self.assertGreater(report["simulated_close_fill_total_net_pnl_usd"], 0.0)
            self.assertGreater(report["global_cost_efficiency_percent"], 95.0)
            self.assertEqual(report["integrity_pass_percent"], 100.0)
            self.assertTrue(report["next_controlled_paper_lifecycle_shadow_review_allowed"])
            self.assertFalse(report["next_runtime_exit_logic_change_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_exit_repair_local_paper_exit_simulation_evaluation_review_mega_pack(
                dry_run_dir=root / "missing_dry",
                contract_dir=root / "missing_contract",
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["local_paper_exit_simulation_evaluation_review_passed"])
            self.assertIn("SOURCE_DRY_RUN_REPORT_MISSING", report["blocker_summary"])

    def test_no_runtime_or_order_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dry, contract = self._write_source(root)
            report = run_exit_repair_local_paper_exit_simulation_evaluation_review_mega_pack(
                dry_run_dir=dry,
                contract_dir=contract,
                output_dir=root / "out",
                overwrite=True,
            )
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
        self.assertTrue(callable(run_default_exit_repair_local_paper_exit_simulation_evaluation_review_mega_pack))


if __name__ == "__main__":
    unittest.main()
