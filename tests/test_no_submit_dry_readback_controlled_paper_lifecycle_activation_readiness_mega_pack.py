from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_mega_pack import (
    run_default_no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_mega_pack,
    run_no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_mega_pack,
)
from tools.audit_step_r14_2_no_submit_activation_readiness import run_audit


class NoSubmitDryReadbackControlledPaperLifecycleActivationReadinessMegaPackTests(unittest.TestCase):
    def _write_source(self, root: Path):
        construction = root / "construction"
        construction.mkdir()
        (construction / "controlled_paper_close_order_construction_safety_envelope_report.json").write_text(json.dumps({
            "controlled_paper_close_order_construction_decision": "CONTROLLED_PAPER_CLOSE_ORDER_CONSTRUCTION_SAFETY_ENVELOPE_READY_FOR_NO_SUBMIT_DRY_READBACK_REVIEW",
            "paper_close_draft_construction_count": 84,
            "warning_evidence_constructed_count": 0,
            "blocked_evidence_constructed_count": 0,
        }), encoding="utf-8")
        (construction / "controlled_paper_close_construction_safety_summary.json").write_text(json.dumps({
            "paper_close_draft_construction_count": 84,
        }), encoding="utf-8")
        rows = []
        for i in range(84):
            rows.append({
                "draft_id": f"DRAFT-{i}",
                "symbol": ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"][i % 4],
                "timeframe": "15m" if i % 2 == 0 else "1h",
                "evidence_classification": "PASS_EVIDENCE",
                "target_candidate_id": "COMBINED_BALANCED_BREATHING_ROOM",
                "draft_eligible_for_submit_now": "False",
                "paper_close_order_created": "False",
                "real_order_request_created": "False",
                "dry_notional_usd": "100.0",
                "dry_leverage": "1.0",
            })
        with (construction / "controlled_paper_close_order_draft_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return construction

    def test_readback_and_readiness_pass_with_construction_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            construction = self._write_source(root)
            report = run_no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_mega_pack(
                construction_dir=construction,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["no_submit_dry_readback_activation_readiness_passed"], report)
            self.assertEqual(report["target_candidate_id"], "COMBINED_BALANCED_BREATHING_ROOM")
            self.assertEqual(report["source_draft_count"], 84)
            self.assertEqual(report["draft_readback_count"], 84)
            self.assertEqual(report["draft_readback_pass_percent"], 100.0)
            self.assertEqual(report["monitor_readiness_pass_percent"], 100.0)
            self.assertEqual(report["risk_capital_chain_pass_percent"], 100.0)
            self.assertEqual(report["operator_gate_pass_percent"], 100.0)
            self.assertEqual(report["operator_approval_granted_now_count"], 0)
            self.assertEqual(report["governance_audit_pass_percent"], 100.0)
            self.assertEqual(report["readiness_marker"], "READY_FOR_LIMITED_CONTROLLED_PAPER_MODE_PILOT_REVIEW")
            self.assertTrue(report["next_limited_controlled_paper_mode_pilot_review_allowed"])
            self.assertFalse(report["next_limited_controlled_paper_mode_start_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_mega_pack(
                construction_dir=root / "missing",
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["no_submit_dry_readback_activation_readiness_passed"])
            self.assertIn("SOURCE_CONSTRUCTION_REPORT_MISSING", report["blocker_summary"])

    def test_no_runtime_or_order_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            construction = self._write_source(root)
            report = run_no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_mega_pack(
                construction_dir=construction,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["paper_lifecycle_runtime_enabled"])
            self.assertFalse(report["paper_mode_activation_allowed_now"])
            self.assertFalse(report["limited_controlled_paper_mode_started"])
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
        self.assertTrue(callable(run_default_no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_mega_pack))


if __name__ == "__main__":
    unittest.main()
