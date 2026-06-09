from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.calibrated_lifecycle_replay_review import (
    build_calibrated_lifecycle_records,
    run_calibrated_lifecycle_replay_review,
    run_default_calibrated_lifecycle_replay_review,
)
from tools.audit_step_r13_13_calibrated_lifecycle_replay import run_audit


class CalibratedLifecycleReplayReviewTests(unittest.TestCase):
    def _calibrated_rows(self, count=200, pass_count=8):
        rows = []
        for i in range(count):
            score = 0.71 if i < pass_count else 0.55
            rows.append({
                "lifecycle_id": f"L{i}",
                "symbol": "BTCUSDT",
                "timeframe": "1h",
                "market_state": "BREAKOUT_EXPANSION" if i % 2 == 0 else "RANGE_MEAN_REVERSION",
                "original_entry_stack_score": "0.61",
                "calibrated_entry_score": str(score),
                "threshold": "0.70",
                "above_threshold": "True" if i < pass_count else "False",
                "calibration_id": "CAL_TEST",
            })
        return rows

    def _base_rows(self, count=200):
        return {
            f"L{i}": {
                "lifecycle_id": f"L{i}",
                "risk_gate_passed": "True",
                "portfolio_gate_passed": "True",
                "exit_gate_passed": "True",
            }
            for i in range(count)
        }

    def test_build_calibrated_lifecycle_records(self):
        records = build_calibrated_lifecycle_records(self._calibrated_rows(20, 2), self._base_rows(20))
        self.assertEqual(len(records), 20)
        self.assertEqual(sum(1 for item in records if item.calibrated_ready), 2)
        self.assertTrue(all(not item.calibrated_ready or item.threshold_passed for item in records))

    def test_review_ready_when_ready_share_is_controlled(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cal = root / "cal"
            base = root / "base"
            out = root / "out"
            cal.mkdir()
            base.mkdir()
            rows = self._calibrated_rows(200, 8)
            with (cal / "real_runtime_component_calibrated_scores.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)
            (cal / "real_runtime_component_calibration_rerun_report.json").write_text(json.dumps({
                "real_runtime_component_calibration_decision": "REAL_RUNTIME_COMPONENT_CALIBRATION_READY_FOR_LIFECYCLE_REPLAY_REVIEW",
                "next_lifecycle_replay_review_required": True,
                "selected_calibration_id": "CAL_TEST",
                "selected_threshold": 0.70,
            }), encoding="utf-8")
            base_rows = list(self._base_rows(200).values())
            with (base / "virtual_trader_full_lifecycle_replay_records.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(base_rows[0].keys()))
                writer.writeheader()
                writer.writerows(base_rows)

            report = run_calibrated_lifecycle_replay_review(
                calibration_dir=cal,
                base_lifecycle_dir=base,
                output_dir=out,
                overwrite=True,
                config={
                    "expected_record_count": 200,
                    "minimum_record_count": 100,
                    "minimum_ready_share_percent": 1.0,
                    "maximum_ready_share_percent": 8.0,
                    "hard_ready_share_max_percent": 12.0,
                    "minimum_improvement_vs_old_ready_share_percent": 1.0,
                    "old_ready_share_percent_reference": 0.12,
                    "minimum_threshold_pass_count": 5,
                    "minimum_gate_retention_percent": 50.0,
                },
            )
            self.assertTrue(report["calibrated_lifecycle_replay_passed"])
            self.assertEqual(report["calibrated_ready_count"], 8)
            self.assertFalse(report["paper_execution_enabled"])
            self.assertFalse(report["real_order_submitted"])

    def test_review_blocks_overshoot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cal = root / "cal"
            base = root / "base"
            out = root / "out"
            cal.mkdir()
            base.mkdir()
            rows = self._calibrated_rows(200, 80)
            with (cal / "real_runtime_component_calibrated_scores.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)
            (cal / "real_runtime_component_calibration_rerun_report.json").write_text(json.dumps({
                "next_lifecycle_replay_review_required": True,
            }), encoding="utf-8")
            base_rows = list(self._base_rows(200).values())
            with (base / "virtual_trader_full_lifecycle_replay_records.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(base_rows[0].keys()))
                writer.writeheader()
                writer.writerows(base_rows)
            report = run_calibrated_lifecycle_replay_review(
                calibration_dir=cal,
                base_lifecycle_dir=base,
                output_dir=out,
                overwrite=True,
                config={
                    "expected_record_count": 200,
                    "minimum_record_count": 100,
                    "minimum_ready_share_percent": 1.0,
                    "maximum_ready_share_percent": 8.0,
                    "hard_ready_share_max_percent": 12.0,
                    "minimum_threshold_pass_count": 5,
                },
            )
            self.assertFalse(report["calibrated_lifecycle_replay_passed"])
            self.assertIn("READY_SHARE_OUTSIDE_TARGET_RANGE", report["blocker_summary"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_calibrated_lifecycle_replay_review))


if __name__ == "__main__":
    unittest.main()
