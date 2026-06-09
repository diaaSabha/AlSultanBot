import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data import bound_candidate_paper_observation_consumer_r60_16 as mod
from tools.audit_r60_16_bound_candidate_consumer import run_audit


class R6016BoundCandidateConsumerTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS")
        self.assertEqual(report["fail_count"], 0)

    def test_invalid_missing_contract_opens_no_observation(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with mock.patch.object(mod, "R60_ROOT", root), \
                 mock.patch.object(mod, "BOUND_CANDIDATE_CONTRACT_PATH", root / "missing.json"), \
                 mock.patch.object(mod, "SOURCE_R60_15_STATUS_PATH", root / "status.json"), \
                 mock.patch.object(mod, "REPORT_PATH", root / "report.json"), \
                 mock.patch.object(mod, "LATEST_STATUS_PATH", root / "latest.json"):
                report = mod.run_bound_candidate_consumer(cycles=1, allow_public_network=False)
                self.assertFalse(report["bound_candidate_contract_valid"])
                self.assertFalse(report["paper_observation_opened"])
                self.assertEqual(report["open_observation_count"], 0)
                self.assertIn("BOUND_CANDIDATE_CONTRACT_MISSING", report["blocker_summary"])
                self.assertFalse(report["paper_order_request_created"])
                self.assertFalse(report["real_order_submitted"])
                self.assertFalse(report["live_trading"])

    def test_valid_contract_opens_matching_bound_position(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            contract = {
                "contract_status": "R60_15_BOUND_CANDIDATE_CONTRACT_CREATED",
                "source_pipeline_approved": True,
                "source_dry_candidate_carry_forward": True,
                "candidate_symbol": "BNBUSDT",
                "candidate_edge_type": "TREND_BULL_LONG",
                "candidate_direction": "LONG",
                "candidate_allocation_usd": 44.625,
                "candidate_risk_heat_usd": 0.322161,
            }
            status = {
                "pre_entry_decision": {
                    "candidate_symbol": "BNBUSDT",
                    "candidate_edge_type": "TREND_BULL_LONG",
                    "candidate_direction": "LONG",
                }
            }
            contract_path = root / "contract.json"
            status_path = root / "status.json"
            contract_path.write_text(__import__("json").dumps(contract), encoding="utf-8")
            status_path.write_text(__import__("json").dumps(status), encoding="utf-8")

            with mock.patch.object(mod, "R60_ROOT", root), \
                 mock.patch.object(mod, "BOUND_CANDIDATE_CONTRACT_PATH", contract_path), \
                 mock.patch.object(mod, "SOURCE_R60_15_STATUS_PATH", status_path), \
                 mock.patch.object(mod, "REPORT_PATH", root / "report.json"), \
                 mock.patch.object(mod, "LATEST_STATUS_PATH", root / "latest.json"), \
                 mock.patch.object(mod, "POSITION_STATE_PATH", root / "position.json"), \
                 mock.patch.object(mod, "CYCLE_LEDGER_PATH", root / "cycle.csv"), \
                 mock.patch.object(mod, "OPEN_LEDGER_PATH", root / "open.csv"), \
                 mock.patch.object(mod, "CLOSED_LEDGER_PATH", root / "closed.csv"), \
                 mock.patch.object(mod, "SOURCE_OF_TRUTH_PATH", root / "sot.json"), \
                 mock.patch.object(mod, "fetch_public_price", return_value=(609.45, "/api/v3/ticker/price")), \
                 mock.patch.object(mod, "fetch_klines", return_value=[[0, 0, "610", "608"] for _ in range(20)]):
                report = mod.run_bound_candidate_consumer(cycles=1, allow_public_network=True, overwrite=True)
                self.assertTrue(report["bound_candidate_contract_valid"])
                self.assertTrue(report["candidate_match_verified"])
                self.assertEqual(report["observed_symbol"], "BNBUSDT")
                self.assertEqual(report["observed_edge_type"], "TREND_BULL_LONG")
                self.assertEqual(report["observed_direction"], "LONG")
                self.assertEqual(report["open_observation_count"], 1)
                self.assertTrue(report["r60_16_passed"])
                self.assertFalse(report["paper_order_request_created"])
                self.assertFalse(report["real_order_submitted"])
                self.assertFalse(report["live_trading"])


if __name__ == "__main__":
    unittest.main()
