from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from data.autoedge_long_counter_edge_feature_expansion_r57_1 import (
    DEFAULT_MEMORY_SUBDIR,
    REPORT_NAME,
    expand_long_counter_features,
    run_review,
    safe_numeric_feature_columns,
)


class R57LongCounterEdgeFeatureExpansionTests(unittest.TestCase):
    def _write_sources(self, memory: Path) -> None:
        memory.mkdir(parents=True, exist_ok=True)
        (memory / "r56_16_24h_paper_lifecycle_observation_review_report.json").write_text(
            json.dumps(
                {
                    "r56_16_passed": True,
                    "risk": {"max_drawdown_r": 35.956781},
                    "readiness": {"short_delta_exposure_detected": True, "long_counter_edge_required": True},
                }
            ),
            encoding="utf-8",
        )
        (memory / "r57_0_r1_autoedge_long_counter_edge_source_bridge_repair_report.json").write_text(
            json.dumps(
                {
                    "source_bridge_repair_passed": True,
                    "search_gate_repair_passed": True,
                    "source_short_delta_exposure_detected": True,
                    "source_long_counter_edge_required": True,
                    "source_max_drawdown_r": 35.956781,
                    "long_counter_edge_candidate_found": False,
                }
            ),
            encoding="utf-8",
        )

    def test_feature_expansion_creates_current_prior_only_features(self):
        rows = []
        for i in range(10):
            rows.append({"symbol": "BTCUSDT", "funding_rate": str(-0.01 + i * 0.001), "momentum": str(i), "long_net_r": "0.1"})
        expanded, features, coverage = expand_long_counter_features(rows, 7, list(rows[0].keys()), "long_net_r")
        self.assertIn("r57_1_bull_spike_velocity", features)
        self.assertIn("r57_1_funding_compression_reversal", features)
        self.assertIn("r57_1_short_squeeze_rebound_pressure", features)
        self.assertIn("r57_1_bull_spike_velocity", expanded[0])

    def test_forbidden_features_are_excluded(self):
        rows = [{"feature_a": str(i), "best_net_r": str(i), "short_net_r": str(i), "long_net_r": "0.1"} for i in range(100)]
        features = safe_numeric_feature_columns(rows, list(rows[0].keys()), "long_net_r")
        self.assertIn("feature_a", features)
        self.assertNotIn("best_net_r", features)
        self.assertNotIn("short_net_r", features)
        self.assertNotIn("long_net_r", features)

    def test_run_review_can_validate_synthetic_expanded_long_edge(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / DEFAULT_MEMORY_SUBDIR
            self._write_sources(memory)
            dataset = root / "dataset.csv"
            with dataset.open("w", encoding="utf-8", newline="") as f:
                fieldnames = ["timestamp", "symbol", "funding_rate", "momentum", "volume", "long_net_r", "best_net_r", "short_net_r"]
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                for i in range(1000):
                    pattern = i % 5 == 0
                    writer.writerow(
                        {
                            "timestamp": i // 5,
                            "symbol": "BTCUSDT" if i % 2 == 0 else "ETHUSDT",
                            "funding_rate": -0.03 if pattern else 0.01,
                            "momentum": 3.0 if pattern else -0.2,
                            "volume": 10.0 if pattern else 1.0,
                            "long_net_r": 0.22 if pattern else -0.04,
                            "best_net_r": 999,
                            "short_net_r": -999,
                        }
                    )
            report = run_review(root, memory, dataset, overwrite=True)
            self.assertTrue(report["source_ready_for_feature_expansion"])
            self.assertTrue(report["feature_expansion_completed"])
            self.assertEqual(report["forbidden_search_space_count"], 0)
            self.assertTrue((memory / REPORT_NAME).exists())

    def test_run_review_blocks_when_r57_0_r1_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / DEFAULT_MEMORY_SUBDIR
            memory.mkdir(parents=True, exist_ok=True)
            dataset = root / "dataset.csv"
            with dataset.open("w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=["symbol", "funding_rate", "momentum", "long_net_r"])
                writer.writeheader()
                for i in range(120):
                    writer.writerow({"symbol": "BTCUSDT", "funding_rate": -0.01, "momentum": i, "long_net_r": 0.1})
            report = run_review(root, memory, dataset, overwrite=True)
            self.assertFalse(report["source_ready_for_feature_expansion"])
            self.assertIn("SOURCE_R57_0_R1_REPORT_NOT_FOUND", report["blocker_summary"])


if __name__ == "__main__":
    unittest.main()
