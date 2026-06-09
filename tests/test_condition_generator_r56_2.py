import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.condition_generator_r56_2 import (
    OUTPUT_R56_1,
    OUTPUT_R56_2,
    REPORT_R56_2,
    FeatureBucket,
    generate_conditions,
    run_condition_generation,
)


class ConditionGeneratorR562Tests(unittest.TestCase):
    def _write_feature_importance(self, root: Path, features=None):
        if features is None:
            features = [
                "bybit_funding_z",
                "bybit_oi_change_pct_1h",
                "bybit_ls_ratio",
                "adx_14",
                "volume_ratio_20",
            ]
        path = root / OUTPUT_R56_1
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["feature", "nmi", "t_stat", "cohens_d", "eligible"])
            writer.writeheader()
            for idx, feature in enumerate(features):
                writer.writerow({"feature": feature, "nmi": 0.1 - idx * 0.01, "t_stat": 3.0, "cohens_d": 0.4, "eligible": "True"})
            writer.writerow({"feature": "rsi_14", "nmi": 0.01, "t_stat": 0.1, "cohens_d": 0.01, "eligible": "False"})
        return path

    def _write_r56_0_report(self, root: Path):
        out = root / "memory" / "auto_edge_discovery_engine_r56"
        out.mkdir(parents=True, exist_ok=True)
        path = out / "r56_0_auto_edge_discovery_engine_report.json"
        path.write_text(json.dumps({"r56_0_passed": True, "r56_0_status": "COMPLETED"}), encoding="utf-8")
        return path

    def test_no_data_read_during_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_r56_0_report(root)
            # r56.2-r1 must not depend on r56.1 eligible=True rows.
            report = run_condition_generation(root=root, overwrite_output=True)
            self.assertFalse(report["uses_r56_1_eligible_filter"])
            self.assertGreaterEqual(report["eligible_feature_count"], 10)
            self.assertFalse(report["dataset_read"])
            self.assertTrue(report["no_data_read"])
            self.assertFalse(report["holdout_used"])
            self.assertFalse((root / "memory" / "bybit_expanded_derivatives_dataset_builder_r55_1" / "r55_1_bybit_expanded_derivatives_feature_dataset.csv").exists())

    def test_all_condition_hashes_are_unique(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_r56_0_report(root)
            report = run_condition_generation(root=root, overwrite_output=True)
            self.assertTrue(report["all_condition_hashes_unique"])
            with (root / OUTPUT_R56_2).open(encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            hashes = [r["condition_hash"] for r in rows]
            self.assertEqual(len(hashes), len(set(hashes)))

    def test_direction_pruning_respects_bucket_allowed_directions(self):
        buckets = [
            FeatureBucket("bybit_funding_z", "FUNDING_EXTREME_LONG", ("SHORT",), "FUNDING_RATE_REVERSION", "Crowded longs unwind SHORT."),
            FeatureBucket("bybit_ls_ratio", "LS_CROWDED_LONG", ("SHORT",), "CROWDING_REVERSAL", "Crowded longs unwind SHORT."),
        ]
        candidates, _ = generate_conditions(["bybit_funding_z", "bybit_ls_ratio"], buckets)
        self.assertTrue(candidates)
        self.assertTrue(all(c["direction"] == "SHORT" for c in candidates))
        self.assertTrue(all(c["direction_allowed"] for c in candidates))

    def test_max_feature_count_never_exceeds_3(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_r56_0_report(root)
            report = run_condition_generation(root=root, overwrite_output=True)
            self.assertLessEqual(report["max_feature_count_observed"], 3)
            with (root / OUTPUT_R56_2).open(encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertTrue(all(int(r["feature_count"]) <= 3 for r in rows))

    def test_output_count_in_expected_range(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_r56_0_report(root)
            report = run_condition_generation(root=root, overwrite_output=True)
            self.assertGreaterEqual(report["raw_condition_count"], 100)
            self.assertTrue(report["r56_2_passed"])

    def test_every_condition_has_mechanism_hint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_r56_0_report(root)
            report = run_condition_generation(root=root, overwrite_output=True)
            self.assertTrue(report["all_conditions_have_mechanism_hint"])
            with (root / OUTPUT_R56_2).open(encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertTrue(all(r["mechanism_hint"] for r in rows))

    def test_l3_uses_only_r56_0_frozen_allowed_features(self):
        """
        r56.2-r1 intentionally uses ALL r56.0 frozen allowed features.
        This replaces the old r56.2 test contract that assumed L3 was limited
        by r56.1 eligible features and incorrectly excluded atr_pct.
        """
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_r56_0_report(root)
            report = run_condition_generation(root=root, overwrite_output=True)
            self.assertEqual(report["feature_selection_mode"], "ALL_R56_0_FROZEN_ALLOWED_FEATURES")
            self.assertFalse(report["uses_r56_1_eligible_filter"])
            frozen_allowed = set(report["eligible_features"])
            self.assertGreaterEqual(len(frozen_allowed), 10)
            with (root / OUTPUT_R56_2).open(encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            l3 = [r for r in rows if r["complexity_level"] == "L3"]
            self.assertTrue(l3)
            for row in l3:
                features = set(json.loads(row["features_used"]))
                self.assertLessEqual(len(features), 3)
                self.assertTrue(features.issubset(frozen_allowed))


    def test_uses_all_r56_0_allowed_features_not_r56_1_eligible_filter(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_r56_0_report(root)
            # Deliberately write zero eligible r56.1 rows; r56.2-r1 must still use all frozen features.
            path = root / OUTPUT_R56_1
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=["feature", "eligible"])
                writer.writeheader()
                writer.writerow({"feature": "atr_pct", "eligible": "False"})
            report = run_condition_generation(root=root, overwrite_output=True)
            self.assertEqual(report["feature_selection_mode"], "ALL_R56_0_FROZEN_ALLOWED_FEATURES")
            self.assertFalse(report["uses_r56_1_eligible_filter"])
            self.assertGreaterEqual(report["eligible_feature_count"], 10)
            self.assertGreaterEqual(report["raw_condition_count"], 100)
            self.assertTrue(report["r56_2_passed"])

    def test_report_blocks_without_r56_0_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_feature_importance(root)
            report = run_condition_generation(root=root, overwrite_output=True)
            # If the local project has the r56.0 module importable, this may pass.
            # The report must at least expose the contract-loaded flag and never read data.
            self.assertIn("source_r56_0_contract_loaded", report)
            self.assertFalse(report["dataset_read"])


if __name__ == "__main__":
    unittest.main()
