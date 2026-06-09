import json
import tempfile
import unittest
from pathlib import Path

from data.controlled_paper_runtime_24h_observation_continuation_stability_governance import (
    run_controlled_paper_runtime_24h_observation_continuation_stability_governance,
)
from tools.audit_step_r35_0_24h_observation_stability_governance import run_audit

class R35ControlledPaperRuntime24hObservationGovernanceTests(unittest.TestCase):
    def _source(self, root):
        src = Path(root) / "r34"
        src.mkdir()
        (src / "controlled_default_paper_runtime_commit_24h_live_public_observation_start_report.json").write_text(json.dumps({
            "r34_decision": "CONTROLLED_DEFAULT_PAPER_RUNTIME_COMMIT_READY_FOR_24H_OBSERVATION_CONTINUATION_NO_LIVE_ACTIVATION",
            "r34_passed": True,
            "active_paper_policy_id": "R32R2R1-CAL-0003",
            "network_used": True,
            "public_data_source": "BINANCE_PUBLIC_KLINES",
        }), encoding="utf-8")
        return src

    def test_offline_mode_holds_without_live_public_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._source(tmp)
            report = run_controlled_paper_runtime_24h_observation_continuation_stability_governance(
                r34_input_dir=src,
                output_dir=Path(tmp) / "out",
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["network_used"])
            self.assertFalse(report["r35_passed"])
            self.assertIn("LIVE_PUBLIC_DATA_NOT_CONFIRMED", report["blocker_summary"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_controlled_paper_runtime_24h_observation_continuation_stability_governance(
                r34_input_dir=Path(tmp) / "missing",
                output_dir=Path(tmp) / "out",
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["r35_passed"])
            self.assertIn("SOURCE_R34_REPORT_MISSING", report["blocker_summary"])

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._source(tmp)
            report = run_controlled_paper_runtime_24h_observation_continuation_stability_governance(
                r34_input_dir=src,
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
