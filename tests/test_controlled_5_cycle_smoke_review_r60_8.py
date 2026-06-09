
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data.institutional_controlled_5_cycle_smoke_review_r60_8 import (
    build_smoke_review,
    build_cycle_rows,
    dashboard_payload,
    governance_locks,
    run_smoke_review,
)

def fake_read_factory(entry_count=0, portfolio_count=0):
    def fake_read(path):
        s = str(path)
        if "r60_7" in s:
            return {"r60_7_passed": True, "resolved_regime": "EXTREME_BULL", "regime_confidence": 1.0, "total_proposed_allocation_usd": 0}
        if "r60_4" in s:
            return {"r60_4_passed": True, "entry_approved_review_only_count": entry_count}
        if "r60_5" in s:
            return {"r60_5_passed": True, "portfolio_approved_review_only_count": portfolio_count, "total_proposed_allocation_usd": 25 if portfolio_count else 0}
        if "r60_6" in s:
            return {"position_manager_contract_status": "POSITION_MANAGER_V2_DYNAMIC_EXIT_CONTRACT_CREATED"}
        return {}
    return fake_read

class Controlled5CycleSmokeReviewR608Tests(unittest.TestCase):
    def test_zero_entry_review_passes_without_opening(self):
        with mock.patch("data.institutional_controlled_5_cycle_smoke_review_r60_8._read_json", side_effect=fake_read_factory(0, 0)):
            out = build_smoke_review()
        self.assertTrue(out["r60_8_passed"])
        self.assertEqual(out["review_cycle_count"], 5)
        self.assertEqual(out["no_position_reason"], "NO_POSITION_OPENED_BY_ENTRY_GATE")
        self.assertFalse(out["auto_start_enabled"])
        self.assertFalse(out["paper_position_created"])
        self.assertFalse(out["paper_order_request_created"])
        self.assertFalse(out["real_order_submitted"])

    def test_portfolio_zero_blocks_after_entry(self):
        with mock.patch("data.institutional_controlled_5_cycle_smoke_review_r60_8._read_json", side_effect=fake_read_factory(1, 0)):
            out = build_smoke_review()
        self.assertEqual(out["no_position_reason"], "NO_POSITION_OPENED_BY_PORTFOLIO_RISK")

    def test_ready_but_no_auto_start_when_portfolio_has_candidate(self):
        with mock.patch("data.institutional_controlled_5_cycle_smoke_review_r60_8._read_json", side_effect=fake_read_factory(1, 1)):
            out = build_smoke_review()
        self.assertTrue(out["r60_8_passed"])
        self.assertEqual(out["no_position_reason"], "SMOKE_REVIEW_READY_REQUIRES_SEPARATE_MANUAL_START_STEP")
        self.assertFalse(out["manual_start_executed"])
        self.assertFalse(out["position_opening_enabled"])

    def test_missing_dry_blocks(self):
        with mock.patch("data.institutional_controlled_5_cycle_smoke_review_r60_8._read_json", return_value={}):
            out = build_smoke_review()
        self.assertFalse(out["r60_8_passed"])
        self.assertIn("SOURCE_R60_7_DRY_CYCLE_MISSING", out["blocker_summary"])

    def test_dashboard_payload_safe(self):
        dash = dashboard_payload({"resolved_regime": "EXTREME_BULL", "r60_8_passed": True, "blocker_summary": []})
        self.assertEqual(dash["mode"], "R60_CONTROLLED_5_CYCLE_SMOKE_REVIEW_NO_AUTO_START")
        self.assertFalse(dash["paper_order_request_created"])
        self.assertFalse(dash["runner_execution_started"])

    def test_locks_closed(self):
        locks = governance_locks()
        for key in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "paper_order_request_created", "network_used", "position_opening_enabled", "auto_start_enabled"]:
            self.assertFalse(locks[key], key)

    def test_run_writes_outputs(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            with mock.patch("data.institutional_controlled_5_cycle_smoke_review_r60_8.SMOKE_REVIEW_JSON_PATH", tmp / "r60_8_controlled_5_cycle_smoke_review_latest.json"), \
                 mock.patch("data.institutional_controlled_5_cycle_smoke_review_r60_8.SMOKE_REVIEW_CSV_PATH", tmp / "r60_8_controlled_5_cycle_smoke_review_cycles.csv"), \
                 mock.patch("data.institutional_controlled_5_cycle_smoke_review_r60_8.SMOKE_REVIEW_HISTORY_CSV_PATH", tmp / "r60_8_controlled_5_cycle_smoke_review_history.csv"), \
                 mock.patch("data.institutional_controlled_5_cycle_smoke_review_r60_8.SOURCE_OF_TRUTH_PATH", tmp / "r60_8_source_of_truth.json"), \
                 mock.patch("data.institutional_controlled_5_cycle_smoke_review_r60_8.DASHBOARD_STATUS_PATH", tmp / "r60_8_latest_runtime_status_smoke_review.json"), \
                 mock.patch("data.institutional_controlled_5_cycle_smoke_review_r60_8._read_json", side_effect=fake_read_factory(0, 0)):
                out = run_smoke_review(overwrite=True, progress=False)
                self.assertTrue(out["r60_8_passed"])
                self.assertTrue((tmp / "r60_8_controlled_5_cycle_smoke_review_latest.json").exists())
                self.assertTrue((tmp / "r60_8_controlled_5_cycle_smoke_review_cycles.csv").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
