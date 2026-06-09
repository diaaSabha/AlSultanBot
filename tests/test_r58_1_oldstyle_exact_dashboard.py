import csv, json, tempfile, unittest
from pathlib import Path
from dashboard.r58_1_oldstyle_exact_read_only_dashboard import build_dashboard_payload, load_r58_1_dashboard_data, render_dashboard_html, build_once_report

class R581OldStyleExactDashboardTests(unittest.TestCase):
    def make_mem(self, root: Path) -> Path:
        mem = root / "memory" / "auto_edge_discovery_engine_r56" / "r58_1_realtime_24h_public_paper_runner_ttl5"
        mem.mkdir(parents=True)
        (mem/"r58_1_dashboard_status.json").write_text(json.dumps({"network_used": True, "position_ttl_cycles":5}), encoding="utf-8")
        (mem/"r58_1_realtime_24h_public_paper_runner_ttl5_report.json").write_text(json.dumps({"source_entry_reference_integrity_passed": True, "r58_1_passed": True, "position_ttl_cycles":5, "network_used": True}), encoding="utf-8")
        with (mem/"r58_1_closed_paper_positions.csv").open("w", newline="", encoding="utf-8") as f:
            w=csv.DictWriter(f, fieldnames=["paper_position_id","symbol","direction","entry_cycle","exit_cycle","ttl_cycles","entry_price","exit_price","applied_budget_usd","closed_paper_pnl_usd","paper_order_request_created","real_order_request_created"]); w.writeheader(); w.writerow({"paper_position_id":"P1","symbol":"BTCUSDT","direction":"LONG","entry_cycle":1,"exit_cycle":5,"ttl_cycles":5,"entry_price":100,"exit_price":101,"applied_budget_usd":100,"closed_paper_pnl_usd":1.0,"paper_order_request_created":False,"real_order_request_created":False})
        with (mem/"r58_1_position_lifecycle_ledger.csv").open("w", newline="", encoding="utf-8") as f:
            fields=["cycle_id","event_type","paper_position_id","symbol","direction","entry_price","public_price","entry_cycle","expiry_cycle","ttl_cycles","applied_budget_usd","price_delta_percent","paper_pnl_usd","paper_order_request_created","real_order_request_created"]
            w=csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerow({"cycle_id":6,"event_type":"ACTIVE_PAPER_OBSERVATION","paper_position_id":"P2","symbol":"BNBUSDT","direction":"LONG","entry_price":10,"public_price":10.1,"entry_cycle":6,"expiry_cycle":10,"ttl_cycles":5,"applied_budget_usd":100,"price_delta_percent":1,"paper_pnl_usd":1,"paper_order_request_created":False,"real_order_request_created":False})
        with (mem/"r58_1_public_price_cycles.csv").open("w", newline="", encoding="utf-8") as f:
            w=csv.DictWriter(f, fieldnames=["cycle_id","symbol","public_price","provider","public_route","fetch_status","latency_ms"]); w.writeheader(); w.writerow({"cycle_id":1,"symbol":"BTCUSDT","public_price":100,"provider":"binance","public_route":"/api/v3/ticker/price","fetch_status":"OK","latency_ms":1})
        with (mem/"r58_1_safety_boundary_review.csv").open("w", newline="", encoding="utf-8") as f:
            w=csv.DictWriter(f, fieldnames=["check","passed","detail"]); w.writeheader(); w.writerow({"check":"NO_REAL_ORDERS","passed":True,"detail":"ok"})
        return mem
    def test_payload_and_html_match_old_sections(self):
        with tempfile.TemporaryDirectory() as t:
            mem=self.make_mem(Path(t)); payload=build_dashboard_payload(load_r58_1_dashboard_data(mem)); html=render_dashboard_html(payload)
            self.assertIn("Edge Breakdown", html); self.assertIn("Symbol Breakdown", html); self.assertIn("Open Observations", html); self.assertIn("Recent Closed Observations", html); self.assertIn("Raw Ticker Source Audit", html)
            self.assertEqual(payload["summary"]["closed_observation_count"], 1)
            self.assertEqual(payload["summary"]["open_observation_count"], 1)
    def test_once_report_read_only(self):
        with tempfile.TemporaryDirectory() as t:
            mem=self.make_mem(Path(t)); rep=build_once_report(mem)
            self.assertFalse(rep["network_used"]); self.assertFalse(rep["live_trading"]); self.assertTrue(rep["r58_1_dashboard_passed"])
if __name__ == '__main__': unittest.main()
