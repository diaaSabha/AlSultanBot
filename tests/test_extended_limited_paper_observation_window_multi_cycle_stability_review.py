from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from research.extended_limited_paper_observation_window_multi_cycle_stability_review import (
    run_default_extended_limited_paper_observation_window_multi_cycle_stability_review,
    run_extended_limited_paper_observation_window_multi_cycle_stability_review,
)
from tools.audit_step_r14_7_extended_limited_paper_observation import run_audit


class ExtendedLimitedPaperObservationWindowMultiCycleStabilityReviewTests(unittest.TestCase):
    def _write_source(self, root: Path):
        observation = root / "observation"
        first = root / "first"
        observation.mkdir()
        first.mkdir()
        (observation / "limited_paper_observation_review_stability_metrics_report.json").write_text(json.dumps({
            "limited_paper_observation_decision": "LIMITED_PAPER_OBSERVATION_STABILITY_READY_FOR_EXTENDED_PAPER_OBSERVATION_REVIEW",
            "observation_stability_marker": "LIMITED_PAPER_OBSERVATION_STABLE_READY_FOR_EXTENDED_REVIEW",
        }), encoding="utf-8")
        (first / "limited_controlled_paper_mode_start_package_first_pilot_cycle_report.json").write_text(json.dumps({
            "limited_paper_mode_start_decision": "LIMITED_CONTROLLED_PAPER_MODE_FIRST_PILOT_CYCLE_COMPLETED_READY_FOR_OBSERVATION_REVIEW",
        }), encoding="utf-8")
        return observation, first

    def test_extended_observation_passes_with_r14_6_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            observation, first = self._write_source(root)
            report = run_extended_limited_paper_observation_window_multi_cycle_stability_review(
                observation_dir=observation,
                first_pilot_dir=first,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["extended_limited_paper_observation_passed"], report)
            self.assertEqual(report["target_candidate_id"], "COMBINED_BALANCED_BREATHING_ROOM")
            self.assertEqual(report["extended_observation_cycle_count"], 7)
            self.assertEqual(report["cycle_pass_percent"], 100.0)
            self.assertEqual(report["pnl_stability_pass_percent"], 100.0)
            self.assertEqual(report["ledger_drift_pass_percent"], 100.0)
            self.assertEqual(report["failed_close_rate_pass_percent"], 100.0)
            self.assertEqual(report["kill_switch_readiness_pass_percent"], 100.0)
            self.assertEqual(report["governance_audit_pass_percent"], 100.0)
            self.assertEqual(report["failed_close_total"], 0)
            self.assertEqual(report["ledger_drift_total"], 0)
            self.assertEqual(report["extended_observation_stability_marker"], "EXTENDED_LIMITED_PAPER_OBSERVATION_STABLE")
            self.assertTrue(report["next_paper_pilot_continuation_review_allowed"])
            self.assertFalse(report["next_expand_paper_position_count_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_extended_limited_paper_observation_window_multi_cycle_stability_review(
                observation_dir=root / "missing",
                first_pilot_dir=root / "missing2",
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["extended_limited_paper_observation_passed"])
            self.assertIn("SOURCE_R14_6_OBSERVATION_REPORT_MISSING", report["blocker_summary"])

    def test_no_expansion_no_real_orders(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            observation, first = self._write_source(root)
            report = run_extended_limited_paper_observation_window_multi_cycle_stability_review(
                observation_dir=observation,
                first_pilot_dir=first,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["extended_paper_observation_only"])
            self.assertTrue(report["multi_cycle_observation_only"])
            self.assertTrue(report["no_expansion"])
            self.assertFalse(report["new_paper_positions_created_now"])
            self.assertFalse(report["new_paper_close_orders_created_now"])
            self.assertFalse(report["paper_position_count_expanded"])
            self.assertFalse(report["paper_close_external_submit_allowed"])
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
        self.assertTrue(callable(run_default_extended_limited_paper_observation_window_multi_cycle_stability_review))


if __name__ == "__main__":
    unittest.main()
