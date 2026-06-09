from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research import market_state_labeler_validation_diagnostics as module
from tools.audit_market_state_labeler_validation_diagnostics import run_audit


class MarketStateLabelerValidationDiagnosticsTests(unittest.TestCase):
    def test_audit_passes(self) -> None:
        result = run_audit()
        self.assertEqual(result["overall_status"], "PASS")
        self.assertEqual(result["fail_count"], 0)

    def test_distribution_counts_states(self) -> None:
        rows = [
            {"market_state": "A"},
            {"market_state": "A"},
            {"market_state": "B"},
        ]
        distribution, counts = module._state_distribution(rows)
        self.assertEqual(counts["A"], 2)
        self.assertEqual(counts["B"], 1)
        self.assertEqual(len(distribution), 2)

    def test_transition_matrix_detects_changes(self) -> None:
        rows = [
            {"open_time": "1", "market_state": "A"},
            {"open_time": "2", "market_state": "A"},
            {"open_time": "3", "market_state": "B"},
            {"open_time": "4", "market_state": "A"},
        ]
        transitions, runs, enriched = module._transition_matrix(rows)
        self.assertEqual(sum(int(row["transition_count"]) for row in transitions), 2)
        self.assertEqual(len(runs), 3)
        self.assertEqual(enriched[-1]["state_transition_flag"], 1)

    def test_allowed_cell_alignment_blocks_defensive_allow(self) -> None:
        policy = {
            "defensive_states": ["LOW_EDGE_NO_TRADE"],
            "constructive_states": ["BREAKOUT_EXPANSION"],
        }
        rows = [{"strategy_family": "X", "market_state": "LOW_EDGE_NO_TRADE", "allowed": "true"}]
        aligned = module._allowed_cell_alignment(rows, policy)
        self.assertEqual(aligned[0]["alignment_status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
