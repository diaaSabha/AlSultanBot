from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.rule_outcome_attribution_review import (
    run_default_rule_outcome_attribution_review,
    run_rule_outcome_attribution_review,
)
from tools.audit_step_r13_21_rule_outcome_attribution import run_audit


class RuleOutcomeAttributionReviewTests(unittest.TestCase):
    def _write_candidates(self, root: Path, rows):
        feas = root / "feas"
        quality = root / "quality"
        feas.mkdir()
        quality.mkdir()
        with (feas / "expanded_feasible_candidate_set_cap45.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        (quality / "expanded_candidate_quality_review_report.json").write_text(json.dumps({
            "expanded_candidate_quality_review_decision": "EXPANDED_CANDIDATE_QUALITY_REVIEW_READY_FOR_RULE_OUTCOME_ATTRIBUTION_REVIEW",
            "next_rule_outcome_attribution_review_required": True,
        }), encoding="utf-8")
        return quality, feas

    def _rows(self, count=1500):
        rows = []
        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "AVAXUSDT", "XRPUSDT"]
        timeframes = ["15m", "1h", "4h"]
        states = ["RANGE_MEAN_REVERSION", "BREAKOUT_EXPANSION", "TRENDING_UP_ROTATION"]
        for i in range(count):
            score = 0.62 + (i % 120) / 1000.0
            rows.append({
                "expanded_candidate_id": f"ATTR-{i}",
                "symbol": symbols[i % len(symbols)],
                "timeframe": timeframes[i % len(timeframes)],
                "market_state": states[i % len(states)],
                "large_sample_score": str(score),
                "threshold_passed_original": "True" if score >= 0.70 else "False",
                "source_candidate_original": "True" if i % 17 == 0 else "False",
            })
        return rows

    def test_rule_outcome_attribution_passes_on_quality_candidates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            quality, feas = self._write_candidates(root, self._rows(1500))
            report = run_rule_outcome_attribution_review(
                quality_dir=quality,
                feasibility_dir=feas,
                output_dir=root / "out",
                overwrite=True,
                config={"minimum_candidate_count": 1000},
            )
            self.assertTrue(report["rule_outcome_attribution_review_passed"], report)
            self.assertTrue(report["next_virtual_lifecycle_outcome_review_required"], report)
            self.assertFalse(report["trading_signal_created"])
            self.assertFalse(report["paper_execution_enabled"])

    def test_holds_when_candidates_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            quality = root / "quality"
            feas = root / "feas"
            quality.mkdir()
            feas.mkdir()
            report = run_rule_outcome_attribution_review(
                quality_dir=quality,
                feasibility_dir=feas,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["rule_outcome_attribution_review_passed"])
            self.assertIn("NO_CANDIDATES_LOADED_FOR_ATTRIBUTION", report["blocker_summary"])

    def test_no_execution_flags_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            quality, feas = self._write_candidates(root, self._rows(1500))
            report = run_rule_outcome_attribution_review(
                quality_dir=quality,
                feasibility_dir=feas,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["official_pnl_created"])
            self.assertFalse(report["trading_signal_created"])
            self.assertFalse(report["runtime_publish_allowed"])
            self.assertFalse(report["next_paperbroker_shadow_review_allowed"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_rule_outcome_attribution_review))


if __name__ == "__main__":
    unittest.main()
