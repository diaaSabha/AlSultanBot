from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.paper_position_lifecycle_monitor_mega import (
    run_default_paper_position_lifecycle_monitor_mega,
    run_paper_position_lifecycle_monitor_mega,
)
from tools.audit_step_r13_29_mega_paper_position_lifecycle import run_audit


class PaperPositionLifecycleMonitorMegaTests(unittest.TestCase):
    def _write_source(self, root: Path):
        fill = root / "fill"
        fill.mkdir()
        report = {
            "local_paper_fill_simulation_readback_mega_decision": "LOCAL_PAPER_FILL_SIMULATION_READBACK_MEGA_READY_FOR_PAPER_POSITION_LIFECYCLE_MONITOR_REVIEW",
            "runtime_publish_allowed": False,
            "config_write_allowed": False,
        }
        (fill / "local_paper_fill_simulation_readback_mega_report.json").write_text(json.dumps(report), encoding="utf-8")

        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "AVAXUSDT"]
        timeframes = ["15m", "1h"]
        states = ["RANGE_MEAN_REVERSION", "BREAKOUT_EXPANSION"]
        rows = []
        for i in range(50):
            rows.append({
                "local_paper_fill_id": f"FILL-{i}",
                "paper_order_candidate_id": f"CAND-{i}",
                "symbol": symbols[i % len(symbols)],
                "timeframe": timeframes[i % len(timeframes)],
                "market_state": states[i % len(states)],
                "rule_family": "THRESHOLD_CONFIRMATION_CORE",
                "side": "BUY_REVIEW_ONLY",
                "quantity": "1.0",
                "simulated_fill_price": "400.0",
                "notional_usd": "400.0",
                "simulated_fee_usd": "0.3",
                "stop_loss_proxy": "396.0",
                "take_profit_proxy": "407.2",
                "reward_risk_multiple": "1.8",
                "paper_fill_simulated": "True",
                "paper_order_request_created": "False",
                "paper_order_submitted": "False",
                "real_order_request_created": "False",
            })
        with (fill / "local_paper_fill_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return fill

    def test_lifecycle_monitor_passes_with_local_fill_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fill = self._write_source(root)
            report = run_paper_position_lifecycle_monitor_mega(
                fill_dir=fill,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["paper_position_lifecycle_monitor_passed"], report)
            self.assertTrue(report["paper_position_created"])
            self.assertEqual(report["position_valid_share_percent"], 100.0)
            self.assertEqual(report["position_readback_match_percent"], 100.0)
            self.assertEqual(report["position_reconciliation_diff_count"], 0)
            self.assertLessEqual(report["total_position_exposure_percent"], 20.0)
            self.assertEqual(report["concurrent_exposure_model"], "MAX_OPEN_PAPER_POSITIONS_X_MAX_APPROVED_NOTIONAL")
            self.assertEqual(report["approved_exposure_basis"], "DRY_ORDER_APPROVED_NOTIONAL")
            self.assertTrue(report["execution_drift_report_created"])
            self.assertFalse(report["next_paper_close_order_allowed"])
            self.assertFalse(report["paper_close_order_created"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fill = root / "fill"
            fill.mkdir()
            report = run_paper_position_lifecycle_monitor_mega(
                fill_dir=fill,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["paper_position_lifecycle_monitor_passed"])
            self.assertIn("SOURCE_LOCAL_FILL_REPORT_MISSING", report["blocker_summary"])

    def test_no_close_or_real_order_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fill = self._write_source(root)
            report = run_paper_position_lifecycle_monitor_mega(
                fill_dir=fill,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["paper_close_order_created"])
            self.assertFalse(report["market_close_order_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["runtime_publish_allowed"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_paper_position_lifecycle_monitor_mega))


if __name__ == "__main__":
    unittest.main()
