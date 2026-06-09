import json, tempfile, unittest
from pathlib import Path
from data.live_public_repair_candidate_rerun_window_stability_validation import run_live_public_repair_candidate_rerun_window_stability_validation
from tools.audit_step_r32_0_r2_repair_candidate_rerun import run_audit
class LivePublicRepairCandidateRerunWindowStabilityValidationTests(unittest.TestCase):
    def _source(self,root):
        src=Path(root)/'r32r1'; src.mkdir()
        (src/'long_observation_stability_attribution_window_failure_repair_review_report.json').write_text(json.dumps({'repair_review_decision':'WINDOW_FAILURE_ATTRIBUTION_REPAIR_CANDIDATE_READY_FOR_LIVE_PUBLIC_RERUN_NO_ACTIVATION','repair_review_passed':True,'failed_window_count':1,'window_pass_share_percent':90.0,'network_used':True,'public_data_source':'BINANCE_PUBLIC_KLINES'}),encoding='utf-8')
        return src
    def test_offline_mode_holds_without_live_public_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            report=run_live_public_repair_candidate_rerun_window_stability_validation(r32_r1_input_dir=self._source(tmp),output_dir=Path(tmp)/'out',allow_public_network=False,overwrite=True)
            self.assertFalse(report['network_used']); self.assertFalse(report['repair_candidate_rerun_passed']); self.assertIn('LIVE_PUBLIC_DATA_NOT_CONFIRMED',report['blocker_summary'])
    def test_holds_when_r32_r1_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report=run_live_public_repair_candidate_rerun_window_stability_validation(r32_r1_input_dir=Path(tmp)/'missing',output_dir=Path(tmp)/'out',allow_public_network=False,overwrite=True)
            self.assertFalse(report['repair_candidate_rerun_passed']); self.assertIn('SOURCE_R32_R1_REPORT_MISSING',report['blocker_summary'])
    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            report=run_live_public_repair_candidate_rerun_window_stability_validation(r32_r1_input_dir=self._source(tmp),output_dir=Path(tmp)/'out',allow_public_network=False,overwrite=True)
            self.assertFalse(report['real_credentials_loaded']); self.assertFalse(report['api_key_input_allowed']); self.assertFalse(report['api_key_loaded']); self.assertFalse(report['private_endpoint_used']); self.assertFalse(report['signed_request_used']); self.assertFalse(report['read_only_account_endpoint_executed']); self.assertFalse(report['order_endpoint_used']); self.assertFalse(report['real_order_request_created']); self.assertFalse(report['real_order_submitted']); self.assertFalse(report['live_trading_enabled']); self.assertFalse(report['repair_candidate_activation_allowed']); self.assertFalse(report['default_policy_change_applied'])
    def test_audit_passes(self): self.assertEqual(run_audit()['overall_status'],'PASS')
if __name__=='__main__': unittest.main()
