from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.real_runtime_component_calibration_rerun import (
    REQUIRED_REAL_COMPONENTS,
    build_component_weights,
    run_grid_search,
    select_calibration,
    run_default_real_runtime_component_calibration_rerun,
    run_real_runtime_component_calibration_rerun,
)
from tools.audit_step_r13_8_r2_real_runtime_component_calibration import run_audit


class RealRuntimeComponentCalibrationRerunTests(unittest.TestCase):
    def _runtime_rows(self, count=200):
        rows = []
        for i in range(count):
            score = 0.45 + ((i % 100) * 0.003)
            row = {
                "lifecycle_id": f"L{i}",
                "symbol": "BTCUSDT",
                "timeframe": "1h",
                "market_state": "BREAKOUT_EXPANSION",
                "entry_stack_score": str(score),
                "final_score_only_record": "False",
            }
            for j, component in enumerate(REQUIRED_REAL_COMPONENTS):
                row[component] = str(max(0.0, min(1.0, score * (0.75 + j * 0.01) + ((i + j) % 11) * 0.005)))
            rows.append(row)
        return rows

    def _attribution_rows(self):
        rows = []
        for i, component in enumerate(REQUIRED_REAL_COMPONENTS):
            noisy = component in {"risk_context_score", "noise_penalty_score"}
            rows.append({
                "component_name": component,
                "attribution_tier": "NOISY_LOW_ATTRIBUTION" if noisy else "WEAK_ATTRIBUTION",
                "abs_correlation_to_entry_score": "0.01" if noisy else str(0.08 + i * 0.02),
                "noisy_component_detected": "True" if noisy else "False",
            })
        return rows

    def test_component_weights_limit_noisy_components(self):
        weights = build_component_weights(self._attribution_rows(), 0.65, 0.025, 0.35)
        noisy_weights = [w.component_weight for w in weights if w.noisy_component_detected]
        self.assertTrue(all(w <= 0.05 for w in noisy_weights))

    def test_grid_search_selects_safe_calibration(self):
        grid, _ = run_grid_search(self._runtime_rows(200), self._attribution_rows(), {
            "target_above_threshold_min_percent": 0.0,
            "target_above_threshold_max_percent": 100.0,
            "hard_above_threshold_max_percent": 100.0,
            "minimum_calibrated_std": 0.001,
            "minimum_calibrated_p90": 0.0,
            "maximum_calibrated_p90": 1.0,
        })
        selected = select_calibration(grid)
        self.assertIsNotNone(selected)
        self.assertTrue(selected.hard_share_limit_passed)

    def test_review_outputs_calibration_candidate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            r10 = root / "r10"
            r4 = root / "r4"
            out = root / "out"
            r10.mkdir()
            r4.mkdir()
            rows = self._runtime_rows(200)
            with (r10 / "runtime_component_telemetry_review_records.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)
            (r10 / "runtime_component_telemetry_review_rerun_report.json").write_text(json.dumps({
                "runtime_component_telemetry_rerun_decision": "RUNTIME_COMPONENT_TELEMETRY_REVIEW_READY_FOR_ATTRIBUTION_RERUN",
                "next_r13_8_calibration_rerun_required": True,
            }), encoding="utf-8")

            attrs = self._attribution_rows()
            with (r4 / "real_runtime_component_attribution.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(attrs[0].keys()))
                writer.writeheader()
                writer.writerows(attrs)
            (r4 / "real_runtime_component_attribution_rerun_report.json").write_text(json.dumps({
                "real_runtime_component_attribution_decision": "REAL_RUNTIME_COMPONENT_ATTRIBUTION_READY_FOR_CALIBRATION_RERUN",
                "next_r13_8_calibration_rerun_required": True,
            }), encoding="utf-8")

            report = run_real_runtime_component_calibration_rerun(
                r13_10_r1_dir=r10,
                r13_4_r1_dir=r4,
                output_dir=out,
                overwrite=True,
                config={
                    "expected_record_count": 200,
                    "minimum_record_count": 100,
                    "minimum_component_count": 12,
                    "target_above_threshold_min_percent": 0.0,
                    "target_above_threshold_max_percent": 100.0,
                    "hard_above_threshold_max_percent": 100.0,
                    "minimum_calibrated_std": 0.001,
                    "minimum_calibrated_p90": 0.0,
                    "maximum_calibrated_p90": 1.0,
                    "maximum_noisy_component_weight": 0.05,
                },
            )
            self.assertTrue(report["selected_calibration_created"])
            self.assertTrue(report["hard_share_limit_passed"])
            self.assertFalse(report["runtime_publish_allowed"])
            self.assertFalse(report["config_write_allowed"])
            self.assertFalse(report["paper_execution_enabled"])
            self.assertFalse(report["real_order_submitted"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_real_runtime_component_calibration_rerun))


if __name__ == "__main__":
    unittest.main()
