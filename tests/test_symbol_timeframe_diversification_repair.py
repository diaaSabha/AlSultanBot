from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.symbol_timeframe_diversification_repair import (
    run_default_symbol_timeframe_diversification_repair,
    run_symbol_timeframe_diversification_repair,
)
from tools.audit_step_r13_17_symbol_timeframe_diversification import run_audit


class SymbolTimeframeDiversificationRepairTests(unittest.TestCase):
    def _write_source(self, root: Path, rows, source_ready=True):
        large = root / "large"
        sens = root / "sens"
        large.mkdir()
        sens.mkdir()
        with (large / "large_sample_candidates.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        (sens / "large_sample_diversification_sensitivity_report.json").write_text(json.dumps({
            "large_sample_diversification_sensitivity_decision": "LARGE_SAMPLE_DIVERSIFICATION_SENSITIVITY_READY_FOR_SYMBOL_TIMEFRAME_DIVERSIFICATION_REPAIR",
            "next_symbol_timeframe_diversification_repair_required": source_ready,
        }), encoding="utf-8")
        return large, sens

    def _rows(self, count=600):
        rows = []
        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "LINKUSDT", "BNBUSDT"]
        timeframes = ["1h", "4h", "15m"]
        states = ["RANGE_MEAN_REVERSION", "BREAKOUT_EXPANSION", "TRENDING_UP_ROTATION"]
        for i in range(count):
            if i < int(count * 0.67):
                symbol = "BTCUSDT"
                timeframe = "1h"
            else:
                symbol = symbols[i % len(symbols)]
                timeframe = timeframes[i % len(timeframes)]
            rows.append({
                "sample_id": f"S{i}",
                "source_file": "source.csv",
                "source_row_number": str(i),
                "symbol": symbol,
                "timeframe": timeframe,
                "market_state": states[i % len(states)],
                "large_sample_score": str(0.74 - (i % 20) * 0.001),
                "selected_threshold": "0.70",
                "sample_candidate": "True",
                "threshold_passed": "True",
                "score_source": "SOURCE_SCORE",
                "state_source": "SOURCE_STATE",
            })
        return rows

    def test_repair_reduces_symbol_timeframe_concentration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            large, sens = self._write_source(root, self._rows(600))
            report = run_symbol_timeframe_diversification_repair(
                large_sample_dir=large,
                sensitivity_dir=sens,
                output_dir=root / "out",
                overwrite=True,
                config={
                    "minimum_source_candidate_count": 300,
                    "minimum_diversified_candidate_count": 200,
                    "target_diversified_candidate_count": 300,
                    "maximum_diversified_candidate_count": 400,
                    "symbol_cap_percent": 45.0,
                    "timeframe_cap_percent": 45.0,
                    "maximum_top_symbol_share_percent": 45.0,
                    "maximum_top_timeframe_share_percent": 45.0,
                    "minimum_score_retention_percent": 95.0,
                    "minimum_symbol_count": 3,
                },
            )
            self.assertTrue(report["symbol_timeframe_diversification_repair_passed"], report)
            self.assertTrue(report["symbol_diversification_repaired"], report)
            self.assertTrue(report["timeframe_diversification_repaired"], report)
            self.assertLessEqual(report["top_symbol_share_percent"], 45.0)
            self.assertLessEqual(report["top_timeframe_share_percent"], 45.0)
            self.assertFalse(report["paper_execution_enabled"])

    def test_repair_holds_when_source_too_small(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            large, sens = self._write_source(root, self._rows(50))
            report = run_symbol_timeframe_diversification_repair(
                large_sample_dir=large,
                sensitivity_dir=sens,
                output_dir=root / "out",
                overwrite=True,
                config={
                    "minimum_source_candidate_count": 300,
                    "minimum_diversified_candidate_count": 200,
                    "target_diversified_candidate_count": 300,
                },
            )
            self.assertFalse(report["symbol_timeframe_diversification_repair_passed"])
            self.assertIn("INSUFFICIENT_SOURCE_CANDIDATES", report["blocker_summary"])

    def test_threshold_and_weights_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            large, sens = self._write_source(root, self._rows(600))
            report = run_symbol_timeframe_diversification_repair(
                large_sample_dir=large,
                sensitivity_dir=sens,
                output_dir=root / "out",
                overwrite=True,
                config={
                    "minimum_source_candidate_count": 300,
                    "minimum_diversified_candidate_count": 200,
                    "target_diversified_candidate_count": 300,
                    "minimum_score_retention_percent": 95.0,
                },
            )
            self.assertFalse(report["threshold_changed"])
            self.assertFalse(report["score_weights_changed"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_symbol_timeframe_diversification_repair))


if __name__ == "__main__":
    unittest.main()
