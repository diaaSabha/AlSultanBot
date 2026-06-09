"""Constants for CleanFull v0.45.6.11-r3 Robust Entry Rule Redesign.

Real Data Only / Virtual Trader Only / No Real Money Execution.
"""

VERSION = "CleanFull v0.45.6.11-r3"
IMPLEMENTATION_SCOPE = "ROBUST_ENTRY_RULE_REDESIGN_DYNAMIC_ZONE_EXIT_REAL_DATA_VIRTUAL_TRADER_ONLY"

REQUIRED_PROFESSIONAL_FILES = {
    "trades": "professional_exit_rr_virtual_trader_decisions.csv",
    "report": "professional_exit_rr_report.json",
}
REQUIRED_DYNAMIC_FILES = {
    "decisions": "professional_dynamic_threshold_decisions.csv",
    "thresholds": "professional_dynamic_thresholds.csv",
}

OUTPUT_FILES = {
    "variant_summary": "robust_entry_rule_variant_summary.csv",
    "redesigned_decisions": "robust_entry_rule_redesigned_decisions.csv",
    "rule_audit": "robust_entry_rule_audit.csv",
    "attribution": "robust_entry_rule_attribution.csv",
    "threshold_bands": "robust_entry_threshold_band_attribution.csv",
    "forward_plan": "robust_entry_forward_revalidation_plan.csv",
    "report": "robust_entry_rule_redesign_report.json",
}

CELL_KEYS = ["symbol", "timeframe", "engine_market_state", "selected_strategy"]

PNL_COLUMN = "exit_rr_realized_pnl_points"
PNL_R_COLUMN = "exit_rr_realized_pnl_r"

# General, non-symbol-specific guards. These are not PnL-only cell disables.
MIN_DYNAMIC_MARGIN_OPTIONS = [0.00, 0.02, 0.04, 0.06]
MIN_XGB_PROBABILITY_OPTIONS = [0.55, 0.60, 0.65, 0.70]
MAX_INITIAL_RISK_ATR_OPTIONS = [1.50, 2.00, 2.50, 3.00]
MAX_STRUCTURAL_RR_OPTIONS = [1.50, 2.00, 2.50, 3.00]

# Quiet-range mean reversion requires tighter geometry than trend/breakout states.
QUIET_RANGE_STATES = {"QUIET_RANGE"}
MEAN_REVERSION_STRATEGIES = {"MEAN_REVERSION", "RANGE_MEAN_REVERSION"}
CHOPPY_STATES = {"CHOPPY_RANDOM_WALK", "CHAOS_OR_UNCLEAR"}

MIN_TRADE_COUNT = 300
MIN_TRADE_RETENTION_SHARE = 35.0
MIN_IMPROVEMENT_POINTS = 0.0

FORWARD_REVALIDATION_REQUIRED = True
NO_REAL_MONEY_EXECUTION = True
