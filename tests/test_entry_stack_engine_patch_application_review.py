from __future__ import annotations

import csv
import json
import math
import tempfile
import unittest
from pathlib import Path

from research.entry_stack_engine_patch_application_review import (
    compute_repaired_entry_score,
    distribution_comparison,
    protected_z_score,
    run_default_entry_stack_engine_patch_application_review,
    run_entry_stack_engine_patch_application_review,
)
from tools.audit_step_r13_6_entry_stack_engine_patch_application import run_audit


class EntryStackEnginePatchApplicationReviewTests(unittest.TestCase):
    def test_protected_z_score_handles_zero_std(self):
        value = protected_z_score(1.0, 0.5, 0.0, epsilon=1e-6)
        self.assertTrue(math.isfinite(value))
        self.assertGreater(value, 0.0)

    def test_compute_repaired_entry_score_uses_components(self):
        row = {
            "entry_stack_score": "0.60",
            "momentum_score": "0.80",
            "liquidity_score": "0.70",
        }
        stats = {
            "momentum_score": (0.50, 0.10),
            "liquidity_score": (0.50, 0.10),
        }
        repaired, z, count, method = compute_repaired_entry_score(row, stats, {
            "epsilon": 1e-6,
            "soft_squeeze_limit": 3.0,
            "blend_original_weight": 0.35,
            "blend_repaired_weight": 0.65,
        })
        self.assertGreater(repaired, 0.60)
        self.assertEqual(count, 2)
        self.assertEqual(method, "COMPONENT_EPSILON_ZSCORE_SOFT_SQUEEZE_BLEND")

    def test_distribution_comparison_counts_above_threshold(self):
        comp = distribution_comparison("TEST", [0.60, 0.70, 0.80])
        self.assertEqual(comp.above_070_count, 2)
        self.assertAlmostEqual(comp.above_070_share_percent, 66.6666666667)

    def _write_source(self, root: Path) -> tuple[Path, Path, Path]:
        source = root / "source"
        patch = root / "patch"
        component = root / "component"
        source.mkdir()
        patch.mkdir()
        component.mkdir()

        rows = []
        for i in range(300):
            rows.append({
                "lifecycle_id": f"L{i}",
                "source_decision_id": f"D{i}",
                "symbol": "BTCUSDT",
                "timeframe": "1h",
                "market_state": "BREAKOUT_EXPANSION" if i % 2 == 0 else "RANGE_ROTATION",
                "entry_stack_score": str(0.60 + ((i % 23) - 11) * 0.001),
                "momentum_score": str(0.45 + (i % 100) * 0.004),
                "liquidity_score": str(0.55 + (i % 50) * 0.004),
                "volatility_score": str(0.45 + (i % 40) * 0.003),
            })
        with (source / "virtual_trader_full_lifecycle_replay_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

        (patch / "entry_stack_component_engine_patch_review_report.json").write_text(
            json.dumps({
                "next_engine_patch_application_review_required": True,
                "epsilon_protection_created": True,
                "soft_squeeze_formula_created": True,
            }),
            encoding="utf-8",
        )
        (patch / "entry_stack_engine_patch_plan.csv").write_text(
            "patch_id,patch_type,patch_status\nPATCH-1,ADD_EPSILON_PROTECTION,REVIEW_ONLY_NOT_APPLIED\n",
            encoding="utf-8",
        )
        (component / "composite_score_component_attribution_repair_report.json").write_text(
            json.dumps({
                "raw_feature_spread_repair_required": True,
                "clipping_repair_required": True,
            }),
            encoding="utf-8",
        )
        return source, patch, component

    def test_review_outputs_repaired_score_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, patch, component = self._write_source(root)
            report = run_entry_stack_engine_patch_application_review(
                source_dir=source,
                patch_review_dir=patch,
                component_attribution_dir=component,
                output_dir=root / "out",
                overwrite=True,
                config={
                    "target_min_std": 0.01,
                    "target_min_above_070_percent": 1.0,
                    "target_max_above_070_percent": 90.0,
                    "target_min_p90": 0.60,
                },
            )
            self.assertTrue(report["protected_z_score_formula_applied_review_only"])
            self.assertTrue(report["epsilon_protection_applied_review_only"])
            self.assertTrue(report["soft_squeeze_applied_review_only"])
            self.assertTrue(report["repaired_score_records_created"])
            self.assertTrue(report["distribution_comparison_created"])
            self.assertFalse(report["runtime_publish_allowed"])
            self.assertFalse(report["config_write_allowed"])
            self.assertFalse(report["paper_execution_enabled"])
            self.assertFalse(report["real_order_submitted"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_entry_stack_engine_patch_application_review))


if __name__ == "__main__":
    unittest.main()
