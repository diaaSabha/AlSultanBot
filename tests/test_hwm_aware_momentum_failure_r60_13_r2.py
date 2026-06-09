
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data.hwm_aware_momentum_failure_calibration_r60_13_r2 import (
    HwmAwareTimeAndMomentumExitEngine,
    PositionState,
    build_exit_engine_r2,
    governance_locks,
    replay_exit_engine,
    run_exit_engine_r2,
)

def sample_rows():
    return [
        {"cycle_index": 1, "cycle_timestamp_utc": "t1", "public_price": 100.0, "true_natr15_percent": 0.6, "taker_buy_ratio_5m_time_window": 0.55, "depth50_imbalance": 0.5, "depth20_imbalance": 0.6},
        {"cycle_index": 2, "cycle_timestamp_utc": "t2", "public_price": 100.10, "true_natr15_percent": 0.6, "taker_buy_ratio_5m_time_window": 0.55, "depth50_imbalance": 0.5, "depth20_imbalance": 0.6},
        {"cycle_index": 3, "cycle_timestamp_utc": "t3", "public_price": 100.03, "true_natr15_percent": 0.6, "taker_buy_ratio_5m_time_window": 0.40, "depth50_imbalance": 0.0, "depth20_imbalance": 0.1},
        {"cycle_index": 4, "cycle_timestamp_utc": "t4", "public_price": 100.20, "true_natr15_percent": 0.6, "taker_buy_ratio_5m_time_window": 0.50, "depth50_imbalance": 0.2, "depth20_imbalance": 0.2},
        {"cycle_index": 17, "cycle_timestamp_utc": "t17", "public_price": 100.10, "true_natr15_percent": 0.6, "taker_buy_ratio_5m_time_window": 0.50, "depth50_imbalance": 0.2, "depth20_imbalance": 0.2},
        {"cycle_index": 40, "cycle_timestamp_utc": "t40", "public_price": 100.20, "true_natr15_percent": 0.6, "taker_buy_ratio_5m_time_window": 0.50, "depth50_imbalance": 0.2, "depth20_imbalance": 0.2},
        {"cycle_index": 61, "cycle_timestamp_utc": "t61", "public_price": 100.25, "true_natr15_percent": 0.6, "taker_buy_ratio_5m_time_window": 0.50, "depth50_imbalance": 0.2, "depth20_imbalance": 0.2},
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

class HwmAwareMomentumFailureR6013R2Tests(unittest.TestCase):
    def test_hwm_progress_suppresses_momentum_failure(self):
        pos = PositionState("id", "BTCUSDT", "TREND_BULL_LONG", "LONG", "OPEN", 100.0, 29.4, 0.3264, 0.5, hwm_price=100.30, hwm_move_atr_from_entry=0.60)
        tm = HwmAwareTimeAndMomentumExitEngine("TREND_BULL_LONG", 0.5)
        d = tm.update(pos, 0.02, 100.05, 960)
        self.assertEqual(d.action, "HOLD")
        self.assertIn("MOMENTUM_FAILURE_SUPPRESSED_HWM_PROGRESS", d.warnings)

    def test_true_no_progress_still_exits(self):
        pos = PositionState("id", "BTCUSDT", "TREND_BULL_LONG", "LONG", "OPEN", 100.0, 29.4, 0.3264, 0.5, hwm_price=100.05, hwm_move_atr_from_entry=0.10)
        tm = HwmAwareTimeAndMomentumExitEngine("TREND_BULL_LONG", 0.5)
        d = tm.update(pos, 0.01, 100.05, 960)
        self.assertEqual(d.action, "EXIT_MOMENTUM_FAILURE_NO_PROGRESS")

    def test_replay_not_close_cycle17_momentum_if_hwm_progress(self):
        pos, ledger, closed = replay_exit_engine(sample_obs(), sample_rows())
        actions = [(row["cycle_index"], row["exit_action"], row["exit_warnings"]) for row in ledger]
        self.assertTrue(any(idx == 17 and action == "HOLD" and "MOMENTUM_FAILURE_SUPPRESSED_HWM_PROGRESS" in warnings for idx, action, warnings in actions))
        self.assertFalse(any(idx == 17 and action == "EXIT_MOMENTUM_FAILURE_NO_PROGRESS" for idx, action, warnings in actions))

    def test_locks_closed(self):
        locks = governance_locks()
        for key in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "paper_position_created", "paper_order_request_created"]:
            self.assertFalse(locks[key], key)

    def test_missing_source_blocks(self):
        with mock.patch("data.hwm_aware_momentum_failure_calibration_r60_13_r2._read_json", return_value={}):
            out = build_exit_engine_r2()
        self.assertFalse(out["r60_13_r2_passed"])
        self.assertIn("SOURCE_R60_11_OBSERVATION_MISSING", out["blocker_summary"])

    def test_run_writes_outputs(self):
        tmp = Path(tempfile.mkdtemp())
        def fake_read(path):
            s = str(path)
            if "r60_11" in s:
                return sample_obs()
            if "r60_12" in s:
                return {"r60_12_passed": True}
            if "r60_13_r1" in s:
                return {"r60_13_r1_passed": True, "first_close_reason": "EXIT_MOMENTUM_FAILURE_NO_PROGRESS", "first_close_cycle_index": 17}
            return {}
        try:
            with mock.patch("data.hwm_aware_momentum_failure_calibration_r60_13_r2.EXIT_ENGINE_JSON_PATH", tmp / "engine.json"), \
                 mock.patch("data.hwm_aware_momentum_failure_calibration_r60_13_r2.POSITION_STATE_JSON_PATH", tmp / "state.json"), \
                 mock.patch("data.hwm_aware_momentum_failure_calibration_r60_13_r2.EXIT_DECISION_LEDGER_CSV_PATH", tmp / "ledger.csv"), \
                 mock.patch("data.hwm_aware_momentum_failure_calibration_r60_13_r2.CLOSED_OBSERVATIONS_CSV_PATH", tmp / "closed.csv"), \
                 mock.patch("data.hwm_aware_momentum_failure_calibration_r60_13_r2.DASHBOARD_STATUS_PATH", tmp / "dash.json"), \
                 mock.patch("data.hwm_aware_momentum_failure_calibration_r60_13_r2.LEGACY_DASHBOARD_PATH", tmp / "legacy.json"), \
                 mock.patch("data.hwm_aware_momentum_failure_calibration_r60_13_r2.SOURCE_OF_TRUTH_PATH", tmp / "sot.json"), \
                 mock.patch("data.hwm_aware_momentum_failure_calibration_r60_13_r2._read_json", side_effect=fake_read):
                out = run_exit_engine_r2(overwrite=True, progress=False)
                self.assertTrue(out["r60_13_r2_passed"])
                self.assertTrue(out["regression_fixed_momentum_cycle17"])
                self.assertTrue((tmp / "engine.json").exists())
                self.assertTrue((tmp / "ledger.csv").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
