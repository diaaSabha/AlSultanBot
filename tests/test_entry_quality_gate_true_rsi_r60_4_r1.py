
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data.institutional_entry_quality_gate_true_rsi_r60_4_r1 import (
    build_entry_gate_r1,
    governance_locks,
    integrate_true_rsi_row,
    run_entry_gate_true_rsi_integration,
)

class EntryQualityGateTrueRSIR604R1Tests(unittest.TestCase):
    def test_convert_proxy_hard_block_to_soft(self):
        base = {"symbol":"BTCUSDT","edge_type":"TREND_BULL_LONG","direction":"LONG","entry_hard_block_codes":["LONG_CHASING_OVERBOUGHT_RSI"],"entry_soft_block_codes":[],"entry_pass_codes":[],"signal_score":10}
        review = {"true_rsi_14":60.5,"true_indicator_interval":"5m","true_indicator_ready":True,"entry_hard_block_codes_after_true_rsi":[],"entry_soft_block_codes_after_true_rsi":["RSI_PROXY_OVERBOUGHT_BUT_TRUE_RSI_ACCEPTABLE"],"entry_pass_codes_after_true_rsi":["TRUE_RSI_TREND_LONG_RANGE_PASSED"],"true_rsi_adjustment_codes":["CONVERTED_PROXY_RSI_HARD_BLOCK_TO_SOFT_WARNING"]}
        out = integrate_true_rsi_row(base, review, None)
        self.assertTrue(out["entry_approved_review_only"])
        self.assertEqual(out["entry_decision"], "ENTRY_APPROVED_REVIEW_ONLY")
        self.assertNotIn("LONG_CHASING_OVERBOUGHT_RSI", out["entry_hard_block_codes"])
        self.assertIn("RSI_PROXY_OVERBOUGHT_BUT_TRUE_RSI_ACCEPTABLE", out["entry_soft_block_codes"])

    def test_keep_non_rsi_blockers(self):
        base = {"symbol":"BNBUSDT","edge_type":"TREND_BULL_LONG","direction":"LONG","entry_hard_block_codes":["SIGNAL_BLOCKER:TAKER_PRESSURE_AGAINST_LONG"],"entry_soft_block_codes":[],"entry_pass_codes":[]}
        review = {"true_rsi_14":60.0,"true_indicator_interval":"5m","true_indicator_ready":True,"entry_hard_block_codes_after_true_rsi":["SIGNAL_BLOCKER:TAKER_PRESSURE_AGAINST_LONG"],"entry_soft_block_codes_after_true_rsi":[],"entry_pass_codes_after_true_rsi":[],"true_rsi_adjustment_codes":[]}
        out = integrate_true_rsi_row(base, review, None)
        self.assertFalse(out["entry_approved_review_only"])
        self.assertIn("SIGNAL_BLOCKER:TAKER_PRESSURE_AGAINST_LONG", out["entry_hard_block_codes"])

    def test_true_rsi_overbought_remains_blocked(self):
        base = {"symbol":"BTCUSDT","edge_type":"TREND_BULL_LONG","direction":"LONG","entry_hard_block_codes":["LONG_CHASING_OVERBOUGHT_RSI"],"entry_soft_block_codes":[],"entry_pass_codes":[]}
        review = {"true_rsi_14":86.0,"true_indicator_interval":"5m","true_indicator_ready":True,"entry_hard_block_codes_after_true_rsi":["LONG_CHASING_OVERBOUGHT_RSI","TRUE_RSI_TREND_LONG_OVERBOUGHT"],"entry_soft_block_codes_after_true_rsi":[],"entry_pass_codes_after_true_rsi":[],"true_rsi_adjustment_codes":["TRUE_RSI_CONFIRMS_OVERBOUGHT_BLOCK"]}
        out = integrate_true_rsi_row(base, review, None)
        self.assertFalse(out["entry_approved_review_only"])
        self.assertIn("TRUE_RSI_TREND_LONG_OVERBOUGHT", out["entry_hard_block_codes"])

    def test_locks_closed(self):
        locks = governance_locks()
        for key in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "paper_order_request_created", "position_opening_enabled"]:
            self.assertFalse(locks[key], key)

    def test_missing_sources_blocks(self):
        with mock.patch("data.institutional_entry_quality_gate_true_rsi_r60_4_r1._read_json", return_value={}):
            out = build_entry_gate_r1()
        self.assertFalse(out["r60_4_r1_passed"])
        self.assertIn("SOURCE_R60_4_BASE_ENTRY_GATE_MISSING", out["blocker_summary"])

    def test_run_writes_outputs(self):
        tmp = Path(tempfile.mkdtemp())
        base_entry = {"r60_4_passed": True, "resolved_regime":"EXTREME_BULL", "entry_gate_results":[{"symbol":"BTCUSDT","edge_type":"TREND_BULL_LONG","direction":"LONG","entry_hard_block_codes":["LONG_CHASING_OVERBOUGHT_RSI"],"entry_soft_block_codes":[],"entry_pass_codes":[],"signal_score":10,"signal_tier":"STRONG","entry_gate_score":100}]}
        true_ind = {"true_indicator_engine_passed": True, "indicator_rows":[{"symbol":"BTCUSDT","interval":"5m","true_rsi_14":60.5,"indicator_ready":True}]}
        review = {"entry_true_rsi_review_passed": True, "review_rows":[{"symbol":"BTCUSDT","edge_type":"TREND_BULL_LONG","direction":"LONG","true_rsi_14":60.5,"true_indicator_interval":"5m","true_indicator_ready":True,"entry_hard_block_codes_after_true_rsi":[],"entry_soft_block_codes_after_true_rsi":["RSI_PROXY_OVERBOUGHT_BUT_TRUE_RSI_ACCEPTABLE"],"entry_pass_codes_after_true_rsi":["TRUE_RSI_TREND_LONG_RANGE_PASSED"],"true_rsi_adjustment_codes":["CONVERTED_PROXY_RSI_HARD_BLOCK_TO_SOFT_WARNING"]}]}
        def fake_read(path):
            s = str(path)
            if "r60_1" in s: return {"r60_1_passed": True}
            if "r60_2" in s: return {"r60_2_passed": True, "resolved_regime":"EXTREME_BULL", "regime_confidence":1.0}
            if "r60_3" in s: return {"r60_3_passed": True}
            if "r60_4_entry_gate_latest" in s: return base_entry
            if "true_indicator" in s: return true_ind
            if "true_rsi_review" in s: return review
            return {}
        try:
            with mock.patch("data.institutional_entry_quality_gate_true_rsi_r60_4_r1.ENTRY_GATE_R1_JSON_PATH", tmp / "r60_4_r1_entry_gate_latest.json"), \
                 mock.patch("data.institutional_entry_quality_gate_true_rsi_r60_4_r1.ENTRY_GATE_R1_CSV_PATH", tmp / "r60_4_r1_entry_gate_latest.csv"), \
                 mock.patch("data.institutional_entry_quality_gate_true_rsi_r60_4_r1.ENTRY_GATE_R1_HISTORY_CSV_PATH", tmp / "r60_4_r1_entry_gate_history.csv"), \
                 mock.patch("data.institutional_entry_quality_gate_true_rsi_r60_4_r1.SOURCE_OF_TRUTH_PATH", tmp / "r60_4_r1_source_of_truth.json"), \
                 mock.patch("data.institutional_entry_quality_gate_true_rsi_r60_4_r1._read_json", side_effect=fake_read):
                out = run_entry_gate_true_rsi_integration(overwrite=True, progress=False)
                self.assertTrue(out["r60_4_r1_passed"])
                self.assertEqual(out["entry_approved_review_only_count"], 1)
                self.assertTrue((tmp / "r60_4_r1_entry_gate_latest.json").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
