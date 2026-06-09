from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.limited_controlled_paper_mode_start_package_first_pilot_cycle import (
    run_default_limited_controlled_paper_mode_start_package_first_pilot_cycle,
    run_limited_controlled_paper_mode_start_package_first_pilot_cycle,
)
from tools.audit_step_r14_5_limited_paper_start import run_audit


class LimitedControlledPaperModeStartPackageFirstPilotCycleTests(unittest.TestCase):
    def _write_source(self, root: Path):
        start = root / "start"
        construction = root / "construction"
        start.mkdir()
        construction.mkdir()
        (start / "operator_approved_limited_controlled_paper_mode_start_review_report.json").write_text(json.dumps({
            "operator_approved_start_review_decision": "OPERATOR_APPROVED_DRY_RUNTIME_SWITCH_READY_FOR_LIMITED_CONTROLLED_PAPER_MODE_START_PACKAGE_REVIEW"
        }), encoding="utf-8")
        rows = []
        for i in range(84):
            rows.append({
                "draft_id": f"DRAFT-{i}",
                "target_candidate_id": "COMBINED_BALANCED_BREATHING_ROOM",
                "symbol": ["BTCUSDT", "ETHUSDT", "SOLUSDT"][i % 3],
                "timeframe": "15m",
                "dry_notional_usd": "100.0",
            })
        with (construction / "controlled_paper_close_order_draft_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return start, construction

    def test_first_pilot_cycle_passes_with_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            start, construction = self._write_source(root)
            report = run_limited_controlled_paper_mode_start_package_first_pilot_cycle(
                start_review_dir=start,
                construction_dir=construction,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["limited_paper_first_pilot_cycle_passed"], report)
            self.assertEqual(report["target_candidate_id"], "COMBINED_BALANCED_BREATHING_ROOM")
            self.assertEqual(report["pilot_paper_position_count"], 3)
            self.assertEqual(report["paper_close_order_record_count"], 3)
            self.assertEqual(report["paper_close_fill_record_count"], 3)
            self.assertEqual(report["start_gate_pass_percent"], 100.0)
            self.assertEqual(report["pilot_cycle_event_pass_percent"], 100.0)
            self.assertEqual(report["governance_audit_pass_percent"], 100.0)
            self.assertEqual(report["first_pilot_cycle_marker"], "FIRST_LIMITED_CONTROLLED_PAPER_CYCLE_COMPLETED")
            self.assertTrue(report["next_limited_paper_observation_review_allowed"])
            self.assertFalse(report["next_real_order_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_limited_controlled_paper_mode_start_package_first_pilot_cycle(
                start_review_dir=root / "missing_start",
                construction_dir=root / "missing_construction",
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["limited_paper_first_pilot_cycle_passed"])
            self.assertIn("SOURCE_R14_4_START_REVIEW_REPORT_MISSING", report["blocker_summary"])

    def test_paper_mode_started_but_no_real_orders(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            start, construction = self._write_source(root)
            report = run_limited_controlled_paper_mode_start_package_first_pilot_cycle(
                start_review_dir=start,
                construction_dir=construction,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["limited_controlled_paper_mode_started"])
            self.assertTrue(report["paper_lifecycle_runtime_enabled"])
            self.assertTrue(report["local_paper_runtime_only"])
            self.assertFalse(report["paper_close_order_submitted_to_external_broker"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading_enabled"])
            self.assertFalse(report["private_endpoint_used"])
            self.assertFalse(report["signed_request_used"])
            self.assertFalse(report["order_endpoint_used"])
            self.assertFalse(report["network_used"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_limited_controlled_paper_mode_start_package_first_pilot_cycle))


if __name__ == "__main__":
    unittest.main()
