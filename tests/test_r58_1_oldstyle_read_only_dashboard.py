
from __future__ import annotations
import csv, json, tempfile, unittest
from pathlib import Path
from dashboard import r58_1_oldstyle_read_only_dashboard as dash

class R581DashboardTests(unittest.TestCase):
    def test_load_and_render_oldstyle_dashboard(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / dash.REPORT_FILE).write_text(json.dumps({
                "r58_1_passed": True,
                "live_public_observation_cycle_count": 5,
                "successful_public_response_count": 15,
                "fetch_failure_count": 0,
                "opened_paper_position_count": 3,
                "closed_paper_position_count": 3,
                "final_total_public_paper_pnl_usd": 0.018886,
                "final_return_on_allocated_percent": 0.003777,
                "cycle_interval_seconds": 60,
                "position_ttl_cycles": 5,
            }), encoding="utf-8")
            with (root / dash.PORTFOLIO_FILE).open("w", encoding="utf-8", newline="") as h:
                w = csv.DictWriter(h, fieldnames=["cycle_id","open_position_count","closed_position_count","total_allocated_budget_usd","open_paper_pnl_usd","closed_paper_pnl_usd","total_public_price_pnl_usd","return_on_allocated_percent","session_hwm_usd","drawdown_from_hwm_usd","circuit_breaker_triggered","cycle_interval_seconds","position_ttl_cycles"])
                w.writeheader(); w.writerow({"cycle_id":5,"open_position_count":0,"closed_position_count":3,"total_allocated_budget_usd":500,"open_paper_pnl_usd":0,"closed_paper_pnl_usd":0.018886,"total_public_price_pnl_usd":0.018886,"return_on_allocated_percent":0.003777,"session_hwm_usd":0.02,"drawdown_from_hwm_usd":-0.001,"circuit_breaker_triggered":False,"cycle_interval_seconds":60,"position_ttl_cycles":5})
            with (root / dash.CLOSED_FILE).open("w", encoding="utf-8", newline="") as h:
                w = csv.DictWriter(h, fieldnames=["paper_position_id","symbol","direction","entry_cycle","exit_cycle","ttl_cycles","entry_price","exit_price","applied_budget_usd","closed_paper_pnl_usd"])
                w.writeheader(); w.writerow({"paper_position_id":"P1","symbol":"BTCUSDT","direction":"LONG","entry_cycle":1,"exit_cycle":5,"ttl_cycles":5,"entry_price":60000,"exit_price":60001,"applied_budget_usd":166.6,"closed_paper_pnl_usd":0.01})
            with (root / dash.SAFETY_FILE).open("w", encoding="utf-8", newline="") as h:
                w = csv.DictWriter(h, fieldnames=["check","passed","detail"]); w.writeheader(); w.writerow({"check":"NO_REAL_ORDERS","passed":True,"detail":"ok"})
            data = dash.load_dashboard_data(root)
            html = dash.render_dashboard(data)
            self.assertIn("r58.1 Live Public Paper Dashboard", html)
            self.assertIn("BTCUSDT", html)
            self.assertIn("$0.0189", html)
            self.assertIn("ZERO", html)
    def test_dashboard_status_is_read_only(self):
        with tempfile.TemporaryDirectory() as td:
            path = dash.write_dashboard_status(Path(td))
            status = json.loads(path.read_text(encoding="utf-8"))
            self.assertTrue(status["read_only_dashboard"])
            self.assertFalse(status["market_data_fetch_enabled"])
            self.assertFalse(status["real_order_submitted"])

if __name__ == "__main__":
    unittest.main()
