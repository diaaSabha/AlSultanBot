from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from dashboard.r57_12_read_only_dashboard import collect_dashboard_payload, render_html, run_once


class R5712DashboardTotalOpenPnlSplitPatchTests(unittest.TestCase):
    def _make_mem(self, root: Path) -> Path:
        mem = root / "memory" / "auto_edge_discovery_engine_r56"
        mem.mkdir(parents=True)
        return mem

    def _seed_current_example(self, mem: Path) -> None:
        (mem / "r57_12_24h_controlled_paper_portfolio_observation_report.json").write_text(json.dumps({
            "r57_12_passed": True,
            "portfolio_edge_count": 3,
            "short_edge_count": 2,
            "long_edge_count": 1,
            "max_paper_positions": 5,
            "market_source": "BINANCE_PUBLIC_24HR_TICKER",
            "normalized_price_source_field": "lastPrice",
            "price_integrity_passed": True,
            "open_position_count": 4,
            "closed_position_count": 1,
            # These source fields must not override row-based dashboard totals.
            "total_unrealized_r": 999,
            "total_unrealized_pnl_usd": 999,
        }), encoding="utf-8")
        with (mem / "r57_12_open_positions.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["symbol", "edge_slot", "unrealized_r", "paper_unrealized_pnl_usd"])
            writer.writeheader()
            writer.writerow({"symbol": "BTCUSDT", "edge_slot": "LONG_HEDGE_EDGE", "unrealized_r": "-0.104033", "paper_unrealized_pnl_usd": "-10.4033"})
            writer.writerow({"symbol": "BTCUSDT", "edge_slot": "SHORT_EDGE_1", "unrealized_r": "0.104033", "paper_unrealized_pnl_usd": "10.4033"})
            writer.writerow({"symbol": "BNBUSDT", "edge_slot": "SHORT_EDGE_2", "unrealized_r": "0.031358", "paper_unrealized_pnl_usd": "3.1358"})
            writer.writerow({"symbol": "BTCUSDT", "edge_slot": "SHORT_EDGE_2", "unrealized_r": "0.104033", "paper_unrealized_pnl_usd": "10.4033"})
        with (mem / "r57_12_closed_positions.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["symbol", "edge_slot", "realized_r", "paper_pnl_usd"])
            writer.writeheader()
            writer.writerow({"symbol": "SOLUSDT", "edge_slot": "SHORT_EDGE_1", "realized_r": "-1.166937", "paper_pnl_usd": "-116.6937"})

    def test_dashboard_splits_open_unrealized_and_total_session_pnl(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mem = self._make_mem(root)
            self._seed_current_example(mem)
            payload = collect_dashboard_payload(root)
            self.assertAlmostEqual(payload["closed_realized_r"], -1.166937, places=6)
            self.assertAlmostEqual(payload["open_unrealized_r"], 0.135391, places=6)
            self.assertAlmostEqual(payload["total_session_r"], -1.031546, places=6)
            self.assertAlmostEqual(payload["realized_closed_pnl_usd"], -116.6937, places=4)
            self.assertAlmostEqual(payload["open_unrealized_pnl_usd"], 13.5391, places=4)
            self.assertAlmostEqual(payload["total_session_pnl_usd"], -103.1546, places=4)
            self.assertEqual(payload["total_session_pnl_formula"], "realized_closed_pnl_usd + open_unrealized_pnl_usd")
            self.assertEqual(payload["total_session_r_formula"], "closed_realized_r + open_unrealized_r")
            self.assertTrue(payload["total_session_formula_passed"])

    def test_html_uses_clear_labels_not_ambiguous_paper_pnl_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mem = self._make_mem(root)
            self._seed_current_example(mem)
            html = render_html(collect_dashboard_payload(root))
            self.assertIn("Open Unrealized PnL", html)
            self.assertIn("Total Session PnL", html)
            self.assertIn("Open Unrealized R", html)
            self.assertIn("Total Session R", html)
            self.assertIn("current open portfolio only", html)
            self.assertIn("closed realized + open unrealized", html)
            self.assertIn("$13.54", html)
            self.assertIn("$-103.15", html)

    def test_dashboard_remains_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            payload = collect_dashboard_payload(Path(tmp))
            self.assertTrue(payload["dashboard_read_only"])
            self.assertFalse(payload["payload_writer_enabled"])
            self.assertFalse(payload["market_data_fetch_enabled"])
            self.assertFalse(payload["order_endpoint_used"])
            self.assertFalse(payload["real_order_request_created"])
            self.assertFalse(payload["real_order_submitted"])
            self.assertFalse(payload["live_trading"])

    def test_run_once_writes_snapshot_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "snapshot.json"
            payload = run_once(root, out, progress=False)
            self.assertTrue(out.exists())
            self.assertTrue(payload["dashboard_read_only"])
            self.assertIn("total_session_pnl_usd", payload)


if __name__ == "__main__":
    unittest.main()
