import json
import tempfile
import unittest
from pathlib import Path

from dashboard.refresh_based_dashboard_hardening import build_refresh_dashboard_hardening_artifacts, run_default_refresh_based_dashboard_hardening
from tools.audit_step_r18_2_refresh_based_dashboard_hardening import run_audit

class RefreshBasedDashboardHardeningTests(unittest.TestCase):
    def _write_csv(self, path, rows):
        import csv
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    def _sources(self, root):
        r18 = Path(root) / "r18"
        r181 = Path(root) / "r181"
        r18.mkdir(); r181.mkdir()
        (r18 / "live_public_market_data_paper_trading_virtual_capital_wallet_report.json").write_text(json.dumps({
            "live_public_paper_wallet_decision": "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW",
            "total_virtual_unrealized_pnl_usd": -2.3,
            "total_virtual_used_notional_usd": 2750,
            "max_capital_utilization_percent": 25,
            "market_snapshot_count": 5,
            "paper_trade_count": 8,
        }), encoding="utf-8")
        (r181 / "read_only_live_public_paper_dashboard_report.json").write_text(json.dumps({
            "read_only_dashboard_decision": "READ_ONLY_LIVE_PUBLIC_PAPER_DASHBOARD_READY_FOR_OPERATOR_SAFE_CONTROLS_REVIEW",
            "read_only_dashboard_build_passed": True,
        }), encoding="utf-8")
        self._write_csv(r18 / "live_public_market_snapshots.csv", [
            {"symbol":"BTCUSDT","last_price":"68000","price_change_percent_24h":"1","quote_volume_24h":"1"},
            {"symbol":"ETHUSDT","last_price":"3500","price_change_percent_24h":"2","quote_volume_24h":"1"},
            {"symbol":"SOLUSDT","last_price":"160","price_change_percent_24h":"3","quote_volume_24h":"1"},
        ])
        self._write_csv(r18 / "virtual_capital_wallet_scenarios.csv", [
            {"wallet_id":"W1","initial_virtual_balance_usd":"1000","equity_usd":"999","used_notional_usd":"250","capital_utilization_percent":"25"},
            {"wallet_id":"W2","initial_virtual_balance_usd":"10000","equity_usd":"9998","used_notional_usd":"2500","capital_utilization_percent":"25"},
        ])
        self._write_csv(r18 / "paper_trades_virtual_wallet_ledger.csv", [
            {"wallet_id":"W1","symbol":"BTCUSDT","side":"BUY_PAPER","notional_usd":"125","unrealized_pnl_usd":"-0.2"},
            {"wallet_id":"W2","symbol":"ETHUSDT","side":"BUY_PAPER","notional_usd":"1250","unrealized_pnl_usd":"1.1"},
        ])
        self._write_csv(r18 / "live_public_paper_wallet_governance_audit.csv", [
            {"check_area":"api_key_input_allowed","observed_value":"False","required_value":"False"}
        ])
        return r18, r181

    def test_refresh_hardening_passes_with_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            r18, r181 = self._sources(tmp)
            report = build_refresh_dashboard_hardening_artifacts(r18, r181, Path(tmp) / "out", True)
            self.assertTrue(report["refresh_based_dashboard_hardening_passed"], report)
            self.assertEqual(report["version"], "0.45.7.08-r18.2")
            self.assertEqual(report["refresh_interval_options"], "5,10,30")
            self.assertEqual(report["default_refresh_seconds"], 10)
            self.assertTrue(report["manual_refresh_supported"])
            self.assertTrue(report["auto_refresh_supported"])
            self.assertTrue(report["pause_resume_supported"])
            self.assertTrue(report["stale_data_warning_supported"])
            self.assertEqual(report["unsafe_enabled_control_count"], 0)
            self.assertFalse(report["next_websocket_stream_allowed_now"])

    def test_holds_when_sources_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = build_refresh_dashboard_hardening_artifacts(Path(tmp) / "missing", Path(tmp) / "missing2", Path(tmp) / "out", True)
            self.assertFalse(report["refresh_based_dashboard_hardening_passed"])
            self.assertIn("SOURCE_R18_0_LIVE_PUBLIC_PAPER_WALLET_REPORT_MISSING", report["blocker_summary"])
            self.assertIn("SOURCE_R18_1_DASHBOARD_REPORT_MISSING", report["blocker_summary"])

    def test_no_websocket_no_api_no_orders(self):
        with tempfile.TemporaryDirectory() as tmp:
            r18, r181 = self._sources(tmp)
            report = build_refresh_dashboard_hardening_artifacts(r18, r181, Path(tmp) / "out", True)
            self.assertFalse(report["websocket_enabled"])
            self.assertFalse(report["live_stream_enabled"])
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
        self.assertTrue(callable(run_default_refresh_based_dashboard_hardening))

if __name__ == "__main__":
    unittest.main()
