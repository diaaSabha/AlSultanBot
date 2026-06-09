
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data.operator_authorized_runtime_smoke_r60_8_r3_r60_9 import (
    build_authorization,
    compute_pnl,
    governance_locks,
    run_authorization_and_smoke,
)

def fake_sources(path):
    s = str(path)
    if "r60_8_r2" in s:
        return {"r60_8_r2_passed": True, "candidate_symbol":"BTCUSDT", "candidate_edge_type":"TREND_BULL_LONG", "candidate_direction":"LONG", "candidate_allocation_usd":29.4, "candidate_risk_heat_usd":0.3264, "candidate_atr_policy_name":"BLENDED_15M_1H_TREND_ATR", "candidate_minimum_age_seconds":900}
    if "r60_5_r1" in s:
        return {"r60_5_r1_passed": True}
    if "r60_6_r1" in s:
        return {"r60_6_r1_passed": True}
    return {}

class OperatorAuthorizedRuntimeSmokeTests(unittest.TestCase):
    def test_authorization_requires_flag(self):
        with mock.patch("data.operator_authorized_runtime_smoke_r60_8_r3_r60_9._read_json", side_effect=fake_sources):
            out = build_authorization("Diaa Sabha", False, 5, 0, True)
        self.assertFalse(out["r60_8_r3_passed"])
        self.assertIn("OPERATOR_AUTHORIZATION_FLAG_NOT_PROVIDED", out["blocker_summary"])

    def test_authorization_passes_with_operator(self):
        with mock.patch("data.operator_authorized_runtime_smoke_r60_8_r3_r60_9._read_json", side_effect=fake_sources):
            out = build_authorization("Diaa Sabha", True, 5, 0, True)
        self.assertTrue(out["r60_8_r3_passed"])
        self.assertEqual(out["candidate_symbol"], "BTCUSDT")
        self.assertFalse(out["auto_start_enabled"])

    def test_pnl_calc(self):
        self.assertGreater(compute_pnl("LONG", 100.0, 101.0, 29.4)["pnl_usd"], 0)
        self.assertGreater(compute_pnl("SHORT", 100.0, 99.0, 29.4)["pnl_usd"], 0)

    def test_full_run_with_mock_prices(self):
        tmp = Path(tempfile.mkdtemp())
        prices = [100.0, 100.2, 100.1, 100.4, 100.5]
        def price_side_effect(symbol):
            return prices.pop(0)
        try:
            with mock.patch("data.operator_authorized_runtime_smoke_r60_8_r3_r60_9.AUTH_JSON_PATH", tmp / "auth.json"), \
                 mock.patch("data.operator_authorized_runtime_smoke_r60_8_r3_r60_9.AUTH_HISTORY_CSV_PATH", tmp / "auth_hist.csv"), \
                 mock.patch("data.operator_authorized_runtime_smoke_r60_8_r3_r60_9.RUNTIME_SMOKE_JSON_PATH", tmp / "runtime.json"), \
                 mock.patch("data.operator_authorized_runtime_smoke_r60_8_r3_r60_9.RUNTIME_SMOKE_CYCLES_CSV_PATH", tmp / "cycles.csv"), \
                 mock.patch("data.operator_authorized_runtime_smoke_r60_8_r3_r60_9.RUNTIME_SMOKE_HISTORY_CSV_PATH", tmp / "runtime_hist.csv"), \
                 mock.patch("data.operator_authorized_runtime_smoke_r60_8_r3_r60_9.DASHBOARD_STATUS_PATH", tmp / "dash.json"), \
                 mock.patch("data.operator_authorized_runtime_smoke_r60_8_r3_r60_9.SOURCE_OF_TRUTH_PATH", tmp / "sot.json"), \
                 mock.patch("data.operator_authorized_runtime_smoke_r60_8_r3_r60_9._read_json", side_effect=fake_sources), \
                 mock.patch("data.operator_authorized_runtime_smoke_r60_8_r3_r60_9.fetch_public_price", side_effect=price_side_effect):
                out = run_authorization_and_smoke(
                    operator_name="Diaa Sabha",
                    issue_operator_authorization=True,
                    manual_start_smoke=True,
                    allow_public_network=True,
                    cycles=5,
                    sleep_seconds=0,
                    overwrite=True,
                    progress=False,
                )
                self.assertTrue(out["r60_8_r3_passed"])
                self.assertTrue(out["r60_9_passed"])
                self.assertEqual(out["successful_cycle_count"], 5)
                self.assertTrue(out["runner_execution_started"])
                self.assertFalse(out["paper_order_request_created"])
                self.assertTrue((tmp / "runtime.json").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_locks_closed(self):
        locks = governance_locks()
        for key in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "paper_position_created", "paper_order_request_created", "position_opening_enabled", "auto_start_enabled"]:
            self.assertFalse(locks[key], key)

if __name__ == "__main__":
    unittest.main()
