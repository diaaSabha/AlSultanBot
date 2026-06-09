from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.exit_repair_lifecycle_shadow_warning_separated_rerun import (
    run_default_exit_repair_lifecycle_shadow_warning_separated_rerun,
    run_exit_repair_lifecycle_shadow_warning_separated_rerun,
)
from tools.audit_step_r13_32_r2_warning_separated_rerun import run_audit


class ExitRepairLifecycleShadowWarningSeparatedRerunTests(unittest.TestCase):
    def _write_source(self, root: Path):
        lifecycle = root / "lifecycle"
        repair = root / "repair"
        obs = root / "obs"
        lifecycle.mkdir()
        repair.mkdir()
        obs.mkdir()

        (lifecycle / "exit_repair_paper_lifecycle_shadow_evaluation_report.json").write_text(json.dumps({
            "exit_repair_paper_lifecycle_shadow_evaluation_decision": "EXIT_REPAIR_PAPER_LIFECYCLE_SHADOW_EVALUATION_HELD_FOR_SOURCE_OR_EDGE_REPAIR",
        }), encoding="utf-8")
        (repair / "exit_repair_lifecycle_shadow_attribution_repair_report.json").write_text(json.dumps({
            "exit_repair_lifecycle_shadow_attribution_repair_decision": "EXIT_REPAIR_LIFECYCLE_SHADOW_ATTRIBUTION_REPAIR_READY_FOR_LIFECYCLE_SHADOW_RERUN",
        }), encoding="utf-8")
        (obs / "exit_repair_observation_only_integration_report.json").write_text(json.dumps({
            "exit_repair_observation_only_integration_decision": "EXIT_REPAIR_OBSERVATION_ONLY_INTEGRATION_READY_FOR_PAPER_LIFECYCLE_SHADOW_EVALUATION_MEGA_PACK",
        }), encoding="utf-8")

        records = []
        false_rows = []
        for i in range(120):
            false_flag = i < 36
            repaired = -0.10 if false_flag else 0.40
            original = repaired - 0.25
            records.append({
                "paper_exit_decision_id": f"EXIT-{i}",
                "symbol": ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"][i % 4],
                "timeframe": "15m" if i % 2 == 0 else "1h",
                "market_state": "BREAKOUT_EXPANSION" if i % 3 else "RANGE_MEAN_REVERSION",
                "target_candidate_id": "COMBINED_BALANCED_BREATHING_ROOM",
                "original_exit_net_pnl_usd": str(original),
                "repaired_shadow_net_pnl_usd": str(repaired),
                "shadow_delta_net_pnl_usd": "0.25",
                "original_exit_net_bps": str(original / 400.0 * 10000.0),
                "repaired_shadow_net_bps": str(repaired / 400.0 * 10000.0),
                "shadow_delta_net_bps": "6.25",
                "false_improvement_flag": str(false_flag),
            })
            if false_flag:
                false_rows.append({
                    "paper_exit_decision_id": f"EXIT-{i}",
                    "failure_family": "IMPROVED_BUT_STILL_NEGATIVE_AFTER_COSTS",
                })
        with (lifecycle / "exit_repair_lifecycle_shadow_evaluation_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(records[0].keys()))
            writer.writeheader()
            writer.writerows(records)
        with (lifecycle / "exit_repair_lifecycle_shadow_attribution.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["dimension_name", "dimension_value", "attribution_passed"])
            writer.writeheader()
            writer.writerows([{"dimension_name": "symbol", "dimension_value": "BTCUSDT", "attribution_passed": "True"}])
        with (repair / "exit_repair_false_improvement_drilldown.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(false_rows[0].keys()))
            writer.writeheader()
            writer.writerows(false_rows)
        return lifecycle, repair, obs

    def test_warning_separated_rerun_passes_with_repair_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lifecycle, repair, obs = self._write_source(root)
            report = run_exit_repair_lifecycle_shadow_warning_separated_rerun(
                lifecycle_dir=lifecycle,
                repair_dir=repair,
                observation_dir=obs,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["exit_repair_lifecycle_shadow_warning_separated_rerun_passed"], report)
            self.assertEqual(report["target_candidate_id"], "COMBINED_BALANCED_BREATHING_ROOM")
            self.assertEqual(report["warning_separated_record_count"], 120)
            self.assertEqual(report["pass_evidence_count"], 84)
            self.assertEqual(report["warning_evidence_count"], 36)
            self.assertEqual(report["blocked_evidence_count"], 0)
            self.assertEqual(report["false_improvement_count"], 36)
            self.assertEqual(report["false_improvement_percent"], 30.0)
            self.assertEqual(report["positive_delta_share_percent"], 100.0)
            self.assertTrue(report["next_controlled_paper_mode_readiness_review_allowed"])
            self.assertFalse(report["next_runtime_exit_logic_change_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_exit_repair_lifecycle_shadow_warning_separated_rerun(
                lifecycle_dir=root / "missing_lifecycle",
                repair_dir=root / "missing_repair",
                observation_dir=root / "missing_obs",
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["exit_repair_lifecycle_shadow_warning_separated_rerun_passed"])
            self.assertIn("SOURCE_LIFECYCLE_REPORT_MISSING", report["blocker_summary"])

    def test_no_runtime_or_order_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lifecycle, repair, obs = self._write_source(root)
            report = run_exit_repair_lifecycle_shadow_warning_separated_rerun(
                lifecycle_dir=lifecycle,
                repair_dir=repair,
                observation_dir=obs,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["threshold_lowering_applied"])
            self.assertFalse(report["paper_close_order_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["runtime_publish_allowed"])
            self.assertFalse(report["config_write_allowed"])
            self.assertFalse(report["runtime_exit_logic_change_applied"])
            self.assertFalse(report["parameter_change_applied"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_exit_repair_lifecycle_shadow_warning_separated_rerun))


if __name__ == "__main__":
    unittest.main()
