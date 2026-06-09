from __future__ import annotations

import csv
import shutil
import unittest
from pathlib import Path

from research.context_filter_calibration_threshold_sweep import (
    _candidate_grid,
    _row_matches_family,
    run_context_filter_calibration_threshold_sweep,
)


class ContextFilterCalibrationThresholdSweepTests(unittest.TestCase):
    def test_candidate_grid_expands_family_thresholds(self) -> None:
        grid = {"F": {"a": [1, 2], "b": ["x", "y"]}}
        candidates = _candidate_grid("F", grid)
        self.assertEqual(len(candidates), 4)
        self.assertIn({"a": 1, "b": "x"}, candidates)

    def test_breakout_candidate_match_requires_volume_and_breakout(self) -> None:
        row = {"breakout": "1.0", "volume_ratio": "1.8"}
        self.assertTrue(_row_matches_family(row, "BREAKOUT_VOLUME_CONFIRMATION", {"breakout_min_volume_ratio": 1.5, "require_breakout": True}))
        self.assertFalse(_row_matches_family(row, "BREAKOUT_VOLUME_CONFIRMATION", {"breakout_min_volume_ratio": 2.0, "require_breakout": True}))

    def test_calibration_run_produces_retained_candidate_on_good_fixture(self) -> None:
        root = Path("tests/_tmp_context_filter_calibration")
        if root.exists():
            shutil.rmtree(root)
        source = root / "memory/contextual_trigger_filter_smoke/LOCAL-CLEANFULL-4535-CONTEXTUAL-TRIGGER-FILTER/contextual_trigger_filtered_events.csv"
        source.parent.mkdir(parents=True, exist_ok=True)
        rows = []
        for i in range(80):
            rows.append({
                "symbol": "ETHUSDT",
                "timeframe": "15m",
                "direction": "LONG",
                "label": "1",
                "net_pnl_usd": "1.0",
                "net_return_bps": "35",
                "exit_reason": "TP_HIT",
                "context_accepted": "False",
                "context_tags": "BREAKOUT_VOLUME_CONFIRMATION" if i < 20 else "",
                "breakout": "1.0",
                "volume_ratio": "2.0",
                "lower_wick_ratio": "0.1",
                "upper_wick_ratio": "0.1",
                "sweep_recovery": "0.0",
                "compression_width_percent": "5.0",
                "atr_ratio": "1.2",
                "z_score": "0.0",
                "range_width_percent": "5.0",
                "directional_efficiency": "0.8",
                "range_position": "0.5",
            })
        for i in range(80):
            rows.append({
                "symbol": "ETHUSDT",
                "timeframe": "15m",
                "direction": "LONG",
                "label": "-1",
                "net_pnl_usd": "-0.5",
                "net_return_bps": "-30",
                "exit_reason": "SL_HIT",
                "context_accepted": "False",
                "context_tags": "",
                "breakout": "0.0",
                "volume_ratio": "0.5",
                "lower_wick_ratio": "0.1",
                "upper_wick_ratio": "0.1",
                "sweep_recovery": "0.0",
                "compression_width_percent": "5.0",
                "atr_ratio": "1.2",
                "z_score": "0.0",
                "range_width_percent": "5.0",
                "directional_efficiency": "0.8",
                "range_position": "0.5",
            })
        with source.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        cfg = {
            "source_policy": {
                "source_filtered_events_path": str(source),
                "minimum_source_filtered_events": 20,
                "minimum_candidate_events": 10,
                "minimum_context_family_count": 1,
            },
            "calibration_policy": {
                "max_events_smoke": 0,
                "round_trip_cost_bps": 20.0,
                "required_net_bps": 25.0,
                "primary_metric": "expectancy_over_drawdown",
                "minimum_events_per_candidate": 20,
                "minimum_positive_expectancy_usd": 0.0,
                "minimum_profit_factor": 1.0,
                "minimum_positive_share_lift_percent": 0.0,
                "minimum_expectancy_lift_usd": 0.0,
                "top_candidates_per_family": 5,
                "candidate_grid": {
                    "BREAKOUT_VOLUME_CONFIRMATION": {
                        "breakout_min_volume_ratio": [1.25, 1.75],
                        "require_breakout": [True]
                    }
                },
            },
            "output_policy": {
                "memory_report_directory": str(root / "memory/context_filter_calibration_threshold_sweep"),
                "run_id": "UNIT-CAL",
                "report_filename": "report.json",
                "candidate_sweep_filename": "sweep.csv",
                "best_candidates_filename": "best.csv",
                "family_decision_filename": "family.csv",
                "retained_events_filename": "retained.csv",
            },
        }
        report = run_context_filter_calibration_threshold_sweep(overwrite=True, smoke=True, config_override=cfg)
        self.assertTrue(report["coverage_passed"])
        self.assertTrue(report["calibration_passed"])
        self.assertEqual(report["retained_context_family_count"], 1)
        self.assertFalse(report["next_heavy_backtest_required_now"])


if __name__ == "__main__":
    unittest.main()
