
import csv
import json
import tempfile
import unittest
from pathlib import Path

from research import bybit_derivatives_fixed_signal_construction_r55_3 as mod


def _write_csv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _make_source(source_dir: Path, with_edge=True, symbols=5, rows_per_symbol=260):
    source_dir.mkdir(parents=True, exist_ok=True)
    total_samples = symbols * rows_per_symbol * 2
    train_samples = int(rows_per_symbol * 0.7) * symbols * 2
    holdout_samples = total_samples - train_samples
    (source_dir / mod.SOURCE_REPORT).write_text(json.dumps({
        "r55_2_decision": "BYBIT_DERIVATIVES_FEATURE_ATTRIBUTION_READY_FOR_CANDIDATE_CONSTRUCTION_NO_ACTIVATION",
        "bybit_derivative_attribution_contract_passed": True,
        "directional_sample_count": total_samples,
        "train_sample_count": train_samples,
        "holdout_sample_count": holdout_samples,
        "next_step_allowed": "R55_3_BYBIT_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_TRAIN_ONLY_NO_ACTIVATION",
    }), encoding="utf-8")
    rows = []
    symbol_names = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "ADAUSDT", "DOGEUSDT"][:symbols]
    for sidx, symbol in enumerate(symbol_names):
        for i in range(rows_per_symbol):
            split = "TRAIN" if i < int(rows_per_symbol * 0.7) else "HOLDOUT"
            for direction in ["LONG", "SHORT"]:
                is_edge = with_edge and split == "TRAIN" and direction == "SHORT" and i % 3 != 2
                if is_edge:
                    label = 1 if (i % 100) < 60 else -1
                    net_r = 0.16 if label > 0 else -0.09
                    account_ratio = "2.2"
                    account_z = "1.6"
                    funding_z = "1.4"
                    oi_change_z = "1.2"
                    oi_div = "OI_UP_PRICE_DOWN"
                    crowd_long = "1"
                    crowd_short = "0"
                    funding_pos = "1"
                    funding_neg = "0"
                else:
                    label = 1 if (i % 100) < 43 else -1
                    net_r = 0.08 if label > 0 else -0.09
                    account_ratio = "1.0"
                    account_z = "0.0"
                    funding_z = "0.0"
                    oi_change_z = "0.0"
                    oi_div = "NONE"
                    crowd_long = "0"
                    crowd_short = "0"
                    funding_pos = "0"
                    funding_neg = "0"
                rows.append({
                    "symbol": symbol,
                    "interval": "1h",
                    "sample_time": str(1700000000000 + i * 3600000 + sidx * 10_000_000_000),
                    "open_time_ms": str(1700000000000 + i * 3600000 + sidx * 10_000_000_000),
                    "row_index": str(i),
                    "chronological_rank": str(i),
                    "chronological_count": str(rows_per_symbol),
                    "split": split,
                    "direction": direction,
                    "label": str(label),
                    "gross_r": str(net_r + 0.18),
                    "net_r": str(net_r),
                    "exit_reason": "TP" if label > 0 else "SL",
                    "close": str(100 + i),
                    "regime_label": "TRENDING",
                    "trend_side": "DOWN" if direction == "SHORT" else "UP",
                    "range_position": "0.5",
                    "atr_pct": "0.01",
                    "adx_14": "28",
                    "rsi_14": "52",
                    "volume_ratio_20": "1.15",
                    "four_hour_alignment": "WITH_4H",
                    "cost_r_estimate": "0.18",
                    "bybit_oi": "1000000",
                    "bybit_oi_change_pct_1h": "0.08" if is_edge else "0.01",
                    "bybit_oi_zscore_30": "1.1" if is_edge else "0.0",
                    "bybit_oi_change_zscore_30": oi_change_z,
                    "bybit_oi_price_divergence": oi_div,
                    "bybit_long_short_account_ratio": account_ratio,
                    "bybit_account_ratio_zscore_30": account_z,
                    "bybit_crowded_long_flag": crowd_long,
                    "bybit_crowded_short_flag": crowd_short,
                    "bybit_funding_rate_8h": "0.0012" if is_edge else "0.0001",
                    "bybit_funding_zscore_30": funding_z,
                    "bybit_funding_extreme_positive_flag": funding_pos,
                    "bybit_funding_extreme_negative_flag": funding_neg,
                    "bybit_all_derivatives_available": "1",
                    "source_derivatives_exchange": "BYBIT_PUBLIC_LINEAR",
                })
    _write_csv(source_dir / mod.SOURCE_SAMPLES, rows)


