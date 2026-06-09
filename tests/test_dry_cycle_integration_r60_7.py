
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data.institutional_dry_cycle_integration_r60_7 import (
    build_dry_cycle,
    dashboard_payload,
    governance_locks,
    run_dry_cycle,
)

def fake_payloads():
    return {
        "r60_1": {"r60_1_passed": True, "symbol_count": 4, "successful_public_response_count": 40, "fetch_failure_count": 0},
        "r60_2": {"r60_2_passed": True, "resolved_regime": "EXTREME_BULL", "regime_confidence": 1.0},
        "r60_3": {"r60_3_passed": True, "edge_signal_count": 4, "strong_signal_count": 3},
        "r60_4": {"r60_4_passed": True, "entry_approved_review_only_count": 0, "entry_blocked_review_only_count": 4},
        "r60_5": {"r60_5_passed": True, "portfolio_approved_review_only_count": 0, "portfolio_blocked_review_only_count": 0, "total_proposed_allocation_usd": 0},
        "r60_6": {"r60_6_passed": True, "scenario_count": 6},
        "contract": {"position_manager_contract_status": "POSITION_MANAGER_V2_DYNAMIC_EXIT_CONTRACT_CREATED"},
    }

def fake_read_factory(payloads):
    def fake_read(path):
        s = str(path)
        if "r60_1" in s: return payloads["r60_1"]
        if "r60_2" in s: return payloads["r60_2"]
        if "r60_3" in s: return payloads["r60_3"]
        if "r60_4" in s: return payloads["r60_4"]
        if "r60_5" in s: return payloads["r60_5"]
        if "scenarios" in s: return payloads["r60_6"]
        if "contract" in s: return payloads["contract"]
        return {}
    return fake_read

class DryCycleIntegrationR607Tests(unittest.TestCase):
    def test_build_dry_cycle_passes_all_layers_without_opening(self):
        payloads = fake_payloads()
        with mock.patch("data.institutional_dry_cycle_integration_r60_7._read_json", side_effect=fake_read_factory(payloads)):
            out = build_dry_cycle()
        self.assertTrue(out["r60_7_passed"])
        self.assertEqual(out["layer_pass_count"], 6)
        self.assertFalse(out["position_opening_enabled"])
        self.assertFalse(out["paper_position_created"])
        self.assertFalse(out["paper_order_request_created"])
        self.assertFalse(out["real_order_submitted"])

    def test_missing_layer_blocks(self):
        payloads = fake_payloads()
        payloads["r60_3"] = {}
        with mock.patch("data.institutional_dry_cycle_integration_r60_7._read_json", side_effect=fake_read_factory(payloads)):
            out = build_dry_cycle()
        self.assertFalse(out["r60_7_passed"])
        self.assertIn("MISSING_ARTIFACT:r60.3 Signal Generator v2", out["blocker_summary"])

    def test_dashboard_payload_safe(self):
        payload = {"resolved_regime": "EXTREME_BULL", "r60_7_passed": True, "blocker_summary": []}
        dash = dashboard_payload(payload)
        self.assertEqual(dash["mode"], "R60_DRY_CYCLE_NO_POSITION_OPENING")
        self.assertFalse(dash["position_opening_enabled"])
        self.assertFalse(dash["paper_order_request_created"])

    def test_locks_closed(self):
        locks = governance_locks()
        for key in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "paper_order_request_created", "network_used", "position_opening_enabled"]:
            self.assertFalse(locks[key], key)

    def test_run_writes_outputs_with_mocked_paths(self):
        tmp = Path(tempfile.mkdtemp())
        payloads = fake_payloads()
        try:
            with mock.patch("data.institutional_dry_cycle_integration_r60_7.DRY_CYCLE_JSON_PATH", tmp / "r60_7_dry_cycle_latest.json"), \
                 mock.patch("data.institutional_dry_cycle_integration_r60_7.DRY_CYCLE_CSV_PATH", tmp / "r60_7_dry_cycle_layer_status.csv"), \
                 mock.patch("data.institutional_dry_cycle_integration_r60_7.DRY_CYCLE_HISTORY_CSV_PATH", tmp / "r60_7_dry_cycle_history.csv"), \
                 mock.patch("data.institutional_dry_cycle_integration_r60_7.DRY_DASHBOARD_STATUS_PATH", tmp / "r60_7_latest_runtime_status_dry.json"), \
                 mock.patch("data.institutional_dry_cycle_integration_r60_7.SOURCE_OF_TRUTH_PATH", tmp / "r60_7_source_of_truth.json"), \
                 mock.patch("data.institutional_dry_cycle_integration_r60_7._read_json", side_effect=fake_read_factory(payloads)):
                out = run_dry_cycle(overwrite=True, progress=False)
                self.assertTrue(out["r60_7_passed"])
                self.assertTrue((tmp / "r60_7_dry_cycle_latest.json").exists())
                self.assertTrue((tmp / "r60_7_dry_cycle_layer_status.csv").exists())
                self.assertTrue((tmp / "r60_7_latest_runtime_status_dry.json").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
