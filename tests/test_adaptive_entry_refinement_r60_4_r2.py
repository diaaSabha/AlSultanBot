
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data.institutional_entry_refinement_r60_4_r2 import (
    adaptive_chase_thresholds,
    build_entry_gate_r2,
    governance_locks,
    refine_row,
    run_entry_refinement,
)

class AdaptiveEntryRefinementR604R2Tests(unittest.TestCase):
    def test_btc_current_case_remains_approved(self):
        row = {"symbol":"BTCUSDT","edge_type":"TREND_BULL_LONG","direction":"LONG","entry_hard_block_codes":[],"entry_soft_block_codes":["RSI_PROXY_OVERBOUGHT_BUT_TRUE_RSI_ACCEPTABLE"],"entry_pass_codes":[],"indicator_snapshot":{"natr_5m_percent":0.19533993,"return_1m_window_percent":0.42254416}}
        ind = {"true_rsi_14":60.506022,"macd_hist":7.73,"ema_9_gt_21":True,"ema_21_gt_50":True}
        out = refine_row(row, ind)
        self.assertTrue(out["entry_approved_review_only"])
        self.assertIn("ADAPTIVE_CHASING_SPIKE_SOFT_WARNING", out["entry_soft_block_codes"])
        self.assertIn("TRUE_MACD_HIST_POSITIVE", out["entry_pass_codes"])
        self.assertIn("TRUE_EMA_STACK_BULLISH", out["entry_pass_codes"])

    def test_adaptive_hard_chase_blocks(self):
        row = {"symbol":"BTCUSDT","edge_type":"TREND_BULL_LONG","direction":"LONG","entry_hard_block_codes":[],"entry_soft_block_codes":[],"entry_pass_codes":[],"indicator_snapshot":{"natr_5m_percent":0.2,"return_1m_window_percent":0.9}}
        ind = {"true_rsi_14":60,"macd_hist":1,"ema_9_gt_21":True,"ema_21_gt_50":True}
        out = refine_row(row, ind)
        self.assertFalse(out["entry_approved_review_only"])
        self.assertIn("ADAPTIVE_CHASING_SPIKE_HARD_BLOCK", out["entry_hard_block_codes"])

    def test_true_macd_blocks_long(self):
        row = {"symbol":"BTCUSDT","edge_type":"TREND_BULL_LONG","direction":"LONG","entry_hard_block_codes":[],"entry_soft_block_codes":[],"entry_pass_codes":[],"indicator_snapshot":{"natr_5m_percent":0.2,"return_1m_window_percent":0.1}}
        ind = {"true_rsi_14":60,"macd_hist":-1,"ema_9_gt_21":True,"ema_21_gt_50":True}
        out = refine_row(row, ind)
        self.assertIn("TRUE_MACD_HIST_NOT_SUPPORTING_LONG", out["entry_hard_block_codes"])

    def test_ema_stack_blocks_long(self):
        row = {"symbol":"BTCUSDT","edge_type":"TREND_BULL_LONG","direction":"LONG","entry_hard_block_codes":[],"entry_soft_block_codes":[],"entry_pass_codes":[],"indicator_snapshot":{"natr_5m_percent":0.2,"return_1m_window_percent":0.1}}
        ind = {"true_rsi_14":60,"macd_hist":1,"ema_9_gt_21":False,"ema_21_gt_50":True}
        out = refine_row(row, ind)
        self.assertIn("TRUE_EMA_STACK_NOT_BULLISH", out["entry_hard_block_codes"])

    def test_locks_closed(self):
        locks = governance_locks()
        for key in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "paper_order_request_created", "position_opening_enabled"]:
            self.assertFalse(locks[key], key)

    def test_missing_sources_blocks(self):
        with mock.patch("data.institutional_entry_refinement_r60_4_r2._read_json", return_value={}):
            out = build_entry_gate_r2()
        self.assertFalse(out["r60_4_r2_passed"])
        self.assertIn("SOURCE_R60_4_R1_ENTRY_GATE_MISSING", out["blocker_summary"])

    def test_run_writes_outputs(self):
        tmp = Path(tempfile.mkdtemp())
        r1 = {"r60_4_r1_passed": True, "resolved_regime":"EXTREME_BULL", "entry_gate_results":[{"symbol":"BTCUSDT","edge_type":"TREND_BULL_LONG","direction":"LONG","entry_hard_block_codes":[],"entry_soft_block_codes":[],"entry_pass_codes":[],"indicator_snapshot":{"natr_5m_percent":0.195,"return_1m_window_percent":0.42},"signal_score":10,"signal_tier":"STRONG","entry_gate_score":100}]}
        ind = {"true_indicator_engine_passed": True, "indicator_rows":[{"symbol":"BTCUSDT","true_rsi_14":60.5,"macd_hist":7.7,"ema_9_gt_21":True,"ema_21_gt_50":True}]}
        def fake_read(path):
            s = str(path)
            if "r60_4_r1" in s: return r1
            if "true_indicator" in s: return ind
            return {}
        try:
            with mock.patch("data.institutional_entry_refinement_r60_4_r2.ENTRY_GATE_R2_JSON_PATH", tmp / "r60_4_r2_entry_gate_latest.json"), \
                 mock.patch("data.institutional_entry_refinement_r60_4_r2.ENTRY_GATE_R2_CSV_PATH", tmp / "r60_4_r2_entry_gate_latest.csv"), \
                 mock.patch("data.institutional_entry_refinement_r60_4_r2.ENTRY_GATE_R2_HISTORY_CSV_PATH", tmp / "r60_4_r2_entry_gate_history.csv"), \
                 mock.patch("data.institutional_entry_refinement_r60_4_r2.SOURCE_OF_TRUTH_PATH", tmp / "r60_4_r2_source_of_truth.json"), \
                 mock.patch("data.institutional_entry_refinement_r60_4_r2._read_json", side_effect=fake_read):
                out = run_entry_refinement(overwrite=True, progress=False)
                self.assertTrue(out["r60_4_r2_passed"])
                self.assertEqual(out["entry_approved_review_only_count"], 1)
                self.assertTrue((tmp / "r60_4_r2_entry_gate_latest.json").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
