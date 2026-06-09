"""Constants for CleanFull v0.45.6.8-r3 Dynamic Zone Exit PnL Integrity + Failure Attribution."""

VERSION = "CleanFull v0.45.6.8-r3"
IMPLEMENTATION_SCOPE = "DYNAMIC_ZONE_EXIT_PNL_INTEGRITY_FAILURE_ATTRIBUTION_REAL_DATA_VIRTUAL_TRADER_ONLY"

SOURCE_FILES = {
    "report": "professional_exit_rr_report.json",
    "virtual_trader": "professional_exit_rr_virtual_trader_decisions.csv",
    "review_decisions": "professional_exit_rr_review_decisions.csv",
    "scale_out_ledger": "professional_dynamic_zone_scale_out_ledger.csv",
    "dynamic_zones": "professional_dynamic_zone_levels.csv",
    "cell_attribution": "professional_exit_rr_cell_attribution.csv",
    "ohlc_manifest": "professional_exit_rr_ohlc_coverage_manifest.csv",
}

OPTIONAL_DYNAMIC_THRESHOLD_FILES = {
    "thresholds": "professional_dynamic_thresholds.csv",
    "decisions": "professional_dynamic_threshold_decisions.csv",
}

OFFICIAL_PNL_COLUMN = "exit_rr_realized_pnl_points"
OFFICIAL_R_COLUMN = "exit_rr_realized_pnl_r"
TRADE_KEYS = ["symbol", "timeframe", "entry_timestamp"]
CELL_KEYS = ["engine_market_state", "selected_strategy", "symbol", "timeframe"]

PNL_RECONCILIATION_TOLERANCE_POINTS = 1e-6
MAX_REASONABLE_ABS_TRADE_R = 25.0
MAX_R_SIGN_MISMATCH_COUNT = 0
MIN_EXPECTED_OHLC_COVERAGE_PERCENT = 95.0

LOSS_SEVERITY_R_BINS = [-999999.0, -3.0, -2.0, -1.0, -0.25, 0.0, 0.25, 1.0, 2.0, 3.0, 999999.0]
LOSS_SEVERITY_R_LABELS = [
    "LOSS_LT_MINUS_3R",
    "LOSS_MINUS_3R_TO_MINUS_2R",
    "LOSS_MINUS_2R_TO_MINUS_1R",
    "LOSS_MINUS_1R_TO_MINUS_0P25R",
    "LOSS_MINUS_0P25R_TO_0R",
    "GAIN_0R_TO_0P25R",
    "GAIN_0P25R_TO_1R",
    "GAIN_1R_TO_2R",
    "GAIN_2R_TO_3R",
    "GAIN_GT_3R",
]

PROBABILITY_BINS = [0.0, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 1.0]
PROBABILITY_LABELS = [
    "P_LT_0P55",
    "P_0P55_0P60",
    "P_0P60_0P65",
    "P_0P65_0P70",
    "P_0P70_0P75",
    "P_0P75_0P80",
    "P_0P80_0P85",
    "P_GE_0P85",
]

OUTPUT_FILES = {
    "trade_integrity": "dynamic_zone_trade_level_pnl_integrity.csv",
    "symbol_attribution": "dynamic_zone_failure_symbol_attribution.csv",
    "timeframe_attribution": "dynamic_zone_failure_timeframe_attribution.csv",
    "market_state_attribution": "dynamic_zone_failure_market_state_attribution.csv",
    "strategy_attribution": "dynamic_zone_failure_strategy_attribution.csv",
    "cell_attribution": "dynamic_zone_failure_cell_attribution.csv",
    "exit_reason_attribution": "dynamic_zone_failure_exit_reason_attribution.csv",
    "tp_progress_attribution": "dynamic_zone_tp_progress_attribution.csv",
    "probability_band_attribution": "dynamic_zone_probability_band_attribution.csv",
    "failure_candidates": "dynamic_zone_failure_recalibration_candidates.csv",
    "source_file_manifest": "dynamic_zone_failure_source_file_manifest.csv",
    "report": "dynamic_zone_exit_failure_attribution_report.json",
}
