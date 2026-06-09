from __future__ import annotations

import json
import math
import tempfile
import unittest
from pathlib import Path

from research.entry_stack_component_engine_patch_review import (
    PatchPlanRecord,
    create_patch_plan,
    hard_clip_z_score,
    protected_z_score,
    run_default_entry_stack_component_engine_patch_review,
    run_entry_stack_component_engine_patch_review,
    soft_squeeze_z_score,
)
from tools.audit_step_r13_5_entry_stack_component_engine_patch import run_audit


class EntryStackComponentEnginePatchReviewTests(unittest.TestCase):
    def test_protected_z_score_adds_epsilon(self):
        value = protected_z_score(1.0, 0.5, 0.0, epsilon=1e-6)
        self.assertTrue(math.isfinite(value))
        self.assertGreater(value, 0)

    def test_soft_squeeze_preserves_order_without_hard_equalization(self):
        z1 = 3.0
        z2 = 5.0
        hard1 = hard_clip_z_score(z1, 2.5)
        hard2 = hard_clip_z_score(z2, 2.5)
        soft1 = soft_squeeze_z_score(z1, 3.0)
        soft2 = soft_squeeze_z_score(z2, 3.0)
        self.assertEqual(hard1, hard2)
        self.assertGreater(soft2, soft1)

    def test_patch_plan_records_are_review_only(self):
        plan = create_patch_plan([], [])
        self.assertEqual(plan, [])
        record = PatchPlanRecord(
            patch_id="PATCH-1",
            file_path="research/example.py",
            line_number=10,
            patch_type="ADD_EPSILON_PROTECTION",
            original_line="z=(x-m)/std",
            proposed_line="z=(x-m)/(std+1e-6)",
            patch_status="REVIEW_ONLY_NOT_APPLIED",
            runtime_publish_allowed=False,
            config_write_allowed=False,
        )
        self.assertFalse(record.runtime_publish_allowed)
        self.assertFalse(record.config_write_allowed)

    def test_review_outputs_patch_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            component_dir = root / "component"
            source_dir = root / "source"
            output_dir = root / "out"
            component_dir.mkdir()
            source_dir.mkdir()
            (component_dir / "composite_score_component_attribution_repair_report.json").write_text(
                json.dumps({
                    "next_engine_patch_review_required": True,
                    "raw_feature_spread_repair_required": True,
                    "clipping_repair_required": True,
                }),
                encoding="utf-8",
            )
            (component_dir / "component_repair_recommendations.csv").write_text(
                "component_name,source_column,recommended_action\nMOMENTUM,momentum_score,RAW_FEATURE_SPREAD_GAIN\n",
                encoding="utf-8",
            )
            report = run_entry_stack_component_engine_patch_review(
                component_attribution_dir=component_dir,
                source_dir=source_dir,
                output_dir=output_dir,
                overwrite=True,
            )
            self.assertTrue(report["protected_z_score_formula_created"])
            self.assertTrue(report["epsilon_protection_created"])
            self.assertTrue(report["soft_squeeze_formula_created"])
            self.assertTrue(report["soft_squeeze_simulation_created"])
            self.assertTrue(report["review_only_patch_not_applied"])
            self.assertFalse(report["runtime_publish_allowed"])
            self.assertFalse(report["config_write_allowed"])
            self.assertFalse(report["paper_execution_enabled"])
            self.assertFalse(report["real_order_submitted"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_entry_stack_component_engine_patch_review))


if __name__ == "__main__":
    unittest.main()
