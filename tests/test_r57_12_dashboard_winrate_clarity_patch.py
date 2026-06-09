
import csv
import json
import tempfile
import unittest
from pathlib import Path

from dashboard import r57_12_read_only_dashboard as d

class R57DashboardWinRateClarityPatchTests(unittest.TestCase):
    def make_root(self):
        root = Path(tempfile.mkdtemp())
        mem = root / "memory" / "auto_edge_discovery_engine_r56"
        mem.mkdir(parents=True)
        (mem / "r57_12_24h_controlled_paper_portfolio_observation_report.json").write_text(json.dumps({
            "portfolio_edge_count": 3, "short_edge_count": 2, "long_edge_count": 1,
            "max_paper_capital_usd": 10000, "max_paper_positions": 5,
            "market_source": "BINANCE_PUBLIC_24HR_TICKER", "normalized_price_source_field": "lastPrice",
            "price_integrity_passed": True, "kill_switch_triggered": False,
            "paper_order_request_created": False, "real_order_request_created": False,
            "real_order_submitted": False, "live_trading": False, "runtime_activation_created": False,
            "r57_12_passed": True,
        }), encoding="utf-8")
        with (mem / "r57_12_open_positions.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["paper_position_id","symbol","direction","edge_slot","mechanism","entry_price","latest_price","unrealized_r","paper_unrealized_pnl_usd","age_cycles","last_update_at"])
            w.writeheader()
            w.writerow({"paper_position_id":"p1","symbol":"BTCUSDT","direction":"BUY_PAPER","edge_slot":"LONG_HEDGE_EDGE","mechanism":"M","entry_price":"1","latest_price":"2","unrealized_r":"0.1","paper_unrealized_pnl_usd":"10","age_cycles":"1","last_update_at":"t"})
            w.writerow({"paper_position_id":"p2","symbol":"BNBUSDT","direction":"SELL_PAPER","edge_slot":"SHORT_EDGE_2","mechanism":"M","entry_price":"1","latest_price":"2","unrealized_r":"-0.2","paper_unrealized_pnl_usd":"-20","age_cycles":"1","last_update_at":"t"})
        with (mem / "r57_12_closed_positions.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["paper_position_id","symbol","direction","edge_slot","mechanism","entry_price","exit_price","realized_r","paper_pnl_usd","close_reason","closed_utc"])
            w.writeheader()
            w.writerow({"paper_position_id":"c1","symbol":"SOLUSDT","direction":"SELL_PAPER","edge_slot":"SHORT_EDGE_1","mechanism":"M","entry_price":"1","exit_price":"2","realized_r":"-1.0","paper_pnl_usd":"-100","close_reason":"STOP","closed_utc":"t"})
        return root

    def test_closed_win_rate_is_closed_only(self):
        payload = d.collect_dashboard_payload(self.make_root())
        self.assertEqual(payload["closed_win_rate_percent"], 0.0)
        self.assertEqual(payload["win_rate_scope"], "closed_positions_only")
        self.assertEqual(payload["wins"], 0)
        self.assertEqual(payload["losses"], 1)

    def test_open_positive_share_is_separate(self):
        payload = d.collect_dashboard_payload(self.make_root())
        self.assertEqual(payload["open_position_positive_share_percent"], 50.0)
        self.assertEqual(payload["open_positive_count"], 1)
        self.assertEqual(payload["open_negative_count"], 1)
        self.assertEqual(payload["open_position_share_scope"], "open_positions_unrealized_only")

    def test_total_pnl_formula_unchanged(self):
        payload = d.collect_dashboard_payload(self.make_root())
        self.assertAlmostEqual(payload["realized_closed_pnl_usd"], -100.0)
        self.assertAlmostEqual(payload["open_unrealized_pnl_usd"], -10.0)
        self.assertAlmostEqual(payload["total_session_pnl_usd"], -110.0)

    def test_render_contains_clear_labels(self):
        html = d.render_html(d.collect_dashboard_payload(self.make_root()))
        self.assertIn("Closed Win Rate", html)
        self.assertIn("Open Positive Share", html)
        self.assertIn("closed only", html)
        self.assertIn("open only", html)

    def test_dashboard_remains_read_only(self):
        payload = d.collect_dashboard_payload(self.make_root())
        self.assertTrue(payload["dashboard_read_only"])
        self.assertFalse(payload["payload_writer_enabled"])
        self.assertFalse(payload["market_data_fetch_enabled"])
        self.assertFalse(payload["order_endpoint_used"])
        self.assertFalse(payload["live_trading"])

if __name__ == "__main__":
    unittest.main()
