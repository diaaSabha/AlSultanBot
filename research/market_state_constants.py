from __future__ import annotations

MARKET_STATE_CLASSES = [
    "QUIET_BULL",
    "VOLATILE_BULL",
    "QUIET_BEAR",
    "VOLATILE_BEAR",
    "QUIET_RANGE",
    "CHOPPY_RANDOM_WALK",
]

STATE_TO_ID = {name: i for i, name in enumerate(MARKET_STATE_CLASSES)}
ID_TO_STATE = {i: name for name, i in STATE_TO_ID.items()}

REQUIRED_DEPENDENCIES = {
    "xgboost": "xgboost.XGBClassifier",
    "hmmlearn": "hmmlearn.hmm.GaussianHMM",
    "arch": "arch.arch_model",
}

FEATURE_COLUMNS = [
    "return_1",
    "log_return_1",
    "rolling_return_mean",
    "rolling_volatility",
    "atr_percent",
    "garch_volatility_forecast",
    "hurst_exponent",
    "skewness",
    "kurtosis",
    "trend_slope",
    "range_compression",
    "volatility_expansion",
    "hmm_prob_0",
    "hmm_prob_1",
    "hmm_prob_2",
    "hmm_prob_3",
]

PERMISSION_MATRIX = {
    "QUIET_BULL": {
        "allowed_strategies": ["TREND_FOLLOWING", "RELATIVE_STRENGTH_ROTATION"],
        "blocked_strategies": ["MEAN_REVERSION_SHORT", "PANIC_SCALP"],
        "kill_switch": False,
    },
    "VOLATILE_BULL": {
        "allowed_strategies": ["BREAKOUT", "MOMENTUM_CONTINUATION"],
        "blocked_strategies": ["QUIET_RANGE_MEAN_REVERSION"],
        "kill_switch": False,
    },
    "QUIET_BEAR": {
        "allowed_strategies": ["SHORT_TREND_FOLLOWING", "WEAK_BOUNCE_FADE"],
        "blocked_strategies": ["LONG_TREND_FOLLOWING", "BREAKOUT_LONG"],
        "kill_switch": False,
    },
    "VOLATILE_BEAR": {
        "allowed_strategies": ["PANIC_BREAKDOWN", "DEFENSIVE_SHORT_SCALP"],
        "blocked_strategies": ["LONG_BREAKOUT", "QUIET_RANGE_MEAN_REVERSION"],
        "kill_switch": False,
    },
    "QUIET_RANGE": {
        "allowed_strategies": ["MEAN_REVERSION"],
        "blocked_strategies": ["TREND_FOLLOWING", "BREAKOUT"],
        "kill_switch": False,
    },
    "CHOPPY_RANDOM_WALK": {
        "allowed_strategies": [],
        "blocked_strategies": ["ALL"],
        "kill_switch": True,
    },
}
