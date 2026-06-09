"""CleanFull v0.45.6.11-r9-r11 constants.
RSO Official Review Checkpoint + Artifact Freeze.
Real Data Only / Virtual Trader Only / No Real Money Execution.
"""

VERSION = "0.45.6.11-r9-r11"
STEP_NAME = "RSO Official Review Checkpoint + Artifact Freeze"

REQUIRED_RSO_DECISION = "RULE_SELECTION_OBJECTIVE_CMAB_FULL_LITERAL_READY_FOR_MULTI_SYMBOL_ROBUSTNESS_REVIEW"
REQUIRED_FINAL_AUDIT_DECISION = "RSO_FINAL_INTEGRITY_LEAKAGE_TIME_AUDIT_READY_FOR_REVIEW"

RSO_REPORT_FILENAME = "rule_selection_objective_cmab_report.json"
RSO_SELECTED_TRADES_FILENAME = "rule_selection_objective_selected_trades.csv"
RSO_FORWARD_WINDOWS_FILENAME = "rule_selection_objective_forward_windows.csv"
RSO_MONTE_CARLO_FILENAME = "rule_selection_objective_monte_carlo.csv"
RSO_RULE_FITNESS_HISTORY_FILENAME = "rule_selection_objective_rule_fitness_history.csv"
RSO_SYMBOL_ADJUSTED_SELECTED_TRADES_FILENAME = "rule_selection_objective_symbol_adjusted_selected_trades.csv"
RSO_MULTI_SYMBOL_REPORT_FILENAME = "rule_selection_objective_multi_symbol_robustness_report.json"
RSO_SYMBOL_CONCENTRATION_REPORT_FILENAME = "rule_selection_objective_symbol_concentration_report.csv"

FINAL_AUDIT_REPORT_FILENAME = "rso_final_integrity_leakage_time_concentration_report.json"
FINAL_TIME_CONCENTRATION_FILENAME = "rso_final_time_concentration_windows.csv"
FINAL_TOP_TRADE_FILENAME = "rso_final_top_trade_contribution.csv"
FINAL_RULE_CONTRIBUTION_FILENAME = "rso_final_rule_contribution.csv"
FINAL_LEAKAGE_AUDIT_FILENAME = "rso_final_leakage_column_audit.csv"

CHECKPOINT_REPORT_FILENAME = "rso_official_review_checkpoint_report.json"
ARTIFACT_MANIFEST_FILENAME = "rso_official_review_artifact_manifest.csv"
GOVERNANCE_FREEZE_REPORT_FILENAME = "rso_official_review_governance_freeze_report.json"
REPLAY_INSTRUCTIONS_FILENAME = "RSO_OFFICIAL_REVIEW_REPLAY_INSTRUCTIONS.txt"
OFFICIAL_STATUS_MARKER_FILENAME = "RSO_OFFICIAL_REVIEW_CHECKPOINT_READY.marker"

REQUIRED_RSO_FILES = (
    RSO_REPORT_FILENAME,
    RSO_SELECTED_TRADES_FILENAME,
    RSO_FORWARD_WINDOWS_FILENAME,
    RSO_MONTE_CARLO_FILENAME,
    RSO_RULE_FITNESS_HISTORY_FILENAME,
    RSO_SYMBOL_ADJUSTED_SELECTED_TRADES_FILENAME,
)

OPTIONAL_RSO_FILES = (
    RSO_MULTI_SYMBOL_REPORT_FILENAME,
    RSO_SYMBOL_CONCENTRATION_REPORT_FILENAME,
)

REQUIRED_FINAL_AUDIT_FILES = (
    FINAL_AUDIT_REPORT_FILENAME,
    FINAL_TIME_CONCENTRATION_FILENAME,
    FINAL_TOP_TRADE_FILENAME,
    FINAL_RULE_CONTRIBUTION_FILENAME,
    FINAL_LEAKAGE_AUDIT_FILENAME,
)

GOVERNANCE_LOCKS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "no_real_money_execution": True,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading_enabled": False,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "order_endpoint_used": False,
    "network_used": False,
    "live_trading_activation_allowed": False,
    "paper_trading_activation_allowed": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

REQUIRED_PASS_FIELDS = (
    "pnl_reconciliation_passed",
    "forward_window_reconciliation_passed",
    "time_concentration_passed",
    "top_trade_concentration_passed",
    "rule_contribution_concentration_passed",
    "leakage_column_audit_passed",
    "cmab_online_order_integrity_passed",
    "monte_carlo_integrity_passed",
    "symbol_adjusted_diagnostic_only_passed",
)
