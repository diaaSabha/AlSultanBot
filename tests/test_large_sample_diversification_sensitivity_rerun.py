from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.large_sample_diversification_sensitivity_rerun import (
    run_default_large_sample_diversification_sensitivity_rerun,
    run_large_sample_diversification_sensitivity_rerun,
)
from tools.audit_step_r13_16_r3_large_sample_diversification import run_audit


class LargeSampleDiversificationSensitivityRerunTests(unittest.TestCase):
    def _write_source(self, root: Path, rows):
        source = root / "source"
        source.mkdir()
        with (source / "large_sample_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        (source / "large_sample_builder_report.json").write_text(json.dumps({
            "expansion_source_discovery_large_sample_decision": "EXPANSION_SOURCE_DISCOVERY_LARGE_SAMPLE_READY_FOR_DIVERSIFICATION_SENSITIVITY_RERUN",
            "next_diversification_sensitivity_rerun_required": True,
        }), encoding="utf-8")
        return source

    def _rows(self, count=1000, concentrated=False):
        rows = []
        states = ["RANGE_MEAN_REVERSION", "BREAKOUT_EXPANSION", "TRENDING_UP_ROTATION"]
        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "LINKUSDT"]
        timeframes = ["15m", "1h", "4h"]
        for i in range(count):
            if concentrated:
                symbol = "BTCUSDT" if i < int(count * 0.70) else "ETHUSDT"
                timeframe = "1h" if i < int(count * 0.70) else "4h"
            else:
                symbol = symbols[i % len(symbols)]
                timeframe = timeframes[i % len(timeframes)]
            rows.append({
                "symbol": symbol,
                "timeframe": timeframe,
                "market_state": states[i % len(states)],
                "large_sample_score": "0.72" if i % 2 == 0 else "0.68",
                "sample_candidate": "True" if i % 2 == 0 else "False",
                "threshold_passed": "True" if i % 2 == 0 else "False",
            })
        return rows

    def test_rerun_passes_when_diversified(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = self._write_source(root, self._rows(1000, concentrated=False))
            report = run_large_sample_diversification_sensitivity_rerun(
                large_sample_dir=source,
                output_dir=root / "out",
                overwrite=True,
                config={
                    "minimum_large_sample_record_count": 500,
                    "minimum_candidate_count": 100,
                    "maximum_top_symbol_share_percent": 60.0,
                    "maximum_top_timeframe_share_percent": 60.0,
                },
            )
            self.assertEqual(report["large_sample_diversification_sensitivity_decision"], "LARGE_SAMPLE_DIVERSIFICATION_SENSITIVITY_PASSED_FOR_CANDIDATE_QUALITY_REVIEW")
            self.assertTrue(report["candidate_quality_review_allowed"])
            self.assertFalse(report["paper_execution_enabled"])

    def test_rerun_requires_repair_when_symbol_timeframe_concentrated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = self._write_source(root, self._rows(1000, concentrated=True))
            report = run_large_sample_diversification_sensitivity_rerun(
                large_sample_dir=source,
                output_dir=root / "out",
                overwrite=True,
                config={
                    "minimum_large_sample_record_count": 500,
                    "minimum_candidate_count": 100,
                    "maximum_top_symbol_share_percent": 60.0,
                    "maximum_top_timeframe_share_percent": 60.0,
                },
            )
            self.assertEqual(report["large_sample_diversification_sensitivity_decision"], "LARGE_SAMPLE_DIVERSIFICATION_SENSITIVITY_READY_FOR_SYMBOL_TIMEFRAME_DIVERSIFICATION_REPAIR")
            self.assertTrue(report["next_symbol_timeframe_diversification_repair_required"])

    def test_rerun_holds_when_sample_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = self._write_source(root, self._rows(10, concentrated=False))
            report = run_large_sample_diversification_sensitivity_rerun(
                large_sample_dir=source,
                output_dir=root / "out",
                overwrite=True,
                config={
                    "minimum_large_sample_record_count": 500,
                    "minimum_candidate_count": 100,
                },
            )
            self.assertEqual(report["large_sample_diversification_sensitivity_decision"], "LARGE_SAMPLE_DIVERSIFICATION_SENSITIVITY_HELD_FOR_LARGE_SAMPLE_SOURCE_REPAIR")
            self.assertIn("INSUFFICIENT_LARGE_SAMPLE_RECORD_COUNT", report["blocker_summary"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_large_sample_diversification_sensitivity_rerun))


if __name__ == "__main__":
    unittest.main()
