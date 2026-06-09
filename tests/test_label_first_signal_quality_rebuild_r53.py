import json
import tempfile
import unittest
from pathlib import Path

from research import label_first_signal_quality_rebuild_r53 as r53


class R53LabelFirstSignalQualityRebuildTests(unittest.TestCase):
    def test_fixture_feature_dataset_contains_labels_and_next_open_entry(self):
        candles = r53.generate_fixture_candles("BTCUSDT", 360)
        rows = r53.build_feature_label_rows(candles)
        self.assertGreater(len(rows), 50)
        row = rows[0]
        self.assertEqual(row.interval, "1h")
        self.assertGreater(row.entry_open_time_ms, row.close_time_ms)
        self.assertIn(row.long_label, {-1, 0, 1})
        self.assertIn(row.short_label, {-1, 0, 1})
        self.assertGreaterEqual(row.range_position, 0.0)
        self.assertLessEqual(row.range_position, 1.0)
        self.assertGreater(row.cost_r_estimate, 0.0)
        self.assertIn(row.original_r48_reference_direction, {"LONG", "SHORT", "NONE"})

    def test_report_boundaries_remain_no_activation(self):
        with tempfile.TemporaryDirectory() as td:
            report = r53.run_offline_fixture(output_dir=td)
            self.assertTrue(report.label_first_dataset_created)
            self.assertTrue(report.triple_barrier_labels_created)
            self.assertFalse(report.strategy_selected)
            self.assertFalse(report.signal_candidate_selected)
            self.assertFalse(report.walk_forward_validation_used)
            self.assertFalse(report.information_bars_used)
            self.assertFalse(report.price_extension_signal_used)
            self.assertFalse(report.r50_r51_signal_used)
            self.assertFalse(report.paper_start_allowed)
            self.assertFalse(report.real_order_created)
            self.assertFalse(report.runtime_parameters_published)
            self.assertTrue(Path(report.feature_dataset_path).exists())
            self.assertTrue(Path(report.feature_dictionary_path).exists())
            data = json.loads(Path(report.report_path).read_text(encoding="utf-8"))
            self.assertEqual(data["requested_interval"], "1h")
            self.assertEqual(data["next_step_allowed"], "R53_1_LABEL_FIRST_FEATURE_ATTRIBUTION_NO_ACTIVATION")

    def test_interval_and_symbol_validation_are_strict(self):
        self.assertEqual(r53.validate_interval("1h"), "1h")
        with self.assertRaises(ValueError):
            r53.validate_interval("5m")
        with self.assertRaises(ValueError):
            r53.validate_symbol("BTC")
        self.assertEqual(r53.validate_symbol("btcusdt"), "BTCUSDT")


if __name__ == "__main__":
    unittest.main()
