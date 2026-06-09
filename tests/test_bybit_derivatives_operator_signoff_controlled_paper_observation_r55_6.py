
import json
import tempfile
import unittest
from pathlib import Path

from research import bybit_derivatives_operator_signoff_controlled_paper_observation_r55_6 as mod


def _write_report(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


class R556OperatorSignoffTests(unittest.TestCase):
    def test_pending_requires_operator_signoff(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            r554 = root / "r554"
            r553a = root / "r553a"
            out = root / "out"
            _write_report(r554 / mod.SOURCE_R55_4_REPORT, {
                "oos_validation_contract_passed": False,
                "best_oos_candidate_id": "R55_3_CANDIDATE_02_SEED_BYBIT_REGIME_X_FUNDING_VOLATILE_TRANSITION|FUNDING_POSITIVE_EXTREME_SHORT",
                "best_oos_candidate_sample_count": 187,
                "best_oos_candidate_win_rate": 0.52406417,
                "best_oos_candidate_average_net_r": 0.02912672,
                "best_oos_candidate_profit_factor_net": 1.05245987,
                "blocker_summary": ["OOS_SAMPLE_COUNT_BELOW_GATE", "HOLDOUT_WINDOWS_PASSED_BELOW_GATE"],
            })
            _write_report(r553a / mod.SOURCE_R55_3A_REPORT, {
                "repaired_candidate_construction_contract_passed": False,
                "best_repair_candidate_train_profit_factor_net": 0.68286774,
            })
            rep = mod.run_default_bybit_derivatives_operator_signoff_controlled_paper_observation(
                output_dir=out,
                source_r55_4_dir=r554,
                source_r55_3a_dir=r553a,
                operator_decision="PENDING",
                overwrite_output=True,
            )
            self.assertTrue(rep.source_r55_4_positive_oos_edge_confirmed)
            self.assertFalse(rep.operator_signed_off)
            self.assertFalse(rep.controlled_paper_observation_allowed_now)
            self.assertIn("OPERATOR_SIGNOFF_REQUIRED", rep.blocker_summary)
            self.assertFalse(rep.real_order_created)
            self.assertFalse(rep.paper_order_created)

    def test_approved_creates_observation_package_without_orders(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            r554 = root / "r554"
            r553a = root / "r553a"
            out = root / "out"
            _write_report(r554 / mod.SOURCE_R55_4_REPORT, {
                "oos_validation_contract_passed": False,
                "best_oos_candidate_id": "R55_3_CANDIDATE_02_SEED_BYBIT_REGIME_X_FUNDING_VOLATILE_TRANSITION|FUNDING_POSITIVE_EXTREME_SHORT",
                "best_oos_candidate_sample_count": 187,
                "best_oos_candidate_win_rate": 0.52406417,
                "best_oos_candidate_average_net_r": 0.02912672,
                "best_oos_candidate_profit_factor_net": 1.05245987,
                "blocker_summary": ["OOS_SAMPLE_COUNT_BELOW_GATE", "HOLDOUT_WINDOWS_PASSED_BELOW_GATE"],
            })
            _write_report(r553a / mod.SOURCE_R55_3A_REPORT, {
                "repaired_candidate_construction_contract_passed": False,
                "best_repair_candidate_train_profit_factor_net": 0.68286774,
            })
            rep = mod.run_default_bybit_derivatives_operator_signoff_controlled_paper_observation(
                output_dir=out,
                source_r55_4_dir=r554,
                source_r55_3a_dir=r553a,
                operator_decision="APPROVED",
                operator_id="LOCAL_OPERATOR",
                overwrite_output=True,
            )
            self.assertTrue(rep.operator_signed_off)
            self.assertTrue(rep.controlled_paper_observation_allowed_now)
            self.assertTrue(rep.virtual_paper_observation_started)
            self.assertEqual(rep.approved_source_signal_direction, "SHORT")
            self.assertFalse(rep.public_network_requests_executed)
            self.assertFalse(rep.order_endpoint_used)
            self.assertFalse(rep.paper_order_created)
            self.assertFalse(rep.real_order_created)
            self.assertTrue((out / "r55_6_signal_policy.json").exists())
            self.assertTrue((out / "r55_6_empty_observation_ledger.csv").exists())

    def test_missing_source_holds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rep = mod.run_default_bybit_derivatives_operator_signoff_controlled_paper_observation(
                output_dir=root / "out",
                source_r55_4_dir=root / "missing",
                source_r55_3a_dir=root / "missing3a",
                operator_decision="APPROVED",
                overwrite_output=True,
            )
            self.assertFalse(rep.source_r55_4_report_loaded)
            self.assertFalse(rep.controlled_paper_observation_allowed_now)
            self.assertIn("SOURCE_R55_4_REPORT_NOT_LOADED", rep.blocker_summary)


if __name__ == "__main__":
    unittest.main()
