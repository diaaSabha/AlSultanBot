from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.entry_stack_patch_calibration_repair_review import (
    build_component_mapping,
    compute_calibrated_score,
    run_calibration_grid,
    run_default_entry_stack_patch_calibration_repair_review,
    run_entry_stack_patch_calibration_repair_review,
)
from tools.audit_step_r13_6_r1_entry_stack_patch_calibration import run_audit


class EntryStackPatchCalibrationRepairReviewTests(unittest.TestCase):
    def test_component_mapping_uses_source_columns(self):
        rows = [{"momentum_score": "0.60", "liquidity_score": "0.70", "entry_stack_score": "0.60"}]
        stats = [
            {"component_name": "MOMENTUM", "source_column": "momentum_score", "low_variance_detected": "True", "clipping_detected": "False"},
            {"component_name": "MISSING", "source_column": "missing_score", "low_variance_detected": "False", "clipping_detected": "False"},
        ]
        mapping = build_component_mapping(rows, stats)
        self.assertEqual(sum(1 for item in mapping if item.mapped), 1)
        self.assertEqual(sum(1 for item in mapping if not item.mapped), 1)

    def test_calibrated_score_uses_mapped_components(self):
        row = {"entry_stack_score": "0.60", "momentum_score": "0.80", "liquidity_score": "0.70"}
        stats = {"momentum_score": (0.50, 0.10), "liquidity_score": (0.50, 0.10)}
        score, count = compute_calibrated_score(
            row,
            stats,
            gain=0.65,
            repaired_weight=0.25,
            config={"epsilon": 1e-6, "soft_squeeze_limit": 3.0},
        )
        self.assertEqual(count, 2)
        self.assertGreater(score, 0.60)

    def test_gain_control_grid_selects_candidate(self):
        rows = []
        for i in range(500):
            rows.append({
                "entry_stack_score": str(0.60 + ((i % 23) - 11) * 0.001),
                "momentum_score": str(0.45 + (i % 100) * 0.004),
                "liquidity_score": str(0.55 + (i % 50) * 0.004),
            })
        stats = {
            "momentum_score": (0.65, 0.11),
            "liquidity_score": (0.65, 0.06),
        }
        grid, selected = run_calibration_grid(rows, stats, {
            "epsilon": 1e-6,
            "soft_squeeze_limit": 3.0,
            "target_min_above_070_percent": 1.0,
            "target_max_above_070_percent": 20.0,
            "target_hard_max_above_070_percent": 30.0,
            "target_min_std": 0.01,
            "target_max_std": 0.20,
            "target_min_p90": 0.60,
            "target_max_p90": 0.90,
        })
        self.assertTrue(grid)
        self.assertIsNotNone(selected)

    def _write_source(self, root: Path) -> tuple[Path, Path, Path]:
        source = root / "source"
        patch_app = root / "patch_app"
        component = root / "component"
        source.mkdir()
        patch_app.mkdir()
        component.mkdir()

        rows = []
        for i in range(500):
            rows.append({
                "lifecycle_id": f"L{i}",
                "source_decision_id": f"D{i}",
                "symbol": "BTCUSDT",
                "timeframe": "1h",
                "market_state": "BREAKOUT_EXPANSION" if i % 2 == 0 else "RANGE_ROTATION",
                "entry_stack_score": str(0.60 + ((i % 23) - 11) * 0.001),
                "momentum_score": str(0.45 + (i % 100) * 0.004),
                "liquidity_score": str(0.55 + (i % 50) * 0.004),
            })
        with (source / "virtual_trader_full_lifecycle_replay_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

        (patch_app / "entry_stack_engine_patch_application_review_report.json").write_text(
            json.dumps({"entry_stack_patch_application_decision": "ENTRY_STACK_ENGINE_PATCH_APPLICATION_HELD_FOR_REPAIR"}),
            encoding="utf-8",
        )
        (component / "composite_score_component_attribution_repair_report.json").write_text(
            json.dumps({"component_score_column_count": 2, "raw_feature_spread_repair_required": True}),
            encoding="utf-8",
        )
        with (component / "component_distribution_stats.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=[
                "component_name", "source_column", "low_variance_detected", "clipping_detected"
            ])
            writer.writeheader()
            writer.writerow({"component_name": "MOMENTUM", "source_column": "momentum_score", "low_variance_detected": "True", "clipping_detected": "False"})
            writer.writerow({"component_name": "LIQUIDITY", "source_column": "liquidity_score", "low_variance_detected": "False", "clipping_detected": "True"})
        return source, patch_app, component

    def test_review_outputs_gain_control_calibration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, patch_app, component = self._write_source(root)
            report = run_entry_stack_patch_calibration_repair_review(
                source_dir=source,
                patch_application_dir=patch_app,
                component_attribution_dir=component,
                output_dir=root / "out",
                overwrite=True,
                config={
                    "target_min_above_070_percent": 1.0,
                    "target_max_above_070_percent": 30.0,
                    "target_hard_max_above_070_percent": 40.0,
                    "target_min_std": 0.01,
                    "target_max_std": 0.20,
                    "target_min_p90": 0.60,
                    "target_max_p90": 0.90,
                },
            )
            self.assertTrue(report["component_mapping_review_created"])
            self.assertGreater(report["mapped_component_count"], 0)
            self.assertTrue(report["component_count_positive"])
            self.assertTrue(report["gain_control_grid_created"])
            self.assertTrue(report["selected_gain_control_calibration_created"])
            self.assertTrue(report["calibrated_score_records_created"])
            self.assertFalse(report["runtime_publish_allowed"])
            self.assertFalse(report["config_write_allowed"])
            self.assertFalse(report["paper_execution_enabled"])
            self.assertFalse(report["real_order_submitted"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_entry_stack_patch_calibration_repair_review))


if __name__ == "__main__":
    unittest.main()
