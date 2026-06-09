import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.oos_edge_validator_r56_5 import (
    DATASET_PATH,
    OUTPUT_R56_4,
    OUTPUT_R56_5,
    POLICY_DIR_R56_5,
    REPORT_R56_5,
    WINDOW_RESULTS_R56_5,
    build_oos_windows,
    compute_rule_hash,
    confidence_interval_95,
    evaluate_candidate_oos,
    run_oos_edge_validator,
)


def _encode(values):
    return json.dumps(values, separators=(",", ":"))


class OOSEdgeValidatorR565Tests(unittest.TestCase):
    def _root(self):
        return Path(tempfile.mkdtemp())

    def _candidate(self, direction="LONG", tampered=False, holdout_seen=False, tuned=False):
        candidate = {
            "candidate_id": "R56_C_00001_" + direction,
            "features_used": ["atr_pct"],
            "bucket_ids": ["ATR_MEDIUM"],
            "direction": direction,
            "mechanism_hint": "VOLATILITY_REGIME_TRANSITION",
            "economic_rationale": "ATR medium regime captures tradable risk geometry.",
            "train_win_rate": "0.61",
            "train_avg_net_r": "0.22",
            "train_profit_factor": "1.8",
            "train_sample_count": "700",
            "train_symbol_count": "5",
            "directional_net_r_source": "long_net_r" if direction == "LONG" else "short_net_r",
            "best_net_r_used_for_metrics": "False",
            "holdout_seen_at_lock": str(holdout_seen),
            "parameter_tuning_on_oos": str(tuned),
            "oos_validated": "False",
        }
        candidate["rule_hash"] = compute_rule_hash(candidate)
        if tampered:
            candidate["rule_hash"] = "sha256:" + "0" * 64
        return candidate

    def _write_candidate_csv(self, root, candidate=None):
        candidate = candidate or self._candidate()
        path = root / OUTPUT_R56_4
        path.parent.mkdir(parents=True, exist_ok=True)
        row = dict(candidate)
        row["features_used"] = _encode(candidate["features_used"])
        row["bucket_ids"] = _encode(candidate["bucket_ids"])
        row["train_symbols_active"] = _encode(["BTCUSDT", "ETHUSDT", "SOLUSDT", "LINKUSDT"])
        fields = [
            "candidate_id", "features_used", "bucket_ids", "direction", "mechanism_hint", "economic_rationale",
            "rule_hash", "train_win_rate", "train_avg_net_r", "train_profit_factor", "train_sample_count",
            "train_symbol_count", "train_symbols_active", "directional_net_r_source", "best_net_r_used_for_metrics",
            "holdout_seen_at_lock", "parameter_tuning_on_oos", "oos_validated",
        ]
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerow(row)

    def _write_dataset(self, root, losing=False, best_bias=True):
        path = root / DATASET_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        fields = ["symbol", "open_time_ms", "best_net_r", "long_net_r", "short_net_r", "atr_pct", "bybit_long_short_account_ratio"]
        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "LINKUSDT", "ADAUSDT"]
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for i in range(1000):
                in_holdout = i >= 700
                if not in_holdout:
                    long_r, short_r = "0.2", "-0.2"
                elif losing:
                    long_r = "-0.5" if i % 2 == 0 else "0.1"
                    short_r = "0.1" if i % 2 == 0 else "-0.5"
                else:
                    long_r = "1.0" if (i - 700) % 10 < 7 else "-0.4"
                    short_r = "-0.4" if (i - 700) % 10 < 7 else "1.0"
                best_r = "9.0" if best_bias else (long_r if float(long_r) > float(short_r) else short_r)
                writer.writerow({
                    "symbol": symbols[i % len(symbols)],
                    "open_time_ms": str(i),
                    "best_net_r": best_r,
                    "long_net_r": long_r,
                    "short_net_r": short_r,
                    "atr_pct": "0.005",
                    "bybit_long_short_account_ratio": "1.2",
                })

    def test_rule_hash_verified_before_oos_evaluation(self):
        rows = [{"atr_pct": "0.005", "best_net_r": "9", "long_net_r": "1", "short_net_r": "-1", "symbol": "BTCUSDT", "open_time_ms": str(i)} for i in range(120)]
        windows = build_oos_windows(rows, 6)
        result = evaluate_candidate_oos(self._candidate(), windows)
        self.assertTrue(result["rule_hash_intact"])
        self.assertNotIn("RULE_HASH_TAMPERED_CANDIDATE_INVALID", result["blockers"])
        self.assertFalse(result["best_net_r_used_for_metrics"])
        self.assertEqual(result["directional_net_r_source"], "long_net_r")

    def test_tampered_hash_raises_blocker(self):
        rows = [{"atr_pct": "0.005", "best_net_r": "9", "long_net_r": "1", "short_net_r": "-1", "symbol": "BTCUSDT", "open_time_ms": str(i)} for i in range(120)]
        result = evaluate_candidate_oos(self._candidate(tampered=True), build_oos_windows(rows, 6))
        self.assertFalse(result["oos_passed"])
        self.assertIn("RULE_HASH_TAMPERED_CANDIDATE_INVALID", result["blockers"])

    def test_expanding_windows_are_strictly_chronological(self):
        rows = [{"open_time_ms": str(i)} for i in range(300)]
        windows = build_oos_windows(rows, 6)
        self.assertEqual([w["row_count"] for w in windows], [50, 100, 150, 200, 250, 300])
        self.assertTrue(all(windows[i]["row_count"] <= windows[i + 1]["row_count"] for i in range(5)))

    def test_parameter_tuning_on_oos_is_false(self):
        root = self._root()
        self._write_dataset(root)
        self._write_candidate_csv(root)
        report = run_oos_edge_validator(root=root, overwrite_output=True)
        self.assertFalse(report["parameter_tuning_on_oos"])
        self.assertTrue(report["all_parameter_tuning_on_oos_false"])

    def test_holdout_used_for_selection_is_false(self):
        root = self._root()
        self._write_dataset(root)
        self._write_candidate_csv(root)
        report = run_oos_edge_validator(root=root, overwrite_output=True)
        self.assertFalse(report["holdout_used_for_selection"])
        self.assertTrue(report["all_holdout_used_for_selection_false"])

    def test_oos_gates_all_applied(self):
        root = self._root()
        self._write_dataset(root, losing=True)
        self._write_candidate_csv(root)
        report = run_oos_edge_validator(root=root, overwrite_output=True)
        self.assertFalse(report["r56_5_passed"])
        with (root / REPORT_R56_5).open("r", encoding="utf-8") as handle:
            persisted = json.load(handle)
        self.assertIn("VALIDATED_EDGE_COUNT_BELOW_1", persisted["blocker_summary"])
        with (root / OUTPUT_R56_5).open("r", encoding="utf-8", newline="") as handle:
            self.assertEqual(list(csv.DictReader(handle)), [])

    def test_directional_oos_ignores_best_net_r_bias(self):
        root = self._root()
        # best_net_r is positive for every holdout row, but LONG directional net_r loses.
        self._write_dataset(root, losing=True, best_bias=True)
        self._write_candidate_csv(root, self._candidate(direction="LONG"))
        report = run_oos_edge_validator(root=root, overwrite_output=True)
        self.assertTrue(report["directional_net_r_applied"])
        self.assertFalse(report["best_net_r_used_for_oos_metrics"])
        self.assertGreater(report["holdout_best_net_r_positive_rate_diagnostic_only"], 0.99)
        self.assertLess(report["validated_edge_count"], 1)

    def test_confidence_interval_computed(self):
        lower, upper = confidence_interval_95(0.60, 300)
        self.assertLess(lower, 0.60)
        self.assertGreater(upper, 0.60)
        self.assertGreaterEqual(lower, 0.0)
        self.assertLessEqual(upper, 1.0)

    def test_validated_edge_writes_signal_policy_json(self):
        root = self._root()
        self._write_dataset(root)
        self._write_candidate_csv(root)
        report = run_oos_edge_validator(root=root, overwrite_output=True)
        self.assertTrue(report["r56_5_passed"])
        self.assertGreaterEqual(report["validated_edge_count"], 1)
        policies = list((root / POLICY_DIR_R56_5).glob("signal_policy_*.json"))
        self.assertEqual(len(policies), report["signal_policy_json_count"])
        with policies[0].open("r", encoding="utf-8") as handle:
            policy = json.load(handle)
        self.assertEqual(policy["policy_status"], "OOS_VALIDATED_NO_ACTIVATION")
        self.assertFalse(policy["activation_allowed"])
        self.assertFalse(policy["best_net_r_used_for_metrics"])

    def test_run_writes_window_results_and_no_activation_flags(self):
        root = self._root()
        self._write_dataset(root)
        self._write_candidate_csv(root)
        report = run_oos_edge_validator(root=root, overwrite_output=True)
        self.assertTrue((root / WINDOW_RESULTS_R56_5).exists())
        self.assertFalse(report["paper_start_allowed"])
        self.assertFalse(report["real_order_request_created"])
        self.assertFalse(report["live_trading"])


if __name__ == "__main__":
    unittest.main()
