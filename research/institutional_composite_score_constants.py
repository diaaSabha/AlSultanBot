"""Constants for CleanFull v0.45.6.11-r7 Institutional Composite Score Engine.

Scope: Real Data Only / Virtual Trader Only / No Real Money Execution.
"""

VERSION = "CleanFull v0.45.6.11-r7"
IMPLEMENTATION_SCOPE = "INSTITUTIONAL_COMPOSITE_SCORE_ENGINE_MOMENTUM_VOLUME_LIQUIDITY_VOLATILITY_INERTIA_DYNAMIC_WEIGHTING_REGIME_CONDITIONED_SIGMOID_REAL_DATA_ONLY"

DEFAULT_LOOKBACK_WINDOW = 50
MIN_LOOKBACK_OBSERVATIONS = 20
EPSILON = 1e-9
SIGMOID_CLIP = 20.0

# Orthogonal dimensions requested by the user.
COMPOSITE_DIMENSIONS = ("momentum", "volume_liquidity", "volatility", "inertia")

# Dynamic Weighting Matrix. Every row sums to 1.0.
# Names include both earlier MSE names and the institutional names used by the user.
DYNAMIC_WEIGHT_MATRIX = {
    "VOLATILE_BREAKOUT": {"momentum": 0.20, "volume_liquidity": 0.50, "volatility": 0.30, "inertia": 0.00},
    "BREAKOUT_EXPANSION": {"momentum": 0.20, "volume_liquidity": 0.50, "volatility": 0.30, "inertia": 0.00},
    "VOLATILE_BULL": {"momentum": 0.30, "volume_liquidity": 0.35, "volatility": 0.25, "inertia": 0.10},
    "VOLATILE_BEAR": {"momentum": 0.30, "volume_liquidity": 0.35, "volatility": 0.25, "inertia": 0.10},
    "QUIET_TREND": {"momentum": 0.45, "volume_liquidity": 0.15, "volatility": 0.15, "inertia": 0.25},
    "QUIET_BULL": {"momentum": 0.45, "volume_liquidity": 0.15, "volatility": 0.15, "inertia": 0.25},
    "QUIET_BEAR": {"momentum": 0.45, "volume_liquidity": 0.15, "volatility": 0.15, "inertia": 0.25},
    "TRENDING_UP_ROTATION": {"momentum": 0.45, "volume_liquidity": 0.15, "volatility": 0.15, "inertia": 0.25},
    "MEAN_REVERTING": {"momentum": 0.55, "volume_liquidity": 0.15, "volatility": 0.15, "inertia": 0.15},
    "QUIET_RANGE": {"momentum": 0.55, "volume_liquidity": 0.15, "volatility": 0.15, "inertia": 0.15},
    "RANGE_MEAN_REVERSION": {"momentum": 0.55, "volume_liquidity": 0.15, "volatility": 0.15, "inertia": 0.15},
    "CHOPPY_RANDOM_WALK": {"momentum": 0.00, "volume_liquidity": 0.00, "volatility": 0.00, "inertia": 0.00},
    "LOW_EDGE_NO_TRADE": {"momentum": 0.00, "volume_liquidity": 0.00, "volatility": 0.00, "inertia": 0.00},
}
DEFAULT_DYNAMIC_WEIGHTS = {"momentum": 0.25, "volume_liquidity": 0.25, "volatility": 0.25, "inertia": 0.25}
KILL_SWITCH_STATES = {"CHOPPY_RANDOM_WALK", "LOW_EDGE_NO_TRADE", "UNCLEAR", "UNKNOWN"}

# Forward/robustness gates aligned with the user's institutional specification.
MAX_WALK_FORWARD_OOS_DEGRADATION_PERCENT = 40.0
MIN_OOS_POSITIVE_WINDOW_SHARE_PERCENT = 60.0
MIN_MONTE_CARLO_PASS_SHARE_PERCENT = 60.0
MAX_MONTE_CARLO_DECISION_FLIP_PERCENT = 10.0
MONTE_CARLO_RUN_COUNT = 64
MONTE_CARLO_NOISE_STD = 0.0125

OUTPUT_REPORT = "institutional_composite_score_report.json"
OUTPUT_SCORES = "institutional_composite_scores.csv"
OUTPUT_WEIGHTS = "institutional_composite_dynamic_weights.csv"
OUTPUT_FEATURES = "institutional_composite_dimension_features.csv"
OUTPUT_WALK_FORWARD = "institutional_composite_walk_forward.csv"
OUTPUT_MONTE_CARLO = "institutional_composite_monte_carlo.csv"
