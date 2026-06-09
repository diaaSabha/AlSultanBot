import json
import tempfile
import unittest
from pathlib import Path

from data.pre_api_pre_live_safety_architecture_mega_pack import (
    run_pre_api_pre_live_safety_architecture_mega_pack,
    run_default_pre_api_pre_live_safety_architecture_mega_pack,
)
from tools.audit_step_r23_0_pre_api_pre_live_safety import run_audit

class PreApiPreLiveSafetyArchitectureMegaPackTests(unittest.TestCase):
    def _source(self, root):
        r22 = Path(root) / "r22"
        r21 = Path(root) / "r21"
        r22.mkdir(); r21.mkdir()
        (r22 / "multi_page_dashboard_report.json").write_text(json.dumps({
            "multi_page_dashboard_decision": "MULTI_PAGE_OPERATOR_DASHBOARD_READY_FOR_PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_REVIEW",
        }), encoding="utf-8")
        (r21 / "full_paper_trading_runtime_observation_performance_validation_report.json").write_text(json.dumps({
            "full_paper_runtime_decision": "FULL_PAPER_TRADING_RUNTIME_READY_FOR_OPERATOR_CONTROL_CENTER_ALERTS_REVIEW",
        }), encoding="utf-8")
        return r22, r21

    def test_safety_architecture_passes_with_r22_2_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            r22, r21 = self._source(tmp)
            report = run_pre_api_pre_live_safety_architecture_mega_pack(r22, r21, Path(tmp)/"out", True)
            self.assertTrue(report["pre_api_pre_live_safety_passed"], report)
            self.assertEqual(report["version"], "0.45.7.21-r23.0-r3")
            self.assertGreaterEqual(report["credential_vault_design_count"], 4)
            self.assertEqual(report["vault_runtime_enabled_count"], 0)
            self.assertEqual(report["real_secret_storage_count"], 0)
            self.assertGreaterEqual(report["endpoint_boundary_count"], 6)
            self.assertEqual(report["forbidden_endpoint_executed_count"], 0)
            self.assertGreaterEqual(report["operator_approval_rule_count"], 5)
            self.assertEqual(report["allowed_future_activation_action_now_count"], 0)
            self.assertGreaterEqual(report["kill_switch_rule_count"], 5)
            self.assertGreaterEqual(report["active_live_blocker_count"], 5)
            self.assertFalse(report["next_credential_runtime_activation_allowed"])
            self.assertFalse(report["next_order_endpoint_activation_allowed"])
            self.assertFalse(report["next_real_order_allowed"])
            self.assertFalse(report["next_live_trading_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_pre_api_pre_live_safety_architecture_mega_pack(Path(tmp)/"missing", Path(tmp)/"missing2", Path(tmp)/"out", True)
            self.assertFalse(report["pre_api_pre_live_safety_passed"])
            self.assertIn("SOURCE_R22_2_REPORT_MISSING", report["blocker_summary"])

    def test_no_api_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r22, r21 = self._source(tmp)
            report = run_pre_api_pre_live_safety_architecture_mega_pack(r22, r21, Path(tmp)/"out", True)
            self.assertFalse(report["api_key_required"])
            self.assertFalse(report["api_key_input_allowed"])
            self.assertFalse(report["api_key_loaded"])
            self.assertFalse(report["private_endpoint_used"])
            self.assertFalse(report["signed_request_used"])
            self.assertFalse(report["order_endpoint_used"])
            self.assertFalse(report["external_submit_allowed"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading_enabled"])

    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"], "PASS")

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_pre_api_pre_live_safety_architecture_mega_pack))

if __name__ == "__main__":
    unittest.main()
