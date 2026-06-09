from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.expanded_candidate_feasibility_rerun import (
    run_default_expanded_candidate_feasibility_rerun,
    run_expanded_candidate_feasibility_rerun,
)
from tools.audit_step_r13_19_expanded_candidate_feasibility import run_audit


class ExpandedCandidateFeasibilityRerunTests(unittest.TestCase):
    def _write_pool(self, root: Path, rows):
        exp = root / "expansion"
        exp.mkdir()
        with (exp / "expanded_candidate_source_pool.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        (exp / "candidate_source_expansion_rebuild_report.json").write_text(json.dumps({
            "candidate_source_expansion_rebuild_decision": "CANDIDATE_SOURCE_EXPANSION_REBUILD_READY_FOR_FEASIBILITY_RERUN",
            "next_feasibility_rerun_required": True,
        }), encoding="utf-8")
        return exp

    def _rows(self, count=1800):
        rows = []
        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "AVAXUSDT", "XRPUSDT"]
        timeframes = ["15m", "1h", "4h"]
        states = ["RANGE_MEAN_REVERSION", "BREAKOUT_EXPANSION", "TRENDING_UP_ROTATION"]
        for i in range(count):
            rows.append({
                "expanded_candidate_id": f"EXP-{i}",
                "symbol": symbols[i % len(symbols)],
                "timeframe": timeframes[i % len(timeframes)],
                "market_state": states[i % len(states)],
                "large_sample_score": str(0.63 + (i % 100) / 1000.0),
                "threshold_passed_original": "True" if i % 7 == 0 else "False",
                "source_candidate_original": "True" if i % 11 == 0 else "False",
            })
        return rows

    def test_cap45_feasible_on_expanded_pool(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exp = self._write_pool(root, self._rows(1800))
            report = run_expanded_candidate_feasibility_rerun(
                expansion_dir=exp,
                output_dir=root / "out",
                overwrite=True,
                config={
                    "minimum_expanded_candidate_count": 1000,
                    "minimum_feasible_candidate_count": 900,
                    "target_candidate_count": 1200,
                    "minimum_symbol_count": 6,
                    "minimum_timeframe_count": 3,
                    "minimum_state_count": 3,
                    "minimum_threshold_pass_share_percent": 5.0,
                    "minimum_score_retention_percent": 90.0,
                    "official_cap_percent": 45.0,
                },
            )
            self.assertTrue(report["cap_45_feasible"], report)
            self.assertTrue(report["next_candidate_quality_review_required"], report)
            self.assertFalse(report["paper_execution_enabled"])

    def test_holds_when_expanded_pool_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exp = root / "expansion"
            exp.mkdir()
            report = run_expanded_candidate_feasibility_rerun(
                expansion_dir=exp,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["cap_45_feasible"])
            self.assertIn("INSUFFICIENT_EXPANDED_CANDIDATE_SOURCE", report["blocker_summary"])

    def test_threshold_and_weights_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exp = self._write_pool(root, self._rows(1800))
            report = run_expanded_candidate_feasibility_rerun(
                expansion_dir=exp,
                output_dir=root / "out",
                overwrite=True,
                config={"minimum_feasible_candidate_count": 900, "target_candidate_count": 1200},
            )
            self.assertFalse(report["threshold_changed"])
            self.assertFalse(report["score_weights_changed"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_expanded_candidate_feasibility_rerun))


if __name__ == "__main__":
    unittest.main()
