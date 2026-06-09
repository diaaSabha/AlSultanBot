from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.exit_repair_paper_lifecycle_shadow_evaluation_mega_pack import (
    run_default_exit_repair_paper_lifecycle_shadow_evaluation_mega_pack,
    run_exit_repair_paper_lifecycle_shadow_evaluation_mega_pack,
)
from tools.audit_step_r13_32_lifecycle_shadow_evaluation import run_audit


class ExitRepairPaperLifecycleShadowEvaluationMegaPackTests(unittest.TestCase):
    def _write_source(self, root: Path):
        obs = root / "obs"
        bridge = root / "bridge"
        shadow = root / "shadow"
        pos = root / "pos"
        obs.mkdir()
        bridge.mkdir()
        shadow.mkdir()
        pos.mkdir()

        (obs / "exit_repair_observation_only_integration_report.json").write_text(json.dumps({
            "exit_repair_observation_only_integration_decision": "EXIT_REPAIR_OBSERVATION_ONLY_INTEGRATION_READY_FOR_PAPER_LIFECYCLE_SHADOW_EVALUATION_MEGA_PACK",
            "observation_feed_count": 120,
        }), encoding="utf-8")
        (bridge / "exit_repair_virtual_trader_readonly_bridge_report.json").write_text(json.dumps({
            "exit_repair_virtual_trader_readonly_bridge_decision": "EXIT_REPAIR_VIRTUAL_TRADER_READONLY_BRIDGE_READY_FOR_OBSERVATION_ONLY_INTEGRATION_REVIEW",
        }), encoding="utf-8")
        (shadow / "exit_repair_shadow_replay_contract_validation_report.json").write_text(json.dumps({
            "exit_repair_shadow_replay_contract_validation_decision": "EXIT_REPAIR_SHADOW_REPLAY_CONTRACT_VALIDATION_READY_FOR_VIRTUAL_TRADER_READONLY_BRIDGE_REVIEW",
        }), encoding="utf-8")

        obs_rows = []
        pos_rows = []
        for i in range(120):
            repaired = 0.40 if i % 5 != 0 else -0.10
            original = repaired - 0.25
            repaired_bps = repaired / 400.0 * 10000.0
            original_bps = original / 400.0 * 10000.0
            obs_rows.append({
                "observation_id": f"OBS-{i}",
                "paper_exit_decision_id": f"EXIT-{i}",
                "symbol": ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"][i % 4],
                "timeframe": "15m" if i % 2 == 0 else "1h",
                "market_state": "BREAKOUT_EXPANSION" if i % 3 else "RANGE_MEAN_REVERSION",
                "target_candidate_id": "COMBINED_BALANCED_BREATHING_ROOM",
                "observed_shadow_net_pnl_usd": str(repaired),
                "observed_shadow_net_bps": str(repaired_bps),
                "source_shadow_replay_match": "True",
            })
            pos_rows.append({
                "paper_exit_decision_id": f"EXIT-{i}",
                "original_exit_net_pnl_usd": str(original),
                "original_exit_net_bps": str(original_bps),
            })
        with (obs / "exit_repair_observation_feed.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(obs_rows[0].keys()))
            writer.writeheader()
            writer.writerows(obs_rows)
        with (pos / "paper_position_lifecycle_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(pos_rows[0].keys()))
            writer.writeheader()
            writer.writerows(pos_rows)
        return obs, bridge, shadow, pos

    def test_lifecycle_shadow_evaluation_passes_with_observation_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            obs, bridge, shadow, pos = self._write_source(root)
            report = run_exit_repair_paper_lifecycle_shadow_evaluation_mega_pack(
                observation_dir=obs,
                bridge_dir=bridge,
                shadow_dir=shadow,
                output_dir=root / "out",
                overwrite=True,
                position_dirs=[pos],
            )
            self.assertTrue(report["exit_repair_paper_lifecycle_shadow_evaluation_passed"], report)
            self.assertEqual(report["target_candidate_id"], "COMBINED_BALANCED_BREATHING_ROOM")
            self.assertEqual(report["lifecycle_shadow_record_count"], 120)
            self.assertTrue(report["position_source_found"])
            self.assertGreater(report["shadow_delta_total_net_pnl_usd"], 0)
            self.assertEqual(report["readonly_guard_pass_percent"], 100.0)
            self.assertEqual(report["no_influence_guard_pass_percent"], 100.0)
            self.assertTrue(report["next_controlled_paper_mode_readiness_review_allowed"])
            self.assertFalse(report["next_runtime_exit_logic_change_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_exit_repair_paper_lifecycle_shadow_evaluation_mega_pack(
                observation_dir=root / "missing_obs",
                bridge_dir=root / "missing_bridge",
                shadow_dir=root / "missing_shadow",
                output_dir=root / "out",
                overwrite=True,
                position_dirs=[root / "missing_pos"],
            )
            self.assertFalse(report["exit_repair_paper_lifecycle_shadow_evaluation_passed"])
            self.assertIn("SOURCE_OBSERVATION_REPORT_MISSING", report["blocker_summary"])

    def test_no_runtime_or_order_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            obs, bridge, shadow, pos = self._write_source(root)
            report = run_exit_repair_paper_lifecycle_shadow_evaluation_mega_pack(
                observation_dir=obs,
                bridge_dir=bridge,
                shadow_dir=shadow,
                output_dir=root / "out",
                overwrite=True,
                position_dirs=[pos],
            )
            self.assertFalse(report["paper_close_order_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["runtime_publish_allowed"])
            self.assertFalse(report["config_write_allowed"])
            self.assertFalse(report["runtime_exit_logic_change_applied"])
            self.assertFalse(report["parameter_change_applied"])
            self.assertFalse(report["shadow_evaluation_influence_allowed"])
            self.assertFalse(report["bridge_influence_allowed"])
            self.assertFalse(report["observation_influence_allowed"])
            self.assertFalse(report["virtual_trader_decision_override_allowed"])
            self.assertFalse(report["orchestrator_influence_allowed"])
            self.assertFalse(report["risk_engine_influence_allowed"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_exit_repair_paper_lifecycle_shadow_evaluation_mega_pack))


if __name__ == "__main__":
    unittest.main()
