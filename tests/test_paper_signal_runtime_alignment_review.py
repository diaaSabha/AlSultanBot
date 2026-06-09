import csv
import json
import tempfile
import unittest
from pathlib import Path

from data.paper_signal_runtime_alignment_review import run_paper_signal_runtime_alignment_review, run_default_paper_signal_runtime_alignment_review
from tools.audit_step_r18_8_paper_signal_runtime_alignment import run_audit

class PaperSignalRuntimeAlignmentReviewTests(unittest.TestCase):
    def _write_csv(self, path, rows):
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    def _sources(self, root):
        r18 = Path(root) / "r18"
        r187 = Path(root) / "r187"
        r18.mkdir(); r187.mkdir()
        (r18 / "live_public_market_data_paper_trading_virtual_capital_wallet_report.json").write_text(json.dumps({
            "live_public_paper_wallet_decision": "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW",
        }), encoding="utf-8")
        (r187 / "extended_public_stream_observation_dashboard_live_refresh_report.json").write_text(json.dumps({
            "extended_public_stream_observation_decision": "EXTENDED_PUBLIC_STREAM_OBSERVATION_READY_FOR_PAPER_SIGNAL_RUNTIME_ALIGNMENT_REVIEW",
        }), encoding="utf-8")
        self._write_csv(r187 / "extended_public_stream_observation_events.csv", [
            {"event_id":"E1","symbol":"BTCUSDT","last_price":"68000","event_time_utc":"2026-01-01T00:00:00+00:00","latency_ms":"10"},
            {"event_id":"E2","symbol":"ETHUSDT","last_price":"3500","event_time_utc":"2026-01-01T00:00:00+00:00","latency_ms":"11"},
            {"event_id":"E3","symbol":"SOLUSDT","last_price":"160","event_time_utc":"2026-01-01T00:00:00+00:00","latency_ms":"12"},
            {"event_id":"E4","symbol":"BNBUSDT","last_price":"590","event_time_utc":"2026-01-01T00:00:00+00:00","latency_ms":"13"},
            {"event_id":"E5","symbol":"ADAUSDT","last_price":"0.48","event_time_utc":"2026-01-01T00:00:00+00:00","latency_ms":"14"},
            {"event_id":"E6","symbol":"BTCUSDT","last_price":"68100","event_time_utc":"2026-01-01T00:00:10+00:00","latency_ms":"15"},
            {"event_id":"E7","symbol":"ETHUSDT","last_price":"3510","event_time_utc":"2026-01-01T00:00:10+00:00","latency_ms":"16"},
        ])
        self._write_csv(r187 / "extended_public_stream_mark_price_updates.csv", [
            {"wallet_id":"W1","symbol":"BTCUSDT","runtime_mark_price":"68000","runtime_unrealized_pnl_usd":"1","mark_price_update_only":"True"},
            {"wallet_id":"W2","symbol":"ETHUSDT","runtime_mark_price":"3500","runtime_unrealized_pnl_usd":"1","mark_price_update_only":"True"},
        ])
        return r18, r187

    def test_signal_alignment_passes_with_multi_cycle_source_events(self):
        with tempfile.TemporaryDirectory() as tmp:
            r18, r187 = self._sources(tmp)
            report = run_paper_signal_runtime_alignment_review(r18, r187, Path(tmp)/"out", True)
            self.assertTrue(report["paper_signal_runtime_alignment_passed"], report)
            self.assertEqual(report["version"], "0.45.7.14-r18.8-r2")
            self.assertGreaterEqual(report["runtime_paper_signal_count"], 5)
            self.assertEqual(report["same_source_event_alignment_count"], report["signal_market_alignment_count"])
            self.assertEqual(report["signal_market_alignment_pass_percent"], 100.0)
            self.assertGreaterEqual(report["signal_wallet_alignment_count"], 2)
            self.assertEqual(report["signal_to_order_conversion_count"], 0)
            self.assertFalse(report["next_signal_to_position_bridge_allowed"])
            self.assertFalse(report["next_real_order_allowed"])
            self.assertFalse(report["next_live_trading_allowed"])

    def test_holds_when_sources_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_paper_signal_runtime_alignment_review(Path(tmp)/"a", Path(tmp)/"b", Path(tmp)/"out", True)
            self.assertFalse(report["paper_signal_runtime_alignment_passed"])
            self.assertIn("SOURCE_R18_REPORT_MISSING", report["blocker_summary"])
            self.assertIn("SOURCE_R18_7_REPORT_MISSING", report["blocker_summary"])
            self.assertIn("SOURCE_R18_7_RUNTIME_EVENTS_MISSING", report["blocker_summary"])

    def test_no_api_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r18, r187 = self._sources(tmp)
            report = run_paper_signal_runtime_alignment_review(r18, r187, Path(tmp)/"out", True)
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
        self.assertTrue(callable(run_default_paper_signal_runtime_alignment_review))

if __name__ == "__main__":
    unittest.main()
