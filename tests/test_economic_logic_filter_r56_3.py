import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.economic_logic_filter_r56_3 import (
    APPROVED_MECHANISMS,
    INPUT_R56_2,
    OUTPUT_R56_3,
    REJECTED_R56_3,
    REPORT_R56_3,
    apply_economic_filter,
    passes_economic_filter,
    run_economic_logic_filter,
)


def _condition(idx=1, mechanism="CROWDING_REVERSAL", feature_count=2, direction_allowed=True):
    return {
        "condition_id": f"R56_C_{idx:05d}_SHORT",
        "features_used": ["bybit_funding_z", "bybit_ls_ratio"][:feature_count],
        "bucket_ids": ["FUNDING_EXTREME_LONG", "LS_CROWDED_LONG"][:feature_count],
        "direction": "SHORT",
        "mechanism_hint": mechanism,
        "economic_rationale": "Extreme funding plus crowded longs implies forced unwind SHORT.",
        "feature_count": feature_count,
        "complexity_level": f"L{min(feature_count, 3)}",
        "direction_allowed": direction_allowed,
        "condition_hash": f"sha256:{idx:064x}"[-71:],
    }


def _write_raw_conditions(root, count=60):
    path = root / INPUT_R56_2
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "condition_id", "features_used", "bucket_ids", "direction", "mechanism_hint",
        "economic_rationale", "feature_count", "complexity_level", "direction_allowed", "condition_hash"
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        mechanisms = sorted(APPROVED_MECHANISMS)
        for idx in range(1, count + 1):
            row = _condition(idx=idx, mechanism=mechanisms[idx % len(mechanisms)], feature_count=2)
            out = dict(row)
            out["features_used"] = json.dumps(out["features_used"])
            out["bucket_ids"] = json.dumps(out["bucket_ids"])
            writer.writerow(out)


class EconomicLogicFilterR563Tests(unittest.TestCase):
    def test_unapproved_mechanism_is_rejected(self):
        passed, reason, rule = passes_economic_filter(_condition(mechanism="BLACK_BOX_ALPHA"))
        self.assertFalse(passed)
        self.assertEqual(rule, "R4_ECONOMIC_MECHANISM")
        self.assertIn("UNAPPROVED_MECHANISM", reason)

    def test_overcomplexity_rule_rejects_4plus_features(self):
        passed, reason, rule = passes_economic_filter(_condition(feature_count=4))
        self.assertFalse(passed)
        self.assertEqual(rule, "R1_COMPLEXITY")
        self.assertEqual(reason, "COMPLEXITY_EXCEEDS_3_FEATURES")

    def test_approved_mechanism_passes_filter(self):
        passed, reason, rule = passes_economic_filter(_condition(mechanism="CROWDING_REVERSAL"))
        self.assertTrue(passed)
        self.assertEqual(reason, "")
        self.assertEqual(rule, "")

    def test_direction_coherence_rejects_disallowed_direction(self):
        passed, reason, rule = passes_economic_filter(_condition(direction_allowed=False))
        self.assertFalse(passed)
        self.assertEqual(rule, "R5_DIRECTION_COHERENCE")
        self.assertEqual(reason, "DIRECTION_NOT_ALLOWED_BY_BUCKET_CONTRACT")

    def test_rejection_reason_documented_in_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_raw_conditions(root, count=55)
            path = root / INPUT_R56_2
            with path.open("a", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=[
                    "condition_id", "features_used", "bucket_ids", "direction", "mechanism_hint",
                    "economic_rationale", "feature_count", "complexity_level", "direction_allowed", "condition_hash"
                ])
                bad = _condition(idx=999, mechanism="BLACK_BOX_ALPHA")
                bad["features_used"] = json.dumps(bad["features_used"])
                bad["bucket_ids"] = json.dumps(bad["bucket_ids"])
                writer.writerow(bad)
            report = run_economic_logic_filter(root=root, overwrite_output=True)
            self.assertTrue(report["r56_3_passed"])
            with (root / REJECTED_R56_3).open("r", encoding="utf-8", newline="") as handle:
                rejected = list(csv.DictReader(handle))
            self.assertTrue(any("UNAPPROVED_MECHANISM" in row["rejection_reason"] for row in rejected))

    def test_holdout_untouched_and_no_data_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_raw_conditions(root, count=60)
            report = run_economic_logic_filter(root=root, overwrite_output=True)
            self.assertTrue(report["r56_3_passed"])
            self.assertFalse(report["dataset_read"])
            self.assertFalse(report["market_data_read"])
            self.assertFalse(report["holdout_used"])
            self.assertFalse(report["holdout_touched"])
            self.assertFalse(report["network_used"])

    def test_filtered_count_gate_requires_at_least_50(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_raw_conditions(root, count=49)
            report = run_economic_logic_filter(root=root, overwrite_output=True)
            self.assertFalse(report["r56_3_passed"])
            self.assertIn("FILTERED_CONDITION_COUNT_BELOW_50", report["blocker_summary"])

    def test_outputs_are_written_with_filtered_and_rejected_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_raw_conditions(root, count=60)
            report = run_economic_logic_filter(root=root, overwrite_output=True)
            self.assertTrue(report["filtered_output_created"])
            self.assertTrue(report["rejected_output_created"])
            self.assertTrue((root / OUTPUT_R56_3).exists())
            self.assertTrue((root / REJECTED_R56_3).exists())
            self.assertTrue((root / REPORT_R56_3).exists())

    def test_apply_filter_counts_rejections(self):
        raw = [_condition(idx=1), _condition(idx=2, mechanism="NOISE_PATTERN"), _condition(idx=3, feature_count=4)]
        filtered, rejected, counts = apply_economic_filter(raw)
        self.assertEqual(len(filtered), 1)
        self.assertEqual(len(rejected), 2)
        self.assertEqual(counts["UNAPPROVED_MECHANISM:NOISE_PATTERN"], 1)
        self.assertEqual(counts["COMPLEXITY_EXCEEDS_3_FEATURES"], 1)


if __name__ == "__main__":
    unittest.main()
