from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.entry_runtime_component_telemetry_patch_review import (
    REQUIRED_REAL_COMPONENTS,
    create_component_coverage,
    create_patch_application_plan,
    create_persisted_component_records,
    run_default_entry_runtime_component_telemetry_patch_review,
    run_entry_runtime_component_telemetry_patch_review,
)
from tools.audit_step_r13_10_entry_runtime_component_telemetry import run_audit


class EntryRuntimeComponentTelemetryPatchReviewTests(unittest.TestCase):
    def _lifecycle_row(self):
        row = {
            "lifecycle_id": "L1",
            "source_decision_id": "D1",
            "symbol": "BTCUSDT",
            "timeframe": "1h",
            "market_state": "RANGE",
            "entry_stack_score": "0.60",
        }
        for i, component in enumerate(REQUIRED_REAL_COMPONENTS):
            row[component] = str(0.50 + i * 0.01)
        return row

    def _telemetry_row(self):
        return {
            "lifecycle_id": "L1",
            "telemetry_momentum_score": "0.61",
            "telemetry_trend_score": "0.62",
            "telemetry_breakout_score": "0.63",
            "telemetry_volume_score": "0.64",
            "telemetry_liquidity_score": "0.65",
            "telemetry_volatility_score": "0.66",
            "telemetry_regime_score": "0.67",
            "telemetry_orderflow_proxy_score": "0.68",
            "telemetry_conviction_score": "0.69",
            "telemetry_risk_context_score": "0.70",
            "telemetry_rr_quality_score": "0.71",
            "telemetry_noise_penalty_score": "0.72",
        }

    def test_persisted_records_include_required_components(self):
        records = create_persisted_component_records([self._lifecycle_row()], [self._telemetry_row()])
        self.assertEqual(records[0].runtime_component_count, len(REQUIRED_REAL_COMPONENTS))
        self.assertEqual(records[0].component_source_mode, "REAL_RUNTIME_COMPONENT_COLUMN")
        self.assertFalse(records[0].final_score_only_record)

    def test_component_coverage_validates_complete_records(self):
        records = create_persisted_component_records([self._lifecycle_row(), self._lifecycle_row()], [self._telemetry_row()])
        coverage = create_component_coverage(records, {
            "minimum_component_coverage_percent": 100.0,
            "minimum_nonzero_component_std": 0.0,
        })
        self.assertEqual(len(coverage), len(REQUIRED_REAL_COMPONENTS))
        self.assertTrue(all(item.coverage_passed for item in coverage))

    def test_patch_application_plan_is_review_only(self):
        plan = create_patch_application_plan([], [{"patch_id": "P1"}])
        self.assertGreaterEqual(len(plan), 3)
        self.assertTrue(all(not item.runtime_publish_allowed for item in plan))
        self.assertTrue(all(not item.config_write_allowed for item in plan))

    def test_review_outputs_runtime_component_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            r13_9 = root / "r13_9"
            lifecycle = root / "lifecycle"
            telemetry = root / "telemetry"
            out = root / "out"
            r13_9.mkdir()
            lifecycle.mkdir()
            telemetry.mkdir()

            (r13_9 / "entry_engine_real_component_source_injection_report.json").write_text(
                json.dumps({
                    "entry_engine_component_source_decision": "ENTRY_ENGINE_REAL_COMPONENT_CONTRACT_READY_FOR_RUNTIME_PATCH_REVIEW",
                    "next_runtime_patch_review_required": True,
                }),
                encoding="utf-8",
            )
            (r13_9 / "entry_engine_real_component_patch_plan.csv").write_text(
                "patch_id,patch_type\nP1,ADD_ENTRY_COMPONENT_TELEMETRY_DATACLASS\n",
                encoding="utf-8",
            )

            rows = [self._lifecycle_row() for _ in range(120)]
            with (lifecycle / "virtual_trader_full_lifecycle_replay_records.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)

            telemetry_rows = [self._telemetry_row()]
            with (telemetry / "expanded_entry_stack_component_telemetry_records.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(telemetry_rows[0].keys()))
                writer.writeheader()
                writer.writerows(telemetry_rows)

            report = run_entry_runtime_component_telemetry_patch_review(
                r13_9_dir=r13_9,
                lifecycle_dir=lifecycle,
                telemetry_dir=telemetry,
                output_dir=out,
                overwrite=True,
                config={
                    "minimum_record_count": 100,
                    "minimum_writer_candidate_count": 0,
                    "minimum_component_coverage_percent": 100.0,
                    "minimum_nonzero_component_std": 0.0,
                },
            )
            self.assertTrue(report["runtime_component_review_records_created"])
            self.assertEqual(report["component_coverage_pass_count"], len(REQUIRED_REAL_COMPONENTS))
            self.assertEqual(report["real_runtime_component_record_count"], 120)
            self.assertFalse(report["runtime_publish_allowed"])
            self.assertFalse(report["config_write_allowed"])
            self.assertFalse(report["paper_execution_enabled"])
            self.assertFalse(report["real_order_submitted"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_entry_runtime_component_telemetry_patch_review))


if __name__ == "__main__":
    unittest.main()
