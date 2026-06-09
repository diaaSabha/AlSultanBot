from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.exit_repair_limited_monte_carlo_walk_forward_review import (
    run_default_exit_repair_limited_monte_carlo_walk_forward_review,
    run_exit_repair_limited_monte_carlo_walk_forward_review,
)
from tools.audit_step_r13_30_r5_limited_mc_wf import run_audit


class ExitRepairLimitedMonteCarloWalkForwardReviewTests(unittest.TestCase):
    def _write_source(self, root: Path):
        pre = root / "pre"
        sim = root / "sim"
        pre.mkdir()
        sim.mkdir()
        (pre / "exit_repair_robustness_precheck_report.json").write_text(json.dumps({
            "exit_repair_robustness_precheck_decision": "EXIT_REPAIR_ROBUSTNESS_PRECHECK_READY_FOR_LIMITED_MONTE_CARLO_WALK_FORWARD_REVIEW",
            "runtime_publish_allowed": False,
            "config_write_allowed": False,
        }), encoding="utf-8")
        (sim / "exit_logic_repair_candidate_simulation_report.json").write_text(json.dumps({
            "exit_logic_repair_candidate_simulation_decision": "EXIT_LOGIC_REPAIR_CANDIDATE_SIMULATION_READY_FOR_ROBUSTNESS_PRECHECK_REVIEW",
            "runtime_publish_allowed": False,
            "config_write_allowed": False,
        }), encoding="utf-8")

        rows = []
        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "AVAXUSDT"]
        for i in range(120):
            value = 0.55 if i % 5 != 0 else -0.22
            approved = 400.0
            rows.append({
                "candidate_id": "COMBINED_BALANCED_BREATHING_ROOM",
                "candidate_name": "Combined Balanced Breathing Room",
                "paper_exit_decision_id": f"EXIT-{i}",
                "symbol": symbols[i % len(symbols)],
                "timeframe": "15m" if i % 2 == 0 else "1h",
                "market_state": "BREAKOUT_EXPANSION" if i % 3 else "RANGE_MEAN_REVERSION",
                "approved_notional_usd": str(approved),
                "repaired_net_pnl_usd": str(value),
                "repaired_net_bps": str(value / approved * 10000.0),
                "paper_close_order_created": "False",
                "real_order_request_created": "False",
            })
        with (sim / "exit_logic_repair_candidate_simulation_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return pre, sim

    def test_limited_mc_wf_passes_with_precheck_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pre, sim = self._write_source(root)
            report = run_exit_repair_limited_monte_carlo_walk_forward_review(
                precheck_dir=pre,
                simulation_dir=sim,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["exit_repair_limited_monte_carlo_walk_forward_passed"], report)
            self.assertEqual(report["target_candidate_id"], "COMBINED_BALANCED_BREATHING_ROOM")
            self.assertGreater(report["mc_pass_share_percent"], 70.0)
            self.assertGreater(report["wf_pass_share_percent"], 70.0)
            self.assertTrue(report["next_exit_repair_contract_freeze_review_allowed"])
            self.assertFalse(report["next_runtime_exit_logic_change_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pre = root / "pre"
            sim = root / "sim"
            pre.mkdir()
            sim.mkdir()
            report = run_exit_repair_limited_monte_carlo_walk_forward_review(
                precheck_dir=pre,
                simulation_dir=sim,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["exit_repair_limited_monte_carlo_walk_forward_passed"])
            self.assertIn("SOURCE_ROBUSTNESS_PRECHECK_REPORT_MISSING", report["blocker_summary"])

    def test_no_runtime_or_order_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pre, sim = self._write_source(root)
            report = run_exit_repair_limited_monte_carlo_walk_forward_review(
                precheck_dir=pre,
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
        self.assertTrue(callable(run_default_exit_repair_limited_monte_carlo_walk_forward_review))


if __name__ == "__main__":
    unittest.main()
