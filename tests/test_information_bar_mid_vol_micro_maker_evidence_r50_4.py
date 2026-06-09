import csv
import json
import math
import tempfile
import unittest
from pathlib import Path

from research.information_bar_mid_vol_micro_maker_evidence_r50_4 import (
    VERSION,
    CANDIDATE_NAME,
    FIXED_MICRO_HORIZON_EVENT_BARS,
    COST_DRAG_GATE_PERCENT,
    MIN_TRADE_COUNT_FOR_PASS,
    run_evidence_expansion,
    volatility_bucket,
    make_evidence_decision,
)


def write_csv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='', encoding='utf-8') as f:
        if not rows:
            return
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)


class R50_4EvidenceExpansionTests(unittest.TestCase):
    def test_version_and_frozen_gates(self):
        self.assertEqual(VERSION, '0.45.7.50-r50.4')
        self.assertEqual(CANDIDATE_NAME, 'MID_VOLATILITY_MICRO_MAKER_REVERSION')
        self.assertEqual(FIXED_MICRO_HORIZON_EVENT_BARS, 3)
        self.assertEqual(COST_DRAG_GATE_PERCENT, 20.0)
        self.assertEqual(MIN_TRADE_COUNT_FOR_PASS, 30)

    def test_mid_volatility_bucket(self):
        self.assertEqual(volatility_bucket({'natr_adaptive_percent': '0.50', 'shock_flag': 'False'}), 'MID_VOLATILITY_ALLOWED')
        self.assertEqual(volatility_bucket({'natr_adaptive_percent': '2.00', 'shock_flag': 'False'}), 'HIGH_VOLATILITY_BLOCKED')
        self.assertEqual(volatility_bucket({'natr_adaptive_percent': '0.01', 'shock_flag': 'False'}), 'LOW_OR_UNCONFIRMED_VOLATILITY_BLOCKED')

    def test_missing_sources_blocks_without_orders(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            out = root / 'out'
            rep = run_evidence_expansion(output_dir=out, r50_3_report_path=root/'missing.json', r50_3_summary_path=root/'missing.csv', event_rows_path=root/'events.csv', strict_tca_path=root/'tca.csv', r49_tca_path=root/'r49.csv', overwrite_output=True)
            self.assertFalse(rep['r50_4_passed'])
            self.assertIn('INTEGRITY', rep['r50_4_decision'])
            self.assertFalse(rep['real_order_created'])
            self.assertFalse(rep['paper_trading_started'])
            self.assertTrue((out/'r50_4_integrity_audit.csv').exists())

    def test_decision_no_tuning_mid_vol_logic(self):
        rows = []
        base = 100.0
        for i in range(20):
            price = base + math.sin(i / 2.0) * 1.0
            row = {
                'symbol': 'ADAUSDT', 'bar_type': 'dollar_imbalance', 'bar_id': str(i), 'end_time_ms': str(1000+i),
                'open': str(price), 'high': str(price * 1.002), 'low': str(price * 0.998), 'close': str(price),
                'volume': '1000', 'dollar_value': '100000', 'trade_count': '100',
                'signed_dollar_imbalance': str((1 if price >= base else -1) * 50000),
                'signed_volume_imbalance': '0', 'signed_tick_imbalance': '0',
                'natr_adaptive_percent': '0.50', 'warmup_complete': 'True', 'geometry_contract_failure': 'False', 'shock_flag': 'False'
            }
            rows.append(row)
        dec = make_evidence_decision('ADAUSDT', 'dollar_imbalance', 1, rows, 12, 1.0)
        self.assertEqual(dec.volatility_bucket, 'MID_VOLATILITY_ALLOWED')
        self.assertEqual(dec.direction, -1 if dec.price_extension_bps > 0 else 1 if dec.price_extension_bps < 0 else 0)
        self.assertTrue(dec.expected_cost_drag_percent >= 0)

    def test_fixture_run_creates_outputs(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            mem = root / 'memory'
            r503 = mem / 'information_bar_microstructure_repair_r50_3'
            r503.mkdir(parents=True)
            (r503/'r50_3_microstructure_directional_repair_report.json').write_text(json.dumps({'r50_3_passed': False, 'r50_3_decision': 'MICROSTRUCTURE_REPAIR_HELD_EDGE_NOT_PROVEN_NO_RUNTIME_CHANGE'}), encoding='utf-8')
            write_csv(r503/'r50_3_candidate_microstructure_survival_summary.csv', [{'candidate_name': CANDIDATE_NAME, 'trade_count': '12', 'pnl_net_usd': '1.5'}])
            rows = []
            for sym in ['ADAUSDT', 'LINKUSDT']:
                for bt in ['dollar_imbalance', 'volume_imbalance']:
                    for i in range(80):
                        price = 100.0 + math.sin(i / 3.0) * 1.5
                        fam = 'dollar' if 'dollar' in bt else 'volume'
                        imbcol = 'signed_dollar_imbalance' if fam == 'dollar' else 'signed_volume_imbalance'
                        row = {
                            'symbol': sym, 'bar_type': bt, 'bar_id': str(i), 'end_time_ms': str(100000+i),
                            'open': str(price), 'high': str(price * 1.002), 'low': str(price * 0.998), 'close': str(price),
                            'volume': '1000', 'dollar_value': '100000', 'trade_count': '100',
                            'signed_dollar_imbalance': '0', 'signed_volume_imbalance': '0', 'signed_tick_imbalance': '0',
                            imbcol: str((1 if price >= 100.0 else -1) * (50000 if fam == 'dollar' else 500)),
                            'natr_adaptive_percent': '0.50', 'warmup_complete': 'True', 'geometry_contract_failure': 'False', 'shock_flag': 'False'
                        }
                        rows.append(row)
            event_path = mem/'institutional_atr_geometry_on_extended_information_bars'/'r48_9_r9_r1_atr_extended_information_bar_geometry_rows.csv'
            write_csv(event_path, rows)
            write_csv(mem/'institutional_event_time_information_bars_strict'/'r48_9_r8_r1_adaptive_tca_review.csv', [{'symbol': 'ADAUSDT', 'expected_cost_ema_bps': '1.2'}, {'symbol': 'LINKUSDT', 'expected_cost_ema_bps': '1.4'}])
            out = mem/'information_bar_mid_vol_micro_maker_evidence_r50_4'
            rep = run_evidence_expansion(output_dir=out, r50_3_report_path=r503/'r50_3_microstructure_directional_repair_report.json', r50_3_summary_path=r503/'r50_3_candidate_microstructure_survival_summary.csv', event_rows_path=event_path, strict_tca_path=mem/'institutional_event_time_information_bars_strict'/'r48_9_r8_r1_adaptive_tca_review.csv', r49_tca_path=mem/'institutional_tca_review'/'missing.csv', overwrite_output=True)
            self.assertTrue((out/'r50_4_mid_vol_micro_maker_evidence_report.json').exists())
            self.assertTrue((out/'r50_4_evidence_survival_summary.csv').exists())
            self.assertTrue(rep['source_ready'])
            self.assertFalse(rep['order_endpoint_used'])
            self.assertFalse(rep['runtime_publish_allowed'])


if __name__ == '__main__':
    unittest.main()
