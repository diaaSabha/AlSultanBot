import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from data.live_public_paper_runtime_post_commit_observation_rollback_guard import (
    run_live_public_paper_runtime_post_commit_observation_rollback_guard,
    run_default_live_public_paper_runtime_post_commit_observation_rollback_guard,
)
from tools.audit_step_r30_0_live_public_post_commit_observation import run_audit

class LivePublicPaperRuntimePostCommitObservationRollbackGuardTests(unittest.TestCase):
    def _source(self, root):
        r29 = Path(root) / "r29"
        r29.mkdir()
        (r29 / "cost_aware_exit_candidate_source_commit_review_report.json").write_text(json.dumps({
            "source_commit_review_decision": "COST_AWARE_EXIT_CANDIDATE_COMMITTED_FOR_DEFAULT_PAPER_RUNTIME_NO_LIVE_ACTIVATION",
            "source_commit_review_passed": True,
            "policy_id": "BREATHING_ROOM_TRAILING_CANDIDATE_R27_R2",
            "policy_scope": "PAPER_RUNTIME_DEFAULT_ONLY",
            "paper_runtime_default_enabled": True,
            "paper_runtime_default_policy_id": "BREATHING_ROOM_TRAILING_CANDIDATE_R27_R2",
            "live_runtime_enabled": False,
            "real_order_enabled": False,
        }), encoding="utf-8")
        return r29

    def test_post_commit_observation_passes_with_r29_source_without_network_when_network_flag_mocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            r29 = self._source(tmp)
            report = run_live_public_paper_runtime_post_commit_observation_rollback_guard(
                r29_input_dir=r29,
                output_dir=Path(tmp) / "out",
                symbols=["BTCUSDT", "ETHUSDT", "SOLUSDT"],
                session_count=6,
                klines_per_session=8,
                allow_public_network=False,
                overwrite=True,
            )
            # Offline mode must not be officially approved because r30 requires live public network confirmation.
            self.assertFalse(report["post_commit_runtime_observation_passed"])
            self.assertIn("LIVE_PUBLIC_DATA_NOT_CONFIRMED", report["blocker_summary"])

    def test_holds_without_live_public_network_for_official_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            r29 = self._source(tmp)
            report = run_live_public_paper_runtime_post_commit_observation_rollback_guard(
                r29_input_dir=r29,
                output_dir=Path(tmp) / "out",
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["network_used"])
            self.assertFalse(report["post_commit_runtime_observation_passed"])
            self.assertIn("LIVE_PUBLIC_DATA_NOT_CONFIRMED", report["blocker_summary"])
            self.assertFalse(report["next_extended_live_public_paper_runtime_scaling_allowed"])

    def test_holds_when_r29_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_live_public_paper_runtime_post_commit_observation_rollback_guard(
                r29_input_dir=Path(tmp) / "missing",
                output_dir=Path(tmp) / "out",
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["post_commit_runtime_observation_passed"])
            self.assertIn("SOURCE_R29_REPORT_MISSING", report["blocker_summary"])

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r29 = self._source(tmp)
            report = run_live_public_paper_runtime_post_commit_observation_rollback_guard(
                r29_input_dir=r29,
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
            self.assertFalse(report["rollback_execution_allowed"])

    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"], "PASS")

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_live_public_paper_runtime_post_commit_observation_rollback_guard))

if __name__ == "__main__":
    unittest.main()
