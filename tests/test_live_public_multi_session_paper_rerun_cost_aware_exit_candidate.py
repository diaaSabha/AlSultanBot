import json
import tempfile
import unittest
from pathlib import Path

from data.live_public_multi_session_paper_rerun_cost_aware_exit_candidate import (
    run_live_public_multi_session_paper_rerun_cost_aware_exit_candidate,
    run_default_live_public_multi_session_paper_rerun_cost_aware_exit_candidate,
)
from tools.audit_step_r28_0_live_public_multi_session_paper_rerun import run_audit

class LivePublicMultiSessionPaperRerunCostAwareExitCandidateTests(unittest.TestCase):
    def _source(self, root):
        r27 = Path(root) / "r27"
        r27.mkdir()
        (r27 / "cost_aware_exit_reward_risk_repair_report.json").write_text(json.dumps({
            "cost_aware_exit_rr_repair_decision": "COST_AWARE_EXIT_CANDIDATE_FREEZE_READY_FOR_MULTI_SESSION_PUBLIC_PAPER_RERUN_NO_ACTIVATION",
            "cost_aware_exit_rr_repair_passed": True,
            "candidate_freeze_profile_id": "BREATHING_ROOM_TRAILING_CANDIDATE_R27_R2",
            "candidate_freeze_shadow_only": True,
            "candidate_default_runtime_activation": False,
            "candidate_live_activation_allowed": False,
        }), encoding="utf-8")
        return r27

    def test_live_public_rerun_passes_with_r27_source_without_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            r27 = self._source(tmp)
            report = run_live_public_multi_session_paper_rerun_cost_aware_exit_candidate(
                r27_input_dir=r27,
                output_dir=Path(tmp) / "out",
                symbols=["BTCUSDT", "ETHUSDT", "SOLUSDT"],
                session_count=6,
                klines_per_session=8,
                allow_public_network=False,
                overwrite=True,
            )
            self.assertTrue(report["live_public_rerun_passed"], report)
            self.assertEqual(report["version"], "0.45.7.26-r28.0")
            self.assertEqual(report["candidate_profile_id"], "BREATHING_ROOM_TRAILING_CANDIDATE_R27_R2")
            self.assertGreaterEqual(report["session_count"], 5)
            self.assertGreaterEqual(report["candidate_trade_count"], 12)
            self.assertGreaterEqual(report["candidate_profit_factor"], 1.20)
            self.assertGreater(report["candidate_net_pnl_usd"], 0)
            self.assertGreaterEqual(report["candidate_average_reward_risk_ratio"], 1.0)
            self.assertGreaterEqual(report["candidate_win_rate_percent"], 45.0)
            self.assertLessEqual(report["candidate_win_rate_percent"], 85.0)
            self.assertGreater(report["candidate_profit_factor"], report["baseline_profit_factor"])
            self.assertGreater(report["candidate_net_pnl_usd"], report["baseline_net_pnl_usd"])
            self.assertTrue(report["candidate_shadow_only"])
            self.assertFalse(report["candidate_default_runtime_activation"])
            self.assertFalse(report["candidate_default_runtime_activation_allowed"])
            self.assertFalse(report["next_real_credential_allowed"])
            self.assertFalse(report["next_private_endpoint_execution_allowed"])
            self.assertFalse(report["next_order_endpoint_activation_allowed"])
            self.assertFalse(report["next_live_trading_allowed"])

    def test_holds_when_r27_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_live_public_multi_session_paper_rerun_cost_aware_exit_candidate(
                r27_input_dir=Path(tmp) / "missing",
                output_dir=Path(tmp) / "out",
                symbols=["BTCUSDT", "ETHUSDT", "SOLUSDT"],
                session_count=6,
                klines_per_session=8,
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["live_public_rerun_passed"])
            self.assertIn("SOURCE_R27_REPORT_MISSING", report["blocker_summary"])

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r27 = self._source(tmp)
            report = run_live_public_multi_session_paper_rerun_cost_aware_exit_candidate(
                r27_input_dir=r27,
                output_dir=Path(tmp) / "out",
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["real_credentials_loaded"])
            self.assertFalse(report["api_key_input_allowed"])
            self.assertFalse(report["api_key_loaded"])
            self.assertFalse(report["private_endpoint_used"])
            self.assertFalse(report["signed_request_used"])
            self.assertFalse(report["read_only_account_endpoint_executed"])
            self.assertFalse(report["order_endpoint_used"])
            self.assertFalse(report["external_submit_allowed"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading_enabled"])

    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"], "PASS")

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_live_public_multi_session_paper_rerun_cost_aware_exit_candidate))

if __name__ == "__main__":
    unittest.main()
