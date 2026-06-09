from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.market_state_source_injection_rebuild import (
    rebuild_market_states,
    run_default_market_state_source_injection_rebuild,
    run_market_state_source_injection_rebuild,
)
from tools.audit_step_r13_15_r2_market_state_source_injection import run_audit


COMPONENTS = [
    "momentum_score",
    "trend_score",
    "breakout_score",
    "volume_score",
    "liquidity_score",
    "volatility_score",
    "regime_score",
    "orderflow_proxy_score",
    "conviction_score",
    "risk_context_score",
    "rr_quality_score",
    "noise_penalty_score",
]


class MarketStateSourceInjectionRebuildTests(unittest.TestCase):
    def _full_rows(self, count=200, candidates=8):
        rows = []
        for i in range(count):
            candidate = i < candidates
            rows.append({
                "lifecycle_id": f"L{i}",
                "symbol": "BTCUSDT",
                "timeframe": "1h",
                "market_state": "UNKNOWN_STATE",
                "calibrated_entry_score": str(0.71 if candidate else 0.55),
                "selected_threshold": "0.70",
                "final_candidate": "True" if candidate else "False",
                "calibration_id": "CAL_TEST",
            })
        return rows

    def _component_rows(self, count=200):
        rows = []
        for i in range(count):
            row = {"lifecycle_id": f"L{i}"}
            for component in COMPONENTS:
                row[component] = "0.72" if i % 2 == 0 else "0.35"
            row["breakout_score"] = "0.90" if i % 2 == 0 else "0.20"
            row["trend_score"] = "0.80" if i % 3 == 0 else "0.45"
            row["volatility_score"] = "0.70" if i % 2 == 0 else "0.30"
            row["rr_quality_score"] = "0.78"
            row["liquidity_score"] = "0.75"
            row["noise_penalty_score"] = "0.10"
            rows.append(row)
        return rows

    def _write_csv(self, path, rows):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    def test_rebuild_market_states_removes_unknown(self):
        rows = self._full_rows(10, 3)
        components = {f"L{i}": self._component_rows(10)[i] for i in range(10)}
        rebuilt = rebuild_market_states(rows, components)
        self.assertEqual(len(rebuilt), 10)
        self.assertTrue(all(row.rebuilt_market_state != "UNKNOWN_STATE" for row in rebuilt))

    def test_source_injection_outputs_quality_rerun_compatible_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            r14 = root / "r14"
            r10 = root / "r10"
            r11 = root / "r11"
            out = root / "out"
            self._write_csv(r14 / "calibrated_full_lifecycle_records.csv", self._full_rows(200, 8))
            (r14 / "calibrated_full_lifecycle_rerun_report.json").write_text(json.dumps({
                "calibrated_full_lifecycle_rerun_decision": "CALIBRATED_FULL_LIFECYCLE_RERUN_READY_FOR_CANDIDATE_QUALITY_REVIEW",
                "next_candidate_quality_review_required": True,
            }), encoding="utf-8")
            self._write_csv(r10 / "runtime_component_telemetry_review_records.csv", self._component_rows(200))
            self._write_csv(r11 / "runtime_source_patch_validation_records.csv", self._component_rows(200))

            report = run_market_state_source_injection_rebuild(
                r13_14_dir=r14,
                r13_10_dir=r10,
                r13_11_r2_dir=r11,
                output_dir=out,
                overwrite=True,
                config={
                    "expected_record_count": 200,
                    "minimum_final_candidate_count": 5,
                    "minimum_component_coverage_percent": 95.0,
                    "maximum_unknown_state_share_percent": 0.0,
                    "minimum_rebuild_confidence_avg": 0.0,
                    "minimum_rebuilt_state_count": 1,
                },
            )
            self.assertTrue(report["market_state_source_injection_rebuild_passed"], report)
            self.assertTrue((out / "calibrated_full_lifecycle_records.csv").exists())
            self.assertTrue(report["quality_rerun_compatible_output_created"])
            self.assertFalse(report["paper_execution_enabled"])
            self.assertFalse(report["real_order_submitted"])

    def test_rebuild_holds_when_component_coverage_low(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            r14 = root / "r14"
            r10 = root / "r10"
            r11 = root / "r11"
            out = root / "out"
            self._write_csv(r14 / "calibrated_full_lifecycle_records.csv", self._full_rows(200, 8))
            (r14 / "calibrated_full_lifecycle_rerun_report.json").write_text(json.dumps({
                "next_candidate_quality_review_required": True,
            }), encoding="utf-8")
            self._write_csv(r10 / "runtime_component_telemetry_review_records.csv", self._component_rows(10))
            self._write_csv(r11 / "runtime_source_patch_validation_records.csv", self._component_rows(10))

            report = run_market_state_source_injection_rebuild(
                r13_14_dir=r14,
                r13_10_dir=r10,
                r13_11_r2_dir=r11,
                output_dir=out,
                overwrite=True,
                config={
                    "expected_record_count": 200,
                    "minimum_final_candidate_count": 5,
                    "minimum_component_coverage_percent": 95.0,
                    "maximum_unknown_state_share_percent": 0.0,
                    "minimum_rebuild_confidence_avg": 0.0,
                },
            )
            self.assertFalse(report["market_state_source_injection_rebuild_passed"])
            self.assertIn("COMPONENT_SOURCE_COVERAGE_TOO_LOW", report["blocker_summary"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_market_state_source_injection_rebuild))


if __name__ == "__main__":
    unittest.main()
