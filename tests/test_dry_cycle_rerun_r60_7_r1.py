
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data.institutional_dry_cycle_rerun_r60_7_r1 import (
    build_dry_cycle_r1,
    dashboard_payload,
    governance_locks,
    run_dry_cycle_r1,
)

def fake_read_factory(ok=True, portfolio_count=1):
    def fake_read(path):
        s = str(path)
        if "r60_1" in s: return {"r60_1_passed": True}
        if "r60_2" in s: return {"r60_2_passed": True, "resolved_regime": "EXTREME_BULL", "regime_confidence": 1.0}
        if "r60_3" in s: return {"r60_3_passed": True, "edge_signal_count": 4, "strong_signal_count": 3}
        if "r60_4_r2" in s: return {"r60_4_r2_passed": ok, "resolved_regime": "EXTREME_BULL", "entry_approved_review_only_count": 1, "entry_blocked_review_only_count": 3}
        if "r60_5_r1" in s: return {"r60_5_r1_passed": ok, "portfolio_approved_review_only_count": portfolio_count, "portfolio_blocked_review_only_count": 0, "total_proposed_allocation_usd": 29.4, "total_estimated_risk_heat_usd": 0.3264, "top_portfolio_candidate": {"symbol":"BTCUSDT","edge_type":"TREND_BULL_LONG","direction":"LONG","proposed_allocation_usd":29.4,"estimated_risk_heat_usd":0.3264,"atr_policy_name":"BLENDED_15M_1H_TREND_ATR","minimum_age_seconds":900}}
        if "r60_6_r1" in s: return {"r60_6_r1_passed": ok, "approved_position_plan_count": 1, "blocked_position_plan_count": 3}
        return {}
    return fake_read

class DryCycleRerunR607R1Tests(unittest.TestCase):
    def test_dry_cycle_passes_with_candidate_carry_forward(self):
        with mock.patch("data.institutional_dry_cycle_rerun_r60_7_r1._read_json", side_effect=fake_read_factory()):
            out = build_dry_cycle_r1()
        self.assertTrue(out["r60_7_r1_passed"])
        self.assertEqual(out["layer_pass_count"], 6)
        self.assertTrue(out["dry_candidate_carry_forward"])
        self.assertEqual(out["top_portfolio_symbol"], "BTCUSDT")
        self.assertFalse(out["paper_order_request_created"])

    def test_zero_portfolio_candidate_blocks(self):
        with mock.patch("data.institutional_dry_cycle_rerun_r60_7_r1._read_json", side_effect=fake_read_factory(portfolio_count=0)):
            out = build_dry_cycle_r1()
        self.assertFalse(out["r60_7_r1_passed"])
        self.assertIn("NO_PORTFOLIO_APPROVED_AFTER_R60_5_R1", out["blocker_summary"])

    def test_dashboard_safe(self):
        dash = dashboard_payload({"resolved_regime":"EXTREME_BULL","r60_7_r1_passed":True,"blocker_summary":[]})
        self.assertEqual(dash["mode"], "R60_DRY_CYCLE_R1_RERUN_NO_POSITION_OPENING")
        self.assertFalse(dash["paper_position_created"])
        self.assertFalse(dash["paper_order_request_created"])

    def test_locks_closed(self):
        locks = governance_locks()
        for key in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "paper_order_request_created", "position_opening_enabled"]:
            self.assertFalse(locks[key], key)

    def test_run_writes_outputs(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            with mock.patch("data.institutional_dry_cycle_rerun_r60_7_r1.DRY_CYCLE_R1_JSON_PATH", tmp / "r60_7_r1_dry_cycle_latest.json"), \
                 mock.patch("data.institutional_dry_cycle_rerun_r60_7_r1.DRY_CYCLE_R1_CSV_PATH", tmp / "r60_7_r1_dry_cycle_layer_status.csv"), \
                 mock.patch("data.institutional_dry_cycle_rerun_r60_7_r1.DRY_CYCLE_R1_HISTORY_CSV_PATH", tmp / "r60_7_r1_dry_cycle_history.csv"), \
                 mock.patch("data.institutional_dry_cycle_rerun_r60_7_r1.DASHBOARD_STATUS_PATH", tmp / "r60_7_r1_latest_runtime_status_dry.json"), \
                 mock.patch("data.institutional_dry_cycle_rerun_r60_7_r1.SOURCE_OF_TRUTH_PATH", tmp / "r60_7_r1_source_of_truth.json"), \
                 mock.patch("data.institutional_dry_cycle_rerun_r60_7_r1._read_json", side_effect=fake_read_factory()):
                out = run_dry_cycle_r1(overwrite=True, progress=False)
                self.assertTrue(out["r60_7_r1_passed"])
                self.assertTrue((tmp / "r60_7_r1_dry_cycle_latest.json").exists())
                self.assertTrue((tmp / "r60_7_r1_latest_runtime_status_dry.json").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
