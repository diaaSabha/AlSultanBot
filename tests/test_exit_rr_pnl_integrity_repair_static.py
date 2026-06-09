from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from tools.audit_exit_rr_pnl_integrity_repair import run_audit
from research.exit_rr_pnl_integrity_repair_engine import run_exit_rr_pnl_integrity_repair


class ExitRRPnlIntegrityRepairStaticTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_no_fallback_when_pnl_missing(self):
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as out:
            src_path = Path(src)
            pd.DataFrame({"trade_id": ["a", "b"], "symbol": ["BTCUSDT", "ETHUSDT"]}).to_csv(src_path / "professional_exit_rr_review_decisions.csv", index=False)
            (src_path / "professional_exit_rr_review_report.json").write_text('{"exit_rr_virtual_net_pnl_points": 100.0, "review_record_count": 2, "virtual_trade_count": 2}', encoding="utf-8")
            result = run_exit_rr_pnl_integrity_repair(src_path, Path(out), progress=False)
            self.assertFalse(result["per_trade_pnl_available"])
            self.assertFalse(result["pnl_fallback_used"])
            self.assertIn("NO_PER_TRADE_PNL_AVAILABLE_NO_FALLBACK_ALLOWED", result["blocker_summary"])

    def test_reconstructs_trade_level_pnl_without_total_distribution(self):
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as out:
            src_path = Path(src)
            pd.DataFrame(
                {
                    "trade_id": ["a", "a", "b", "b"],
                    "symbol": ["BTCUSDT"] * 4,
                    "timeframe": ["15m"] * 4,
                    "exit_action": ["HOLD", "HARD_EXIT", "HOLD", "TRAILING_ACTIVATION"],
                    "xgb_probability": [0.7, 0.62, 0.6, 0.61],
                    "exit_rr_realized_pnl_points": [0.0, 10.0, 0.0, -3.0],
                    "review_index": [1, 2, 1, 2],
                }
            ).to_csv(src_path / "professional_exit_rr_review_decisions.csv", index=False)
            (src_path / "professional_exit_rr_review_report.json").write_text('{"exit_rr_virtual_net_pnl_points": 7.0, "review_record_count": 4, "virtual_trade_count": 2}', encoding="utf-8")
            result = run_exit_rr_pnl_integrity_repair(src_path, Path(out), progress=False)
            self.assertTrue(result["per_trade_pnl_available"])
            self.assertFalse(result["pnl_fallback_used"])
            self.assertEqual(result["trade_level_pnl_record_count"], 2)
            self.assertAlmostEqual(result["trade_level_pnl_sum_points"], 7.0)

    def test_prefers_professional_exit_rr_virtual_trader_file(self):
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as out:
            src_path = Path(src)
            pd.DataFrame({
                "symbol": ["BTCUSDT", "ETHUSDT"],
                "timeframe": ["15m", "1h"],
                "entry_timestamp": ["2026-01-01", "2026-01-02"],
                "exit_timestamp": ["2026-01-01 01:00", "2026-01-02 01:00"],
                "exit_review_action": ["HARD_EXIT", "TRAILING_ACTIVATION"],
                "exit_rr_realized_pnl_points": [12.0, -2.0],
            }).to_csv(src_path / "professional_exit_rr_virtual_trader_decisions.csv", index=False)
            pd.DataFrame({
                "review_timestamp": ["bad"],
                "exit_rr_realized_pnl_points": [9999.0],
            }).to_csv(src_path / "professional_exit_rr_review_decisions.csv", index=False)
            (src_path / "professional_exit_rr_review_report.json").write_text('{"exit_rr_virtual_net_pnl_points": 10.0, "review_record_count": 20, "virtual_trade_count": 2}', encoding="utf-8")
            result = run_exit_rr_pnl_integrity_repair(src_path, Path(out), progress=False)
            self.assertTrue(result["per_trade_pnl_available"])
            self.assertEqual(result["official_trade_level_pnl_column"], "exit_rr_realized_pnl_points")
            self.assertIn("professional_exit_rr_virtual_trader_decisions.csv", result["source_csv_path"])
            self.assertAlmostEqual(result["trade_level_pnl_sum_points"], 10.0)

    def test_report_contains_safety_flags(self):
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as out:
            src_path = Path(src)
            pd.DataFrame({"trade_id": [str(i) for i in range(30)], "exit_rr_realized_pnl_points": [1.0] * 30}).to_csv(src_path / "professional_exit_rr_review_decisions.csv", index=False)
            (src_path / "professional_exit_rr_review_report.json").write_text('{"exit_rr_virtual_net_pnl_points": 30.0, "review_record_count": 30, "virtual_trade_count": 30}', encoding="utf-8")
            result = run_exit_rr_pnl_integrity_repair(src_path, Path(out), progress=False)
            self.assertFalse(result["real_money_execution_enabled"])
            self.assertFalse(result["real_order_request_created"])
            self.assertFalse(result["live_trading_enabled"])
            self.assertFalse(result["time_decay_pnl_multiplier_used"])


if __name__ == "__main__":
    unittest.main()
