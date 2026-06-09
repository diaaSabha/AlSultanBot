"""CleanFull v0.45.6.11-r9-r10-r1 constants.
RSO Final Integrity + Leakage + Time Concentration Audit.
Real Data Only / Virtual Trader Only / No Real Money Execution.
"""

VERSION = "0.45.6.11-r9-r10"

RSO_REPORT_FILENAME = "rule_selection_objective_cmab_report.json"
SELECTED_TRADES_FILENAME = "rule_selection_objective_selected_trades.csv"
FORWARD_WINDOWS_FILENAME = "rule_selection_objective_forward_windows.csv"
MONTE_CARLO_FILENAME = "rule_selection_objective_monte_carlo.csv"
RULE_FITNESS_HISTORY_FILENAME = "rule_selection_objective_rule_fitness_history.csv"
SYMBOL_ADJUSTED_SELECTED_TRADES_FILENAME = "rule_selection_objective_symbol_adjusted_selected_trades.csv"
FINAL_AUDIT_REPORT_FILENAME = "rso_final_integrity_leakage_time_concentration_report.json"
TIME_CONCENTRATION_FILENAME = "rso_final_time_concentration_windows.csv"
TOP_TRADE_CONTRIBUTION_FILENAME = "rso_final_top_trade_contribution.csv"
RULE_CONTRIBUTION_FILENAME = "rso_final_rule_contribution.csv"
LEAKAGE_COLUMN_AUDIT_FILENAME = "rso_final_leakage_column_audit.csv"

MIN_SELECTED_TRADES = 100
MIN_TIME_WINDOWS = 6
MAX_PNL_RECONCILIATION_DIFF_POINTS = 1e-6
MAX_FORWARD_RECONCILIATION_DIFF_POINTS = 1e-6
MAX_TOP_TRADE_PNL_CONCENTRATION_PERCENT = 35.0
MAX_TOP_10_TRADE_PNL_CONCENTRATION_PERCENT = 85.0
MAX_TOP_TIME_WINDOW_PNL_CONCENTRATION_PERCENT = 80.0
MAX_TOP_RULE_PNL_CONCENTRATION_PERCENT = 80.0
MAX_RULE_SELECTION_SHARE_PERCENT = 80.0
MAX_SUSPECT_LEAKAGE_COLUMNS = 0
MAX_FUTURE_SELECTION_COLUMN_COUNT = 0
MAX_ALLOWED_DIRECT_PNL_SELECTION_COLUMNS = 0
MIN_POSITIVE_TIME_WINDOW_SHARE_PERCENT = 50.0
MIN_MONTE_CARLO_PASS_SHARE_PERCENT = 70.0
MAX_MONTE_CARLO_DECISION_FLIP_PERCENT = 10.0
REQUIRED_SOURCE_DECISION = "RULE_SELECTION_OBJECTIVE_CMAB_FULL_LITERAL_READY_FOR_MULTI_SYMBOL_ROBUSTNESS_REVIEW"

# These columns are allowed to exist in selected-trade outputs because the
# selected file is a post-trade audit artifact. They must not be used as
# selection inputs. The audit treats selection-control columns separately.
ALLOWED_POST_TRADE_OUTCOME_TOKENS = (
    "pnl", "profit", "loss", "return", "drawdown", "mfe", "mae", "exit", "tp", "sl", "dsl", "future", "label", "outcome"
)

# Selection-control columns are allowed to reflect CMAB decisions; they must not
# contain explicit future/outcome terms.
SELECTION_CONTROL_COLUMNS = (
    "selected_rule", "selection_size_proxy", "exploration_trade", "candidate_rule_count"
)

SUSPECT_SELECTION_TOKENS = (
    "future", "next_", "forward_return", "label", "outcome", "realized", "pnl", "profit", "loss", "mfe", "mae", "exit", "tp", "sl", "dsl"
)

GOVERNANCE_LOCKS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "no_real_money_execution": True,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading_enabled": False,
    "api_key_required": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "network_used": False,
}
