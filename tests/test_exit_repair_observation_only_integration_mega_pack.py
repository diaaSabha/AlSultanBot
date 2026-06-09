from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.exit_repair_observation_only_integration_mega_pack import (
    run_default_exit_repair_observation_only_integration_mega_pack,
    run_exit_repair_observation_only_integration_mega_pack,
)
from tools.audit_step_r13_31_observation_only_integration import run_audit


class ExitRepairObservationOnlyIntegrationMegaPackTests(unittest.TestCase):
    def _write_source(self, root: Path):
        bridge = root / "bridge"
        shadow = root / "shadow"
        freeze = root / "freeze"
        bridge.mkdir()
        shadow.mkdir()
        freeze.mkdir()

        (bridge / "exit_repair_virtual_trader_readonly_bridge_report.json").write_text(json.dumps({
            "exit_repair_virtual_trader_readonly_bridge_decision": "EXIT_REPAIR_VIRTUAL_TRADER_READONLY_BRIDGE_READY_FOR_OBSERVATION_ONLY_INTEGRATION_REVIEW",
            "bridge_advisory_count": 120,
            "runtime_publish_allowed": False,
            "config_write_allowed": False,
        }), encoding="utf-8")
        (shadow / "exit_repair_shadow_replay_contract_validation_report.json").write_text(json.dumps({
            "exit_repair_shadow_replay_contract_validation_decision": "EXIT_REPAIR_SHADOW_REPLAY_CONTRACT_VALIDATION_READY_FOR_VIRTUAL_TRADER_READONLY_BRIDGE_REVIEW",
            "shadow_replay_record_count": 120,
        }), encoding="utf-8")
        (freeze / "exit_repair_contract_freeze_report.json").write_text(json.dumps({
            "exit_repair_contract_freeze_decision": "EXIT_REPAIR_CONTRACT_FREEZE_READY_FOR_SHADOW_REPLAY_CONTRACT_VALIDATION",
        }), encoding="utf-8")

        rows = []
        for i in range(120):
            value = 0.40 if i % 5 != 0 else -0.10
            approved = 400.0
            state = "POSITIVE_AFTER_COSTS" if value > 0 else "NEGATIVE_AFTER_COSTS"
            rows.append({
                "bridge_advisory_id": f"VT-{i}",
                "paper_exit_decision_id": f"EXIT-{i}",
                "symbol": ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"][i % 4],
                "timeframe": "15m" if i % 2 == 0 else "1h",
                "market_state": "BREAKOUT_EXPANSION" if i % 3 else "RANGE_MEAN_REVERSION",
                "target_candidate_id": "COMBINED_BALANCED_BREATHING_ROOM",
                "advisory_profitability_state": state,
                "advisory_net_pnl_usd": str(value),
                "advisory_net_bps": str(value / approved * 10000.0),
                "source_shadow_replay_match": "True",
            })
        with (bridge / "exit_repair_vt_readonly_bridge_advisories.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

        shadow_rows = []
        for row in rows:
            shadow_rows.append({
                "paper_exit_decision_id": row["paper_exit_decision_id"],
                "symbol": row["symbol"],
                "timeframe": row["timeframe"],
                "market_state": row["market_state"],
                "frozen_candidate_id": "COMBINED_BALANCED_BREATHING_ROOM",
                "shadow_replayed_net_pnl_usd": row["advisory_net_pnl_usd"],
                "shadow_replayed_net_bps": row["advisory_net_bps"],
                "replay_match": "True",
            })
        with (shadow / "exit_repair_shadow_replay_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(shadow_rows[0].keys()))
            writer.writeheader()
            writer.writerows(shadow_rows)

        return bridge, shadow, freeze

    def test_observation_only_integration_passes_with_bridge_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bridge, shadow, freeze = self._write_source(root)
            report = run_exit_repair_observation_only_integration_mega_pack(
                bridge_dir=bridge,
                shadow_dir=shadow,
                freeze_dir=freeze,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["exit_repair_observation_only_integration_passed"], report)
            self.assertEqual(report["target_candidate_id"], "COMBINED_BALANCED_BREATHING_ROOM")
            self.assertEqual(report["observation_feed_count"], 120)
            self.assertEqual(report["observation_feed_coverage_percent"], 100.0)
            self.assertEqual(report["reporting_feed_created_percent"], 100.0)
            self.assertEqual(report["readonly_guard_pass_percent"], 100.0)
            self.assertEqual(report["no_influence_guard_pass_percent"], 100.0)
            self.assertEqual(report["advisory_vs_observation_match_percent"], 100.0)
            self.assertTrue(report["next_paper_lifecycle_shadow_evaluation_mega_pack_allowed"])
            self.assertFalse(report["next_runtime_exit_logic_change_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_exit_repair_observation_only_integration_mega_pack(
                bridge_dir=root / "missing_bridge",
                shadow_dir=root / "missing_shadow",
                freeze_dir=root / "missing_freeze",
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["exit_repair_observation_only_integration_passed"])
            self.assertIn("SOURCE_VT_READONLY_BRIDGE_REPORT_MISSING", report["blocker_summary"])

    def test_no_runtime_or_order_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bridge, shadow, freeze = self._write_source(root)
            report = run_exit_repair_observation_only_integration_mega_pack(
                bridge_dir=bridge,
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
            self.assertFalse(report["observation_influence_allowed"])
            self.assertFalse(report["virtual_trader_decision_override_allowed"])
            self.assertFalse(report["orchestrator_influence_allowed"])
            self.assertFalse(report["risk_engine_influence_allowed"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_exit_repair_observation_only_integration_mega_pack))


if __name__ == "__main__":
    unittest.main()
