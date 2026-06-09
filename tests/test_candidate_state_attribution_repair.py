from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.candidate_state_attribution_repair import (
    StateRecoverySourceRecord,
    repair_candidate_states,
    run_candidate_state_attribution_repair,
    run_default_candidate_state_attribution_repair,
)
from tools.audit_step_r13_15_r1_candidate_state_attribution_repair import run_audit


class CandidateStateAttributionRepairTests(unittest.TestCase):
    def _full_rows(self, count=200, candidates=8):
        rows = []
        for i in range(count):
            candidate = i < candidates
            rows.append({
                "lifecycle_id": f"L{i}",
                "symbol": "BTCUSDT",
                "timeframe": "1h",
                "market_state": "UNKNOWN_STATE" if candidate else "UNKNOWN_STATE",
                "calibrated_entry_score": str(0.71 if candidate else 0.55),
                "selected_threshold": "0.70",
                "final_candidate": "True" if candidate else "False",
                "calibration_id": "CAL_TEST",
            })
        return rows

    def _source_rows(self, count=200):
        rows = []
        states = ["BREAKOUT_EXPANSION", "RANGE_MEAN_REVERSION"]
        for i in range(count):
            rows.append({
                "lifecycle_id": f"L{i}",
                "market_state": states[i % len(states)],
            })
        return rows

    def test_repair_candidate_states(self):
        state_sources = {
            "L0": StateRecoverySourceRecord("L0", "BREAKOUT_EXPANSION", "test_source", 1),
            "L1": StateRecoverySourceRecord("L1", "RANGE_MEAN_REVERSION", "test_source", 1),
        }
        repaired = repair_candidate_states(self._full_rows(5, 2), state_sources)
        self.assertEqual(repaired[0].recovered_market_state, "BREAKOUT_EXPANSION")
        self.assertTrue(repaired[0].market_state_repaired)
        self.assertEqual(repaired[1].recovered_market_state, "RANGE_MEAN_REVERSION")

    def _write_csv(self, path, rows):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    def test_state_repair_outputs_ready_for_quality_rerun(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            r14 = root / "r14"
            r13 = root / "r13"
            r10 = root / "r10"
            r11 = root / "r11"
            base = root / "base"
            out = root / "out"
            self._write_csv(r14 / "calibrated_full_lifecycle_records.csv", self._full_rows(200, 8))
            (r14 / "calibrated_full_lifecycle_rerun_report.json").write_text(json.dumps({
                "calibrated_full_lifecycle_rerun_decision": "CALIBRATED_FULL_LIFECYCLE_RERUN_READY_FOR_CANDIDATE_QUALITY_REVIEW",
                "next_candidate_quality_review_required": True,
            }), encoding="utf-8")
            self._write_csv(r13 / "calibrated_lifecycle_replay_records.csv", self._source_rows(200))
            self._write_csv(r10 / "runtime_component_telemetry_review_records.csv", self._source_rows(200))
            self._write_csv(r11 / "runtime_source_patch_validation_records.csv", self._source_rows(200))
            self._write_csv(base / "virtual_trader_full_lifecycle_replay_records.csv", self._source_rows(200))

            report = run_candidate_state_attribution_repair(
                r13_14_dir=r14,
                r13_13_dir=r13,
                r13_10_dir=r10,
                r13_11_r2_dir=r11,
                base_lifecycle_dir=base,
                output_dir=out,
                overwrite=True,
                config={
                    "expected_full_record_count": 200,
                    "minimum_final_candidate_count": 5,
                    "maximum_unknown_state_share_percent": 0.0,
                    "minimum_recovery_rate_percent": 90.0,
                    "minimum_recovered_candidate_state_count": 1,
                },
            )
            self.assertTrue(report["candidate_state_attribution_repair_passed"], report)
            self.assertEqual(report["unknown_final_candidate_count_after_repair"], 0)
            self.assertTrue(report["next_candidate_quality_rerun_required"])
            self.assertFalse(report["paper_execution_enabled"])
            self.assertFalse(report["real_order_submitted"])

    def test_state_repair_holds_when_unknown_remains(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            r14 = root / "r14"
            empty = root / "empty"
            out = root / "out"
            self._write_csv(r14 / "calibrated_full_lifecycle_records.csv", self._full_rows(200, 8))
            (r14 / "calibrated_full_lifecycle_rerun_report.json").write_text(json.dumps({
                "next_candidate_quality_review_required": True,
            }), encoding="utf-8")
            empty.mkdir()

            report = run_candidate_state_attribution_repair(
                r13_14_dir=r14,
                r13_13_dir=empty,
                r13_10_dir=empty,
                r13_11_r2_dir=empty,
                base_lifecycle_dir=empty,
                output_dir=out,
                overwrite=True,
                config={
                    "expected_full_record_count": 200,
                    "minimum_final_candidate_count": 5,
                    "maximum_unknown_state_share_percent": 0.0,
                    "minimum_recovery_rate_percent": 90.0,
                },
            )
            self.assertFalse(report["candidate_state_attribution_repair_passed"])
            self.assertIn("UNKNOWN_STATE_REMAINING_AFTER_REPAIR", report["blocker_summary"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_candidate_state_attribution_repair))


if __name__ == "__main__":
    unittest.main()
