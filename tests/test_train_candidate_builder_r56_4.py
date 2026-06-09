import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.train_candidate_builder_r56_4 import (
    EVALUATIONS_R56_4,
    LOCKED_JSON_DIR_R56_4,
    OUTPUT_R56_3,
    OUTPUT_R56_4,
    REPORT_R56_4,
    apply_train_gates,
    compute_rule_hash,
    directional_label_source,
    directional_net_r_source,
    evaluate_condition_on_train,
    parse_label,
    run_train_candidate_builder,
)


class TrainCandidateBuilderR564Tests(unittest.TestCase):
    def _write_conditions(self, root: Path, conditions=None):
        path = root / OUTPUT_R56_3
        path.parent.mkdir(parents=True, exist_ok=True)
        if conditions is None:
            conditions = [
                {
                    "condition_id": "R56_C_00001_LONG",
                    "features_used": json.dumps(["bybit_ls_ratio"]),
                    "bucket_ids": json.dumps(["LS_CROWDED_LONG"]),
                    "direction": "LONG",
                    "mechanism_hint": "CROWDING_REVERSAL",
                    "economic_rationale": "Crowded long account ratio indicates positioning pressure.",
                    "feature_count": "1",
                    "condition_hash": "sha256:source",
                }
            ]
        with path.open("w", encoding="utf-8", newline="") as handle:
            fieldnames = [
                "condition_id", "features_used", "bucket_ids", "direction", "mechanism_hint",
                "economic_rationale", "feature_count", "condition_hash",
            ]
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            for condition in conditions:
                writer.writerow(condition)
        return path

    def _row(self, idx, symbol="BTCUSDT", ratio="2.2", long_net_r="1.0", short_net_r="-0.6", best_net_r="9.0", timestamp=None, long_label=None, short_label=None):
        if long_label is None:
            long_label = "1" if float(long_net_r) > 0 else "-1"
        if short_label is None:
            short_label = "1" if float(short_net_r) > 0 else "-1"
        return {
            "symbol": symbol,
            "open_time_ms": str(timestamp if timestamp is not None else idx),
            "best_net_r": str(best_net_r),
            "long_net_r": str(long_net_r),
            "short_net_r": str(short_net_r),
            "long_label": str(long_label),
            "short_label": str(short_label),
            "bybit_long_short_account_ratio": str(ratio),
            "bybit_funding_zscore_30": "0.0",
            "bybit_oi_price_divergence": "1",
            "atr_pct": "0.005",
            "volume_ratio_20": "1.2",
        }

    def _write_dataset(self, root: Path, rows):
        path = root / "memory/bybit_expanded_derivatives_dataset_builder_r55_1/r55_1_bybit_expanded_derivatives_feature_dataset.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        fieldnames = [
            "symbol", "open_time_ms", "best_net_r", "long_net_r", "short_net_r", "long_label", "short_label",
            "bybit_long_short_account_ratio", "bybit_funding_zscore_30", "bybit_oi_price_divergence",
            "atr_pct", "volume_ratio_20",
        ]
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            for row in rows:
                writer.writerow(row)
        return path

    def _balanced_rows(self, total=1000, train_matches=700, win_share=0.60, symbols=None, ratio="2.2"):
        symbols = symbols or ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT"]
        rows = []
        win_cut = int(train_matches * win_share)
        for i in range(total):
            in_train = i < int(total * 0.70)
            if in_train:
                long_r = "1.0" if i < win_cut else "-0.6"
                short_r = "-0.6" if i < win_cut else "1.0"
                rows.append(self._row(i, symbol=symbols[i % len(symbols)], ratio=ratio, long_net_r=long_r, short_net_r=short_r, best_net_r="9.0", timestamp=i))
            else:
                rows.append(self._row(i, symbol="HOLDOUT", ratio=ratio, long_net_r="-9.0", short_net_r="-9.0", best_net_r="9.0", timestamp=i))
        return rows

    def test_chronological_split_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_conditions(root)
            self._write_dataset(root, self._balanced_rows(total=1000, train_matches=700))
            report = run_train_candidate_builder(root=root, overwrite_output=True)
            self.assertEqual(report["train_row_count"], 700)
            self.assertEqual(report["holdout_row_count_recorded_not_evaluated"], 300)
            self.assertTrue(report["chronological_train_split_used"])

    def test_holdout_rows_never_evaluated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_conditions(root)
            rows = []
            for i in range(1000):
                if i < 700:
                    ratio = "2.2" if i < 400 else "1.0"
                    rows.append(self._row(i, symbol="BTCUSDT", ratio=ratio, long_net_r="1.0", short_net_r="-1.0", timestamp=i))
                else:
                    rows.append(self._row(i, symbol="ETHUSDT", ratio="2.2", long_net_r="9.0", short_net_r="9.0", timestamp=i))
            self._write_dataset(root, rows)
            report = run_train_candidate_builder(root=root, overwrite_output=True)
            self.assertFalse(report["holdout_rows_materialized"])
            self.assertFalse(report["holdout_evaluated"])
            self.assertFalse(report["holdout_used_for_selection"])
            self.assertEqual(report["oos_eligible_candidate_count"], 0)
            with (root / EVALUATIONS_R56_4).open(encoding="utf-8") as handle:
                eval_rows = list(csv.DictReader(handle))
            self.assertEqual(int(eval_rows[0]["sample_count"]), 400)

    def test_passing_candidate_has_all_required_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_conditions(root)
            self._write_dataset(root, self._balanced_rows(total=1000, train_matches=700, win_share=0.65))
            report = run_train_candidate_builder(root=root, overwrite_output=True)
            self.assertTrue(report["r56_4_passed"])
            with (root / OUTPUT_R56_4).open(encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertGreaterEqual(len(rows), 1)
            required = {
                "candidate_id", "features_used", "bucket_ids", "direction", "mechanism_hint",
                "train_win_rate", "train_avg_net_r", "train_profit_factor", "train_sample_count",
                "train_symbol_count", "directional_label_source", "directional_net_r_source", "best_net_r_used_for_metrics",
                "locked_at_utc", "oos_validated", "parameter_tuning_on_oos", "holdout_seen_at_lock", "rule_hash",
            }
            self.assertTrue(required.issubset(set(rows[0].keys())))
            self.assertEqual(rows[0]["directional_label_source"], "long_label")
            self.assertEqual(rows[0]["directional_net_r_source"], "long_net_r")
            self.assertEqual(rows[0]["best_net_r_used_for_metrics"], "False")

    def test_directional_label_replaces_best_net_r_bias(self):
        condition = {
            "condition_id": "R56_C_00001_LONG",
            "features_used": ["bybit_ls_ratio"],
            "bucket_ids": ["LS_CROWDED_LONG"],
            "direction": "LONG",
            "mechanism_hint": "CROWDING_REVERSAL",
        }
        rows = []
        for i in range(600):
            # best_net_r is always positive, but the LONG trade loses 60% of the time.
            long_r = "1.0" if i < 240 else "-1.0"
            rows.append(self._row(i, symbol=["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"][i % 4], ratio="2.4", long_net_r=long_r, short_net_r="1.0", best_net_r="9.0"))
        metrics = evaluate_condition_on_train(condition, rows)
        self.assertEqual(metrics["directional_label_source"], "long_label")
        self.assertEqual(metrics["directional_net_r_source"], "long_net_r")
        self.assertFalse(metrics["best_net_r_used_for_metrics"])
        self.assertAlmostEqual(metrics["win_rate"], 0.4, places=3)
        passed, blockers = apply_train_gates(metrics)
        self.assertFalse(passed)
        self.assertIn("TRAIN_WIN_RATE_BELOW_FLOOR", blockers)

    def test_short_direction_uses_short_net_r(self):
        condition = {
            "condition_id": "R56_C_00002_SHORT",
            "features_used": ["bybit_ls_ratio"],
            "bucket_ids": ["LS_CROWDED_LONG"],
            "direction": "SHORT",
            "mechanism_hint": "CROWDING_REVERSAL",
        }
        rows = [self._row(i, ratio="2.4", long_net_r="-1.0", short_net_r="1.0", best_net_r="9.0") for i in range(10)]
        metrics = evaluate_condition_on_train(condition, rows)
        self.assertEqual(metrics["directional_label_source"], "short_label")
        self.assertEqual(metrics["directional_net_r_source"], "short_net_r")
        self.assertEqual(metrics["win_rate"], 1.0)
        self.assertEqual(directional_label_source("SHORT"), "short_label")
        self.assertEqual(directional_net_r_source("SHORT"), "short_net_r")


    def test_long_label_controls_win_rate_while_net_r_controls_economics(self):
        condition = {
            "condition_id": "R56_C_00003_LONG",
            "features_used": ["bybit_ls_ratio"],
            "bucket_ids": ["LS_CROWDED_LONG"],
            "direction": "LONG",
            "mechanism_hint": "CROWDING_REVERSAL",
        }
        rows = []
        for i in range(10):
            rows.append(self._row(i, ratio="2.4", long_net_r="0.25", short_net_r="-0.5", long_label="1" if i < 6 else "-1"))
        metrics = evaluate_condition_on_train(condition, rows)
        self.assertAlmostEqual(metrics["win_rate"], 0.6, places=6)
        self.assertAlmostEqual(metrics["avg_net_r"], 0.25, places=6)
        self.assertEqual(metrics["directional_label_source"], "long_label")

    def test_rule_hash_generated_before_oos(self):
        condition = {
            "features_used": ["bybit_ls_ratio"],
            "bucket_ids": ["LS_CROWDED_LONG"],
            "direction": "LONG",
            "mechanism_hint": "CROWDING_REVERSAL",
        }
        rule_hash = compute_rule_hash(condition)
        self.assertTrue(rule_hash.startswith("sha256:"))
        self.assertEqual(rule_hash, compute_rule_hash(condition))

    def test_win_rate_gate_rejects_below_50pct(self):
        metrics = {"sample_count": 600, "win_rate": 0.49, "avg_net_r": 0.2, "profit_factor": 1.2, "symbol_count": 5, "top_symbol_share": 0.2}
        passed, blockers = apply_train_gates(metrics)
        self.assertFalse(passed)
        self.assertIn("TRAIN_WIN_RATE_BELOW_FLOOR", blockers)

    def test_net_r_gate_rejects_negative(self):
        metrics = {"sample_count": 600, "win_rate": 0.60, "avg_net_r": -0.01, "profit_factor": 1.2, "symbol_count": 5, "top_symbol_share": 0.2}
        passed, blockers = apply_train_gates(metrics)
        self.assertFalse(passed)
        self.assertIn("TRAIN_NET_R_NOT_POSITIVE", blockers)

    def test_symbol_coverage_gate_rejects_fewer_than_4(self):
        metrics = {"sample_count": 600, "win_rate": 0.60, "avg_net_r": 0.1, "profit_factor": 1.2, "symbol_count": 3, "top_symbol_share": 0.3}
        passed, blockers = apply_train_gates(metrics)
        self.assertFalse(passed)
        self.assertIn("TRAIN_SYMBOL_COVERAGE_INSUFFICIENT", blockers)

    def test_top_symbol_dominance_gate(self):
        metrics = {"sample_count": 600, "win_rate": 0.60, "avg_net_r": 0.1, "profit_factor": 1.2, "symbol_count": 5, "top_symbol_share": 0.36}
        passed, blockers = apply_train_gates(metrics)
        self.assertFalse(passed)
        self.assertIn("TRAIN_TOP_SYMBOL_DOMINATES", blockers)

    def test_candidate_locked_json_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_conditions(root)
            self._write_dataset(root, self._balanced_rows(total=1000, train_matches=700, win_share=0.65))
            report = run_train_candidate_builder(root=root, overwrite_output=True)
            self.assertTrue(report["locked_candidate_json_created"])
            json_files = list((root / LOCKED_JSON_DIR_R56_4).glob("*.json"))
            self.assertGreaterEqual(len(json_files), 1)
            locked = json.loads(json_files[0].read_text(encoding="utf-8"))
            self.assertFalse(locked["holdout_seen_at_lock"])
            self.assertFalse(locked["parameter_tuning_on_oos"])
            self.assertFalse(locked["best_net_r_used_for_metrics"])
            self.assertTrue(locked["rule_hash"].startswith("sha256:"))

    def test_column_alias_map_is_used_for_bucket_matching(self):
        condition = {
            "condition_id": "R56_C_00001_LONG",
            "features_used": ["bybit_ls_ratio"],
            "bucket_ids": ["LS_CROWDED_LONG"],
            "direction": "LONG",
            "mechanism_hint": "CROWDING_REVERSAL",
        }
        rows = [
            self._row(1, symbol="BTCUSDT", ratio="2.4", long_net_r="1.0"),
            self._row(2, symbol="ETHUSDT", ratio="0.8", long_net_r="-1.0"),
        ]
        metrics = evaluate_condition_on_train(condition, rows)
        self.assertEqual(metrics["sample_count"], 1)
        self.assertEqual(parse_label("1"), 1)
        self.assertEqual(parse_label("-1"), -1)
        self.assertEqual(parse_label("0"), 0)
        self.assertIsNone(parse_label("1.25"))


if __name__ == "__main__":
    unittest.main()
