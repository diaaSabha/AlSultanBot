import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from data.dynamic_sizing_shadow_validation_trade_eligibility_diagnostics import (
    build_diagnostics,
    run_dynamic_sizing_shadow_validation_trade_eligibility_diagnostics,
)
from tools.audit_step_r44_1_dynamic_sizing_diagnostics import run_audit

class R44_1DynamicSizingDiagnosticsTests(unittest.TestCase):
    def _src(self, tmp):
        src = Path(tmp) / "r44"
        src.mkdir()
        (src / "institutional_dynamic_sizing_engine_completion_pack_report.json").write_text(json.dumps({
            "r44_r1_passed": True,
            "dynamic_policy_id": "R44R1-INSTITUTIONAL-DYNAMIC-SIZING-ENGINE-0001",
            "trade_decision_count": 0,
            "skip_decision_count": 2,
            "watch_decision_count": 0,
        }), encoding="utf-8")
        with (src / "r44_r1_final_trade_skip_watch_decisions.csv").open("w", encoding="utf-8", newline="") as h:
            writer = csv.DictWriter(h, fieldnames=[
                "symbol","decision","reason","applied_risk_percent","stop_loss_distance_percent",
                "correlation_penalty","regime_multiplier","liquidity_ceiling_usd","break_even_return_percent",
                "required_return_with_min_edge_percent","expected_move_percent","expected_net_profit_usd",
                "minimum_viable_position_usd","final_position_notional_usd"
            ])
            writer.writeheader()
            writer.writerow({
                "symbol":"BTCUSDT","decision":"SKIP","reason":"EXPECTED_MOVE_BELOW_REQUIRED_BREAK_EVEN_RETURN",
                "applied_risk_percent":"0.005","stop_loss_distance_percent":"0.2","correlation_penalty":"0.0",
                "regime_multiplier":"0.85","liquidity_ceiling_usd":"500","break_even_return_percent":"0.09",
                "required_return_with_min_edge_percent":"0.12","expected_move_percent":"0.05",
                "expected_net_profit_usd":"-0.01","minimum_viable_position_usd":"200","final_position_notional_usd":"0"
            })
            writer.writerow({
                "symbol":"ETHUSDT","decision":"SKIP","reason":"MINIMUM_VIABLE_POSITION_NOT_MET",
                "applied_risk_percent":"0.005","stop_loss_distance_percent":"0.2","correlation_penalty":"0.1",
                "regime_multiplier":"0.85","liquidity_ceiling_usd":"500","break_even_return_percent":"0.10",
                "required_return_with_min_edge_percent":"0.15","expected_move_percent":"0.08",
                "expected_net_profit_usd":"-0.02","minimum_viable_position_usd":"999999999","final_position_notional_usd":"0"
            })
        with (src / "r44_r1_cost_floor_minimum_viable_position.csv").open("w", encoding="utf-8", newline="") as h:
            writer = csv.DictWriter(h, fieldnames=[
                "symbol","break_even_return_percent","required_return_with_min_edge_percent",
                "expected_move_percent","expected_net_profit_usd","minimum_viable_position_usd",
                "cost_floor_passed","expected_move_gate_passed"
            ])
            writer.writeheader()
            writer.writerow({"symbol":"BTCUSDT","break_even_return_percent":"0.09","required_return_with_min_edge_percent":"0.12","expected_move_percent":"0.05","expected_net_profit_usd":"-0.01","minimum_viable_position_usd":"200","cost_floor_passed":"False","expected_move_gate_passed":"False"})
            writer.writerow({"symbol":"ETHUSDT","break_even_return_percent":"0.10","required_return_with_min_edge_percent":"0.15","expected_move_percent":"0.08","expected_net_profit_usd":"-0.02","minimum_viable_position_usd":"999999999","cost_floor_passed":"False","expected_move_gate_passed":"False"})
        return src

    def _klines(self, symbol, interval="1m", limit=120):
        rows = []
        price = 100.0
        for i in range(limit):
            price *= 1.0002 if i % 2 else 0.99995
            rows.append([i, str(price), str(price), str(price), str(price), "1000", 0, 0, 0, 0, 0, 0])
        return rows

    def test_diagnostics_classify_expected_move_break_even(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._src(tmp)
            _, _, diagnostics, summaries, calibration = build_diagnostics(src)
            blockers = {d.primary_blocker for d in diagnostics}
            self.assertIn("EXPECTED_MOVE_BREAK_EVEN", blockers)
            self.assertGreater(len(summaries), 0)
            self.assertEqual(len(calibration), 2)

    def test_ready_with_public_network_and_r44_r1_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._src(tmp)
            with patch("data.dynamic_sizing_shadow_validation_trade_eligibility_diagnostics._fetch_klines", side_effect=self._klines):
                rep = run_dynamic_sizing_shadow_validation_trade_eligibility_diagnostics(src, Path(tmp) / "out", True, True)
            self.assertTrue(rep["network_used"])
            self.assertTrue(rep["r44_1_passed"])
            self.assertEqual(rep["diagnostic_row_count"], 2)
            self.assertEqual(rep["critical_gate_fail_count"], 0)

    def test_offline_mode_blocks_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._src(tmp)
            with patch("data.dynamic_sizing_shadow_validation_trade_eligibility_diagnostics._fetch_klines", side_effect=AssertionError("network called")):
                rep = run_dynamic_sizing_shadow_validation_trade_eligibility_diagnostics(src, Path(tmp) / "out", False, True)
            self.assertFalse(rep["network_used"])

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._src(tmp)
            with patch("data.dynamic_sizing_shadow_validation_trade_eligibility_diagnostics._fetch_klines", side_effect=self._klines):
                rep = run_dynamic_sizing_shadow_validation_trade_eligibility_diagnostics(src, Path(tmp) / "out", True, True)
            self.assertFalse(rep["real_credentials_loaded"])
            self.assertFalse(rep["api_key_input_allowed"])
            self.assertFalse(rep["private_endpoint_used"])
            self.assertFalse(rep["signed_request_used"])
            self.assertFalse(rep["order_endpoint_used"])
            self.assertFalse(rep["real_order_submitted"])
            self.assertFalse(rep["live_trading_enabled"])

    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"], "PASS")

if __name__ == "__main__":
    unittest.main()
