import json
import tempfile
import unittest
from pathlib import Path

from data.controlled_paper_runtime_7_14_day_observation_mega_pack import (
    run_controlled_paper_runtime_7_14_day_observation_mega_pack,
)
from tools.audit_step_r37_0_7_14_day_observation_mega_pack import run_audit

class R37ControlledPaperRuntimeObservationMegaPackTests(unittest.TestCase):
    def _source(self, root):
        src = Path(root) / "r36"
        src.mkdir()
        (src / "controlled_paper_runtime_72h_extension_performance_governance_report.json").write_text(json.dumps({
            "r36_decision": "CONTROLLED_PAPER_RUNTIME_72H_STABLE_READY_FOR_7_14_DAY_OBSERVATION_NO_LIVE_ACTIVATION",
            "r36_passed": True,
            "active_paper_policy_id": "R32R2R1-CAL-0003",
            "network_used": True,
            "public_data_source": "BINANCE_PUBLIC_KLINES",
            "win_rate_percent": 82.587859,
            "profit_factor": 6.578368,
            "net_pnl_usd": 37.57233171,
            "average_reward_risk_ratio": 1.386929,
            "window_pass_share_percent": 100.0,
            "symbol_pass_share_percent": 100.0,
        }), encoding="utf-8")
        return src

    def test_offline_mode_holds_without_live_public_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._source(tmp)
            report = run_controlled_paper_runtime_7_14_day_observation_mega_pack(
                r36_input_dir=src,
                output_dir=Path(tmp) / "out",
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["network_used"])
            self.assertFalse(report["r37_passed"])
            self.assertIn("LIVE_PUBLIC_DATA_NOT_CONFIRMED", report["blocker_summary"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_controlled_paper_runtime_7_14_day_observation_mega_pack(
                r36_input_dir=Path(tmp) / "missing",
                output_dir=Path(tmp) / "out",
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["r37_passed"])
            self.assertIn("SOURCE_R36_REPORT_MISSING", report["blocker_summary"])

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._source(tmp)
            report = run_controlled_paper_runtime_7_14_day_observation_mega_pack(
                r36_input_dir=src,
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

    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"], "PASS")

if __name__ == "__main__":
    unittest.main()
