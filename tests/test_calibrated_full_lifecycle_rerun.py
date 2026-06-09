from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.calibrated_full_lifecycle_rerun import (
    EXPECTED_DOMINANT_THRESHOLD_REJECTION,
    build_calibrated_full_lifecycle_records,
    run_calibrated_full_lifecycle_rerun,
    run_default_calibrated_full_lifecycle_rerun,
)
from tools.audit_step_r13_14_calibrated_full_lifecycle_rerun import run_audit


class CalibratedFullLifecycleRerunTests(unittest.TestCase):
    def _review_rows(self, count=200, ready_count=8):
        rows = []
        for i in range(count):
            ready = i < ready_count
            rows.append({
                "lifecycle_id": f"L{i}",
                "symbol": "BTCUSDT",
                "timeframe": "1h",
                "market_state": "BREAKOUT_EXPANSION" if i % 2 == 0 else "RANGE_MEAN_REVERSION",
                "original_entry_stack_score": "0.61",
                "calibrated_entry_score": "0.71" if ready else "0.55",
                "selected_threshold": "0.70",
                "threshold_passed": "True" if ready else "False",
                "risk_gate_passed": "True",
                "portfolio_gate_passed": "True",
                "exit_gate_passed": "True",
                "calibrated_ready": "True" if ready else "False",
                "rejection_reason": "READY_AFTER_CALIBRATION_REVIEW_ONLY" if ready else EXPECTED_DOMINANT_THRESHOLD_REJECTION,
                "calibration_id": "CAL_TEST",
            })
        return rows

    def _base_rows(self, count=200):
        rows = []
        for i in range(count):
            rows.append({
                "lifecycle_id": f"L{i}",
                "symbol": "BTCUSDT",
                "timeframe": "1h",
                "market_state": "BREAKOUT_EXPANSION",
                "lifecycle_ready": "False",
            })
        return rows

    def _write_sources(self, root, ready_count=8, count=200):
        review = root / "review"
        cal = root / "cal"
        base = root / "base"
        out = root / "out"
        review.mkdir()
        cal.mkdir()
        base.mkdir()

        review_rows = self._review_rows(count, ready_count)
        with (review / "calibrated_lifecycle_replay_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(review_rows[0].keys()))
            writer.writeheader()
            writer.writerows(review_rows)
        (review / "calibrated_lifecycle_replay_review_report.json").write_text(json.dumps({
            "calibrated_lifecycle_replay_decision": "CALIBRATED_LIFECYCLE_REPLAY_REVIEW_READY_FOR_NEXT_REVIEW",
            "next_lifecycle_replay_rerun_allowed": True,
        }), encoding="utf-8")

        (cal / "real_runtime_component_calibration_rerun_report.json").write_text(json.dumps({
            "real_runtime_component_calibration_decision": "REAL_RUNTIME_COMPONENT_CALIBRATION_READY_FOR_LIFECYCLE_REPLAY_REVIEW",
            "next_lifecycle_replay_review_required": True,
            "selected_calibration_id": "CAL_TEST",
            "selected_threshold": 0.70,
        }), encoding="utf-8")

        base_rows = self._base_rows(count)
        with (base / "virtual_trader_full_lifecycle_replay_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(base_rows[0].keys()))
            writer.writeheader()
            writer.writerows(base_rows)

        return review, cal, base, out

    def test_build_full_lifecycle_records_transitions(self):
        records = build_calibrated_full_lifecycle_records(self._review_rows(20, 2), self._base_rows(20))
        self.assertEqual(len(records), 20)
        self.assertEqual(sum(1 for item in records if item.ready_status_transition == "NEW_READY_AFTER_CALIBRATION"), 2)
        self.assertEqual(sum(1 for item in records if item.final_candidate), 2)

    def test_rerun_ready_when_candidates_are_controlled(self):
        with tempfile.TemporaryDirectory() as tmp:
            review, cal, base, out = self._write_sources(Path(tmp), ready_count=8, count=200)
            report = run_calibrated_full_lifecycle_rerun(
                calibrated_review_dir=review,
                calibration_dir=cal,
                base_lifecycle_dir=base,
                output_dir=out,
                overwrite=True,
                config={
                    "expected_record_count": 200,
                    "minimum_record_count": 100,
                    "minimum_calibrated_ready_share_percent": 1.0,
                    "maximum_calibrated_ready_share_percent": 8.0,
                    "hard_calibrated_ready_share_max_percent": 12.0,
                    "minimum_improvement_percent": 1.0,
                    "old_ready_share_percent_reference": 0.12,
                    "minimum_final_candidate_count": 5,
                    "minimum_post_threshold_gate_retention_percent": 50.0,
                    "maximum_unexpected_rejection_reason_share_percent": 95.0,
                },
            )
            self.assertTrue(report["calibrated_full_lifecycle_rerun_passed"], report)
            self.assertEqual(report["final_candidate_count"], 8)
            self.assertEqual(report["dominant_rejection_reason"], EXPECTED_DOMINANT_THRESHOLD_REJECTION)
            self.assertTrue(report["dominant_rejection_is_expected_threshold_control"])
            self.assertFalse(report["paper_execution_enabled"])
            self.assertFalse(report["real_order_submitted"])

    def test_threshold_rejection_concentration_is_expected_control(self):
        with tempfile.TemporaryDirectory() as tmp:
            review, cal, base, out = self._write_sources(Path(tmp), ready_count=8, count=200)
            report = run_calibrated_full_lifecycle_rerun(
                calibrated_review_dir=review,
                calibration_dir=cal,
                base_lifecycle_dir=base,
                output_dir=out,
                overwrite=True,
                config={
                    "expected_record_count": 200,
                    "minimum_record_count": 100,
                    "minimum_calibrated_ready_share_percent": 1.0,
                    "maximum_calibrated_ready_share_percent": 8.0,
                    "hard_calibrated_ready_share_max_percent": 12.0,
                    "minimum_final_candidate_count": 5,
                    "maximum_unexpected_rejection_reason_share_percent": 0.0,
                },
            )
            self.assertTrue(report["expected_threshold_rejection_concentration_allowed"])
            self.assertEqual(report["largest_unexpected_rejection_reason_share_percent"], 0.0)
            self.assertTrue(report["calibrated_full_lifecycle_rerun_passed"], report)

    def test_rerun_blocks_overshoot(self):
        with tempfile.TemporaryDirectory() as tmp:
            review, cal, base, out = self._write_sources(Path(tmp), ready_count=80, count=200)
            report = run_calibrated_full_lifecycle_rerun(
                calibrated_review_dir=review,
                calibration_dir=cal,
                base_lifecycle_dir=base,
                output_dir=out,
                overwrite=True,
                config={
                    "expected_record_count": 200,
                    "minimum_record_count": 100,
                    "minimum_calibrated_ready_share_percent": 1.0,
                    "maximum_calibrated_ready_share_percent": 8.0,
                    "hard_calibrated_ready_share_max_percent": 12.0,
                    "minimum_final_candidate_count": 5,
                },
            )
            self.assertFalse(report["calibrated_full_lifecycle_rerun_passed"])
            self.assertIn("CALIBRATED_READY_SHARE_OUTSIDE_TARGET", report["blocker_summary"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_calibrated_full_lifecycle_rerun))


if __name__ == "__main__":
    unittest.main()
