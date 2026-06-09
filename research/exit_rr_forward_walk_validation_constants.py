"""CleanFull v0.45.6.9 constants.
Forward Walk Validation for Optimized Exit/R:R.
Real Data Only / Virtual Trader Only / No Real Money Execution.
"""

VERSION = "CleanFull v0.45.6.9"
IMPLEMENTATION_SCOPE = "FORWARD_WALK_VALIDATION_OPTIMIZED_EXIT_RR_REAL_DATA_VIRTUAL_TRADER_ONLY"

STATUS_COMPLETED = "EXIT_RR_FORWARD_WALK_VALIDATION_COMPLETED"
READY_DECISION = "EXIT_RR_FORWARD_WALK_VALIDATION_READY_FOR_PAPER_RUNTIME_READINESS_REVIEW"
HELD_DECISION = "EXIT_RR_FORWARD_WALK_VALIDATION_HELD_FOR_EXIT_OPTIMIZATION_RECALIBRATION"
SOURCE_READY_DECISION = "EXIT_RR_OPTIMIZATION_INTEGRITY_AUDIT_READY_FOR_FORWARD_WALK_VALIDATION"

MIN_TOTAL_TRADES = 100
MIN_FORWARD_WINDOWS = 4
MIN_TRADES_PER_TEST_WINDOW = 20
MIN_POSITIVE_WINDOW_SHARE_PERCENT = 55.0
MIN_OUT_OF_SAMPLE_NET_PNL_POINTS = 0.0
MIN_TEST_NET_PNL_POINTS = 0.0
MAX_WINDOW_DRAWDOWN_TO_PNL_RATIO = 0.85
MAX_HARD_EXIT_SHARE_PERCENT = 75.0
MAX_SINGLE_SYMBOL_PNL_SHARE_PERCENT = 85.0
MAX_SINGLE_TIMEFRAME_PNL_SHARE_PERCENT = 85.0

# Chronological splits. These are validation guardrails, not trading thresholds.
TRAIN_WINDOW_SHARE = 0.50
VALIDATION_WINDOW_SHARE = 0.25
TEST_WINDOW_SHARE = 0.25
DEFAULT_WALK_WINDOW_COUNT = 8

REQUIRED_OUTPUT_FILES = {
    "window_report": "exit_rr_forward_walk_windows.csv",
    "cell_stability": "exit_rr_forward_walk_cell_stability.csv",
    "trade_decisions": "exit_rr_forward_walk_trade_decisions.csv",
    "comparison_summary": "exit_rr_forward_walk_comparison_summary.csv",
    "report": "exit_rr_forward_walk_validation_report.json",
}

FORBIDDEN_RUNTIME_FLAGS = {
    "real_money_execution_enabled": False,
    "real_order_request_created": False,
    "live_trading_enabled": False,
    "api_key_required": False,
}
