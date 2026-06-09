
import csv
import json
import tempfile
import unittest
from pathlib import Path

from research import bybit_derivatives_feature_attribution_r55_2 as mod


def _write_csv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _make_fixture(source_dir: Path, symbols=3, rows_per_symbol=160):
    source_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "r55_1_decision": "BYBIT_EXPANDED_DERIVATIVES_DATASET_READY_FOR_ATTRIBUTION_NO_ACTIVATION",
        "dataset_contract_passed": True,
        "all_derivative_coverage_share": 1.0,
        "next_step_allowed": "R55_2_BYBIT_DERIVATIVES_FEATURE_ATTRIBUTION_NO_ACTIVATION",
    }
    (source_dir / mod.SOURCE_REPORT).write_text(json.dumps(report), encoding="utf-8")
    rows = []
    symbol_names = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT"][:symbols]
    for sidx, symbol in enumerate(symbol_names):
        for i in range(rows_per_symbol):
            crowd_long = 1 if i % 4 in (0, 1) else 0
            crowd_short = 1 if i % 4 == 2 else 0
            # Create a stable train+holdout diagnostic relation:
            # SHORT against long crowding is positive, LONG against long crowding is negative.
            long_label = -1 if crowd_long else (1 if crowd_short else 0)
            short_label = 1 if crowd_long else (-1 if crowd_short else 0)
            long_net = 0.12 if long_label > 0 else (-0.08 if long_label < 0 else -0.01)
            short_net = 0.12 if short_label > 0 else (-0.08 if short_label < 0 else -0.01)
            rows.append({
                "symbol": symbol,
                "interval": "1h",
                "open_time_ms": str(1700000000000 + i * 3600000 + sidx * 10_000_000_000),
                "row_index": str(i),
                "label_time": str(1700000000000 + i * 3600000),
                "close": str(100 + i + sidx),
                "regime_label": "TRENDING" if i % 3 else "RANGE",
                "trend_side": "UP" if i % 2 else "DOWN",
                "range_position": "0.4",
                "atr_pct": "0.01",
                "adx_14": "25",
                "rsi_14": "45",
                "volume_ratio_20": "1.1",
                "four_hour_alignment": "WITH_4H" if i % 2 else "AGAINST_4H",
                "cost_r_estimate": "0.18",
                "long_label": str(long_label),
                "short_label": str(short_label),
                "long_gross_r": str(long_net + 0.18),
                "short_gross_r": str(short_net + 0.18),
                "long_net_r": str(long_net),
                "short_net_r": str(short_net),
                "long_exit_reason": "TP" if long_label > 0 else "SL",
                "short_exit_reason": "TP" if short_label > 0 else "SL",
                "bybit_oi": str(1000000 + i),
                "bybit_oi_change_pct_1h": "0.12" if crowd_long else "-0.03",
                "bybit_oi_zscore_30": "1.2" if crowd_long else "-0.2",
                "bybit_oi_change_zscore_30": "1.4" if crowd_long else "-0.4",
                "bybit_oi_price_divergence": "OI_UP_PRICE_DOWN" if crowd_long else "OI_DOWN_PRICE_UP",
                "bybit_long_short_account_ratio": "2.1" if crowd_long else ("0.6" if crowd_short else "1.0"),
                "bybit_account_ratio_zscore_30": "1.5" if crowd_long else ("-1.3" if crowd_short else "0.0"),
                "bybit_crowded_long_flag": str(crowd_long),
                "bybit_crowded_short_flag": str(crowd_short),
                "bybit_funding_rate_8h": "0.0012" if crowd_long else ("-0.0012" if crowd_short else "0.0001"),
                "bybit_funding_zscore_30": "1.4" if crowd_long else ("-1.4" if crowd_short else "0.1"),
                "bybit_funding_extreme_positive_flag": str(crowd_long),
                "bybit_funding_extreme_negative_flag": str(crowd_short),
                "bybit_all_derivatives_available": "1",
                "source_derivatives_exchange": "BYBIT_PUBLIC_LINEAR",
            })
    _write_csv(source_dir / mod.SOURCE_DATASET, rows)


