import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.learned_alpha_weight_matrix_builder_r49_r2 import run_builder, _softmax_pruned_weights


def write_csv(path: Path, rows, fieldnames):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow(r)


class LearnedAlphaWeightMatrixBuilderTests(unittest.TestCase):
    def make_fixture(self, root: Path, n=80):
        geom = root / 'geometry.csv'
        cand = root / 'candidates.csv'
        l2 = root / 'l2.csv'
        geom_fields = [
            'symbol','bar_type','bar_id','start_time_ms','end_time_ms','duration_ms','trade_count','open','high','low','close','volume','dollar_value','buy_volume_proxy','sell_volume_proxy','signed_tick_imbalance','signed_volume_imbalance','signed_dollar_imbalance','natr_adaptive_percent','warmup_complete','event_clock_valid'
        ]
        rows = []
        price = 1.0
        for i in range(n):
            price += 0.001 if i % 3 != 0 else -0.0005
            rows.append({
                'symbol': 'ADAUSDT', 'bar_type': 'dollar_imbalance', 'bar_id': i,
                'start_time_ms': 1000000 + i*100, 'end_time_ms': 1000000 + i*100 + 50, 'duration_ms': 50 + (i % 5),
                'trade_count': 10 + (i % 7), 'open': price - 0.0005, 'high': price + 0.001, 'low': price - 0.001,
                'close': price, 'volume': 1000 + i, 'dollar_value': 1000 + i*5,
                'buy_volume_proxy': 600, 'sell_volume_proxy': 400,
                'signed_tick_imbalance': 4 if i % 3 != 0 else -2,
                'signed_volume_imbalance': 80 if i % 3 != 0 else -50,
                'signed_dollar_imbalance': 90 if i % 3 != 0 else -60,
                'natr_adaptive_percent': 0.45 + (i % 4) * 0.01,
                'warmup_complete': 'True', 'event_clock_valid': 'True'
            })
        write_csv(geom, rows, geom_fields)
        cand_fields = ['symbol','bar_type','information_bar_geometry_candidate_passed','candidate_rank','median_natr_adaptive_percent','natr_source_event_time_ms']
        write_csv(cand, [{'symbol':'ADAUSDT','bar_type':'dollar_imbalance','information_bar_geometry_candidate_passed':'True','candidate_rank':'1','median_natr_adaptive_percent':'0.45','natr_source_event_time_ms':'1009000'}], cand_fields)
        l2_fields = ['symbol','event_time_ms','ofi_score','micro_price','spread_bps','proxy_used','public_data_only']
        write_csv(l2, [{'symbol':'ADAUSDT','event_time_ms':'1010000','ofi_score':'0.15','micro_price':'1.01','spread_bps':'4.0','proxy_used':'False','public_data_only':'True'}], l2_fields)
        return geom, cand, l2

    def test_builds_learned_weights_not_static(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            geom, cand, l2 = self.make_fixture(root)
            report = run_builder(geom, cand, l2, root/'weights', root/'alpha', min_observations=30)
            self.assertTrue(report['r49_4_r2_passed'])
            csv_path = root/'alpha'/'r49_alpha_weight_matrix.csv'
            rows = list(csv.DictReader(csv_path.open()))
            self.assertEqual(len(rows), 1)
            self.assertIn('ONLINE', rows[0]['training_source'])
            self.assertNotIn('STATIC', rows[0]['training_source'])
            self.assertEqual(rows[0]['proxy_used'], 'False')
            total = sum(float(rows[0][k]) for k in ['weight_ofi','weight_fracdiff','weight_speed','weight_volatility_compression'])
            self.assertAlmostEqual(total, 1.0, places=8)

    def test_jsonl_payload_has_hash_and_version(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            geom, cand, l2 = self.make_fixture(root)
            run_builder(geom, cand, l2, root/'weights', root/'alpha', min_observations=30)
            lines = (root/'weights'/'r49_learned_weight_matrix.jsonl').read_text().strip().splitlines()
            self.assertEqual(len(lines), 1)
            payload = json.loads(lines[0])
            self.assertTrue(payload['matrix_version_id'].startswith('WEIGHTS-R49-4-R2'))
            self.assertEqual(len(payload['cryptographic_hash']), 64)
            self.assertFalse(payload['runtime_publish_allowed'])
            self.assertFalse(payload['order_creation_allowed'])

    def test_outputs_learning_observations_and_attribution(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            geom, cand, l2 = self.make_fixture(root, n=70)
            report = run_builder(geom, cand, l2, root/'weights', root/'alpha', min_observations=30)
            self.assertGreater(report['learning_observation_count'], 30)
            self.assertGreater(report['online_learning_attribution_row_count'], 100)
            obs = list(csv.DictReader((root/'weights'/'r49_4_r2_alpha_learning_observations.csv').open()))
            self.assertIn('feature_fractional_diff_momentum_f2', obs[0])

    def test_blocks_when_required_source_missing(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report = run_builder(root/'missing_geometry.csv', root/'missing_candidates.csv', root/'missing_l2.csv', root/'weights', root/'alpha')
            self.assertFalse(report['r49_4_r2_passed'])
            self.assertGreater(report['source_blocker_count'], 0)
            rows = list(csv.DictReader((root/'alpha'/'r49_alpha_weight_matrix.csv').open()))
            self.assertEqual(rows, [])

    def test_blocks_when_insufficient_observations(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            geom, cand, l2 = self.make_fixture(root, n=10)
            report = run_builder(geom, cand, l2, root/'weights', root/'alpha', min_observations=50)
            self.assertFalse(report['r49_4_r2_passed'])
            self.assertTrue(any('INSUFFICIENT_INFORMATION_BAR_OBSERVATIONS' in b for b in report['source_blockers']))

    def test_softmax_pruning_can_zero_feature(self):
        weights, events = _softmax_pruned_weights([2.0, 0.0, 0.001, 1.0], 1.0, 0.01)
        self.assertEqual(weights[1], 0.0)
        self.assertEqual(weights[2], 0.0)
        self.assertAlmostEqual(sum(weights), 1.0, places=8)
        self.assertTrue(any('pruned' in e for e in events))

    def test_contract_audit_has_safety_locks(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            geom, cand, l2 = self.make_fixture(root)
            run_builder(geom, cand, l2, root/'weights', root/'alpha', min_observations=30)
            audit = list(csv.DictReader((root/'weights'/'r49_4_r2_alpha_weight_contract_audit.csv').open()))
            checks = {r['check_name']: r['passed'] for r in audit}
            self.assertEqual(checks['static_alpha_weights_not_used'], 'True')
            self.assertEqual(checks['runtime_publish_not_allowed'], 'True')
            self.assertEqual(checks['orders_not_created'], 'True')

    def test_no_proxy_l2_rows_are_required(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            geom, cand, l2 = self.make_fixture(root)
            # Rewrite l2 as proxy => latest_l2_by_symbol excludes it, causing blocker.
            write_csv(l2, [{'symbol':'ADAUSDT','event_time_ms':'1010000','ofi_score':'0.15','micro_price':'1.01','spread_bps':'4.0','proxy_used':'True','public_data_only':'True'}], ['symbol','event_time_ms','ofi_score','micro_price','spread_bps','proxy_used','public_data_only'])
            report = run_builder(geom, cand, l2, root/'weights', root/'alpha', min_observations=30)
            self.assertFalse(report['r49_4_r2_passed'])
            self.assertTrue(any('L2_OFI_SNAPSHOT_MISSING_FOR_SYMBOL' in b for b in report['source_blockers']))


if __name__ == '__main__':
    unittest.main()
