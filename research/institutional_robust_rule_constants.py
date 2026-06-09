"""CleanFull v0.45.6.11-r6-r1 constants.
Institutional Robust Rule Framework: zero-based parameters, composite z-score,
regime-conditioned thresholds, walk-forward optimization, Monte Carlo noise robustness.
"""
VERSION = "CleanFull v0.45.6.11-r6-r1"
IMPLEMENTATION_SCOPE = "INSTITUTIONAL_ROBUST_RULE_FRAMEWORK_ZERO_BASED_REGIME_COMPOSITE_WALK_FORWARD_MONTE_CARLO_REAL_DATA_VIRTUAL_TRADER_ONLY"
REAL_DATA_ONLY = True
VIRTUAL_TRADER_ONLY = True
REAL_MONEY_EXECUTION_ENABLED = False
REAL_ORDER_REQUEST_CREATED = False
LIVE_TRADING_ENABLED = False
NETWORK_USED = False
API_KEY_REQUIRED = False
PRIVATE_ENDPOINT_USED = False
ORDER_ENDPOINT_USED = False

# Zero-based assessment: thresholds are not used as fixed trading rules. They are percentile labels.
ROLLING_WINDOW = 240
MIN_ROLLING_OBSERVATIONS = 40
PERCENTILE_CANDIDATES = [70, 75, 80, 85, 90, 95]
CHOPPY_KILL_REGIMES = {"CHOPPY_RANDOM_WALK", "CHOPPY", "LOW_EDGE_NO_TRADE"}
MEAN_REVERTING_REGIMES = {"QUIET_RANGE", "MEAN_REVERTING", "RANGE_MEAN_REVERSION"}
VOLATILE_REGIMES = {"VOLATILE_BULL", "VOLATILE_BEAR", "BREAKOUT_EXPANSION"}
QUIET_TREND_REGIMES = {"QUIET_BULL", "QUIET_BEAR", "TRENDING_UP_ROTATION"}

# Composite index weights. These are model-design weights, not entry thresholds; report flags them for review.
W_MOMENTUM_Z = 0.25
W_VOLATILITY_Z = 0.18
W_VOLUME_Z = 0.14
W_MFE_EFFICIENCY_Z = 0.28
W_RANGE_POSITION_Z = 0.07
W_STRUCTURAL_RR_Z = 0.08
COMPOSITE_WEIGHTS = {
    "momentum_z": W_MOMENTUM_Z,
    "volatility_z": W_VOLATILITY_Z,
    "volume_z": W_VOLUME_Z,
    "mfe_efficiency_z": W_MFE_EFFICIENCY_Z,
    "range_position_z": W_RANGE_POSITION_Z,
    "structural_rr_z": W_STRUCTURAL_RR_Z,
}

# Walk-forward institutional review. Defaults use windows over ordered entries.
WALK_FORWARD_WINDOW_COUNT = 6
MAX_OOS_DEGRADATION_PERCENT = 40.0
MIN_OOS_POSITIVE_WINDOW_SHARE_PERCENT = 50.0
MIN_TEST_TRADE_COUNT = 25
MIN_TRAIN_TRADE_COUNT = 50

# Monte Carlo noise injection on normalized composite features and PnL.
MONTE_CARLO_RUNS = 64
NOISE_STD_FRACTION = 0.035
MAX_MONTE_CARLO_PNL_DEGRADATION_PERCENT = 40.0
MAX_MONTE_CARLO_DECISION_FLIP_PERCENT = 35.0
RANDOM_SEED = 4567

# Degrees of freedom governance.
MAX_ALLOWED_DEGREES_OF_FREEDOM = 4
DEGREES_OF_FREEDOM_PENALTY_PER_EXTRA = 0.10

REPORT_FILENAME = "institutional_robust_rule_framework_report.json"
ZERO_BASED_ASSESSMENT_FILENAME = "zero_based_parameter_assessment.csv"
COMPOSITE_INDEX_FILENAME = "institutional_composite_zscore_entries.csv"
REGIME_THRESHOLDS_FILENAME = "regime_conditioned_rolling_thresholds.csv"
WALK_FORWARD_FILENAME = "walk_forward_robustness_validation.csv"
MONTE_CARLO_FILENAME = "monte_carlo_noise_robustness.csv"
RULE_DECISIONS_FILENAME = "institutional_robust_rule_decisions.csv"
REJECTION_REASONS_FILENAME = "institutional_rule_rejection_reasons.csv"
