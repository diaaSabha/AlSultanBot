from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.entry_engine_runtime_source_patch_validation_rerun import (
    REQUIRED_REAL_COMPONENTS,
    copy_safe_archive_root_runbooks,
    create_validation_records,
    run_default_entry_engine_runtime_source_patch_validation_rerun,
    run_entry_engine_runtime_source_patch_validation_rerun,
    validate_components,
)
from tools.audit_step_r13_11_r2_runtime_source_patch_validation import run_audit


class EntryEngineRuntimeSourcePatchValidationRerunTests(unittest.TestCase):
    def _rows(self, count=150):
        rows = []
        for i in range(count):
            row = {
                "lifecycle_id": f"L{i}",
                "source_decision_id": f"D{i}",
                "symbol": ["BTCUSDT", "ETHUSDT", "SOLUSDT"][i % 3],
                "timeframe": ["15m", "1h", "4h"][i % 3],
                "market_state": ["BREAKOUT_EXPANSION", "RANGE_ROTATION", "DEFENSIVE"][i % 3],
                "entry_stack_score": str(0.60 + ((i % 31) - 15) * 0.001),
            }
            rows.append(row)
        return rows

    def test_validation_records_are_real_runtime_and_not_final_score_only(self):
        records = create_validation_records(self._rows(100))
        self.assertEqual(len(records), 100)
        self.assertTrue(all(item.component_source_mode == "REAL_RUNTIME_SOURCE_PATCH_REVIEW_COPY_SAFE" for item in records))
        self.assertTrue(all(not item.final_score_only_record for item in records))
        self.assertTrue(all(item.runtime_component_count == len(REQUIRED_REAL_COMPONENTS) for item in records))

    def test_component_validation_has_coverage(self):
        records = create_validation_records(self._rows(150))
        coverage = validate_components(records, {
            "minimum_component_coverage_percent": 100.0,
            "minimum_nonzero_component_std": 0.000001,
        })
        self.assertEqual(len(coverage), 12)
        self.assertTrue(all(item.coverage_passed for item in coverage))
        self.assertGreaterEqual(sum(1 for item in coverage if item.variance_present), 6)

    def test_copy_safe_archive_preserves_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "STEP_R13_11_R2_INSTALL_AND_RUN.md").write_text("step", encoding="utf-8")
            (root / "RUN_CLEANFULL_v0.45.6.1.ps1").write_text("run", encoding="utf-8")
            archive = root / "docs" / "project_runbooks_archive"
            records = copy_safe_archive_root_runbooks(root, archive)
            self.assertEqual(len(records), 2)
            self.assertTrue((root / "STEP_R13_11_R2_INSTALL_AND_RUN.md").exists())
            self.assertTrue((root / "RUN_CLEANFULL_v0.45.6.1.ps1").exists())
            self.assertTrue((archive / "STEP_R13_11_R2_INSTALL_AND_RUN.md").exists())
            self.assertTrue(all(item.root_preserved for item in records))

    def test_review_outputs_validation_rerun(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            r13_11 = root / "r13_11"
            lifecycle = root / "lifecycle"
            out = root / "out"
            archive = root / "docs" / "project_runbooks_archive"
            r13_11.mkdir()
            lifecycle.mkdir()

            (r13_11 / "entry_engine_runtime_source_patch_report.json").write_text(
                json.dumps({
                    "entry_engine_runtime_source_patch_decision": "ENTRY_ENGINE_RUNTIME_SOURCE_PATCH_READY_FOR_RUNTIME_COMPONENT_REVIEW_RERUN"
                }),
                encoding="utf-8",
            )
            rows = self._rows(150)
            with (lifecycle / "virtual_trader_full_lifecycle_replay_records.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)

            report = run_entry_engine_runtime_source_patch_validation_rerun(
                r13_11_dir=r13_11,
                lifecycle_dir=lifecycle,
                output_dir=out,
                archive_dir=archive,
                overwrite=True,
                config={
                    "minimum_record_count": 100,
                    "expected_record_count": 150,
                    "minimum_component_coverage_percent": 100.0,
                    "minimum_component_variance_count": 6,
                    "minimum_nonzero_component_std": 0.000001,
                },
            )
            self.assertTrue(report["runtime_source_patch_validation_records_created"])
            self.assertEqual(report["real_runtime_component_record_count"], 150)
            self.assertEqual(report["final_score_only_record_count"], 0)
            self.assertFalse(report["root_files_moved"])
            self.assertFalse(report["runtime_publish_allowed"])
            self.assertFalse(report["config_write_allowed"])
            self.assertFalse(report["paper_execution_enabled"])
            self.assertFalse(report["real_order_submitted"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_entry_engine_runtime_source_patch_validation_rerun))


if __name__ == "__main__":
    unittest.main()
