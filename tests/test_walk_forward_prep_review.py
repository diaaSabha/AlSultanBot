from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.walk_forward_prep_review import run_walk_forward_prep_review


class WalkForwardPrepReviewTests(unittest.TestCase):
    def _write_csv(self, path: Path, rows: list[dict[str, object]]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fieldnames: list[str] = []
        for row in rows:
            for key in row:
                if key not in fieldnames:
                    fieldnames.append(key)
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    def test_prep_review_passes_with_consistent_calibration_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "calibration"
            src.mkdir()
            report = {
                "context_filter_calibration_status": "CONTEXT_FILTER_CALIBRATION_THRESHOLD_SWEEP_COMPLETED",
                "context_filter_calibration_decision": "CONTEXT_FILTER_CALIBRATION_READY_FOR_WALK_FORWARD_PREP_REVIEW",
                "calibration_passed": True,
                "next_walk_forward_allowed_for_review": True,
                "candidate_threshold_set_count": 67,
                "passed_candidate_count": 1,
                "best_context_family": "BREAKOUT_VOLUME_CONFIRMATION",
                "best_candidate_params_json": "{}",
                "best_candidate_event_count": 6,
                "best_candidate_expectancy_usd": 0.01,
                "best_candidate_profit_factor": 1.1,
                "best_candidate_positive_share_percent": 50.0,
            }
            (src / "context_filter_calibration_report.json").write_text(json.dumps(report), encoding="utf-8")
            candidates = [
                {"context_family": "BREAKOUT_VOLUME_CONFIRMATION", "candidate_passed": True, "candidate_params_json": "{}", "event_count": 6, "expectancy_usd": 0.01, "profit_factor": 1.1},
            ]
            self._write_csv(src / "context_filter_calibration_candidate_sweep.csv", candidates)
            self._write_csv(src / "context_filter_calibration_best_candidates.csv", candidates)
            self._write_csv(src / "context_filter_calibration_family_decision_map.csv", [
                {"context_family": "BREAKOUT_VOLUME_CONFIRMATION", "decision": "KEEP_BEST_CALIBRATED_THRESHOLD"}
            ])
            retained = []
            for i in range(6):
                retained.append({
                    "symbol": "BTCUSDT" if i < 3 else "ETHUSDT",
                    "timeframe": "15m",
                    "context_family": "BREAKOUT_VOLUME_CONFIRMATION",
                    "label": 1 if i % 2 == 0 else -1,
                    "net_pnl_usd": 0.1 if i % 2 == 0 else -0.1,
                })
            self._write_csv(src / "context_filter_calibration_retained_events.csv", retained)
            cfg = {
                "version": "0.45.4.2",
                "source_policy": {
                    "source_calibration_directory": str(src.relative_to(root)),
                    "source_report_filename": "context_filter_calibration_report.json",
                    "source_candidate_sweep_filename": "context_filter_calibration_candidate_sweep.csv",
                    "source_best_candidates_filename": "context_filter_calibration_best_candidates.csv",
                    "source_family_decision_filename": "context_filter_calibration_family_decision_map.csv",
                    "source_retained_events_filename": "context_filter_calibration_retained_events.csv",
                    "minimum_retained_event_count": 6,
                    "required_calibration_status": "CONTEXT_FILTER_CALIBRATION_THRESHOLD_SWEEP_COMPLETED",
                    "required_calibration_passed": True,
                    "required_best_context_family": "BREAKOUT_VOLUME_CONFIRMATION",
                },
                "prep_policy": {
                    "minimum_symbol_count": 2,
                    "minimum_timeframe_count": 1,
                    "maximum_single_symbol_share_percent": 75.0,
                    "maximum_single_timeframe_share_percent": 100.0,
                    "maximum_single_symbol_timeframe_share_percent": 75.0,
                    "required_retained_family_count": 1,
                    "required_passed_candidate_count": 1,
                    "minimum_best_candidate_expectancy_usd": 0.0,
                    "minimum_best_candidate_profit_factor": 1.0,
                    "minimum_best_candidate_positive_share_percent": 35.0,
                    "create_walk_forward_candidate_config": True,
                },
                "output_policy": {
                    "memory_report_directory": "out",
                    "run_id": "TEST",
                    "report_filename": "walk_forward_prep_review_report.json",
                    "integrity_checks_filename": "walk_forward_prep_integrity_checks.csv",
                    "distribution_filename": "walk_forward_prep_symbol_timeframe_distribution.csv",
                    "candidate_config_filename": "walk_forward_candidate_config.json",
                },
                "governance": {"heavy_backtest_executed": False, "walk_forward_executed": False},
            }
            import research.walk_forward_prep_review as module
            old_root = module.PROJECT_ROOT
            module.PROJECT_ROOT = root
            try:
                result = run_walk_forward_prep_review(overwrite=True, config_override=cfg)
            finally:
                module.PROJECT_ROOT = old_root
            self.assertTrue(result["prep_review_passed"])
            self.assertTrue(result["next_retained_context_walk_forward_allowed"])
            self.assertEqual(result["retained_event_count"], 6)

    def test_mismatched_retained_events_blocks_prep(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "calibration"
            src.mkdir()
            (src / "context_filter_calibration_report.json").write_text(json.dumps({
                "context_filter_calibration_status": "CONTEXT_FILTER_CALIBRATION_THRESHOLD_SWEEP_COMPLETED",
                "calibration_passed": True,
                "next_walk_forward_allowed_for_review": True,
                "passed_candidate_count": 1,
                "best_context_family": "BREAKOUT_VOLUME_CONFIRMATION",
                "best_candidate_event_count": 10,
                "best_candidate_expectancy_usd": 0.01,
                "best_candidate_profit_factor": 1.1,
                "best_candidate_positive_share_percent": 50.0,
            }), encoding="utf-8")
            row = {"context_family": "BREAKOUT_VOLUME_CONFIRMATION", "candidate_passed": True, "candidate_params_json": "{}", "event_count": 10, "expectancy_usd": 0.01, "profit_factor": 1.1}
            self._write_csv(src / "context_filter_calibration_candidate_sweep.csv", [row])
            self._write_csv(src / "context_filter_calibration_best_candidates.csv", [row])
            self._write_csv(src / "context_filter_calibration_family_decision_map.csv", [{"context_family": "BREAKOUT_VOLUME_CONFIRMATION", "decision": "KEEP_BEST_CALIBRATED_THRESHOLD"}])
            self._write_csv(src / "context_filter_calibration_retained_events.csv", [{"symbol": "BTCUSDT", "timeframe": "15m", "context_family": "BREAKOUT_VOLUME_CONFIRMATION"} for _ in range(3)])
            cfg = {
                "version": "0.45.4.2",
                "source_policy": {
                    "source_calibration_directory": str(src.relative_to(root)),
                    "source_report_filename": "context_filter_calibration_report.json",
                    "source_candidate_sweep_filename": "context_filter_calibration_candidate_sweep.csv",
                    "source_best_candidates_filename": "context_filter_calibration_best_candidates.csv",
                    "source_family_decision_filename": "context_filter_calibration_family_decision_map.csv",
                    "source_retained_events_filename": "context_filter_calibration_retained_events.csv",
                    "minimum_retained_event_count": 1,
                    "required_calibration_status": "CONTEXT_FILTER_CALIBRATION_THRESHOLD_SWEEP_COMPLETED",
                    "required_calibration_passed": True,
                    "required_best_context_family": "BREAKOUT_VOLUME_CONFIRMATION",
                },
                "prep_policy": {
                    "minimum_symbol_count": 1,
                    "minimum_timeframe_count": 1,
                    "maximum_single_symbol_share_percent": 100.0,
                    "maximum_single_timeframe_share_percent": 100.0,
                    "maximum_single_symbol_timeframe_share_percent": 100.0,
                    "required_retained_family_count": 1,
                    "required_passed_candidate_count": 1,
                    "minimum_best_candidate_expectancy_usd": 0.0,
                    "minimum_best_candidate_profit_factor": 1.0,
                    "minimum_best_candidate_positive_share_percent": 35.0,
                    "create_walk_forward_candidate_config": True,
                },
                "output_policy": {"memory_report_directory": "out", "run_id": "TEST", "report_filename": "r.json", "integrity_checks_filename": "c.csv", "distribution_filename": "d.csv", "candidate_config_filename": "w.json"},
                "governance": {"heavy_backtest_executed": False, "walk_forward_executed": False},
            }
            import research.walk_forward_prep_review as module
            old_root = module.PROJECT_ROOT
            module.PROJECT_ROOT = root
            try:
                result = run_walk_forward_prep_review(overwrite=True, config_override=cfg)
            finally:
                module.PROJECT_ROOT = old_root
            self.assertFalse(result["prep_review_passed"])
            self.assertIn("RETAINED_EVENTS_MATCH_BEST_CANDIDATE", result["blocker_summary"])


if __name__ == "__main__":
    unittest.main()
