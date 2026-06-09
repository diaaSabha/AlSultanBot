import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.information_bar_microstructure_repair_r50_3 import (
    run_edge_repair,
    VERSION,
    ALPHA_MODELS,
    FIXED_MICRO_HORIZON_EVENT_BARS,
    DIAGNOSTIC_BACKUP_HORIZON_EVENT_BARS,
)


def write_csv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    with path.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def read_csv(path: Path):
    with path.open('r', newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


class R503MicrostructureRepairTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.r50_2_dir = self.root / 'memory' / 'information_bar_edge_failure_attribution_r50_2'
        self.r50_1_dir = self.root / 'memory' / 'information_bar_edge_redesign_r50_1'
        self.event_dir = self.root / 'memory' / 'institutional_atr_geometry_on_extended_information_bars'
        self.tca_dir = self.root / 'memory' / 'institutional_event_time_information_bars_strict'
        self.r49_dir = self.root / 'memory' / 'institutional_tca_review'
        self.out = self.root / 'memory' / 'information_bar_microstructure_repair_r50_3'
        self.r50_2_report = self.r50_2_dir / 'r50_2_information_bar_edge_failure_attribution_report.json'
        self.r50_2_report.parent.mkdir(parents=True, exist_ok=True)
        self.r50_2_report.write_text(json.dumps({
            'r50_2_passed': True,
            'r50_2_decision': 'EDGE_FAILURE_ATTRIBUTION_READY_FOR_REDESIGN_ITERATION_REVIEW_NO_RUNTIME_CHANGE',
            'directional_alpha_failure_candidate_count': 5,
        }), encoding='utf-8')
        attribution = []
        pairs = [
            ('ADAUSDT', 'dollar_imbalance'),
            ('ADAUSDT', 'volume_imbalance'),
            ('ADAUSDT', 'tick_imbalance'),
            ('LINKUSDT', 'volume_imbalance'),
            ('LINKUSDT', 'dollar_imbalance'),
        ]
        for i, (sym, bt) in enumerate(pairs, start=1):
            attribution.append({
                'symbol': sym, 'bar_type': bt, 'candidate_rank': i,
                'candidate_name': 'SRC', 'primary_root_cause': 'DIRECTIONAL_ALPHA_INVERSION_OR_LAG',
                'trade_count': 10, 'pnl_gross_usd': -1,
            })
        write_csv(self.r50_2_dir / 'r50_2_candidate_failure_attribution.csv', attribution)
        write_csv(self.r50_2_dir / 'r50_2_directional_signal_diagnostics.csv', [
            {'symbol': r['symbol'], 'bar_type': r['bar_type'], 'candidate_rank': r['candidate_rank'], 'directional_diagnostic': 'OFI_DIRECTION_INVERSION_SUSPECTED'} for r in attribution
        ])
        write_csv(self.r50_2_dir / 'r50_2_regime_breakdown.csv', [
            {'symbol': r['symbol'], 'bar_type': r['bar_type'], 'candidate_rank': r['candidate_rank'], 'volatility_regime_bucket': 'MID_VOLATILITY_CONFIRMATION'} for r in attribution
        ])
        write_csv(self.r50_1_dir / 'r50_1_alpha_gate_decisions.csv', [
            {'symbol': 'ADAUSDT', 'bar_type': 'dollar_imbalance', 'alpha_gate_passed': True}
        ])
        event_rows = []
        for sym, bt in pairs:
            base = 1.0 if sym == 'ADAUSDT' else 10.0
            for i in range(80):
                # Oscillatory mid-vol rows with imbalance columns. Some high-vol shock rows are included and must be blocked.
                close = base + (0.002 * ((i % 10) - 5))
                high = close * (1.0015 if i % 17 != 0 else 1.03)
                low = close * (0.9985 if i % 17 != 0 else 0.97)
                signed = 100.0 if i % 6 in (0, 1, 2) else -100.0
                event_rows.append({
                    'symbol': sym,
                    'bar_type': bt,
                    'bar_id': i,
                    'start_time_ms': i * 1000,
                    'end_time_ms': i * 1000 + 999,
                    'duration_ms': 999,
                    'trade_count': 10 + i % 5,
                    'open': close,
                    'high': high,
                    'low': low,
                    'close': close,
                    'volume': 1000,
                    'dollar_value': 10000,
                    'vwap': close,
                    'buy_volume_proxy': 600,
                    'sell_volume_proxy': 400,
                    'signed_tick_imbalance': signed,
                    'signed_volume_imbalance': signed * 3,
                    'signed_dollar_imbalance': signed * 30,
                    'close_reason': 'threshold',
                    'target_threshold': 1,
                    'source_timeframe_used': 'event',
                    'event_clock_valid': True,
                    'shock_flag': 'true' if i % 17 == 0 else 'false',
                    'natr_adaptive_percent': 0.45 if i % 17 == 0 else 0.55,
                    'warmup_complete': True,
                })
        write_csv(self.event_dir / 'r48_9_r9_r1_atr_extended_information_bar_geometry_rows.csv', event_rows)
        write_csv(self.tca_dir / 'r48_9_r8_r1_adaptive_tca_review.csv', [
            {'symbol': 'ADAUSDT', 'ema_slippage_tca_bps': 1.0},
            {'symbol': 'LINKUSDT', 'ema_slippage_tca_bps': 1.2},
        ])
        write_csv(self.r49_dir / 'r49_tca_cost_model.csv', [
            {'symbol': 'ADAUSDT', 'expected_slippage_bps': 1.0},
            {'symbol': 'LINKUSDT', 'expected_slippage_bps': 1.2},
        ])

    def tearDown(self):
        self.tmp.cleanup()

    def run_step(self):
        import asyncio
        return asyncio.run(run_edge_repair(
            r50_2_report_path=self.r50_2_report,
            r50_2_attribution_path=self.r50_2_dir / 'r50_2_candidate_failure_attribution.csv',
            r50_2_directional_path=self.r50_2_dir / 'r50_2_directional_signal_diagnostics.csv',
            r50_2_regime_path=self.r50_2_dir / 'r50_2_regime_breakdown.csv',
            r50_1_alpha_decisions_path=self.r50_1_dir / 'r50_1_alpha_gate_decisions.csv',
            event_rows_path=self.event_dir / 'r48_9_r9_r1_atr_extended_information_bar_geometry_rows.csv',
            tca_review_path=self.tca_dir / 'r48_9_r8_r1_adaptive_tca_review.csv',
            r49_tca_path=self.r49_dir / 'r49_tca_cost_model.csv',
            output_dir=self.out,
            overwrite_output=True,
            progress=False,
        ))

    def test_run_creates_report(self):
        rep = self.run_step()
        self.assertEqual(rep['version'], VERSION)
        self.assertTrue((self.out / 'r50_3_microstructure_directional_repair_report.json').exists())

    def test_three_new_alpha_candidates(self):
        rep = self.run_step()
        self.assertEqual(rep['new_alpha_candidate_count'], 3)
        self.assertEqual(rep['new_alpha_candidates'], list(ALPHA_MODELS))

    def test_high_volatility_hard_gate(self):
        rep = self.run_step()
        self.assertTrue(rep['high_volatility_hard_gate_used'])
        trades = read_csv(self.out / 'r50_3_microstructure_replay_trades.csv')
        self.assertTrue(all(t.get('volatility_bucket') != 'HIGH_VOLATILITY_BLOCKED' for t in trades))

    def test_micro_horizon_contract(self):
        self.run_step()
        trades = read_csv(self.out / 'r50_3_microstructure_replay_trades.csv')
        self.assertTrue(all(int(float(t['micro_horizon_event_bars'])) == FIXED_MICRO_HORIZON_EVENT_BARS for t in trades))
        h = read_csv(self.out / 'r50_3_micro_horizon_diagnostic.csv')
        self.assertTrue(any(int(float(r['diagnostic_horizon_event_bars'])) == DIAGNOSTIC_BACKUP_HORIZON_EVENT_BARS for r in h))
        self.assertTrue(all(r['selected_for_runtime'] == 'False' for r in h))

    def test_cancel_if_touched_outputs(self):
        rep = self.run_step()
        self.assertTrue(rep['cancel_if_touched_guard_created'])
        self.assertTrue((self.out / 'r50_3_cancel_if_touched_guard_audit.csv').exists())

    def test_no_tuning_runtime_orders_paper(self):
        rep = self.run_step()
        self.assertFalse(rep['grid_search_allowed'])
        self.assertFalse(rep['threshold_tuning_allowed'])
        self.assertFalse(rep['runtime_publish_allowed'])
        self.assertTrue(rep['orders_not_created'])
        self.assertTrue(rep['paper_start_disabled'])

    def test_integrity_audit_passes(self):
        self.run_step()
        rows = read_csv(self.out / 'r50_3_integrity_audit.csv')
        self.assertTrue(rows)
        self.assertTrue(all(r['passed'] == 'True' for r in rows))

    def test_source_status_created(self):
        self.run_step()
        rows = read_csv(self.out / 'r50_3_source_status.csv')
        self.assertGreaterEqual(len(rows), 5)

    def test_console_summary_created(self):
        self.run_step()
        text = (self.out / 'r50_3_console_surgical_summary.txt').read_text(encoding='utf-8')
        self.assertIn('--- FINAL VERDICT ---', text)
        self.assertIn('high_volatility_hard_gate=True', text)


if __name__ == '__main__':
    unittest.main()
