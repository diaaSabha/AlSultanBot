import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.information_bar_mid_vol_micro_maker_failure_attribution_r50_5 import run_r50_5, VERSION


def write_csv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)


class R50_5FailureAttributionTests(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.root = Path(self.td.name)
        self.src = self.root / 'memory' / 'information_bar_mid_vol_micro_maker_evidence_r50_4'
        self.src.mkdir(parents=True)
        (self.src / 'r50_4_mid_vol_micro_maker_evidence_report.json').write_text(json.dumps({
            'r50_4_passed': False,
            'r50_4_decision': 'MID_VOL_MICRO_MAKER_EVIDENCE_EXPANSION_HELD_EDGE_NOT_PROVEN_NO_RUNTIME_CHANGE'
        }), encoding='utf-8')
        write_csv(self.src / 'r50_4_evidence_survival_summary.csv', [{
            'candidate_name':'MID_VOLATILITY_MICRO_MAKER_REVERSION','evidence_mode':'SAME_LOGIC_EVIDENCE_EXPANSION_NO_TUNING',
            'expanded_pair_count':'3','trade_count':'13','gross_win_rate_percent':'46.153846','post_cost_net_win_rate_percent':'46.153846',
            'pnl_gross_usd':'4.598694','friction_total_usd':'3.144459','pnl_net_usd':'1.454235','cost_drag_percent':'16.239111',
            'max_drawdown_usd':'6.345909','win_count':'6','loss_count':'7','high_volatility_trade_count':'0','mid_volatility_trade_count':'13',
            'alpha_gate_decisions_recorded':'20065','cancel_if_touched_count':'17853','micro_horizon_event_bars':'3','diagnostic_backup_horizon_event_bars':'6',
            'same_logic_as_r50_3_mid_vol_candidate':'True','high_volatility_hard_gate_used':'True','maker_only_simulation':'True',
            'status':'FAILED_EVIDENCE_EXPANSION_INCOMPLETE','passed_eligible':'False','blocker_summary':'[TRADE_COUNT_BELOW_MINIMUM]'
        }])
        write_csv(self.src / 'r50_4_pair_evidence_breakdown.csv', [
            {'symbol':'ADAUSDT','bar_type':'tick_imbalance','event_rows_seen':'775','alpha_gate_decisions_recorded':'764','mid_volatility_decisions':'760','trade_count':'6','pnl_gross_usd':'10.713936','pnl_net_usd':'9.268604','friction_total_usd':'1.445332','gross_win_rate_percent':'83.333333','post_cost_net_win_rate_percent':'83.333333','cost_drag_percent':'11.497484','cancel_if_touched_count':'220','included_for_evidence':'True'},
            {'symbol':'ADAUSDT','bar_type':'dollar_imbalance','event_rows_seen':'788','alpha_gate_decisions_recorded':'777','mid_volatility_decisions':'771','trade_count':'2','pnl_gross_usd':'-2.251485','pnl_net_usd':'-2.733109','friction_total_usd':'0.481624','gross_win_rate_percent':'0.0','post_cost_net_win_rate_percent':'0.0','cost_drag_percent':'21.391379','cancel_if_touched_count':'343','included_for_evidence':'True'},
            {'symbol':'BTCUSDT','bar_type':'tick_imbalance','event_rows_seen':'796','alpha_gate_decisions_recorded':'785','mid_volatility_decisions':'0','trade_count':'0','pnl_gross_usd':'0','pnl_net_usd':'0','friction_total_usd':'0','gross_win_rate_percent':'0','post_cost_net_win_rate_percent':'0','cost_drag_percent':'0','cancel_if_touched_count':'785','included_for_evidence':'True'},
        ])
        write_csv(self.src / 'r50_4_evidence_replay_trades.csv', [
            {'candidate_name':'MID_VOLATILITY_MICRO_MAKER_REVERSION','symbol':'ADAUSDT','bar_type':'tick_imbalance','pnl_net_usd':'1.0','volatility_bucket':'MID_VOLATILITY_ALLOWED'},
            {'candidate_name':'MID_VOLATILITY_MICRO_MAKER_REVERSION','symbol':'ADAUSDT','bar_type':'tick_imbalance','pnl_net_usd':'-0.5','volatility_bucket':'MID_VOLATILITY_ALLOWED'},
        ])
        write_csv(self.src / 'r50_4_evidence_alpha_decisions.csv', [
            {'candidate_name':'MID_VOLATILITY_MICRO_MAKER_REVERSION','symbol':'ADAUSDT','bar_type':'tick_imbalance','alpha_gate_passed':'False','block_reason':'MICROSTRUCTURE_ALPHA_SCORE_TOO_LOW;CANCEL_IF_TOUCHED_GUARD_BLOCKED_FILL','cancel_reason':'MAKER_FILL_PROBABILITY_COLLAPSE_CANCEL_GUARD'},
            {'candidate_name':'MID_VOLATILITY_MICRO_MAKER_REVERSION','symbol':'ADAUSDT','bar_type':'tick_imbalance','alpha_gate_passed':'True','block_reason':'','cancel_reason':''},
        ])
        write_csv(self.src / 'r50_4_tca_coverage_audit.csv', [
            {'symbol':'ADAUSDT','ema_slippage_tca_bps':'1.62','source_derived':'True','eligible_for_evidence':'True','bar_type_family':'','exclusion_reason':'','row_count':''},
            {'symbol':'BNBUSDT','ema_slippage_tca_bps':'','source_derived':'','eligible_for_evidence':'','bar_type_family':'dollar','exclusion_reason':'NO_SOURCE_DERIVED_TCA_SLIPPAGE_FOR_SYMBOL','row_count':''},
        ])
        write_csv(self.src / 'r50_4_source_status.csv', [{'source_name':'x','path':'x','present':'True','schema_passed':'True','row_count':'1','failure_summary':'','columns':'x'}])
        write_csv(self.src / 'r50_4_integrity_audit.csv', [{'check_name':'x','passed':'True','failure_summary':''}])

    def tearDown(self):
        self.td.cleanup()

    def test_run_creates_diagnostic_outputs(self):
        out = self.root / 'memory' / 'r50_5_out'
        rep = run_r50_5(self.src, out, overwrite_output=True, progress=False)
        self.assertEqual(rep['version'], VERSION)
        self.assertTrue(rep['r50_5_passed'])
        self.assertFalse(rep['edge_approved'])
        self.assertFalse(rep['paper_allowed'])
        self.assertTrue((out / 'r50_5_positive_subcell_review.csv').exists())
        self.assertTrue((out / 'r50_5_gate_pressure_breakdown.csv').exists())
        self.assertTrue((out / 'r50_5_tca_coverage_gap_review.csv').exists())

    def test_positive_subcell_is_underpowered_not_runtime_selected(self):
        out = self.root / 'memory' / 'r50_5_out'
        run_r50_5(self.src, out, overwrite_output=True, progress=False)
        with (out / 'r50_5_positive_subcell_review.csv').open(newline='', encoding='utf-8') as f:
            rows = list(csv.DictReader(f))
        ada_tick = [r for r in rows if r['symbol']=='ADAUSDT' and r['bar_type']=='tick_imbalance'][0]
        self.assertEqual(ada_tick['subcell_status'], 'POSITIVE_SUBCELL_SAMPLE_TOO_SMALL')
        self.assertEqual(ada_tick['selected_for_runtime'], 'False')

    def test_root_cause_mentions_sample_scarcity(self):
        out = self.root / 'memory' / 'r50_5_out'
        rep = run_r50_5(self.src, out, overwrite_output=True, progress=False)
        self.assertIn(rep['primary_root_cause'], {'SAMPLE_SCARCITY_PLUS_WIN_RATE_DECAY','UNDERPOWERED_POSITIVE_NET_EDGE_WITH_WIN_RATE_DECAY'})
        text = (out / 'r50_5_console_failure_attribution_summary.txt').read_text()
        self.assertIn('r50_5_status=', text)
        self.assertIn('POSITIVE_SUBCELL_SAMPLE_TOO_SMALL', text)

    def test_no_runtime_or_tuning_flags(self):
        out = self.root / 'memory' / 'r50_5_out'
        rep = run_r50_5(self.src, out, overwrite_output=True, progress=False)
        self.assertFalse(rep['threshold_tuning_allowed'])
        self.assertFalse(rep['parameter_tuning_used'])
        self.assertFalse(rep['runtime_publish_allowed'])
        self.assertTrue(rep['orders_not_created'])
        self.assertTrue(rep['paper_start_disabled'])

    def test_source_failure_blocks_diagnostic(self):
        broken = self.root / 'broken'
        broken.mkdir()
        out = self.root / 'out_broken'
        rep = run_r50_5(broken, out, overwrite_output=True, progress=False)
        self.assertFalse(rep['r50_5_passed'])
        self.assertGreater(rep['source_blocker_count'], 0)


if __name__ == '__main__':
    unittest.main()
