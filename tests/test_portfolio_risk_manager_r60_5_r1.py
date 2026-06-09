
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data.institutional_portfolio_risk_manager_r60_5_r1 import (
    build_portfolio_risk_r1,
    evaluate_portfolio,
    governance_locks,
    proposed_allocation_fraction,
    risk_heat_fraction,
    run_portfolio_risk_r1,
)

class PortfolioRiskManagerR605R1Tests(unittest.TestCase):
    def test_btc_candidate_gets_review_allocation(self):
        entry_gate = {
            "r60_4_r2_passed": True,
            "resolved_regime": "EXTREME_BULL",
            "entry_approved_review_only_count": 1,
            "entry_gate_results": [{
                "symbol":"BTCUSDT","edge_type":"TREND_BULL_LONG","direction":"LONG",
                "entry_approved_review_only": True, "entry_gate_score":100, "signal_score":10,
                "signal_tier":"STRONG", "entry_soft_block_codes":["ADAPTIVE_CHASING_SPIKE_SOFT_WARNING"],
            }]
        }
        atr_contract = {
            "r60_6_r1_passed": True,
            "approved_position_plan_count": 1,
            "position_plans": [{
                "symbol":"BTCUSDT","edge_type":"TREND_BULL_LONG","direction":"LONG",
                "position_plan_decision":"POSITION_PLAN_READY_REVIEW_ONLY",
                "atr_policy_name":"BLENDED_15M_1H_TREND_ATR",
                "effective_natr_percent":0.82237258,
                "initial_stop_distance_percent":1.11020298,
                "minimum_age_seconds":900,
                "minimum_age_cycles":15,
            }]
        }
        results = evaluate_portfolio(entry_gate, atr_contract)
        self.assertEqual(len(results), 1)
        self.assertTrue(results[0]["portfolio_approved_review_only"])
        self.assertGreater(results[0]["proposed_allocation_usd"], 0)
        self.assertGreater(results[0]["estimated_risk_heat_usd"], 0)
        self.assertFalse(results[0]["paper_order_request_created"])

    def test_missing_atr_plan_blocks(self):
        entry_gate = {"resolved_regime":"EXTREME_BULL","entry_gate_results":[{"symbol":"BTCUSDT","edge_type":"TREND_BULL_LONG","direction":"LONG","entry_approved_review_only":True,"entry_gate_score":100,"signal_score":10}]}
        atr_contract = {"position_plans":[]}
        results = evaluate_portfolio(entry_gate, atr_contract)
        self.assertFalse(results[0]["portfolio_approved_review_only"])
        self.assertIn("ATR_TIMING_POSITION_PLAN_MISSING", results[0]["portfolio_hard_block_codes"])

    def test_allocation_and_heat_positive(self):
        entry = {"edge_type":"TREND_BULL_LONG","entry_gate_score":100,"signal_score":10,"entry_soft_block_codes":["ADAPTIVE_CHASING_SPIKE_SOFT_WARNING"]}
        plan = {"initial_stop_distance_percent":1.11020298}
        alloc = proposed_allocation_fraction(entry, plan, "EXTREME_BULL")
        self.assertGreater(alloc, 0)
        self.assertGreater(risk_heat_fraction(alloc, plan), 0)

    def test_locks_closed(self):
        locks = governance_locks()
        for key in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "paper_order_request_created", "position_opening_enabled"]:
            self.assertFalse(locks[key], key)

    def test_missing_sources_blocks(self):
        with mock.patch("data.institutional_portfolio_risk_manager_r60_5_r1._read_json", return_value={}):
            out = build_portfolio_risk_r1()
        self.assertFalse(out["r60_5_r1_passed"])
        self.assertIn("SOURCE_R60_4_R2_ENTRY_GATE_MISSING", out["blocker_summary"])

    def test_run_writes_outputs(self):
        tmp = Path(tempfile.mkdtemp())
        entry_gate = {
            "r60_4_r2_passed": True,
            "resolved_regime": "EXTREME_BULL",
            "entry_approved_review_only_count": 1,
            "entry_gate_results": [{"symbol":"BTCUSDT","edge_type":"TREND_BULL_LONG","direction":"LONG","entry_approved_review_only":True,"entry_gate_score":100,"signal_score":10,"signal_tier":"STRONG","entry_soft_block_codes":["ADAPTIVE_CHASING_SPIKE_SOFT_WARNING"]}]
        }
        atr = {
            "r60_6_r1_passed": True,
            "approved_position_plan_count": 1,
            "position_plans": [{"symbol":"BTCUSDT","edge_type":"TREND_BULL_LONG","direction":"LONG","position_plan_decision":"POSITION_PLAN_READY_REVIEW_ONLY","atr_policy_name":"BLENDED_15M_1H_TREND_ATR","effective_natr_percent":0.822,"initial_stop_distance_percent":1.1102,"minimum_age_seconds":900,"minimum_age_cycles":15}]
        }
        def fake_read(path):
            s = str(path)
            if "r60_4_r2" in s: return entry_gate
            if "r60_6_r1" in s: return atr
            return {}
        try:
            with mock.patch("data.institutional_portfolio_risk_manager_r60_5_r1.PORTFOLIO_RISK_R1_JSON_PATH", tmp / "r60_5_r1_portfolio_risk_latest.json"), \
                 mock.patch("data.institutional_portfolio_risk_manager_r60_5_r1.PORTFOLIO_RISK_R1_CSV_PATH", tmp / "r60_5_r1_portfolio_risk_latest.csv"), \
                 mock.patch("data.institutional_portfolio_risk_manager_r60_5_r1.PORTFOLIO_RISK_R1_HISTORY_CSV_PATH", tmp / "r60_5_r1_portfolio_risk_history.csv"), \
                 mock.patch("data.institutional_portfolio_risk_manager_r60_5_r1.SOURCE_OF_TRUTH_PATH", tmp / "r60_5_r1_source_of_truth.json"), \
                 mock.patch("data.institutional_portfolio_risk_manager_r60_5_r1._read_json", side_effect=fake_read):
                out = run_portfolio_risk_r1(overwrite=True, progress=False)
                self.assertTrue(out["r60_5_r1_passed"])
                self.assertEqual(out["portfolio_approved_review_only_count"], 1)
                self.assertTrue((tmp / "r60_5_r1_portfolio_risk_latest.json").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
