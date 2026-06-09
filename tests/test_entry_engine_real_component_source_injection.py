from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.entry_engine_real_component_source_injection import (
    REQUIRED_REAL_COMPONENTS,
    build_component_contract,
    create_patch_plan,
    create_runtime_schema_preview,
    run_default_entry_engine_real_component_source_injection_review,
    run_entry_engine_real_component_source_injection_review,
)
from tools.audit_step_r13_9_entry_engine_real_component_source import run_audit


class EntryEngineRealComponentSourceInjectionTests(unittest.TestCase):
    def test_component_contract_contains_required_fields(self):
        contract = build_component_contract()
        names = {item.field_name for item in contract}
        self.assertEqual(set(REQUIRED_REAL_COMPONENTS), names)
        self.assertTrue(all(item.required for item in contract))

    def test_patch_plan_created_for_missing_components(self):
        plan = create_patch_plan([], build_component_contract())
        self.assertGreaterEqual(len(plan), len(REQUIRED_REAL_COMPONENTS))
        self.assertTrue(all(not item.runtime_publish_allowed for item in plan))
        self.assertTrue(all(not item.config_write_allowed for item in plan))

    def test_runtime_schema_preview_uses_real_contract_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rows = [{
                "lifecycle_id": "L1",
                "source_decision_id": "D1",
                "symbol": "BTCUSDT",
                "timeframe": "1h",
                "market_state": "RANGE",
                "entry_stack_score": "0.60",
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
            }]
            with (root / "expanded_entry_stack_component_telemetry_records.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)
            preview = create_runtime_schema_preview(root)
            self.assertEqual(preview[0].component_count, len(REQUIRED_REAL_COMPONENTS))
            self.assertAlmostEqual(preview[0].momentum_score, 0.61)

    def test_review_outputs_contract_and_patch_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            r13_7 = root / "r13_7"
            r13_8 = root / "r13_8"
            out = root / "out"
            r13_7.mkdir()
            r13_8.mkdir()
            rows = [{
                "lifecycle_id": "L1",
                "source_decision_id": "D1",
                "symbol": "BTCUSDT",
                "timeframe": "1h",
                "market_state": "RANGE",
                "entry_stack_score": "0.60",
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
            }]
            with (r13_7 / "expanded_entry_stack_component_telemetry_records.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)
            (r13_7 / "entry_stack_component_telemetry_expansion_report.json").write_text(
                json.dumps({"derived_review_only_component_count": 12}),
                encoding="utf-8",
            )
            (r13_8 / "expanded_telemetry_component_calibration_rerun_report.json").write_text(
                json.dumps({
                    "expanded_telemetry_calibration_decision": "EXPANDED_TELEMETRY_CALIBRATION_HELD_FOR_ENGINE_REPAIR",
                    "next_engine_real_component_source_required": True,
                }),
                encoding="utf-8",
            )
            report = run_entry_engine_real_component_source_injection_review(
                r13_8_dir=r13_8,
                r13_7_dir=r13_7,
                output_dir=out,
                overwrite=True,
            )
            self.assertTrue(report["runtime_component_contract_created"])
            self.assertTrue(report["real_component_patch_plan_created"])
            self.assertTrue(report["runtime_telemetry_schema_preview_created"])
            self.assertFalse(report["runtime_publish_allowed"])
            self.assertFalse(report["config_write_allowed"])
            self.assertFalse(report["paper_execution_enabled"])
            self.assertFalse(report["real_order_submitted"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_entry_engine_real_component_source_injection_review))


if __name__ == "__main__":
    unittest.main()
