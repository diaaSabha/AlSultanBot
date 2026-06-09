import json
import tempfile
import unittest
from pathlib import Path

from data.controlled_paper_runtime_72h_extension_performance_governance import (
    run_controlled_paper_runtime_72h_extension_performance_governance,
)
from tools.audit_step_r36_0_72h_extension_performance_governance import run_audit

class R36ControlledPaperRuntime72hExtensionGovernanceTests(unittest.TestCase):
    def _source(self, root):
        src = Path(root) / "r35"
        src.mkdir()
        (src / "controlled_paper_runtime_24h_observation_continuation_stability_governance_report.json").write_text(json.dumps({
            "r35_decision": "CONTROLLED_PAPER_RUNTIME_24H_OBSERVATION_STABLE_READY_FOR_72H_EXTENSION_NO_LIVE_ACTIVATION",
            "r35_passed": True,
            "active_paper_policy_id": "R32R2R1-CAL-0003",
            "network_used": True,
            "public_data_source": "BINANCE_PUBLIC_KLINES",
            "win_rate_percent": 82.48731,
            "profit_factor": 6.438993,
            "net_pnl_usd": 23.22689881,
            "average_reward_risk_ratio": 1.367048,
            "window_pass_share_percent": 95.833333,
            "symbol_pass_share_percent": 100.0,
        }), encoding="utf-8")
        return src

    def test_offline_mode_holds_without_live_public_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._source(tmp)
            report = run_controlled_paper_runtime_72h_extension_performance_governance(
                r35_input_dir=src,
                output_dir=Path(tmp) / "out",
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["network_used"])
            self.assertFalse(report["r36_passed"])
            self.assertIn("LIVE_PUBLIC_DATA_NOT_CONFIRMED", report["blocker_summary"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_controlled_paper_runtime_72h_extension_performance_governance(
                r35_input_dir=Path(tmp) / "missing",
                output_dir=Path(tmp) / "out",
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["r36_passed"])
            self.assertIn("SOURCE_R35_REPORT_MISSING", report["blocker_summary"])

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._source(tmp)
            report = run_controlled_paper_runtime_72h_extension_performance_governance(
                r35_input_dir=src,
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
