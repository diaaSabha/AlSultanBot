import unittest
import pandas as pd

from research.rule_selection_objective_cmab_constants import ALPHA_POOL_RULES, MIN_ALPHA_POOL_RULES, MIN_RULE_TRIALS
from research.rule_selection_objective_cmab_engine import (
    RuleSelectionObjective,
    _forward_windows,
    _forward_integrity,
    _merge_one,
    _select_rules,
    _concentration,
    _symbol_concentration_repair,
)


class TestRuleSelectionObjectiveCMABStatic(unittest.TestCase):
    def test_alpha_pool_has_full_literal_minimum(self):
        self.assertGreaterEqual(len(ALPHA_POOL_RULES), MIN_ALPHA_POOL_RULES)
        self.assertEqual(len(set(ALPHA_POOL_RULES)), len(ALPHA_POOL_RULES))

    def test_fitness_objective_penalizes_drawdown_and_cost(self):
        rso = RuleSelectionObjective()
        high_dd = rso.calculate_fitness(1.0, 1.0, 1.0, 0.1)
        low_dd = rso.calculate_fitness(1.0, 1.0, 0.1, 0.1)
        self.assertGreater(low_dd, high_dd)

    def test_contextual_bandit_globally_explores_zero_trial_rules(self):
        rso = RuleSelectionObjective()
        chosen = []
        for _ in range(len(ALPHA_POOL_RULES)):
            rule, size, exploration = rso.select_optimal_rule("Quiet_Range", ["Mean_Reversion", "Statistical_Arb"])
            chosen.append(rule)
            self.assertTrue(exploration)
            self.assertLess(size, 1.0)
            rso.update_rule(rule, 0.0, len(chosen))
        self.assertEqual(set(chosen), set(ALPHA_POOL_RULES))

    def test_select_rules_forces_minimum_exploration_for_all_arms(self):
        n = len(ALPHA_POOL_RULES) * MIN_RULE_TRIALS + 5
        df = pd.DataFrame({
            "entry_id": [str(i) for i in range(n)],
            "_row_id": range(n),
            "institutional_composite_final_score": [55.0] * n,
            "mfe_mae_opportunity_score": [60.0] * n,
            "mfe_ratio": [1.0] * n,
            "mae_ratio": [0.5] * n,
            "efficiency_score": [1.0] * n,
            "market_state": ["LOW_EDGE_NO_TRADE"] * n,
            "strategy_family": ["Mean_Reversion"] * n,
            "symbol": ["BTCUSDT"] * n,
            "timeframe": ["1h"] * n,
            "pnl_points": [1.0] * n,
            "pnl_r": [0.1] * n,
        })
        selected, selector, candidates, diag = _select_rules(df, progress=False)
        trials = {rule: selector.rule_stats[rule].trials for rule in ALPHA_POOL_RULES}
        self.assertTrue(all(v >= MIN_RULE_TRIALS for v in trials.values()))
        self.assertFalse(selected.empty)
        self.assertGreater(diag["rows_with_candidate_count"], 0)

    def test_forward_windows_integrity_reconciles_selected_pnl(self):
        df = pd.DataFrame({"_row_id": range(12), "pnl_points": [2.0]*12, "selected_rule_pnl_points": [1.0]*12})
        out = _forward_windows(df, windows=3)
        self.assertEqual(len(out), 3)
        integrity = _forward_integrity(out, 12.0)
        self.assertTrue(integrity["forward_window_integrity_passed"])
        self.assertAlmostEqual(integrity["forward_window_pnl_sum_points"], 12.0)

    def test_forward_integrity_blocks_positive_total_zero_positive_windows(self):
        fw = pd.DataFrame({
            "selected_rule_net_pnl_points": [-1.0, -2.0, -3.0],
            "window_positive": [False, False, False],
            "oos_degradation_percent": [0.0, 0.0, 0.0],
        })
        integrity = _forward_integrity(fw, 10.0)
        self.assertFalse(integrity["forward_window_integrity_passed"])
        self.assertEqual(integrity["forward_window_integrity_reason"], "POSITIVE_TOTAL_WITH_ZERO_POSITIVE_WINDOWS")

    def test_row_index_fallback_handles_string_columns(self):
        left = pd.DataFrame({"entry_id": ["a", "b"], "pnl_points": [1.0, 2.0]})
        right = pd.DataFrame({"entry_id": ["x", "y"], "symbol": ["BTCUSDT", "ETHUSDT"], "score": [10.0, 20.0]})
        merged, mode, matches = _merge_one(left, right, "_opp")
        self.assertEqual(mode, "row_index_fallback_dtype_safe")
        self.assertEqual(matches, 2)
        self.assertIn("symbol", merged.columns)
        self.assertEqual(str(merged.loc[0, "symbol"]), "BTCUSDT")

    def test_concentration_reports_top_symbol(self):
        df = pd.DataFrame({
            "symbol": ["A", "A", "B"],
            "selected_rule": ["x", "x", "y"],
            "selected_rule_pnl_points": [10.0, 10.0, 1.0],
        })
        conc = _concentration(df)
        self.assertEqual(conc["top_symbol"], "A")
        self.assertGreater(conc["top_symbol_pnl_concentration_percent"], 90.0)
        self.assertEqual(conc["positive_symbol_count"], 2)

    def test_rule_pool_not_dead_for_low_edge(self):
        rso = RuleSelectionObjective()
        rules = rso.compatible_rules_for_state("LOW_EDGE_NO_TRADE")
        self.assertGreater(len(rules), 0)
        self.assertIn("Statistical_Arb", rules)

    def test_symbol_concentration_repair_caps_top_symbol_and_keeps_positive(self):
        df = pd.DataFrame({
            "symbol": ["BTCUSDT", "BTCUSDT", "ETHUSDT", "SOLUSDT", "ADAUSDT", "XRPUSDT"],
            "selected_rule": ["x", "x", "y", "z", "a", "b"],
            "selected_rule_pnl_points": [200.0, 200.0, 20.0, 20.0, 20.0, 20.0],
            "selected_rule_pnl_r": [20.0, 20.0, 2.0, 2.0, 2.0, 2.0],
        })
        adjusted, diag = _symbol_concentration_repair(df, max_concentration_percent=75.0)
        self.assertTrue(diag["symbol_concentration_control_applied"])
        self.assertLessEqual(diag["symbol_adjusted_top_symbol_pnl_concentration_percent"], 75.000001)
        self.assertGreater(diag["symbol_adjusted_net_pnl_points"], 0.0)
        self.assertIn("symbol_adjusted_pnl_points", adjusted.columns)

    def test_symbol_concentration_repair_requires_non_btc_profit(self):
        df = pd.DataFrame({
            "symbol": ["BTCUSDT", "BTCUSDT"],
            "selected_rule": ["x", "x"],
            "selected_rule_pnl_points": [100.0, 100.0],
            "selected_rule_pnl_r": [10.0, 10.0],
        })
        _, diag = _symbol_concentration_repair(df, max_concentration_percent=75.0)
        self.assertFalse(diag["multi_symbol_robustness_passed"])
        self.assertIn("NON_BTC_NET_PNL_NOT_POSITIVE", diag["symbol_repair_reason"])


if __name__ == "__main__":
    unittest.main()
