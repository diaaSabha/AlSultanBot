
from __future__ import annotations
import csv
import json
import tempfile
import unittest
from pathlib import Path

from dashboard.r57_12_r1_read_only_dashboard import build_snapshot, render_html, write_once


class R5712R1DashboardTests(unittest.TestCase):
    def make_root(self):
        tmp = tempfile.TemporaryDirectory()
        root = Path(tmp.name)
        mem = root / "memory" / "auto_edge_discovery_engine_r56"
        mem.mkdir(parents=True)
        report = {
            "session_id": "SESSION-R57-12-R1",
            "market_source": "BINANCE_PUBLIC_24HR_TICKER",
            "normalized_price_source_field": "lastPrice",
            "max_paper_capital_usd": 10000,
            "max_paper_positions": 5,
            "portfolio_edge_count": 3,
            "short_edge_count": 2,
            "long_edge_count": 1,
            "position_ttl_cycles": 5,
            "minimum_close_age_cycles": 2,
            "continuous_pump_refill_enabled": True,
            "price_integrity_passed": True,
            "kill_switch_triggered": False,
        }
        (mem / "r57_12_r1_24h_controlled_paper_portfolio_observation_report.json").write_text(json.dumps(report), encoding="utf-8")
        with (mem / "r57_12_r1_open_positions.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["paper_position_id","edge_slot","symbol","status","unrealized_r","paper_unrealized_pnl_usd"])
            writer.writeheader()
            writer.writerow({"paper_position_id":"p1","edge_slot":"LONG_HEDGE_EDGE","symbol":"BTCUSDT","status":"OPEN_PAPER_OBSERVATION","unrealized_r":"0.25","paper_unrealized_pnl_usd":"25"})
            writer.writerow({"paper_position_id":"p2","edge_slot":"SHORT_EDGE_1","symbol":"ETHUSDT","status":"OPEN_PAPER_OBSERVATION","unrealized_r":"-0.10","paper_unrealized_pnl_usd":"-10"})
        with (mem / "r57_12_r1_closed_positions.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["paper_position_id","edge_slot","symbol","status","realized_r","paper_pnl_usd"])
            writer.writeheader()
            writer.writerow({"paper_position_id":"c1","edge_slot":"SHORT_EDGE_2","symbol":"SOLUSDT","status":"CLOSED_PAPER_OBSERVATION","realized_r":"-1.0","paper_pnl_usd":"-100"})
            writer.writerow({"paper_position_id":"c2","edge_slot":"SHORT_EDGE_1","symbol":"BNBUSDT","status":"CLOSED_PAPER_OBSERVATION","realized_r":"0.5","paper_pnl_usd":"50"})
        return tmp, root

    def test_pnl_formula(self):
        tmp, root = self.make_root()
        self.addCleanup(tmp.cleanup)
        snap = build_snapshot(root)
        self.assertAlmostEqual(snap.open_unrealized_pnl_usd, 15.0)
        self.assertAlmostEqual(snap.closed_realized_pnl_usd, -50.0)
        self.assertAlmostEqual(snap.total_session_pnl_usd, -35.0)
        self.assertAlmostEqual(snap.total_session_r, -0.35)

    def test_old_style_ttl_visible(self):
        tmp, root = self.make_root()
        self.addCleanup(tmp.cleanup)
        snap = build_snapshot(root)
        self.assertEqual(snap.position_ttl_cycles, 5)
        self.assertEqual(snap.minimum_close_age_cycles, 2)
        self.assertTrue(snap.continuous_pump_refill_enabled)

    def test_rates_and_html_labels(self):
        tmp, root = self.make_root()
        self.addCleanup(tmp.cleanup)
        snap = build_snapshot(root)
        self.assertAlmostEqual(snap.closed_win_rate_percent, 50.0)
        self.assertAlmostEqual(snap.open_positive_share_percent, 50.0)
        html = render_html(snap)
        self.assertIn("Closed Win Rate", html)
        self.assertIn("Open Positive Share", html)
        self.assertIn("Total Portfolio", html)
        self.assertIn("Edge Portfolio Overview", html)

    def test_write_once_creates_preview(self):
        tmp, root = self.make_root()
        self.addCleanup(tmp.cleanup)
        out = write_once(root)
        self.assertTrue(out.exists())
        self.assertTrue((root / "memory" / "auto_edge_discovery_engine_r56" / "r57_12_r1_read_only_dashboard_snapshot.json").exists())


if __name__ == "__main__":
    unittest.main()
