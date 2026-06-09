import json
import tempfile
import unittest
from pathlib import Path

from data.consolidated_pre_private_pre_live_infrastructure_mega_pack import (
    run_consolidated_pre_private_pre_live_infrastructure_mega_pack,
    run_default_consolidated_pre_private_pre_live_infrastructure_mega_pack,
)
from tools.audit_step_r25_0_consolidated_pre_private_pre_live_infrastructure import run_audit

class ConsolidatedPrePrivatePreLiveInfrastructureMegaPackTests(unittest.TestCase):
    def _sources(self, root):
        r23 = Path(root) / "r23"
        r24 = Path(root) / "r24"
        r22 = Path(root) / "r22"
        r23.mkdir(); r24.mkdir(); r22.mkdir()
        (r23 / "pre_api_pre_live_safety_architecture_report.json").write_text(json.dumps({
            "pre_api_pre_live_safety_decision": "PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_READY_FOR_READ_ONLY_EXCHANGE_ADAPTER_REVIEW_NO_ACTIVATION",
            "pre_api_pre_live_safety_passed": True,
        }), encoding="utf-8")
        (r24 / "read_only_exchange_adapter_boundary_review_report.json").write_text(json.dumps({
            "read_only_exchange_adapter_boundary_decision": "READ_ONLY_EXCHANGE_ADAPTER_BOUNDARY_READY_FOR_CREDENTIAL_VAULT_DRY_INTERFACE_REVIEW_NO_ACTIVATION",
            "read_only_exchange_adapter_boundary_passed": True,
        }), encoding="utf-8")
        (r22 / "multi_page_dashboard_report.json").write_text(json.dumps({
            "multi_page_dashboard_decision": "MULTI_PAGE_OPERATOR_DASHBOARD_READY_FOR_PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_REVIEW",
            "multi_page_dashboard_passed": True,
        }), encoding="utf-8")
        return r23, r24, r22

    def test_consolidated_pack_passes_with_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            r23, r24, r22 = self._sources(tmp)
            report = run_consolidated_pre_private_pre_live_infrastructure_mega_pack(r23, r24, r22, Path(tmp)/"out", True)
            self.assertTrue(report["consolidated_pre_private_pre_live_passed"], report)
            self.assertEqual(report["version"], "0.45.7.23-r25.0")
            self.assertGreaterEqual(report["dry_credential_contract_count"], 4)
            self.assertEqual(report["real_secret_contract_count"], 0)
            self.assertEqual(report["credential_storage_enabled_count"], 0)
            self.assertGreaterEqual(report["offline_fake_signature_simulation_count"], 3)
            self.assertEqual(report["real_signed_request_simulation_count"], 0)
            self.assertEqual(report["network_signature_send_count"], 0)
            self.assertGreaterEqual(report["mock_adapter_method_count"], 6)
            self.assertEqual(report["mock_runtime_enabled_count"], 0)
            self.assertGreaterEqual(report["runtime_guard_count"], 8)
            self.assertEqual(report["runtime_guard_pass_percent"], 100.0)
            self.assertGreaterEqual(report["operator_approval_stage_count"], 5)
            self.assertEqual(report["dashboard_action_enabled_count"], 0)
            self.assertGreaterEqual(report["pre_live_final_gap_count"], 7)
            self.assertTrue(report["next_extended_paper_observation_allowed"])
            self.assertFalse(report["next_real_credential_allowed"])
            self.assertFalse(report["next_api_key_activation_allowed"])
            self.assertFalse(report["next_private_endpoint_execution_allowed"])
            self.assertFalse(report["next_real_signed_request_allowed"])
            self.assertFalse(report["next_order_endpoint_activation_allowed"])
            self.assertFalse(report["next_real_order_allowed"])
            self.assertFalse(report["next_live_trading_allowed"])

    def test_holds_when_sources_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_consolidated_pre_private_pre_live_infrastructure_mega_pack(Path(tmp)/"missing23", Path(tmp)/"missing24", Path(tmp)/"missing22", Path(tmp)/"out", True)
            self.assertFalse(report["consolidated_pre_private_pre_live_passed"])
            self.assertIn("SOURCE_R23_REPORT_MISSING", report["blocker_summary"])
            self.assertIn("SOURCE_R24_REPORT_MISSING", report["blocker_summary"])

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r23, r24, r22 = self._sources(tmp)
            report = run_consolidated_pre_private_pre_live_infrastructure_mega_pack(r23, r24, r22, Path(tmp)/"out", True)
            self.assertFalse(report["real_credentials_loaded"])
            self.assertFalse(report["real_credentials_stored"])
            self.assertFalse(report["api_key_required"])
            self.assertFalse(report["api_key_input_allowed"])
            self.assertFalse(report["api_key_loaded"])
            self.assertFalse(report["api_key_storage_created"])
            self.assertFalse(report["real_signed_request_created"])
            self.assertFalse(report["signed_request_builder_created"])
            self.assertFalse(report["signed_request_used"])
            self.assertFalse(report["read_only_private_mock_runtime_enabled"])
            self.assertFalse(report["read_only_account_endpoint_executed"])
            self.assertFalse(report["private_endpoint_used"])
            self.assertFalse(report["order_endpoint_used"])
            self.assertFalse(report["external_submit_allowed"])
            self.assertFalse(report["order_submit_function_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading_enabled"])

    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"], "PASS")

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_consolidated_pre_private_pre_live_infrastructure_mega_pack))

if __name__ == "__main__":
    unittest.main()
