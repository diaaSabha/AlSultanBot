import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from research import feature_importance_scanner_r56_1 as mod


class FeatureImportanceScannerR561Tests(unittest.TestCase):
    def _write_report(self, root: Path):
        d = root / "memory" / "bybit_expanded_derivatives_dataset_builder_r55_1"
        d.mkdir(parents=True, exist_ok=True)
        report = d / "r55_1_bybit_expanded_derivatives_dataset_builder_report.json"
        report.write_text(json.dumps({
            "r55_1_status": "BYBIT_EXPANDED_DERIVATIVES_DATASET_BUILDER_COMPLETED",
            "dataset_contract_passed": True,
        }), encoding="utf-8")
        return d, report

    def _write_actual_schema_dataset(self, directory: Path, n: int = 1000):
        path = directory / "r55_1_bybit_expanded_derivatives_feature_dataset.csv"
        fields = [
            "symbol", "open_time_ms", "row_index", "best_direction_label", "best_net_r",
            "long_net_r", "short_net_r",
            "bybit_funding_zscore_30", "bybit_oi_change_pct_1h",
            "bybit_long_short_account_ratio", "regime_label", "adx_14", "rsi_14",
            "volume_ratio_20", "atr_pct", "bybit_oi_price_divergence",
            "four_hour_alignment",
        ]
        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"]
        with path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=fields)
            writer.writeheader()
            for i in range(n):
                win = i % 5 != 0
                net_r = 1.0 + (i % 7) * 0.01 if win else -1.0 - (i % 3) * 0.01
                direction = "LONG" if i % 2 == 0 else "SHORT"
                writer.writerow({
                    "symbol": symbols[i % len(symbols)],
                    "open_time_ms": str(1700000000000 + i * 3600000),
                    "row_index": str(i),
                    "best_direction_label": direction,
                    "best_net_r": str(abs(net_r)),
                    "long_net_r": str(net_r if direction == "LONG" else -net_r),
                    "short_net_r": str(net_r if direction == "SHORT" else -net_r),
                    "bybit_funding_zscore_30": str((0.8 if win else -0.8) + (i % 11) * 0.01),
                    "bybit_oi_change_pct_1h": str((0.7 if win else -0.7) + (i % 13) * 0.01),
                    "bybit_long_short_account_ratio": str((1.4 if win else 0.8) + (i % 5) * 0.01),
                    "regime_label": "TREND_BULL" if win else "RANGE",
                    "adx_14": str((32.0 if win else 12.0) + (i % 3)),
                    "rsi_14": str((58.0 if win else 36.0) + (i % 4)),
                    "volume_ratio_20": str((1.8 if win else 0.7) + (i % 3) * 0.01),
                    "atr_pct": str((0.012 if win else 0.002) + (i % 2) * 0.001),
                    "bybit_oi_price_divergence": "1" if win else "0",
                    "four_hour_alignment": "1" if win else "0",
                })
        return path

    def test_r55_1_required_report_is_defined_locally(self):
        self.assertEqual(
            mod.R55_1_REQUIRED_REPORT,
            "memory/bybit_expanded_derivatives_dataset_builder_r55_1/r55_1_report.json",
        )

    def test_primary_dataset_name_matches_r55_1_actual_output(self):
        self.assertEqual(
            mod.R55_1_ACTUAL_DATASET.name,
            "r55_1_bybit_expanded_derivatives_feature_dataset.csv",
        )

    def test_parse_label_derives_win_loss_from_best_net_r(self):
        self.assertEqual(mod.parse_label("1.25"), 1)
        self.assertEqual(mod.parse_label("-0.20"), -1)
        self.assertEqual(mod.parse_label("0.0"), 0)
        self.assertIsNone(mod.parse_label("nan"))


    def test_parse_directional_outcome_uses_long_short_net_r(self):
        self.assertEqual(mod.parse_directional_outcome_label({
            "best_direction_label": "LONG",
            "best_net_r": "1.0",
            "long_net_r": "-0.25",
            "short_net_r": "1.50",
        }), -1)
        self.assertEqual(mod.parse_directional_outcome_label({
            "best_direction_label": "SHORT",
            "best_net_r": "1.0",
            "long_net_r": "1.50",
            "short_net_r": "-0.25",
        }), -1)

    def test_actual_column_aliases_match_r55_1_schema(self):
        self.assertEqual(mod.actual_column_for_feature("bybit_funding_z"), "bybit_funding_zscore_30")
        self.assertEqual(mod.actual_column_for_feature("bybit_ls_ratio"), "bybit_long_short_account_ratio")
        self.assertEqual(mod.actual_column_for_feature("oi_price_divergence"), "bybit_oi_price_divergence")

    def test_actual_r55_1_schema_passes_column_validation(self):
        row = {
            "symbol": "BTCUSDT",
            "open_time_ms": "1",
            "best_net_r": "1.0",
            "long_net_r": "1.0",
            "short_net_r": "-1.0",
            "bybit_funding_zscore_30": "0.1",
            "bybit_oi_change_pct_1h": "0.1",
            "bybit_long_short_account_ratio": "1.0",
            "regime_label": "RANGE",
            "adx_14": "20",
            "rsi_14": "50",
            "volume_ratio_20": "1.0",
            "atr_pct": "0.004",
            "bybit_oi_price_divergence": "1",
            "four_hour_alignment": "1",
        }
        self.assertEqual(mod.validate_dataset_columns([row], mod.frozen_features()), [])

    def test_train_split_is_chronological_70_30(self):
        rows = [{"open_time_ms": str(i), "symbol": "A", "row_index": str(i)} for i in range(10, 0, -1)]
        train, holdout_count = mod.chronological_train_split(rows)
        self.assertEqual(len(train), 7)
        self.assertEqual(holdout_count, 3)
        self.assertEqual(train[0]["open_time_ms"], "1")

    def test_nmi_computation_is_deterministic(self):
        vals = [0.1, 0.2, 0.3, 5.0, 5.1, 5.2]
        labels = [-1, -1, -1, 1, 1, 1]
        self.assertEqual(mod.compute_nmi(vals, labels), mod.compute_nmi(vals, labels))
        self.assertGreater(mod.compute_nmi(vals, labels), 0.0)

    def test_categorical_features_skip_ttest_and_use_nmi_only(self):
        rows = []
        for i in range(100):
            win = i % 2 == 0
            rows.append({
                "best_net_r": "1" if win else "-1",
                "regime_label": "TREND_BULL" if win else "RANGE",
            })
        results = mod.scan_feature_importance(rows, ["regime_label"])
        self.assertEqual(results[0]["t_stat"], 0.0)
        self.assertTrue(results[0]["eligible"])


    def test_zero_variance_perfect_separation_has_large_t_stat(self):
        t_stat, d_val = mod.compute_ttest_cohens_d([1.0, 1.0, 1.0], [-1.0, -1.0, -1.0])
        self.assertGreater(t_stat, mod.T_STAT_THRESHOLD)
        self.assertGreater(d_val, 0.0)
    def test_scan_uses_directional_net_r_not_best_net_r(self):
        rows = []
        for i in range(200):
            direction = "LONG" if i % 2 == 0 else "SHORT"
            win = i % 4 != 0
            directional_net_r = "1.0" if win else "-1.0"
            rows.append({
                "best_direction_label": direction,
                "best_net_r": "1.0",  # intentionally biased; must not drive labels
                "long_net_r": directional_net_r if direction == "LONG" else "0.25",
                "short_net_r": directional_net_r if direction == "SHORT" else "0.25",
                "bybit_funding_zscore_30": "1.0" if win else "-1.0",
            })
        result = mod.scan_feature_importance(rows, ["bybit_funding_z"])[0]
        self.assertTrue(result["eligible"])
        self.assertGreater(abs(result["t_stat"]), 2.0)
        self.assertGreater(result["loss_sample_count"], 0)

    def test_resolves_actual_r55_1_legacy_dataset_and_report_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d, report = self._write_report(root)
            dataset = self._write_actual_schema_dataset(d, 10)
            resolved_report, _, _ = mod.resolve_source_report(d)
            resolved_dataset, _, _ = mod.resolve_dataset_path(d, mod.frozen_features())
            self.assertEqual(resolved_report, report)
            self.assertEqual(resolved_dataset, dataset)

    def test_source_dependency_blocks_when_report_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d = root / "memory" / "bybit_expanded_derivatives_dataset_builder_r55_1"
            d.mkdir(parents=True, exist_ok=True)
            self._write_actual_schema_dataset(d, 100)
            with mock.patch.object(mod, "R55_1_MEMORY_DIR", d):
                with mock.patch.object(mod, "MEMORY_R56", root / "out"):
                    report = mod.run_feature_importance_scan(root / "out")
            self.assertFalse(report["r56_1_passed"])
            self.assertIn("SOURCE_R55_1_REPORT_MISSING", report["blocker_summary"])

    def test_run_feature_importance_scan_writes_outputs_and_never_touches_holdout(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d, _ = self._write_report(root)
            self._write_actual_schema_dataset(d, 1000)
            with mock.patch.object(mod, "R55_1_MEMORY_DIR", d):
                report = mod.run_feature_importance_scan(root / "out", overwrite_output=True)
            self.assertTrue(report["r56_1_passed"])
            self.assertEqual(report["total_row_count"], 1000)
            self.assertEqual(report["train_row_count"], 700)
            self.assertEqual(report["holdout_row_count_recorded_not_evaluated"], 300)
            self.assertFalse(report["holdout_touched"])
            self.assertFalse(report["holdout_used_for_feature_ranking"])
            self.assertGreaterEqual(report["eligible_feature_count"], 3)
            self.assertTrue((root / "out" / "r56_1_feature_importance.csv").exists())
            self.assertTrue((root / "out" / "r56_1_report.json").exists())

    def test_no_activation_safety_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d, _ = self._write_report(root)
            self._write_actual_schema_dataset(d, 1000)
            with mock.patch.object(mod, "R55_1_MEMORY_DIR", d):
                report = mod.run_feature_importance_scan(root / "out", overwrite_output=True)
            self.assertFalse(report["network_used"])
            self.assertFalse(report["paper_start_allowed"])
            self.assertFalse(report["real_order_created"])
            self.assertFalse(report["live_trading"])


if __name__ == "__main__":
    unittest.main()
