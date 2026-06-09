import json
import tempfile
import unittest
from pathlib import Path

from research.legacy_r43_test_contract_repair_full_suite_stabilization import (
    ACCEPTED_R43_DECISIONS,
    DECISION_BLOCKED,
    DECISION_READY_FOR_LOCAL_FULL_SUITE,
    STEP_ID,
    VERSION,
    assert_r43_decision_compatible,
    assert_r43_no_activation_policy,
    assert_r43_public_network_policy,
    assert_r43_step_compatible,
    evaluate_safety_contract,
    run_default_legacy_r43_test_contract_repair_full_suite_stabilization,
)


class LegacyR43ContractRepairFullSuiteStabilizationTests(unittest.TestCase):
    def test_version_and_step_identity_are_locked(self):
        self.assertEqual(STEP_ID, "r43.0-r1-r1")
        self.assertEqual(VERSION, "0.43.0-r1-r1")

    def test_accepted_decisions_include_current_repair_decision(self):
        self.assertIn(DECISION_READY_FOR_LOCAL_FULL_SUITE, ACCEPTED_R43_DECISIONS)
        assert_r43_step_compatible("r43.0-r1-r1")
        assert_r43_decision_compatible(DECISION_READY_FOR_LOCAL_FULL_SUITE)

    def test_public_network_is_allowed_only_when_private_and_order_surfaces_are_false(self):
        report = {
            "network_used": True,
            "public_network_requests_executed": True,
            "private_endpoint_used": False,
            "signed_request_used": False,
            "order_endpoint_used": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "live_trading_enabled": False,
        }
        evaluation = evaluate_safety_contract(report)
        self.assertTrue(evaluation.passed)
        assert_r43_public_network_policy(report)
        assert_r43_no_activation_policy(report)

    def test_private_endpoint_blocks_even_when_public_network_evidence_exists(self):
        report = {
            "network_used": True,
            "public_network_requests_executed": True,
            "private_endpoint_used": True,
            "signed_request_used": False,
            "order_endpoint_used": False,
            "real_order_submitted": False,
        }
        evaluation = evaluate_safety_contract(report)
        self.assertFalse(evaluation.passed)
        self.assertIn("private_endpoint_used", evaluation.blocking_fields)
        with self.assertRaises(AssertionError):
            assert_r43_public_network_policy(report)

    def test_default_runner_writes_project_local_artifacts_without_activation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tests").mkdir()
            (root / "research").mkdir()
            (root / "memory" / "r43_shadow_validation").mkdir(parents=True)
            (root / "tests" / "test_legacy_r43_network.py").write_text(
                "def test_old_contract():\n"
                "    report = {'network_used': True}\n"
                "    assert report['network_used'] is True\n",
                encoding="utf-8",
            )
            source = {
                "step_id": "r43.0-r1",
                "mega_step_decision": "SHADOW_VALIDATION_REPAIR_READY_FOR_REVIEW_NO_ACTIVATION",
                "network_used": True,
                "public_network_requests_executed": True,
                "private_endpoint_used": False,
                "signed_request_used": False,
                "order_endpoint_used": False,
                "real_order_request_created": False,
                "real_order_submitted": False,
                "live_trading_enabled": False,
            }
            (root / "memory" / "r43_shadow_validation" / "report.json").write_text(
                json.dumps(source), encoding="utf-8"
            )

            report = run_default_legacy_r43_test_contract_repair_full_suite_stabilization(
                project_root=str(root), overwrite=True, progress=False
            )

            self.assertEqual(report["legacy_r43_contract_repair_status"], "LEGACY_R43_TEST_CONTRACT_REPAIR_FULL_SUITE_STABILIZATION_COMPLETED")
            self.assertTrue(report["safety_contract_passed"])
            self.assertTrue(report["compatibility_helper_installed"])
            self.assertFalse(report["activation_allowed"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading_enabled"])
            self.assertTrue((root / "tests" / "r43_contract_compat.py").exists())
            self.assertTrue(Path(report["artifacts"]["report_file"]).exists())
            self.assertTrue(Path(report["artifacts"]["findings_file"]).exists())
            self.assertTrue(Path(report["artifacts"]["manifest_file"]).exists())

    def test_runner_blocks_source_report_with_private_endpoint_surface(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tests").mkdir()
            (root / "research").mkdir()
            (root / "memory" / "r43_private_violation").mkdir(parents=True)
            source = {
                "step_id": "r43.0-r1",
                "mega_step_decision": "SHADOW_VALIDATION_REPAIR_READY_FOR_REVIEW_NO_ACTIVATION",
                "network_used": True,
                "public_network_requests_executed": True,
                "private_endpoint_used": True,
                "signed_request_used": False,
                "order_endpoint_used": False,
                "real_order_submitted": False,
            }
            (root / "memory" / "r43_private_violation" / "report.json").write_text(
                json.dumps(source), encoding="utf-8"
            )

            report = run_default_legacy_r43_test_contract_repair_full_suite_stabilization(
                project_root=str(root), overwrite=True, progress=False
            )

            self.assertEqual(report["legacy_r43_contract_repair_decision"], DECISION_BLOCKED)
            self.assertFalse(report["safety_contract_passed"])
            self.assertIn("private_endpoint_used", report["safety_blocking_fields"])
            self.assertFalse(report["activation_allowed"])


if __name__ == "__main__":
    unittest.main()
