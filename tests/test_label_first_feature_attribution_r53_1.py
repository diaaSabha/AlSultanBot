
import csv
import json
import tempfile
import unittest
from pathlib import Path

from research import label_first_signal_quality_rebuild_r53 as r53_0
from research import label_first_feature_attribution_r53_1 as r53_1


class R53_1_LabelFirstFeatureAttributionTests(unittest.TestCase):
    def test_directional_sample_expansion_preserves_long_and_short_labels(self):
        candles = r53_0.generate_fixture_candles("BTCUSDT", 360)
        rows = [r.__dict__ for r in r53_0.build_feature_label_rows(candles)]
        # Convert to CSV-like strings to mimic real loader behavior.
        csv_rows = [{k: str(v) for k, v in row.items()} for row in rows]
        samples = r53_1.create_directional_samples(csv_rows, train_fraction=0.70)
        self.assertEqual(len(samples), len(csv_rows) * 2)
        self.assertIn("LONG", {s.direction for s in samples})
        self.assertIn("SHORT", {s.direction for s in samples})
        self.assertIn("TRAIN", {s.split for s in samples})
        self.assertIn("HOLDOUT", {s.split for s in samples})
        self.assertTrue(all(s.interval == "1h" for s in samples))

    def test_full_fixture_attribution_outputs_no_activation(self):
        with tempfile.TemporaryDirectory() as td:
            source_dir = Path(td) / "source"
            output_dir = Path(td) / "out"
            r53_0.run_offline_fixture(output_dir=source_dir)
            report = r53_1.run_label_first_feature_attribution(source_dir=source_dir, output_dir=output_dir, min_group_samples=25)
            self.assertTrue(report.source_r53_0_report_loaded)
            self.assertTrue(report.source_feature_dataset_loaded)
            self.assertGreater(report.directional_sample_count, 0)
            self.assertGreater(report.attribution_row_count, 0)
            self.assertTrue(report.attribution_only)
            self.assertFalse(report.strategy_selected)
            self.assertFalse(report.signal_candidate_selected)
            self.assertFalse(report.fixed_rule_selected)
            self.assertFalse(report.walk_forward_validation_used)
            self.assertFalse(report.parameter_tuning_on_oos)
            self.assertFalse(report.information_bars_used)
            self.assertFalse(report.price_extension_signal_used)
            self.assertFalse(report.paper_start_allowed)
            self.assertFalse(report.real_order_created)
            self.assertFalse(report.runtime_parameters_published)
            self.assertTrue(Path(report.attribution_path).exists())
            self.assertTrue(Path(report.attribution_dictionary_path).exists())
            payload = json.loads(Path(report.report_path).read_text(encoding="utf-8"))
            self.assertEqual(payload["version"], "0.45.7.53-r53.1")
            with Path(report.attribution_path).open("r", newline="", encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            self.assertGreater(len(rows), 0)
            self.assertIn("condition_family", rows[0])

    def test_source_contract_rejects_information_bar_boundary_break(self):
        report = {
            "version": "0.45.7.53-r53.0",
            "requested_interval": "1h",
            "dataset_contract_passed": True,
            "information_bars_used": True,
            "price_extension_signal_used": False,
            "paper_start_allowed": False,
            "real_order_created": False,
        }
        ok, blockers, _warnings = r53_1.validate_source_contract(report, [{
            "symbol": "BTCUSDT", "interval": "1h", "row_index": "1", "label_time": "x", "open_time_ms": "1",
            "close": "1", "ema_gap_pct": "0", "trend_side": "BULL", "range_position": "0.5",
            "range_width_pct": "0.01", "momentum_3_pct": "0", "momentum_12_pct": "0", "atr_pct": "0.01",
            "adx_14": "25", "plus_di_14": "20", "minus_di_14": "10", "rsi_14": "50",
            "volume_ratio_20": "1", "quote_volume_ratio_20": "1", "four_hour_alignment": "BULL_ALIGNED",
            "regime_label": "TREND_BULL", "cost_r_estimate": "0.3", "long_gross_r": "1", "long_net_r": "0.7",
            "long_label": "1", "long_exit_reason": "TARGET", "short_gross_r": "-1", "short_net_r": "-1.3",
            "short_label": "-1", "short_exit_reason": "STOP", "original_r48_reference_direction": "LONG",
            "original_r48_reference_score": "0.6",
        }])
        self.assertFalse(ok)
        self.assertIn("SOURCE_INFORMATION_BARS_BOUNDARY_BROKEN", blockers)


if __name__ == "__main__":
    unittest.main()
