import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from data.capital_scaling_ev_sensitivity_liquidity_aware_paper_sizing_review import (
    run_capital_scaling_ev_sensitivity_liquidity_aware_paper_sizing_review,
)
from tools.audit_step_r41_0_capital_scaling_ev_liquidity_sizing import run_audit

class R41CapitalScalingEvLiquiditySizingTests(unittest.TestCase):
    def _sources(self, root):
        r40 = Path(root) / "r40"
        r37 = Path(root) / "r37"
        r39 = Path(root) / "memory/read_only_private_architecture_regime_rso_pipeline_order_audit"
        r40.mkdir(parents=True)
        r37.mkdir(parents=True)
        r39.mkdir(parents=True)
        (r40 / "read_only_private_design_contract_regime_policy_rso_preflight_hardening_report.json").write_text(json.dumps({
            "r40_decision": "READ_ONLY_PRIVATE_DESIGN_CONTRACT_REGIME_POLICY_RSO_PREFLIGHT_READY_FOR_OPERATOR_REVIEW_NO_RUNTIME_ACTIVATION",
            "r40_passed": True,
        }), encoding="utf-8")
        (r37 / "controlled_paper_runtime_7_14_day_observation_mega_pack_report.json").write_text(json.dumps({
            "closed_trade_count": 944,
            "net_pnl_usd": 57.33701313,
            "gross_profit_usd": 66.93509491,
            "gross_loss_usd": 9.59808178,
            "expected_value_per_trade_usd": 0.06073836,
            "profit_factor": 6.973799,
            "max_drawdown_percent": 0.098958,
            "average_reward_risk_ratio": 1.359449,
        }), encoding="utf-8")
        with (r40 / "r40_regime_specific_policy_review.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=[
                "regime_id","source_regime_passed","suspected_failure_cause","source_closed_trade_count",
                "source_win_rate_percent","source_profit_factor","source_net_pnl_usd","source_average_reward_risk_ratio",
                "source_pnl_share_percent","recommended_policy_action","sizing_mode","entry_permission","exit_requirement","review_passed"
            ])
            writer.writeheader()
            writer.writerow({"regime_id":"TRENDING","source_regime_passed":"True","suspected_failure_cause":"PASSED","source_closed_trade_count":300,"source_win_rate_percent":84,"source_profit_factor":7,"source_net_pnl_usd":35,"source_average_reward_risk_ratio":1.4,"source_pnl_share_percent":60,"recommended_policy_action":"KEEP_DEFAULT_POLICY_MONITOR_ONLY","sizing_mode":"NORMAL","entry_permission":"ALLOW","exit_requirement":"STANDARD","review_passed":"True"})
            writer.writerow({"regime_id":"CHOPPY_RANDOM_WALK","source_regime_passed":"False","suspected_failure_cause":"CHOPPY_OR_RANDOM_WALK_ENTRY_NOISE","source_closed_trade_count":20,"source_win_rate_percent":40,"source_profit_factor":0.8,"source_net_pnl_usd":-0.4,"source_average_reward_risk_ratio":0.7,"source_pnl_share_percent":2,"recommended_policy_action":"WATCH_OR_MICRO_ONLY_UNTIL_CHOPPY_EDGE_CONFIRMED","sizing_mode":"MICRO","entry_permission":"WATCH_OR_MICRO_ENTRY_ONLY","exit_requirement":"FAST_EXIT","review_passed":"True"})
        return r40, r37

    def _fake_klines(self, symbol, interval, limit):
        base = 100.0
        return [[i, str(base + i * 0.01), str(base + i * 0.02), str(base - i * 0.01), str(base + i * 0.005), "800000", 0, 0, 0, 0, 0, 0] for i in range(limit)]

    def test_offline_mode_holds_without_live_public_liquidity(self):
        with tempfile.TemporaryDirectory() as tmp:
            r40, r37 = self._sources(tmp)
            report = run_capital_scaling_ev_sensitivity_liquidity_aware_paper_sizing_review(
                r40_input_dir=r40,
                r37_input_dir=r37,
                output_dir=Path(tmp) / "out",
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["network_used"])
            self.assertFalse(report["r41_passed"])
            self.assertIn("CRITICAL_R41_0_SCALING_GATE_FAILURES_PRESENT", report["blocker_summary"])

    def test_ready_with_valid_sources_and_public_liquidity(self):
        with tempfile.TemporaryDirectory() as tmp:
            r40, r37 = self._sources(tmp)
            with patch("data.capital_scaling_ev_sensitivity_liquidity_aware_paper_sizing_review._fetch_binance_klines", side_effect=self._fake_klines):
                report = run_capital_scaling_ev_sensitivity_liquidity_aware_paper_sizing_review(
                    r40_input_dir=r40,
                    r37_input_dir=r37,
                    output_dir=Path(tmp) / "out",
                    overwrite=True,
                )
            self.assertTrue(report["network_used"])
            self.assertTrue(report["r41_passed"])
            self.assertGreaterEqual(report["passed_scaling_scenario_count"], 8)
            self.assertTrue(report["next_controlled_sizing_policy_review_allowed"])

    def test_failed_regime_reduced_to_micro_or_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            r40, r37 = self._sources(tmp)
            with patch("data.capital_scaling_ev_sensitivity_liquidity_aware_paper_sizing_review._fetch_binance_klines", side_effect=self._fake_klines):
                report = run_capital_scaling_ev_sensitivity_liquidity_aware_paper_sizing_review(
                    r40_input_dir=r40,
                    r37_input_dir=r37,
                    output_dir=Path(tmp) / "out",
                    overwrite=True,
                )
            self.assertGreaterEqual(report["failed_regime_reduced_count"], 1)

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r40, r37 = self._sources(tmp)
            with patch("data.capital_scaling_ev_sensitivity_liquidity_aware_paper_sizing_review._fetch_binance_klines", side_effect=self._fake_klines):
                report = run_capital_scaling_ev_sensitivity_liquidity_aware_paper_sizing_review(
                    r40_input_dir=r40,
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
