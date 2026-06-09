
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data.one_hour_public_paper_observation_r60_11 import (
    build_observation,
    compute_pnl,
    governance_locks,
    legacy_dashboard_payload,
    run_observation,
)

def fake_read(path):
    s = str(path)
    if "r60_10" in s:
        return {"r60_10_passed": True}
    if "r60_9" in s:
        return {"r60_9_passed": True, "candidate_direction":"LONG", "candidate_edge_type":"TREND_BULL_LONG", "candidate_allocation_usd":29.4, "candidate_risk_heat_usd":0.3264}
    if "true_indicator" in s:
        return {"true_indicator_engine_passed": True, "indicator_rows":[{"symbol":"BTCUSDT","ema_9_gt_21":True,"ema_21_gt_50":True,"macd_hist":1.0}]}
    return {}

def fake_cycle(symbol, cycle_index, allow_public_network):
    price = 100.0 + cycle_index
    return {
        "cycle_index": cycle_index,
        "cycle_timestamp_utc": "now",
        "cycle_status": "PUBLIC_PAPER_OBSERVATION_CYCLE_COMPLETED",
        "symbol": symbol,
        "public_price": price,
        "true_atr15_abs": 1.0,
        "true_natr15_percent": 1.0,
        "atr15_close_reference": price,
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

class OneHourPublicPaperObservationR6011Tests(unittest.TestCase):
    def test_pnl_calc(self):
        self.assertGreater(compute_pnl("LONG", 100.0, 101.0, 29.4)["pnl_usd"], 0)
        self.assertGreater(compute_pnl("SHORT", 100.0, 99.0, 29.4)["pnl_usd"], 0)

    def test_observation_builds_with_legacy_dashboard(self):
        with mock.patch("data.one_hour_public_paper_observation_r60_11._read_json", side_effect=fake_read), \
             mock.patch("data.one_hour_public_paper_observation_r60_11.fetch_cycle_snapshot", side_effect=fake_cycle):
            out = build_observation("BTCUSDT", 2, 0, True, True)
        self.assertTrue(out["r60_11_passed"])
        self.assertEqual(out["successful_observation_cycle_count"], 2)
        self.assertTrue(out["legacy_dashboard_enabled"])
        self.assertFalse(out["paper_order_request_created"])

    def test_legacy_dashboard_safe(self):
        dash = legacy_dashboard_payload({"r60_11_passed": True, "paper_runtime_started": True, "runner_execution_started": True, "symbol":"BTCUSDT"})
        self.assertEqual(dash["dashboard_family"], "legacy_r58_1_compatible")
        self.assertFalse(dash["paper_order_request_created"])
        self.assertFalse(dash["real_order_submitted"])

    def test_locks_closed(self):
        locks = governance_locks()
        for key in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "paper_position_created", "paper_order_request_created", "position_opening_enabled", "auto_start_enabled"]:
            self.assertFalse(locks[key], key)

    def test_missing_source_blocks(self):
        with mock.patch("data.one_hour_public_paper_observation_r60_11._read_json", return_value={}):
            out = build_observation("BTCUSDT", 1, 0, True, False)
        self.assertFalse(out["r60_11_passed"])
        self.assertIn("SOURCE_R60_10_REFRESH_PREP_MISSING", out["blocker_summary"])

    def test_run_writes_outputs(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            with mock.patch("data.one_hour_public_paper_observation_r60_11.R60_11_JSON_PATH", tmp / "latest.json"), \
                 mock.patch("data.one_hour_public_paper_observation_r60_11.R60_11_CYCLES_CSV_PATH", tmp / "cycles.csv"), \
                 mock.patch("data.one_hour_public_paper_observation_r60_11.R60_11_HISTORY_CSV_PATH", tmp / "hist.csv"), \
                 mock.patch("data.one_hour_public_paper_observation_r60_11.R60_11_STATE_PATH", tmp / "state.json"), \
                 mock.patch("data.one_hour_public_paper_observation_r60_11.R60_11_DASHBOARD_PATH", tmp / "dash.json"), \
                 mock.patch("data.one_hour_public_paper_observation_r60_11.LEGACY_DASHBOARD_PATH", tmp / "legacy.json"), \
                 mock.patch("data.one_hour_public_paper_observation_r60_11.SOURCE_OF_TRUTH_PATH", tmp / "sot.json"), \
                 mock.patch("data.one_hour_public_paper_observation_r60_11._read_json", side_effect=fake_read), \
                 mock.patch("data.one_hour_public_paper_observation_r60_11.fetch_cycle_snapshot", side_effect=fake_cycle):
                out = run_observation("BTCUSDT", 2, 0, True, True, True, False)
                self.assertTrue(out["r60_11_passed"])
                self.assertTrue((tmp / "latest.json").exists())
                self.assertTrue((tmp / "legacy.json").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
