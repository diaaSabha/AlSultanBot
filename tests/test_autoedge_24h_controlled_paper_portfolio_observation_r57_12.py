from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from data.autoedge_24h_controlled_paper_portfolio_observation_r57_12 import (
    OUTPUT_DIR,
    compute_unrealized_r,
    run_default_24h_controlled_paper_portfolio_observation,
)


class R5712ObservationTests(unittest.TestCase):
    def _seed(self, root: Path, max_positions: int = 5) -> Path:
        mem = root / OUTPUT_DIR
        mem.mkdir(parents=True, exist_ok=True)
        report = {
            "r57_11_passed": True,
            "signal_pump_started": True,
            "ledger_writer_started": True,
            "price_integrity_passed": True,
            "risk_engine_final_authority": True,
            "max_paper_positions": max_positions,
            "max_paper_capital_usd": 10000.0,
            "portfolio_edge_count": 3,
            "short_edge_count": 2,
            "long_edge_count": 1,
            "paper_portfolio_started": True,
        }
        state = {
            "session_id": "TEST_SESSION",
            "paper_portfolio_started": True,
            "max_paper_positions": max_positions,
        }
        (mem / "r57_11_controlled_public_paper_portfolio_signal_pump_ledger_writer_report.json").write_text(json.dumps(report), encoding="utf-8")
        (mem / "r57_11_paper_portfolio_runtime_state.json").write_text(json.dumps(state), encoding="utf-8")
        open_rows = [
            {
                "created_utc": "2026-01-01T00:00:00+00:00",
                "session_id": "TEST_SESSION",
                "paper_position_id": "P1",
                "edge_id": "EDGE_1_R55_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT",
                "edge_slot": "SHORT_EDGE_1",
                "mechanism": "LIQUIDATION_CASCADE",
                "symbol": "BTCUSDT",
                "direction": "SELL_PAPER",
                "entry_price": "68120.50",
                "latest_price": "68120.50",
                "entry_price_source_field": "lastPrice",
                "latest_price_source_field": "lastPrice",
                "risk_budget_usd": "100.0",
                "unrealized_r": "0.0",
                "status": "OPEN_PAPER_OBSERVATION",
            },
            {
                "created_utc": "2026-01-01T00:00:00+00:00",
                "session_id": "TEST_SESSION",
                "paper_position_id": "P2",
                "edge_id": "R57_2_LONG_R57_2_MARKET_BREADTH_UPSIDE_Q90",
                "edge_slot": "LONG_HEDGE_EDGE",
                "mechanism": "MARKET_WIDE_UPSIDE_BREADTH",
                "symbol": "ETHUSDT",
                "direction": "BUY_PAPER",
                "entry_price": "3542.20",
                "latest_price": "3542.20",
                "entry_price_source_field": "lastPrice",
                "latest_price_source_field": "lastPrice",
                "risk_budget_usd": "100.0",
                "unrealized_r": "0.0",
                "status": "OPEN_PAPER_OBSERVATION",
            },
        ]
        with (mem / "r57_11_open_positions.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(open_rows[0].keys()))
            writer.writeheader()
            writer.writerows(open_rows)
        with (mem / "r57_11_paper_portfolio_ledger.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(open_rows[0].keys()) + ["ledger_event"])
            writer.writeheader()
            for row in open_rows:
                out = dict(row)
                out["ledger_event"] = "OPEN_PAPER_OBSERVATION"
                writer.writerow(out)
        return mem

    def test_default_observation_passes_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed(root)
            rep = run_default_24h_controlled_paper_portfolio_observation(root=root, overwrite=True, cycles=1)
            self.assertTrue(rep["r57_12_passed"])
            self.assertTrue(rep["observation_started"])
            self.assertEqual(rep["network_used"], False)
            self.assertEqual(rep["max_paper_positions"], 5)
            self.assertEqual(rep["paper_order_request_created"], False)
            self.assertEqual(rep["real_order_submitted"], False)
            self.assertTrue((root / OUTPUT_DIR / "r57_12_open_positions.csv").exists())

    def test_cap_mismatch_holds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed(root, max_positions=5)
            rep = run_default_24h_controlled_paper_portfolio_observation(root=root, overwrite=True, max_paper_positions=3)
            self.assertFalse(rep["r57_12_passed"])
            self.assertIn("REQUESTED_MAX_POSITIONS_DOES_NOT_MATCH_SOURCE_CAP", rep["blocker_summary"])

    def test_r_calculation_short_and_long(self):
        self.assertAlmostEqual(compute_unrealized_r("SELL_PAPER", 100.0, 99.5), 1.0)
        self.assertAlmostEqual(compute_unrealized_r("SELL_PAPER", 100.0, 100.5), -1.0)
        self.assertAlmostEqual(compute_unrealized_r("BUY_PAPER", 100.0, 100.5), 1.0)
        self.assertAlmostEqual(compute_unrealized_r("BUY_PAPER", 100.0, 99.5), -1.0)

    def test_append_mode_continues_r57_12_open_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed(root)
            rep1 = run_default_24h_controlled_paper_portfolio_observation(root=root, overwrite=True, cycles=1)
            rep2 = run_default_24h_controlled_paper_portfolio_observation(root=root, append=True, cycles=1)
            self.assertTrue(rep1["r57_12_passed"])
            self.assertTrue(rep2["r57_12_passed"])
            self.assertEqual(rep2["requested_cycle_count"], 1)

    def test_source_missing_holds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rep = run_default_24h_controlled_paper_portfolio_observation(root=root, overwrite=True)
            self.assertFalse(rep["r57_12_passed"])
            self.assertIn("SOURCE_R57_11_REPORT_MISSING", rep["blocker_summary"])


if __name__ == "__main__":
    unittest.main()
