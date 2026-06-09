from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.composite_score_component_attribution_repair_review import (
    create_component_distribution_stats,
    create_component_repair_recommendations,
    discover_component_columns,
    run_default_composite_score_component_attribution_repair_review,
    run_composite_score_component_attribution_repair_review,
)
from tools.audit_step_r13_4_composite_score_component_attribution import run_audit


class CompositeScoreComponentAttributionRepairReviewTests(unittest.TestCase):
    def test_discovers_component_score_columns(self):
        rows = [
            {
                "entry_stack_score": "0.60",
                "momentum_score": "0.50",
                "liquidity_score": "0.70",
                "foo": "bar",
            }
        ]
        columns = discover_component_columns(rows)
        self.assertIn("momentum_score", columns)
        self.assertIn("liquidity_score", columns)
        self.assertNotIn("entry_stack_score", columns)

    def test_component_distribution_detects_low_variance_and_clipping(self):
        rows = []
        for i in range(100):
            rows.append({
                "momentum_score": "0.50",
                "liquidity_score": "1.0" if i < 40 else "0.60",
            })
        stats = create_component_distribution_stats(rows, {
            "clipping_low_threshold": 0.001,
            "clipping_high_threshold": 0.999,
            "clipping_share_warning_percent": 25.0,
            "low_variance_component_warning_std": 0.03,
        })
        by_name = {item.component_name: item for item in stats}
        self.assertTrue(by_name["MOMENTUM"].low_variance_detected)
        self.assertTrue(by_name["LIQUIDITY"].clipping_detected)

    def test_component_repair_recommendations_created(self):
        rows = [{"momentum_score": "0.50", "liquidity_score": "1.0"} for _ in range(50)]
        stats = create_component_distribution_stats(rows, {
            "clipping_low_threshold": 0.001,
            "clipping_high_threshold": 0.999,
            "clipping_share_warning_percent": 25.0,
            "low_variance_component_warning_std": 0.03,
        })
        recs = create_component_repair_recommendations(stats, [], {})
        self.assertTrue(recs)
        self.assertTrue(all(not item.runtime_publish_allowed for item in recs))
        self.assertTrue(all(not item.config_write_allowed for item in recs))

    def _write_source(self, root: Path) -> tuple[Path, Path, Path]:
        source = root / "source"
        distribution = root / "distribution"
        decompression = root / "decompression"
        source.mkdir()
        distribution.mkdir()
        decompression.mkdir()

        rows = []
        for i in range(250):
            rows.append({
                "lifecycle_id": f"L{i}",
                "source_decision_id": f"D{i}",
                "market_state": "BREAKOUT_EXPANSION",
                "entry_stack_score": "0.60",
                "momentum_score": str(0.45 + (i % 50) * 0.01),
                "regime_score": "0.70",
                "liquidity_score": "1.0" if i < 100 else "0.62",
                "volatility_score": str(0.40 + (i % 30) * 0.006),
                "risk_score": "0.55",
                "exit_quality_score": "0.65",
            })
        with (source / "virtual_trader_full_lifecycle_replay_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

        (distribution / "entry_score_distribution_calibration_report.json").write_text(
            json.dumps({"composite_score_compression_detected": True}),
            encoding="utf-8",
        )
        (decompression / "composite_score_decompression_repair_report.json").write_text(
            json.dumps({"composite_score_decompression_candidate_created": False}),
            encoding="utf-8",
        )
        return source, distribution, decompression

    def test_review_outputs_component_attribution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, distribution, decompression = self._write_source(root)
            report = run_composite_score_component_attribution_repair_review(
                source_dir=source,
                distribution_dir=distribution,
                decompression_dir=decompression,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["component_distribution_review_created"])
            self.assertGreater(report["component_score_column_count"], 0)
            self.assertGreater(report["component_repair_recommendation_count"], 0)
            self.assertTrue(report["raw_feature_spread_repair_required"] or report["clipping_repair_required"])
            self.assertFalse(report["paper_execution_enabled"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["runtime_publish_allowed"])
            self.assertFalse(report["config_write_allowed"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_composite_score_component_attribution_repair_review))


if __name__ == "__main__":
    unittest.main()
