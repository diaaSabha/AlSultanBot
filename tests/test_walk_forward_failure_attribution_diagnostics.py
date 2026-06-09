from __future__ import annotations

import csv
import json
import shutil
import unittest
from pathlib import Path

from research.walk_forward_failure_attribution_diagnostics import run_walk_forward_failure_attribution_diagnostics
from tools.audit_walk_forward_failure_attribution_diagnostics import run_audit


class WalkForwardFailureAttributionDiagnosticsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.base = Path("memory/unit_45310_failure_attr")
        if self.base.exists():
            shutil.rmtree(self.base)
        self.wf = self.base / "wf"
        self.cal = self.base / "cal"
        self.out = self.base / "out"
        self.wf.mkdir(parents=True)
        self.cal.mkdir(parents=True)
        (self.wf / "retained_context_walk_forward_report.json").write_text(json.dumps({
            "walk_forward_validation_status": "RETAINED_CONTEXT_WALK_FORWARD_VALIDATION_COMPLETED",
            "walk_forward_validation_decision": "RETAINED_CONTEXT_WALK_FORWARD_VALIDATION_COMPLETED_HELD_NOT_STABLE",
            "validation_passed": False,
            "next_filter_recalibration_required": True,
            "resolved_retained_context_family": "BREAKOUT_VOLUME_CONFIRMATION",
            "retained_event_count": 6,
        }), encoding="utf-8")
        self._write_csv(self.wf / "retained_context_walk_forward_window_matrix.csv", [
            {"window_id": "WF-001", "window_start_utc": "2026-01-01T00:00:00+00:00", "window_end_utc": "2026-01-31T00:00:00+00:00", "event_count": 3, "expectancy_usd": -0.2, "profit_factor": 0.5, "positive_label_share_percent": 25.0, "active_window": True, "window_passed": False},
            {"window_id": "WF-002", "window_start_utc": "2026-01-31T00:00:00+00:00", "window_end_utc": "2026-03-02T00:00:00+00:00", "event_count": 3, "expectancy_usd": 0.1, "profit_factor": 1.3, "positive_label_share_percent": 50.0, "active_window": True, "window_passed": True},
        ])
        self._write_csv(self.wf / "retained_context_walk_forward_symbol_timeframe_matrix.csv", [
            {"window_id": "WF-001", "symbol": "ETHUSDT", "timeframe": "15m", "event_count": 3, "expectancy_usd": -0.2, "profit_factor": 0.5},
        ])
        self._write_csv(self.cal / "context_filter_calibration_retained_events.csv", [
            {"symbol": "ETHUSDT", "timeframe": "15m", "entry_time": 1767225600000, "label": -1, "net_pnl_usd": -1.0, "exit_reason": "SL_HIT", "context_family": "BREAKOUT_VOLUME_CONFIRMATION"},
            {"symbol": "ETHUSDT", "timeframe": "15m", "entry_time": 1767312000000, "label": -1, "net_pnl_usd": -0.5, "exit_reason": "SL_HIT", "context_family": "BREAKOUT_VOLUME_CONFIRMATION"},
            {"symbol": "BTCUSDT", "timeframe": "1h", "entry_time": 1767398400000, "label": 1, "net_pnl_usd": 0.2, "exit_reason": "TP_HIT", "context_family": "BREAKOUT_VOLUME_CONFIRMATION"},
            {"symbol": "BTCUSDT", "timeframe": "1h", "entry_time": 1769904000000, "label": 1, "net_pnl_usd": 0.6, "exit_reason": "TP_HIT", "context_family": "BREAKOUT_VOLUME_CONFIRMATION"},
            {"symbol": "ETHUSDT", "timeframe": "15m", "entry_time": 1769990400000, "label": -1, "net_pnl_usd": -0.1, "exit_reason": "HURDLE_FAIL", "context_family": "BREAKOUT_VOLUME_CONFIRMATION"},
            {"symbol": "SOLUSDT", "timeframe": "5m", "entry_time": 1770076800000, "label": 1, "net_pnl_usd": 0.5, "exit_reason": "TP_HIT", "context_family": "BREAKOUT_VOLUME_CONFIRMATION"},
        ])

    def tearDown(self) -> None:
        if self.base.exists():
            shutil.rmtree(self.base)

    def _write_csv(self, path: Path, rows: list[dict[str, object]]) -> None:
        keys: list[str] = []
        for row in rows:
            for key in row:
                if key not in keys:
                    keys.append(key)
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=keys)
            writer.writeheader()
            writer.writerows(rows)

    def _config(self) -> dict:
        return {
            "version": "0.45.4.2",
            "source_policy": {
                "source_walk_forward_directory": str(self.wf).replace("\\", "/"),
                "source_walk_forward_report_filename": "retained_context_walk_forward_report.json",
                "source_window_matrix_filename": "retained_context_walk_forward_window_matrix.csv",
                "source_symbol_timeframe_window_filename": "retained_context_walk_forward_symbol_timeframe_matrix.csv",
                "source_calibration_directory": str(self.cal).replace("\\", "/"),
                "source_retained_events_filename": "context_filter_calibration_retained_events.csv",
                "required_walk_forward_status": "RETAINED_CONTEXT_WALK_FORWARD_VALIDATION_COMPLETED",
                "required_walk_forward_decision": "RETAINED_CONTEXT_WALK_FORWARD_VALIDATION_COMPLETED_HELD_NOT_STABLE",
                "required_context_family": "BREAKOUT_VOLUME_CONFIRMATION",
            },
            "diagnostic_policy": {
                "minimum_failed_window_count_for_attribution": 1,
                "minimum_symbol_timeframe_failure_events": 1,
                "sl_dominance_ratio": 0.55,
                "hurdle_dominance_ratio": 0.25,
                "time_limit_dominance_ratio": 0.30,
                "low_positive_share_percent": 35.0,
                "low_profit_factor": 1.0,
                "negative_expectancy_usd": 0.0,
                "dominant_symbol_timeframe_loss_share_percent": 35.0,
                "diagnostic_only": True,
            },
            "output_policy": {
                "memory_report_directory": str(self.out).replace("\\", "/"),
                "run_id": "UNIT",
                "report_filename": "report.json",
                "window_failure_filename": "window.csv",
                "symbol_timeframe_failure_filename": "symbol.csv",
                "exit_reason_failure_filename": "exit.csv",
                "diagnostic_suggestions_filename": "suggestions.csv",
            },
            "governance": {"new_walk_forward_executed": False, "heavy_backtest_executed": False},
        }

    def test_failure_attribution_completes_and_blocks_runtime(self) -> None:
        report = run_walk_forward_failure_attribution_diagnostics(overwrite=True, progress=False, smoke=True, config_override=self._config())
        self.assertEqual(report["failure_attribution_status"], "WALK_FORWARD_FAILURE_ATTRIBUTION_DIAGNOSTICS_COMPLETED")
        self.assertTrue(report["diagnostic_passed"])
        self.assertEqual(report["dominant_failure_reason"], "NEGATIVE_OR_ZERO_EXPECTANCY")
        self.assertEqual(report["dominant_diagnostic_tag"], "SL_DOMINANT_FAILURE")
        self.assertFalse(report["next_out_of_sample_review_allowed"])
        self.assertFalse(report["next_strategy_router_allowed"])
        self.assertFalse(report["next_paper_trading_allowed"])

    def test_audit_passes(self) -> None:
        audit = run_audit()
        self.assertEqual(audit["overall_status"], "PASS")


if __name__ == "__main__":
    unittest.main()
