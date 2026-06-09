from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.candidate_source_expansion_rebuild import (
    run_candidate_source_expansion_rebuild,
    run_default_candidate_source_expansion_rebuild,
)
from tools.audit_step_r13_18_candidate_source_expansion import run_audit


class CandidateSourceExpansionRebuildTests(unittest.TestCase):
    def _write_large_sample(self, root: Path, rows):
        large = root / "large"
        feas = root / "feas"
        large.mkdir()
        feas.mkdir()
        with (large / "large_sample_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        (feas / "diversification_feasibility_map_report.json").write_text(json.dumps({
            "diversification_feasibility_map_decision": "DIVERSIFICATION_FEASIBILITY_MAP_SOURCE_CAPACITY_LIMITED_REQUIRES_CANDIDATE_SOURCE_EXPANSION",
            "next_candidate_source_expansion_required": True,
        }), encoding="utf-8")
        return large, feas

    def _rows(self, count=3000):
        rows = []
        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT"]
        timeframes = ["15m", "1h", "4h"]
        states = ["RANGE_MEAN_REVERSION", "BREAKOUT_EXPANSION", "TRENDING_UP_ROTATION"]
        for i in range(count):
            rows.append({
                "sample_id": f"LS-{i}",
                "source_file": "large.csv",
                "source_row_number": str(i),
                "symbol": symbols[i % len(symbols)],
                "timeframe": timeframes[i % len(timeframes)],
                "market_state": states[i % len(states)],
                "large_sample_score": str(0.62 + (i % 120) / 1000.0),
                "selected_threshold": "0.70",
                "sample_candidate": "True" if i % 15 == 0 else "False",
                "threshold_passed": "True" if (0.62 + (i % 120) / 1000.0) >= 0.70 else "False",
                "score_source": "TEST_SCORE",
                "state_source": "TEST_STATE",
            })
        return rows

    def test_rebuild_expands_multi_symbol_timeframe_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            large, feas = self._write_large_sample(root, self._rows(3000))
            report = run_candidate_source_expansion_rebuild(
                large_sample_dir=large,
                feasibility_dir=feas,
                output_dir=root / "out",
                overwrite=True,
                config={
                    "target_expanded_candidate_count": 1200,
                    "minimum_expanded_candidate_count": 800,
                    "minimum_symbol_count": 6,
                    "minimum_timeframe_count": 3,
                    "minimum_state_count": 3,
                    "minimum_source_record_count": 1000,
                },
            )
            self.assertTrue(report["candidate_source_expansion_rebuild_passed"], report)
            self.assertGreaterEqual(report["candidate_symbol_count"], 6)
            self.assertGreaterEqual(report["candidate_timeframe_count"], 3)
            self.assertFalse(report["paper_execution_enabled"])

    def test_rebuild_holds_when_large_sample_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            large = root / "large"
            feas = root / "feas"
            large.mkdir()
            feas.mkdir()
            report = run_candidate_source_expansion_rebuild(
                large_sample_dir=large,
                feasibility_dir=feas,
                output_dir=root / "out",
                overwrite=True,
                config={"minimum_expanded_candidate_count": 800, "minimum_source_record_count": 1000},
            )
            self.assertFalse(report["candidate_source_expansion_rebuild_passed"])
            self.assertIn("CRITICAL_CANDIDATE_SOURCE_EXPANSION_GATE_FAILURES_PRESENT", report["blocker_summary"])

    def test_threshold_and_weights_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            large, feas = self._write_large_sample(root, self._rows(3000))
            report = run_candidate_source_expansion_rebuild(
                large_sample_dir=large,
                feasibility_dir=feas,
                output_dir=root / "out",
                overwrite=True,
                config={"minimum_expanded_candidate_count": 800, "minimum_source_record_count": 1000},
            )
            self.assertFalse(report["threshold_changed"])
            self.assertFalse(report["score_weights_changed"])
            self.assertFalse(report["next_candidate_quality_review_allowed"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_candidate_source_expansion_rebuild))


if __name__ == "__main__":
    unittest.main()
