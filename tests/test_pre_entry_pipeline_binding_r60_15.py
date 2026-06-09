import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data import live_public_paper_observation_pipeline_bound_r60_15 as mod
from tools.audit_r60_15_pre_entry_pipeline_binding import run_audit


class R6015HF3CandidateHandoffGuardTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS")
        self.assertEqual(report["fail_count"], 0)

    def test_approved_pipeline_creates_contract_and_blocks_unbound_r60_14(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            def fake_read(path):
                s = str(path)
                if "r60_1" in s:
                    return {"r60_1_passed": True}
                if "r60_2" in s:
                    return {"r60_2_passed": True, "resolved_regime": "EXTREME_BULL", "regime_confidence": 1.0}
                if "r60_3" in s:
                    return {"r60_3_passed": True, "edge_signal_count": 1, "top_edge": {"signal_score": 10}}
                if "r60_4_r2" in s:
                    return {"r60_4_r2_passed": True, "resolved_regime": "EXTREME_BULL", "entry_approved_review_only_count": 1, "top_approved_entry": {"symbol": "BNBUSDT", "edge_type": "TREND_BULL_LONG", "direction": "LONG"}}
                if "r60_6_r1" in s:
                    return {"r60_6_r1_passed": True, "approved_position_plan_count": 1, "top_approved_position_plan": {"symbol": "BNBUSDT", "edge_type": "TREND_BULL_LONG", "direction": "LONG"}}
                if "r60_5_r1" in s:
                    return {"r60_5_r1_passed": True, "portfolio_approved_review_only_count": 1, "top_portfolio_candidate": {"symbol": "BNBUSDT", "edge_type": "TREND_BULL_LONG", "direction": "LONG", "proposed_allocation_usd": 44.625, "estimated_risk_heat_usd": 0.322161}}
                if "r60_7_r1" in s:
                    return {"r60_7_r1_passed": True, "dry_candidate_carry_forward": True}
                return {}

            with mock.patch.object(mod, "R60_ROOT", root), \
                 mock.patch.object(mod, "PRE_ENTRY_REPORT_PATH", root / "r60_15_pre_entry_pipeline_binding_report.json"), \
                 mock.patch.object(mod, "PRE_ENTRY_LEDGER_PATH", root / "r60_15_pre_entry_pipeline_decision_ledger.csv"), \
                 mock.patch.object(mod, "LATEST_STATUS_PATH", root / "r60_15_latest_runtime_status.json"), \
                 mock.patch.object(mod, "BOUND_CANDIDATE_CONTRACT_PATH", root / "r60_15_bound_candidate_contract_latest.json"), \
                 mock.patch.object(mod, "_read_json", side_effect=fake_read), \
                 mock.patch.object(mod, "run_layer", side_effect=lambda name, progress=False: {"layer_name": name, "passed": True, "status": "COMPLETED"}):
                report = mod.run(cycles=1, sleep_seconds=0, progress=False)
                self.assertTrue(report["pipeline_approved"])
                self.assertFalse(report["paper_observation_opened"])
                self.assertTrue(report["bound_candidate_contract_created"])
                self.assertTrue(report["r60_14_unbound_delegation_blocked"])
                self.assertEqual(report["next_step_allowed"], "R60_14_BOUND_CANDIDATE_CONSUMER_REQUIRED")
                self.assertTrue((root / "r60_15_bound_candidate_contract_latest.json").exists())

    def test_guard_detects_bnb_expected_btc_observed_mismatch(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            contract_path = root / "contract.json"
            guard_path = root / "guard.json"
            contract = {
                "candidate_symbol": "BNBUSDT",
                "candidate_edge_type": "TREND_BULL_LONG",
                "candidate_direction": "LONG",
            }
            contract_path.write_text(__import__("json").dumps(contract), encoding="utf-8")
            def fake_read(path):
                s = str(path)
                if "r60_14_latest" in s:
                    return {"symbol": "BTCUSDT", "edge_type": "TREND_BULL_LONG", "direction": "LONG", "open_observation_count": 1}
                if "r60_14_position" in s:
                    return {"symbol": "BTCUSDT", "edge_type": "TREND_BULL_LONG", "direction": "LONG", "entry_price": 63718.97}
                return {}
            with mock.patch.object(mod, "R60_14_STATUS_PATH", root / "r60_14_latest_runtime_status.json"), \
                 mock.patch.object(mod, "R60_14_POSITION_STATE_PATH", root / "r60_14_position_state_latest.json"), \
                 mock.patch.object(mod, "HANDOFF_GUARD_REPORT_PATH", guard_path), \
                 mock.patch.object(mod, "_read_json", side_effect=fake_read):
                report = mod.compare_candidate_to_r60_14(contract)
                self.assertFalse(report["candidate_handoff_match"])
                self.assertTrue(report["invalid_unbound_r60_14_observation_detected"])
                self.assertIn("symbol", report["mismatch_fields"])
                self.assertEqual(report["next_step_allowed"], "R60_14_BOUND_CANDIDATE_CONSUMER_REQUIRED")


if __name__ == "__main__":
    unittest.main()
