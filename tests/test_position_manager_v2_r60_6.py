
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data.institutional_position_manager_r60_6 import (
    PositionState,
    circuit_breaker_check,
    evaluate_position_exit,
    governance_locks,
    profit_lock_check,
    run_position_manager_contract,
)

class PositionManagerV2R606Tests(unittest.TestCase):
    def test_early_adverse_exit(self):
        state = PositionState("BTCUSDT", "LONG", 100, 98.9, 1, 1, 1, 100, 100.2, 98.9)
        out = evaluate_position_exit(state)
        self.assertEqual(out["exit_action"], "EXIT_EARLY_ADVERSE_MOVE")
        self.assertFalse(out["paper_order_request_created"])
        self.assertFalse(out["real_order_submitted"])

    def test_partial_tp1(self):
        state = PositionState("BTCUSDT", "LONG", 100, 101.1, 1, 1, 2, 100, 101.1, 100)
        out = evaluate_position_exit(state)
        self.assertEqual(out["exit_action"], "EXIT_PARTIAL_TP1")
        self.assertEqual(out["exit_fraction"], 0.5)

    def test_tp2_after_partial(self):
        state = PositionState("BTCUSDT", "LONG", 100, 102.8, 1, 1, 6, 100, 103.0, 100, partial_exit_done=True)
        out = evaluate_position_exit(state)
        self.assertEqual(out["exit_action"], "EXIT_FULL_TP2")

    def test_momentum_failure(self):
        state = PositionState("BTCUSDT", "LONG", 100, 100.1, 1, 1, 7, 100, 100.2, 99.9)
        out = evaluate_position_exit(state)
        self.assertEqual(out["exit_action"], "EXIT_MOMENTUM_FAILURE")

    def test_profit_lock_and_circuit_breaker(self):
        self.assertTrue(profit_lock_check(45, 100)["profit_lock_triggered"])
        self.assertTrue(circuit_breaker_check("EXTREME_BULL", -20, 500, 2)["circuit_breaker_triggered"])
        self.assertTrue(circuit_breaker_check("EXTREME_BULL", -1, 500, 5)["circuit_breaker_triggered"])

    def test_locks_closed(self):
        locks = governance_locks()
        for key in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "network_used"]:
            self.assertFalse(locks[key], key)

    def test_run_writes_outputs_with_mocked_paths(self):
        tmp = Path(tempfile.mkdtemp())
        portfolio = {"r60_5_passed": True, "resolved_regime": "EXTREME_BULL", "portfolio_approved_review_only_count": 0}
        try:
            with mock.patch("data.institutional_position_manager_r60_6.PORTFOLIO_RISK_PATH", tmp / "r60_5.json"), \
                 mock.patch("data.institutional_position_manager_r60_6.POSITION_CONTRACT_JSON_PATH", tmp / "r60_6_position_manager_contract.json"), \
                 mock.patch("data.institutional_position_manager_r60_6.POSITION_SCENARIOS_JSON_PATH", tmp / "r60_6_position_manager_scenarios_latest.json"), \
                 mock.patch("data.institutional_position_manager_r60_6.POSITION_SCENARIOS_CSV_PATH", tmp / "r60_6_position_manager_scenarios_latest.csv"), \
                 mock.patch("data.institutional_position_manager_r60_6.SOURCE_OF_TRUTH_PATH", tmp / "r60_6_source_of_truth.json"), \
                 mock.patch("data.institutional_position_manager_r60_6._read_json", return_value=portfolio):
                out = run_position_manager_contract(overwrite=True, progress=False)
                self.assertTrue(out["r60_6_passed"])
                self.assertTrue((tmp / "r60_6_position_manager_contract.json").exists())
                self.assertTrue((tmp / "r60_6_position_manager_scenarios_latest.json").exists())
                self.assertTrue((tmp / "r60_6_position_manager_scenarios_latest.csv").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
