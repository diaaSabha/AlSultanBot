from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.paper_exit_decision_performance_review_mega import (
    run_default_paper_exit_decision_performance_review_mega,
    run_paper_exit_decision_performance_review_mega,
)
from tools.audit_step_r13_30_mega_paper_exit_performance import run_audit


class PaperExitDecisionPerformanceReviewMegaTests(unittest.TestCase):
    def _write_source(self, root: Path):
        pos = root / "pos"
        pos.mkdir()
        report = {
            "paper_position_lifecycle_monitor_mega_decision": "PAPER_POSITION_LIFECYCLE_MONITOR_MEGA_READY_FOR_PAPER_EXIT_DECISION_SIMULATION_REVIEW",
            "runtime_publish_allowed": False,
            "config_write_allowed": False,
        }
        (pos / "paper_position_lifecycle_monitor_mega_report.json").write_text(json.dumps(report), encoding="utf-8")

        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "AVAXUSDT"]
        timeframes = ["15m", "1h"]
        states = ["RANGE_MEAN_REVERSION", "BREAKOUT_EXPANSION"]
        rows = []
        for i in range(50):
            rows.append({
                "paper_position_id": f"POS-{i}",
                "local_paper_fill_id": f"FILL-{i}",
                "symbol": symbols[i % len(symbols)],
                "timeframe": timeframes[i % len(timeframes)],
                "market_state": states[i % len(states)],
                "rule_family": "THRESHOLD_CONFIRMATION_CORE",
                "side": "BUY_REVIEW_ONLY",
                "quantity": "1.0",
                "entry_price": "400.0",
                "approved_notional_usd": "399.96",
                "fill_notional_usd": "400.10",
                "monitor_price": "400.5",
                "unrealized_pnl_bps": "12.5",
                "simulated_fee_usd": "0.3",
                "paper_position_created": "True",
                "position_valid": "True",
                "paper_close_order_created": "False",
                "market_close_order_created": "False",
                "real_order_request_created": "False",
            })
        with (pos / "paper_position_lifecycle_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return pos

    def test_exit_performance_passes_with_position_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pos = self._write_source(root)
            report = run_paper_exit_decision_performance_review_mega(
                position_dir=pos,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["paper_exit_decision_performance_review_passed"], report)
            self.assertEqual(report["performance_review_coverage_percent"], 100.0)
            self.assertEqual(report["realized_paper_trade_count"], 50)
            self.assertTrue(report["full_realized_pnl_coverage_repair_applied"])
            self.assertTrue(report["losses_included_in_realized_pnl"])
            self.assertTrue(report["exit_quality_is_diagnostic_only"])
            self.assertEqual(report["exit_readback_match_percent"], 100.0)
            self.assertEqual(report["exit_reconciliation_diff_count"], 0)
            self.assertFalse(report["paper_close_order_created"])
            self.assertFalse(report["next_paper_close_order_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pos = root / "pos"
            pos.mkdir()
            report = run_paper_exit_decision_performance_review_mega(
                position_dir=pos,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["paper_exit_decision_performance_review_passed"])
            self.assertIn("SOURCE_POSITION_REPORT_MISSING", report["blocker_summary"])

    def test_no_close_or_real_order_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pos = self._write_source(root)
            report = run_paper_exit_decision_performance_review_mega(
                position_dir=pos,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["paper_close_order_created"])
            self.assertFalse(report["paper_close_order_submitted"])
            self.assertFalse(report["market_close_order_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["runtime_publish_allowed"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_paper_exit_decision_performance_review_mega))


if __name__ == "__main__":
    unittest.main()
