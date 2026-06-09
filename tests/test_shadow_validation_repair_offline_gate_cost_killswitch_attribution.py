import csv, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from data.shadow_validation_repair_offline_gate_cost_killswitch_attribution import run_shadow_validation_repair_offline_gate_cost_killswitch_attribution
from tools.audit_step_r43_0_r1_shadow_repair import run_audit

class R43R1ShadowRepairTests(unittest.TestCase):
    def _src(self,tmp):
        r43=Path(tmp)/"r43"; r42=Path(tmp)/"r42"; r43.mkdir(); r42.mkdir()
        (r43/"paper_runtime_shadow_validation_controlled_micro_sizing_candidate_report.json").write_text(json.dumps({"r43_decision":"CONTROLLED_MICRO_SIZING_CANDIDATE_SHADOW_VALIDATION_HELD_FOR_REPAIR_NO_ACTIVATION","r43_passed":False,"kill_switch_trigger_count":9,"candidate_shadow_ev_per_trade_usd":-0.00282829}),encoding="utf-8")
        (r42/"controlled_micro_sizing_policy_review_candidate_freeze_report.json").write_text(json.dumps({"r42_passed":True}),encoding="utf-8")
        with (r42/"r42_micro_sizing_policy_candidate.csv").open("w",encoding="utf-8",newline="") as h:
            w=csv.DictWriter(h,fieldnames=["symbol","approved_position_cap_usd","policy_row_passed"]); w.writeheader()
            for s in ["BTCUSDT","ETHUSDT","SOLUSDT","BNBUSDT"]:
                w.writerow({"symbol":s,"approved_position_cap_usd":"8.0","policy_row_passed":"True"})
        return r43,r42
    def _klines(self,symbol,interval="1m",limit=240):
        out=[]; price=100.0
        for i in range(limit):
            price*=1.0005 if i%2 else 0.9999
            out.append([i,str(price),str(price),str(price),str(price),"1000",0,0,0,0,0,0])
        return out
    def test_offline_mode_blocks_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            r43,r42=self._src(tmp)
            with patch("data.shadow_validation_repair_offline_gate_cost_killswitch_attribution._fetch_klines", side_effect=AssertionError("network called")):
                rep=run_shadow_validation_repair_offline_gate_cost_killswitch_attribution(r43,r42,Path(tmp)/"out",False,True)
            self.assertFalse(rep["network_used"]); self.assertFalse(rep["network_attempted"]); self.assertTrue(rep["offline_gate_passed"])
    def test_ready_with_public_network_and_valid_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            r43,r42=self._src(tmp)
            with patch("data.shadow_validation_repair_offline_gate_cost_killswitch_attribution._fetch_klines", side_effect=self._klines):
                rep=run_shadow_validation_repair_offline_gate_cost_killswitch_attribution(r43,r42,Path(tmp)/"out",True,True)
            self.assertTrue(rep["network_used"]); self.assertTrue(rep["r43_r1_passed"]); self.assertTrue(rep["next_repaired_micro_shadow_rerun_allowed"])
    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r43,r42=self._src(tmp)
            with patch("data.shadow_validation_repair_offline_gate_cost_killswitch_attribution._fetch_klines", side_effect=self._klines):
                rep=run_shadow_validation_repair_offline_gate_cost_killswitch_attribution(r43,r42,Path(tmp)/"out",True,True)
            self.assertFalse(rep["real_credentials_loaded"]); self.assertFalse(rep["api_key_input_allowed"]); self.assertFalse(rep["private_endpoint_used"]); self.assertFalse(rep["signed_request_used"]); self.assertFalse(rep["order_endpoint_used"]); self.assertFalse(rep["real_order_submitted"]); self.assertFalse(rep["live_trading_enabled"])
    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"],"PASS")
if __name__=="__main__": unittest.main()
