import csv, json, tempfile, unittest
from pathlib import Path
from data.controlled_micro_sizing_policy_review_candidate_freeze import run_controlled_micro_sizing_policy_review_candidate_freeze
from tools.audit_step_r42_0_controlled_micro_sizing_policy import run_audit

class R42ControlledMicroSizingPolicyTests(unittest.TestCase):
    def _sources(self, root):
        r41r2=Path(root)/"r41r2"; r37=Path(root)/"r37"; r41r2.mkdir(); r37.mkdir()
        (r41r2/"extended_liquidity_observation_tier_stability_calibration_report.json").write_text(json.dumps({"r41_r2_decision":"EXTENDED_LIQUIDITY_OBSERVATION_READY_FOR_CONTROLLED_MICRO_SIZING_POLICY_REVIEW_NO_RUNTIME_ACTIVATION","r41_r2_passed":True,"policy_candidate_symbol_count":5,"micro_stable_symbol_count":5,"mini_stable_symbol_count":2}),encoding="utf-8")
        with (r41r2/"r41_r2_controlled_micro_sizing_candidates.csv").open("w",encoding="utf-8",newline="") as h:
            w=csv.DictWriter(h,fieldnames=["symbol","stable_default_tier","recommended_micro_position_usd","recommended_mini_position_usd","recommended_normal_position_usd","recommended_risk_fraction_percent","allowed_policy_scope","policy_candidate_passed","reason"])
            w.writeheader()
            for s in ["BTCUSDT","ETHUSDT","SOLUSDT","BNBUSDT","XRPUSDT"]:
                w.writerow({"symbol":s,"stable_default_tier":"MICRO","recommended_micro_position_usd":"18.5","recommended_mini_position_usd":"0","recommended_normal_position_usd":"0","recommended_risk_fraction_percent":"0.04","allowed_policy_scope":"MICRO_ONLY","policy_candidate_passed":"True","reason":"MICRO_STABLE_ACROSS_INTERVALS"})
        (r37/"controlled_paper_runtime_7_14_day_observation_mega_pack_report.json").write_text(json.dumps({"expected_value_per_trade_usd":0.06073836}),encoding="utf-8")
        return r41r2,r37
    def test_ready_with_valid_r41_r2_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            r41r2,r37=self._sources(tmp)
            rep=run_controlled_micro_sizing_policy_review_candidate_freeze(r41r2,r37,Path(tmp)/"out",True)
            self.assertTrue(rep["r42_passed"]); self.assertEqual(rep["candidate_policy_id"],"R42-MICRO-SIZING-CANDIDATE-0001"); self.assertGreaterEqual(rep["eligible_symbol_count"],3); self.assertTrue(rep["next_paper_runtime_shadow_validation_allowed"])
    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            rep=run_controlled_micro_sizing_policy_review_candidate_freeze(Path(tmp)/"missing",Path(tmp)/"missing37",Path(tmp)/"out",True)
            self.assertFalse(rep["r42_passed"]); self.assertIn("CRITICAL_R42_0_POLICY_FREEZE_FAILURES_PRESENT",rep["blocker_summary"])
    def test_policy_is_frozen_not_activated(self):
        with tempfile.TemporaryDirectory() as tmp:
            r41r2,r37=self._sources(tmp)
            rep=run_controlled_micro_sizing_policy_review_candidate_freeze(r41r2,r37,Path(tmp)/"out",True)
            self.assertTrue(rep["candidate_policy_frozen_for_review"]); self.assertFalse(rep["candidate_policy_runtime_activated"]); self.assertFalse(rep["candidate_policy_runtime_published"]); self.assertFalse(rep["capital_runtime_change_allowed"])
    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r41r2,r37=self._sources(tmp)
            rep=run_controlled_micro_sizing_policy_review_candidate_freeze(r41r2,r37,Path(tmp)/"out",True)
            self.assertFalse(rep["real_credentials_loaded"]); self.assertFalse(rep["api_key_input_allowed"]); self.assertFalse(rep["api_key_loaded"]); self.assertFalse(rep["private_endpoint_used"]); self.assertFalse(rep["signed_request_used"]); self.assertFalse(rep["order_endpoint_used"]); self.assertFalse(rep["real_order_request_created"]); self.assertFalse(rep["real_order_submitted"]); self.assertFalse(rep["live_trading_enabled"])
    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"],"PASS")
if __name__=="__main__": unittest.main()
