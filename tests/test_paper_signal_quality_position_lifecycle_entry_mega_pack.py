import csv
import json
import tempfile
import unittest
from pathlib import Path

from data.paper_signal_quality_position_lifecycle_entry_mega_pack import (
    run_paper_signal_quality_position_lifecycle_entry_mega_pack,
    run_default_paper_signal_quality_position_lifecycle_entry_mega_pack,
)
from tools.audit_step_r19_0_paper_signal_quality_position_lifecycle import run_audit

class PaperSignalQualityPositionLifecycleEntryMegaPackTests(unittest.TestCase):
    def _write_csv(self, path, rows):
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    def _sources(self, root):
        r18 = Path(root) / "r18"
        r188 = Path(root) / "r188"
        r18.mkdir(); r188.mkdir()
        (r18 / "live_public_market_data_paper_trading_virtual_capital_wallet_report.json").write_text(json.dumps({
            "live_public_paper_wallet_decision": "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW",
        }), encoding="utf-8")
        (r188 / "paper_signal_runtime_alignment_review_report.json").write_text(json.dumps({
            "paper_signal_runtime_alignment_decision": "PAPER_SIGNAL_RUNTIME_ALIGNMENT_READY_FOR_SIGNAL_QUALITY_FALSE_SIGNAL_DIAGNOSTICS_REVIEW",
        }), encoding="utf-8")
        self._write_csv(r188 / "runtime_paper_signals.csv", [
            {"signal_id":"S1","symbol":"BTCUSDT","side":"BUY_PAPER_SIGNAL","signal_score":"0.82","source_price":"68000","signal_freshness_seconds":"0","signal_to_market_latency_ms":"100"},
            {"signal_id":"S2","symbol":"ETHUSDT","side":"BUY_PAPER_SIGNAL","signal_score":"0.76","source_price":"3500","signal_freshness_seconds":"0","signal_to_market_latency_ms":"120"},
            {"signal_id":"S3","symbol":"SOLUSDT","side":"BUY_PAPER_SIGNAL","signal_score":"0.66","source_price":"160","signal_freshness_seconds":"0","signal_to_market_latency_ms":"140"},
            {"signal_id":"S4","symbol":"BNBUSDT","side":"WATCH_ONLY_SIGNAL","signal_score":"0.51","source_price":"590","signal_freshness_seconds":"0","signal_to_market_latency_ms":"160"},
            {"signal_id":"S5","symbol":"ADAUSDT","side":"WATCH_ONLY_SIGNAL","signal_score":"0.49","source_price":"0.48","signal_freshness_seconds":"0","signal_to_market_latency_ms":"180"},
        ])
        self._write_csv(r188 / "signal_market_alignment.csv", [
            {"signal_id":"S1","alignment_passed":"True"},
            {"signal_id":"S2","alignment_passed":"True"},
            {"signal_id":"S3","alignment_passed":"True"},
            {"signal_id":"S4","alignment_passed":"True"},
            {"signal_id":"S5","alignment_passed":"True"},
        ])
        self._write_csv(r188 / "signal_wallet_mark_alignment.csv", [
            {"signal_id":"S1","wallet_id":"W1","symbol":"BTCUSDT","alignment_passed":"True","mark_price_update_only":"True"},
            {"signal_id":"S2","wallet_id":"W1","symbol":"ETHUSDT","alignment_passed":"True","mark_price_update_only":"True"},
            {"signal_id":"S3","wallet_id":"W1","symbol":"SOLUSDT","alignment_passed":"True","mark_price_update_only":"True"},
        ])
        return r18, r188

    def test_mega_pack_passes_with_r18_8_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            r18, r188 = self._sources(tmp)
            report = run_paper_signal_quality_position_lifecycle_entry_mega_pack(r18, r188, Path(tmp)/"out", True)
            self.assertTrue(report["paper_signal_quality_position_lifecycle_passed"], report)
            self.assertEqual(report["version"], "0.45.7.15-r19.0")
            self.assertGreaterEqual(report["signal_quality_diagnostic_count"], 5)
            self.assertEqual(report["quality_diagnostic_pass_percent"], 100.0)
            self.assertEqual(report["false_signal_flagged_count"], 0)
            self.assertGreaterEqual(report["paper_position_intent_count"], 1)
            self.assertGreaterEqual(report["open_paper_position_count"], 1)
            self.assertEqual(report["position_order_request_count"], 0)
            self.assertEqual(report["position_real_order_submitted_count"], 0)
            self.assertEqual(report["wallet_exposure_cap_pass_percent"], 100.0)
            self.assertFalse(report["next_real_order_allowed"])
            self.assertFalse(report["next_live_trading_allowed"])

    def test_holds_when_sources_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_paper_signal_quality_position_lifecycle_entry_mega_pack(Path(tmp)/"a", Path(tmp)/"b", Path(tmp)/"out", True)
            self.assertFalse(report["paper_signal_quality_position_lifecycle_passed"])
            self.assertIn("SOURCE_R18_REPORT_MISSING", report["blocker_summary"])
            self.assertIn("SOURCE_R18_8_REPORT_MISSING", report["blocker_summary"])
            self.assertIn("SOURCE_R18_8_RUNTIME_PAPER_SIGNALS_MISSING", report["blocker_summary"])

    def test_no_api_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r18, r188 = self._sources(tmp)
            report = run_paper_signal_quality_position_lifecycle_entry_mega_pack(r18, r188, Path(tmp)/"out", True)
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
        self.assertTrue(callable(run_default_paper_signal_quality_position_lifecycle_entry_mega_pack))

if __name__ == "__main__":
    unittest.main()
