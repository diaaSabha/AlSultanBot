import json
import tempfile
import unittest
from pathlib import Path

from data.repair_candidate_boundary_calibration_review import run_repair_candidate_boundary_calibration_review
from tools.audit_step_r32_0_r2_r1_boundary_calibration import run_audit

class RepairCandidateBoundaryCalibrationReviewTests(unittest.TestCase):
    def _source(self, root):
        src = Path(root) / "r32r2"
        src.mkdir()
        (src / "live_public_repair_candidate_rerun_window_stability_validation_report.json").write_text(json.dumps({
            "repair_candidate_rerun_decision": "REPAIR_CANDIDATE_RERUN_ROLLBACK_REQUIRED_NO_ACTIVATION",
            "repair_candidate_rerun_passed": False,
            "best_repair_candidate_id": "R32R2-CANDIDATE-0002",
            "best_repair_candidate_name": "Micro-Winner Breathing Floor",
            "best_win_rate_percent": 87.195122,
            "best_profit_factor": 7.961334,
            "best_net_pnl_usd": 9.02783624,
            "best_window_pass_share_percent": 100.0,
            "network_used": True,
            "public_data_source": "BINANCE_PUBLIC_KLINES",
        }), encoding="utf-8")
        return src

    def test_offline_mode_holds_without_live_public_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._source(tmp)
            report = run_repair_candidate_boundary_calibration_review(
                r32_r2_input_dir=src,
                output_dir=Path(tmp) / "out",
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["network_used"])
            self.assertFalse(report["boundary_calibration_passed"])
            self.assertIn("LIVE_PUBLIC_DATA_NOT_CONFIRMED", report["blocker_summary"])

    def test_holds_when_r32_r2_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_repair_candidate_boundary_calibration_review(
                r32_r2_input_dir=Path(tmp) / "missing",
                output_dir=Path(tmp) / "out",
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["boundary_calibration_passed"])
            self.assertIn("SOURCE_R32_R2_REPORT_MISSING", report["blocker_summary"])

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._source(tmp)
            report = run_repair_candidate_boundary_calibration_review(
                r32_r2_input_dir=src,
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
            self.assertFalse(report["calibrated_candidate_activation_allowed"])
            self.assertFalse(report["default_policy_change_applied"])

    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"], "PASS")

if __name__ == "__main__":
    unittest.main()
