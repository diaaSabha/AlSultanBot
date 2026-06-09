from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.expanded_candidate_quality_review import (
    run_default_expanded_candidate_quality_review,
    run_expanded_candidate_quality_review,
)
from tools.audit_step_r13_20_expanded_candidate_quality import run_audit


class ExpandedCandidateQualityReviewTests(unittest.TestCase):
    def _write_candidates(self, root: Path, rows):
        feas = root / "feas"
        feas.mkdir()
        with (feas / "expanded_feasible_candidate_set_cap45.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        (feas / "expanded_candidate_feasibility_rerun_report.json").write_text(json.dumps({
            "expanded_candidate_feasibility_rerun_decision": "EXPANDED_CANDIDATE_FEASIBILITY_RERUN_READY_FOR_CANDIDATE_QUALITY_REVIEW",
            "next_candidate_quality_review_required": True,
        }), encoding="utf-8")
        return feas

    def _rows(self, count=1500):
        rows = []
        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "AVAXUSDT", "XRPUSDT"]
        timeframes = ["15m", "1h", "4h"]
        states = ["RANGE_MEAN_REVERSION", "BREAKOUT_EXPANSION", "TRENDING_UP_ROTATION"]
        for i in range(count):
            rows.append({
                "expanded_candidate_id": f"Q-{i}",
                "symbol": symbols[i % len(symbols)],
                "timeframe": timeframes[i % len(timeframes)],
                "market_state": states[i % len(states)],
                "large_sample_score": str(0.62 + (i % 120) / 1000.0),
                "threshold_passed_original": "True" if i % 8 == 0 else "False",
                "source_candidate_original": "True" if i % 13 == 0 else "False",
            })
        return rows

    def test_quality_review_passes_on_diverse_feasible_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            feas = self._write_candidates(root, self._rows(1500))
            report = run_expanded_candidate_quality_review(
                feasibility_dir=feas,
                output_dir=root / "out",
                overwrite=True,
                config={"minimum_candidate_count": 1000},
            )
            self.assertTrue(report["expanded_candidate_quality_review_passed"], report)
            self.assertTrue(report["next_rule_outcome_attribution_review_required"], report)
            self.assertFalse(report["paper_execution_enabled"])

    def test_quality_review_holds_when_candidates_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            feas = root / "feas"
            feas.mkdir()
            report = run_expanded_candidate_quality_review(
                feasibility_dir=feas,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["expanded_candidate_quality_review_passed"])
            self.assertIn("NO_FEASIBLE_CANDIDATES_LOADED", report["blocker_summary"])

    def test_threshold_and_weights_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            feas = self._write_candidates(root, self._rows(1500))
            report = run_expanded_candidate_quality_review(
                feasibility_dir=feas,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["threshold_changed"])
            self.assertFalse(report["score_weights_changed"])
            self.assertFalse(report["next_paperbroker_shadow_review_allowed"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_expanded_candidate_quality_review))


if __name__ == "__main__":
    unittest.main()
