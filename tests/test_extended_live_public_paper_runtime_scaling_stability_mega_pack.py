import json
import tempfile
import unittest
from pathlib import Path

from data.extended_live_public_paper_runtime_scaling_stability_mega_pack import (
    run_extended_live_public_paper_runtime_scaling_stability_mega_pack,
    run_default_extended_live_public_paper_runtime_scaling_stability_mega_pack,
)
from tools.audit_step_r31_0_extended_live_public_scaling_stability import run_audit

class ExtendedLivePublicPaperRuntimeScalingStabilityMegaPackTests(unittest.TestCase):
    def _source(self, root):
        r30 = Path(root) / "r30"
        r30.mkdir()
        (r30 / "live_public_paper_runtime_post_commit_observation_rollback_guard_report.json").write_text(json.dumps({
            "post_commit_runtime_decision": "LIVE_PUBLIC_PAPER_RUNTIME_POST_COMMIT_OBSERVATION_READY_FOR_EXTENDED_RUNTIME_SCALING_NO_ACTIVATION",
            "post_commit_runtime_observation_passed": True,
            "active_policy_id": "BREATHING_ROOM_TRAILING_CANDIDATE_R27_R2",
            "active_policy_scope": "PAPER_RUNTIME_DEFAULT_ONLY",
            "profit_factor": 7.094937,
            "net_pnl_usd": 2.91094213,
            "average_reward_risk_ratio": 1.702785,
            "win_rate_percent": 80.645161,
            "network_used": True,
            "public_data_source": "BINANCE_PUBLIC_KLINES",
        }), encoding="utf-8")
        return r30

    def test_offline_mode_holds_without_live_public_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            r30 = self._source(tmp)
            report = run_extended_live_public_paper_runtime_scaling_stability_mega_pack(
                r30_input_dir=r30,
                output_dir=Path(tmp) / "out",
                symbols=["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT", "LINKUSDT", "AVAXUSDT"],
                session_count=8,
                klines_per_session=10,
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["network_used"])
            self.assertFalse(report["scaling_stability_passed"])
            self.assertIn("LIVE_PUBLIC_DATA_NOT_CONFIRMED", report["blocker_summary"])
            self.assertFalse(report["next_longer_live_public_paper_observation_allowed"])

    def test_holds_when_r30_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_extended_live_public_paper_runtime_scaling_stability_mega_pack(
                r30_input_dir=Path(tmp) / "missing",
                output_dir=Path(tmp) / "out",
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["scaling_stability_passed"])
            self.assertIn("SOURCE_R30_REPORT_MISSING", report["blocker_summary"])

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r30 = self._source(tmp)
            report = run_extended_live_public_paper_runtime_scaling_stability_mega_pack(
                r30_input_dir=r30,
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
        self.assertTrue(callable(run_default_extended_live_public_paper_runtime_scaling_stability_mega_pack))

if __name__ == "__main__":
    unittest.main()
