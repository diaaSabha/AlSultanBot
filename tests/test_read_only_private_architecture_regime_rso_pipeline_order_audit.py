import csv
import json
import tempfile
import unittest
from pathlib import Path

from data.read_only_private_architecture_regime_rso_pipeline_order_audit import run_read_only_private_architecture_regime_rso_pipeline_order_audit
from tools.audit_step_r39_0_read_only_private_regime_rso import run_audit

class R39ReadOnlyPrivateRegimeRsoTests(unittest.TestCase):
    def _sources(self, root):
        r38 = Path(root) / "r38"
        r37 = Path(root) / "r37"
        r38.mkdir()
        r37.mkdir()
        (r38 / "pre_private_pre_live_readiness_audit_mega_pack_report.json").write_text(json.dumps({
            "r38_decision": "PRE_PRIVATE_PRE_LIVE_READINESS_AUDIT_READY_FOR_READ_ONLY_PRIVATE_ARCHITECTURE_REVIEW_NO_ACTIVATION",
            "r38_passed": True,
            "next_read_only_private_architecture_review_allowed": True,
        }), encoding="utf-8")
        (r37 / "controlled_paper_runtime_7_14_day_observation_mega_pack_report.json").write_text(json.dumps({
            "r37_decision": "CONTROLLED_PAPER_RUNTIME_7_14_DAY_OBSERVATION_STABLE_READY_FOR_PRE_PRIVATE_READINESS_AUDIT_NO_LIVE_ACTIVATION",
            "r37_passed": True,
            "network_used": True,
            "public_data_source": "BINANCE_PUBLIC_KLINES",
            "active_paper_policy_id": "R32R2R1-CAL-0003",
            "regime_pass_share_percent": 75.0,
            "top_regime_pnl_share_percent": 64.5,
        }), encoding="utf-8")
        with (r37 / "r37_regime_governance.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=[
                "group_type","group_id","closed_trade_count","rejected_trade_count","win_rate_percent",
                "profit_factor","net_pnl_usd","average_reward_risk_ratio","drawdown_percent","pnl_share_percent","group_passed"
            ])
            writer.writeheader()
            writer.writerow({"group_type":"regime","group_id":"TRENDING","closed_trade_count":300,"rejected_trade_count":30,"win_rate_percent":84.0,"profit_factor":7.0,"net_pnl_usd":35.0,"average_reward_risk_ratio":1.4,"drawdown_percent":0.1,"pnl_share_percent":60.0,"group_passed":"True"})
            writer.writerow({"group_type":"regime","group_id":"CHOPPY_RANDOM_WALK","closed_trade_count":20,"rejected_trade_count":10,"win_rate_percent":40.0,"profit_factor":0.8,"net_pnl_usd":-0.4,"average_reward_risk_ratio":0.7,"drawdown_percent":0.2,"pnl_share_percent":2.0,"group_passed":"False"})
        return r38, r37

    def test_ready_with_valid_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            r38, r37 = self._sources(tmp)
            report = run_read_only_private_architecture_regime_rso_pipeline_order_audit(
                r38_input_dir=r38,
                r37_input_dir=r37,
                output_dir=Path(tmp) / "out",
                project_root=Path(tmp),
                overwrite=True,
            )
            self.assertTrue(report["r39_passed"])
            self.assertTrue(report["next_read_only_private_design_review_allowed"])
            self.assertFalse(report["next_private_runtime_activation_allowed"])
            self.assertFalse(report["next_real_order_allowed"])
            self.assertFalse(report["next_live_trading_allowed"])

    def test_holds_when_r38_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            r37 = Path(tmp) / "r37"
            r37.mkdir()
            report = run_read_only_private_architecture_regime_rso_pipeline_order_audit(
                r38_input_dir=Path(tmp) / "missing",
                r37_input_dir=r37,
                output_dir=Path(tmp) / "out",
                project_root=Path(tmp),
                overwrite=True,
            )
            self.assertFalse(report["r39_passed"])
            self.assertIn("CRITICAL_R39_0_ARCHITECTURE_GATE_FAILURES_PRESENT", report["blocker_summary"])

    def test_regime_attribution_detects_failed_regime(self):
        with tempfile.TemporaryDirectory() as tmp:
            r38, r37 = self._sources(tmp)
            report = run_read_only_private_architecture_regime_rso_pipeline_order_audit(
                r38_input_dir=r38,
                r37_input_dir=r37,
                output_dir=Path(tmp) / "out",
                project_root=Path(tmp),
                overwrite=True,
            )
            self.assertEqual(report["failed_regime_count"], 1)
            rows = list(csv.DictReader((Path(tmp) / "out" / "r39_regime_failure_attribution.csv").open(encoding="utf-8")))
            failed = [r for r in rows if r["regime_passed"] == "False"]
            self.assertEqual(len(failed), 1)
            self.assertIn("CHOPPY", failed[0]["suspected_failure_cause"])

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r38, r37 = self._sources(tmp)
            report = run_read_only_private_architecture_regime_rso_pipeline_order_audit(
                r38_input_dir=r38,
                r37_input_dir=r37,
                output_dir=Path(tmp) / "out",
                project_root=Path(tmp),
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
