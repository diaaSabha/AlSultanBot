import csv
import json
import tempfile
import unittest
from pathlib import Path

from data.autoedge_long_short_portfolio_hedge_replay_r57_4 import (
    OUTPUT_REPORT_JSON,
    SOURCE_R56_15_R3_CLOSED_CSV,
    SOURCE_R56_16_REPORT_JSON,
    SOURCE_R57_2_HOLDOUT_CSV,
    SOURCE_R57_3_REPORT_JSON,
    SOURCE_R57_3_SELECTED_CSV,
    run_review,
)


class R57LongShortPortfolioHedgeReplayTests(unittest.TestCase):
    def _write_json(self, path: Path, payload: dict):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload), encoding="utf-8")

    def _write_csv(self, path: Path, rows: list[dict]):
        path.parent.mkdir(parents=True, exist_ok=True)
        keys = []
        for row in rows:
            for key in row:
                if key not in keys:
                    keys.append(key)
        with path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=keys)
            writer.writeheader()
            writer.writerows(rows)

    def _seed_sources(self, root: Path, memory: Path, event_count: int = 8, avg_net_r: float = 0.75):
        self._write_json(memory / SOURCE_R57_3_REPORT_JSON, {
            "r57_3_passed": True,
            "r57_3_decision": "R57_3_LONG_COUNTER_EDGE_CATALOG_REVIEW_PASSED_READY_FOR_R57_4_PORTFOLIO_HEDGE_REPLAY_NO_ACTIVATION",
            "source_long_counter_edge_candidate_found": True,
            "source_short_delta_exposure_detected": True,
            "source_long_counter_edge_required": True,
            "source_max_drawdown_r": 8.0,
            "selected_candidate_id": "R57_2_LONG_MARKET_BREADTH_UPSIDE_Q90",
            "selected_mechanism": "MARKET_WIDE_UPSIDE_BREADTH",
            "selected_hedge_fit_score": 84.0,
            "selected_holdout_avg_net_r": avg_net_r,
        })
        self._write_json(memory / SOURCE_R56_16_REPORT_JSON, {
            "r56_16_passed": True,
            "short_delta_exposure_detected": True,
            "long_counter_edge_required": True,
            "max_drawdown_r": 8.0,
        })
        self._write_csv(memory / SOURCE_R57_3_SELECTED_CSV, [{
            "candidate_id": "R57_2_LONG_MARKET_BREADTH_UPSIDE_Q90",
            "mechanism": "MARKET_WIDE_UPSIDE_BREADTH",
            "hedge_fit_score": "84.0",
            "holdout_avg_net_r": str(avg_net_r),
        }])
        self._write_csv(memory / SOURCE_R57_2_HOLDOUT_CSV, [{
            "candidate_id": "R57_2_LONG_MARKET_BREADTH_UPSIDE_Q90",
            "mechanism": "MARKET_WIDE_UPSIDE_BREADTH",
            "holdout_event_count": str(event_count),
            "holdout_avg_net_r": str(avg_net_r),
        }])
        rows = []
        net_rs = [3.0, -1.2, -1.1, -1.0, -0.9, 2.6, -1.3, -0.8, 3.8, -0.7, 4.0]
        for idx, val in enumerate(net_rs):
            rows.append({
                "observation_id": f"OBS-{idx}",
                "opened_at": f"2026-06-06T00:{idx:02d}:00+00:00",
                "closed_at": f"2026-06-06T00:{idx+1:02d}:00+00:00",
                "open_cycle": str(idx),
                "close_cycle": str(idx+1),
                "edge_id": "SHORT_EDGE",
                "mechanism": "LIQUIDATION_CASCADE",
                "symbol": "BTCUSDT",
                "direction": "SELL_PAPER",
                "net_r": str(val),
            })
        self._write_csv(memory / SOURCE_R56_15_R3_CLOSED_CSV, rows)

    def test_replay_passes_with_selected_long_candidate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory" / "auto_edge_discovery_engine_r56"
            self._seed_sources(root, memory)
            report = run_review(root, memory, overwrite=True)
            self.assertTrue(report["source_r57_3_passed"])
            self.assertEqual(report["selected_mechanism"], "MARKET_WIDE_UPSIDE_BREADTH")
            self.assertGreater(report["long_overlay_event_count"], 0)
            self.assertGreater(report["drawdown_reduction_r"], 0)
            self.assertTrue(report["r57_4_passed"])
            self.assertFalse(report["paper_order_request_created"])
            self.assertFalse(report["live_trading"])
            self.assertTrue((memory / OUTPUT_REPORT_JSON).exists())

    def test_blocks_when_r57_3_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory" / "auto_edge_discovery_engine_r56"
            memory.mkdir(parents=True)
            self._write_csv(memory / SOURCE_R56_15_R3_CLOSED_CSV, [{"closed_at": "t", "close_cycle": "1", "symbol": "BTCUSDT", "net_r": "-1"}])
            report = run_review(root, memory, overwrite=True)
            self.assertFalse(report["r57_4_passed"])
            self.assertIn("SOURCE_R57_3_REPORT_MISSING", report["blocker_summary"])

    def test_blocks_when_long_avg_not_positive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory" / "auto_edge_discovery_engine_r56"
            self._seed_sources(root, memory, event_count=4, avg_net_r=0.0)
            report = run_review(root, memory, overwrite=True)
            self.assertFalse(report["r57_4_passed"])
            self.assertIn("SELECTED_LONG_COUNTER_EDGE_AVG_NET_R_NOT_POSITIVE", report["blocker_summary"])

    def test_cached_report_returned_without_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory" / "auto_edge_discovery_engine_r56"
            memory.mkdir(parents=True)
            cached = {"r57_4_passed": True, "cached": True}
            self._write_json(memory / OUTPUT_REPORT_JSON, cached)
            report = run_review(root, memory, overwrite=False)
            self.assertTrue(report["cached"])


if __name__ == "__main__":
    unittest.main()
