
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data.hwm_suppression_safety_guard_r60_13_r3 import (
    SafeHwmAwareTimeAndMomentumExitEngine,
    PositionState,
    build_exit_engine_r3,
    governance_locks,
    replay_exit_engine,
    run_exit_engine_r3,
)

def normal_rows():
    return [
        {"cycle_index": 1, "cycle_timestamp_utc": "t1", "public_price": 100.0, "true_natr15_percent": 0.6, "taker_buy_ratio_5m_time_window": 0.55, "depth50_imbalance": 0.5, "depth20_imbalance": 0.6},
        {"cycle_index": 2, "cycle_timestamp_utc": "t2", "public_price": 100.10, "true_natr15_percent": 0.6, "taker_buy_ratio_5m_time_window": 0.55, "depth50_imbalance": 0.5, "depth20_imbalance": 0.6},
        {"cycle_index": 3, "cycle_timestamp_utc": "t3", "public_price": 100.03, "true_natr15_percent": 0.6, "taker_buy_ratio_5m_time_window": 0.40, "depth50_imbalance": 0.0, "depth20_imbalance": 0.1},
        {"cycle_index": 4, "cycle_timestamp_utc": "t4", "public_price": 100.20, "true_natr15_percent": 0.6, "taker_buy_ratio_5m_time_window": 0.50, "depth50_imbalance": 0.2, "depth20_imbalance": 0.2},
        {"cycle_index": 17, "cycle_timestamp_utc": "t17", "public_price": 100.10, "true_natr15_percent": 0.6, "taker_buy_ratio_5m_time_window": 0.50, "depth50_imbalance": 0.2, "depth20_imbalance": 0.2},
        {"cycle_index": 40, "cycle_timestamp_utc": "t40", "public_price": 100.20, "true_natr15_percent": 0.6, "taker_buy_ratio_5m_time_window": 0.50, "depth50_imbalance": 0.2, "depth20_imbalance": 0.2},
        {"cycle_index": 62, "cycle_timestamp_utc": "t62", "public_price": 100.25, "true_natr15_percent": 0.6, "taker_buy_ratio_5m_time_window": 0.50, "depth50_imbalance": 0.2, "depth20_imbalance": 0.2},
        {"cycle_index": 63, "cycle_timestamp_utc": "t63", "public_price": 100.01, "true_natr15_percent": 0.6, "taker_buy_ratio_5m_time_window": 0.50, "depth50_imbalance": 0.2, "depth20_imbalance": 0.2},
    ]

def normal_obs():
    return {
        "r60_11_passed": True, "symbol": "BTCUSDT", "edge_type": "TREND_BULL_LONG", "direction": "LONG",
        "entry_reference_price": 100.0, "allocation_usd": 29.4, "risk_heat_usd": 0.3264,
        "final_unrealized_pnl_usd": -0.09931232, "paper_order_request_created": False, "real_order_submitted": False,
        "cycle_rows": normal_rows(),
    }

