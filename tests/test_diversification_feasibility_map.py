from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from research.diversification_feasibility_map import (
    run_default_diversification_feasibility_map,
    run_diversification_feasibility_map,
)
from tools.audit_step_r13_17_diagnostic_diversification_feasibility import run_audit


class DiversificationFeasibilityMapTests(unittest.TestCase):
    def _write_candidates(self, root: Path, rows):
        large = root / "large"
        repair = root / "repair"
        large.mkdir()
        repair.mkdir()
        with (large / "large_sample_candidates.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        (repair / "symbol_timeframe_diversification_repair_report.json").write_text("{}", encoding="utf-8")
        return large, repair

    def _rows(self, count=500, concentrated=False):
        rows = []
        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"]
        timeframes = ["1h", "4h", "15m"]
        states = ["RANGE_MEAN_REVERSION", "BREAKOUT_EXPANSION", "TRENDING_UP_ROTATION"]
        for i in range(count):
            if concentrated and i < int(count * 0.80):
                symbol = "BTCUSDT"
                timeframe = "1h"
            else:
                symbol = symbols[i % len(symbols)]
                timeframe = timeframes[i % len(timeframes)]
            rows.append({
                "sample_id": f"S{i}",
                "symbol": symbol,
                "timeframe": timeframe,
                "market_state": states[i % len(states)],
                "large_sample_score": str(0.72 + (i % 10) * 0.001),
                "sample_candidate": "True",
            })
        return rows

    def test_feasible_cap_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            large, repair = self._write_candidates(root, self._rows(500, concentrated=False))
            report = run_diversification_feasibility_map(
                large_sample_dir=large,
                repair_dir=repair,
                output_dir=root / "out",
                overwrite=True,
                config={
                    "minimum_source_candidate_count": 300,
                    "minimum_feasible_candidate_count": 200,
                    "target_candidate_count": 300,
                },
            )
            self.assertIn(report["diversification_feasibility_map_decision"], [
                "DIVERSIFICATION_FEASIBILITY_MAP_CAP_FEASIBLE_READY_FOR_POLICY_REPAIR",
                "DIVERSIFICATION_FEASIBILITY_MAP_CAP_TOO_STRICT_READY_FOR_CAP_POLICY_REVIEW",
            ])
            self.assertFalse(report["paper_execution_enabled"])

    def test_source_limited_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            large, repair = self._write_candidates(root, self._rows(80, concentrated=True))
            report = run_diversification_feasibility_map(
                large_sample_dir=large,
                repair_dir=repair,
                output_dir=root / "out",
                overwrite=True,
                config={
                    "minimum_source_candidate_count": 300,
                    "minimum_feasible_candidate_count": 200,
                    "target_candidate_count": 300,
                },
            )
            self.assertEqual(report["diversification_feasibility_map_decision"], "DIVERSIFICATION_FEASIBILITY_MAP_HELD_FOR_SOURCE_REPAIR")
            self.assertIn("INSUFFICIENT_SOURCE_CANDIDATES", report["blocker_summary"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_diversification_feasibility_map))


if __name__ == "__main__":
    unittest.main()
