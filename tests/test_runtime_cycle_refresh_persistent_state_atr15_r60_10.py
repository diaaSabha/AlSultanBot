
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data.runtime_cycle_refresh_persistent_state_atr15_prep_r60_10 import (
    build_runtime_refresh_prep,
    governance_locks,
    orderbook_imbalance,
    simple_atr_from_klines,
    taker_ratio_from_aggtrades,
    run_runtime_refresh_prep,
)

class RuntimeCycleRefreshPrepR6010Tests(unittest.TestCase):
    def test_atr_calculation_positive(self):
        klines = []
        for i in range(20):
            base = 100 + i
            klines.append([i, str(base), str(base + 5), str(base - 3), str(base + 1)])
        atr, natr, close = simple_atr_from_klines(klines)
        self.assertGreater(atr, 0)
        self.assertGreater(natr, 0)

    def test_orderbook_imbalance(self):
        payload = {"bids":[["100", "2"]], "asks":[["101", "1"]]}
        self.assertGreater(orderbook_imbalance(payload), 0)

    def test_taker_ratio(self):
        trades = [{"m": False}, {"m": False}, {"m": True}]
        ratio, buy, sell = taker_ratio_from_aggtrades(trades)
        self.assertAlmostEqual(ratio, 2/3)
        self.assertEqual(buy, 2)
        self.assertEqual(sell, 1)

    def test_locks_closed(self):
        locks = governance_locks()
        for key in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "paper_position_created", "paper_order_request_created", "position_opening_enabled", "auto_start_enabled"]:
            self.assertFalse(locks[key], key)

    def test_missing_sources_blocks(self):
        with mock.patch("data.runtime_cycle_refresh_persistent_state_atr15_prep_r60_10._read_json", return_value={}):
            out = build_runtime_refresh_prep("BTCUSDT", 1, 0, True)
        self.assertFalse(out["r60_10_passed"])
        self.assertIn("SOURCE_R60_9_SMOKE_MISSING", out["blocker_summary"])

    def test_run_writes_outputs_with_mock_cycle(self):
        tmp = Path(tempfile.mkdtemp())
        def fake_read(path):
            s = str(path)
            if "r60_9" in s:
                return {"r60_9_passed": True}
            if "true_indicator" in s:
                return {"true_indicator_engine_passed": True, "indicator_rows":[{"symbol":"BTCUSDT","ema_9_gt_21":True,"ema_21_gt_50":True,"macd_hist":1.0}]}
            return {}
        def fake_cycle(symbol, cycle_index, allow_public_network):
            return {
                "cycle_index": cycle_index,
                "cycle_timestamp_utc": "now",
                "cycle_status": "RUNTIME_CYCLE_REFRESH_PREP_COMPLETED",
                "symbol": symbol,
                "public_price": 100.0,
                "true_atr15_abs": 1.0,
                "true_natr15_percent": 1.0,
                "atr15_close_reference": 100.0,
                "depth20_imbalance": 0.1,
                "depth50_imbalance": 0.2,
                "depth_imbalance_delta_50_minus_20": 0.1,
                "aggtrades_window_ms": 300000,
                "taker_buy_ratio_5m_time_window": 0.6,
                "taker_buy_count_5m": 6,
                "taker_sell_count_5m": 4,
                "paper_position_created": False,
                "paper_order_request_created": False,
                "real_order_submitted": False,
                "private_endpoint_used": False,
                "signed_request_used": False,
                "order_endpoint_used": False,
                "cycle_blockers": [],
            }
        try:
            with mock.patch("data.runtime_cycle_refresh_persistent_state_atr15_prep_r60_10.RUNTIME_REFRESH_JSON_PATH", tmp / "latest.json"), \
                 mock.patch("data.runtime_cycle_refresh_persistent_state_atr15_prep_r60_10.RUNTIME_REFRESH_CYCLES_CSV_PATH", tmp / "cycles.csv"), \
                 mock.patch("data.runtime_cycle_refresh_persistent_state_atr15_prep_r60_10.RUNTIME_REFRESH_HISTORY_CSV_PATH", tmp / "hist.csv"), \
                 mock.patch("data.runtime_cycle_refresh_persistent_state_atr15_prep_r60_10.DASHBOARD_STATUS_PATH", tmp / "dash.json"), \
                 mock.patch("data.runtime_cycle_refresh_persistent_state_atr15_prep_r60_10.SOURCE_OF_TRUTH_PATH", tmp / "sot.json"), \
                 mock.patch("data.runtime_cycle_refresh_persistent_state_atr15_prep_r60_10.RUNTIME_STATE_PATH", tmp / "state.json"), \
                 mock.patch("data.runtime_cycle_refresh_persistent_state_atr15_prep_r60_10._read_json", side_effect=fake_read), \
                 mock.patch("data.runtime_cycle_refresh_persistent_state_atr15_prep_r60_10.fetch_cycle_snapshot", side_effect=fake_cycle):
                out = run_runtime_refresh_prep("BTCUSDT", 1, 0, True, True, False)
                self.assertTrue(out["r60_10_passed"])
                self.assertTrue((tmp / "latest.json").exists())
                self.assertTrue((tmp / "state.json").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
