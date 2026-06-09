
import csv
import json
import tempfile
import unittest
from pathlib import Path

from research import bybit_derivatives_walk_forward_oos_validation_r55_4 as mod


def _write_csv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _sample_row(symbol, i, split, direction, edge=True, pass_oos=True):
    is_rule = direction == "SHORT" and edge
    if is_rule:
        label = 1 if (pass_oos and i % 100 < 80) or ((not pass_oos) and i % 100 < 45) else -1
        net_r = 0.16 if label > 0 else -0.11
        account_ratio = "2.2"
        account_z = "1.4"
        funding_z = "1.3"
        funding_pos = "1"
        oi_div = "OI_UP_PRICE_DOWN"
        crowd_long = "1"
    else:
        label = 1 if i % 100 < 43 else -1
        net_r = 0.08 if label > 0 else -0.10
        account_ratio = "1.0"
        account_z = "0.0"
        funding_z = "0.0"
        funding_pos = "0"
        oi_div = "NONE"
        crowd_long = "0"
    ts = 1700000000000 + i * 3600000 + hash(symbol) % 10_000_000
    return {
        "symbol": symbol,
        "interval": "1h",
        "sample_time": str(ts),
        "open_time_ms": str(ts),
        "row_index": str(i),
        "chronological_rank": str(i),
        "chronological_count": "400",
        "split": split,
        "direction": direction,
        "label": str(label),
        "gross_r": str(net_r + 0.18),
        "net_r": str(net_r),
        "exit_reason": "TP" if label > 0 else "SL",
        "close": str(100 + i),
        "regime_label": "VOLATILE_TRANSITION",
        "trend_side": "DOWN" if direction == "SHORT" else "UP",
        "range_position": "0.5",
        "atr_pct": "0.01",
        "adx_14": "28",
        "rsi_14": "52",
        "volume_ratio_20": "1.15",
        "four_hour_alignment": "WITH_4H",
        "cost_r_estimate": "0.18",
        "bybit_oi": "1000000",
        "bybit_oi_change_pct_1h": "0.08" if is_rule else "0.01",
        "bybit_oi_zscore_30": "1.1" if is_rule else "0.0",
        "bybit_oi_change_zscore_30": "1.2" if is_rule else "0.0",
        "bybit_oi_price_divergence": oi_div,
        "bybit_long_short_account_ratio": account_ratio,
        "bybit_account_ratio_zscore_30": account_z,
        "bybit_crowded_long_flag": crowd_long,
        "bybit_crowded_short_flag": "0",
        "bybit_funding_rate_8h": "0.0012" if is_rule else "0.0001",
        "bybit_funding_zscore_30": funding_z,
        "bybit_funding_extreme_positive_flag": funding_pos,
        "bybit_funding_extreme_negative_flag": "0",
        "bybit_all_derivatives_available": "1",
        "source_derivatives_exchange": "BYBIT_PUBLIC_LINEAR",
    }


def _make_sources(samples_dir: Path, candidates_dir: Path, pass_oos=True, eligible=True):
    samples_dir.mkdir(parents=True, exist_ok=True)
    candidates_dir.mkdir(parents=True, exist_ok=True)
    symbols = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT"]
    rows = []
    for symbol in symbols:
        for i in range(400):
            split = "TRAIN" if i < 260 else "HOLDOUT"
            for direction in ["LONG", "SHORT"]:
                rows.append(_sample_row(symbol, i, split, direction, edge=True, pass_oos=pass_oos))
    _write_csv(samples_dir / mod.SOURCE_R55_2_SAMPLES, rows)
    (samples_dir / mod.SOURCE_R55_2_REPORT).write_text(json.dumps({
        "bybit_derivative_attribution_contract_passed": True,
        "directional_sample_count": len(rows),
        "train_sample_count": 260 * len(symbols) * 2,
        "holdout_sample_count": 140 * len(symbols) * 2,
    }), encoding="utf-8")
    cand = [{
        "candidate_id": "R55_3_CANDIDATE_TEST",
        "candidate_name": "SEED_bybit_direction_x_funding_SHORT|FUNDING_POSITIVE_EXTREME_SHORT",
        "candidate_type": "TRAIN_DISCOVERED_BYBIT_SINGLE_SEED",
        "rule_source": "R55_3_SEED_TEST",
        "rule_description": "Fixture rule",
        "train_win_rate": "0.55",
        "train_average_net_r": "0.03",
        "train_profit_factor_net": "1.07",
        "oos_review_eligible": "1" if eligible else "0",
    }]
    _write_csv(candidates_dir / mod.SOURCE_R55_3_CANDIDATES, cand)
    (candidates_dir / mod.SOURCE_R55_3_REPORT).write_text(json.dumps({
        "candidate_construction_contract_passed": True,
        "oos_review_eligible_candidate_count": 1 if eligible else 0,
        "train_only_candidate_construction_used": True,
        "holdout_metrics_calculated": False,
    }), encoding="utf-8")
    (candidates_dir / mod.SOURCE_R55_3_RULEBOOK).write_text(json.dumps({
        "version": "0.45.7.55-r55.3",
        "holdout_used_for_candidate_selection": False,
        "candidate_rules": [{
            "candidate_name": "SEED_bybit_direction_x_funding_SHORT|FUNDING_POSITIVE_EXTREME_SHORT",
            "candidate_type": "TRAIN_DISCOVERED_BYBIT_SINGLE_SEED",
            "rule_source": "R55_3_SEED_TEST",
            "rule_description": "Fixture rule",
            "condition_family": "bybit_direction_x_funding",
            "condition_value": "SHORT|FUNDING_POSITIVE_EXTREME",
            "direction": "SHORT",
            "composite": "single_seed",
        }]
    }), encoding="utf-8")


