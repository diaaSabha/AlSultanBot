import json
import tempfile
import unittest
from pathlib import Path

from data.calibrated_candidate_paper_policy_commit_live_public_validation_runtime_readiness import (
    run_calibrated_candidate_paper_policy_commit_live_public_validation_runtime_readiness,
)
from tools.audit_step_r33_0_mega_policy_commit_runtime_readiness import run_audit

class R33MegaPolicyCommitRuntimeReadinessTests(unittest.TestCase):
    def _source(self, root):
        src = Path(root) / "r32r3"
        src.mkdir()
        (src / "calibrated_repair_candidate_source_commit_review_report.json").write_text(json.dumps({
            "source_commit_decision": "CALIBRATED_REPAIR_CANDIDATE_SOURCE_COMMIT_READY_FOR_DEFAULT_PAPER_POLICY_REVIEW_NO_ACTIVATION",
            "source_commit_review_passed": True,
            "committed_candidate_id": "R32R2R1-CAL-0003",
            "committed_candidate_profile": "STRICT_BOUNDARY_COOLING",
            "source_r32_r2_r1_network_used": True,
            "source_r32_r2_r1_public_data_source": "BINANCE_PUBLIC_KLINES",
            "source_r32_r2_r1_win_rate_percent": 84.47205,
            "source_r32_r2_r1_profit_factor": 7.332646,
            "source_r32_r2_r1_net_pnl_usd": 9.81777683,
        }), encoding="utf-8")
        return src

    def test_offline_mode_holds_without_live_public_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._source(tmp)
            report = run_calibrated_candidate_paper_policy_commit_live_public_validation_runtime_readiness(
                r32_r3_input_dir=src,
                output_dir=Path(tmp) / "out",
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["network_used"])
            self.assertFalse(report["r33_passed"])
            self.assertIn("LIVE_PUBLIC_DATA_NOT_CONFIRMED", report["blocker_summary"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_calibrated_candidate_paper_policy_commit_live_public_validation_runtime_readiness(
                r32_r3_input_dir=Path(tmp) / "missing",
                output_dir=Path(tmp) / "out",
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["r33_passed"])
            self.assertIn("SOURCE_R32_R3_REPORT_MISSING", report["blocker_summary"])

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._source(tmp)
            report = run_calibrated_candidate_paper_policy_commit_live_public_validation_runtime_readiness(
                r32_r3_input_dir=src,
                output_dir=Path(tmp) / "out",
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["real_credentials_loaded"])
            self.assertFalse(report["api_key_input_allowed"])
            self.assertFalse(report["api_key_loaded"])
            self.assertFalse(report["private_endpoint_used"])
            self.assertFalse(report["signed_request_used"])
            self.assertFalse(report["order_endpoint_used"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading_enabled"])
            self.assertFalse(report["candidate_activation_allowed_now"])
            self.assertFalse(report["default_policy_change_applied"])

    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"], "PASS")

if __name__ == "__main__":
    unittest.main()
