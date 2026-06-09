from __future__ import annotations

import numpy as np
import pandas as pd

from research.market_state_constants import MARKET_STATE_CLASSES


def label_market_states(features: pd.DataFrame) -> pd.DataFrame:
    df = features.copy()
    vol = df["garch_volatility_forecast"].replace([np.inf, -np.inf], np.nan).fillna(df["rolling_volatility"])
    vol_threshold = float(vol.quantile(0.65)) if len(vol) else 0.0
    low_vol_threshold = float(vol.quantile(0.35)) if len(vol) else 0.0
    slope = df["trend_slope"].astype(float)
    slope_abs_threshold = max(float(slope.abs().quantile(0.55)), 1e-8)
    hurst = df["hurst_exponent"].astype(float)
    labels = []
    reasons = []
    for i, row in df.iterrows():
        row_vol = float(vol.loc[i])
        row_slope = float(row["trend_slope"])
        row_hurst = float(row["hurst_exponent"])
        row_compression = float(row["range_compression"])
        row_expansion = float(row["volatility_expansion"])
        is_high_vol = row_vol >= vol_threshold or row_expansion >= 1.35
        is_low_vol = row_vol <= low_vol_threshold and row_expansion <= 1.15
        is_trending = row_hurst > 0.55 and abs(row_slope) >= slope_abs_threshold
        is_mean_reverting = row_hurst < 0.45 and row_compression >= 0.35
        is_random = 0.47 <= row_hurst <= 0.53 and abs(row_slope) < slope_abs_threshold and row_expansion >= 1.0
        if is_random:
            labels.append("CHOPPY_RANDOM_WALK")
            reasons.append("hurst_near_random_and_no_direction")
        elif is_trending and row_slope > 0 and is_high_vol:
            labels.append("VOLATILE_BULL")
            reasons.append("positive_trend_high_volatility")
        elif is_trending and row_slope > 0:
            labels.append("QUIET_BULL")
            reasons.append("positive_trend_low_or_normal_volatility")
        elif is_trending and row_slope < 0 and is_high_vol:
            labels.append("VOLATILE_BEAR")
            reasons.append("negative_trend_high_volatility")
        elif is_trending and row_slope < 0:
            labels.append("QUIET_BEAR")
            reasons.append("negative_trend_low_or_normal_volatility")
        elif is_mean_reverting and is_low_vol:
            labels.append("QUIET_RANGE")
            reasons.append("mean_reverting_low_volatility_range")
        elif is_high_vol:
            labels.append("CHOPPY_RANDOM_WALK")
            reasons.append("high_volatility_without_stable_direction")
        else:
            labels.append("QUIET_RANGE")
            reasons.append("default_low_edge_range_without_clear_trend")
    out = df.copy()
    out["target_market_state"] = labels
    out["target_label_reason"] = reasons
    out["target_state_valid"] = out["target_market_state"].isin(MARKET_STATE_CLASSES)
    return out
