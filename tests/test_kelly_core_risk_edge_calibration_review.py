import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from data.kelly_core_risk_edge_calibration_review import (
    _kelly,
    run_kelly_core_risk_edge_calibration_review,
)
from tools.audit_step_r44_2_kelly_core_risk_edge_calibration import run_audit

class R44_2KellyCoreRiskEdgeCalibrationTests(unittest.TestCase):
    def _src(self, tmp):
        src = Path(tmp) / "r44_1"
        src.mkdir()
        (src / "dynamic_sizing_shadow_validation_trade_eligibility_diagnostics_report.json").write_text(json.dumps({
            "r44_1_passed": True,
            "top_primary_blocker": "KELLY_CORE_RISK",
            "unique_primary_blocker_count": 1,
            "expected_move_gap_avg_percent": 998.98,
            "expected_move_gap_max_percent": 998.99,
        }), encoding="utf-8")
        with (src / "r44_1_eligibility_calibration_map.csv").open("w", encoding="utf-8", newline="") as h:
            writer = csv.DictWriter(h, fieldnames=[
                "symbol","current_expected_move_percent","required_return_with_min_edge_percent",
                "required_expected_move_increase_percent","current_minimum_viable_position_usd",
                "current_break_even_return_percent","current_reason","calibration_path"
            ])
            writer.writeheader()
            writer.writerow({
                "symbol":"BTCUSDT","current_expected_move_percent":"0.10",
                "required_return_with_min_edge_percent":"1.10",
                "required_expected_move_increase_percent":"1.00",
                "current_minimum_viable_position_usd":"999999999",
                "current_break_even_return_percent":"1.0",
                "current_reason":"CORE_RISK_KELLY_OR_RISK_AMOUNT_ZERO",
                "calibration_path":"REVIEW_SIGNAL_PROBABILITY_RR_OR_SKIP",
            })
        return src

    def _klines(self, symbol, interval="1m", limit=240):
        rows = []
        price = 100.0
        for i in range(limit):
            price *= 1.0002 if i % 2 else 0.99995
            rows.append([i, str(price), str(price), str(price), str(price), "1000", 0, 0, 0, 0, 0, 0])
        return rows

    def test_kelly_negative_blocks_risk_increase(self):
        raw = _kelly(0.492, 0.8, 1.0)
        self.assertLess(raw, 0)

    def test_ready_with_public_network_and_r44_1_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._src(tmp)
            with patch("data.kelly_core_risk_edge_calibration_review._fetch_klines", side_effect=self._klines):
                rep = run_kelly_core_risk_edge_calibration_review(src, Path(tmp)/"r44r1", Path(tmp)/"out", True, True)
            self.assertTrue(rep["network_used"])
            self.assertTrue(rep["r44_2_passed"])
            self.assertFalse(rep["risk_increase_allowed_now"])
            self.assertFalse(rep["next_risk_percent_increase_allowed"])
            self.assertEqual(rep["critical_gate_fail_count"], 0)

    def test_offline_mode_blocks_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._src(tmp)
            with patch("data.kelly_core_risk_edge_calibration_review._fetch_klines", side_effect=AssertionError("network called")):
                rep = run_kelly_core_risk_edge_calibration_review(src, Path(tmp)/"r44r1", Path(tmp)/"out", False, True)
            self.assertFalse(rep["network_used"])

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._src(tmp)
            with patch("data.kelly_core_risk_edge_calibration_review._fetch_klines", side_effect=self._klines):
                rep = run_kelly_core_risk_edge_calibration_review(src, Path(tmp)/"r44r1", Path(tmp)/"out", True, True)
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
