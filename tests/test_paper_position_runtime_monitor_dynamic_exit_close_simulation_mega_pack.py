import csv
import json
import tempfile
import unittest
from pathlib import Path

from data.paper_position_runtime_monitor_dynamic_exit_close_simulation_mega_pack import (
    run_paper_position_runtime_monitor_dynamic_exit_close_simulation_mega_pack,
    run_default_paper_position_runtime_monitor_dynamic_exit_close_simulation_mega_pack,
)
from tools.audit_step_r20_0_paper_position_runtime_exit import run_audit

class PaperPositionRuntimeMonitorDynamicExitCloseSimulationMegaPackTests(unittest.TestCase):
    def _write_csv(self, path, rows):
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    def _sources(self, root):
        r187 = Path(root) / "r187"
        r19 = Path(root) / "r19"
        r187.mkdir(); r19.mkdir()
        (r19 / "paper_signal_quality_position_lifecycle_entry_report.json").write_text(json.dumps({
            "paper_signal_quality_position_lifecycle_decision": "PAPER_SIGNAL_QUALITY_POSITION_LIFECYCLE_ENTRY_READY_FOR_POSITION_RUNTIME_EXIT_MEGA_PACK_REVIEW",
        }), encoding="utf-8")
        self._write_csv(r19 / "paper_position_open_ledger.csv", [
            {"position_id":"P1","wallet_id":"R19-0-VIRTUAL-WALLET-001000","symbol":"BTCUSDT","side":"LONG_PAPER","entry_price":"68000","paper_quantity":"0.001","paper_notional_usd":"68"},
            {"position_id":"P2","wallet_id":"R19-0-VIRTUAL-WALLET-001000","symbol":"ETHUSDT","side":"LONG_PAPER","entry_price":"3500","paper_quantity":"0.02","paper_notional_usd":"70"},
        ])
        self._write_csv(r187 / "extended_public_stream_observation_events.csv", [
            {"event_id":"E1","symbol":"BTCUSDT","last_price":"68100"},
            {"event_id":"E2","symbol":"ETHUSDT","last_price":"3490"},
            {"event_id":"E3","symbol":"SOLUSDT","last_price":"160"},
            {"event_id":"E4","symbol":"BNBUSDT","last_price":"590"},
            {"event_id":"E5","symbol":"ADAUSDT","last_price":"0.48"},
        ])
        return r187, r19

    def test_mega_pack_passes_with_r19_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            r187, r19 = self._sources(tmp)
            report = run_paper_position_runtime_monitor_dynamic_exit_close_simulation_mega_pack(r187, r19, Path(tmp)/"out", True)
            self.assertTrue(report["paper_position_runtime_exit_passed"], report)
            self.assertEqual(report["version"], "0.45.7.16-r20.0")
            self.assertEqual(report["position_runtime_mark_count"], report["source_open_paper_position_count"])
            self.assertEqual(report["dynamic_exit_decision_count"], report["source_open_paper_position_count"])
            self.assertGreaterEqual(report["simulated_close_fill_count"], 1)
            self.assertEqual(report["close_order_request_count"], 0)
            self.assertEqual(report["close_real_order_submitted_count"], 0)
            self.assertEqual(report["exit_external_submit_count"], 0)
            self.assertGreaterEqual(report["wallet_pnl_update_count"], 1)
            self.assertGreaterEqual(report["exit_attribution_count"], 1)
            self.assertFalse(report["next_real_order_allowed"])
            self.assertFalse(report["next_live_trading_allowed"])

    def test_holds_when_sources_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_paper_position_runtime_monitor_dynamic_exit_close_simulation_mega_pack(Path(tmp)/"a", Path(tmp)/"b", Path(tmp)/"out", True)
            self.assertFalse(report["paper_position_runtime_exit_passed"])
            self.assertIn("SOURCE_R19_REPORT_MISSING", report["blocker_summary"])
            self.assertIn("SOURCE_R19_OPEN_POSITIONS_MISSING", report["blocker_summary"])
            self.assertIn("SOURCE_PUBLIC_STREAM_EVENTS_MISSING", report["blocker_summary"])

    def test_no_api_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r187, r19 = self._sources(tmp)
            report = run_paper_position_runtime_monitor_dynamic_exit_close_simulation_mega_pack(r187, r19, Path(tmp)/"out", True)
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
        self.assertTrue(callable(run_default_paper_position_runtime_monitor_dynamic_exit_close_simulation_mega_pack))

if __name__ == "__main__":
    unittest.main()
