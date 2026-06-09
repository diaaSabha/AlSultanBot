"""Constants for CleanFull v0.45.6.10-r3 Forward Revalidation for Entry Recalibrated Dynamic Zone Exit."""

VERSION = "CleanFull v0.45.6.10-r3"
IMPLEMENTATION_SCOPE = "FORWARD_REVALIDATION_FOR_ENTRY_RECALIBRATED_DYNAMIC_ZONE_EXIT_REAL_DATA_VIRTUAL_TRADER_ONLY"

ENTRY_RECALIBRATION_REQUIRED_FILES = {
    "normalized_trades": "entry_recalibration_normalized_trades.csv",
    "selected_decisions": "entry_recalibration_selected_virtual_decisions.csv",
    "threshold_sweep": "entry_recalibration_threshold_sweep.csv",
    "candidate_cells": "entry_recalibration_disable_or_recalibrate_candidates.csv",
    "report": "entry_recalibration_dynamic_zone_report.json",
}

CELL_COLUMNS = ["symbol", "timeframe", "engine_market_state", "selected_strategy"]
TRADE_TIME_COLUMN = "entry_timestamp"
PNL_POINTS_COLUMN = "exit_rr_realized_pnl_points"
PNL_R_COLUMN = "exit_rr_realized_pnl_r"
SELECTED_FLAG_COLUMN = "entry_recalibration_selected"
SELECTED_VARIANT_COLUMN = "entry_recalibration_variant_id"

FORWARD_WINDOW_COUNT = 8
MIN_TRAIN_WINDOWS = 2
MIN_TRAIN_TRADES_FOR_CELL = 25
MIN_FORWARD_TRADE_COUNT = 250
MIN_OOS_POSITIVE_WINDOW_SHARE_PERCENT = 60.0
MIN_FORWARD_PNL_IMPROVEMENT_POINTS = 0.0
MAX_DROPPED_TRADE_SHARE_PERCENT = 45.0
PNL_RECONCILIATION_TOLERANCE_POINTS = 1e-6
MAX_ABS_TRADE_R_FOR_INTEGRITY = 25.0
MAX_SINGLE_WINDOW_PNL_CONCENTRATION_PERCENT = 70.0

OUTPUT_FILES = {
    "normalized_forward_trades": "entry_recalibration_forward_normalized_trades.csv",
    "forward_window_metrics": "entry_recalibration_forward_window_metrics.csv",
    "forward_disabled_cells": "entry_recalibration_forward_disabled_cells.csv",
    "forward_cell_stability": "entry_recalibration_forward_cell_stability.csv",
    "forward_symbol_attribution": "entry_recalibration_forward_symbol_attribution.csv",
    "forward_timeframe_attribution": "entry_recalibration_forward_timeframe_attribution.csv",
    "forward_market_state_attribution": "entry_recalibration_forward_market_state_attribution.csv",
    "forward_selected_decisions": "entry_recalibration_forward_selected_decisions.csv",
    "report": "entry_recalibration_forward_revalidation_report.json",
}
