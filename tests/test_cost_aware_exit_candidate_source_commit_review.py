import json
import tempfile
import unittest
from pathlib import Path

from data.cost_aware_exit_candidate_source_commit_review import (
    run_cost_aware_exit_candidate_source_commit_review,
    run_default_cost_aware_exit_candidate_source_commit_review,
)
from execution.cost_aware_exit_candidate_policy import (
    evaluate_exit_policy_context,
    get_cost_aware_exit_policy_contract,
)
from tools.audit_step_r29_0_cost_aware_exit_candidate_source_commit import run_audit

class CostAwareExitCandidateSourceCommitReviewTests(unittest.TestCase):
    def _source(self, root):
        r28 = Path(root) / "r28"
        r28.mkdir()
        (r28 / "live_public_multi_session_paper_rerun_cost_aware_exit_candidate_report.json").write_text(json.dumps({
            "live_public_rerun_decision": "LIVE_PUBLIC_MULTI_SESSION_PAPER_RERUN_CANDIDATE_READY_FOR_SOURCE_COMMIT_REVIEW_NO_ACTIVATION",
            "live_public_rerun_passed": True,
            "candidate_profile_id": "BREATHING_ROOM_TRAILING_CANDIDATE_R27_R2",
            "candidate_profile_passed": True,
            "candidate_profit_factor": 2.313325,
            "candidate_net_pnl_usd": 0.91736388,
            "candidate_average_reward_risk_ratio": 1.652375,
            "candidate_vs_baseline_net_pnl_improvement_usd": 3.0743285,
            "candidate_shadow_only": True,
            "candidate_default_runtime_activation": False,
            "candidate_live_activation_allowed": False,
        }), encoding="utf-8")
        return r28

    def test_source_commit_passes_with_r28_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            r28 = self._source(tmp)
            report = run_cost_aware_exit_candidate_source_commit_review(r28, Path(tmp) / "out", True)
            self.assertTrue(report["source_commit_review_passed"], report)
            self.assertEqual(report["version"], "0.45.7.27-r29.0")
            self.assertEqual(report["policy_id"], "BREATHING_ROOM_TRAILING_CANDIDATE_R27_R2")
            self.assertTrue(report["source_commit_allowed"])
            self.assertTrue(report["paper_runtime_default_exit_policy_committed"])
            self.assertTrue(report["paper_runtime_default_enabled"])
            self.assertEqual(report["paper_runtime_default_policy_id"], "BREATHING_ROOM_TRAILING_CANDIDATE_R27_R2")
            self.assertFalse(report["live_runtime_enabled"])
            self.assertFalse(report["real_order_enabled"])
            self.assertTrue(report["paper_runtime_default_candidate_active"])
            self.assertFalse(report["candidate_live_activation_allowed"])
            self.assertFalse(report["live_readiness_allowed"])
            self.assertFalse(report["private_api_readiness_allowed"])
            self.assertTrue(report["next_paper_runtime_observation_after_commit_allowed"])
            self.assertFalse(report["next_real_credential_allowed"])
            self.assertFalse(report["next_private_endpoint_execution_allowed"])
            self.assertFalse(report["next_order_endpoint_activation_allowed"])
            self.assertFalse(report["next_real_order_allowed"])
            self.assertFalse(report["next_live_trading_allowed"])

    def test_holds_when_r28_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_cost_aware_exit_candidate_source_commit_review(Path(tmp) / "missing", Path(tmp) / "out", True)
            self.assertFalse(report["source_commit_review_passed"])
            self.assertIn("SOURCE_R28_REPORT_MISSING", report["blocker_summary"])

    def test_policy_contract_and_probes(self):
        contract = get_cost_aware_exit_policy_contract()
        self.assertTrue(contract["paper_runtime_default_enabled"])
        self.assertFalse(contract["live_runtime_enabled"])
        self.assertFalse(contract["real_order_enabled"])
        good = evaluate_exit_policy_context(0.24, 0.042, 0.010, 1.35, True)
        bad_cost = evaluate_exit_policy_context(0.04, 0.042, 0.010, 1.35, True)
        bad_risk = evaluate_exit_policy_context(0.24, 0.042, 0.010, 1.35, False)
        self.assertTrue(good["approved_for_paper_exit"])
        self.assertFalse(bad_cost["approved_for_paper_exit"])
        self.assertFalse(bad_risk["approved_for_paper_exit"])
        self.assertFalse(good["live_runtime_enabled"])
        self.assertFalse(good["real_order_enabled"])

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r28 = self._source(tmp)
            report = run_cost_aware_exit_candidate_source_commit_review(r28, Path(tmp) / "out", True)
            self.assertFalse(report["network_used"])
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
        self.assertTrue(callable(run_default_cost_aware_exit_candidate_source_commit_review))

if __name__ == "__main__":
    unittest.main()
