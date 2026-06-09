import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from research.rso_final_integrity_audit_engine import (
    _time_concentration,
    _trade_contribution,
    _rule_contribution,
    _leakage_column_audit,
    run_rso_final_integrity_audit,
)
from research.rso_final_integrity_audit_constants import REQUIRED_SOURCE_DECISION


class TestRSOFinalIntegrityAuditStatic(unittest.TestCase):
    def test_time_concentration_uses_row_windows_and_passes_balanced_data(self):
        df = pd.DataFrame({
            "selected_rule_pnl_points": [10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 1, 1],
            "selected_rule_pnl_r": [1] * 12,
            "selected_rule": ["A", "B"] * 6,
        })
        windows, meta = _time_concentration(df)
        self.assertGreaterEqual(meta["time_window_count"], 6)
        self.assertIn("top_time_window_pnl_concentration_percent", meta)
        self.assertFalse(windows.empty)

    def test_trade_contribution_flags_top_10_fields(self):
        df = pd.DataFrame({"selected_rule_pnl_points": [100, 10, 10, -5], "selected_rule_pnl_r": [1, 1, 1, -1]})
        top, meta = _trade_contribution(df)
        self.assertIn("top_trade_pnl_concentration_percent", meta)
        self.assertIn("top_10_trade_pnl_concentration_percent", meta)
        self.assertFalse(top.empty)

    def test_rule_contribution_calculates_rule_concentration(self):
        df = pd.DataFrame({
            "selected_rule": ["Momentum_Breakout", "Mean_Reversion", "Mean_Reversion"],
            "selected_rule_pnl_points": [5.0, 10.0, -1.0],
        })
        report, meta = _rule_contribution(df)
        self.assertIn("top_rule_pnl_concentration_percent", meta)
        self.assertIn("selection_share_percent", report.columns)

    def test_leakage_column_audit_allows_post_trade_pnl_but_flags_future_selection(self):
        df = pd.DataFrame({
            "selected_rule": ["A"],
            "selected_rule_pnl_points": [1.0],
            "selected_future_label": [1],
        })
        audit, meta = _leakage_column_audit(df)
        self.assertFalse(meta["leakage_column_audit_passed"])
        self.assertGreater(meta["future_selection_column_count"], 0)
        self.assertIn("suspect_selection_leakage_column", audit.columns)

    def test_symbol_adjusted_audit_uses_r9_r9_official_columns(self):
        from research.rso_final_integrity_audit_engine import _symbol_adjusted_diagnostic_only
        selected = pd.DataFrame({"selected_rule_pnl_points": [100.0, 50.0]})
        adjusted = pd.DataFrame({
            "selected_rule_pnl_points": [100.0, 50.0],
            "symbol_adjusted_pnl_points": [10.0, 5.0],
            "symbol_adjusted_pnl_r": [1.0, 0.5],
        })
        meta = _symbol_adjusted_diagnostic_only(selected, adjusted, {
            "selected_rule_net_pnl_points": 150.0,
            "symbol_adjusted_net_pnl_points": 15.0,
            "symbol_adjusted_net_pnl_r": 1.5,
        })
        self.assertTrue(meta["symbol_adjusted_diagnostic_only_passed"])
        self.assertEqual(meta["symbol_adjusted_pnl_column_used"], "symbol_adjusted_pnl_points")
        self.assertEqual(meta["symbol_adjusted_pnl_points_audit"], 15.0)

    def test_end_to_end_minimal_ready_report(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "rso"
            out = Path(td) / "audit"
            src.mkdir()
            n = 120
            pnl = [10.0] * n
            selected = pd.DataFrame({
                "selected_rule_pnl_points": pnl,
                "selected_rule_pnl_r": [1.0] * n,
                "selected_rule": ["RuleA", "RuleB", "RuleC", "RuleD", "RuleE", "RuleF"] * 20,
                "symbol": ["BTCUSDT", "ETHUSDT", "SOLUSDT", "ADAUSDT"] * 30,
            })
            selected.to_csv(src / "rule_selection_objective_selected_trades.csv", index=False)
            forward = pd.DataFrame({
                "window_id": list(range(1, 7)),
                "selected_rule_net_pnl_points": [200.0] * 6,
                "window_positive": [True] * 6,
            })
            forward.to_csv(src / "rule_selection_objective_forward_windows.csv", index=False)
            mc = pd.DataFrame({"pass_run": [True] * 64, "decision_flip_percent": [1.0] * 64})
            mc.to_csv(src / "rule_selection_objective_monte_carlo.csv", index=False)
            pd.DataFrame({"step": list(range(1, n + 1)), "rule": ["RuleA"] * n}).to_csv(src / "rule_selection_objective_rule_fitness_history.csv", index=False)
            adjusted = selected.copy()
            adjusted["symbol_adjusted_pnl_points"] = [8.0] * n
            adjusted["symbol_adjusted_pnl_r"] = [0.8] * n
            adjusted.to_csv(src / "rule_selection_objective_symbol_adjusted_selected_trades.csv", index=False)
            report = {
                "rule_selection_objective_decision": REQUIRED_SOURCE_DECISION,
                "selected_rule_net_pnl_points": sum(pnl),
                "selected_rule_net_pnl_r": float(n),
                "monte_carlo_noise_pass_share_percent": 100.0,
                "monte_carlo_average_decision_flip_percent": 1.0,
                "symbol_adjusted_net_pnl_points": 960.0,
                "symbol_adjusted_net_pnl_r": 96.0,
                "blocker_summary": [],
            }
            (src / "rule_selection_objective_cmab_report.json").write_text(json.dumps(report), encoding="utf-8")
            audit = run_rso_final_integrity_audit(str(src), str(out), overwrite=True)
            self.assertEqual(audit["rso_final_integrity_decision"], "RSO_FINAL_INTEGRITY_LEAKAGE_TIME_AUDIT_READY_FOR_REVIEW")
            self.assertTrue(audit["pnl_reconciliation_passed"])
            self.assertTrue(audit["forward_window_reconciliation_passed"])


if __name__ == "__main__":
    unittest.main()
