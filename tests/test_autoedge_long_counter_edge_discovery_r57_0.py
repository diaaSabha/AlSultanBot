from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from data.autoedge_long_counter_edge_discovery_r57_0 import main


class R57AutoEdgeLongCounterEdgeDiscoveryTests(unittest.TestCase):
    def _write_source(self, root: Path) -> None:
        mem = root / "memory" / "auto_edge_discovery_engine_r56"
        mem.mkdir(parents=True, exist_ok=True)
        (mem / "r56_16_24h_paper_lifecycle_observation_review_report.json").write_text(json.dumps({
            "r56_16_passed": True,
            "short_delta_exposure_detected": True,
            "long_counter_edge_required": True,
            "price_integrity_passed": True,
            "safety_review_passed": True,
            "max_drawdown_r": 35.95,
            "portfolio_net_r_total_dashboard": 59.53,
            "paper_return_percent_dashboard": 119.06,
        }), encoding="utf-8")
        with (mem / "r56_15_r3_closed_observations.csv").open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=["closed_at", "net_r"])
            writer.writeheader()
            for idx in range(10):
                writer.writerow({"closed_at": f"2026-06-06T07:{idx:02d}:00+00:00", "net_r": -0.5 if idx < 5 else 0.2})

    def _write_dataset(self, root: Path) -> Path:
        path = root / "memory" / "bybit_expanded_derivatives_dataset_builder_r55_1" / "r55_1_bybit_expanded_derivatives_feature_dataset.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=[
                "timestamp_utc", "symbol", "long_net_r", "funding_rate", "open_interest_change",
                "rsi", "price_return", "volume_ratio", "liquidation_proxy", "adx",
            ])
            writer.writeheader()
            # Train: negative funding + positive OI is profitable for long.
            for idx in range(140):
                edge = idx % 4 == 0
                writer.writerow({
                    "timestamp_utc": f"2026-01-01T{idx % 24:02d}:00:00+00:00",
                    "symbol": "ETHUSDT" if idx % 2 else "BTCUSDT",
                    "long_net_r": 0.42 if edge else -0.07,
                    "funding_rate": -0.002 if edge else 0.0003,
                    "open_interest_change": 0.8 if edge else -0.1,
                    "rsi": 28 if edge else 55,
                    "price_return": -0.003 if edge else 0.001,
                    "volume_ratio": 2.0 if edge else 0.7,
                    "liquidation_proxy": 3.0 if edge else 0.1,
                    "adx": 30 if edge else 15,
                })
            # Holdout preserves the same broad relationship.
            for idx in range(60):
                edge = idx % 3 == 0
                writer.writerow({
                    "timestamp_utc": f"2026-02-01T{idx % 24:02d}:00:00+00:00",
                    "symbol": "ETHUSDT" if idx % 2 else "BTCUSDT",
                    "long_net_r": 0.38 if edge else -0.04,
                    "funding_rate": -0.0025 if edge else 0.0002,
                    "open_interest_change": 0.9 if edge else -0.2,
                    "rsi": 25 if edge else 58,
                    "price_return": -0.004 if edge else 0.001,
                    "volume_ratio": 2.3 if edge else 0.6,
                    "liquidation_proxy": 3.2 if edge else 0.1,
                    "adx": 32 if edge else 14,
                })
        return path

    def test_module_finds_long_candidate_without_activation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_source(root)
            self._write_dataset(root)
            rc = main(["--root", str(root), "--overwrite", "--min-train-events", "10", "--min-holdout-events", "8"])
            self.assertEqual(rc, 0)
            report_path = root / "memory" / "auto_edge_discovery_engine_r56" / "r57_0_autoedge_long_counter_edge_discovery_report.json"
            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertTrue(report["source_r56_16_passed"])
            self.assertEqual(report["direction_scope"], "LONG_ONLY")
            self.assertFalse(report["holdout_touched_for_selection"])
            self.assertFalse(report["best_net_r_used_for_direction_selection"])
            self.assertFalse(report["paper_order_request_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["live_trading"])
            self.assertTrue(report["long_counter_edge_candidate_found"])

    def test_rejects_best_net_r_without_directional_long_label(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_source(root)
            dataset_dir = root / "memory" / "bybit_expanded_derivatives_dataset_builder_r55_1"
            dataset_dir.mkdir(parents=True, exist_ok=True)
            with (dataset_dir / "r55_1_bybit_expanded_derivatives_feature_dataset.csv").open("w", encoding="utf-8", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=["symbol", "best_net_r", "funding_rate", "open_interest_change"])
                writer.writeheader(); writer.writerow({"symbol":"BTCUSDT", "best_net_r":"1", "funding_rate":"-0.1", "open_interest_change":"1"})
            rc = main(["--root", str(root), "--overwrite"])
            self.assertEqual(rc, 0)
            report = json.loads((root / "memory" / "auto_edge_discovery_engine_r56" / "r57_0_autoedge_long_counter_edge_discovery_report.json").read_text(encoding="utf-8"))
            self.assertFalse(report["best_net_r_used_for_direction_selection"])
            self.assertIn("DIRECTIONAL_LONG_NET_R_LABEL_NOT_FOUND", report["blocker_summary"])

    def test_outputs_expected_csv_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_source(root)
            self._write_dataset(root)
            main(["--root", str(root), "--overwrite", "--min-train-events", "10", "--min-holdout-events", "8"])
            mem = root / "memory" / "auto_edge_discovery_engine_r56"
            for name in [
                "r57_0_long_candidates_train.csv",
                "r57_0_long_candidates_holdout.csv",
                "r57_0_long_portfolio_overlap_review.csv",
                "r57_0_long_counter_edge_readiness.csv",
                "r57_0_frozen_long_search_space.csv",
            ]:
                self.assertTrue((mem / name).exists(), name)

    def test_source_gate_blocks_when_r56_16_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_dataset(root)
            main(["--root", str(root), "--overwrite", "--min-train-events", "10", "--min-holdout-events", "8"])
            report = json.loads((root / "memory" / "auto_edge_discovery_engine_r56" / "r57_0_autoedge_long_counter_edge_discovery_report.json").read_text(encoding="utf-8"))
            self.assertIn("SOURCE_R56_16_REPORT_NOT_FOUND", report["blocker_summary"])
            self.assertFalse(report["r57_0_passed"])


if __name__ == "__main__":
    unittest.main()
