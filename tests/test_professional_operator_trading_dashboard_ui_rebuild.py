import csv
import json
import tempfile
import unittest
from pathlib import Path

from data.professional_operator_trading_dashboard_ui_rebuild import (
    run_professional_operator_trading_dashboard_ui_rebuild,
    run_default_professional_operator_trading_dashboard_ui_rebuild,
)
from tools.audit_step_r22_1_professional_dashboard_ui import run_audit

class ProfessionalOperatorTradingDashboardUiRebuildTests(unittest.TestCase):
    def _write_csv(self, path, rows):
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    def _sources(self, root):
        r21 = Path(root) / "r21"
        r22 = Path(root) / "r22"
        r21.mkdir(); r22.mkdir()
        (r21 / "full_paper_trading_runtime_observation_performance_validation_report.json").write_text(json.dumps({
            "full_paper_runtime_decision": "FULL_PAPER_TRADING_RUNTIME_READY_FOR_OPERATOR_CONTROL_CENTER_ALERTS_REVIEW",
            "closed_paper_trade_count": 1,
            "open_paper_trade_count": 2,
            "win_rate_percent": 100.0,
            "profit_factor": 999.0,
            "realized_paper_pnl_usd": 0.01,
            "unrealized_paper_pnl_usd": -0.02,
            "false_signal_rate_percent": 0.0,
            "pnl_reconciliation_pass_percent": 100.0,
            "lifecycle_integrity_pass_percent": 100.0,
            "max_wallet_drift_usd": 0.0,
        }), encoding="utf-8")
        (r22 / "operator_control_center_report.json").write_text(json.dumps({
            "operator_control_center_decision": "OPERATOR_CONTROL_CENTER_READY_FOR_PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_REVIEW",
        }), encoding="utf-8")
        self._write_csv(r21 / "paper_lifecycle_trades.csv", [
            {"position_id":"P1","symbol":"BTCUSDT","entry_price":"68000","mark_or_close_price":"68100","realized_pnl_usd":"0.1","unrealized_pnl_usd":"0","exit_reason":"TAKE_PROFIT_REACHED","lifecycle_status":"CLOSED_PAPER_INTERNAL"},
            {"position_id":"P2","symbol":"ETHUSDT","entry_price":"3500","mark_or_close_price":"3490","realized_pnl_usd":"0","unrealized_pnl_usd":"-0.2","exit_reason":"OPEN_POSITION_NOT_CLOSED","lifecycle_status":"OPEN_PAPER_INTERNAL"},
        ])
        self._write_csv(r21 / "paper_performance_metrics.csv", [
            {"metric_name":"win_rate_percent","metric_value":"100","metric_passed":"True"},
            {"metric_name":"profit_factor","metric_value":"999","metric_passed":"True"},
        ])
        self._write_csv(r22 / "operator_alerts.csv", [
            {"alert_type":"WALLET_DRIFT","severity":"CRITICAL","triggered":"False","message":"Wallet drift must remain zero.","source_metric":"max_wallet_drift_usd","observed_value":"0.0"},
        ])
        self._write_csv(r22 / "operator_controls.csv", [
            {"control_id":"CONNECT_API_KEY","locked":"True","safe_enabled":"False","unsafe_enabled":"False"},
        ])
        return r21, r22

    def test_professional_dashboard_passes_with_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            r21, r22 = self._sources(tmp)
            report = run_professional_operator_trading_dashboard_ui_rebuild(r21, r22, Path(tmp)/"out", True)
            self.assertTrue(report["professional_dashboard_ui_rebuild_passed"], report)
            self.assertEqual(report["version"], "0.45.7.19-r22.1")
            self.assertGreaterEqual(report["professional_ui_section_count"], 10)
            self.assertEqual(report["section_read_only_pass_percent"], 100.0)
            self.assertGreaterEqual(report["safe_enabled_control_count"], 5)
            self.assertGreaterEqual(report["locked_control_count"], 5)
            self.assertEqual(report["unsafe_enabled_control_count"], 0)
            self.assertTrue((Path(tmp) / "out" / "professional_operator_trading_dashboard.html").exists())
            self.assertFalse(report["next_real_order_allowed"])
            self.assertFalse(report["next_live_trading_allowed"])

    def test_holds_when_sources_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_professional_operator_trading_dashboard_ui_rebuild(Path(tmp)/"missing21", Path(tmp)/"missing22", Path(tmp)/"out", True)
            self.assertFalse(report["professional_dashboard_ui_rebuild_passed"])
            self.assertIn("SOURCE_R21_REPORT_MISSING", report["blocker_summary"])
            self.assertIn("SOURCE_R22_REPORT_MISSING", report["blocker_summary"])
            self.assertIn("SOURCE_R21_LIFECYCLE_TRADES_MISSING", report["blocker_summary"])

    def test_no_api_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r21, r22 = self._sources(tmp)
            report = run_professional_operator_trading_dashboard_ui_rebuild(r21, r22, Path(tmp)/"out", True)
            self.assertFalse(report["api_key_required"])
            self.assertFalse(report["api_key_input_allowed"])
            self.assertFalse(report["private_endpoint_used"])
            self.assertFalse(report["signed_request_used"])
            self.assertFalse(report["order_endpoint_used"])
            self.assertFalse(report["external_submit_allowed"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading_enabled"])
            self.assertFalse(report["live_button_enabled"])
            self.assertFalse(report["api_key_button_enabled"])
            self.assertFalse(report["order_button_enabled"])

    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"], "PASS")

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_professional_operator_trading_dashboard_ui_rebuild))

if __name__ == "__main__":
    unittest.main()
