from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.exit_repair_simulated_close_fill_dry_run_review_mega_pack import (
    run_default_exit_repair_simulated_close_fill_dry_run_review_mega_pack,
    run_exit_repair_simulated_close_fill_dry_run_review_mega_pack,
)
from tools.audit_step_r13_35_simulated_close_fill_dry_run import run_audit


class ExitRepairSimulatedCloseFillDryRunReviewMegaPackTests(unittest.TestCase):
    def _write_source(self, root: Path):
        contract = root / "contract"
        warning = root / "warning"
        contract.mkdir()
        warning.mkdir()
        (contract / "exit_repair_local_paper_exit_simulation_contract_review_report.json").write_text(json.dumps({
            "exit_repair_local_paper_exit_simulation_contract_decision": "EXIT_REPAIR_LOCAL_PAPER_EXIT_SIMULATION_CONTRACT_READY_FOR_SIMULATED_CLOSE_FILL_DRY_RUN_REVIEW",
        }), encoding="utf-8")
        (contract / "exit_repair_local_paper_exit_simulation_contract_spec.json").write_text(json.dumps({
            "contract_id": "LOCAL-PAPER-EXIT-SIM-CONTRACT-R13-34-COMBINED-BALANCED-BREATHING-ROOM",
            "candidate_id": "COMBINED_BALANCED_BREATHING_ROOM",
        }), encoding="utf-8")
        (warning / "exit_repair_lifecycle_shadow_warning_separated_rerun_report.json").write_text(json.dumps({
            "exit_repair_lifecycle_shadow_warning_separated_rerun_decision": "EXIT_REPAIR_LIFECYCLE_SHADOW_WARNING_SEPARATED_RERUN_READY_FOR_CONTROLLED_PAPER_MODE_READINESS_REVIEW",
        }), encoding="utf-8")
        rows = []
        for i in range(120):
            is_warning = i < 36
            repaired = -0.10 if is_warning else 0.40
            original = repaired - 0.25
            rows.append({
                "rerun_record_id": f"RERUN-{i}",
                "paper_exit_decision_id": f"EXIT-{i}",
                "symbol": ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"][i % 4],
                "timeframe": "15m" if i % 2 == 0 else "1h",
                "market_state": "BREAKOUT_EXPANSION" if i % 3 else "RANGE_MEAN_REVERSION",
                "target_candidate_id": "COMBINED_BALANCED_BREATHING_ROOM",
                "evidence_classification": "WARNING_EVIDENCE" if is_warning else "PASS_EVIDENCE",
                "original_exit_net_pnl_usd": str(original),
                "repaired_shadow_net_pnl_usd": str(repaired),
                "shadow_delta_net_pnl_usd": "0.25",
            })
        with (warning / "exit_repair_warning_separated_lifecycle_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return contract, warning

    def test_dry_run_passes_with_contract_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            contract, warning = self._write_source(root)
            report = run_exit_repair_simulated_close_fill_dry_run_review_mega_pack(
                contract_dir=contract,
                warning_rerun_dir=warning,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["simulated_close_fill_dry_run_review_passed"], report)
            self.assertEqual(report["target_candidate_id"], "COMBINED_BALANCED_BREATHING_ROOM")
            self.assertEqual(report["simulated_close_fill_count"], 120)
            self.assertEqual(report["pass_evidence_simulated_fill_count"], 84)
            self.assertEqual(report["warning_evidence_simulated_fill_count"], 36)
            self.assertEqual(report["blocked_evidence_simulated_fill_count"], 0)
            self.assertGreater(report["simulated_close_fill_total_net_pnl_usd"], 0.0)
            self.assertEqual(report["pnl_reconciliation_pass_percent"], 100.0)
            self.assertEqual(report["risk_envelope_pass_percent"], 100.0)
            self.assertEqual(report["no_order_audit_pass_percent"], 100.0)
            self.assertTrue(report["next_local_paper_exit_simulation_evaluation_review_allowed"])
            self.assertFalse(report["next_runtime_exit_logic_change_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_exit_repair_simulated_close_fill_dry_run_review_mega_pack(
                contract_dir=root / "missing_contract",
                warning_rerun_dir=root / "missing_warning",
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["simulated_close_fill_dry_run_review_passed"])
            self.assertIn("SOURCE_CONTRACT_REPORT_MISSING", report["blocker_summary"])

    def test_no_runtime_or_order_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            contract, warning = self._write_source(root)
            report = run_exit_repair_simulated_close_fill_dry_run_review_mega_pack(
                contract_dir=contract,
                warning_rerun_dir=warning,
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
        self.assertTrue(callable(run_default_exit_repair_simulated_close_fill_dry_run_review_mega_pack))


if __name__ == "__main__":
    unittest.main()
