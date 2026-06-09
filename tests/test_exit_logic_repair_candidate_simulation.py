from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.exit_logic_repair_candidate_simulation import (
    run_default_exit_logic_repair_candidate_simulation,
    run_exit_logic_repair_candidate_simulation,
)
from tools.audit_step_r13_30_r3_exit_repair_simulation import run_audit


class ExitLogicRepairCandidateSimulationTests(unittest.TestCase):
    def _write_source(self, root: Path):
        attr = root / "attr"
        exit_dir = root / "exit"
        attr.mkdir()
        exit_dir.mkdir()

        (attr / "cost_aware_exit_profitability_repair_attribution_report.json").write_text(json.dumps({
            "cost_aware_exit_profitability_repair_attribution_decision": "COST_AWARE_EXIT_PROFITABILITY_REPAIR_ATTRIBUTION_READY_FOR_EXIT_LOGIC_REPAIR_CANDIDATE_SIMULATION",
            "attribution_coverage_percent": 100.0,
            "runtime_publish_allowed": False,
            "config_write_allowed": False,
        }), encoding="utf-8")
        (exit_dir / "paper_exit_decision_performance_review_mega_report.json").write_text(json.dumps({
            "paper_exit_decision_performance_review_mega_decision": "PAPER_EXIT_DECISION_PERFORMANCE_REVIEW_MEGA_HELD_FOR_POSITION_LIFECYCLE_REPAIR",
            "runtime_publish_allowed": False,
            "config_write_allowed": False,
        }), encoding="utf-8")

        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "AVAXUSDT"]
        rows = []
        exit_rows = []
        for i in range(50):
            gross = 0.62 if i % 4 != 0 else -0.80
            fee = 0.72
            net = gross - fee
            approved = 400.0
            gross_bps = gross / approved * 10000.0
            net_bps = net / approved * 10000.0
            issue = "THIN_WINNER_EXIT_TOO_EARLY" if gross > 0 else "NEGATIVE_EXIT_MOVE_NEEDS_FASTER_DEFENSE"
            failure = "POSITIVE_AFTER_COSTS" if net > 0 else "EXIT_MOVE_NEGATIVE_BEFORE_COSTS"
            row = {
                "paper_exit_decision_id": f"EXIT-{i}",
                "paper_position_id": f"POS-{i}",
                "symbol": symbols[i % len(symbols)],
                "timeframe": "15m" if i % 2 == 0 else "1h",
                "market_state": "BREAKOUT_EXPANSION" if i % 3 else "RANGE_MEAN_REVERSION",
                "exit_reason": "SIMULATED_TRAILING_TAKE_PROFIT" if i % 4 else "SIMULATED_PROTECTIVE_STOP",
                "win_loss_status": "WIN" if net > 0 else "LOSS",
                "approved_notional_usd": str(approved),
                "gross_pnl_usd": str(gross),
                "total_fee_usd": str(fee),
                "slippage_cost_usd": "0.05",
                "net_realized_pnl_usd": str(net),
                "gross_pnl_bps": str(gross_bps),
                "net_pnl_bps": str(net_bps),
                "winner_breathing_room_issue": issue,
                "profitability_failure_reason": failure,
            }
            rows.append(row)
            exit_rows.append({
                "paper_exit_decision_id": f"EXIT-{i}",
                "exit_decision_status": "PAPER_EXIT_DECISION_SIMULATED",
            })

        with (attr / "exit_cost_attribution_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        with (exit_dir / "paper_exit_decision_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(exit_rows[0].keys()))
            writer.writeheader()
            writer.writerows(exit_rows)
        return attr, exit_dir

    def test_repair_candidate_simulation_passes_with_attribution_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attr, exit_dir = self._write_source(root)
            report = run_exit_logic_repair_candidate_simulation(
                attribution_dir=attr,
                exit_dir=exit_dir,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["exit_logic_repair_candidate_simulation_passed"], report)
            self.assertTrue(report["best_candidate_found"], report)
            self.assertGreater(report["best_candidate_net_pnl_usd"], 0.0)
            self.assertGreater(report["best_candidate_profit_factor"], 1.0)
            self.assertTrue(report["time_decay_candidate_tested"])
            self.assertTrue(report["atr_trailing_candidate_tested"])
            self.assertTrue(report["hold_veto_noise_filter_tested"])
            self.assertFalse(report["next_full_monte_carlo_walk_forward_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attr = root / "attr"
            exit_dir = root / "exit"
            attr.mkdir()
            exit_dir.mkdir()
            report = run_exit_logic_repair_candidate_simulation(
                attribution_dir=attr,
                exit_dir=exit_dir,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["exit_logic_repair_candidate_simulation_passed"])
            self.assertIn("SOURCE_ATTRIBUTION_REPORT_MISSING", report["blocker_summary"])

    def test_no_runtime_or_order_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attr, exit_dir = self._write_source(root)
            report = run_exit_logic_repair_candidate_simulation(
                attribution_dir=attr,
                exit_dir=exit_dir,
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
        self.assertTrue(callable(run_default_exit_logic_repair_candidate_simulation))


if __name__ == "__main__":
    unittest.main()
