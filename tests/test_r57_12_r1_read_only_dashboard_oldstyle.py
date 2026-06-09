from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from dashboard import r57_12_r1_read_only_dashboard as mod


class R5712R1OldStyleDashboardTests(unittest.TestCase):
    def _write_csv(self, path: Path, fieldnames, rows):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for row in rows:
                writer.writerow(row)

    def _make_memory(self, root: Path) -> Path:
        mem = root / "memory" / "auto_edge_discovery_engine_r56"
        mem.mkdir(parents=True, exist_ok=True)
        status = {
            "market_source": "BINANCE_PUBLIC_24HR_TICKER",
            "network_used": True,
            "normalized_price_source_field": "lastPrice",
            "price_integrity_passed": True,
            "paper_order_request_created": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "live_trading": False,
            "max_paper_capital_usd": 10000.0,
            "max_paper_positions": 5,
            "portfolio_edge_count": 3,
            "short_edge_count": 2,
            "long_edge_count": 1,
            "position_ttl_cycles": 5,
            "minimum_close_age_cycles": 2,
            "continuous_pump_refill_enabled": True,
        }
        report = dict(status)
        report.update({"r57_12_r1_passed": True, "total_session_pnl_usd": 25.0, "total_session_r": 0.25})
        (mem / mod.STATUS_FILE).write_text(json.dumps(status), encoding="utf-8")
        (mem / mod.REPORT_FILE).write_text(json.dumps(report), encoding="utf-8")
        open_fields = [
            "created_utc", "last_update_at", "closed_utc", "session_id", "paper_position_id", "edge_id", "edge_slot", "mechanism", "symbol",
            "direction", "entry_price", "latest_price", "exit_price", "entry_price_source_field", "latest_price_source_field", "exit_price_source_field",
            "risk_budget_usd", "age_cycles", "ttl_cycles_remaining", "unrealized_r", "realized_r", "paper_unrealized_pnl_usd", "paper_pnl_usd",
            "close_reason", "status", "paper_order_request_created", "real_order_request_created", "real_order_submitted", "live_trading",
        ]
        self._write_csv(mem / mod.OPEN_FILE, open_fields, [
            {"created_utc":"t0","last_update_at":"t1","session_id":"s","paper_position_id":"p1","edge_id":"EDGE_A","edge_slot":"SHORT_EDGE_1","mechanism":"LIQUIDATION_CASCADE","symbol":"BTCUSDT","direction":"SELL_PAPER","entry_price":"100","latest_price":"99","entry_price_source_field":"lastPrice","latest_price_source_field":"lastPrice","risk_budget_usd":"100","age_cycles":"3","ttl_cycles_remaining":"2","unrealized_r":"0.2","paper_unrealized_pnl_usd":"20","status":"OPEN_PAPER_OBSERVATION"},
            {"created_utc":"t0","last_update_at":"t1","session_id":"s","paper_position_id":"p2","edge_id":"EDGE_B","edge_slot":"LONG_HEDGE_EDGE","mechanism":"MARKET_WIDE_UPSIDE_BREADTH","symbol":"ETHUSDT","direction":"BUY_PAPER","entry_price":"100","latest_price":"99","entry_price_source_field":"lastPrice","latest_price_source_field":"lastPrice","risk_budget_usd":"100","age_cycles":"3","ttl_cycles_remaining":"2","unrealized_r":"-0.1","paper_unrealized_pnl_usd":"-10","status":"OPEN_PAPER_OBSERVATION"},
        ])
        self._write_csv(mem / mod.CLOSED_FILE, open_fields, [
            {"created_utc":"t0","last_update_at":"t1","closed_utc":"t1","session_id":"s","paper_position_id":"p3","edge_id":"EDGE_A","edge_slot":"SHORT_EDGE_1","mechanism":"LIQUIDATION_CASCADE","symbol":"BTCUSDT","direction":"SELL_PAPER","entry_price":"100","latest_price":"101","exit_price":"101","entry_price_source_field":"lastPrice","latest_price_source_field":"lastPrice","exit_price_source_field":"lastPrice","risk_budget_usd":"100","age_cycles":"5","ttl_cycles_remaining":"0","unrealized_r":"-0.5","realized_r":"-0.5","paper_unrealized_pnl_usd":"-50","paper_pnl_usd":"-50","close_reason":"STOP_LOSS_R_REACHED","status":"CLOSED_PAPER_OBSERVATION","paper_order_request_created":"False","real_order_request_created":"False","real_order_submitted":"False","live_trading":"False"},
            {"created_utc":"t0","last_update_at":"t1","closed_utc":"t1","session_id":"s","paper_position_id":"p4","edge_id":"EDGE_B","edge_slot":"LONG_HEDGE_EDGE","mechanism":"MARKET_WIDE_UPSIDE_BREADTH","symbol":"ETHUSDT","direction":"BUY_PAPER","entry_price":"100","latest_price":"101","exit_price":"101","entry_price_source_field":"lastPrice","latest_price_source_field":"lastPrice","exit_price_source_field":"lastPrice","risk_budget_usd":"100","age_cycles":"5","ttl_cycles_remaining":"0","unrealized_r":"0.65","realized_r":"0.65","paper_unrealized_pnl_usd":"65","paper_pnl_usd":"65","close_reason":"TTL_EXPIRED_NORMALIZED_LAST_PRICE","status":"CLOSED_PAPER_OBSERVATION","paper_order_request_created":"False","real_order_request_created":"False","real_order_submitted":"False","live_trading":"False"},
        ])
        self._write_csv(mem / mod.REJECTIONS_FILE, ["created_utc","cycle_id","paper_position_id","symbol","edge_id","rejection_code","detail"], [])
        self._write_csv(mem / mod.RAW_TICKER_FILE, ["created_utc","cycle_id","symbol","lastPrice","priceChangePercent","quoteVolume","normalized_price_source_field","market_source"], [
            {"created_utc":"t1","cycle_id":"c","symbol":"BTCUSDT","lastPrice":"99","priceChangePercent":"1","quoteVolume":"1000","normalized_price_source_field":"lastPrice","market_source":"BINANCE_PUBLIC_24HR_TICKER"}
        ])
        self._write_csv(mem / mod.LEDGER_FILE, open_fields + ["cycle_id","ledger_event"], [])
        return mem

    def test_payload_calculates_oldstyle_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            mem = self._make_memory(Path(tmp))
            payload = mod.build_dashboard_payload(mod.load_r57_12_r1_dashboard_data(mem))
            summary = payload["summary"]
            self.assertEqual(payload["decision"], mod.DECISION_READY)
            self.assertEqual(summary["position_ttl_cycles"], 5)
            self.assertEqual(summary["minimum_close_age_cycles"], 2)
            self.assertTrue(summary["continuous_pump_refill_enabled"])
            self.assertEqual(summary["closed_observation_count"], 2)
            self.assertEqual(summary["open_observation_count"], 2)
            self.assertEqual(summary["portfolio_win_rate_percent"], 50.0)
            self.assertAlmostEqual(summary["computed_realized_net_r_total"], 0.15)
            self.assertAlmostEqual(summary["computed_open_unrealized_r_total"], 0.1)
            self.assertAlmostEqual(summary["computed_net_r_total"], 0.25)
            self.assertEqual(summary["computed_paper_pnl_usd"], 25.0)

    def test_html_matches_previous_24h_dashboard_sections(self):
        with tempfile.TemporaryDirectory() as tmp:
            mem = self._make_memory(Path(tmp))
            payload = mod.build_dashboard_payload(mod.load_r57_12_r1_dashboard_data(mem))
            html = mod.render_dashboard_html(payload)
            for text in [
                "Closed Observations", "Win Rate", "Net R", "Paper PnL", "Market Source",
                "Price Integrity", "Execution Locks", "Recent Net-R Curve", "Edge Breakdown",
                "Symbol Breakdown", "Open Observations", "Recent Closed Observations",
                "Recent Price Integrity / Signal Rejections", "Raw Ticker Source Audit", "Source Status JSON Snapshot",
                "TTL 5 cycles", "min age 2",
            ]:
                self.assertIn(text, html)
            self.assertIn("No orders / no live trading", html)

    def test_once_report_is_read_only_and_safe(self):
        with tempfile.TemporaryDirectory() as tmp:
            mem = self._make_memory(Path(tmp))
            report = mod.build_once_report(mem)
            self.assertTrue(report["r57_12_r1_dashboard_passed"])
            self.assertTrue(report["dashboard_read_only"])
            self.assertFalse(report["market_data_fetch_enabled"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["live_trading"])
            self.assertEqual(report["position_ttl_cycles"], 5)


if __name__ == "__main__":
    unittest.main()
