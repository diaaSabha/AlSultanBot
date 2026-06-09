from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.real_runtime_component_attribution_rerun import (
    REQUIRED_REAL_COMPONENTS,
    build_component_attribution,
    build_pair_correlations,
    run_default_real_runtime_component_attribution_rerun,
    run_real_runtime_component_attribution_rerun,
)
from tools.audit_step_r13_4_r1_real_runtime_component_attribution import run_audit


class RealRuntimeComponentAttributionRerunTests(unittest.TestCase):
    def _rows(self, count=150):
        rows = []
        for i in range(count):
            score = 0.4 + (i % 100) * 0.004
            row = {
                "lifecycle_id": f"L{i}",
                "source_decision_id": f"D{i}",
                "entry_stack_score": str(score),
                "final_score_only_record": "False",
            }
            for j, component in enumerate(REQUIRED_REAL_COMPONENTS):
                row[component] = str(max(0.0, min(1.0, score * (0.7 + j * 0.02) + ((i + j) % 7) * 0.003)))
            rows.append(row)
        return rows

    def test_component_attribution_detects_signal_and_variance(self):
        attribution = build_component_attribution(self._rows(150), {
            "minimum_component_coverage_percent": 100.0,
            "minimum_nonzero_component_std": 0.000001,
            "minimum_abs_correlation_for_signal": 0.05,
        })
        self.assertEqual(len(attribution), 12)
        self.assertTrue(all(item.variance_present for item in attribution))
        self.assertGreaterEqual(sum(1 for item in attribution if item.attribution_signal_present), 1)

    def test_pair_correlation_detects_redundancy(self):
        pairs = build_pair_correlations(self._rows(150), {
            "maximum_component_pair_abs_correlation": 0.98,
        })
        self.assertEqual(len(pairs), 66)

    def test_review_outputs_ready_for_calibration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "r13_10_r1"
            out = root / "out"
            src.mkdir()
            rows = self._rows(150)
            with (src / "runtime_component_telemetry_review_records.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)
            (src / "runtime_component_telemetry_review_rerun_report.json").write_text(
                json.dumps({
                    "runtime_component_telemetry_rerun_decision": "RUNTIME_COMPONENT_TELEMETRY_REVIEW_READY_FOR_ATTRIBUTION_RERUN",
                    "next_r13_4_attribution_rerun_required": True,
                }),
                encoding="utf-8",
            )
            report = run_real_runtime_component_attribution_rerun(
                r13_10_r1_dir=src,
                output_dir=out,
                overwrite=True,
                config={
                    "expected_record_count": 150,
                    "minimum_record_count": 100,
                    "minimum_component_coverage_percent": 100.0,
                    "minimum_component_variance_count": 6,
                    "minimum_nonzero_component_std": 0.000001,
                    "minimum_abs_correlation_for_signal": 0.05,
                    "maximum_component_pair_abs_correlation": 1.01,
                    "maximum_noisy_component_share_percent": 100.0,
                },
            )
            self.assertTrue(report["attribution_records_created"])
            self.assertEqual(report["component_coverage_pass_count"], 12)
            self.assertEqual(report["final_score_only_record_count"], 0)
            self.assertFalse(report["runtime_publish_allowed"])
            self.assertFalse(report["config_write_allowed"])
            self.assertFalse(report["paper_execution_enabled"])
            self.assertFalse(report["real_order_submitted"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_real_runtime_component_attribution_rerun))


if __name__ == "__main__":
    unittest.main()
