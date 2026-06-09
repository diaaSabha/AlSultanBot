import csv
import json
import tempfile
import unittest
from pathlib import Path

from dashboard.professional_dashboard_ui_ux_stream_display_polish import build_professional_dashboard_ui_polish_artifacts, run_default_professional_dashboard_ui_polish
from tools.audit_step_r18_5_professional_dashboard_ui import run_audit

class ProfessionalDashboardUiUxStreamDisplayPolishTests(unittest.TestCase):
    def _write_csv(self, path, rows):
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    def _sources(self, root):
        r18 = Path(root) / "r18"
        r183 = Path(root) / "r183"
        r184 = Path(root) / "r184"
        r18.mkdir(); r183.mkdir(); r184.mkdir()
        (r18 / "live_public_market_data_paper_trading_virtual_capital_wallet_report.json").write_text(json.dumps({
            "live_public_paper_wallet_decision": "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW",
        }), encoding="utf-8")
        (r183 / "live_public_websocket_stream_layer_report.json").write_text(json.dumps({
            "live_public_stream_layer_decision": "LIVE_PUBLIC_WEBSOCKET_STREAM_LAYER_READY_FOR_DASHBOARD_STREAM_INTEGRATION_REVIEW",
            "stream_event_count": 5,
            "stream_health_pass_percent": 100.0,
            "paper_wallet_mark_price_update_count": 2,
            "rest_fallback_request_count": 5,
            "rest_fallback_failure_count": 0,
            "api_key_input_allowed": False,
            "private_endpoint_used": False,
            "signed_request_used": False,
            "order_endpoint_used": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "live_trading_enabled": False,
        }), encoding="utf-8")
        (r184 / "dashboard_stream_integration_health_panel_report.json").write_text(json.dumps({
            "dashboard_stream_integration_decision": "DASHBOARD_STREAM_INTEGRATION_READY_FOR_PUBLIC_STREAM_RUNTIME_PILOT_REVIEW",
            "dashboard_stream_integration_passed": True,
        }), encoding="utf-8")
        self._write_csv(r18 / "virtual_capital_wallet_scenarios.csv", [
            {"wallet_id":"W1","initial_virtual_balance_usd":"1000","equity_usd":"999","used_notional_usd":"250","capital_utilization_percent":"25"},
            {"wallet_id":"W2","initial_virtual_balance_usd":"10000","equity_usd":"9998","used_notional_usd":"2500","capital_utilization_percent":"25"},
        ])
        self._write_csv(r18 / "paper_trades_virtual_wallet_ledger.csv", [
            {"wallet_id":"W1","symbol":"BTCUSDT","side":"BUY_PAPER","notional_usd":"125","unrealized_pnl_usd":"1"},
            {"wallet_id":"W2","symbol":"ETHUSDT","side":"BUY_PAPER","notional_usd":"1250","unrealized_pnl_usd":"-1"},
        ])
        self._write_csv(r18 / "live_public_paper_signals.csv", [{"symbol":"BTCUSDT","score":"0.5"}])
        self._write_csv(r18 / "live_public_market_snapshots.csv", [{"symbol":"BTCUSDT","last_price":"68000"}])
        self._write_csv(r183 / "public_stream_cache_events.csv", [
            {"symbol":"BTCUSDT","event_type":"ticker","source":"rest_refresh_fallback","last_price":"68000","event_time_utc":"2026-01-01T00:00:00+00:00","heartbeat_ok":"True","used_fallback":"True"},
            {"symbol":"ETHUSDT","event_type":"ticker","source":"rest_refresh_fallback","last_price":"3500","event_time_utc":"2026-01-01T00:00:00+00:00","heartbeat_ok":"True","used_fallback":"True"},
            {"symbol":"SOLUSDT","event_type":"ticker","source":"rest_refresh_fallback","last_price":"160","event_time_utc":"2026-01-01T00:00:00+00:00","heartbeat_ok":"True","used_fallback":"True"},
        ])
        self._write_csv(r183 / "public_stream_health.csv", [
            {"component":"heartbeat","status":"OK"},
            {"component":"reconnect_policy","status":"READY"},
            {"component":"stale_stream_detector","status":"READY"},
            {"component":"rest_refresh_fallback","status":"OK"},
            {"component":"paper_wallet_mark_price_update","status":"READY"},
        ])
        self._write_csv(r183 / "paper_wallet_stream_mark_price_updates.csv", [
            {"wallet_id":"W1","symbol":"BTCUSDT","entry_price":"67000","stream_mark_price":"68000","paper_quantity":"0.001","stream_unrealized_pnl_usd":"1","real_order_submitted":"False"},
            {"wallet_id":"W2","symbol":"ETHUSDT","entry_price":"3600","stream_mark_price":"3500","paper_quantity":"0.01","stream_unrealized_pnl_usd":"-1","real_order_submitted":"False"},
        ])
        return r18, r183, r184

    def test_professional_ui_passes_with_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            r18, r183, r184 = self._sources(tmp)
            report = build_professional_dashboard_ui_polish_artifacts(r18, r183, r184, Path(tmp) / "out", True)
            self.assertTrue(report["professional_dashboard_ui_polish_passed"], report)
            self.assertEqual(report["version"], "0.45.7.11-r18.5")
            self.assertTrue(report["professional_dashboard_index_created"])
            self.assertTrue(report["professional_dashboard_payload_created"])
            self.assertGreaterEqual(report["visible_widget_count"], 9)
            self.assertGreaterEqual(report["safe_enabled_action_count"], 7)
            self.assertEqual(report["unsafe_enabled_action_count"], 0)
            self.assertGreaterEqual(report["locked_action_count"], 5)
            self.assertFalse(report["next_real_order_allowed"])
            self.assertFalse(report["next_live_trading_allowed"])
            html = (Path(tmp) / "out" / "index.html").read_text(encoding="utf-8")
            self.assertIn("Professional Stream Runtime Dashboard", html)
            self.assertIn("Performance / Mark Price Sparkline", html)
            self.assertIn("AlSultanBot", html)

    def test_holds_when_sources_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = build_professional_dashboard_ui_polish_artifacts(Path(tmp)/"a", Path(tmp)/"b", Path(tmp)/"c", Path(tmp)/"out", True)
            self.assertFalse(report["professional_dashboard_ui_polish_passed"])
            self.assertIn("SOURCE_R18_REPORT_MISSING", report["blocker_summary"])
            self.assertIn("SOURCE_R18_3_REPORT_MISSING", report["blocker_summary"])
            self.assertIn("SOURCE_R18_4_REPORT_MISSING", report["blocker_summary"])

    def test_no_api_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r18, r183, r184 = self._sources(tmp)
            report = build_professional_dashboard_ui_polish_artifacts(r18, r183, r184, Path(tmp) / "out", True)
            self.assertFalse(report["api_key_required"])
            self.assertFalse(report["api_key_input_allowed"])
            self.assertFalse(report["private_endpoint_used"])
            self.assertFalse(report["signed_request_used"])
            self.assertFalse(report["order_endpoint_used"])
            self.assertFalse(report["external_submit_allowed"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading_enabled"])

    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"], "PASS")

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_professional_dashboard_ui_polish))

if __name__ == "__main__":
    unittest.main()
