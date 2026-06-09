import json
import tempfile
import unittest
from pathlib import Path

from data.longer_live_public_paper_runtime_observation_mega_pack import (
    run_longer_live_public_paper_runtime_observation_mega_pack,
    run_default_longer_live_public_paper_runtime_observation_mega_pack,
)
from tools.audit_step_r32_0_longer_live_public_observation import run_audit

class LongerLivePublicPaperRuntimeObservationMegaPackTests(unittest.TestCase):
    def _source(self, root):
        source = Path(root) / "r31r1"
        source.mkdir()
        (source / "win_rate_overfit_boundary_stability_attribution_acceptance_review_report.json").write_text(json.dumps({
            "acceptance_review_decision": "WIN_RATE_OVERFIT_BOUNDARY_ACCEPTED_READY_FOR_LONGER_OBSERVATION_NO_ACTIVATION",
            "acceptance_review_passed": True,
            "win_rate_percent": 86.30137,
            "profit_factor": 10.210826,
            "net_pnl_usd": 6.26115914,
            "average_reward_risk_ratio": 1.620766,
            "network_used": True,
            "public_data_source": "BINANCE_PUBLIC_KLINES",
        }), encoding="utf-8")
        return source

    def test_offline_mode_holds_without_live_public_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._source(tmp)
            report = run_longer_live_public_paper_runtime_observation_mega_pack(
                r31_r1_input_dir=src,
                output_dir=Path(tmp) / "out",
                symbols=["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT", "DOGEUSDT", "LINKUSDT", "AVAXUSDT", "TRXUSDT"],
                observation_count=10,
                klines_per_observation=12,
                sessions_per_observation=2,
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["network_used"])
            self.assertFalse(report["long_observation_passed"])
            self.assertIn("LIVE_PUBLIC_DATA_NOT_CONFIRMED", report["blocker_summary"])

    def test_holds_when_r31_r1_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_longer_live_public_paper_runtime_observation_mega_pack(
                r31_r1_input_dir=Path(tmp) / "missing",
                output_dir=Path(tmp) / "out",
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["long_observation_passed"])
            self.assertIn("SOURCE_R31_R1_REPORT_MISSING", report["blocker_summary"])

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._source(tmp)
            report = run_longer_live_public_paper_runtime_observation_mega_pack(
                r31_r1_input_dir=src,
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
        self.assertTrue(callable(run_default_longer_live_public_paper_runtime_observation_mega_pack))

if __name__ == "__main__":
    unittest.main()
