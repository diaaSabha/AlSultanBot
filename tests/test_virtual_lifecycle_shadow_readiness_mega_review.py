from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.virtual_lifecycle_shadow_readiness_mega_review import (
    run_default_virtual_lifecycle_shadow_readiness_mega_review,
    run_virtual_lifecycle_shadow_readiness_mega_review,
)
from tools.audit_step_r13_22_mega_virtual_lifecycle import run_audit


class VirtualLifecycleShadowReadinessMegaReviewTests(unittest.TestCase):
    def _write_attribution(self, root: Path, rows):
        attr = root / "attr"
        attr.mkdir()
        with (attr / "candidate_outcome_attribution_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        (attr / "rule_outcome_attribution_review_report.json").write_text(json.dumps({
            "rule_outcome_attribution_review_decision": "RULE_OUTCOME_ATTRIBUTION_REVIEW_READY_FOR_VIRTUAL_LIFECYCLE_OUTCOME_REVIEW",
            "next_virtual_lifecycle_outcome_review_required": True,
        }), encoding="utf-8")
        return attr

    def _rows(self, count=1500):
        rows = []
        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "AVAXUSDT", "XRPUSDT"]
        timeframes = ["15m", "1h", "4h"]
        states = ["RANGE_MEAN_REVERSION", "BREAKOUT_EXPANSION", "TRENDING_UP_ROTATION"]
        families = ["THRESHOLD_CONFIRMATION_CORE", "BREAKOUT_EXPANSION_REVIEW", "RANGE_MEAN_REVERSION_REVIEW", "TREND_ROTATION_REVIEW"]
        for i in range(count):
            score = 0.66 + (i % 80) / 1000.0
            edge = 0.025 + (i % 50) / 1000.0
            rows.append({
                "candidate_id": f"LIFE-{i}",
                "symbol": symbols[i % len(symbols)],
                "timeframe": timeframes[i % len(timeframes)],
                "market_state": states[i % len(states)],
                "attribution_rule_family": families[i % len(families)],
                "large_sample_score": str(score),
                "diagnostic_edge_score": str(edge),
            })
        return rows

    def test_mega_review_passes_on_attribution_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attr = self._write_attribution(root, self._rows(1500))
            report = run_virtual_lifecycle_shadow_readiness_mega_review(
                attribution_dir=attr,
                output_dir=root / "out",
                overwrite=True,
                config={"minimum_candidate_count": 1000},
            )
            self.assertTrue(report["virtual_lifecycle_shadow_readiness_mega_review_passed"], report)
            self.assertTrue(report["next_paperbroker_shadow_readiness_review_allowed"], report)
            self.assertFalse(report["next_paperbroker_shadow_execution_allowed"])
            self.assertFalse(report["paper_order_request_created"])

    def test_holds_when_records_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attr = root / "attr"
            attr.mkdir()
            report = run_virtual_lifecycle_shadow_readiness_mega_review(
                attribution_dir=attr,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["virtual_lifecycle_shadow_readiness_mega_review_passed"])
            self.assertIn("NO_LIFECYCLE_RECORDS_CREATED", report["blocker_summary"])

    def test_no_execution_flags_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attr = self._write_attribution(root, self._rows(1500))
            report = run_virtual_lifecycle_shadow_readiness_mega_review(
                attribution_dir=attr,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["official_pnl_created"])
            self.assertFalse(report["trading_signal_created"])
            self.assertFalse(report["paperbroker_record_created"])
            self.assertFalse(report["runtime_publish_allowed"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_virtual_lifecycle_shadow_readiness_mega_review))


if __name__ == "__main__":
    unittest.main()
