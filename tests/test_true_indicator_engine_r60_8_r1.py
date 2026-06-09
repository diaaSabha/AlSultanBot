
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data.institutional_true_indicator_engine_r60_8_r1 import (
    compute_indicator_row,
    compute_rsi,
    governance_locks,
    re_review_entry_gate_with_true_rsi,
    run_true_indicator_hardening,
)

def kline_row(close):
    return [0, str(close), str(close), str(close), str(close), "1", 0]

class TrueIndicatorEngineR608R1Tests(unittest.TestCase):
    def test_compute_rsi_flat(self):
        self.assertEqual(compute_rsi([100] * 20, 14), 50.0)

    def test_compute_indicator_row_ready(self):
        raw = [kline_row(x) for x in [100,101,102,101,103,104,103,105,106,105,107,108,107,109,110,111,110,112,113,112,114,115,114,116,117,118,117,119,120,121,120,122,123,124,123,125,126,127,126,128,129,130,129,131,132,133,132,134,135,136,135,137,138,139,138,140,141,142,141,143]]
        row = compute_indicator_row("BTCUSDT", raw, "5m")
        self.assertTrue(row["indicator_ready"])
        self.assertIsNotNone(row["true_rsi_14"])
        self.assertIsNotNone(row["macd_hist"])

    def test_rereview_converts_proxy_block_when_true_rsi_ok(self):
        entry_gate = {
            "r60_4_passed": True,
            "entry_gate_results": [{
                "symbol": "BTCUSDT",
                "edge_type": "TREND_BULL_LONG",
                "direction": "LONG",
                "entry_decision": "ENTRY_BLOCKED_REVIEW_ONLY",
                "entry_hard_block_codes": ["LONG_CHASING_OVERBOUGHT_RSI"],
                "entry_soft_block_codes": [],
                "entry_pass_codes": [],
                "signal_score": 10,
            }]
        }
        indicators = {
            "true_indicator_engine_passed": True,
            "network_used": False,
            "indicator_rows": [{"symbol": "BTCUSDT", "interval": "5m", "true_rsi_14": 68.0, "indicator_ready": True}]
        }
        with mock.patch("data.institutional_true_indicator_engine_r60_8_r1._read_json", return_value=entry_gate):
            out = re_review_entry_gate_with_true_rsi(indicators)
        row = out["review_rows"][0]
        self.assertTrue(row["entry_approved_after_true_rsi_review_only"])
        self.assertIn("CONVERTED_PROXY_RSI_HARD_BLOCK_TO_SOFT_WARNING", row["true_rsi_adjustment_codes"])
        self.assertNotIn("LONG_CHASING_OVERBOUGHT_RSI", row["entry_hard_block_codes_after_true_rsi"])

    def test_rereview_keeps_true_rsi_overbought_block(self):
        entry_gate = {
            "r60_4_passed": True,
            "entry_gate_results": [{
                "symbol": "BTCUSDT",
                "edge_type": "TREND_BULL_LONG",
                "direction": "LONG",
                "entry_decision": "ENTRY_BLOCKED_REVIEW_ONLY",
                "entry_hard_block_codes": ["LONG_CHASING_OVERBOUGHT_RSI"],
                "entry_soft_block_codes": [],
                "entry_pass_codes": [],
                "signal_score": 10,
            }]
        }
        indicators = {
            "true_indicator_engine_passed": True,
            "network_used": False,
            "indicator_rows": [{"symbol": "BTCUSDT", "interval": "5m", "true_rsi_14": 86.0, "indicator_ready": True}]
        }
        with mock.patch("data.institutional_true_indicator_engine_r60_8_r1._read_json", return_value=entry_gate):
            out = re_review_entry_gate_with_true_rsi(indicators)
        row = out["review_rows"][0]
        self.assertFalse(row["entry_approved_after_true_rsi_review_only"])
        self.assertIn("TRUE_RSI_TREND_LONG_OVERBOUGHT", row["entry_hard_block_codes_after_true_rsi"])

    def test_no_network_holds(self):
        with mock.patch("data.institutional_true_indicator_engine_r60_8_r1._read_json", side_effect=lambda p: {"r60_1_passed": True} if "r60_1" in str(p) else {"r60_4_passed": True, "entry_gate_results": [{"symbol":"BTCUSDT"}]} if "r60_4" in str(p) else {"r60_8_passed": True}):
            out = run_true_indicator_hardening(allow_public_network=False)
        self.assertFalse(out["r60_8_r1_passed"])
        self.assertIn("PUBLIC_NETWORK_NOT_ALLOWED_FOR_TRUE_INDICATORS", out["blocker_summary"])

    def test_locks_closed(self):
        locks = governance_locks()
        for key in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "paper_order_request_created", "position_opening_enabled"]:
            self.assertFalse(locks[key], key)

    def test_run_writes_outputs_with_mocked_fetch(self):
        tmp = Path(tempfile.mkdtemp())
        raw = [kline_row(100 + (i % 5) + i * 0.1) for i in range(80)]
        def fake_read(path):
            s = str(path)
            if "r60_1" in s: return {"r60_1_passed": True}
            if "r60_4" in s: return {"r60_4_passed": True, "entry_gate_results": [{"symbol":"BTCUSDT","edge_type":"TREND_BULL_LONG","direction":"LONG","entry_hard_block_codes":["LONG_CHASING_OVERBOUGHT_RSI"],"entry_soft_block_codes":[],"entry_pass_codes":[],"signal_score":10}]}
            if "r60_8" in s: return {"r60_8_passed": True}
            return {}
        try:
            with mock.patch("data.institutional_true_indicator_engine_r60_8_r1.TRUE_INDICATOR_JSON_PATH", tmp / "r60_8_r1_true_indicator_snapshot_latest.json"), \
                 mock.patch("data.institutional_true_indicator_engine_r60_8_r1.TRUE_INDICATOR_CSV_PATH", tmp / "r60_8_r1_true_indicator_snapshot_latest.csv"), \
                 mock.patch("data.institutional_true_indicator_engine_r60_8_r1.ENTRY_REREVIEW_JSON_PATH", tmp / "r60_8_r1_entry_gate_true_rsi_review_latest.json"), \
                 mock.patch("data.institutional_true_indicator_engine_r60_8_r1.ENTRY_REREVIEW_CSV_PATH", tmp / "r60_8_r1_entry_gate_true_rsi_review_latest.csv"), \
                 mock.patch("data.institutional_true_indicator_engine_r60_8_r1.SOURCE_OF_TRUTH_PATH", tmp / "r60_8_r1_source_of_truth.json"), \
                 mock.patch("data.institutional_true_indicator_engine_r60_8_r1._read_json", side_effect=fake_read), \
                 mock.patch("data.institutional_true_indicator_engine_r60_8_r1.fetch_public_klines", return_value=raw):
                out = run_true_indicator_hardening(allow_public_network=True, progress=False)
                self.assertTrue(out["r60_8_r1_passed"])
                self.assertTrue((tmp / "r60_8_r1_true_indicator_snapshot_latest.json").exists())
                self.assertTrue((tmp / "r60_8_r1_entry_gate_true_rsi_review_latest.json").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
