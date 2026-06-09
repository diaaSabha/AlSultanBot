import json
import tempfile
import unittest
from pathlib import Path

from data.live_public_paper_observation_staleness_review_r60_14 import build_staleness_diagnostic, run
from tools.audit_r60_14_open_observation_staleness_review import run_audit


class R6014OpenObservationStalenessReviewTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS")
        self.assertEqual(report["fail_count"], 0)

    def test_detects_no_closure_after_60_losing_open_observation(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "r60_14_latest_runtime_status.json").write_text(json.dumps({
                "r60_14_passed": True,
                "completed_cycle_count": 60,
                "closed_observation_count": 0,
                "open_observation_count": 1,
                "final_position_state": "OPEN_PAPER_OBSERVATION",
                "final_unrealized_or_realized_pnl_usd": -0.12491669,
                "lwm_pnl_usd": -0.16563178,
                "hwm_pnl_usd": 0.00184606,
                "hwm_move_atr_from_entry": 0.00767216,
                "fetch_failure_count": 0,
                "exit_engine_config": {
                    "profit_lock_arm_atr": 0.2,
                    "hard_hwm_safety_guard_enabled": False,
                    "negative_streak_limit": None,
                    "adverse_pnl_limit_fraction": 0.6,
                },
            }), encoding="utf-8")
            report = build_staleness_diagnostic(root)
            self.assertTrue(report["staleness_confirmed"])
            self.assertTrue(report["exit_non_closure_confirmed"])
            self.assertFalse(report["continue_blind_collection_allowed"])
            self.assertEqual(report["next_step_allowed"], "R60_15_EXIT_CANDIDATE_REPAIR_CONTRACT_NO_PARAMETER_PUBLISH")
            self.assertIn("NO_CLOSURE_AFTER_60_CYCLES", report["diagnostic_flags"])
            self.assertFalse(report["private_endpoint_used"])
            self.assertFalse(report["signed_request_used"])
            self.assertFalse(report["order_endpoint_used"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading"])

    def test_continue_when_closure_exists(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "r60_14_latest_runtime_status.json").write_text(json.dumps({
                "r60_14_passed": True,
                "completed_cycle_count": 60,
                "closed_observation_count": 1,
                "open_observation_count": 0,
                "final_position_state": "CLOSED_PAPER_OBSERVATION",
                "final_unrealized_or_realized_pnl_usd": 0.05,
                "hwm_move_atr_from_entry": 0.3,
                "exit_engine_config": {
                    "profit_lock_arm_atr": 0.2,
                    "hard_hwm_safety_guard_enabled": False,
                    "negative_streak_limit": None,
                },
            }), encoding="utf-8")
            report = run(memory_dir=root, overwrite=True, progress=False)
            self.assertFalse(report["staleness_confirmed"])
            self.assertTrue(report["continue_blind_collection_allowed"])
            self.assertTrue((root / "r60_14_review_open_observation_staleness_report.json").exists())


if __name__ == "__main__":
    unittest.main()