class R55BybitDerivativesOOSTests(unittest.TestCase):
    def setUp(self):
        self.orig = (
            mod.MIN_SOURCE_DIRECTIONAL_SAMPLES,
            mod.MIN_RESERVED_HOLDOUT_SAMPLES,
            mod.MIN_OOS_CANDIDATE_SAMPLES,
            mod.MIN_OOS_SYMBOL_COUNT,
            mod.MIN_HOLDOUT_WINDOW_COUNT,
            mod.MIN_HOLDOUT_WINDOWS_PASSED,
        )
        mod.MIN_SOURCE_DIRECTIONAL_SAMPLES = 1000
        mod.MIN_RESERVED_HOLDOUT_SAMPLES = 400
        mod.MIN_OOS_CANDIDATE_SAMPLES = 250
        mod.MIN_OOS_SYMBOL_COUNT = 5
        mod.MIN_HOLDOUT_WINDOW_COUNT = 3
        mod.MIN_HOLDOUT_WINDOWS_PASSED = 2

    def tearDown(self):
        (
            mod.MIN_SOURCE_DIRECTIONAL_SAMPLES,
            mod.MIN_RESERVED_HOLDOUT_SAMPLES,
            mod.MIN_OOS_CANDIDATE_SAMPLES,
            mod.MIN_OOS_SYMBOL_COUNT,
            mod.MIN_HOLDOUT_WINDOW_COUNT,
            mod.MIN_HOLDOUT_WINDOWS_PASSED,
        ) = self.orig

    def test_validates_reserved_holdout_only_and_can_pass_oos(self):
        with tempfile.TemporaryDirectory() as tmp:
            samples_dir = Path(tmp) / "samples"
            candidates_dir = Path(tmp) / "candidates"
            out = Path(tmp) / "out"
            _make_sources(samples_dir, candidates_dir, pass_oos=True)
            report = mod.run_bybit_derivatives_walk_forward_oos_validation(samples_dir, candidates_dir, out, overwrite_output=True)
            self.assertTrue(report.source_r55_2_report_loaded)
            self.assertTrue(report.source_r55_3_report_loaded)
            self.assertTrue(report.reserved_holdout_only)
            self.assertFalse(report.candidate_rules_modified)
            self.assertFalse(report.candidate_selection_on_oos)
            self.assertFalse(report.parameter_tuning_on_oos)
            self.assertFalse(report.train_rows_used_for_oos_metrics)
            self.assertGreater(report.holdout_sample_count_used, 400)
            self.assertEqual(report.train_sample_count_ignored, 260 * 5 * 2)
            self.assertGreater(report.oos_validation_passed_candidate_count, 0)
            self.assertTrue(report.oos_validation_contract_passed)
            self.assertEqual(report.next_step_allowed, "R55_5_BYBIT_DERIVATIVES_ACCEPTANCE_GATE_REVIEW_NO_ACTIVATION")
            self.assertFalse(report.paper_start_allowed)
            self.assertFalse(report.real_order_created)
            self.assertFalse(report.runtime_parameters_published)
            self.assertTrue((out / "r55_4_oos_candidate_metrics.csv").exists())
            self.assertTrue((out / "r55_4_validation_manifest.json").exists())

    def test_holds_when_candidate_fails_oos(self):
        with tempfile.TemporaryDirectory() as tmp:
            samples_dir = Path(tmp) / "samples"
            candidates_dir = Path(tmp) / "candidates"
            out = Path(tmp) / "out"
            _make_sources(samples_dir, candidates_dir, pass_oos=False)
            report = mod.run_bybit_derivatives_walk_forward_oos_validation(samples_dir, candidates_dir, out, overwrite_output=True)
            self.assertFalse(report.oos_validation_contract_passed)
            self.assertEqual(report.oos_validation_passed_candidate_count, 0)
            self.assertIn("NO_BYBIT_DERIVATIVES_CANDIDATE_PASSED_OOS_VALIDATION", report.blocker_summary)
            self.assertEqual(report.next_step_allowed, "R55_3A_BYBIT_DERIVATIVES_SIGNAL_FEATURE_REBUILD_TRAIN_ONLY_REPAIR_NO_ACTIVATION")
            self.assertFalse(report.paper_trading_started)

    def test_source_contract_failure_blocks_oos(self):
        with tempfile.TemporaryDirectory() as tmp:
            samples_dir = Path(tmp) / "samples"
            candidates_dir = Path(tmp) / "candidates"
            out = Path(tmp) / "out"
            _make_sources(samples_dir, candidates_dir, pass_oos=True)
            (candidates_dir / mod.SOURCE_R55_3_REPORT).write_text(json.dumps({
                "candidate_construction_contract_passed": False,
            }), encoding="utf-8")
            report = mod.run_bybit_derivatives_walk_forward_oos_validation(samples_dir, candidates_dir, out, overwrite_output=True)
            self.assertFalse(report.oos_validation_contract_passed)
            self.assertIn("SOURCE_R55_3_CANDIDATE_CONSTRUCTION_CONTRACT_NOT_PASSED", report.blocker_summary)
            self.assertEqual(report.next_step_allowed, "R55_4_SOURCE_CONTRACT_REVIEW_NO_ACTIVATION")


if __name__ == "__main__":
    unittest.main()
