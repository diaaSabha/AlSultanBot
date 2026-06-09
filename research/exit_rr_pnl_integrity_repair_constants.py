"""Constants for CleanFull v0.45.6.8-r2 Exit/RR PnL Integrity Repair.

This module is intentionally review-only. It does not connect to exchanges, it does
not create execution requests, and it only reads local project artifacts.
"""

VERSION = "CleanFull v0.45.6.8-r2"
IMPLEMENTATION_SCOPE = "EXIT_RR_TRADE_LEVEL_PNL_MAPPING_FIX_NO_FALLBACK_REVALIDATION_REAL_DATA_VIRTUAL_TRADER_ONLY"

READY_DECISION = "EXIT_RR_PNL_INTEGRITY_REPAIR_READY_FOR_FORWARD_WALK_REVALIDATION"
HELD_DECISION = "EXIT_RR_PNL_INTEGRITY_REPAIR_HELD_FOR_SOURCE_PNL_RECONSTRUCTION"
COMPLETED_STATUS = "EXIT_RR_PNL_INTEGRITY_REPAIR_COMPLETED"

SOURCE_DECISION_READY = "PROFESSIONAL_EXIT_RR_REVIEW_READY_FOR_EXIT_OPTIMIZATION"

PNL_COLUMN_CANDIDATES = [
    "exit_rr_realized_pnl_points",
    "virtual_realized_pnl_points",
    "exit_realized_pnl_points",
    "realized_pnl_points",
    "trade_pnl_points",
    "pnl_points",
    "virtual_pnl_points",
]

TRADE_ID_COLUMN_CANDIDATES = [
    "trade_id",
    "virtual_trade_id",
    "position_id",
    "entry_id",
    "signal_id",
]

ACTION_COLUMN_CANDIDATES = [
    "exit_review_action",
    "exit_action",
    "optimized_exit_action",
    "forward_exit_action",
    "action",
    "decision",
]

PROBABILITY_COLUMN_CANDIDATES = [
    "xgb_probability",
    "classifier_probability",
    "prediction_probability",
    "ai_probability",
]

STATE_COLUMN_CANDIDATES = [
    "engine_market_state",
    "market_state",
    "predicted_market_state",
]

SORT_COLUMN_CANDIDATES = [
    "review_index",
    "bar_index",
    "candle_index",
    "exit_timestamp",
    "entry_timestamp",
    "timestamp",
    "close_time",
    "open_time",
]

FORBIDDEN_FALLBACK_BLOCKER = "NO_PER_TRADE_PNL_AVAILABLE_NO_FALLBACK_ALLOWED"
PNL_RECONCILIATION_BLOCKER = "TRADE_LEVEL_PNL_RECONCILIATION_FAILED"
HARD_EXIT_SHARE_BLOCKER = "HARD_EXIT_SHARE_TOO_HIGH_FOR_INTEGRITY_APPROVAL"

MAX_HARD_EXIT_SHARE_PERCENT = 70.0
MIN_TRADE_LEVEL_RECORD_COUNT = 25
PNL_RECONCILIATION_TOLERANCE_POINTS = 1e-6

OUTPUT_REPORT = "exit_rr_pnl_integrity_repair_report.json"
OUTPUT_TRADE_LEVEL = "trade_level_pnl_reconstruction.csv"
OUTPUT_VARIANTS = "exit_variant_integrity_results.csv"
OUTPUT_SELECTED_DECISIONS = "selected_exit_variant_integrity_decisions.csv"
