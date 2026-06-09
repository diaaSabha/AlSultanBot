from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.exit_repair_shadow_replay_contract_validation import (
    run_default_exit_repair_shadow_replay_contract_validation,
    run_exit_repair_shadow_replay_contract_validation,
)
from tools.audit_step_r13_30_r7_shadow_replay import run_audit


class ExitRepairShadowReplayContractValidationTests(unittest.TestCase):
    def _write_source(self, root: Path):
        freeze = root / "freeze"
        sim = root / "sim"
        mc = root / "mc"
        freeze.mkdir()
        sim.mkdir()
        mc.mkdir()

        (freeze / "exit_repair_contract_freeze_report.json").write_text(json.dumps({
            "exit_repair_contract_freeze_decision": "EXIT_REPAIR_CONTRACT_FREEZE_READY_FOR_SHADOW_REPLAY_CONTRACT_VALIDATION",
            "runtime_publish_allowed": False,
            "config_write_allowed": False,
        }), encoding="utf-8")
        (freeze / "exit_repair_frozen_contract_spec.json").write_text(json.dumps({
            "contract_id": "EXIT-REPAIR-CONTRACT-R13-30-R6-COMBINED-BALANCED-BREATHING-ROOM",
            "candidate_id": "COMBINED_BALANCED_BREATHING_ROOM",
            "activation_state": {
                "shadow_replay_contract_validation_allowed": True,
                "runtime_exit_logic_change_allowed": False,
                "paper_close_order_allowed": False,
                "real_order_allowed": False,
            },
        }), encoding="utf-8")
        (sim / "exit_logic_repair_candidate_simulation_report.json").write_text(json.dumps({
            "exit_logic_repair_candidate_simulation_decision": "EXIT_LOGIC_REPAIR_CANDIDATE_SIMULATION_READY_FOR_ROBUSTNESS_PRECHECK_REVIEW",
        }), encoding="utf-8")

        rows = []
        values = []
        bps_values = []
        for i in range(120):
            value = 0.375 if i % 5 != 0 else 0.0
            approved = 400.0
            values.append(value)
            bps_values.append(value / approved * 10000.0)
            rows.append({
                "candidate_id": "COMBINED_BALANCED_BREATHING_ROOM",
                "paper_exit_decision_id": f"EXIT-{i}",
                "symbol": ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"][i % 4],
                "timeframe": "15m" if i % 2 == 0 else "1h",
                "market_state": "BREAKOUT_EXPANSION" if i % 3 else "RANGE_MEAN_REVERSION",
                "approved_notional_usd": str(approved),
                "repaired_net_pnl_usd": str(value),
                "repaired_net_bps": str(value / approved * 10000.0),
            })
        with (sim / "exit_logic_repair_candidate_simulation_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

        gains = sum(v for v in values if v > 0)
        losses = abs(sum(v for v in values if v < 0))
        profit_factor = 999.0 if losses == 0 and gains > 0 else (gains / losses if losses else 0.0)
        (mc / "exit_repair_limited_monte_carlo_walk_forward_report.json").write_text(json.dumps({
            "exit_repair_limited_monte_carlo_walk_forward_decision": "EXIT_REPAIR_LIMITED_MONTE_CARLO_WALK_FORWARD_READY_FOR_EXIT_REPAIR_CONTRACT_FREEZE_REVIEW",
            "target_net_pnl_usd": sum(values),
            "target_profit_factor": profit_factor,
            "target_average_net_bps": sum(bps_values) / len(bps_values),
        }), encoding="utf-8")
        return freeze, sim, mc

    def test_shadow_replay_passes_with_frozen_contract_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            freeze, sim, mc = self._write_source(root)
            report = run_exit_repair_shadow_replay_contract_validation(
                freeze_dir=freeze,
                simulation_dir=sim,
                mc_wf_dir=mc,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["exit_repair_shadow_replay_contract_validation_passed"], report)
            self.assertEqual(report["target_candidate_id"], "COMBINED_BALANCED_BREATHING_ROOM")
            self.assertEqual(report["shadow_replay_record_count"], 120)
            self.assertEqual(report["shadow_replay_match_percent"], 100.0)
            self.assertTrue(report["replay_net_pnl_reconciliation_passed"])
            self.assertTrue(report["replay_profit_factor_reconciliation_passed"])
            self.assertTrue(report["replay_average_bps_reconciliation_passed"])
            self.assertTrue(report["next_virtual_trader_readonly_bridge_review_allowed"])
            self.assertFalse(report["next_runtime_exit_logic_change_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_exit_repair_shadow_replay_contract_validation(
                freeze_dir=root / "missing",
                simulation_dir=root / "missing_sim",
                mc_wf_dir=root / "missing_mc",
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["exit_repair_shadow_replay_contract_validation_passed"])
            self.assertIn("SOURCE_CONTRACT_FREEZE_REPORT_MISSING", report["blocker_summary"])

    def test_no_runtime_or_order_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            freeze, sim, mc = self._write_source(root)
            report = run_exit_repair_shadow_replay_contract_validation(
                freeze_dir=freeze,
                simulation_dir=sim,
                mc_wf_dir=mc,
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
        self.assertTrue(callable(run_default_exit_repair_shadow_replay_contract_validation))


if __name__ == "__main__":
    unittest.main()
