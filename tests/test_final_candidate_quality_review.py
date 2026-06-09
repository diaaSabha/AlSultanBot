from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.final_candidate_quality_review import (
    build_candidate_quality_records,
    run_default_final_candidate_quality_review,
    run_final_candidate_quality_review,
)
from tools.audit_step_r13_15_final_candidate_quality_review import run_audit


class FinalCandidateQualityReviewTests(unittest.TestCase):
    def _rows(self, total=200, candidates=8, symbols=None, states=None):
        symbols = symbols or ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
        states = states or ["BREAKOUT_EXPANSION", "RANGE_MEAN_REVERSION"]
        rows = []
        for i in range(total):
            candidate = i < candidates
            rows.append({
                "lifecycle_id": f"L{i}",
                "symbol": symbols[i % len(symbols)],
                "timeframe": "1h" if i % 2 == 0 else "4h",
                "market_state": states[i % len(states)],
                "calibrated_entry_score": str(0.71 + (i % 7) * 0.01 if candidate else 0.55),
                "selected_threshold": "0.70",
                "final_candidate": "True" if candidate else "False",
                "calibration_id": "CAL_TEST",
            })
        return rows

    def _write_source(self, root, rows):
        source = root / "r13_14"
        out = root / "out"
        source.mkdir()
        with (source / "calibrated_full_lifecycle_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        (source / "calibrated_full_lifecycle_rerun_report.json").write_text(json.dumps({
            "calibrated_full_lifecycle_rerun_decision": "CALIBRATED_FULL_LIFECYCLE_RERUN_READY_FOR_CANDIDATE_QUALITY_REVIEW",
            "next_candidate_quality_review_required": True,
        }), encoding="utf-8")
        return source, out

    def test_build_candidate_quality_records(self):
        records = build_candidate_quality_records(self._rows(20, 4))
        self.assertEqual(len(records), 4)
        self.assertTrue(all(record.score_margin_above_threshold >= 0 for record in records))

    def test_quality_review_passes_controlled_candidates(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, out = self._write_source(Path(tmp), self._rows(200, 8))
            report = run_final_candidate_quality_review(
                r13_14_dir=source,
                output_dir=out,
                overwrite=True,
                config={
                    "expected_full_record_count": 200,
                    "minimum_final_candidate_count": 5,
                    "maximum_final_candidate_count": 50,
                    "minimum_ready_share_percent": 1.0,
                    "maximum_ready_share_percent": 8.0,
                    "minimum_score_std": 0.001,
                    "minimum_candidate_score_avg": 0.70,
                    "maximum_top_symbol_share_percent": 60.0,
                    "maximum_top_timeframe_share_percent": 80.0,
                    "maximum_top_state_share_percent": 100.0,
                    "recommended_candidate_state_count": 2,
                },
            )
            self.assertTrue(report["candidate_quality_review_passed"], report)
            self.assertFalse(report["paper_execution_enabled"])
            self.assertFalse(report["real_order_submitted"])

    def test_quality_review_blocks_symbol_concentration(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, out = self._write_source(Path(tmp), self._rows(200, 8, symbols=["BTCUSDT"]))
            report = run_final_candidate_quality_review(
                r13_14_dir=source,
                output_dir=out,
                overwrite=True,
                config={
                    "expected_full_record_count": 200,
                    "minimum_final_candidate_count": 5,
                    "maximum_final_candidate_count": 50,
                    "minimum_ready_share_percent": 1.0,
                    "maximum_ready_share_percent": 8.0,
                    "minimum_score_std": 0.001,
                    "minimum_candidate_score_avg": 0.70,
                    "maximum_top_symbol_share_percent": 60.0,
                    "maximum_top_timeframe_share_percent": 100.0,
                    "maximum_top_state_share_percent": 100.0,
                },
            )
            self.assertFalse(report["candidate_quality_review_passed"])
            self.assertIn("HARD_QUALITY_GATE_FAILURES_PRESENT", report["blocker_summary"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_final_candidate_quality_review))


if __name__ == "__main__":
    unittest.main()
