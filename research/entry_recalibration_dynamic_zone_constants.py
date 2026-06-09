"""Constants for CleanFull v0.45.6.9-r3 Entry Recalibration Review for Dynamic Zone Exit."""

VERSION = "CleanFull v0.45.6.9-r3"
IMPLEMENTATION_SCOPE = "ENTRY_RECALIBRATION_REVIEW_FOR_DYNAMIC_ZONE_EXIT_REAL_DATA_VIRTUAL_TRADER_ONLY"

PROFESSIONAL_EXIT_REQUIRED_FILES = {
    "trades": "professional_exit_rr_virtual_trader_decisions.csv",
    "review": "professional_exit_rr_review_decisions.csv",
    "scale_out": "professional_dynamic_zone_scale_out_ledger.csv",
    "zones": "professional_dynamic_zone_levels.csv",
    "cell_attribution": "professional_exit_rr_cell_attribution.csv",
    "report": "professional_exit_rr_report.json",
}

DYNAMIC_REQUIRED_FILES = {
    "decisions": "professional_dynamic_threshold_decisions.csv",
    "thresholds": "professional_dynamic_thresholds.csv",
    "weights": "professional_dynamic_threshold_optimized_weights.csv",
    "report": "professional_dynamic_threshold_report.json",
}

TRADE_KEY_COLUMNS = ["symbol", "timeframe", "entry_timestamp"]
CELL_COLUMNS = ["symbol", "timeframe", "engine_market_state", "selected_strategy"]
PNL_POINTS_COLUMN = "exit_rr_realized_pnl_points"
PNL_R_COLUMN = "exit_rr_realized_pnl_r"

MIN_TRADE_COUNT_FOR_CELL_DECISION = 25
MIN_RECALIbration_TRADE_COUNT = 100
MIN_RECALIBRATION_TRADE_COUNT = 100
MAX_DISABLE_CELL_SHARE = 0.35
MAX_DROPPED_TRADE_SHARE = 0.45
PNL_RECONCILIATION_TOLERANCE_POINTS = 1e-6
MAX_ABS_TRADE_R_FOR_INTEGRITY = 25.0

PROBABILITY_BANDS = [
    (0.00, 0.50, "P000_050"),
    (0.50, 0.55, "P050_055"),
    (0.55, 0.60, "P055_060"),
    (0.60, 0.65, "P060_065"),
    (0.65, 0.70, "P065_070"),
    (0.70, 0.75, "P070_075"),
    (0.75, 1.01, "P075_100"),
]

XGB_THRESHOLD_SWEEP = [0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80]
DYNAMIC_THRESHOLD_MARGIN_SWEEP = [0.00, 0.02, 0.05, 0.08, 0.10]

OUTPUT_FILES = {
    "normalized_trades": "entry_recalibration_normalized_trades.csv",
    "cell_attribution": "entry_recalibration_cell_attribution.csv",
    "symbol_attribution": "entry_recalibration_symbol_attribution.csv",
    "timeframe_attribution": "entry_recalibration_timeframe_attribution.csv",
    "market_state_attribution": "entry_recalibration_market_state_attribution.csv",
    "strategy_attribution": "entry_recalibration_strategy_attribution.csv",
    "exit_reason_attribution": "entry_recalibration_exit_reason_attribution.csv",
    "probability_band_attribution": "entry_recalibration_probability_band_attribution.csv",
    "threshold_sweep": "entry_recalibration_threshold_sweep.csv",
    "candidate_cells": "entry_recalibration_disable_or_recalibrate_candidates.csv",
    "selected_decisions": "entry_recalibration_selected_virtual_decisions.csv",
    "report": "entry_recalibration_dynamic_zone_report.json",
}
