import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data.institutional_portfolio_risk_manager_r60_5 import (
    build_portfolio_risk, estimate_pair_correlation, evaluate_portfolio_candidates, governance_locks, run_portfolio_risk_manager,
)

def approved_entry(symbol="BTCUSDT", edge_type="TREND_BULL_LONG", score=100):
    return {"edge_id":"Edge #1","edge_name":"x","edge_type":edge_type,"symbol":symbol,"direction":"LONG","entry_decision":"ENTRY_APPROVED_REVIEW_ONLY","entry_approved_review_only":True,"entry_gate_score":score,"signal_score":10,"signal_tier":"STRONG","indicator_snapshot":{"natr_1h_percent":1.0,"return_1m_window_percent":0.5,"return_5m_window_percent":0.5,"return_15m_window_percent":1.0,"return_1h_window_percent":2.0}}

class PortfolioRiskManagerV2R605Tests(unittest.TestCase):
    def test_zero_entry_approved_is_passed_no_allocation(self):
        entry_gate = {"r60_4_passed": True, "entry_approved_review_only_count": 0, "entry_gate_results": []}
        def fake(path):
            s=str(path)
            if "r60_1" in s: return {"r60_1_passed": True}
            if "r60_2" in s: return {"r60_2_passed": True, "resolved_regime":"EXTREME_BULL", "regime_confidence":1.0}
            if "r60_3" in s: return {"r60_3_passed": True}
            if "r60_4" in s: return entry_gate
            return {}
        with mock.patch("data.institutional_portfolio_risk_manager_r60_5._read_json", side_effect=fake):
            payload = build_portfolio_risk()
        self.assertTrue(payload["r60_5_passed"])
        self.assertEqual(payload["portfolio_candidate_count"], 0)
        self.assertIn("NO_APPROVED_ENTRIES_FOR_PORTFOLIO_RISK", payload["portfolio_notes"])
        self.assertEqual(payload["total_proposed_allocation_usd"], 0)

    def test_approved_entry_can_receive_review_allocation(self):
        results = evaluate_portfolio_candidates({"entry_gate_results":[approved_entry()], "entry_approved_review_only_count":1}, {"resolved_regime":"EXTREME_BULL", "regime_confidence":1.0})
        self.assertEqual(len(results), 1)
        self.assertTrue(results[0]["portfolio_approved_review_only"])
        self.assertGreater(results[0]["proposed_allocation_usd"], 0)
        self.assertFalse(results[0]["paper_position_created"])
        self.assertFalse(results[0]["real_order_submitted"])

    def test_correlation_blocks_second_long(self):
        entry_gate = {"entry_gate_results":[approved_entry("BTCUSDT", "TREND_BULL_LONG", 100), approved_entry("BNBUSDT", "TREND_BULL_LONG", 99)], "entry_approved_review_only_count":2}
        results = evaluate_portfolio_candidates(entry_gate, {"resolved_regime":"EXTREME_BULL", "regime_confidence":1.0})
        self.assertEqual(len([x for x in results if x["portfolio_approved_review_only"]]), 1)
        blocked = [x for x in results if not x["portfolio_approved_review_only"]]
        self.assertIn("CORRELATED_LONG_BASKET_LIMIT_EXCEEDED", blocked[0]["portfolio_hard_block_codes"])

    def test_correlation_estimate_for_btc_bnb_long(self):
        self.assertGreaterEqual(estimate_pair_correlation(approved_entry("BTCUSDT"), approved_entry("BNBUSDT")), 0.8)

    def test_locks_closed(self):
        locks = governance_locks()
        for key in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "network_used"]:
            self.assertFalse(locks[key], key)

    def test_missing_sources_block(self):
        with mock.patch("data.institutional_portfolio_risk_manager_r60_5._read_json", return_value={}):
            payload = build_portfolio_risk()
        self.assertFalse(payload["r60_5_passed"])
        self.assertIn("SOURCE_R60_1_MARKET_SNAPSHOT_MISSING", payload["blocker_summary"])
        self.assertIn("SOURCE_R60_4_ENTRY_GATE_MISSING", payload["blocker_summary"])

    def test_run_writes_outputs_with_mocked_paths(self):
        tmp = Path(tempfile.mkdtemp())
        entry_gate = {"r60_4_passed": True, "entry_approved_review_only_count": 1, "entry_gate_results": [approved_entry()]}
        def fake_read(path):
            s = str(path)
            if "r60_1" in s: return {"r60_1_passed": True}
            if "r60_2" in s: return {"r60_2_passed": True, "resolved_regime": "EXTREME_BULL", "regime_confidence": 1.0}
            if "r60_3" in s: return {"r60_3_passed": True}
            if "r60_4" in s: return entry_gate
            return {}
        try:
            with mock.patch("data.institutional_portfolio_risk_manager_r60_5.PORTFOLIO_RISK_JSON_PATH", tmp / "r60_5_portfolio_risk_latest.json"), \
                 mock.patch("data.institutional_portfolio_risk_manager_r60_5.PORTFOLIO_RISK_CSV_PATH", tmp / "r60_5_portfolio_risk_latest.csv"), \
                 mock.patch("data.institutional_portfolio_risk_manager_r60_5.PORTFOLIO_RISK_HISTORY_CSV_PATH", tmp / "r60_5_portfolio_risk_history.csv"), \
                 mock.patch("data.institutional_portfolio_risk_manager_r60_5.SOURCE_OF_TRUTH_PATH", tmp / "r60_5_source_of_truth.json"), \
                 mock.patch("data.institutional_portfolio_risk_manager_r60_5._read_json", side_effect=fake_read):
                out = run_portfolio_risk_manager(overwrite=True, progress=False)
                self.assertTrue(out["r60_5_passed"])
                self.assertTrue((tmp / "r60_5_portfolio_risk_latest.json").exists())
                self.assertTrue((tmp / "r60_5_portfolio_risk_latest.csv").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
