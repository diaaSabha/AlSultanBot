from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.exit_repair_controlled_paper_lifecycle_shadow_review_mega_pack import (
    run_default_exit_repair_controlled_paper_lifecycle_shadow_review_mega_pack,
    run_exit_repair_controlled_paper_lifecycle_shadow_review_mega_pack,
)
from tools.audit_step_r13_37_controlled_paper_lifecycle_shadow import run_audit


class ExitRepairControlledPaperLifecycleShadowReviewMegaPackTests(unittest.TestCase):
    def _write_source(self, root: Path):
        eval_dir = root / "evaluation"
        dry_dir = root / "dry"
        contract_dir = root / "contract"
        eval_dir.mkdir()
        dry_dir.mkdir()
        contract_dir.mkdir()
        (eval_dir / "exit_repair_local_paper_exit_simulation_evaluation_review_report.json").write_text(json.dumps({
            "exit_repair_local_paper_exit_simulation_evaluation_decision": "EXIT_REPAIR_LOCAL_PAPER_EXIT_SIMULATION_EVALUATION_READY_FOR_CONTROLLED_PAPER_LIFECYCLE_SHADOW_REVIEW",
        }), encoding="utf-8")
        (eval_dir / "exit_repair_local_paper_exit_simulation_evaluation_summary.json").write_text(json.dumps({
            "simulated_close_fill_total_net_pnl_usd": 30.3001626,
            "simulated_close_fill_delta_total_usd": 36.529924,
            "global_cost_efficiency_percent": 99.2334544735,
        }), encoding="utf-8")
        (dry_dir / "exit_repair_simulated_close_fill_dry_run_review_report.json").write_text(json.dumps({
            "exit_repair_simulated_close_fill_dry_run_decision": "EXIT_REPAIR_SIMULATED_CLOSE_FILL_DRY_RUN_READY_FOR_LOCAL_PAPER_EXIT_SIMULATION_EVALUATION_REVIEW",
        }), encoding="utf-8")
        (contract_dir / "exit_repair_local_paper_exit_simulation_contract_review_report.json").write_text(json.dumps({
            "exit_repair_local_paper_exit_simulation_contract_decision": "EXIT_REPAIR_LOCAL_PAPER_EXIT_SIMULATION_CONTRACT_READY_FOR_SIMULATED_CLOSE_FILL_DRY_RUN_REVIEW",
        }), encoding="utf-8")
        fills = []
        for i in range(120):
            is_warning = i < 36
            net = -0.10 if is_warning else 0.40357336
            original = net - 0.304416
            fills.append({
                "simulated_fill_id": f"SIM-{i}",
                "paper_exit_decision_id": f"EXIT-{i}",
                "symbol": ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"][i % 4],
                "timeframe": "15m" if i % 2 == 0 else "1h",
                "market_state": "BREAKOUT_EXPANSION" if i % 3 else "RANGE_MEAN_REVERSION",
                "target_candidate_id": "COMBINED_BALANCED_BREATHING_ROOM",
                "evidence_classification": "WARNING_EVIDENCE" if is_warning else "PASS_EVIDENCE",
                "original_exit_net_pnl_usd": str(original),
                "simulated_close_fill_net_pnl_usd": str(net),
                "simulated_close_fill_delta_usd": "0.304416",
            })
        with (dry_dir / "exit_repair_simulated_close_fill_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(fills[0].keys()))
            writer.writeheader()
            writer.writerows(fills)
        return eval_dir, dry_dir, contract_dir

    def test_lifecycle_shadow_passes_with_evaluation_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            eval_dir, dry_dir, contract_dir = self._write_source(root)
            report = run_exit_repair_controlled_paper_lifecycle_shadow_review_mega_pack(
                evaluation_dir=eval_dir,
                dry_run_dir=dry_dir,
                contract_dir=contract_dir,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["controlled_paper_lifecycle_shadow_review_passed"], report)
            self.assertEqual(report["target_candidate_id"], "COMBINED_BALANCED_BREATHING_ROOM")
            self.assertEqual(report["lifecycle_shadow_record_count"], 120)
            self.assertEqual(report["pass_evidence_lifecycle_shadow_count"], 84)
            self.assertEqual(report["warning_evidence_lifecycle_shadow_count"], 36)
            self.assertEqual(report["blocked_evidence_lifecycle_shadow_count"], 0)
            self.assertEqual(report["warning_evidence_share_percent"], 30.0)
            self.assertGreater(report["lifecycle_shadow_total_net_pnl_usd"], 0.0)
            self.assertGreater(report["lifecycle_shadow_delta_total_usd"], 0.0)
            self.assertEqual(report["lifecycle_readback_pass_percent"], 100.0)
            self.assertEqual(report["governance_audit_pass_percent"], 100.0)
            self.assertTrue(report["next_paperbroker_shadow_close_contract_review_allowed"])
            self.assertFalse(report["next_runtime_exit_logic_change_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_exit_repair_controlled_paper_lifecycle_shadow_review_mega_pack(
                evaluation_dir=root / "missing_eval",
                dry_run_dir=root / "missing_dry",
                contract_dir=root / "missing_contract",
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["controlled_paper_lifecycle_shadow_review_passed"])
            self.assertIn("SOURCE_EVALUATION_REPORT_MISSING", report["blocker_summary"])

    def test_no_runtime_or_order_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            eval_dir, dry_dir, contract_dir = self._write_source(root)
            report = run_exit_repair_controlled_paper_lifecycle_shadow_review_mega_pack(
                evaluation_dir=eval_dir,
                dry_run_dir=dry_dir,
                contract_dir=contract_dir,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["paper_lifecycle_runtime_enabled"])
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
        self.assertTrue(callable(run_default_exit_repair_controlled_paper_lifecycle_shadow_review_mega_pack))


if __name__ == "__main__":
    unittest.main()