class R55BybitDerivativesFixedSignalConstructionTests(unittest.TestCase):
    def setUp(self):
        self.orig = (
            mod.MIN_SOURCE_DIRECTIONAL_SAMPLES,
            mod.MIN_TRAIN_SAMPLES,
            mod.MIN_HOLDOUT_SAMPLES_RESERVED,
            mod.MIN_SEED_TRAIN_SAMPLES,
            mod.MIN_CANDIDATE_TRAIN_SAMPLES,
            mod.MIN_CANDIDATE_SYMBOL_COUNT,
        )
        mod.MIN_SOURCE_DIRECTIONAL_SAMPLES = 1000
        mod.MIN_TRAIN_SAMPLES = 700
        mod.MIN_HOLDOUT_SAMPLES_RESERVED = 250
        mod.MIN_SEED_TRAIN_SAMPLES = 80
        mod.MIN_CANDIDATE_TRAIN_SAMPLES = 120
        mod.MIN_CANDIDATE_SYMBOL_COUNT = 3

    def tearDown(self):
        (
            mod.MIN_SOURCE_DIRECTIONAL_SAMPLES,
            mod.MIN_TRAIN_SAMPLES,
            mod.MIN_HOLDOUT_SAMPLES_RESERVED,
            mod.MIN_SEED_TRAIN_SAMPLES,
            mod.MIN_CANDIDATE_TRAIN_SAMPLES,
            mod.MIN_CANDIDATE_SYMBOL_COUNT,
        ) = self.orig

    def test_constructs_train_only_bybit_candidates_and_reserves_holdout(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source"
            output = Path(tmp) / "out"
            _make_source(source, with_edge=True)
            report = mod.run_bybit_derivatives_fixed_signal_construction(source_dir=source, output_dir=output, overwrite_output=True)
            self.assertTrue(report.source_r55_2_report_loaded)
            self.assertTrue(report.source_r55_2_bybit_derivative_attribution_contract_passed)
            self.assertTrue(report.train_only_candidate_construction_used)
            self.assertFalse(report.holdout_metrics_calculated)
            self.assertFalse(report.holdout_used_for_candidate_selection)
            self.assertGreater(report.holdout_sample_count_ignored, 250)
            self.assertGreater(report.viable_train_condition_seed_count, 0)
            self.assertGreater(report.oos_review_eligible_candidate_count, 0)
            self.assertTrue(report.candidate_construction_contract_passed)
            self.assertEqual(report.next_step_allowed, "R55_4_BYBIT_DERIVATIVES_WALK_FORWARD_OOS_VALIDATION_NO_ACTIVATION")
            self.assertFalse(report.paper_start_allowed)
            self.assertFalse(report.real_order_created)
            self.assertFalse(report.runtime_parameters_published)
            self.assertTrue((output / "r55_3_bybit_derivatives_fixed_signal_candidates.csv").exists())
            self.assertTrue((output / "r55_3_candidate_rulebook.json").exists())

    def test_holds_when_no_train_candidate_is_eligible(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source"
            output = Path(tmp) / "out"
            _make_source(source, with_edge=False)
            report = mod.run_bybit_derivatives_fixed_signal_construction(source_dir=source, output_dir=output, overwrite_output=True)
            self.assertFalse(report.candidate_construction_contract_passed)
            self.assertEqual(report.oos_review_eligible_candidate_count, 0)
            self.assertIn("NO_TRAIN_ONLY_BYBIT_DERIVATIVES_CANDIDATE_ELIGIBLE_FOR_OOS_REVIEW", report.blocker_summary)
            self.assertEqual(report.next_step_allowed, "R55_3A_BYBIT_DERIVATIVES_SIGNAL_FEATURE_REBUILD_TRAIN_ONLY_REPAIR_NO_ACTIVATION")
            self.assertFalse(report.paper_trading_started)

    def test_source_contract_failure_blocks_candidate_construction(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source"
            output = Path(tmp) / "out"
            _make_source(source, with_edge=True)
            (source / mod.SOURCE_REPORT).write_text(json.dumps({
                "bybit_derivative_attribution_contract_passed": False,
                "directional_sample_count": 0,
            }), encoding="utf-8")
            report = mod.run_bybit_derivatives_fixed_signal_construction(source_dir=source, output_dir=output, overwrite_output=True)
            self.assertFalse(report.candidate_construction_contract_passed)
            self.assertIn("SOURCE_R55_2_ATTRIBUTION_CONTRACT_NOT_PASSED", report.blocker_summary)
            self.assertEqual(report.next_step_allowed, "R55_3_SOURCE_CONTRACT_REVIEW_NO_ACTIVATION")


if __name__ == "__main__":
    unittest.main()
