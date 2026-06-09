from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from data.autoedge_long_counter_edge_discovery_r57_0_r1 import (
    DEFAULT_MEMORY_SUBDIR,
    REPORT_NAME,
    build_frozen_search_space,
    recursive_bool,
    run_review,
    safe_numeric_feature_columns,
)


class R57LongCounterEdgeR1Tests(unittest.TestCase):
    def test_recursive_bridge_reads_nested_true_flags(self):
        payload = {
            "r56_16_passed": True,
            "summary": {"max_drawdown_r": 35.956781},
            "long_counter_edge_readiness": {
                "short_delta_exposure_detected": True,
                "long_counter_edge_required": True,
            },
        }
        self.assertTrue(recursive_bool(payload, "short_delta_exposure_detected"))
        self.assertTrue(recursive_bool(payload, "long_counter_edge_required"))
        self.assertTrue(recursive_bool(payload, "r56_16_passed"))

    def test_forbidden_features_are_excluded_from_search_space(self):
        rows = [
            {"feature_a": str(i), "best_net_r": str(i), "short_net_r": str(i), "long_net_r": "0.1"}
            for i in range(100)
        ]
        features = safe_numeric_feature_columns(rows, list(rows[0].keys()), "long_net_r")
        self.assertIn("feature_a", features)
        self.assertNotIn("best_net_r", features)
        self.assertNotIn("short_net_r", features)
        self.assertNotIn("long_net_r", features)
        specs = build_frozen_search_space(rows, list(rows[0].keys()), "long_net_r")
        used_columns = {constraint.column for spec in specs for constraint in spec.constraints}
        self.assertNotIn("best_net_r", used_columns)
        self.assertNotIn("short_net_r", used_columns)
        self.assertNotIn("long_net_r", used_columns)

    def test_run_review_repairs_source_bridge_and_can_validate_synthetic_long_edge(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / DEFAULT_MEMORY_SUBDIR
            memory.mkdir(parents=True, exist_ok=True)
            (memory / "r56_16_24h_paper_lifecycle_observation_review_report.json").write_text(
                json.dumps(
                    {
                        "r56_16_passed": True,
                        "risk": {"max_drawdown_r": 35.956781},
                        "readiness": {
                            "short_delta_exposure_detected": True,
                            "long_counter_edge_required": True,
                        },
                    }
                ),
                encoding="utf-8",
            )
            dataset = root / "dataset.csv"
            with dataset.open("w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=["funding_rate", "long_net_r", "best_net_r", "short_net_r"])
                writer.writeheader()
                for i in range(200):
                    # Low funding is profitable in train and holdout.
                    low = i % 5 == 0
                    writer.writerow(
                        {
                            "funding_rate": -0.01 if low else 0.02,
                            "long_net_r": 0.25 if low else -0.05,
                            "best_net_r": 999,
                            "short_net_r": -999,
                        }
                    )
            report = run_review(root, memory, dataset, overwrite=True)
            self.assertTrue(report["source_bridge_repair_passed"])
            self.assertTrue(report["search_gate_repair_passed"])
            self.assertEqual(report["source_short_delta_exposure_detected"], True)
            self.assertEqual(report["source_long_counter_edge_required"], True)
            self.assertEqual(report["long_net_r_column"], "long_net_r")
            self.assertTrue((memory / REPORT_NAME).exists())

    def test_run_review_blocks_when_source_bridge_flags_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / DEFAULT_MEMORY_SUBDIR
            memory.mkdir(parents=True, exist_ok=True)
            (memory / "r56_16_24h_paper_lifecycle_observation_review_report.json").write_text(
                json.dumps({"r56_16_passed": True}),
                encoding="utf-8",
            )
            dataset = root / "dataset.csv"
            with dataset.open("w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=["feature_a", "long_net_r"])
                writer.writeheader()
                for i in range(100):
                    writer.writerow({"feature_a": i, "long_net_r": 0.1 if i < 20 else -0.02})
            report = run_review(root, memory, dataset, overwrite=True)
            self.assertFalse(report["source_bridge_repair_passed"])
            self.assertIn("SOURCE_LONG_COUNTER_EDGE_NOT_REQUIRED", report["blocker_summary"])


if __name__ == "__main__":
    unittest.main()
