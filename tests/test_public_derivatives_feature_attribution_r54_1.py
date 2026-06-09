import csv
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from research.public_derivatives_history_coverage_remediation_r54_0a import run_offline_fixture
from research.public_derivatives_feature_attribution_r54_1 import (
    build_attribution_rows,
    build_directional_samples,
    load_source_dataset,
    run_public_derivatives_feature_attribution,
)


class R54_1PublicDerivativesFeatureAttributionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="r54_1_test_"))
        self.source_dir = self.tmp / "r54_0a_source"
        self.output_dir = self.tmp / "r54_1_out"
        run_offline_fixture(output_dir=self.source_dir)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_build_directional_samples_preserves_labels(self):
        rows = load_source_dataset(self.source_dir)
        samples = build_directional_samples(rows)
        self.assertEqual(len(samples), len(rows) * 2)
        self.assertTrue(any(s.direction == "LONG" for s in samples))
        self.assertTrue(any(s.direction == "SHORT" for s in samples))
        self.assertTrue(all(s.split in {"TRAIN", "HOLDOUT"} for s in samples))
        self.assertTrue(all(s.all_derivatives_available for s in samples))

    def test_attribution_rows_created_without_activation(self):
        rows = load_source_dataset(self.source_dir)
        samples = build_directional_samples(rows)
        attr = build_attribution_rows(samples, min_group_samples=20)
        self.assertGreater(len(attr), 0)
        self.assertTrue(any(r.condition_family == "funding_extreme_flag" for r in attr))
        self.assertTrue(any(r.condition_family == "derivative_contrarian_setup" for r in attr))

    def test_run_creates_contract_outputs(self):
        report = run_public_derivatives_feature_attribution(
            source_dir=self.source_dir,
            output_dir=self.output_dir,
            min_group_samples=20,
        )
        self.assertEqual(report.r54_1_status, "PUBLIC_DERIVATIVES_FEATURE_ATTRIBUTION_COMPLETED")
        self.assertTrue(report.derivative_attribution_contract_passed)
        self.assertFalse(report.paper_start_allowed)
        self.assertFalse(report.real_order_created)
        self.assertFalse(report.runtime_parameters_published)
        self.assertGreater(report.directional_sample_count, 12000)
        self.assertTrue((self.output_dir / "r54_1_public_derivatives_feature_attribution_report.json").exists())
        self.assertTrue((self.output_dir / "r54_1_derivative_feature_attribution.csv").exists())
        saved = json.loads((self.output_dir / "r54_1_public_derivatives_feature_attribution_report.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["next_step_allowed"], "R54_2_PUBLIC_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_TRAIN_ONLY_NO_ACTIVATION")


if __name__ == "__main__":
    unittest.main()
