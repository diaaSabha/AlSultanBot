
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data.position_state_machine_exit_intelligence_r60_13 import (
    PositionState,
    ProfitProtectionEngine,
    apply_decision,
    build_exit_engine,
    governance_locks,
    pnl_usd,
    replay_exit_engine,
    run_exit_engine,
)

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

def sample_rows():
    return [
        {"cycle_index": 1, "cycle_timestamp_utc": "t1", "public_price": 100.0, "true_natr15_percent": 0.6, "taker_buy_ratio_5m_time_window": 0.55, "depth50_imbalance": 0.5, "depth20_imbalance": 0.6},
        {"cycle_index": 2, "cycle_timestamp_utc": "t2", "public_price": 100.28, "true_natr15_percent": 0.6, "taker_buy_ratio_5m_time_window": 0.55, "depth50_imbalance": 0.5, "depth20_imbalance": 0.6},
        {"cycle_index": 3, "cycle_timestamp_utc": "t3", "public_price": 100.08, "true_natr15_percent": 0.6, "taker_buy_ratio_5m_time_window": 0.32, "depth50_imbalance": -0.7, "depth20_imbalance": -0.2},
        {"cycle_index": 4, "cycle_timestamp_utc": "t4", "public_price": 99.7, "true_natr15_percent": 0.6, "taker_buy_ratio_5m_time_window": 0.30, "depth50_imbalance": -0.8, "depth20_imbalance": -0.3},
    ]

class PositionStateMachineExitIntelligenceR6013Tests(unittest.TestCase):
    def test_profit_lock_engine_exits_after_giveback(self):
        pos = PositionState("id", "BTCUSDT", "TREND_BULL_LONG", "LONG", "OPEN", 100.0, 29.4, 0.3264, 0.6, hwm_price=100.0)
        pp = ProfitProtectionEngine()
        self.assertEqual(pp.update(pos, 0.08).action, "ARM_PROFIT_LOCK")
        self.assertEqual(pp.update(pos, 0.02).action, "EXIT_PROFIT_LOCK_BREACH")

    def test_replay_closes_paper_observation(self):
        pos, ledger, closed = replay_exit_engine(sample_obs(), sample_rows())
        self.assertGreaterEqual(len(ledger), 2)
        self.assertEqual(pos.state, "CLOSED_PAPER_OBSERVATION")
        self.assertEqual(len(closed), 1)
        self.assertTrue(closed[0]["paper_observation_closed"])
        self.assertFalse(closed[0]["paper_order_request_created"])

    def test_pnl_calc(self):
        self.assertGreater(pnl_usd("LONG", 100.0, 101.0, 29.4), 0)
        self.assertGreater(pnl_usd("SHORT", 100.0, 99.0, 29.4), 0)

    def test_locks_closed(self):
        locks = governance_locks()
        for key in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "paper_position_created", "paper_order_request_created"]:
            self.assertFalse(locks[key], key)
        self.assertTrue(locks["paper_observation_close_only"])

    def test_missing_source_blocks(self):
        with mock.patch("data.position_state_machine_exit_intelligence_r60_13._read_json", return_value={}):
            out = build_exit_engine()
        self.assertFalse(out["r60_13_passed"])
        self.assertIn("SOURCE_R60_11_OBSERVATION_MISSING", out["blocker_summary"])

    def test_run_writes_outputs(self):
        tmp = Path(tempfile.mkdtemp())
        def fake_read(path):
            s = str(path)
            if "r60_11" in s:
                return sample_obs()
            if "r60_12" in s:
                return {"r60_12_passed": True}
            return {}
        try:
            with mock.patch("data.position_state_machine_exit_intelligence_r60_13.EXIT_ENGINE_JSON_PATH", tmp / "engine.json"), \
                 mock.patch("data.position_state_machine_exit_intelligence_r60_13.POSITION_STATE_JSON_PATH", tmp / "state.json"), \
                 mock.patch("data.position_state_machine_exit_intelligence_r60_13.EXIT_DECISION_LEDGER_CSV_PATH", tmp / "ledger.csv"), \
                 mock.patch("data.position_state_machine_exit_intelligence_r60_13.CLOSED_OBSERVATIONS_CSV_PATH", tmp / "closed.csv"), \
                 mock.patch("data.position_state_machine_exit_intelligence_r60_13.DASHBOARD_STATUS_PATH", tmp / "dash.json"), \
                 mock.patch("data.position_state_machine_exit_intelligence_r60_13.LEGACY_DASHBOARD_PATH", tmp / "legacy.json"), \
                 mock.patch("data.position_state_machine_exit_intelligence_r60_13.SOURCE_OF_TRUTH_PATH", tmp / "sot.json"), \
                 mock.patch("data.position_state_machine_exit_intelligence_r60_13._read_json", side_effect=fake_read):
                out = run_exit_engine(overwrite=True, progress=False)
                self.assertTrue(out["r60_13_passed"])
                self.assertTrue((tmp / "engine.json").exists())
                self.assertTrue((tmp / "ledger.csv").exists())
                self.assertTrue((tmp / "closed.csv").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
