from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.exit_repair_lifecycle_shadow_attribution_repair_drilldown import (
    run_default_exit_repair_lifecycle_shadow_attribution_repair_drilldown,
    run_exit_repair_lifecycle_shadow_attribution_repair_drilldown,
)
from tools.audit_step_r13_32_r1_attribution_repair_drilldown import run_audit


class ExitRepairLifecycleShadowAttributionRepairDrilldownTests(unittest.TestCase):
    def _write_source(self, root: Path):
        lifecycle = root / "lifecycle"
        obs = root / "obs"
        lifecycle.mkdir()
        obs.mkdir()
        (lifecycle / "exit_repair_paper_lifecycle_shadow_evaluation_report.json").write_text(json.dumps({
            "exit_repair_paper_lifecycle_shadow_evaluation_decision": "EXIT_REPAIR_PAPER_LIFECYCLE_SHADOW_EVALUATION_HELD_FOR_SOURCE_OR_EDGE_REPAIR",
            "positive_attribution_bucket_share_percent": 56.25,
            "false_improvement_count": 36,
            "false_improvement_percent": 30.0,
        }), encoding="utf-8")
        (obs / "exit_repair_observation_only_integration_report.json").write_text(json.dumps({
            "exit_repair_observation_only_integration_decision": "EXIT_REPAIR_OBSERVATION_ONLY_INTEGRATION_READY_FOR_PAPER_LIFECYCLE_SHADOW_EVALUATION_MEGA_PACK",
        }), encoding="utf-8")

        records = []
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
                "repaired_shadow_net_bps": str(repaired / 400.0 * 10000.0),
                "shadow_delta_net_bps": "6.25",
                "false_improvement_flag": str(false_flag),
            })
        with (lifecycle / "exit_repair_lifecycle_shadow_evaluation_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(records[0].keys()))
            writer.writeheader()
            writer.writerows(records)

        buckets = []
        for i in range(16):
            passed = i < 9
            buckets.append({
                "dimension_name": "symbol" if i < 4 else "market_state",
                "dimension_value": f"BUCKET_{i}",
                "record_count": "10",
                "original_net_pnl_usd": "-1.0",
                "repaired_shadow_net_pnl_usd": "1.0" if passed else "-0.5",
                "delta_net_pnl_usd": "2.0" if passed else "0.5",
                "repaired_average_bps": "5.0" if passed else "-1.0",
                "delta_average_bps": "6.0",
                "positive_delta_share_percent": "100.0",
                "false_improvement_percent": "0.0" if passed else "50.0",
                "attribution_passed": str(passed),
            })
        with (lifecycle / "exit_repair_lifecycle_shadow_attribution.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(buckets[0].keys()))
            writer.writeheader()
            writer.writerows(buckets)
        return lifecycle, obs

    def test_attribution_repair_passes_with_lifecycle_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lifecycle, obs = self._write_source(root)
            report = run_exit_repair_lifecycle_shadow_attribution_repair_drilldown(
                lifecycle_dir=lifecycle,
                observation_dir=obs,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["exit_repair_lifecycle_shadow_attribution_repair_passed"], report)
            self.assertEqual(report["target_candidate_id"], "COMBINED_BALANCED_BREATHING_ROOM")
            self.assertEqual(report["source_lifecycle_record_count"], 120)
            self.assertEqual(report["false_improvement_drilldown_count"], 36)
            self.assertEqual(report["failed_attribution_bucket_count"], 7)
            self.assertEqual(report["fail_reason_coverage_percent"], 100.0)
            self.assertEqual(report["attribution_explainability_percent"], 100.0)
            self.assertTrue(report["next_lifecycle_shadow_rerun_allowed"])
            self.assertFalse(report["next_controlled_paper_mode_readiness_review_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_exit_repair_lifecycle_shadow_attribution_repair_drilldown(
                lifecycle_dir=root / "missing_lifecycle",
                observation_dir=root / "missing_obs",
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["exit_repair_lifecycle_shadow_attribution_repair_passed"])
            self.assertIn("SOURCE_LIFECYCLE_REPORT_MISSING", report["blocker_summary"])

    def test_no_runtime_or_order_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lifecycle, obs = self._write_source(root)
            report = run_exit_repair_lifecycle_shadow_attribution_repair_drilldown(
                lifecycle_dir=lifecycle,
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
            self.assertFalse(report["runtime_change_recommended_now"])
            self.assertFalse(report["controlled_paper_readiness_recommended_now"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_exit_repair_lifecycle_shadow_attribution_repair_drilldown))


if __name__ == "__main__":
    unittest.main()
