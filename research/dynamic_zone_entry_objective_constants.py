"""Constants for CleanFull v0.45.6.11-r4 Dynamic Zone Entry Objective Relabeling + MFE/MAE Forensics."""

VERSION = "CleanFull v0.45.6.11-r4"
IMPLEMENTATION_SCOPE = "DYNAMIC_ZONE_ENTRY_OBJECTIVE_RELABELING_MFE_MAE_FORENSICS_REAL_DATA_VIRTUAL_TRADER_ONLY"

CANONICAL_PREPARED_OHLC_DIR = "memory/expanded_replay_coverage_validation/prepared_real_data_sample"

PROFESSIONAL_EXIT_REQUIRED_FILES = {
    "trades": "professional_exit_rr_virtual_trader_decisions.csv",
    "report": "professional_exit_rr_report.json",
    "zones": "professional_dynamic_zone_levels.csv",
    "ledger": "professional_dynamic_zone_scale_out_ledger.csv",
}

DYNAMIC_REQUIRED_FILES = {
    "thresholds": "professional_dynamic_thresholds.csv",
    "decisions": "professional_dynamic_threshold_decisions.csv",
    "report": "professional_dynamic_threshold_report.json",
}

OUTPUT_FILES = {
    "objective_dataset": "dynamic_zone_entry_objective_dataset.csv",
    "mfe_mae_by_trade": "dynamic_zone_mfe_mae_by_trade.csv",
    "setup_geometry_attribution": "dynamic_zone_setup_geometry_attribution.csv",
    "market_state_substate_diagnostics": "dynamic_zone_market_state_substate_diagnostics.csv",
    "feature_signal_correlation": "dynamic_zone_feature_signal_correlation.csv",
    "target_recommendations": "dynamic_zone_target_recommendations.csv",
    "objective_label_quality": "dynamic_zone_objective_label_quality.csv",
    "no_trade_reason_attribution": "dynamic_zone_no_trade_reason_attribution.csv",
    "ohlc_coverage_manifest": "dynamic_zone_entry_objective_ohlc_manifest.csv",
    "report": "dynamic_zone_entry_objective_relabeling_report.json",
}

TIMESTAMP_COLUMNS = ["timestamp", "open_time", "open_time_utc"]
OHLC_REQUIRED_COLUMNS = ["open", "high", "low", "close"]
TRADE_REQUIRED_COLUMNS = [
    "symbol",
    "timeframe",
    "entry_timestamp",
    "engine_market_state",
    "selected_strategy",
    "position_side",
    "entry_price",
    "stop_loss_price",
    "tp1_free_ride_target",
    "tp2_structural_liquidity_target",
    "initial_risk_points",
    "exit_rr_realized_pnl_points",
    "exit_rr_realized_pnl_r",
]

ATR_PERIOD = 14
MIN_ATR_FLOOR = 1e-4
RISK_FLOOR_ATR_MULTIPLIER = 0.05
MAX_ABS_REASONABLE_TRADE_R = 25.0
PNL_RECONCILIATION_TOLERANCE_POINTS = 1e-6
MIN_OHLC_ENTRY_COVERAGE_PERCENT = 95.0

# Forensics does not optimize. It asks whether the entry had enough forward excursion after entry.
FORENSIC_LOOKAHEAD_BARS_BY_TIMEFRAME = {
    "5m": 48,
    "15m": 32,
    "30m": 24,
    "1h": 24,
    "4h": 12,
}
DEFAULT_FORENSIC_LOOKAHEAD_BARS = 32

RANGE_LOOKBACK_BARS_BY_TIMEFRAME = {
    "5m": 288,
    "15m": 96,
    "30m": 48,
    "1h": 24,
    "4h": 6,
}
DEFAULT_RANGE_LOOKBACK_BARS = 96
SWING_LOOKBACK_BARS = 10

TP1_R_THRESHOLD = 1.0
TP2_MIN_R_THRESHOLD = 1.15
EDGE_ZONE_FRACTION = 0.25
MIDDLE_ZONE_LOW = 0.35
MIDDLE_ZONE_HIGH = 0.65
REJECTION_WICK_MIN_RATIO = 0.38
VOLUME_SPIKE_RATIO = 1.75
BREAKOUT_NEAR_EDGE_FRACTION = 0.12
STRUCTURAL_RR_MINIMUM = 1.10

FEATURE_COLUMNS_FOR_DIAGNOSTICS = [
    "xgb_probability",
    "final_dynamic_threshold",
    "dynamic_margin",
    "source_opportunity_pnl_points",
    "edge_disable_pnl_points",
    "price_z_score",
    "current_volatility",
    "drawdown_penalty",
    "range_position_score",
    "structural_rr",
    "mfe_r",
    "mae_r",
]

REQUIRED_TOKENS = [
    IMPLEMENTATION_SCOPE,
    "LABEL_TP1_BEFORE_DSL",
    "LABEL_DSL_BEFORE_TP1",
    "LABEL_MFE_REACHED_1R",
    "LABEL_STRUCTURAL_TARGET_REACHABLE",
    "QUIET_RANGE_EDGE_REJECTION",
    "QUIET_RANGE_MIDDLE_NO_TRADE",
    "QUIET_RANGE_BREAKOUT_RISK",
    "P(TP1 before DSL)",
    "MFE_R",
    "MAE_R",
]

