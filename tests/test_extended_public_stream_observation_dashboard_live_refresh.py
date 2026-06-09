import csv
import json
import tempfile
import unittest
from pathlib import Path

from data.extended_public_stream_observation_dashboard_live_refresh import run_extended_public_stream_observation, run_default_extended_public_stream_observation
from tools.audit_step_r18_7_extended_public_stream_observation import run_audit

class ExtendedPublicStreamObservationDashboardLiveRefreshTests(unittest.TestCase):
    def _write_csv(self, path, rows):
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    def _sources(self, root):
        r18 = Path(root) / "r18"
        r185 = Path(root) / "r185"
        r186 = Path(root) / "r186"
        r18.mkdir(); r185.mkdir(); r186.mkdir()
        (r18 / "live_public_market_data_paper_trading_virtual_capital_wallet_report.json").write_text(json.dumps({
            "live_public_paper_wallet_decision": "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW",
        }), encoding="utf-8")
        (r185 / "professional_dashboard_ui_ux_stream_display_polish_report.json").write_text(json.dumps({
            "professional_dashboard_ui_decision": "PROFESSIONAL_DASHBOARD_UI_READY_FOR_PUBLIC_STREAM_RUNTIME_PILOT_REVIEW",
        }), encoding="utf-8")
        (r186 / "public_stream_runtime_pilot_report.json").write_text(json.dumps({
            "public_stream_runtime_pilot_decision": "PUBLIC_STREAM_RUNTIME_PILOT_READY_FOR_EXTENDED_PUBLIC_STREAM_OBSERVATION_REVIEW",
        }), encoding="utf-8")
        self._write_csv(r18 / "paper_trades_virtual_wallet_ledger.csv", [
            {"wallet_id":"W1","symbol":"BTCUSDT","entry_price":"67000","paper_quantity":"0.001"},
            {"wallet_id":"W2","symbol":"ETHUSDT","entry_price":"3400","paper_quantity":"0.01"},
        ])
        return r18, r185, r186

    def test_extended_observation_passes_with_fixture_cycles(self):
        with tempfile.TemporaryDirectory() as tmp:
            r18, r185, r186 = self._sources(tmp)
            report = run_extended_public_stream_observation(r18, r185, r186, Path(tmp)/"out", True, False, 10, 0.0, True)
            self.assertTrue(report["extended_observation_passed"], report)
            self.assertEqual(report["version"], "0.45.7.13-r18.7")
            self.assertEqual(report["extended_cycle_count"], 10)
            self.assertEqual(report["extended_cycle_pass_percent"], 100.0)
            self.assertGreaterEqual(report["extended_market_event_count"], 50)
            self.assertEqual(report["extended_health_pass_percent"], 100.0)
            self.assertEqual(report["dashboard_refresh_pass_percent"], 100.0)
            self.assertGreaterEqual(report["extended_mark_price_update_count"], 2)
            self.assertEqual(report["stale_event_total"], 0)
            self.assertFalse(report["next_real_order_allowed"])
            self.assertFalse(report["next_live_trading_allowed"])

    def test_holds_when_sources_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_extended_public_stream_observation(Path(tmp)/"a", Path(tmp)/"b", Path(tmp)/"c", Path(tmp)/"out", True, False, 10, 0.0, True)
            self.assertFalse(report["extended_observation_passed"])
            self.assertIn("SOURCE_R18_REPORT_MISSING", report["blocker_summary"])
            self.assertIn("SOURCE_R18_5_REPORT_MISSING", report["blocker_summary"])
            self.assertIn("SOURCE_R18_6_REPORT_MISSING", report["blocker_summary"])

    def test_no_api_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r18, r185, r186 = self._sources(tmp)
            report = run_extended_public_stream_observation(r18, r185, r186, Path(tmp)/"out", True, False, 10, 0.0, True)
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
        self.assertTrue(callable(run_default_extended_public_stream_observation))

if __name__ == "__main__":
    unittest.main()
