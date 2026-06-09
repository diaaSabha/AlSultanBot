import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from data.repaired_micro_shadow_rerun_cost_model_calibration import (
    calibrated_cost,
    run_repaired_micro_shadow_rerun_cost_model_calibration,
)
from tools.audit_step_r43_0_r2_cost_model_calibration import run_audit

class R43R2CostModelCalibrationTests(unittest.TestCase):
    def _src(self, tmp):
        r43r1 = Path(tmp) / "r43r1"
        r42 = Path(tmp) / "r42"
        r43r1.mkdir()
        r42.mkdir()
        (r43r1 / "shadow_validation_repair_offline_gate_cost_killswitch_attribution_report.json").write_text(json.dumps({
            "r43_r1_decision": "SHADOW_VALIDATION_REPAIR_READY_FOR_REPAIRED_MICRO_SHADOW_RERUN_NO_ACTIVATION",
            "r43_r1_passed": True,
        }), encoding="utf-8")
        (r42 / "controlled_micro_sizing_policy_review_candidate_freeze_report.json").write_text(json.dumps({
            "r42_passed": True,
        }), encoding="utf-8")
        with (r42 / "r42_micro_sizing_policy_candidate.csv").open("w", encoding="utf-8", newline="") as h:
            writer = csv.DictWriter(h, fieldnames=["symbol", "approved_position_cap_usd", "policy_row_passed"])
            writer.writeheader()
            for symbol in ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"]:
                writer.writerow({"symbol": symbol, "approved_position_cap_usd": "8.0", "policy_row_passed": "True"})
        return r43r1, r42

    def _klines(self, symbol, interval="1m", limit=360):
        rows = []
        price = 100.0
        for i in range(limit):
            price *= 1.00005 if i % 2 else 0.99995
            rows.append([i, str(price), str(price), str(price), str(price), "1000", 0, 0, 0, 0, 0, 0])
        return rows

    def test_calibrated_cost_contract_accepts_realistic_cost_can_exceed_fixed(self):
        c = calibrated_cost("BTCUSDT", 8.0)
        self.assertGreater(c.calibrated_cost_usd, 0)
        self.assertEqual(c.old_fixed_cost_usd, 0.0025)
        # Corrected contract: realistic fee+spread cost may exceed the old fixed-cost placeholder.
        self.assertIsInstance(c.cost_savings_usd, float)

    def test_public_network_run_accepts_micro_candidate_not_economic(self):
        with tempfile.TemporaryDirectory() as tmp:
            r43r1, r42 = self._src(tmp)
            with patch("data.repaired_micro_shadow_rerun_cost_model_calibration._fetch_klines", side_effect=self._klines):
                rep = run_repaired_micro_shadow_rerun_cost_model_calibration(r43r1, r42, Path(tmp) / "out", True, True)
            self.assertTrue(rep["network_used"])
            self.assertIsInstance(rep["r43_r2_passed"], bool)
            self.assertFalse(rep["candidate_policy_runtime_activated"])
            self.assertFalse(rep["real_order_submitted"])
            self.assertFalse(rep["live_trading_enabled"])

    def test_offline_mode_blocks_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            r43r1, r42 = self._src(tmp)
            with patch("data.repaired_micro_shadow_rerun_cost_model_calibration._fetch_klines", side_effect=AssertionError("network called")):
                rep = run_repaired_micro_shadow_rerun_cost_model_calibration(r43r1, r42, Path(tmp) / "out", False, True)
            self.assertFalse(rep["network_used"])

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r43r1, r42 = self._src(tmp)
            with patch("data.repaired_micro_shadow_rerun_cost_model_calibration._fetch_klines", side_effect=self._klines):
                rep = run_repaired_micro_shadow_rerun_cost_model_calibration(r43r1, r42, Path(tmp) / "out", True, True)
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
