"""r48.0 Market Brain constants.

This file intentionally contains only foundation-level constants.  It does not
approve any trading signal, sizing policy, private connectivity, or runtime
activation.  Later r48 layers must add their own reviewed thresholds instead of
hiding magic numbers inside implementation files.
"""
from __future__ import annotations

R48_VERSION = "0.45.7.48-r48.0"
R48_STEP_NAME = "Market Brain Kernel Skeleton + Source-of-Truth"

SUPPORTED_SYMBOL_SUFFIX = "USDT"
SUPPORTED_TIMEFRAMES = ("15m", "1h", "4h")

MARKET_BRAIN_MODULES = (
    "dynamic_regime_classifier",
    "feature_drift_detector",
    "no_trade_intelligence",
    "adaptive_entry_intelligence_mtf",
    "xgboost_probability_gate",
    "online_shadow_learning",
)

R48_FOUNDATION_ONLY_DECISION = "MARKET_BRAIN_KERNEL_SOURCE_OF_TRUTH_READY_FOR_REGIME_CLASSIFIER_REVIEW"
R48_FOUNDATION_BLOCKED_DECISION = "MARKET_BRAIN_KERNEL_SOURCE_OF_TRUTH_REPAIR_REQUIRED_NO_ACTIVATION"

# r48.0 may only define contracts and source-of-truth boundaries.
R48_FORBIDDEN_FOUNDATION_IMPORTS = (
    "xgboost",
    "sklearn",
    "hmmlearn",
    "ccxt",
    "binance",
    "websocket",
    "requests",
    "httpx",
)

REJECTED_LEGACY_ENTRY_FILTER_ID = "R47_STATIC_15M_RANGE_MOMENTUM_HURST_REJECTED"
