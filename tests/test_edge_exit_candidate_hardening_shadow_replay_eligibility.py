import csv, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from data.edge_exit_candidate_hardening_shadow_replay_eligibility import run_edge_exit_candidate_hardening_shadow_replay_eligibility
from tools.audit_step_r46_0_edge_exit_shadow_replay_eligibility import run_audit

class R46_0EdgeExitShadowReplayEligibilityTests(unittest.TestCase):
    def _src(self,tmp):
        src=Path(tmp)/"r45"; src.mkdir()
        (src/"edge_exit_kelly_half_kelly_candidate_review_report.json").write_text(json.dumps({"r45_0_passed":True,"half_kelly_candidate_allowed_count":0,"next_edge_exit_remediation_required":True}),encoding="utf-8")
        with (src/"r45_0_entry_edge_remediation_candidates.csv").open("w",encoding="utf-8",newline="") as h:
            w=csv.DictWriter(h,fieldnames=["symbol","candidate_win_rate"]); w.writeheader(); w.writerow({"symbol":"BTCUSDT","candidate_win_rate":"0.548"})
        with (src/"r45_0_exit_r_multiple_improvement_candidates.csv").open("w",encoding="utf-8",newline="") as h:
            w=csv.DictWriter(h,fieldnames=["symbol","candidate_avg_win_r","candidate_avg_loss_r"]); w.writeheader(); w.writerow({"symbol":"BTCUSDT","candidate_avg_win_r":"1.07","candidate_avg_loss_r":"0.96"})
        return src
    def _klines(self,symbol,interval="1m",limit=720):
        rows=[]
        for i in range(limit):
            if i < limit-3: price=100.0+((i%40)-20)*0.02
            elif i==limit-3: price=99.60
            elif i==limit-2: price=99.55
            else: price=99.72
            rows.append([i,str(price),str(price*1.002),str(price*0.998),str(price),str(2000 if i==limit-1 else 1600),0,0,0,0,0,0])
        return rows
    def test_hardening_builds_shadow_eligibility_and_blocks_runtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            src=self._src(tmp)
            with patch("data.edge_exit_candidate_hardening_shadow_replay_eligibility._fetch_klines",side_effect=self._klines):
                rep=run_edge_exit_candidate_hardening_shadow_replay_eligibility(src,Path(tmp)/"out",True,True)
            self.assertTrue(rep["r46_0_passed"]); self.assertEqual(rep["critical_gate_fail_count"],0)
            self.assertFalse(rep["risk_increase_allowed_now"]); self.assertFalse(rep["half_kelly_runtime_activation_allowed_now"])
            self.assertFalse(rep["next_real_order_allowed"]); self.assertFalse(rep["next_live_trading_allowed"])
    def test_ready_with_public_network_and_r45_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            src=self._src(tmp)
            with patch("data.edge_exit_candidate_hardening_shadow_replay_eligibility._fetch_klines",side_effect=self._klines):
                rep=run_edge_exit_candidate_hardening_shadow_replay_eligibility(src,Path(tmp)/"out",True,True)
            self.assertTrue(rep["network_used"]); self.assertEqual(rep["review_gate_fail_count"],0); self.assertTrue(rep["public_live_data_evidence_only"])
    def test_offline_mode_blocks_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            src=self._src(tmp)
            with patch("data.edge_exit_candidate_hardening_shadow_replay_eligibility._fetch_klines",side_effect=AssertionError("network called")):
                rep=run_edge_exit_candidate_hardening_shadow_replay_eligibility(src,Path(tmp)/"out",False,True)
            self.assertFalse(rep["network_used"])
    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            src=self._src(tmp)
            with patch("data.edge_exit_candidate_hardening_shadow_replay_eligibility._fetch_klines",side_effect=self._klines):
                rep=run_edge_exit_candidate_hardening_shadow_replay_eligibility(src,Path(tmp)/"out",True,True)
            self.assertFalse(rep["real_credentials_loaded"]); self.assertFalse(rep["api_key_input_allowed"]); self.assertFalse(rep["private_endpoint_used"])
            self.assertFalse(rep["signed_request_used"]); self.assertFalse(rep["order_endpoint_used"]); self.assertFalse(rep["real_order_submitted"]); self.assertFalse(rep["live_trading_enabled"])
    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"],"PASS")
if __name__=="__main__": unittest.main()
