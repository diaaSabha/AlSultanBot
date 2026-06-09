import json
import tempfile
import unittest
from pathlib import Path

from dashboard.read_only_live_public_paper_dashboard_control_center import (
    build_dashboard_artifacts,
    run_default_read_only_live_public_paper_dashboard_control_center,
)
from tools.audit_step_r18_1_read_only_dashboard import run_audit

class ReadOnlyLivePublicPaperDashboardControlCenterTests(unittest.TestCase):
    def _source(self, root):
        p = Path(root) / "src"
        p.mkdir()
        (p / "live_public_market_data_paper_trading_virtual_capital_wallet_report.json").write_text(json.dumps({
            "live_public_paper_wallet_decision": "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW",
            "created_utc": "2026-05-31T00:00:00+00:00",
            "total_virtual_used_notional_usd": 2750.0,
            "total_virtual_unrealized_pnl_usd": -2.31,
            "max_capital_utilization_percent": 25.0,
            "paper_trade_count": 8,
            "market_snapshot_count": 5,
            "public_network_request_count": 5,
            "paper_order_only_pass_percent": 100.0,
        }), encoding="utf-8")
        self._write_csv(p / "live_public_market_snapshots.csv", [
            {"symbol":"BTCUSDT","last_price":"68000","price_change_percent_24h":"1.1","quote_volume_24h":"2500000000"},
            {"symbol":"ETHUSDT","last_price":"3500","price_change_percent_24h":"1.4","quote_volume_24h":"1400000000"},
            {"symbol":"SOLUSDT","last_price":"160","price_change_percent_24h":"2.6","quote_volume_24h":"900000000"},
        ])
        self._write_csv(p / "live_public_paper_signals.csv", [
            {"symbol":"BTCUSDT","side":"BUY_PAPER","last_price":"68000","score":"0.55"},
            {"symbol":"ETHUSDT","side":"BUY_PAPER","last_price":"3500","score":"0.57"},
        ])
        self._write_csv(p / "virtual_capital_wallet_scenarios.csv", [
            {"wallet_id":"R18-0-WALLET-001000","initial_virtual_balance_usd":"1000","equity_usd":"999.5","used_notional_usd":"250","capital_utilization_percent":"25.0"},
            {"wallet_id":"R18-0-WALLET-010000","initial_virtual_balance_usd":"10000","equity_usd":"9998.1","used_notional_usd":"2500","capital_utilization_percent":"25.0"},
        ])
        self._write_csv(p / "paper_trades_virtual_wallet_ledger.csv", [
            {"wallet_id":"R18-0-WALLET-001000","symbol":"BTCUSDT","side":"BUY_PAPER","entry_price":"68000","paper_quantity":"0.001","notional_usd":"125","unrealized_pnl_usd":"-0.2"},
            {"wallet_id":"R18-0-WALLET-010000","symbol":"ETHUSDT","side":"BUY_PAPER","entry_price":"3500","paper_quantity":"0.3","notional_usd":"1250","unrealized_pnl_usd":"1.2"},
        ])
        self._write_csv(p / "live_public_paper_wallet_governance_audit.csv", [
            {"check_area":"api_key_input_allowed","observed_value":"False","required_value":"False"},
            {"check_area":"real_order_request_created","observed_value":"False","required_value":"False"},
        ])
        return p

    def _write_csv(self, path, rows):
        import csv
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    def test_dashboard_build_passes_with_r18_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = build_dashboard_artifacts(self._source(tmp), Path(tmp) / "out", True)
            self.assertTrue(report["read_only_dashboard_build_passed"], report)
            self.assertEqual(report["version"], "0.45.7.07-r18.1-r1")
            self.assertTrue(report["dashboard_index_created"])
            self.assertTrue(report["dashboard_api_payload_created"])
            self.assertGreaterEqual(report["safe_enabled_action_count"], 6)
            self.assertGreaterEqual(report["locked_action_count"], 4)
            self.assertEqual(report["unsafe_enabled_action_count"], 0)
            self.assertFalse(report["next_real_order_allowed"])
            self.assertFalse(report["next_live_trading_allowed"])
            html = (Path(tmp) / "out" / "index.html").read_text(encoding="utf-8")
            self.assertIn("AlSultanBot", html)
            self.assertIn("Read-Only Live Public Paper Dashboard", html)
            self.assertIn("Start Live Trading", html)
            self.assertIn("disabled", html)

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = build_dashboard_artifacts(Path(tmp) / "missing", Path(tmp) / "out", True)
            self.assertFalse(report["read_only_dashboard_build_passed"])
            self.assertIn("SOURCE_R18_0_LIVE_PUBLIC_PAPER_WALLET_REPORT_MISSING", report["blocker_summary"])

    def test_locked_buttons_and_no_unsafe_actions(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = build_dashboard_artifacts(self._source(tmp), Path(tmp) / "out", True)
            payload = json.loads((Path(tmp) / "out" / "dashboard_api_payload.json").read_text(encoding="utf-8"))
            unsafe_enabled = [a for a in payload["actions"] if a["enabled"] and not a["safe_action"]]
            locked = [a for a in payload["actions"] if not a["enabled"]]
            self.assertEqual(len(unsafe_enabled), 0)
            self.assertGreaterEqual(len(locked), 4)
            self.assertFalse(report["api_key_input_allowed"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["live_trading_enabled"])

    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"], "PASS")

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_read_only_live_public_paper_dashboard_control_center))

if __name__ == "__main__":
    unittest.main()
