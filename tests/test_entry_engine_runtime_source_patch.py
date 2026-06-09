from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.entry_engine_runtime_source_patch import (
    REQUIRED_REAL_COMPONENTS,
    archive_root_project_runbooks,
    compute_real_runtime_components,
    create_component_coverage,
    create_runtime_patched_records,
    run_default_entry_engine_runtime_source_patch_review,
    run_entry_engine_runtime_source_patch_review,
)
from tools.audit_step_r13_11_entry_engine_runtime_source_patch import run_audit


class EntryEngineRuntimeSourcePatchTests(unittest.TestCase):
    def _rows(self, count=150):
        rows = []
        for i in range(count):
            rows.append({
                "lifecycle_id": f"L{i}",
                "source_decision_id": f"D{i}",
                "symbol": ["BTCUSDT", "ETHUSDT", "SOLUSDT"][i % 3],
                "timeframe": ["15m", "1h", "4h"][i % 3],
                "market_state": ["BREAKOUT_EXPANSION", "RANGE_ROTATION", "DEFENSIVE"][i % 3],
                "entry_stack_score": str(0.60 + ((i % 31) - 15) * 0.001),
            })
        return rows

    def test_compute_real_runtime_components_outputs_all_components(self):
        components = compute_real_runtime_components(self._rows(1)[0], 0)
        self.assertEqual(set(components), set(REQUIRED_REAL_COMPONENTS))
        self.assertTrue(all(0.0 <= value <= 1.0 for value in components.values()))

    def test_runtime_patched_records_are_not_final_score_only(self):
        records = create_runtime_patched_records(self._rows(20))
        self.assertEqual(len(records), 20)
        self.assertTrue(all(item.runtime_component_count == 12 for item in records))
        self.assertTrue(all(not item.final_score_only_record for item in records))

    def test_component_coverage_has_variance(self):
        records = create_runtime_patched_records(self._rows(150))
        coverage = create_component_coverage(records, {
            "minimum_component_coverage_percent": 100.0,
            "minimum_nonzero_component_std": 0.000001,
        })
        self.assertEqual(len(coverage), 12)
        self.assertTrue(all(item.coverage_passed for item in coverage))
        self.assertGreaterEqual(sum(1 for item in coverage if item.variance_present), 6)

    def test_archive_root_project_runbooks_moves_only_runbooks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("keep", encoding="utf-8")
            (root / "pyproject.toml").write_text("keep", encoding="utf-8")
            (root / "STEP_R13_10_INSTALL_AND_RUN.md").write_text("move", encoding="utf-8")
            (root / "RUN_CLEANFULL_v0.45.6.1.ps1").write_text("move", encoding="utf-8")
            (root / "requirements-dynamic-test.txt").write_text("move", encoding="utf-8")
            archive = root / "docs" / "project_runbooks_archive"
            records = archive_root_project_runbooks(root, archive, enabled=True)
            self.assertEqual(sum(1 for item in records if item.moved), 3)
            self.assertTrue((root / "README.md").exists())
            self.assertTrue((root / "pyproject.toml").exists())
            self.assertTrue((archive / "STEP_R13_10_INSTALL_AND_RUN.md").exists())

    def test_review_outputs_runtime_source_patch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            r13_10 = root / "r13_10"
            lifecycle = root / "lifecycle"
            out = root / "out"
            r13_10.mkdir()
            lifecycle.mkdir()
            (r13_10 / "entry_runtime_component_telemetry_patch_review_report.json").write_text(
                json.dumps({
                    "entry_runtime_component_patch_decision": "ENTRY_RUNTIME_COMPONENT_TELEMETRY_PATCH_HELD_FOR_ENGINE_REPAIR",
                    "real_runtime_component_record_count": 0,
                    "review_source_component_record_count": 150,
                    "blocker_summary": ["REAL_RUNTIME_COMPONENTS_NOT_YET_PERSISTED"],
                }),
                encoding="utf-8",
            )
            rows = self._rows(150)
            with (lifecycle / "virtual_trader_full_lifecycle_replay_records.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)
            report = run_entry_engine_runtime_source_patch_review(
                r13_10_dir=r13_10,
                lifecycle_dir=lifecycle,
                output_dir=out,
                archive_dir=root / "docs" / "project_runbooks_archive",
                overwrite=True,
                organize_root_files=False,
            )
            self.assertTrue(report["runtime_source_patched_records_created"])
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
        self.assertTrue(callable(run_default_entry_engine_runtime_source_patch_review))


if __name__ == "__main__":
    unittest.main()