class HwmSuppressionSafetyGuardR6013R3Tests(unittest.TestCase):
    def test_hwm_suppression_still_allowed_when_not_deteriorating(self):
        pos = PositionState("id", "BTCUSDT", "TREND_BULL_LONG", "LONG", "OPEN", 100.0, 29.4, 0.3264, 0.5, hwm_price=100.30, hwm_move_atr_from_entry=0.60)
        tm = SafeHwmAwareTimeAndMomentumExitEngine("TREND_BULL_LONG", 0.5)
        d = tm.update(pos, 0.02, 100.05, 960)
        self.assertEqual(d.action, "HOLD")
        self.assertIn("MOMENTUM_FAILURE_SUPPRESSED_HWM_PROGRESS", d.warnings)

    def test_adverse_risk_guard_triggers(self):
        pos = PositionState("id", "BTCUSDT", "TREND_BULL_LONG", "LONG", "OPEN", 100.0, 29.4, 0.3264, 0.5, hwm_price=100.30, hwm_move_atr_from_entry=0.60)
        tm = SafeHwmAwareTimeAndMomentumExitEngine("TREND_BULL_LONG", 0.5)
        d = tm.update(pos, -0.20, 99.95, 960)
        self.assertEqual(d.action, "EXIT_HWM_SUPPRESSION_SAFETY_GUARD")

    def test_negative_streak_guard_triggers(self):
        pos = PositionState("id", "BTCUSDT", "TREND_BULL_LONG", "LONG", "OPEN", 100.0, 29.4, 0.3264, 0.5, hwm_price=100.30, hwm_move_atr_from_entry=0.60)
        tm = SafeHwmAwareTimeAndMomentumExitEngine("TREND_BULL_LONG", 0.5)
        d = None
        for _ in range(7):
            d = tm.update(pos, -0.01, 100.05, 960)
        self.assertEqual(d.action, "EXIT_HWM_SUPPRESSION_SAFETY_GUARD")

    def test_replay_preserves_r2_outcome_on_source_like_sample(self):
        pos, ledger, closed = replay_exit_engine(normal_obs(), normal_rows())
        self.assertTrue(any("MOMENTUM_FAILURE_SUPPRESSED_HWM_PROGRESS" in row.get("exit_warnings", "") for row in ledger))
        self.assertFalse(any(row.get("exit_action") == "EXIT_HWM_SUPPRESSION_SAFETY_GUARD" for row in ledger))

    def test_locks_closed(self):
        locks = governance_locks()
        for key in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "paper_position_created", "paper_order_request_created"]:
            self.assertFalse(locks[key], key)

    def test_missing_source_blocks(self):
        with mock.patch("data.hwm_suppression_safety_guard_r60_13_r3._read_json", return_value={}):
            out = build_exit_engine_r3()
        self.assertFalse(out["r60_13_r3_passed"])
        self.assertIn("SOURCE_R60_11_OBSERVATION_MISSING", out["blocker_summary"])

    def test_run_writes_outputs(self):
        tmp = Path(tempfile.mkdtemp())
        def fake_read(path):
            s = str(path)
            if "r60_11" in s:
                return normal_obs()
            if "r60_12" in s:
                return {"r60_12_passed": True}
            if "r60_13_r2" in s:
                return {"r60_13_r2_passed": True, "first_close_reason": "EXIT_PROFIT_LOCK_BREACH", "first_close_cycle_index": 63, "realized_paper_pnl_usd_after_exit_engine": 0.00294}
            return {}
        try:
            with mock.patch("data.hwm_suppression_safety_guard_r60_13_r3.EXIT_ENGINE_JSON_PATH", tmp / "engine.json"), \
                 mock.patch("data.hwm_suppression_safety_guard_r60_13_r3.POSITION_STATE_JSON_PATH", tmp / "state.json"), \
                 mock.patch("data.hwm_suppression_safety_guard_r60_13_r3.EXIT_DECISION_LEDGER_CSV_PATH", tmp / "ledger.csv"), \
                 mock.patch("data.hwm_suppression_safety_guard_r60_13_r3.CLOSED_OBSERVATIONS_CSV_PATH", tmp / "closed.csv"), \
                 mock.patch("data.hwm_suppression_safety_guard_r60_13_r3.DASHBOARD_STATUS_PATH", tmp / "dash.json"), \
                 mock.patch("data.hwm_suppression_safety_guard_r60_13_r3.LEGACY_DASHBOARD_PATH", tmp / "legacy.json"), \
                 mock.patch("data.hwm_suppression_safety_guard_r60_13_r3.SOURCE_OF_TRUTH_PATH", tmp / "sot.json"), \
                 mock.patch("data.hwm_suppression_safety_guard_r60_13_r3._read_json", side_effect=fake_read):
                out = run_exit_engine_r3(overwrite=True, progress=False)
                self.assertTrue(out["r60_13_r3_passed"])
                self.assertTrue(out["r60_13_r2_outcome_preserved_on_source_sample"])
                self.assertTrue((tmp / "engine.json").exists())
                self.assertTrue((tmp / "ledger.csv").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
