import json
import tempfile
import unittest
from pathlib import Path

from data.calibrated_repair_candidate_source_commit_review import (
    run_calibrated_repair_candidate_source_commit_review,
)
from tools.audit_step_r32_0_r3_source_commit_review import run_audit

class CalibratedRepairCandidateSourceCommitReviewTests(unittest.TestCase):
    def _source(self, root):
        src = Path(root) / "r32r2r1"
        src.mkdir()
        (src / "repair_candidate_boundary_calibration_review_report.json").write_text(json.dumps({
            "boundary_calibration_decision": "REPAIR_CANDIDATE_BOUNDARY_CALIBRATION_READY_FOR_SOURCE_COMMIT_REVIEW_NO_ACTIVATION",
            "boundary_calibration_passed": True,
            "version": "0.45.7.30-r32.0-r2-r1",
            "best_calibration_id": "R32R2R1-CAL-0003",
            "best_calibration_name": "Strict Boundary Cooling",
            "best_calibration_profile": "STRICT_BOUNDARY_COOLING",
            "network_used": True,
            "public_data_source": "BINANCE_PUBLIC_KLINES",
            "best_win_rate_percent": 84.47205,
            "best_profit_factor": 7.332646,
            "best_net_pnl_usd": 9.81777683,
            "best_average_reward_risk_ratio": 1.347913,
            "best_window_pass_share_percent": 100.0,
            "best_symbol_pass_share_percent": 100.0,
            "best_calibration_passed": True,
        }), encoding="utf-8")
        return src

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_calibrated_repair_candidate_source_commit_review(
                r32_r2_r1_input_dir=Path(tmp) / "missing",
                output_dir=Path(tmp) / "out",
                overwrite=True,
            )
            self.assertFalse(report["source_commit_review_passed"])
            self.assertIn("SOURCE_R32_R2_R1_REPORT_MISSING", report["blocker_summary"])

    def test_no_activation_or_policy_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._source(tmp)
            report = run_calibrated_repair_candidate_source_commit_review(
                r32_r2_r1_input_dir=src,
                output_dir=Path(tmp) / "out",
                overwrite=True,
            )
            self.assertTrue(report["source_commit_review_passed"])
            self.assertTrue(report["calibrated_candidate_source_committed"])
            self.assertFalse(report["calibrated_candidate_activation_allowed"])
            self.assertFalse(report["calibrated_candidate_default_policy_activation"])
            self.assertFalse(report["default_policy_change_applied"])
            self.assertFalse(report["runtime_policy_change_applied"])
            self.assertFalse(report["next_policy_activation_allowed"])

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._source(tmp)
            report = run_calibrated_repair_candidate_source_commit_review(
                r32_r2_r1_input_dir=src,
                output_dir=Path(tmp) / "out",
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

    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"], "PASS")

if __name__ == "__main__":
    unittest.main()
