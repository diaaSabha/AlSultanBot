
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data.institutional_controlled_5_cycle_smoke_review_r60_8_r2 import (
    build_smoke_review_r2,
    dashboard_payload,
    governance_locks,
    run_smoke_review_r2,
)

def fake_read_factory(ok=True, portfolio_count=1):
    def fake_read(path):
        s = str(path)
        if "r60_7_r1" in s:
            return {"r60_7_r1_passed": ok, "resolved_regime": "EXTREME_BULL", "regime_confidence": 1.0, "dry_candidate_carry_forward": portfolio_count > 0}
        if "r60_4_r2" in s:
            return {"r60_4_r2_passed": ok, "entry_approved_review_only_count": 1}
        if "r60_5_r1" in s:
            return {"r60_5_r1_passed": ok, "portfolio_approved_review_only_count": portfolio_count, "top_portfolio_candidate": {"symbol":"BTCUSDT","edge_type":"TREND_BULL_LONG","direction":"LONG","proposed_allocation_usd":29.4,"estimated_risk_heat_usd":0.3264,"atr_policy_name":"BLENDED_15M_1H_TREND_ATR","minimum_age_seconds":900}}
        if "r60_6_r1" in s:
            return {"r60_6_r1_passed": ok, "approved_position_plan_count": 1, "top_approved_position_plan": {"symbol":"BTCUSDT","edge_type":"TREND_BULL_LONG","atr_policy_name":"BLENDED_15M_1H_TREND_ATR","minimum_age_seconds":900,"initial_stop_distance_percent":1.1102}}
        return {}
    return fake_read

class Controlled5CycleSmokeReviewR608R2Tests(unittest.TestCase):
    def test_smoke_r2_passes_with_candidate(self):
        with mock.patch("data.institutional_controlled_5_cycle_smoke_review_r60_8_r2._read_json", side_effect=fake_read_factory()):
            out = build_smoke_review_r2()
        self.assertTrue(out["r60_8_r2_passed"])
        self.assertEqual(out["review_cycle_count"], 5)
        self.assertEqual(out["candidate_symbol"], "BTCUSDT")
        self.assertTrue(out["candidate_carried_forward_review_only"])
        self.assertFalse(out["auto_start_enabled"])
        self.assertFalse(out["paper_order_request_created"])
        self.assertFalse(out["real_order_submitted"])

    def test_zero_portfolio_blocks(self):
        with mock.patch("data.institutional_controlled_5_cycle_smoke_review_r60_8_r2._read_json", side_effect=fake_read_factory(portfolio_count=0)):
            out = build_smoke_review_r2()
        self.assertFalse(out["r60_8_r2_passed"])
        self.assertIn("NO_PORTFOLIO_APPROVED_FOR_SMOKE_RERUN", out["blocker_summary"])

    def test_dashboard_safe(self):
        dash = dashboard_payload({"resolved_regime":"EXTREME_BULL","r60_8_r2_passed":True,"blocker_summary":[]})
        self.assertEqual(dash["mode"], "R60_CONTROLLED_5_CYCLE_SMOKE_R2_REVIEW_NO_AUTO_START")
        self.assertFalse(dash["paper_position_created"])
        self.assertFalse(dash["paper_order_request_created"])

    def test_locks_closed(self):
        locks = governance_locks()
        for key in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "paper_order_request_created", "position_opening_enabled", "auto_start_enabled", "manual_start_executed"]:
            self.assertFalse(locks[key], key)

    def test_run_writes_outputs(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            with mock.patch("data.institutional_controlled_5_cycle_smoke_review_r60_8_r2.SMOKE_REVIEW_R2_JSON_PATH", tmp / "r60_8_r2_controlled_5_cycle_smoke_review_latest.json"), \
                 mock.patch("data.institutional_controlled_5_cycle_smoke_review_r60_8_r2.SMOKE_REVIEW_R2_CSV_PATH", tmp / "r60_8_r2_controlled_5_cycle_smoke_review_cycles.csv"), \
                 mock.patch("data.institutional_controlled_5_cycle_smoke_review_r60_8_r2.SMOKE_REVIEW_R2_HISTORY_CSV_PATH", tmp / "r60_8_r2_controlled_5_cycle_smoke_review_history.csv"), \
                 mock.patch("data.institutional_controlled_5_cycle_smoke_review_r60_8_r2.DASHBOARD_STATUS_PATH", tmp / "r60_8_r2_latest_runtime_status_smoke_review.json"), \
                 mock.patch("data.institutional_controlled_5_cycle_smoke_review_r60_8_r2.SOURCE_OF_TRUTH_PATH", tmp / "r60_8_r2_source_of_truth.json"), \
                 mock.patch("data.institutional_controlled_5_cycle_smoke_review_r60_8_r2._read_json", side_effect=fake_read_factory()):
                out = run_smoke_review_r2(overwrite=True, progress=False)
                self.assertTrue(out["r60_8_r2_passed"])
                self.assertTrue((tmp / "r60_8_r2_controlled_5_cycle_smoke_review_latest.json").exists())
                self.assertTrue((tmp / "r60_8_r2_controlled_5_cycle_smoke_review_cycles.csv").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
