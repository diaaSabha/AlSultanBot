from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from data.autoedge_long_counter_edge_data_enrichment_r57_2 import (
    DEFAULT_MEMORY_SUBDIR,
    VERSION,
    compute_enriched_features,
    run_review,
    safe_numeric_feature_columns,
)


class R57LongCounterEdgeDataEnrichmentTests(unittest.TestCase):
    def _write_source(self, memory: Path) -> None:
        memory.mkdir(parents=True, exist_ok=True)
        (memory / "r57_1_long_counter_edge_feature_expansion_report.json").write_text(
            json.dumps(
                {
                    "feature_expansion_completed": True,
                    "source_ready_for_feature_expansion": True,
                    "source_short_delta_exposure_detected": True,
                    "source_long_counter_edge_required": True,
                    "source_max_drawdown_r": 35.956781,
                    "long_counter_edge_candidate_found": False,
                    "next_step_allowed": "R57_2_LONG_COUNTER_EDGE_DATA_ENRICHMENT_RESEARCH_NO_ACTIVATION",
                }
            ),
            encoding="utf-8",
        )

    def test_version(self):
        self.assertEqual(VERSION, "0.45.7.57-r57.2")

    def test_enrichment_creates_current_prior_only_features(self):
        rows = []
        for i in range(12):
            rows.append(
                {
                    "timestamp": str(i // 3),
                    "symbol": "BTCUSDT" if i % 2 == 0 else "ETHUSDT",
                    "funding_rate": str(-0.02 + i * 0.0005),
                    "open_interest": str(1000 + i * 10),
                    "price": str(100 + i),
                    "volume": str(500 + i * 25),
                    "rsi": str(30 + i),
                    "long_net_r": "0.1",
                }
            )
        enriched, features, coverage = compute_enriched_features(rows, 8, list(rows[0].keys()), "long_net_r")
        self.assertIn("r57_2_short_squeeze_proxy", features)
        self.assertIn("r57_2_market_breadth_upside", features)
        self.assertIn("r57_2_btc_eth_lead_upside_proxy", features)
        self.assertEqual(len(enriched), len(rows))
        self.assertTrue(coverage)
        for row in enriched:
            self.assertIn("r57_2_multi_signal_long_pressure", row)

    def test_forbidden_features_are_excluded(self):
        rows = [{"feature_a": str(i), "best_net_r": str(i), "short_net_r": str(i), "long_net_r": "0.1"} for i in range(100)]
        features = safe_numeric_feature_columns(rows, list(rows[0].keys()), "long_net_r")
        self.assertIn("feature_a", features)
        self.assertNotIn("best_net_r", features)
        self.assertNotIn("short_net_r", features)
        self.assertNotIn("long_net_r", features)

    def test_run_review_blocks_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dataset = root / "dataset.csv"
            with dataset.open("w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=["symbol", "price", "long_net_r"])
                writer.writeheader()
                for i in range(100):
                    writer.writerow({"symbol": "BTCUSDT", "price": 100 + i, "long_net_r": "0.1"})
            report = run_review(root, root / DEFAULT_MEMORY_SUBDIR, dataset, overwrite=True)
            self.assertFalse(report["r57_2_passed"])
            self.assertIn("SOURCE_R57_1_REPORT_MISSING", report["blocker_summary"])

    def test_run_review_can_validate_synthetic_enriched_long_edge(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / DEFAULT_MEMORY_SUBDIR
            self._write_source(memory)
            dataset = root / "dataset.csv"
            with dataset.open("w", encoding="utf-8", newline="") as f:
                fieldnames = ["timestamp", "symbol", "funding_rate", "open_interest", "price", "volume", "rsi", "liquidation_proxy", "long_net_r", "best_net_r", "short_net_r"]
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                prices = {"BTCUSDT": 100.0, "ETHUSDT": 50.0, "SOLUSDT": 20.0}
                for i in range(1600):
                    sym = ["BTCUSDT", "ETHUSDT", "SOLUSDT"][i % 3]
                    pattern = i % 8 in {0, 1}
                    if pattern:
                        prices[sym] *= 1.012
                    else:
                        prices[sym] *= 0.999
                    writer.writerow(
                        {
                            "timestamp": i // 3,
                            "symbol": sym,
                            "funding_rate": -0.035 if pattern else 0.005,
                            "open_interest": 10000 + i * (6 if pattern else 1),
                            "price": round(prices[sym], 6),
                            "volume": 5000 + i * (30 if pattern else 2),
                            "rsi": 28 if pattern else 58,
                            "liquidation_proxy": 12 if pattern else 0,
                            "long_net_r": 0.65 if pattern else -0.08,
                            "best_net_r": 999,
                            "short_net_r": -999,
                        }
                    )
            report = run_review(root, memory, dataset, overwrite=True)
            self.assertTrue(report["data_enrichment_completed"])
            self.assertEqual(report["forbidden_search_space_count"], 0)
            self.assertGreater(report["selected_train_candidate_count"], 0)
            self.assertGreater(report["holdout_validated_candidate_count"], 0)
            self.assertTrue(report["long_counter_edge_candidate_found"])
            self.assertTrue(report["r57_2_passed"])
            self.assertFalse(report["paper_order_request_created"])
            self.assertFalse(report["live_trading"])


if __name__ == "__main__":
    unittest.main()
