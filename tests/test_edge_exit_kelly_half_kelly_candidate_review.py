import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from data.edge_exit_kelly_half_kelly_candidate_review import (
    run_edge_exit_kelly_half_kelly_candidate_review,
)
from tools.audit_step_r45_0_edge_exit_kelly_half_kelly_review import run_audit

class R45_0EdgeExitKellyHalfKellyReviewTests(unittest.TestCase):
    def _src(self, tmp):
        src = Path(tmp) / "r44_2"
        src.mkdir()
        (src / "kelly_core_risk_edge_calibration_review_report.json").write_text(json.dumps({
            "r44_2_passed": True,
            "positive_kelly_symbol_count": 0,
            "negative_kelly_symbol_count": 1,
            "average_raw_kelly_fraction": -0.147,
            "next_risk_percent_increase_allowed": False,
        }), encoding="utf-8")
        with (src / "r44_2_kelly_core_risk_calibration.csv").open("w", encoding="utf-8", newline="") as h:
            writer = csv.DictWriter(h, fieldnames=[
                "symbol","estimated_win_rate","estimated_avg_win_r","estimated_avg_loss_r",
                "raw_kelly_fraction","half_kelly_fraction","cost_adjusted_expectancy_r"
            ])
            writer.writeheader()
            writer.writerow({
                "symbol":"BTCUSDT","estimated_win_rate":"0.492","estimated_avg_win_r":"0.80",
                "estimated_avg_loss_r":"1.0","raw_kelly_fraction":"-0.147","half_kelly_fraction":"0.0",
                "cost_adjusted_expectancy_r":"-0.12"
            })
        return src

    def _klines(self, symbol, interval="1m", limit=360):
        rows = []
        price = 100.0
        for i in range(limit):
            if i < 200:
                price *= 1.0001 if i % 2 else 0.9999
            else:
                price *= 1.0003 if i % 3 else 0.99985
            high = price * 1.002
            low = price * 0.998
            volume = 1500 + (i % 10) * 100
            rows.append([i, str(price), str(high), str(low), str(price), str(volume), 0, 0, 0, 0, 0, 0])
        return rows

    def test_review_builds_candidates_and_blocks_runtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._src(tmp)
            with patch("data.edge_exit_kelly_half_kelly_candidate_review._fetch_klines", side_effect=self._klines):
                rep = run_edge_exit_kelly_half_kelly_candidate_review(src, Path(tmp)/"r44_1", Path(tmp)/"out", True, True)
            self.assertTrue(rep["r45_0_passed"])
            self.assertEqual(rep["entry_candidate_row_count"], 1)
            self.assertEqual(rep["exit_candidate_row_count"], 1)
            self.assertEqual(rep["kelly_requalification_row_count"], 1)
            self.assertFalse(rep["risk_increase_allowed_now"])
            self.assertFalse(rep["next_risk_percent_increase_allowed"])
            self.assertFalse(rep["half_kelly_runtime_activation_allowed_now"])

    def test_ready_with_public_network_and_r44_2_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._src(tmp)
            with patch("data.edge_exit_kelly_half_kelly_candidate_review._fetch_klines", side_effect=self._klines):
                rep = run_edge_exit_kelly_half_kelly_candidate_review(src, Path(tmp)/"r44_1", Path(tmp)/"out", True, True)
            self.assertTrue(rep["network_used"])
            self.assertEqual(rep["critical_gate_fail_count"], 0)
            self.assertTrue(rep["public_live_data_evidence_only"])

    def test_offline_mode_blocks_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._src(tmp)
            with patch("data.edge_exit_kelly_half_kelly_candidate_review._fetch_klines", side_effect=AssertionError("network called")):
                rep = run_edge_exit_kelly_half_kelly_candidate_review(src, Path(tmp)/"r44_1", Path(tmp)/"out", False, True)
            self.assertFalse(rep["network_used"])

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._src(tmp)
            with patch("data.edge_exit_kelly_half_kelly_candidate_review._fetch_klines", side_effect=self._klines):
                rep = run_edge_exit_kelly_half_kelly_candidate_review(src, Path(tmp)/"r44_1", Path(tmp)/"out", True, True)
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
