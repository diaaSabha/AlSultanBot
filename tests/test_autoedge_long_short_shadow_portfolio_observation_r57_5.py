from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from data.autoedge_long_short_shadow_portfolio_observation_r57_5 import (
    OUTPUT_CONTRACT_JSON,
    OUTPUT_OBSERVATIONS_CSV,
    OUTPUT_REPORT_JSON,
    OUTPUT_WINDOWS_CSV,
    SOURCE_R57_4_REPORT_JSON,
    SOURCE_R57_4_TIMELINE_CSV,
    equity_and_drawdown,
    run_review,
    safety_review,
)


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    keys: list[str] = []
    for row in rows:
        for key in row:
            if key not in keys:
                keys.append(key)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)


class R57ShadowPortfolioObservationTests(unittest.TestCase):
    def test_equity_and_drawdown_computes_drawdown(self) -> None:
        equity, max_dd, start, end = equity_and_drawdown([2.0, -1.0, -3.0, 1.0])
        self.assertEqual(equity[-1], -1.0)
        self.assertEqual(max_dd, 4.0)
        self.assertEqual(start, 0)
        self.assertEqual(end, 2)

    def test_safety_review_is_read_only(self) -> None:
        review = safety_review()
        self.assertTrue(review["safety_review_passed"])
        self.assertFalse(review["network_used"])
        self.assertFalse(review["real_order_request_created"])
        self.assertFalse(review["live_trading"])
        self.assertFalse(review["runtime_activation_created"])

    def test_run_review_passes_with_valid_r57_4_shadow_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory" / "auto_edge_discovery_engine_r56"
            write_json(memory / SOURCE_R57_4_REPORT_JSON, {
                "r57_4_passed": True,
                "portfolio_hedge_replay_passed": True,
                "source_long_counter_edge_candidate_found": True,
                "source_short_delta_exposure_detected": True,
                "source_long_counter_edge_required": True,
                "selected_candidate_id": "R57_2_LONG_R57_2_MARKET_BREADTH_UPSIDE_Q90",
                "selected_mechanism": "MARKET_WIDE_UPSIDE_BREADTH",
                "selected_hedge_fit_score": 84.0,
                "selected_candidate_avg_net_r": 0.07790029,
                "short_only_net_r": 59.530622,
                "long_overlay_net_r": 47.285476,
                "hedged_net_r": 106.816098,
                "short_only_max_drawdown_r": 35.956781,
                "hedged_max_drawdown_r": 25.596042,
                "drawdown_reduction_r": 10.360739,
                "drawdown_reduction_percent": 28.814423,
                "net_r_preservation_percent": 179.430509,
                "short_closed_observation_count": 1290,
                "long_overlay_event_count": 607,
            })
            rows = []
            for idx in range(120):
                rows.append({
                    "sequence": idx + 1,
                    "event_id": f"E{idx+1}",
                    "symbol": "BTCUSDT" if idx % 2 == 0 else "ETHUSDT",
                    "short_edge_id": "EDGE_1" if idx % 2 == 0 else "EDGE_2",
                    "short_net_r": -0.20 if idx % 3 == 0 else 0.35,
                    "long_overlay_r": 0.07790029 if idx % 3 == 0 else 0.0,
                    "hedged_net_r": (-0.20 + 0.07790029) if idx % 3 == 0 else 0.35,
                })
            write_csv(memory / SOURCE_R57_4_TIMELINE_CSV, rows)

            report = run_review(root, memory, overwrite=True)
            self.assertTrue(report["r57_5_passed"])
            self.assertTrue(report["shadow_observation_passed"])
            self.assertEqual(report["selected_mechanism"], "MARKET_WIDE_UPSIDE_BREADTH")
            self.assertGreaterEqual(report["shadow_observation_count"], 100)
            self.assertEqual(report["blocker_summary"], [])
            self.assertTrue((memory / OUTPUT_REPORT_JSON).exists())
            self.assertTrue((memory / OUTPUT_OBSERVATIONS_CSV).exists())
            self.assertTrue((memory / OUTPUT_WINDOWS_CSV).exists())
            self.assertTrue((memory / OUTPUT_CONTRACT_JSON).exists())

    def test_run_review_blocks_when_source_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory" / "auto_edge_discovery_engine_r56"
            report = run_review(root, memory, overwrite=True)
            self.assertFalse(report["r57_5_passed"])
            self.assertIn("SOURCE_R57_4_REPORT_MISSING", report["blocker_summary"])
            self.assertIn("SOURCE_R57_4_NOT_PASSED", report["blocker_summary"])


if __name__ == "__main__":
    unittest.main()
