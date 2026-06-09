
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data.institutional_runner_v2_foundation_r60_0 import (
    build_contract,
    build_layer_map,
    build_r59_deprecation_manifest,
    governance_locks,
    run_foundation,
)

class InstitutionalRunnerV2FoundationR600Tests(unittest.TestCase):
    def test_contract_deprecates_r59_runtime(self):
        contract = build_contract()
        self.assertTrue(contract["r59_runtime_deprecated"])
        self.assertTrue(contract["r59_runtime_reference_only"])
        self.assertFalse(contract["r59_runtime_patch_allowed"])
        self.assertFalse(contract["r59_24h_run_allowed"])
        self.assertFalse(contract["r60_may_import_or_execute_r59_runner"])
        self.assertFalse(contract["r60_may_call_r59_runner_module"])
        self.assertTrue(contract["r60_clean_independent_runtime_required"])

    def test_seven_layers_are_declared(self):
        layer_map = build_layer_map()
        self.assertEqual(layer_map["layer_count"], 7)
        names = [x["name"] for x in layer_map["layers"]]
        self.assertIn("Market Data Engine v2", names)
        self.assertIn("Regime Classifier v2", names)
        self.assertIn("Signal Generator v2", names)
        self.assertIn("Entry Quality Gate v2", names)
        self.assertIn("Portfolio Risk Manager v2", names)
        self.assertIn("Position Manager v2", names)
        self.assertIn("Execution Cycle v2", names)

    def test_locks_are_closed(self):
        locks = governance_locks()
        for key in [
            "api_key_required",
            "api_key_used",
            "real_credentials_loaded",
            "private_endpoint_used",
            "signed_request_used",
            "account_endpoint_used",
            "order_endpoint_used",
            "withdrawal_endpoint_used",
            "paper_order_request_created",
            "paper_position_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading",
            "budget_expansion_allowed_now",
            "leverage_enabled",
            "runtime_publish_allowed",
            "runner_execution_started",
            "paper_runtime_started",
            "r59_runtime_start_allowed",
            "r60_runtime_start_allowed",
        ]:
            self.assertFalse(locks[key], key)
        self.assertTrue(locks["public_data_only"])
        self.assertTrue(locks["paper_only"])

    def test_r59_deprecation_manifest_reference_only(self):
        manifest = build_r59_deprecation_manifest()
        self.assertEqual(manifest["deprecation_status"], "DEPRECATED_REFERENCE_ONLY")
        self.assertEqual(manifest["official_runtime_role"], "NONE")
        self.assertTrue(manifest["do_not_run_as_official_runner"])
        self.assertTrue(manifest["do_not_patch_for_strategy_logic"])
        self.assertTrue(manifest["do_not_start_24h_observation"])
        self.assertTrue(manifest["do_not_add_new_edges"])

    def test_run_foundation_writes_outputs_without_runtime_start(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            with mock.patch("data.institutional_runner_v2_foundation_r60_0.R60_ROOT", tmp / "memory" / "institutional_runner_v2"), \
                 mock.patch("data.institutional_runner_v2_foundation_r60_0.CONTRACT_PATH", tmp / "memory" / "institutional_runner_v2" / "r60_0_institutional_runner_v2_contract.json"), \
                 mock.patch("data.institutional_runner_v2_foundation_r60_0.LAYER_MAP_PATH", tmp / "memory" / "institutional_runner_v2" / "r60_0_layer_map.json"), \
                 mock.patch("data.institutional_runner_v2_foundation_r60_0.R59_DEPRECATION_PATH", tmp / "memory" / "institutional_runner_v2" / "r60_0_r59_runtime_deprecation_manifest.json"), \
                 mock.patch("data.institutional_runner_v2_foundation_r60_0.SOURCE_OF_TRUTH_PATH", tmp / "memory" / "institutional_runner_v2" / "r60_0_source_of_truth.json"):
                report = run_foundation(overwrite=True, progress=False)
                self.assertTrue(report["r60_0_passed"])
                self.assertFalse(report["runner_execution_started"])
                self.assertFalse(report["paper_runtime_started"])
                self.assertFalse(report["paper_position_created"])
                self.assertTrue(report["contract_created"])
                self.assertTrue(report["layer_map_created"])
                self.assertTrue(report["r59_deprecation_manifest_created"])
                self.assertTrue(report["source_of_truth_created"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
