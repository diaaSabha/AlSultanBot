from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.retained_context_walk_forward_validation import run_retained_context_walk_forward_validation


class RetainedContextWalkForwardValidationTests(unittest.TestCase):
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

    def _base_config(self, prep_dir: Path, cal_dir: Path) -> dict:
        return {
            "version": "0.45.4.2",
            "source_policy": {
                "source_prep_directory": str(prep_dir.name),
                "source_prep_report_filename": "walk_forward_prep_review_report.json",
                "source_candidate_config_filename": "walk_forward_candidate_config.json",
                "source_calibration_directory": str(cal_dir.name),
                "source_retained_events_filename": "context_filter_calibration_retained_events.csv",
                "required_prep_status": "WALK_FORWARD_PREP_REVIEW_COMPLETED",
                "required_prep_decision": "WALK_FORWARD_PREP_REVIEW_READY_FOR_RETAINED_CONTEXT_WALK_FORWARD",
                "required_best_context_family": "BREAKOUT_VOLUME_CONFIRMATION",
                "minimum_retained_event_count": 6,
            },
            "walk_forward_policy": {
                "window_days": 30,
                "step_days": 30,
                "minimum_window_count": 2,
                "minimum_events_per_active_window": 2,
                "minimum_passing_window_percent": 30.0,
                "minimum_median_window_expectancy_usd": 0.0,
                "minimum_median_window_profit_factor": 1.0,
                "minimum_positive_label_share_percent": 35.0,
                "maximum_zero_event_window_percent": 50.0,
                "use_all_window_denominator": True,
                "non_overlapping_windows_required": True,
                "zero_trade_windows_disqualified": True,
            },
            "output_policy": {
                "memory_report_directory": "out",
                "run_id": "TEST",
                "report_filename": "report.json",
                "window_matrix_filename": "windows.csv",
                "symbol_timeframe_window_filename": "by_cell.csv",
            },
            "governance": {
                "heavy_backtest_executed": False,
                "strategy_runtime_enabled": False,
                "strategy_router_activated": False,
                "real_order_request_created": False,
                "live_trading_enabled": False,
            },
        }

    def test_resolves_blank_retained_family_from_best_context_family(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prep = root / "prep"
            cal = root / "cal"
            prep.mkdir(); cal.mkdir()
            (prep / "walk_forward_prep_review_report.json").write_text(json.dumps({
                "walk_forward_prep_status": "WALK_FORWARD_PREP_REVIEW_COMPLETED",
                "walk_forward_prep_decision": "WALK_FORWARD_PREP_REVIEW_READY_FOR_RETAINED_CONTEXT_WALK_FORWARD",
                "prep_review_passed": True,
                "retained_context_family": "",
                "best_context_family": "BREAKOUT_VOLUME_CONFIRMATION",
            }), encoding="utf-8")
            (prep / "walk_forward_candidate_config.json").write_text(json.dumps({"retained_context_family": "BREAKOUT_VOLUME_CONFIRMATION"}), encoding="utf-8")
            base = 1_700_000_000_000
            rows = []
            for i in range(6):
                rows.append({
                    "entry_time": base + i * 10 * 86_400_000,
                    "symbol": "BTCUSDT" if i % 2 == 0 else "ETHUSDT",
                    "timeframe": "15m",
                    "context_family": "BREAKOUT_VOLUME_CONFIRMATION",
                    "label": 1 if i != 1 else -1,
                    "net_pnl_usd": 0.20 if i != 1 else -0.10,
                })
            self._write_csv(cal / "context_filter_calibration_retained_events.csv", rows)
            cfg = self._base_config(prep, cal)
            import research.retained_context_walk_forward_validation as module
            old_root = module.PROJECT_ROOT
            module.PROJECT_ROOT = root
            try:
                result = run_retained_context_walk_forward_validation(overwrite=True, config_override=cfg)
            finally:
                module.PROJECT_ROOT = old_root
            self.assertEqual(result["resolved_retained_context_family"], "BREAKOUT_VOLUME_CONFIRMATION")
            self.assertEqual(result["resolved_retained_context_family_source"], "PREP_BEST_CONTEXT_FAMILY_FALLBACK")
            self.assertEqual(result["retained_event_count"], 6)

    def test_all_window_denominator_can_hold_unstable_result(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prep = root / "prep"
            cal = root / "cal"
            prep.mkdir(); cal.mkdir()
            (prep / "walk_forward_prep_review_report.json").write_text(json.dumps({
                "walk_forward_prep_status": "WALK_FORWARD_PREP_REVIEW_COMPLETED",
                "walk_forward_prep_decision": "WALK_FORWARD_PREP_REVIEW_READY_FOR_RETAINED_CONTEXT_WALK_FORWARD",
                "prep_review_passed": True,
                "retained_context_family": "",
                "best_context_family": "BREAKOUT_VOLUME_CONFIRMATION",
            }), encoding="utf-8")
            (prep / "walk_forward_candidate_config.json").write_text(json.dumps({"retained_context_family": ""}), encoding="utf-8")
            base = 1_700_000_000_000
            rows = []
            # Events are clustered in only the first 30-day window; later windows are zero-event windows.
            for i in range(6):
                rows.append({
                    "entry_time": base + i * 86_400_000,
                    "symbol": "BTCUSDT",
                    "timeframe": "15m",
                    "context_family": "BREAKOUT_VOLUME_CONFIRMATION",
                    "label": 1,
                    "net_pnl_usd": 0.10,
                })
            # Force the total time range to include a later weak event.
            rows.append({"entry_time": base + 90 * 86_400_000, "symbol": "ETHUSDT", "timeframe": "15m", "context_family": "BREAKOUT_VOLUME_CONFIRMATION", "label": -1, "net_pnl_usd": -0.2})
            self._write_csv(cal / "context_filter_calibration_retained_events.csv", rows)
            cfg = self._base_config(prep, cal)
            cfg["source_policy"]["minimum_retained_event_count"] = 7
            cfg["walk_forward_policy"]["maximum_zero_event_window_percent"] = 10.0
            import research.retained_context_walk_forward_validation as module
            old_root = module.PROJECT_ROOT
            module.PROJECT_ROOT = root
            try:
                result = run_retained_context_walk_forward_validation(overwrite=True, config_override=cfg)
            finally:
                module.PROJECT_ROOT = old_root
            self.assertFalse(result["validation_passed"])
            self.assertIn("ZERO_EVENT_WINDOW_LIMIT", result["blocker_summary"])


if __name__ == "__main__":
    unittest.main()
