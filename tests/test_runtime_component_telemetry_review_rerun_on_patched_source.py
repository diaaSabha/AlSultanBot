from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.runtime_component_telemetry_review_rerun_on_patched_source import (
    REQUIRED_REAL_COMPONENTS,
    create_gate_records,
    normalize_runtime_telemetry_records,
    run_default_runtime_component_telemetry_review_rerun_on_patched_source,
    run_runtime_component_telemetry_review_rerun_on_patched_source,
    validate_component_coverage,
)
from tools.audit_step_r13_10_r1_runtime_component_telemetry_rerun import run_audit


class RuntimeComponentTelemetryReviewRerunTests(unittest.TestCase):
    def _rows(self, count=150):
        rows = []
        for i in range(count):
            row = {
                "lifecycle_id": f"L{i}",
                "source_decision_id": f"D{i}",
                "symbol": "BTCUSDT",
                "timeframe": "1h",
                "market_state": "BREAKOUT_EXPANSION",
                "entry_stack_score": str(0.60 + ((i % 31) - 15) * 0.001),
                "runtime_component_contract_version": "0.45.6.33-r13.11-r2",
                "runtime_component_count": "12",
                "component_source_mode": "REAL_RUNTIME_SOURCE_PATCH_REVIEW_COPY_SAFE",
                "final_score_only_record": "False",
            }
            for j, component in enumerate(REQUIRED_REAL_COMPONENTS):
                row[component] = str(0.42 + ((i + j * 7) % 100) * 0.005)
            rows.append(row)
        return rows

    def test_normalize_records_blocks_final_score_only(self):
        rows = self._rows(2)
        records = normalize_runtime_telemetry_records(rows)
        self.assertEqual(len(records), 2)
        self.assertTrue(all(not item.final_score_only_record for item in records))
        self.assertTrue(all(item.runtime_component_count == 12 for item in records))

    def test_gate_records_pass_for_patched_records(self):
        records = normalize_runtime_telemetry_records(self._rows(150))
        coverage = validate_component_coverage(records, {
            "minimum_component_coverage_percent": 100.0,
            "minimum_nonzero_component_std": 0.000001,
        })
        gates = create_gate_records(records, coverage, {
            "minimum_record_count": 100,
            "expected_record_count": 150,
            "minimum_component_variance_count": 6,
            "minimum_component_coverage_percent": 100.0,
        })
        self.assertTrue(all(gate.passed for gate in gates), gates)

    def test_review_outputs_ready_for_attribution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "r13_11_r2"
            out = root / "out"
            source.mkdir()

            rows = self._rows(150)
            with (source / "runtime_source_patch_validation_records.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)

            (source / "entry_engine_runtime_source_patch_validation_rerun_report.json").write_text(
                json.dumps({
                    "entry_engine_runtime_source_patch_validation_decision": "ENTRY_ENGINE_RUNTIME_SOURCE_PATCH_VALIDATION_READY_FOR_R13_10_RERUN",
                    "next_r13_10_rerun_required": True,
                }),
                encoding="utf-8",
            )

            report = run_runtime_component_telemetry_review_rerun_on_patched_source(
                r13_11_r2_dir=source,
                output_dir=out,
                overwrite=True,
                config={
                    "expected_record_count": 150,
                    "minimum_record_count": 100,
                    "minimum_component_coverage_percent": 100.0,
                    "minimum_component_variance_count": 6,
                    "minimum_nonzero_component_std": 0.000001,
                },
            )
            self.assertTrue(report["runtime_component_telemetry_rerun_passed"])
            self.assertTrue(report["next_r13_4_attribution_rerun_required"])
            self.assertTrue(report["next_r13_8_calibration_rerun_required"])
            self.assertEqual(report["real_runtime_component_record_count"], 150)
            self.assertEqual(report["final_score_only_record_count"], 0)
            self.assertFalse(report["runtime_publish_allowed"])
            self.assertFalse(report["config_write_allowed"])
            self.assertFalse(report["paper_execution_enabled"])
            self.assertFalse(report["real_order_submitted"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_runtime_component_telemetry_review_rerun_on_patched_source))


if __name__ == "__main__":
    unittest.main()
