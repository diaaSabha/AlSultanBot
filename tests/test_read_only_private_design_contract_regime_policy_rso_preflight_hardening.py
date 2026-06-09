import csv
import json
import tempfile
import unittest
from pathlib import Path

from data.read_only_private_design_contract_regime_policy_rso_preflight_hardening import run_read_only_private_design_contract_regime_policy_rso_preflight_hardening
from tools.audit_step_r40_0_read_only_private_design_rso_preflight import run_audit

class R40ReadOnlyPrivateDesignRsoPreflightTests(unittest.TestCase):
    def _sources(self, root):
        r39 = Path(root) / "r39"
        r37 = Path(root) / "r37"
        r39.mkdir()
        r37.mkdir()
        (r39 / "read_only_private_architecture_regime_rso_pipeline_order_audit_report.json").write_text(json.dumps({
            "r39_decision": "READ_ONLY_PRIVATE_ARCHITECTURE_REGIME_RSO_PIPELINE_ORDER_AUDIT_READY_FOR_DESIGN_REVIEW_NO_RUNTIME_ACTIVATION",
            "r39_passed": True,
            "failed_regime_count": 1,
            "rso_pipeline_order_issue_count": 0,
        }), encoding="utf-8")
        with (r39 / "r39_regime_failure_attribution.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=[
                "regime_id","closed_trade_count","rejected_trade_count","win_rate_percent","profit_factor","net_pnl_usd",
                "average_reward_risk_ratio","drawdown_percent","pnl_share_percent","regime_passed",
                "suspected_failure_cause","required_policy_action"
            ])
            writer.writeheader()
            writer.writerow({"regime_id":"TRENDING","closed_trade_count":300,"rejected_trade_count":30,"win_rate_percent":84.0,"profit_factor":7.0,"net_pnl_usd":35.0,"average_reward_risk_ratio":1.4,"drawdown_percent":0.1,"pnl_share_percent":60.0,"regime_passed":"True","suspected_failure_cause":"PASSED_OR_MINOR_ATTRIBUTION_ONLY","required_policy_action":"KEEP_DEFAULT_POLICY_MONITOR_ONLY"})
            writer.writerow({"regime_id":"CHOPPY_RANDOM_WALK","closed_trade_count":20,"rejected_trade_count":10,"win_rate_percent":40.0,"profit_factor":0.8,"net_pnl_usd":-0.4,"average_reward_risk_ratio":0.7,"drawdown_percent":0.2,"pnl_share_percent":2.0,"regime_passed":"False","suspected_failure_cause":"CHOPPY_OR_RANDOM_WALK_ENTRY_NOISE","required_policy_action":"CONVERT_TO_WATCH_OR_MICRO_POSITION_UNTIL_REGIME_SPECIFIC_EDGE_CONFIRMED"})
        with (r39 / "r39_artifact_dependency_manifest.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["dependency_id","producer_stage","consumer_stage","artifact_name","dependency_rule","preflight_required","dependency_passed"])
            writer.writeheader()
            for i in range(9):
                writer.writerow({"dependency_id":f"DEP-{i}","producer_stage":"producer","consumer_stage":"rso_official_review_checkpoint","artifact_name":f"artifact_{i}.csv","dependency_rule":"producer_before_consumer","preflight_required":"True","dependency_passed":"True"})
        return r39, r37

    def test_ready_with_valid_r39_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            r39, r37 = self._sources(tmp)
            report = run_read_only_private_design_contract_regime_policy_rso_preflight_hardening(
                r39_input_dir=r39,
                r37_input_dir=r37,
                output_dir=Path(tmp) / "out",
                overwrite=True,
            )
            self.assertTrue(report["r40_passed"])
            self.assertTrue(report["next_operator_design_review_allowed"])
            self.assertFalse(report["next_private_runtime_activation_allowed"])
            self.assertFalse(report["next_real_order_allowed"])
            self.assertFalse(report["next_live_trading_allowed"])

    def test_holds_when_r39_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_read_only_private_design_contract_regime_policy_rso_preflight_hardening(
                r39_input_dir=Path(tmp) / "missing",
                r37_input_dir=Path(tmp) / "missing37",
                output_dir=Path(tmp) / "out",
                overwrite=True,
            )
            self.assertFalse(report["r40_passed"])
            self.assertIn("CRITICAL_R40_0_DESIGN_GATE_FAILURES_PRESENT", report["blocker_summary"])

    def test_failed_regime_gets_policy_action(self):
        with tempfile.TemporaryDirectory() as tmp:
            r39, r37 = self._sources(tmp)
            report = run_read_only_private_design_contract_regime_policy_rso_preflight_hardening(
                r39_input_dir=r39,
                r37_input_dir=r37,
                output_dir=Path(tmp) / "out",
                overwrite=True,
            )
            self.assertEqual(report["failed_regime_count"], 1)
            rows = list(csv.DictReader((Path(tmp) / "out" / "r40_regime_specific_policy_review.csv").open(encoding="utf-8")))
            failed = [r for r in rows if r["source_regime_passed"] == "False"]
            self.assertEqual(len(failed), 1)
            self.assertIn(failed[0]["sizing_mode"], {"MICRO", "DEFENSIVE_MICRO", "ZERO", "NORMAL_WITH_CAP"})

    def test_rso_preflight_rules_are_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            r39, r37 = self._sources(tmp)
            report = run_read_only_private_design_contract_regime_policy_rso_preflight_hardening(
                r39_input_dir=r39,
                r37_input_dir=r37,
                output_dir=Path(tmp) / "out",
                overwrite=True,
            )
            self.assertEqual(report["rso_preflight_rule_count"], 9)
            self.assertEqual(report["rso_preflight_rule_fail_count"], 0)

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r39, r37 = self._sources(tmp)
            report = run_read_only_private_design_contract_regime_policy_rso_preflight_hardening(
                r39_input_dir=r39,
                r37_input_dir=r37,
                output_dir=Path(tmp) / "out",
                overwrite=True,
            )
            self.assertFalse(report["real_credentials_loaded"])
            self.assertFalse(report["api_key_input_allowed"])
            self.assertFalse(report["api_key_loaded"])
            self.assertFalse(report["private_endpoint_used"])
            self.assertFalse(report["signed_request_used"])
            self.assertFalse(report["order_endpoint_used"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading_enabled"])

    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"], "PASS")

if __name__ == "__main__":
    unittest.main()
