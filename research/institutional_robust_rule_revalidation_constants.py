"""Constants for CleanFull v0.45.6.11-r8-r1.

Institutional Robust Rule Revalidation with Institutional Composite Score.
Real Data Only / Virtual Trader Only / No Real Money Execution.
"""

VERSION = "CleanFull v0.45.6.11-r8-r1"
IMPLEMENTATION_SCOPE = (
    "ROBUST_RULE_REVALIDATION_WITH_INSTITUTIONAL_COMPOSITE_SCORE_"
    "REAL_DATA_VIRTUAL_TRADER_ONLY_NO_REAL_MONEY_EXECUTION"
)

STATUS_COMPLETED = "INSTITUTIONAL_ROBUST_RULE_REVALIDATION_COMPLETED"
DECISION_READY = "INSTITUTIONAL_ROBUST_RULE_REVALIDATION_READY_FOR_FORWARD_SAMPLE_EXPANSION"
DECISION_HELD = "INSTITUTIONAL_ROBUST_RULE_REVALIDATION_HELD_FOR_RULE_REDESIGN"

MIN_FORWARD_WINDOWS = 4
DEFAULT_FORWARD_WINDOWS = 6
MIN_SELECTED_TRADE_COUNT = 50
MIN_OOS_POSITIVE_WINDOW_SHARE_PERCENT = 60.0
MAX_OOS_DEGRADATION_PERCENT = 40.0
MIN_MONTE_CARLO_PASS_SHARE_PERCENT = 70.0
MAX_MONTE_CARLO_DECISION_FLIP_PERCENT = 5.0
MONTE_CARLO_RUN_COUNT = 64
MONTE_CARLO_NOISE_STD = 0.015

# Zero-based parameter discipline: rules are selected from percentile families,
# not static absolute score gates such as 50/85.
PERCENTILE_GRID = [55, 60, 65, 70, 75, 80, 85]
ROLLING_LOOKBACK_MIN = 30

# Regime-conditioned kill-switch terms. These states are not entered by the rule.
KILL_SWITCH_STATES = {"CHOPPY_RANDOM_WALK", "CHOPPY", "LOW_EDGE_NO_TRADE", "UNCLEAR"}

# Report/output files.
REPORT_FILE = "institutional_robust_rule_revalidation_report.json"
CANDIDATES_FILE = "institutional_robust_rule_revalidation_candidates.csv"
FORWARD_WINDOWS_FILE = "institutional_robust_rule_revalidation_forward_windows.csv"
SELECTED_TRADES_FILE = "institutional_robust_rule_revalidation_selected_trades.csv"
MONTE_CARLO_FILE = "institutional_robust_rule_revalidation_monte_carlo.csv"
RULE_THRESHOLDS_FILE = "institutional_robust_rule_revalidation_regime_thresholds.csv"
