
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data.institutional_entry_quality_gate_r60_4 import (
    build_entry_gate,
    evaluate_entry,
    governance_locks,
    run_entry_quality_gate,
)

def market():
    return {
        "r60_1_passed": True,
        "symbol_snapshots": {
            "BTCUSDT": {"feature_summary": {"last_price": 100, "natr_1h_percent": 1.0, "natr_5m_percent": 0.2}},
            "SOLUSDT": {"feature_summary": {"last_price": 66, "natr_1h_percent": 1.6, "natr_5m_percent": 0.3}},
            "ETHUSDT": {"feature_summary": {"last_price": 1675, "natr_1h_percent": 1.4, "natr_5m_percent": 0.25}},
        }
    }

def regime(name="EXTREME_BULL"):
    return {"r60_2_passed": True, "resolved_regime": name, "regime_confidence": 1.0}

def btc_signal():
    return {
        "edge_id":"Edge #1","edge_name":"x","edge_type":"TREND_BULL_LONG","symbol":"BTCUSDT","direction":"LONG",
        "signal_score":10,"signal_tier":"STRONG","signal_blocker_codes":[],
        "indicator_snapshot":{"rsi_proxy":65,"macd_hist_proxy":1,"return_1m_window_percent":0.2,"return_5m_window_percent":0.2,"return_15m_window_percent":1.0,"return_1h_window_percent":2.0,"spread_bps":0.1,"book_imbalance":0.7,"taker_buy_ratio":0.7,"natr_1h_percent":1.0,"natr_5m_percent":0.2,"relative_strength_vs_btc_24h":1.0}
    }

class EntryQualityGateV2R604Tests(unittest.TestCase):
    def test_approves_clean_btc_long_review_only(self):
        out = evaluate_entry(btc_signal(), market(), regime())
        self.assertTrue(out["entry_approved_review_only"])
        self.assertEqual(out["entry_decision"], "ENTRY_APPROVED_REVIEW_ONLY")
        self.assertFalse(out["paper_position_created"])
        self.assertFalse(out["paper_order_request_created"])
        self.assertFalse(out["real_order_submitted"])

    def test_blocks_overbought_long(self):
        sig = btc_signal()
        sig["indicator_snapshot"] = dict(sig["indicator_snapshot"])
        sig["indicator_snapshot"]["rsi_proxy"] = 90
        out = evaluate_entry(sig, market(), regime())
        self.assertFalse(out["entry_approved_review_only"])
        self.assertIn("LONG_CHASING_OVERBOUGHT_RSI", out["entry_hard_block_codes"])

    def test_blocks_signal_blocker(self):
        sig = btc_signal()
        sig["signal_blocker_codes"] = ["TAKER_PRESSURE_AGAINST_LONG"]
        out = evaluate_entry(sig, market(), regime())
        self.assertFalse(out["entry_approved_review_only"])
        self.assertIn("SIGNAL_BLOCKER:TAKER_PRESSURE_AGAINST_LONG", out["entry_hard_block_codes"])

    def test_blocks_short_in_bull(self):
        sig = {
            "edge_id":"Edge #2","edge_name":"x","edge_type":"FUNDING_SHORT","symbol":"ETHUSDT","direction":"SHORT",
            "signal_score":8,"signal_tier":"STRONG","signal_blocker_codes":[],
            "indicator_snapshot":{"rsi_proxy":50,"return_1m_window_percent":0.1,"return_5m_window_percent":-0.1,"return_15m_window_percent":1.0,"return_1h_window_percent":2.0,"spread_bps":0.1,"book_imbalance":0.6,"taker_buy_ratio":0.6,"natr_1h_percent":1.4,"natr_5m_percent":0.25}
        }
        out = evaluate_entry(sig, market(), regime())
        self.assertFalse(out["entry_approved_review_only"])
        self.assertIn("SHORT_BLOCKED_IN_BULL_REGIME", out["entry_hard_block_codes"])

    def test_missing_sources_block(self):
        with mock.patch("data.institutional_entry_quality_gate_r60_4._read_json", return_value={}):
            payload = build_entry_gate()
        self.assertFalse(payload["r60_4_passed"])
        self.assertIn("SOURCE_R60_1_MARKET_SNAPSHOT_MISSING", payload["blocker_summary"])
        self.assertIn("SOURCE_R60_3_SIGNAL_SCORES_MISSING", payload["blocker_summary"])

    def test_locks_closed(self):
        locks = governance_locks()
        for key in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "network_used"]:
            self.assertFalse(locks[key], key)

    def test_run_writes_outputs_with_mocked_paths(self):
        tmp = Path(tempfile.mkdtemp())
        signals = {
            "r60_3_passed": True,
            "edge_scores": [btc_signal()],
        }
        def fake_read(path):
            s = str(path)
            if "r60_1" in s: return market()
            if "r60_2" in s: return regime()
            if "r60_3" in s: return signals
            return {}
        try:
            with mock.patch("data.institutional_entry_quality_gate_r60_4.ENTRY_GATE_JSON_PATH", tmp / "r60_4_entry_gate_latest.json"), \
                 mock.patch("data.institutional_entry_quality_gate_r60_4.ENTRY_GATE_CSV_PATH", tmp / "r60_4_entry_gate_latest.csv"), \
                 mock.patch("data.institutional_entry_quality_gate_r60_4.ENTRY_GATE_HISTORY_CSV_PATH", tmp / "r60_4_entry_gate_history.csv"), \
                 mock.patch("data.institutional_entry_quality_gate_r60_4.SOURCE_OF_TRUTH_PATH", tmp / "r60_4_source_of_truth.json"), \
                 mock.patch("data.institutional_entry_quality_gate_r60_4._read_json", side_effect=fake_read):
                out = run_entry_quality_gate(overwrite=True, progress=False)
                self.assertTrue(out["r60_4_passed"])
                self.assertTrue((tmp / "r60_4_entry_gate_latest.json").exists())
                self.assertTrue((tmp / "r60_4_entry_gate_latest.csv").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
