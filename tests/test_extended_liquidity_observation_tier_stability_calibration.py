import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from data.extended_liquidity_observation_tier_stability_calibration import run_extended_liquidity_observation_tier_stability_calibration
from tools.audit_step_r41_0_r2_extended_liquidity_stability import run_audit

class R41R2ExtendedLiquidityTests(unittest.TestCase):
    def _sources(self, root):
        r41r1 = Path(root) / "r41r1"
        r37 = Path(root) / "r37"
        r41r1.mkdir()
        r37.mkdir()
        (r41r1 / "liquidity_capacity_calibration_sizing_gate_repair_report.json").write_text(json.dumps({
            "r41_r1_decision": "LIQUIDITY_CAPACITY_CALIBRATION_HELD_FOR_EXTENDED_LIQUIDITY_OBSERVATION_NO_ACTIVATION",
            "r41_r1_passed": False,
            "micro_eligible_symbol_count": 3,
            "mini_eligible_symbol_count": 1,
        }), encoding="utf-8")
        (r37 / "controlled_paper_runtime_7_14_day_observation_mega_pack_report.json").write_text(json.dumps({
            "expected_value_per_trade_usd": 0.06073836
        }), encoding="utf-8")
        return r41r1, r37

    def _fake_klines(self, symbol, interval, limit):
        base = 100.0
        if symbol in {"BTCUSDT", "ETHUSDT"}:
            vol = 800000.0
        elif symbol in {"SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT"}:
            vol = 180000.0
        elif symbol in {"DOGEUSDT", "LINKUSDT", "AVAXUSDT", "TRXUSDT"}:
            vol = 40000.0
        else:
            vol = 12000.0
        interval_boost = {"1m": 1.0, "5m": 4.5, "15m": 12.0}.get(interval, 1.0)
        vol *= interval_boost
        return [[i, str(base), str(base * 1.001), str(base * 0.999), str(base), str(vol), 0, 0, 0, 0, 0, 0] for i in range(limit)]

    def test_offline_mode_holds_without_live_public_liquidity(self):
        with tempfile.TemporaryDirectory() as tmp:
            r41r1, r37 = self._sources(tmp)
            report = run_extended_liquidity_observation_tier_stability_calibration(
                r41_r1_input_dir=r41r1,
                r37_input_dir=r37,
                output_dir=Path(tmp) / "out",
                allow_public_network=False,
                overwrite=True,
            )
            self.assertFalse(report["network_used"])
            self.assertFalse(report["r41_r2_passed"])

    def test_ready_with_valid_sources_and_public_liquidity(self):
        with tempfile.TemporaryDirectory() as tmp:
            r41r1, r37 = self._sources(tmp)
            with patch("data.extended_liquidity_observation_tier_stability_calibration._fetch_binance_klines", side_effect=self._fake_klines):
                report = run_extended_liquidity_observation_tier_stability_calibration(
                    r41_r1_input_dir=r41r1,
                    r37_input_dir=r37,
                    output_dir=Path(tmp) / "out",
                    overwrite=True,
                )
            self.assertTrue(report["network_used"])
            self.assertTrue(report["r41_r2_passed"])
            self.assertGreaterEqual(report["interval_observation_count"], 36)
            self.assertGreaterEqual(report["policy_candidate_symbol_count"], 3)

    def test_multi_interval_tier_stability_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            r41r1, r37 = self._sources(tmp)
            with patch("data.extended_liquidity_observation_tier_stability_calibration._fetch_binance_klines", side_effect=self._fake_klines):
                report = run_extended_liquidity_observation_tier_stability_calibration(
                    r41_r1_input_dir=r41r1,
                    r37_input_dir=r37,
                    output_dir=Path(tmp) / "out",
                    overwrite=True,
                )
            self.assertEqual(report["interval_count"], 3)
            self.assertEqual(report["tier_stability_symbol_count"], 12)

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r41r1, r37 = self._sources(tmp)
            with patch("data.extended_liquidity_observation_tier_stability_calibration._fetch_binance_klines", side_effect=self._fake_klines):
                report = run_extended_liquidity_observation_tier_stability_calibration(
                    r41_r1_input_dir=r41r1,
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
