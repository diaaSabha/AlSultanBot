import csv
import json
import tempfile
import unittest
from pathlib import Path

from data.full_paper_trading_runtime_observation_performance_validation_mega_pack import (
    run_full_paper_trading_runtime_observation_performance_validation_mega_pack,
    run_default_full_paper_trading_runtime_observation_performance_validation_mega_pack,
)
from tools.audit_step_r21_0_full_paper_runtime_performance import run_audit

class FullPaperTradingRuntimeObservationPerformanceValidationMegaPackTests(unittest.TestCase):
    def _write_csv(self, path, rows):
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    def _sources(self, root):
        r19 = Path(root) / "r19"
        r20 = Path(root) / "r20"
        r19.mkdir(); r20.mkdir()
        (r20 / "paper_position_runtime_monitor_dynamic_exit_close_simulation_report.json").write_text(json.dumps({
            "paper_position_runtime_exit_decision": "PAPER_POSITION_RUNTIME_EXIT_CLOSE_SIMULATION_READY_FOR_FULL_PAPER_TRADING_RUNTIME_OBSERVATION_REVIEW",
        }), encoding="utf-8")
        self._write_csv(r19 / "paper_position_open_ledger.csv", [
            {"position_id":"P1","signal_id":"S1","wallet_id":"W1","symbol":"BTCUSDT","entry_price":"68000","paper_quantity":"0.001","paper_notional_usd":"68"},
            {"position_id":"P2","signal_id":"S2","wallet_id":"W1","symbol":"ETHUSDT","entry_price":"3500","paper_quantity":"0.02","paper_notional_usd":"70"},
        ])
        self._write_csv(r19 / "false_signal_diagnostics.csv", [
            {"signal_id":"S1","false_signal_flagged":"False"},
            {"signal_id":"S2","false_signal_flagged":"False"},
        ])
        self._write_csv(r20 / "paper_position_runtime_marks.csv", [
            {"position_id":"P1","mark_price":"68100","unrealized_pnl_usd":"0.1"},
            {"position_id":"P2","mark_price":"3490","unrealized_pnl_usd":"-0.2"},
        ])
        self._write_csv(r20 / "simulated_close_fills.csv", [
            {"position_id":"P1","close_price":"68100","realized_pnl_usd":"0.1","close_reason":"TAKE_PROFIT_REACHED","order_request_created":"False","real_order_submitted":"False"},
        ])
        self._write_csv(r20 / "paper_wallet_pnl_updates.csv", [
            {"wallet_id":"W1","initial_virtual_balance_usd":"1000","realized_pnl_usd":"0.1","unrealized_pnl_usd":"-0.2","ending_virtual_equity_usd":"999.9"},
        ])
        return r19, r20

    def test_mega_pack_passes_with_r19_r20_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            r19, r20 = self._sources(tmp)
            report = run_full_paper_trading_runtime_observation_performance_validation_mega_pack(r19, r20, Path(tmp)/"out", True)
            self.assertTrue(report["full_paper_runtime_passed"], report)
            self.assertEqual(report["version"], "0.45.7.17-r21.0")
            self.assertGreaterEqual(report["lifecycle_trade_count"], 1)
            self.assertEqual(report["lifecycle_integrity_pass_percent"], 100.0)
            self.assertEqual(report["pnl_reconciliation_pass_percent"], 100.0)
            self.assertEqual(report["wallet_drift_pass_percent"], 100.0)
            self.assertEqual(report["order_request_count"], 0)
            self.assertEqual(report["real_order_submitted_count"], 0)
            self.assertFalse(report["next_real_order_allowed"])
            self.assertFalse(report["next_live_trading_allowed"])

    def test_holds_when_sources_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_full_paper_trading_runtime_observation_performance_validation_mega_pack(Path(tmp)/"a", Path(tmp)/"b", Path(tmp)/"out", True)
            self.assertFalse(report["full_paper_runtime_passed"])
            self.assertIn("SOURCE_R20_REPORT_MISSING", report["blocker_summary"])
            self.assertIn("SOURCE_R19_OPEN_POSITIONS_MISSING", report["blocker_summary"])
            self.assertIn("SOURCE_R20_RUNTIME_MARKS_MISSING", report["blocker_summary"])

    def test_no_api_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r19, r20 = self._sources(tmp)
            report = run_full_paper_trading_runtime_observation_performance_validation_mega_pack(r19, r20, Path(tmp)/"out", True)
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
        self.assertTrue(callable(run_default_full_paper_trading_runtime_observation_performance_validation_mega_pack))

if __name__ == "__main__":
    unittest.main()
