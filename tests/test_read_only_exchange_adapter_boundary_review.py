import json
import tempfile
import unittest
from pathlib import Path

from data.read_only_exchange_adapter_boundary_review import (
    run_read_only_exchange_adapter_boundary_review,
    run_default_read_only_exchange_adapter_boundary_review,
)
from tools.audit_step_r24_0_read_only_exchange_adapter_boundary import run_audit

class ReadOnlyExchangeAdapterBoundaryReviewTests(unittest.TestCase):
    def _source(self, root):
        r23 = Path(root) / "r23"
        r23.mkdir()
        (r23 / "pre_api_pre_live_safety_architecture_report.json").write_text(json.dumps({
            "pre_api_pre_live_safety_decision": "PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_READY_FOR_READ_ONLY_EXCHANGE_ADAPTER_REVIEW_NO_ACTIVATION",
            "pre_api_pre_live_safety_passed": True,
        }), encoding="utf-8")
        return r23

    def test_boundary_passes_with_r23_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            r23 = self._source(tmp)
            report = run_read_only_exchange_adapter_boundary_review(r23, Path(tmp)/"out", True)
            self.assertTrue(report["read_only_exchange_adapter_boundary_passed"], report)
            self.assertEqual(report["version"], "0.45.7.22-r24.0")
            self.assertGreaterEqual(report["adapter_contract_count"], 8)
            self.assertEqual(report["unsafe_allowed_contract_count"], 0)
            self.assertEqual(report["unsafe_runtime_enabled_contract_count"], 0)
            self.assertEqual(report["simulation_scenario_pass_percent"], 100.0)
            self.assertEqual(report["future_activation_gate_allowed_now_count"], 0)
            self.assertFalse(report["next_read_only_private_endpoint_execution_allowed"])
            self.assertFalse(report["next_signed_request_execution_allowed"])
            self.assertFalse(report["next_order_endpoint_activation_allowed"])
            self.assertFalse(report["next_real_order_allowed"])
            self.assertFalse(report["next_live_trading_allowed"])

    def test_holds_when_r23_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_read_only_exchange_adapter_boundary_review(Path(tmp)/"missing", Path(tmp)/"out", True)
            self.assertFalse(report["read_only_exchange_adapter_boundary_passed"])
            self.assertIn("SOURCE_R23_REPORT_MISSING", report["blocker_summary"])

    def test_no_api_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r23 = self._source(tmp)
            report = run_read_only_exchange_adapter_boundary_review(r23, Path(tmp)/"out", True)
            self.assertFalse(report["api_key_required"])
            self.assertFalse(report["api_key_input_allowed"])
            self.assertFalse(report["api_key_loaded"])
            self.assertFalse(report["credential_runtime_enabled"])
            self.assertFalse(report["read_only_account_endpoint_executed"])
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
        self.assertTrue(callable(run_default_read_only_exchange_adapter_boundary_review))

if __name__ == "__main__":
    unittest.main()
