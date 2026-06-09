"""CleanFull v0.45.6.11-r9-r9 Rule Selection Objective CMAB constants.
Real Data Only / Virtual Trader Only / No Real Money Execution.
"""
from __future__ import annotations

VERSION = "0.45.6.11-r9-r9"
STEP_NAME = "RSO Symbol Concentration Repair + Multi-Symbol Robustness Validation"

ALPHA_POOL_RULES = [
    "Momentum_Breakout",
    "Momentum_Continuation",
    "Volume_Breakout",
    "Volatility_Expansion",
    "Quiet_Trend_Follow",
    "Mean_Reversion",
    "Range_Extreme_Reversion",
    "Statistical_Arb",
    "Liquidity_Rotation",
    "Inertia_Trend",
    "Pullback_Continuation",
    "Volatility_Fade",
]
MIN_ALPHA_POOL_RULES = 12

OBJECTIVE_FUNCTION_TEXT = "Fitness_rule = E[R] / sigma_R - (lambda * MaxDD_recent) - C_execution"
UCB1_SELECTION_TEXT = "Selection_Score = Fitness_rule + c * sqrt(ln(T) / N_rule)"

EXPLORATION_RATE = 1.414
FITNESS_DRAWDOWN_PENALTY = 2.0
EXECUTION_COST_R = 0.01
CORRELATION_BLOCK_THRESHOLD = 0.70
EXPLORATION_SMALL_PROXY = 0.10
STANDARD_SIZE_PROXY = 1.00
MIN_RULE_TRIALS = 5
MIN_SELECTED_TRADES = 50
DEFAULT_FORWARD_WINDOWS = 6
MONTE_CARLO_RUNS = 64
MAX_OOS_DEGRADATION_PERCENT = 40.0
MIN_OOS_POSITIVE_WINDOW_SHARE_PERCENT = 70.0
MIN_MONTE_CARLO_PASS_SHARE_PERCENT = 60.0
MAX_MONTE_CARLO_DECISION_FLIP_PERCENT = 15.0
MAX_TOP_SYMBOL_PNL_CONCENTRATION_PERCENT = 75.0
RNG_SEED = 45611

KILL_SWITCH_STATES = {"NO_TRADE", "LOW_EDGE_NO_TRADE", "UNTRADEABLE"}
TREND_RULES = {"Momentum_Breakout", "Momentum_Continuation", "Quiet_Trend_Follow", "Inertia_Trend", "Pullback_Continuation"}
BREAKOUT_RULES = {"Momentum_Breakout", "Volume_Breakout", "Volatility_Expansion"}
MEAN_REVERSION_RULES = {"Mean_Reversion", "Range_Extreme_Reversion", "Volatility_Fade", "Statistical_Arb"}
LIQUIDITY_RULES = {"Volume_Breakout", "Liquidity_Rotation", "Statistical_Arb"}

# r9-r9 multi-symbol robustness gates
MIN_SYMBOL_DIVERSIFICATION_COUNT = 5
SYMBOL_CONCENTRATION_REPORT_FILENAME = "rule_selection_objective_symbol_concentration_report.csv"
FORWARD_INTEGRITY_REPORT_FILENAME = "rule_selection_objective_forward_integrity_report.json"

# r9-r9 symbol concentration repair outputs
SYMBOL_CONCENTRATION_CONTROL_MAX_PERCENT = 75.0
MIN_NON_TOP_SYMBOL_NET_PNL_POINTS = 0.0
SYMBOL_ROBUSTNESS_REPORT_FILENAME = "rule_selection_objective_multi_symbol_robustness_report.json"
SYMBOL_ADJUSTED_SELECTED_TRADES_FILENAME = "rule_selection_objective_symbol_adjusted_selected_trades.csv"
