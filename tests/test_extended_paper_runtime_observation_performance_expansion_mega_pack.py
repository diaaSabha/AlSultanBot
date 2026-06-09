import json
import tempfile
import unittest
from pathlib import Path

from data.extended_paper_runtime_observation_performance_expansion_mega_pack import (
    run_extended_paper_runtime_observation_performance_expansion_mega_pack,
    run_default_extended_paper_runtime_observation_performance_expansion_mega_pack,
)
from tools.audit_step_r26_0_extended_paper_runtime_observation import run_audit

class ExtendedPaperRuntimeObservationPerformanceExpansionMegaPackTests(unittest.TestCase):
    def _sources(self, root):
        r25 = Path(root) / "r25"
        r21 = Path(root) / "r21"
        r22 = Path(root) / "r22"
        r25.mkdir(); r21.mkdir(); r22.mkdir()
        (r25 / "consolidated_pre_private_pre_live_infrastructure_report.json").write_text(json.dumps({
            "consolidated_pre_private_pre_live_decision": "CONSOLIDATED_PRE_PRIVATE_PRE_LIVE_INFRASTRUCTURE_READY_FOR_EXTENDED_PAPER_OBSERVATION_NO_ACTIVATION",
            "consolidated_pre_private_pre_live_passed": True,
        }), encoding="utf-8")
        (r21 / "full_paper_trading_runtime_observation_performance_validation_report.json").write_text(json.dumps({
            "full_paper_runtime_decision": "FULL_PAPER_TRADING_RUNTIME_OBSERVATION_READY_FOR_OPERATOR_CONTROL_CENTER_REVIEW",
        }), encoding="utf-8")
        (r22 / "multi_page_dashboard_report.json").write_text(json.dumps({
            "multi_page_dashboard_decision": "MULTI_PAGE_OPERATOR_DASHBOARD_READY_FOR_PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_REVIEW",
        }), encoding="utf-8")
        return r25, r21, r22

    def test_extended_observation_passes_with_r25_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            r25, r21, r22 = self._sources(tmp)
            report = run_extended_paper_runtime_observation_performance_expansion_mega_pack(
                r25, r21, Path(tmp)/"r21alt", r22, Path(tmp)/"out", True
            )
            self.assertTrue(report["extended_paper_runtime_passed"], report)
            self.assertEqual(report["version"], "0.45.7.24-r26.0")
            self.assertGreaterEqual(report["signal_count"], 50)
            self.assertGreaterEqual(report["paper_trade_count"], 12)
            self.assertGreaterEqual(report["closed_trade_count"], 10)
            self.assertGreaterEqual(report["cycle_count"], 10)
            self.assertGreaterEqual(report["cycle_pass_percent"], 80.0)
            self.assertEqual(report["dashboard_action_enabled_count"], 0)
            self.assertFalse(report["live_readiness_allowed"])
            self.assertFalse(report["private_api_readiness_allowed"])
            self.assertTrue(report["next_multi_session_public_paper_run_allowed"])
            self.assertFalse(report["next_real_credential_allowed"])
            self.assertFalse(report["next_private_endpoint_execution_allowed"])
            self.assertFalse(report["next_order_endpoint_activation_allowed"])
            self.assertFalse(report["next_real_order_allowed"])
            self.assertFalse(report["next_live_trading_allowed"])

    def test_holds_when_r25_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_extended_paper_runtime_observation_performance_expansion_mega_pack(
                Path(tmp)/"missing", Path(tmp)/"missing21", Path(tmp)/"missing21alt", Path(tmp)/"missing22", Path(tmp)/"out", True
            )
            self.assertFalse(report["extended_paper_runtime_passed"])
            self.assertIn("SOURCE_R25_REPORT_MISSING", report["blocker_summary"])

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r25, r21, r22 = self._sources(tmp)
            report = run_extended_paper_runtime_observation_performance_expansion_mega_pack(
                r25, r21, Path(tmp)/"r21alt", r22, Path(tmp)/"out", True
            )
            self.assertFalse(report["network_used"])
            self.assertFalse(report["public_network_requests_executed"])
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

    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"], "PASS")

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_extended_paper_runtime_observation_performance_expansion_mega_pack))

if __name__ == "__main__":
    unittest.main()
