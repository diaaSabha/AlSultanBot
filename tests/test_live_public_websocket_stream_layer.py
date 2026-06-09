import csv
import json
import tempfile
import unittest
from pathlib import Path

from data.live_public_websocket_stream_layer import run_live_public_websocket_stream_layer, run_default_live_public_websocket_stream_layer
from tools.audit_step_r18_3_live_public_websocket_stream_layer import run_audit

class LivePublicWebSocketStreamLayerTests(unittest.TestCase):
    def _sources(self, root):
        r18 = Path(root) / "r18"
        r182 = Path(root) / "r182"
        r18.mkdir(); r182.mkdir()
        (r18 / "live_public_market_data_paper_trading_virtual_capital_wallet_report.json").write_text(json.dumps({
            "live_public_paper_wallet_decision": "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW",
        }), encoding="utf-8")
        (r182 / "refresh_based_dashboard_hardening_report.json").write_text(json.dumps({
            "refresh_dashboard_hardening_decision": "REFRESH_BASED_DASHBOARD_HARDENED_READY_FOR_LIVE_PUBLIC_STREAM_LAYER_REVIEW",
        }), encoding="utf-8")
        with (r18 / "paper_trades_virtual_wallet_ledger.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["wallet_id","symbol","entry_price","paper_quantity"])
            writer.writeheader()
            writer.writerow({"wallet_id":"W1","symbol":"BTCUSDT","entry_price":"67900","paper_quantity":"0.001"})
            writer.writerow({"wallet_id":"W2","symbol":"ETHUSDT","entry_price":"3490","paper_quantity":"0.01"})
        return r18, r182

    def test_stream_layer_passes_with_fixture_events(self):
        with tempfile.TemporaryDirectory() as tmp:
            r18, r182 = self._sources(tmp)
            report = run_live_public_websocket_stream_layer(r18, r182, Path(tmp) / "out", True, False, True, False)
            self.assertTrue(report["stream_layer_passed"], report)
            self.assertEqual(report["version"], "0.45.7.09-r18.3")
            self.assertGreaterEqual(report["stream_subscription_count"], 10)
            self.assertGreaterEqual(report["stream_event_count"], 3)
            self.assertEqual(report["stream_health_pass_percent"], 100.0)
            self.assertGreaterEqual(report["paper_wallet_mark_price_update_count"], 2)
            self.assertTrue(report["public_stream_only"])
            self.assertTrue(report["heartbeat_enabled"])
            self.assertTrue(report["reconnect_policy_created"])
            self.assertTrue(report["stale_stream_detector_enabled"])
            self.assertTrue(report["rest_refresh_fallback_enabled"])
            self.assertFalse(report["next_real_order_allowed"])
            self.assertFalse(report["next_live_trading_allowed"])

    def test_holds_when_sources_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_live_public_websocket_stream_layer(Path(tmp) / "missing", Path(tmp) / "missing2", Path(tmp) / "out", True, False, True, False)
            self.assertFalse(report["stream_layer_passed"])
            self.assertIn("SOURCE_R18_0_REPORT_MISSING", report["blocker_summary"])
            self.assertIn("SOURCE_R18_2_REFRESH_HARDENING_REPORT_MISSING", report["blocker_summary"])

    def test_no_api_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r18, r182 = self._sources(tmp)
            report = run_live_public_websocket_stream_layer(r18, r182, Path(tmp) / "out", True, False, True, False)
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
        self.assertTrue(callable(run_default_live_public_websocket_stream_layer))

if __name__ == "__main__":
    unittest.main()
