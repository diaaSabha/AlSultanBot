import json
import tempfile
import unittest
from pathlib import Path

from data.win_rate_overfit_boundary_stability_attribution_acceptance_review import (
    run_win_rate_overfit_boundary_stability_attribution_acceptance_review,
    run_default_win_rate_overfit_boundary_stability_attribution_acceptance_review,
)
from tools.audit_step_r31_0_r1_win_rate_boundary_acceptance import run_audit

class WinRateOverfitBoundaryStabilityAttributionAcceptanceReviewTests(unittest.TestCase):
    def _source(self, root):
        r31 = Path(root) / "r31"
        r31.mkdir()
        (r31 / "extended_live_public_paper_runtime_scaling_stability_report.json").write_text(json.dumps({
            "scaling_stability_decision": "EXTENDED_LIVE_PUBLIC_PAPER_RUNTIME_SCALING_STABILITY_ROLLBACK_REQUIRED_NO_ACTIVATION",
            "scaling_stability_passed": False,
            "rollback_triggered": True,
            "win_rate_percent": 85.294118,
            "profit_factor": 9.357736,
            "net_pnl_usd": 5.74852908,
            "average_reward_risk_ratio": 1.613403,
            "critical_rollback_trigger_count": 0,
            "high_rollback_trigger_count": 1,
            "network_used": True,
            "public_data_source": "BINANCE_PUBLIC_KLINES",
        }), encoding="utf-8")
        return r31

    def test_offline_mode_holds_without_live_public_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            r31 = self._source(tmp)
            report = run_win_rate_overfit_boundary_stability_attribution_acceptance_review(
                r31_input_dir=r31,
                output_dir=Path(tmp) / "out",
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["network_used"])
            self.assertFalse(report["acceptance_review_passed"])
            self.assertIn("LIVE_PUBLIC_DATA_NOT_CONFIRMED", report["blocker_summary"])

    def test_holds_when_r31_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_win_rate_overfit_boundary_stability_attribution_acceptance_review(
                r31_input_dir=Path(tmp) / "missing",
                output_dir=Path(tmp) / "out",
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["acceptance_review_passed"])
            self.assertIn("SOURCE_R31_REPORT_MISSING", report["blocker_summary"])

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r31 = self._source(tmp)
            report = run_win_rate_overfit_boundary_stability_attribution_acceptance_review(
                r31_input_dir=r31,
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
        self.assertTrue(callable(run_default_win_rate_overfit_boundary_stability_attribution_acceptance_review))

if __name__ == "__main__":
    unittest.main()
