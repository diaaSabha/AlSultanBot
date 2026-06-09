from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.entry_stack_component_telemetry_expansion_review import (
    create_column_records,
    create_readiness_records,
    expand_telemetry_records,
    run_default_entry_stack_component_telemetry_expansion_review,
    run_entry_stack_component_telemetry_expansion_review,
)
from tools.audit_step_r13_7_entry_stack_component_telemetry import run_audit


class EntryStackComponentTelemetryExpansionReviewTests(unittest.TestCase):
    def test_expand_telemetry_records_creates_many_components(self):
        rows = [{
            "lifecycle_id": "L1",
            "source_decision_id": "D1",
            "symbol": "BTCUSDT",
            "timeframe": "1h",
            "market_state": "BREAKOUT_EXPANSION",
            "entry_stack_score": "0.60",
            "momentum_score": "0.80",
        }]
        expanded = expand_telemetry_records(rows)
        self.assertEqual(len(expanded), 1)
        self.assertGreaterEqual(expanded[0].telemetry_component_count, 10)
        self.assertGreater(expanded[0].telemetry_momentum_score, 0.0)

    def test_column_records_measure_coverage_and_variance(self):
        rows = []
        for i in range(100):
            rows.append({
                "lifecycle_id": f"L{i}",
                "source_decision_id": f"D{i}",
                "symbol": "BTCUSDT",
                "timeframe": "1h",
                "market_state": "TREND_CONTINUATION",
                "entry_stack_score": str(0.60 + i * 0.0001),
            })
        expanded = expand_telemetry_records(rows)
        records = create_column_records(rows, expanded, {
            "minimum_component_std": 0.001,
        })
        self.assertGreaterEqual(len(records), 8)
        self.assertTrue(all(item.coverage_percent == 100.0 for item in records))

    def test_readiness_records_pass_for_expanded_components(self):
        rows = []
        for i in range(200):
            rows.append({
                "lifecycle_id": f"L{i}",
                "source_decision_id": f"D{i}",
                "symbol": "BTCUSDT",
                "timeframe": "1h",
                "market_state": "TREND_CONTINUATION",
                "entry_stack_score": str(0.60 + (i % 30) * 0.001),
            })
        expanded = expand_telemetry_records(rows)
        columns = create_column_records(rows, expanded, {
            "minimum_component_std": 0.001,
        })
        checks = create_readiness_records(columns, {
            "minimum_component_column_count": 8,
            "minimum_expanded_component_count": 8,
            "minimum_telemetry_coverage_percent": 95.0,
            "healthy_component_std_threshold": 0.001,
        })
        self.assertTrue(all(item.passed for item in checks), checks)

    def _write_source(self, root: Path) -> tuple[Path, Path]:
        source = root / "source"
        calibration = root / "calibration"
        source.mkdir()
        calibration.mkdir()
        rows = []
        for i in range(300):
            rows.append({
                "lifecycle_id": f"L{i}",
                "source_decision_id": f"D{i}",
                "symbol": "BTCUSDT",
                "timeframe": "1h",
                "market_state": "BREAKOUT_EXPANSION" if i % 2 == 0 else "RANGE_ROTATION",
                "entry_stack_score": str(0.60 + (i % 25) * 0.001),
                "momentum_score": str(0.45 + (i % 100) * 0.004),
                "liquidity_score": str(0.55 + (i % 50) * 0.004),
            })
        with (source / "virtual_trader_full_lifecycle_replay_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        (calibration / "entry_stack_patch_calibration_repair_report.json").write_text(
            json.dumps({
                "entry_stack_patch_calibration_decision": "ENTRY_STACK_PATCH_CALIBRATION_HELD_FOR_REPAIR",
                "blocker_summary": ["NO_GAIN_CONTROL_CALIBRATION_SELECTED"],
            }),
            encoding="utf-8",
        )
        return source, calibration

    def test_review_outputs_expanded_component_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, calibration = self._write_source(root)
            report = run_entry_stack_component_telemetry_expansion_review(
                source_dir=source,
                calibration_dir=calibration,
                output_dir=root / "out",
                overwrite=True,
                config={
                    "minimum_component_column_count": 8,
                    "minimum_expanded_component_count": 8,
                    "minimum_telemetry_coverage_percent": 95.0,
                    "healthy_component_std_threshold": 0.001,
                },
            )
            self.assertTrue(report["expanded_telemetry_records_created"])
            self.assertGreaterEqual(report["created_component_count"], 8)
            self.assertTrue(report["final_score_only_dependency_removed_for_review"])
            self.assertFalse(report["runtime_publish_allowed"])
            self.assertFalse(report["config_write_allowed"])
            self.assertFalse(report["paper_execution_enabled"])
            self.assertFalse(report["real_order_submitted"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_entry_stack_component_telemetry_expansion_review))


if __name__ == "__main__":
    unittest.main()
