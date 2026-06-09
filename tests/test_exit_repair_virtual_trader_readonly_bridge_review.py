from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.exit_repair_virtual_trader_readonly_bridge_review import (
    run_default_exit_repair_virtual_trader_readonly_bridge_review,
    run_exit_repair_virtual_trader_readonly_bridge_review,
)
from tools.audit_step_r13_30_r8_vt_readonly_bridge import run_audit


class ExitRepairVirtualTraderReadOnlyBridgeReviewTests(unittest.TestCase):
    def _write_source(self, root: Path):
        shadow = root / "shadow"
        freeze = root / "freeze"
        shadow.mkdir()
        freeze.mkdir()
        (shadow / "exit_repair_shadow_replay_contract_validation_report.json").write_text(json.dumps({
            "exit_repair_shadow_replay_contract_validation_decision": "EXIT_REPAIR_SHADOW_REPLAY_CONTRACT_VALIDATION_READY_FOR_VIRTUAL_TRADER_READONLY_BRIDGE_REVIEW",
            "shadow_replay_record_count": 120,
            "runtime_publish_allowed": False,
            "config_write_allowed": False,
        }), encoding="utf-8")
        (freeze / "exit_repair_contract_freeze_report.json").write_text(json.dumps({
            "exit_repair_contract_freeze_decision": "EXIT_REPAIR_CONTRACT_FREEZE_READY_FOR_SHADOW_REPLAY_CONTRACT_VALIDATION",
            "runtime_publish_allowed": False,
            "config_write_allowed": False,
        }), encoding="utf-8")
        (freeze / "exit_repair_frozen_contract_spec.json").write_text(json.dumps({
            "contract_id": "EXIT-REPAIR-CONTRACT-R13-30-R6-COMBINED-BALANCED-BREATHING-ROOM",
            "candidate_id": "COMBINED_BALANCED_BREATHING_ROOM",
            "activation_state": {
                "runtime_exit_logic_change_allowed": False,
                "paper_close_order_allowed": False,
                "real_order_allowed": False,
            },
        }), encoding="utf-8")
        rows = []
        for i in range(120):
            value = 0.40 if i % 5 != 0 else -0.10
            approved = 400.0
            rows.append({
                "paper_exit_decision_id": f"EXIT-{i}",
                "symbol": ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"][i % 4],
                "timeframe": "15m" if i % 2 == 0 else "1h",
                "market_state": "BREAKOUT_EXPANSION" if i % 3 else "RANGE_MEAN_REVERSION",
                "frozen_candidate_id": "COMBINED_BALANCED_BREATHING_ROOM",
                "shadow_replayed_net_pnl_usd": str(value),
                "shadow_replayed_net_bps": str(value / approved * 10000.0),
                "replay_match": "True",
            })
        with (shadow / "exit_repair_shadow_replay_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return shadow, freeze

    def test_vt_readonly_bridge_passes_with_shadow_replay_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shadow, freeze = self._write_source(root)
            report = run_exit_repair_virtual_trader_readonly_bridge_review(
                shadow_dir=shadow,
                freeze_dir=freeze,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["exit_repair_virtual_trader_readonly_bridge_passed"], report)
            self.assertEqual(report["target_candidate_id"], "COMBINED_BALANCED_BREATHING_ROOM")
            self.assertEqual(report["bridge_advisory_count"], 120)
            self.assertEqual(report["bridge_advisory_coverage_percent"], 100.0)
            self.assertEqual(report["source_shadow_replay_match_percent"], 100.0)
            self.assertEqual(report["readonly_guard_pass_percent"], 100.0)
            self.assertTrue(report["next_observation_only_integration_review_allowed"])
            self.assertFalse(report["next_runtime_exit_logic_change_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_exit_repair_virtual_trader_readonly_bridge_review(
                shadow_dir=root / "missing_shadow",
                freeze_dir=root / "missing_freeze",
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["exit_repair_virtual_trader_readonly_bridge_passed"])
            self.assertIn("SOURCE_SHADOW_REPLAY_REPORT_MISSING", report["blocker_summary"])

    def test_no_runtime_or_order_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shadow, freeze = self._write_source(root)
            report = run_exit_repair_virtual_trader_readonly_bridge_review(
                shadow_dir=shadow,
                freeze_dir=freeze,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["paper_close_order_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["runtime_publish_allowed"])
            self.assertFalse(report["config_write_allowed"])
            self.assertFalse(report["runtime_exit_logic_change_applied"])
            self.assertFalse(report["parameter_change_applied"])
            self.assertFalse(report["bridge_influence_allowed"])
            self.assertFalse(report["virtual_trader_decision_override_allowed"])
            self.assertFalse(report["orchestrator_influence_allowed"])
            self.assertFalse(report["risk_engine_influence_allowed"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_exit_repair_virtual_trader_readonly_bridge_review))


if __name__ == "__main__":
    unittest.main()
