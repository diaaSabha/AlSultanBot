from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.entry_score_distribution_calibration_review import (
    create_distribution_rows,
    create_market_state_summaries,
    create_threshold_sweep,
    run_default_entry_score_distribution_calibration_review,
    run_entry_score_distribution_calibration_review,
)
from tools.audit_step_r13_2_entry_score_distribution_calibration import run_audit


class EntryScoreDistributionCalibrationReviewTests(unittest.TestCase):
    def test_detects_composite_score_center_cluster(self):
        scores = [0.50, 0.51, 0.52, 0.49, 0.48, 0.90]
        rows = create_distribution_rows(scores)
        self.assertTrue(any(item.bucket == "0.5-0.6" for item in rows))
        self.assertEqual(sum(item.count for item in rows), len(scores))

    def test_threshold_sweep_counts_passing_scores(self):
        scores = [0.50, 0.60, 0.65, 0.70, 0.80]
        sweep = create_threshold_sweep(scores)
        threshold_070 = next(item for item in sweep if item.entry_threshold == 0.70)
        self.assertEqual(threshold_070.passing_count, 2)

    def test_market_state_summary_created(self):
        rows = [
            {"market_state": "BREAKOUT_EXPANSION", "entry_stack_score": "0.80"},
            {"market_state": "BREAKOUT_EXPANSION", "entry_stack_score": "0.60"},
            {"market_state": "RANGE_ROTATION", "entry_stack_score": "0.50"},
        ]
        summaries = create_market_state_summaries(rows, 0.70)
        breakout = next(item for item in summaries if item.market_state == "BREAKOUT_EXPANSION")
        self.assertEqual(breakout.count, 2)
        self.assertEqual(breakout.above_current_threshold_count, 1)

    def _write_source(self, root: Path) -> Path:
        source = root / "source"
        source.mkdir()
        (source / "virtual_trader_full_lifecycle_replay_report.json").write_text(
            json.dumps({
                "virtual_trader_lifecycle_decision": "VIRTUAL_TRADER_FULL_LIFECYCLE_REPLAY_READY_FOR_PAPERBROKER_SHADOW_REVIEW",
                "full_lifecycle_replay_created": True,
            }),
            encoding="utf-8",
        )
        rows = []
        for i in range(100):
            rows.append({
                "lifecycle_id": f"L{i}",
                "source_decision_id": f"D{i}",
                "market_state": "BREAKOUT_EXPANSION" if i % 2 == 0 else "RANGE_ROTATION",
                "entry_stack_score": "0.50",
                "lifecycle_replay_decision": "LIFECYCLE_WATCH_ONLY_REVIEW",
            })
        rows.append({
            "lifecycle_id": "L_HIGH",
            "source_decision_id": "D_HIGH",
            "market_state": "BREAKOUT_EXPANSION",
            "entry_stack_score": "0.72",
            "lifecycle_replay_decision": "LIFECYCLE_READY_REVIEW",
        })
        with (source / "virtual_trader_full_lifecycle_replay_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return source

    def test_review_outputs_distribution_diagnostics(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = self._write_source(root)
            report = run_entry_score_distribution_calibration_review(
                source_dir=source,
                output_dir=root / "out",
                overwrite=True,
                config={
                    "center_cluster_warning_percent": 50.0,
                    "threshold_reach_min_percent": 2.0,
                },
            )
            self.assertTrue(report["distribution_check_created"])
            self.assertTrue(report["composite_score_review_created"])
            self.assertTrue(report["threshold_sweep_created"])
            self.assertTrue(report["market_state_score_summary_created"])
            self.assertTrue(report["distribution_center_cluster_detected"])
            self.assertTrue(report["threshold_statistically_too_high"])
            self.assertTrue(report["composite_score_compression_detected"])
            self.assertFalse(report["paper_execution_enabled"])
            self.assertFalse(report["real_order_submitted"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_entry_score_distribution_calibration_review))


if __name__ == "__main__":
    unittest.main()
