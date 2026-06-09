import csv, json, tempfile, unittest
from pathlib import Path
from data.multi_page_professional_operator_dashboard_functional_rebuild import run_multi_page_professional_operator_dashboard_functional_rebuild, run_default_multi_page_professional_operator_dashboard_functional_rebuild
from tools.audit_step_r22_2_multi_page_dashboard import run_audit
class MultiPageProfessionalOperatorDashboardFunctionalRebuildTests(unittest.TestCase):
    def _write_csv(self,path,rows):
        with path.open("w",encoding="utf-8",newline="") as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    def _sources(self,root):
        r187=Path(root)/"r187"; r21=Path(root)/"r21"; r22=Path(root)/"r22"; r221=Path(root)/"r221"
        r187.mkdir(); r21.mkdir(); r22.mkdir(); r221.mkdir()
        (r21/"full_paper_trading_runtime_observation_performance_validation_report.json").write_text(json.dumps({"full_paper_runtime_decision":"FULL_PAPER_TRADING_RUNTIME_READY_FOR_OPERATOR_CONTROL_CENTER_ALERTS_REVIEW","closed_paper_trade_count":1,"open_paper_trade_count":1,"win_rate_percent":100.0,"profit_factor":999.0,"realized_paper_pnl_usd":0.01,"unrealized_paper_pnl_usd":-0.02,"false_signal_rate_percent":0.0,"pnl_reconciliation_pass_percent":100.0,"lifecycle_integrity_pass_percent":100.0,"max_wallet_drift_usd":0.0}),encoding="utf-8")
        (r22/"operator_control_center_report.json").write_text(json.dumps({"operator_control_center_decision":"OPERATOR_CONTROL_CENTER_READY_FOR_PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_REVIEW"}),encoding="utf-8")
        (r221/"professional_dashboard_report.json").write_text(json.dumps({"professional_dashboard_decision":"PROFESSIONAL_OPERATOR_TRADING_DASHBOARD_READY_FOR_PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_REVIEW"}),encoding="utf-8")
        self._write_csv(r21/"paper_lifecycle_trades.csv",[{"position_id":"P1","symbol":"BTCUSDT","entry_price":"68000","mark_or_close_price":"68100","paper_quantity":"0.001","notional_usd":"68","realized_pnl_usd":"0.1","unrealized_pnl_usd":"0","exit_reason":"TAKE_PROFIT_REACHED","lifecycle_status":"CLOSED_PAPER_INTERNAL"},{"position_id":"P2","symbol":"ETHUSDT","entry_price":"3500","mark_or_close_price":"3490","paper_quantity":"0.02","notional_usd":"70","realized_pnl_usd":"0","unrealized_pnl_usd":"-0.2","exit_reason":"OPEN_POSITION_NOT_CLOSED","lifecycle_status":"OPEN_PAPER_INTERNAL"}])
        self._write_csv(r21/"paper_performance_metrics.csv",[{"metric_name":"win_rate_percent","metric_value":"100","metric_passed":"True"},{"metric_name":"profit_factor","metric_value":"999","metric_passed":"True"}])
        self._write_csv(r22/"operator_alerts.csv",[{"alert_type":"WALLET_DRIFT","severity":"CRITICAL","triggered":"False","message":"Wallet drift must remain zero.","source_metric":"max_wallet_drift_usd","observed_value":"0.0"}])
        self._write_csv(r187/"extended_public_stream_observation_events.csv",[{"event_id":"E1","symbol":"BTCUSDT","last_price":"68100"},{"event_id":"E2","symbol":"ETHUSDT","last_price":"3510"},{"event_id":"E3","symbol":"SOLUSDT","last_price":"160"},{"event_id":"E4","symbol":"SOLUSDT","last_price":"162"}])
        return r187,r21,r22,r221
    def test_multi_page_dashboard_passes_with_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            r187,r21,r22,r221=self._sources(tmp); out=Path(tmp)/"out"
            report=run_multi_page_professional_operator_dashboard_functional_rebuild(r187,r21,r22,r221,out,True)
            self.assertTrue(report["multi_page_dashboard_passed"],report); self.assertEqual(report["version"],"0.45.7.20-r22.2")
            self.assertGreaterEqual(report["multi_page_view_count"],10); self.assertGreaterEqual(report["functional_local_control_count"],5)
            self.assertGreaterEqual(report["locked_control_count"],5); self.assertEqual(report["unsafe_enabled_control_count"],0)
            self.assertGreaterEqual(report["top_gainers_count"],1); self.assertTrue(report["client_side_routing_created"]); self.assertTrue(report["client_side_search_filter_sort_created"])
            html=(out/"index.html").read_text(encoding="utf-8"); self.assertIn("function refreshPaperView",html); self.assertIn("function pauseLocalMonitor",html); self.assertIn("Top Gainers",html)
            self.assertFalse(report["next_real_order_allowed"]); self.assertFalse(report["next_live_trading_allowed"])
    def test_holds_when_sources_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report=run_multi_page_professional_operator_dashboard_functional_rebuild(Path(tmp)/"a",Path(tmp)/"b",Path(tmp)/"c",Path(tmp)/"d",Path(tmp)/"out",True)
            self.assertFalse(report["multi_page_dashboard_passed"]); self.assertIn("SOURCE_R21_REPORT_MISSING",report["blocker_summary"]); self.assertIn("SOURCE_R22_REPORT_MISSING",report["blocker_summary"]); self.assertIn("SOURCE_R21_LIFECYCLE_TRADES_MISSING",report["blocker_summary"])
    def test_no_api_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r187,r21,r22,r221=self._sources(tmp); report=run_multi_page_professional_operator_dashboard_functional_rebuild(r187,r21,r22,r221,Path(tmp)/"out",True)
            self.assertFalse(report["api_key_required"]); self.assertFalse(report["api_key_input_allowed"]); self.assertFalse(report["private_endpoint_used"]); self.assertFalse(report["signed_request_used"]); self.assertFalse(report["order_endpoint_used"]); self.assertFalse(report["external_submit_allowed"]); self.assertFalse(report["real_order_request_created"]); self.assertFalse(report["real_order_submitted"]); self.assertFalse(report["live_trading_enabled"])
    def test_audit_passes(self): self.assertEqual(run_audit()["overall_status"],"PASS")
    def test_default_runner_exists(self): self.assertTrue(callable(run_default_multi_page_professional_operator_dashboard_functional_rebuild))
if __name__=="__main__": unittest.main()
