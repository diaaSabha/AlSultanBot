
import shutil, tempfile, unittest
from pathlib import Path
from unittest import mock
from data.one_hour_observation_attribution_exit_policy_review_r60_12 import build_review, compute_exit_review_events, decide_exit_policy, governance_locks, run_review, summarize_cycle_conditions

def sample_rows():
    return [{'cycle_index':1,'unrealized_pnl_usd':0.0,'taker_buy_ratio_5m_time_window':0.55,'depth50_imbalance':0.8,'depth20_imbalance':0.8,'true_natr15_percent':0.51},{'cycle_index':2,'unrealized_pnl_usd':0.07938079,'taker_buy_ratio_5m_time_window':0.62,'depth50_imbalance':0.3,'depth20_imbalance':0.4,'true_natr15_percent':0.45,'public_price':64027.33},{'cycle_index':3,'unrealized_pnl_usd':-0.09931232,'taker_buy_ratio_5m_time_window':0.268,'depth50_imbalance':-0.94573102,'depth20_imbalance':-0.9811811,'true_natr15_percent':0.46211171,'public_price':63639.22}]
class ObservationAttributionExitPolicyR6012Tests(unittest.TestCase):
    def test_exit_events_detect_roundtrip_and_weakness(self):
        types={e['event_type'] for e in compute_exit_review_events(sample_rows(),0.3264)}
        self.assertIn('PROFIT_LOCK_REVIEW_TRIGGER',types); self.assertIn('HWM_GIVEBACK_REVIEW_TRIGGER',types); self.assertIn('TAKER_WEAKNESS_REVIEW_TRIGGER',types); self.assertIn('DEPTH50_BEARISH_REVIEW_TRIGGER',types); self.assertIn('ROUND_TRIP_TO_NEGATIVE_REVIEW_TRIGGER',types)
    def test_policy_requires_patch_before_24h(self):
        rows=sample_rows(); summary=summarize_cycle_conditions(rows); policy=decide_exit_policy({'final_unrealized_pnl_usd':-0.09931232,'max_unrealized_pnl_usd':0.07938079,'drawdown_from_hwm_usd':-0.17869311,'risk_heat_usd':0.3264},rows,compute_exit_review_events(rows,0.3264),summary)
        self.assertTrue(policy['exit_policy_review_passed']); self.assertFalse(policy['ready_for_24h_observation']); self.assertIn('ADD_PROFIT_LOCK_REVIEW_GATE',policy['recommended_exit_policy_changes'])
    def test_locks_closed(self):
        locks=governance_locks()
        for key in ['private_endpoint_used','signed_request_used','order_endpoint_used','real_order_submitted','live_trading','paper_position_created','paper_order_request_created','runtime_logic_changed','exit_policy_changed']:
            self.assertFalse(locks[key],key)
    def test_missing_source_blocks(self):
        with mock.patch('data.one_hour_observation_attribution_exit_policy_review_r60_12._read_json',return_value={}): out=build_review()
        self.assertFalse(out['r60_12_passed']); self.assertIn('SOURCE_R60_11_OBSERVATION_MISSING',out['blocker_summary'])
    def test_run_writes_outputs(self):
        tmp=Path(tempfile.mkdtemp()); obs={'r60_11_passed':True,'symbol':'BTCUSDT','edge_type':'TREND_BULL_LONG','direction':'LONG','allocation_usd':29.4,'risk_heat_usd':0.3264,'successful_observation_cycle_count':60,'entry_reference_price':63854.92,'final_public_price':63639.22,'final_unrealized_pnl_usd':-0.09931232,'final_unrealized_return_percent':-0.33779699,'max_unrealized_pnl_usd':0.07938079,'min_unrealized_pnl_usd':-0.09931232,'drawdown_from_hwm_usd':-0.17869311,'paper_order_request_created':False,'real_order_submitted':False,'cycle_rows':sample_rows()}
        def fake_read(path):
            s=str(path)
            if 'r60_11_1h_public_paper_observation_latest' in s: return obs
            if 'r60_11_latest_runtime_status' in s: return {'r60_11_passed':True}
            if 'r60_11_persistent' in s: return {'persistent_state_enabled':True}
            if 'latest_runtime_status' in s: return {'r60_11_passed':True}
            return {}
        try:
            with mock.patch('data.one_hour_observation_attribution_exit_policy_review_r60_12.R60_12_REVIEW_JSON_PATH',tmp/'review.json'), mock.patch('data.one_hour_observation_attribution_exit_policy_review_r60_12.R60_12_EVENTS_CSV_PATH',tmp/'events.csv'), mock.patch('data.one_hour_observation_attribution_exit_policy_review_r60_12.R60_12_SUMMARY_CSV_PATH',tmp/'summary.csv'), mock.patch('data.one_hour_observation_attribution_exit_policy_review_r60_12.R60_12_HISTORY_CSV_PATH',tmp/'hist.csv'), mock.patch('data.one_hour_observation_attribution_exit_policy_review_r60_12.DASHBOARD_STATUS_PATH',tmp/'dash.json'), mock.patch('data.one_hour_observation_attribution_exit_policy_review_r60_12.SOURCE_OF_TRUTH_PATH',tmp/'sot.json'), mock.patch('data.one_hour_observation_attribution_exit_policy_review_r60_12._read_json',side_effect=fake_read):
                out=run_review(overwrite=True,progress=False); self.assertTrue(out['r60_12_passed']); self.assertFalse(out['ready_for_24h_observation']); self.assertTrue((tmp/'review.json').exists()); self.assertTrue((tmp/'events.csv').exists())
        finally: shutil.rmtree(tmp,ignore_errors=True)
if __name__=='__main__': unittest.main()
