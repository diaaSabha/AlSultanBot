from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.exit_repair_robustness_precheck_review import (
    run_default_exit_repair_robustness_precheck_review,
    run_exit_repair_robustness_precheck_review,
)
from tools.audit_step_r13_30_r4_exit_robustness_precheck import run_audit


class ExitRepairRobustnessPrecheckReviewTests(unittest.TestCase):
    def _write_source(self, root: Path):
        sim = root / "sim"
        sim.mkdir()
        (sim / "exit_logic_repair_candidate_simulation_report.json").write_text(json.dumps({
            "exit_logic_repair_candidate_simulation_decision": "EXIT_LOGIC_REPAIR_CANDIDATE_SIMULATION_READY_FOR_ROBUSTNESS_PRECHECK_REVIEW",
            "best_candidate_id": "COMBINED_BALANCED_BREATHING_ROOM",
            "runtime_publish_allowed": False,
            "config_write_allowed": False,
        }), encoding="utf-8")

        rows = []
        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "AVAXUSDT"]
        for i in range(60):
            value = 0.42 if i % 5 != 0 else -0.18
            approved = 400.0
            rows.append({
                "candidate_id": "COMBINED_BALANCED_BREATHING_ROOM",
                "candidate_name": "Combined Balanced Breathing Room",
                "paper_exit_decision_id": f"EXIT-{i}",
                "symbol": symbols[i % len(symbols)],
                "timeframe": "15m" if i % 2 == 0 else "1h",
                "market_state": "BREAKOUT_EXPANSION" if i % 3 else "RANGE_MEAN_REVERSION",
                "exit_reason": "SIMULATED_TRAILING_TAKE_PROFIT" if i % 5 else "SIMULATED_PROTECTIVE_STOP",
                "repair_effect_reason": "COMBINED_WINNER_BREATHING_ROOM" if i % 5 else "COMBINED_DEFENSIVE_EXIT_RECHECK",
                "win_loss_status_after": "WIN" if value > 0 else "LOSS",
                "approved_notional_usd": str(approved),
                "repaired_net_pnl_usd": str(value),
                "repaired_net_bps": str(value / approved * 10000.0),
                "paper_close_order_created": "False",
                "real_order_request_created": "False",
            })
        # Add another candidate to ensure target filtering.
        for i in range(10):
            rows.append({
                "candidate_id": "BASELINE_R13_30_R1",
                "candidate_name": "Baseline",
                "paper_exit_decision_id": f"BEXIT-{i}",
                "symbol": symbols[i % len(symbols)],
                "timeframe": "15m",
                "market_state": "RANGE_MEAN_REVERSION",
                "exit_reason": "BASELINE",
                "repair_effect_reason": "BASELINE",
                "win_loss_status_after": "LOSS",
                "approved_notional_usd": "400",
                "repaired_net_pnl_usd": "-0.1",
                "repaired_net_bps": "-2.5",
                "paper_close_order_created": "False",
                "real_order_request_created": "False",
            })
        with (sim / "exit_logic_repair_candidate_simulation_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        with (sim / "exit_logic_repair_candidate_summary.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["candidate_id", "candidate_name"])
            writer.writeheader()
            writer.writerows([{"candidate_id": "COMBINED_BALANCED_BREATHING_ROOM", "candidate_name": "Combined Balanced Breathing Room"}])
        return sim

    def test_robustness_precheck_passes_with_combined_candidate_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sim = self._write_source(root)
            report = run_exit_repair_robustness_precheck_review(
                simulation_dir=sim,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["exit_repair_robustness_precheck_passed"], report)
            self.assertEqual(report["target_candidate_id"], "COMBINED_BALANCED_BREATHING_ROOM")
            self.assertGreater(report["target_candidate_net_pnl_usd"], 0.0)
            self.assertGreaterEqual(report["target_candidate_profit_factor"], 1.0)
            self.assertTrue(report["next_limited_monte_carlo_walk_forward_review_allowed"])
            self.assertFalse(report["next_runtime_exit_logic_change_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sim = root / "sim"
            sim.mkdir()
            report = run_exit_repair_robustness_precheck_review(
                simulation_dir=sim,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["exit_repair_robustness_precheck_passed"])
            self.assertIn("SOURCE_EXIT_REPAIR_SIMULATION_REPORT_MISSING", report["blocker_summary"])

    def test_no_runtime_or_order_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sim = self._write_source(root)
            report = run_exit_repair_robustness_precheck_review(
                simulation_dir=sim,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["paper_close_order_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["runtime_publish_allowed"])
            self.assertFalse(report["config_write_allowed"])
            self.assertFalse(report["runtime_exit_logic_change_applied"])
            self.assertFalse(report["parameter_change_applied"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_exit_repair_robustness_precheck_review))


if __name__ == "__main__":
    unittest.main()
