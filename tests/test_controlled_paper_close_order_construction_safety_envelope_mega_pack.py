from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.controlled_paper_close_order_construction_safety_envelope_mega_pack import (
    run_default_controlled_paper_close_order_construction_safety_envelope_mega_pack,
    run_controlled_paper_close_order_construction_safety_envelope_mega_pack,
)
from tools.audit_step_r14_1_controlled_paper_close_construction import run_audit


class ControlledPaperCloseOrderConstructionSafetyEnvelopeMegaPackTests(unittest.TestCase):
    def _write_source(self, root: Path):
        contract = root / "contract"
        lifecycle = root / "lifecycle"
        contract.mkdir()
        lifecycle.mkdir()
        (contract / "exit_repair_paperbroker_shadow_close_contract_review_report.json").write_text(json.dumps({
            "exit_repair_paperbroker_shadow_close_contract_decision": "EXIT_REPAIR_PAPERBROKER_SHADOW_CLOSE_CONTRACT_READY_FOR_SHADOW_CLOSE_DRY_RUN_READBACK_REVIEW",
        }), encoding="utf-8")
        (contract / "exit_repair_paperbroker_shadow_close_contract_spec.json").write_text(json.dumps({
            "contract_id": "PAPERBROKER-SHADOW-CLOSE-CONTRACT-R13-38-COMBINED-BALANCED-BREATHING-ROOM",
        }), encoding="utf-8")
        rows = []
        for i in range(120):
            evidence = "WARNING_EVIDENCE" if i < 36 else "PASS_EVIDENCE"
            rows.append({
                "lifecycle_shadow_id": f"LIFE-{i}",
                "simulated_fill_id": f"SIM-{i}",
                "paper_exit_decision_id": f"EXIT-{i}",
                "symbol": ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"][i % 4],
                "timeframe": "15m" if i % 2 == 0 else "1h",
                "market_state": "BREAKOUT_EXPANSION",
                "target_candidate_id": "COMBINED_BALANCED_BREATHING_ROOM",
                "evidence_classification": evidence,
                "simulated_close_fill_net_pnl_usd": "-0.10" if evidence == "WARNING_EVIDENCE" else "0.40357336",
                "simulated_close_fill_delta_usd": "0.304416",
            })
        with (lifecycle / "exit_repair_controlled_lifecycle_shadow_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return contract, lifecycle

    def test_construction_passes_with_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            contract, lifecycle = self._write_source(root)
            report = run_controlled_paper_close_order_construction_safety_envelope_mega_pack(
                shadow_close_contract_dir=contract,
                lifecycle_shadow_dir=lifecycle,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["controlled_paper_close_order_construction_safety_envelope_passed"], report)
            self.assertEqual(report["target_candidate_id"], "COMBINED_BALANCED_BREATHING_ROOM")
            self.assertEqual(report["source_lifecycle_shadow_record_count"], 120)
            self.assertEqual(report["source_pass_evidence_count"], 84)
            self.assertEqual(report["source_warning_evidence_count"], 36)
            self.assertEqual(report["paper_close_draft_construction_count"], 84)
            self.assertEqual(report["warning_evidence_constructed_count"], 0)
            self.assertEqual(report["blocked_evidence_constructed_count"], 0)
            self.assertEqual(report["safety_envelope_pass_percent"], 100.0)
            self.assertEqual(report["risk_approval_contract_pass_percent"], 100.0)
            self.assertEqual(report["no_submit_readback_pass_percent"], 100.0)
            self.assertEqual(report["governance_audit_pass_percent"], 100.0)
            self.assertTrue(report["next_no_submit_dry_readback_review_allowed"])
            self.assertFalse(report["next_paper_close_order_submit_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_controlled_paper_close_order_construction_safety_envelope_mega_pack(
                shadow_close_contract_dir=root / "missing_contract",
                lifecycle_shadow_dir=root / "missing_lifecycle",
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["controlled_paper_close_order_construction_safety_envelope_passed"])
            self.assertIn("SOURCE_SHADOW_CLOSE_CONTRACT_REPORT_MISSING", report["blocker_summary"])

    def test_no_runtime_or_order_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            contract, lifecycle = self._write_source(root)
            report = run_controlled_paper_close_order_construction_safety_envelope_mega_pack(
                shadow_close_contract_dir=contract,
                lifecycle_shadow_dir=lifecycle,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["paper_close_order_draft_constructed_local_only"])
            self.assertFalse(report["paper_close_order_created"])
            self.assertFalse(report["paper_close_order_submitted"])
            self.assertFalse(report["paper_close_order_sent_to_broker"])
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
        self.assertTrue(callable(run_default_controlled_paper_close_order_construction_safety_envelope_mega_pack))


if __name__ == "__main__":
    unittest.main()
