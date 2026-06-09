from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.expanded_telemetry_component_calibration_rerun import (
    compute_expanded_calibrated_score,
    create_expanded_component_attribution,
    run_default_expanded_telemetry_component_calibration_rerun,
    run_expanded_calibration_grid,
    run_expanded_telemetry_component_calibration_rerun,
)
from tools.audit_step_r13_8_expanded_telemetry_calibration import run_audit


def _rows(count=500):
    rows = []
    cols = [
        "telemetry_momentum_score", "telemetry_trend_score", "telemetry_breakout_score",
        "telemetry_volume_score", "telemetry_liquidity_score", "telemetry_volatility_score",
        "telemetry_regime_score", "telemetry_orderflow_proxy_score", "telemetry_conviction_score",
        "telemetry_risk_context_score", "telemetry_rr_quality_score", "telemetry_noise_penalty_score",
    ]
    for i in range(count):
        row = {
            "lifecycle_id": f"L{i}",
            "source_decision_id": f"D{i}",
            "symbol": "BTCUSDT",
            "timeframe": "1h",
            "market_state": "BREAKOUT_EXPANSION" if i % 2 == 0 else "RANGE_ROTATION",
            "entry_stack_score": str(0.60 + ((i % 29) - 14) * 0.001),
        }
        for j, col in enumerate(cols):
            row[col] = str(0.38 + ((i + j * 9) % 100) * 0.005)
        rows.append(row)
    return rows


class ExpandedTelemetryComponentCalibrationRerunTests(unittest.TestCase):
    def test_component_attribution_uses_expanded_telemetry(self):
        attribution = create_expanded_component_attribution(_rows(100), {
            "target_min_std": 0.02,
        })
        self.assertGreaterEqual(len(attribution), 8)
        self.assertTrue(any(item.healthy_variance for item in attribution))

    def test_expanded_calibrated_score_uses_components(self):
        rows = _rows(100)
        attribution = create_expanded_component_attribution(rows, {"target_min_std": 0.02})
        stats = {
            item.component_column: (item.mean_value, max(item.std_value, 1e-6), item.component_weight)
            for item in attribution
        }
        score, count = compute_expanded_calibrated_score(
            rows[-1],
            stats,
            gain=1.0,
            repaired_weight=0.35,
            config={"epsilon": 1e-6, "soft_squeeze_limit": 3.0},
        )
        self.assertGreater(count, 8)
        self.assertGreaterEqual(score, 0.0)
        self.assertLessEqual(score, 1.0)

    def test_calibration_grid_selects_candidate(self):
        rows = _rows(500)
        config = {
            "epsilon": 1e-6,
            "soft_squeeze_limit": 3.0,
            "target_min_above_070_percent": 1.0,
            "target_max_above_070_percent": 30.0,
            "target_hard_max_above_070_percent": 40.0,
            "target_min_std": 0.005,
            "target_max_std": 0.25,
            "target_min_p90": 0.50,
            "target_max_p90": 0.95,
            "minimum_component_count": 8,
            "minimum_healthy_component_count": 4,
        }
        attribution = create_expanded_component_attribution(rows, config)
        stats = {
            item.component_column: (item.mean_value, max(item.std_value, 1e-6), item.component_weight)
            for item in attribution
        }
        grid, selected = run_expanded_calibration_grid(rows, stats, attribution, config)
        self.assertTrue(grid)
        self.assertIsNotNone(selected)
        self.assertIn(selected.selection_tier, {"FULL_RULE", "SAFE_PARTIAL_DIAGNOSTIC", "FALLBACK_DIAGNOSTIC_NOT_FULL_PASS"})

    def test_review_outputs_expanded_calibration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            telemetry = root / "telemetry"
            telemetry.mkdir()
            rows = _rows(500)
            with (telemetry / "expanded_entry_stack_component_telemetry_records.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)
            (telemetry / "entry_stack_component_telemetry_expansion_report.json").write_text(
                json.dumps({
                    "component_telemetry_decision": "ENTRY_STACK_COMPONENT_TELEMETRY_READY_FOR_COMPONENT_ATTRIBUTION_RERUN",
                    "next_component_attribution_rerun_required": True,
                }),
                encoding="utf-8",
            )
            report = run_expanded_telemetry_component_calibration_rerun(
                telemetry_dir=telemetry,
                output_dir=root / "out",
                overwrite=True,
                config={
                    "target_min_above_070_percent": 1.0,
                    "target_max_above_070_percent": 30.0,
                    "target_hard_max_above_070_percent": 40.0,
                    "target_min_std": 0.005,
                    "target_max_std": 0.25,
                    "target_min_p90": 0.50,
                    "target_max_p90": 0.95,
                    "minimum_component_count": 8,
                    "minimum_healthy_component_count": 4,
                },
            )
            self.assertTrue(report["expanded_component_attribution_created"])
            self.assertTrue(report["expanded_gain_calibration_grid_created"])
            self.assertTrue(report["selected_expanded_calibration_created"])
            self.assertTrue(report["calibrated_score_records_created"])
            self.assertFalse(report["runtime_publish_allowed"])
            self.assertFalse(report["config_write_allowed"])
            self.assertFalse(report["paper_execution_enabled"])
            self.assertFalse(report["real_order_submitted"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_expanded_telemetry_component_calibration_rerun))


if __name__ == "__main__":
    unittest.main()
