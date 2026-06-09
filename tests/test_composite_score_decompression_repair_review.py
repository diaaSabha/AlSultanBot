from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.composite_score_decompression_repair_review import (
    create_decompression_sweep,
    decompress_sigmoid,
    derive_raw_signal_from_compressed_score,
    run_default_composite_score_decompression_repair_review,
    run_composite_score_decompression_repair_review,
)
from tools.audit_step_r13_3_composite_score_decompression import run_audit


class CompositeScoreDecompressionRepairReviewTests(unittest.TestCase):
    def test_sigmoid_gain_expands_tail(self):
        raw = derive_raw_signal_from_compressed_score(0.64, center=0.60, scale_floor=0.02)
        low_gain = decompress_sigmoid(raw, 1.0)
        high_gain = decompress_sigmoid(raw, 2.0)
        self.assertGreater(high_gain, low_gain)

    def test_decompression_sweep_creates_candidates(self):
        scores = [0.58 + (i % 30) * 0.002 for i in range(500)]
        scores += [0.64 + (i % 10) * 0.002 for i in range(30)]
        sweep = create_decompression_sweep(scores, {
            "current_entry_threshold": 0.70,
            "target_min_above_threshold_percent": 2.0,
            "target_max_above_threshold_percent": 20.0,
            "target_min_std": 0.03,
            "target_min_p90": 0.65,
            "target_min_p95": 0.68,
            "raw_center": 0.60,
            "raw_scale_floor": 0.0125,
        })
        self.assertTrue(any(item.method == "SIGMOID_GAIN_REPAIR" for item in sweep))
        self.assertTrue(any(item.method == "ZSCORE_GAIN_REPAIR" for item in sweep))
        self.assertTrue(any(item.method == "LINEAR_SPREAD_REPAIR" for item in sweep))

    def _write_source(self, root: Path) -> tuple[Path, Path]:
        source = root / "source"
        distribution = root / "distribution"
        source.mkdir()
        distribution.mkdir()
        rows = []
        for i in range(500):
            score = 0.60 + ((i % 25) - 12) * 0.002
            if i % 97 == 0:
                score = 0.64
            rows.append({
                "lifecycle_id": f"L{i}",
                "source_decision_id": f"D{i}",
                "market_state": "BREAKOUT_EXPANSION" if i % 2 == 0 else "RANGE_ROTATION",
                "entry_stack_score": str(score),
                "lifecycle_replay_decision": "LIFECYCLE_WATCH_ONLY_REVIEW",
            })
        with (source / "virtual_trader_full_lifecycle_replay_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        (distribution / "entry_score_distribution_calibration_report.json").write_text(
            json.dumps({
                "entry_score_mean": 0.60,
                "entry_score_std": 0.0125,
                "composite_score_compression_detected": True,
            }),
            encoding="utf-8",
        )
        return source, distribution

    def test_review_outputs_recommendation_without_publish(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, distribution = self._write_source(root)
            report = run_composite_score_decompression_repair_review(
                source_dir=source,
                distribution_dir=distribution,
                output_dir=root / "out",
                overwrite=True,
                config={
                    "target_min_above_threshold_percent": 1.0,
                    "target_max_above_threshold_percent": 25.0,
                    "target_min_std": 0.02,
                    "target_min_p90": 0.60,
                    "target_min_p95": 0.62,
                },
            )
            self.assertTrue(report["sigmoid_gain_sweep_created"])
            self.assertTrue(report["zscore_gain_sweep_created"])
            self.assertTrue(report["linear_spread_sweep_created"])
            self.assertTrue(report["quantile_threshold_review_created"])
            self.assertTrue(report["regime_adaptive_threshold_preview_created"])
            self.assertFalse(report["runtime_publish_allowed"])
            self.assertFalse(report["config_write_allowed"])
            self.assertFalse(report["paper_execution_enabled"])
            self.assertFalse(report["real_order_submitted"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_composite_score_decompression_repair_review))


if __name__ == "__main__":
    unittest.main()
