import json
import tempfile
import unittest
from pathlib import Path

from data.long_observation_stability_attribution_window_failure_repair_review import (
    run_long_observation_stability_attribution_window_failure_repair_review,
)
from tools.audit_step_r32_0_r1_window_failure_repair_review import run_audit

class LongObservationStabilityAttributionWindowFailureRepairReviewTests(unittest.TestCase):
    def _source(self, root):
        src = Path(root) / "r32"
        src.mkdir()
        (src / "longer_live_public_paper_runtime_observation_report.json").write_text(json.dumps({
            "long_observation_decision": "LONGER_LIVE_PUBLIC_PAPER_RUNTIME_OBSERVATION_ROLLBACK_REQUIRED_NO_ACTIVATION",
            "long_observation_passed": False,
            "win_rate_percent": 87.640449,
            "profit_factor": 10.710142,
            "net_pnl_usd": 13.40954457,
            "observation_window_pass_share_percent": 40.0,
            "symbol_observation_pass_share_percent": 100.0,
            "network_used": True,
            "public_data_source": "BINANCE_PUBLIC_KLINES",
        }), encoding="utf-8")
        return src

    def test_offline_mode_holds_without_live_public_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._source(tmp)
            report = run_long_observation_stability_attribution_window_failure_repair_review(
                r32_input_dir=src,
                output_dir=Path(tmp) / "out",
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["network_used"])
            self.assertFalse(report["repair_review_passed"])
            self.assertIn("LIVE_PUBLIC_DATA_NOT_CONFIRMED", report["blocker_summary"])

    def test_holds_when_r32_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_long_observation_stability_attribution_window_failure_repair_review(
                r32_input_dir=Path(tmp) / "missing",
                output_dir=Path(tmp) / "out",
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["repair_review_passed"])
            self.assertIn("SOURCE_R32_REPORT_MISSING", report["blocker_summary"])

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._source(tmp)
            report = run_long_observation_stability_attribution_window_failure_repair_review(
                r32_input_dir=src,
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
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading_enabled"])
            self.assertFalse(report["repair_candidate_activation_allowed"])
            self.assertFalse(report["default_policy_change_applied"])

    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"], "PASS")

if __name__ == "__main__":
    unittest.main()
