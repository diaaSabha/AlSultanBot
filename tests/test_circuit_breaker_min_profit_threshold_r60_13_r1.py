
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data.circuit_breaker_min_profit_threshold_exit_priority_r60_13_r1 import (
    CalibratedPortfolioCircuitBreaker,
    build_exit_engine_r1,
    governance_locks,
    replay_exit_engine,
    run_exit_engine_r1,
)

def sample_rows():
    return [
        {"cycle_index": 1, "cycle_timestamp_utc": "t1", "public_price": 100.0, "true_natr15_percent": 0.6, "taker_buy_ratio_5m_time_window": 0.55, "depth50_imbalance": 0.5, "depth20_imbalance": 0.6},
        {"cycle_index": 2, "cycle_timestamp_utc": "t2", "public_price": 100.28, "true_natr15_percent": 0.6, "taker_buy_ratio_5m_time_window": 0.55, "depth50_imbalance": 0.5, "depth20_imbalance": 0.6},
        {"cycle_index": 3, "cycle_timestamp_utc": "t3", "public_price": 100.08, "true_natr15_percent": 0.6, "taker_buy_ratio_5m_time_window": 0.40, "depth50_imbalance": 0.0, "depth20_imbalance": 0.1},
        {"cycle_index": 4, "cycle_timestamp_utc": "t4", "public_price": 99.7, "true_natr15_percent": 0.6, "taker_buy_ratio_5m_time_window": 0.30, "depth50_imbalance": -0.8, "depth20_imbalance": -0.3},
    ]

def sample_obs():
    return {
        "r60_11_passed": True,
        "symbol": "BTCUSDT",
        "edge_type": "TREND_BULL_LONG",
        "direction": "LONG",
        "entry_reference_price": 100.0,
        "allocation_usd": 29.4,
        "risk_heat_usd": 0.3264,
        "final_unrealized_pnl_usd": -0.09931232,
        "paper_order_request_created": False,
        "real_order_submitted": False,
        "cycle_rows": sample_rows(),
    }

class CircuitBreakerMinProfitThresholdR6013R1Tests(unittest.TestCase):
    def test_small_profit_hwm_suppresses_circuit_break(self):
        cb = CalibratedPortfolioCircuitBreaker(account_size_usd=500.0)
        cb.update(0.014)
        d = cb.update(0.003)
        self.assertEqual(d.action, "HOLD")
        self.assertIn("CIRCUIT_BREAK_SUPPRESSED_SMALL_PROFIT_HWM", d.warnings)

    def test_large_profit_hwm_allows_circuit_break(self):
        cb = CalibratedPortfolioCircuitBreaker(account_size_usd=500.0)
        cb.update(3.0)
        d = cb.update(1.0)
        self.assertEqual(d.action, "CIRCUIT_BREAK_SESSION_PROFIT_GIVEBACK")

    def test_replay_does_not_close_cycle3_circuit_break(self):
        pos, ledger, closed = replay_exit_engine(sample_obs(), sample_rows())
        self.assertGreaterEqual(len(ledger), 3)
        self.assertNotEqual(ledger[2]["exit_action"], "CIRCUIT_BREAK_SESSION_PROFIT_GIVEBACK")
        self.assertTrue(any("CIRCUIT_BREAK_SUPPRESSED_SMALL_PROFIT_HWM" in row.get("exit_warnings", "") for row in ledger))

    def test_locks_closed(self):
        locks = governance_locks()
        for key in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "paper_position_created", "paper_order_request_created"]:
            self.assertFalse(locks[key], key)

    def test_missing_source_blocks(self):
        with mock.patch("data.circuit_breaker_min_profit_threshold_exit_priority_r60_13_r1._read_json", return_value={}):
            out = build_exit_engine_r1()
        self.assertFalse(out["r60_13_r1_passed"])
        self.assertIn("SOURCE_R60_11_OBSERVATION_MISSING", out["blocker_summary"])

    def test_run_writes_outputs(self):
        tmp = Path(tempfile.mkdtemp())
        def fake_read(path):
            s = str(path)
            if "r60_11" in s:
                return sample_obs()
            if "r60_12" in s:
                return {"r60_12_passed": True}
            if "r60_13" in s:
                return {"r60_13_passed": True, "first_close_reason": "CIRCUIT_BREAK_SESSION_PROFIT_GIVEBACK", "first_close_cycle_index": 3}
            return {}
        try:
            with mock.patch("data.circuit_breaker_min_profit_threshold_exit_priority_r60_13_r1.EXIT_ENGINE_JSON_PATH", tmp / "engine.json"), \
                 mock.patch("data.circuit_breaker_min_profit_threshold_exit_priority_r60_13_r1.POSITION_STATE_JSON_PATH", tmp / "state.json"), \
                 mock.patch("data.circuit_breaker_min_profit_threshold_exit_priority_r60_13_r1.EXIT_DECISION_LEDGER_CSV_PATH", tmp / "ledger.csv"), \
                 mock.patch("data.circuit_breaker_min_profit_threshold_exit_priority_r60_13_r1.CLOSED_OBSERVATIONS_CSV_PATH", tmp / "closed.csv"), \
                 mock.patch("data.circuit_breaker_min_profit_threshold_exit_priority_r60_13_r1.DASHBOARD_STATUS_PATH", tmp / "dash.json"), \
                 mock.patch("data.circuit_breaker_min_profit_threshold_exit_priority_r60_13_r1.LEGACY_DASHBOARD_PATH", tmp / "legacy.json"), \
                 mock.patch("data.circuit_breaker_min_profit_threshold_exit_priority_r60_13_r1.SOURCE_OF_TRUTH_PATH", tmp / "sot.json"), \
                 mock.patch("data.circuit_breaker_min_profit_threshold_exit_priority_r60_13_r1._read_json", side_effect=fake_read):
                out = run_exit_engine_r1(overwrite=True, progress=False)
                self.assertTrue(out["r60_13_r1_passed"])
                self.assertTrue(out["regression_fixed_circuit_break_cycle3"])
                self.assertTrue((tmp / "engine.json").exists())
                self.assertTrue((tmp / "ledger.csv").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
