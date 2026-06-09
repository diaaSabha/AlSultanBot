
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data.institutional_atr_timing_contract_r60_6_r1 import (
    atr_policy_for_edge,
    build_atr_timing_contract,
    build_position_plan_for_entry,
    compute_effective_natr_percent,
    governance_locks,
    minimum_age_cycles,
    run_atr_timing_contract,
)

class ATRTimingContractR606R1Tests(unittest.TestCase):
    def test_trend_policy_uses_1h_blend(self):
        policy = atr_policy_for_edge("TREND_BULL_LONG")
        self.assertEqual(policy["primary_atr_key"], "natr_1h_percent")
        eff = compute_effective_natr_percent({"natr_1h_percent":1.09110086,"natr_5m_percent":0.19533993}, policy)
        self.assertGreater(eff, 0.7)
        self.assertLess(eff, 1.2)

    def test_minimum_age_cycles_uses_seconds(self):
        self.assertEqual(minimum_age_cycles("TREND_BULL_LONG", 60), 15)
        self.assertEqual(minimum_age_cycles("VOLATILITY_PULLBACK", 60), 10)
        self.assertEqual(minimum_age_cycles("MEAN_REVERSION", 60), 5)

    def test_btc_position_plan_ready(self):
        row = {"symbol":"BTCUSDT","edge_type":"TREND_BULL_LONG","direction":"LONG","entry_approved_review_only":True,"entry_soft_block_codes":["ADAPTIVE_CHASING_SPIKE_SOFT_WARNING"],"indicator_snapshot":{"natr_1h_percent":1.09110086,"natr_5m_percent":0.19533993}}
        plan = build_position_plan_for_entry(row, 60)
        self.assertEqual(plan["position_plan_decision"], "POSITION_PLAN_READY_REVIEW_ONLY")
        self.assertEqual(plan["minimum_age_seconds"], 900)
        self.assertEqual(plan["minimum_age_cycles"], 15)
        self.assertIn("ENTRY_HAS_ADAPTIVE_CHASE_SOFT_WARNING", plan["position_plan_warnings"])
        self.assertFalse(plan["paper_order_request_created"])

    def test_blocked_entry_gets_blocked_plan(self):
        row = {"symbol":"SOLUSDT","edge_type":"VOLATILITY_PULLBACK","direction":"LONG","entry_approved_review_only":False,"entry_soft_block_codes":[],"indicator_snapshot":{"natr_1h_percent":1.5,"natr_5m_percent":0.3}}
        plan = build_position_plan_for_entry(row, 60)
        self.assertEqual(plan["position_plan_decision"], "POSITION_PLAN_BLOCKED_NO_ENTRY_APPROVAL")

    def test_locks_closed(self):
        locks = governance_locks()
        for key in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "paper_order_request_created", "position_opening_enabled"]:
            self.assertFalse(locks[key], key)

    def test_missing_sources_blocks(self):
        with mock.patch("data.institutional_atr_timing_contract_r60_6_r1._read_json", return_value={}):
            out = build_atr_timing_contract()
        self.assertFalse(out["r60_6_r1_passed"])
        self.assertIn("SOURCE_R60_4_R2_ENTRY_GATE_MISSING", out["blocker_summary"])

    def test_run_writes_outputs(self):
        tmp = Path(tempfile.mkdtemp())
        entry = {"r60_4_r2_passed": True, "resolved_regime":"EXTREME_BULL", "entry_gate_results":[{"symbol":"BTCUSDT","edge_type":"TREND_BULL_LONG","direction":"LONG","entry_approved_review_only":True,"entry_soft_block_codes":["ADAPTIVE_CHASING_SPIKE_SOFT_WARNING"],"indicator_snapshot":{"natr_1h_percent":1.09110086,"natr_5m_percent":0.19533993}}]}
        contract = {"position_manager_contract_status":"POSITION_MANAGER_V2_DYNAMIC_EXIT_CONTRACT_CREATED"}
        scenarios = {"r60_6_passed": True}
        def fake_read(path):
            s = str(path)
            if "r60_4_r2" in s: return entry
            if "contract" in s: return contract
            if "scenarios" in s: return scenarios
            return {}
        try:
            with mock.patch("data.institutional_atr_timing_contract_r60_6_r1.ATR_TIMING_CONTRACT_JSON_PATH", tmp / "r60_6_r1_atr_timing_contract_latest.json"), \
                 mock.patch("data.institutional_atr_timing_contract_r60_6_r1.ATR_TIMING_ENTRY_PLAN_CSV_PATH", tmp / "r60_6_r1_atr_timing_entry_plan_latest.csv"), \
                 mock.patch("data.institutional_atr_timing_contract_r60_6_r1.ATR_TIMING_HISTORY_CSV_PATH", tmp / "r60_6_r1_atr_timing_history.csv"), \
                 mock.patch("data.institutional_atr_timing_contract_r60_6_r1.SOURCE_OF_TRUTH_PATH", tmp / "r60_6_r1_source_of_truth.json"), \
                 mock.patch("data.institutional_atr_timing_contract_r60_6_r1._read_json", side_effect=fake_read):
                out = run_atr_timing_contract(overwrite=True, progress=False, cycle_seconds=60)
                self.assertTrue(out["r60_6_r1_passed"])
                self.assertEqual(out["approved_position_plan_count"], 1)
                self.assertTrue((tmp / "r60_6_r1_atr_timing_contract_latest.json").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
