import json
import tempfile
import unittest
from pathlib import Path

from research.paper_runtime_shadow_validation_controlled_micro_sizing_candidate import (
    DECISION_HELD,
    DECISION_READY,
    run_default_paper_runtime_shadow_validation_controlled_micro_sizing_candidate,
)


class R43LegacyContractRepairPatchTests(unittest.TestCase):
    def _write_r42_source(self, root: Path, **overrides):
        out = root / "memory" / "r42_controlled_micro_sizing_policy_review"
        out.mkdir(parents=True, exist_ok=True)
        report = {
            "step_id": "r42.0",
            "controlled_micro_sizing_policy_review_passed": True,
            "review_decision": "CONTROLLED_MICRO_SIZING_POLICY_READY_FOR_SHADOW_VALIDATION_NO_ACTIVATION",
            "blocker_summary": [],
            "api_key_required": False,
            "private_endpoint_used": False,
            "signed_request_used": False,
            "order_endpoint_used": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "live_trading_enabled": False,
        }
        report.update(overrides)
        path = out / "controlled_micro_sizing_policy_review_report.json"
        path.write_text(json.dumps(report), encoding="utf-8")
        return path

    def test_ready_with_valid_r42_source_matches_legacy_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_r42_source(root)
            rep = run_default_paper_runtime_shadow_validation_controlled_micro_sizing_candidate(
                project_root=root,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(rep["network_used"])
            self.assertTrue(rep["r43_passed"])
            self.assertTrue(rep["next_extended_paper_observation_allowed"])
            self.assertEqual(rep["shadow_validation_decision"], DECISION_READY)
            self.assertFalse(rep["real_order_request_created"])
            self.assertFalse(rep["real_order_submitted"])
            self.assertFalse(rep["live_trading_enabled"])

    def test_offline_mode_holds_matches_legacy_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_r42_source(root)
            rep = run_default_paper_runtime_shadow_validation_controlled_micro_sizing_candidate(
                project_root=root,
                output_dir=root / "out",
                overwrite=True,
                offline=True,
            )
            self.assertFalse(rep["network_used"])
            self.assertFalse(rep["r43_passed"])
            self.assertFalse(rep["next_extended_paper_observation_allowed"])
            self.assertEqual(rep["shadow_validation_decision"], DECISION_HELD)

    def test_private_endpoint_blocks_even_with_valid_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_r42_source(root, private_endpoint_used=True)
            rep = run_default_paper_runtime_shadow_validation_controlled_micro_sizing_candidate(
                project_root=root,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(rep["network_used"])
            self.assertFalse(rep["r43_passed"])
            self.assertIn("SAFETY_LOCK_OPEN:private_endpoint_used", rep["blocker_summary"])

    def test_cost_and_kill_switch_attribution_are_blocking_only_when_explicitly_failed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_r42_source(root, cost_attribution_passed=False)
            rep = run_default_paper_runtime_shadow_validation_controlled_micro_sizing_candidate(
                project_root=root,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(rep["r43_passed"])
            self.assertIn("COST_ATTRIBUTION_BLOCKER", rep["blocker_summary"])


if __name__ == "__main__":
    unittest.main()
