from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.cost_aware_exit_profitability_repair_attribution import (
    run_cost_aware_exit_profitability_repair_attribution,
    run_default_cost_aware_exit_profitability_repair_attribution,
)
from tools.audit_step_r13_30_r2_cost_aware_exit_repair import run_audit


class CostAwareExitProfitabilityRepairAttributionTests(unittest.TestCase):
    def _write_source(self, root: Path):
        src = root / "exit"
        src.mkdir()
        report = {
            "paper_exit_decision_performance_review_mega_decision": "PAPER_EXIT_DECISION_PERFORMANCE_REVIEW_MEGA_HELD_FOR_POSITION_LIFECYCLE_REPAIR",
            "runtime_publish_allowed": False,
            "config_write_allowed": False,
        }
        (src / "paper_exit_decision_performance_review_mega_report.json").write_text(json.dumps(report), encoding="utf-8")

        rows = []
        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "AVAXUSDT"]
        for i in range(50):
            gross = 0.65 if i % 4 != 0 else -0.85
            fee = 0.72
            net = gross - fee
            rows.append({
                "paper_exit_decision_id": f"EXIT-{i}",
                "paper_position_id": f"POS-{i}",
                "symbol": symbols[i % len(symbols)],
                "timeframe": "15m" if i % 2 == 0 else "1h",
                "market_state": "BREAKOUT_EXPANSION" if i % 3 else "RANGE_MEAN_REVERSION",
                "rule_family": "THRESHOLD_CONFIRMATION_CORE",
                "exit_reason": "SIMULATED_TRAILING_TAKE_PROFIT" if i % 4 else "SIMULATED_PROTECTIVE_STOP",
                "win_loss_status": "WIN" if net > 0 else "LOSS",
                "approved_notional_usd": "400.0",
                "gross_pnl_usd": str(gross),
                "total_fee_usd": str(fee),
                "slippage_cost_usd": "0.05",
                "realized_pnl_usd": str(net),
                "exit_decision_status": "PAPER_EXIT_DECISION_SIMULATED",
                "paper_close_order_created": "False",
                "paper_close_order_submitted": "False",
                "market_close_order_created": "False",
                "real_order_request_created": "False",
            })
        with (src / "paper_exit_decision_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return src

    def test_cost_aware_attribution_passes_with_negative_after_costs_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = self._write_source(root)
            report = run_cost_aware_exit_profitability_repair_attribution(
                exit_dir=src,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["cost_aware_exit_profitability_repair_attribution_passed"], report)
            self.assertEqual(report["attribution_coverage_percent"], 100.0)
            self.assertGreaterEqual(report["repair_candidate_count"], 1)
            self.assertTrue(report["exit_cost_attribution_records_created"])
            self.assertTrue(report["exit_profitability_repair_candidates_created"])
            self.assertFalse(report["next_robustness_monte_carlo_walk_forward_review_allowed"])
            self.assertTrue(report["winner_breathing_room_attribution_created"])
            self.assertTrue(report["mandatory_breathing_room_candidates_applied"])
            self.assertTrue(report["time_decay_relaxation_candidate_created"])
            self.assertTrue(report["atr_based_trailing_expansion_candidate_created"])
            self.assertTrue(report["hold_veto_noise_filter_candidate_created"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "exit"
            src.mkdir()
            report = run_cost_aware_exit_profitability_repair_attribution(
                exit_dir=src,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["cost_aware_exit_profitability_repair_attribution_passed"])
            self.assertIn("SOURCE_EXIT_PERFORMANCE_REPORT_MISSING", report["blocker_summary"])

    def test_no_runtime_or_order_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = self._write_source(root)
            report = run_cost_aware_exit_profitability_repair_attribution(
                exit_dir=src,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["paper_close_order_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["runtime_publish_allowed"])
            self.assertFalse(report["config_write_allowed"])
            self.assertFalse(report["exit_logic_change_applied"])
            self.assertFalse(report["parameter_change_applied"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_cost_aware_exit_profitability_repair_attribution))


if __name__ == "__main__":
    unittest.main()