class R55BybitDerivativesFeatureAttributionTests(unittest.TestCase):
    def setUp(self):
        self.orig = (
            mod.MIN_SOURCE_FEATURE_ROWS,
            mod.MIN_DIRECTIONAL_SAMPLES,
            mod.MIN_USABLE_SYMBOLS,
            mod.MIN_GROUP_SAMPLES_DEFAULT,
            mod.MIN_HOLDOUT_GROUP_SAMPLES,
        )
        mod.MIN_SOURCE_FEATURE_ROWS = 100
        mod.MIN_DIRECTIONAL_SAMPLES = 200
        mod.MIN_USABLE_SYMBOLS = 3
        mod.MIN_GROUP_SAMPLES_DEFAULT = 40
        mod.MIN_HOLDOUT_GROUP_SAMPLES = 20

    def tearDown(self):
        (
            mod.MIN_SOURCE_FEATURE_ROWS,
            mod.MIN_DIRECTIONAL_SAMPLES,
            mod.MIN_USABLE_SYMBOLS,
            mod.MIN_GROUP_SAMPLES_DEFAULT,
            mod.MIN_HOLDOUT_GROUP_SAMPLES,
        ) = self.orig

    def test_attribution_creates_stable_conditions_without_activation(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source"
            output = Path(tmp) / "out"
            _make_fixture(source)
            report = mod.run_bybit_derivatives_feature_attribution(source_dir=source, output_dir=output, overwrite_output=True, min_group_samples=40)
            self.assertTrue(report.bybit_derivative_attribution_contract_passed)
            self.assertGreaterEqual(report.stable_positive_bybit_derivative_condition_count, 1)
            self.assertEqual(report.next_step_allowed, "R55_3_BYBIT_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_TRAIN_ONLY_NO_ACTIVATION")
            self.assertFalse(report.public_network_requests_executed)
            self.assertFalse(report.api_key_required)
            self.assertFalse(report.paper_start_allowed)
            self.assertFalse(report.runtime_parameters_published)
            self.assertTrue((output / "r55_2_bybit_derivatives_directional_samples.csv").exists())
            self.assertTrue((output / "r55_2_top_bybit_derivative_conditions.csv").exists())

    def test_missing_source_report_blocks_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source"
            output = Path(tmp) / "out"
            _make_fixture(source)
            (source / mod.SOURCE_REPORT).unlink()
            report = mod.run_bybit_derivatives_feature_attribution(source_dir=source, output_dir=output, overwrite_output=True, min_group_samples=40)
            self.assertFalse(report.bybit_derivative_attribution_contract_passed)
            self.assertIn("SOURCE_R55_1_REPORT_NOT_LOADED", report.blocker_summary)

    def test_no_stable_conditions_routes_to_rebuild(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source"
            output = Path(tmp) / "out"
            _make_fixture(source)
            dataset = source / mod.SOURCE_DATASET
            with dataset.open("r", encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            # Neutralize labels and returns so no stable condition can pass.
            for row in rows:
                row["long_label"] = "0"
                row["short_label"] = "0"
                row["long_net_r"] = "-0.01"
                row["short_net_r"] = "-0.01"
            _write_csv(dataset, rows)
            report = mod.run_bybit_derivatives_feature_attribution(source_dir=source, output_dir=output, overwrite_output=True, min_group_samples=40)
            self.assertFalse(report.bybit_derivative_attribution_contract_passed)
            self.assertIn("NO_STABLE_POSITIVE_BYBIT_DERIVATIVE_CONDITIONS", report.blocker_summary)
            self.assertEqual(report.next_step_allowed, "R55_2A_BYBIT_DERIVATIVES_ATTRIBUTION_REBUILD_OR_SOURCE_REVIEW_NO_ACTIVATION")


if __name__ == "__main__":
    unittest.main()
