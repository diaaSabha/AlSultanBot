from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from research.paper_pilot_continuation_review_controlled_cycle_scaling_readiness import (
    run_default_paper_pilot_continuation_review_controlled_cycle_scaling_readiness,
    run_paper_pilot_continuation_review_controlled_cycle_scaling_readiness,
)
from tools.audit_step_r14_8_paper_pilot_continuation import run_audit


class PaperPilotContinuationReviewControlledCycleScalingReadinessTests(unittest.TestCase):
    def _write_source(self, root: Path, include_cycle_pass_percent: bool = False):
        source = root / "source"
        source.mkdir()
        payload = {
            "extended_limited_paper_observation_decision": "EXTENDED_LIMITED_PAPER_OBSERVATION_STABLE_READY_FOR_PAPER_PILOT_CONTINUATION_REVIEW",
            "extended_observation_stability_marker": "EXTENDED_LIMITED_PAPER_OBSERVATION_STABLE",
            "extended_observation_cycle_count": 7,
            "total_net_pnl_usd": 1.911,
            "positive_cycle_share_percent": 71.4285714286,
            "max_cycle_drawdown_usd": 0.121,
            "failed_close_total": 0,
            "ledger_drift_total": 0,
        }
        if include_cycle_pass_percent:
            payload["cycle_pass_percent"] = 100.0
        (source / "extended_limited_paper_observation_window_multi_cycle_stability_review_report.json").write_text(json.dumps(payload), encoding="utf-8")
        return source

    def test_continuation_review_passes_with_r14_7_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = self._write_source(root)
            report = run_paper_pilot_continuation_review_controlled_cycle_scaling_readiness(
                extended_observation_dir=source,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["paper_pilot_continuation_review_passed"], report)
            self.assertEqual(report["target_candidate_id"], "COMBINED_BALANCED_BREATHING_ROOM")
            self.assertEqual(report["source_extended_cycle_count"], 7)
            self.assertEqual(report["source_cycle_pass_percent"], 100.0)
            self.assertEqual(report["continuation_readiness_pass_percent"], 100.0)
            self.assertEqual(report["risk_budget_utilization_pass_percent"], 100.0)
            self.assertEqual(report["tolerance_readiness_pass_percent"], 100.0)
            self.assertEqual(report["kill_switch_persistence_pass_percent"], 100.0)
            self.assertEqual(report["operator_continuation_gate_pass_percent"], 100.0)
            self.assertEqual(report["operator_continuation_approval_granted_now_count"], 0)
            self.assertEqual(report["governance_audit_pass_percent"], 100.0)
            self.assertEqual(report["scaling_readiness_marker"], "CONTROLLED_CYCLE_SCALING_READY_FOR_NEXT_REVIEW")
            self.assertTrue(report["next_controlled_extended_cycle_window_review_allowed"])
            self.assertFalse(report["next_cycle_count_expansion_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_paper_pilot_continuation_review_controlled_cycle_scaling_readiness(
                extended_observation_dir=root / "missing",
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["paper_pilot_continuation_review_passed"])
            self.assertIn("SOURCE_R14_7_EXTENDED_OBSERVATION_REPORT_MISSING", report["blocker_summary"])

    def test_no_expansion_no_real_orders(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = self._write_source(root)
            report = run_paper_pilot_continuation_review_controlled_cycle_scaling_readiness(
                extended_observation_dir=source,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["continuation_review_only"])
            self.assertTrue(report["controlled_cycle_scaling_readiness_only"])
            self.assertTrue(report["no_expansion_applied"])
            self.assertFalse(report["new_paper_positions_created_now"])
            self.assertFalse(report["new_paper_close_orders_created_now"])
            self.assertFalse(report["paper_position_count_expanded"])
            self.assertFalse(report["cycle_count_expanded_now"])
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
        self.assertTrue(callable(run_default_paper_pilot_continuation_review_controlled_cycle_scaling_readiness))


if __name__ == "__main__":
    unittest.main()
