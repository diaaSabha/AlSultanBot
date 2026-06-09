import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from data.liquidity_capacity_calibration_sizing_gate_repair import run_liquidity_capacity_calibration_sizing_gate_repair
from tools.audit_step_r41_0_r1_liquidity_capacity_calibration import run_audit

class R41R1LiquidityCapacityCalibrationTests(unittest.TestCase):
    def _sources(self, root):
        r41 = Path(root) / "r41"
        r40 = Path(root) / "r40"
        r37 = Path(root) / "r37"
        r41.mkdir()
        r40.mkdir()
        r37.mkdir()
        (r41 / "capital_scaling_ev_sensitivity_liquidity_aware_paper_sizing_review_report.json").write_text(json.dumps({
            "r41_decision": "CAPITAL_SCALING_EV_SENSITIVITY_HELD_FOR_REPAIR_OR_EXTENDED_PAPER_OBSERVATION_NO_ACTIVATION",
            "r41_passed": False,
            "symbol_sizing_pass_count": 2,
            "passed_scaling_scenario_count": 0,
        }), encoding="utf-8")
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
        }), encoding="utf-8")
        with (r40 / "r40_regime_specific_policy_review.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=[
                "regime_id","source_regime_passed","recommended_policy_action"
            ])
            writer.writeheader()
            writer.writerow({"regime_id":"TRENDING","source_regime_passed":"True","recommended_policy_action":"KEEP_DEFAULT_POLICY_MONITOR_ONLY"})
            writer.writerow({"regime_id":"CHOPPY_RANDOM_WALK","source_regime_passed":"False","recommended_policy_action":"WATCH_OR_MICRO_ONLY_UNTIL_CHOPPY_EDGE_CONFIRMED"})
        return r41, r40, r37

    def _fake_klines(self, symbol, interval, limit):
        base = 100.0
        vol = 5000.0
        if symbol in {"BTCUSDT", "ETHUSDT"}:
            vol = 800000.0
        elif symbol in {"SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT"}:
            vol = 180000.0
        elif symbol in {"DOGEUSDT", "LINKUSDT", "AVAXUSDT", "TRXUSDT"}:
            vol = 40000.0
        else:
            vol = 12000.0
        return [[i, str(base), str(base * 1.001), str(base * 0.999), str(base), str(vol), 0, 0, 0, 0, 0, 0] for i in range(limit)]

    def test_offline_mode_holds_without_live_public_liquidity(self):
        with tempfile.TemporaryDirectory() as tmp:
            r41, r40, r37 = self._sources(tmp)
            report = run_liquidity_capacity_calibration_sizing_gate_repair(
                r41_input_dir=r41,
                r40_input_dir=r40,
                r37_input_dir=r37,
                output_dir=Path(tmp) / "out",
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["network_used"])
            self.assertFalse(report["r41_r1_passed"])
            self.assertIn("CRITICAL_R41_0_R1_CALIBRATION_FAILURES_PRESENT", report["blocker_summary"])

    def test_ready_with_valid_sources_and_public_liquidity(self):
        with tempfile.TemporaryDirectory() as tmp:
            r41, r40, r37 = self._sources(tmp)
            with patch("data.liquidity_capacity_calibration_sizing_gate_repair._fetch_binance_klines", side_effect=self._fake_klines):
                report = run_liquidity_capacity_calibration_sizing_gate_repair(
                    r41_input_dir=r41,
                    r40_input_dir=r40,
                    r37_input_dir=r37,
                    output_dir=Path(tmp) / "out",
                    overwrite=True,
                )
            self.assertTrue(report["network_used"])
            self.assertTrue(report["r41_r1_passed"])
            self.assertGreaterEqual(report["micro_eligible_symbol_count"], 6)
            self.assertGreaterEqual(report["passed_conditional_scaling_scenario_count"], 8)

    def test_liquidity_gate_is_tier_aware(self):
        with tempfile.TemporaryDirectory() as tmp:
            r41, r40, r37 = self._sources(tmp)
            with patch("data.liquidity_capacity_calibration_sizing_gate_repair._fetch_binance_klines", side_effect=self._fake_klines):
                report = run_liquidity_capacity_calibration_sizing_gate_repair(
                    r41_input_dir=r41,
                    r40_input_dir=r40,
                    r37_input_dir=r37,
                    output_dir=Path(tmp) / "out",
                    overwrite=True,
                )
            rows = list(csv.DictReader((Path(tmp) / "out" / "r41_r1_liquidity_capacity_calibration.csv").open(encoding="utf-8")))
            tiers = {row["recommended_default_tier"] for row in rows}
            self.assertTrue({"MICRO", "MINI"}.issubset(tiers) or "NORMAL" in tiers)

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r41, r40, r37 = self._sources(tmp)
            with patch("data.liquidity_capacity_calibration_sizing_gate_repair._fetch_binance_klines", side_effect=self._fake_klines):
                report = run_liquidity_capacity_calibration_sizing_gate_repair(
                    r41_input_dir=r41,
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
