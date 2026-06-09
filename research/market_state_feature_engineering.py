from __future__ import annotations

import math
from pathlib import Path
from typing import Iterable, List, Optional

import numpy as np
import pandas as pd

from research.market_state_dependencies import require_exact_dependencies


def _detect_column(df: pd.DataFrame, candidates: Iterable[str]) -> str:
    lower_map = {c.lower(): c for c in df.columns}
    for candidate in candidates:
        if candidate.lower() in lower_map:
            return lower_map[candidate.lower()]
    raise ValueError(f"Missing required column. Tried: {list(candidates)}. Available: {list(df.columns)}")


def hurst_exponent(series: pd.Series) -> float:
    values = pd.Series(series).dropna().astype(float).to_numpy()
    if values.size < 32 or np.nanstd(values) == 0:
        return 0.5
    lags = np.arange(2, min(64, values.size // 2))
    if lags.size < 8:
        return 0.5
    tau = []
    for lag in lags:
        diff = values[lag:] - values[:-lag]
        std = np.sqrt(np.nanstd(diff))
        tau.append(std if std > 0 else np.nan)
    tau = np.asarray(tau, dtype=float)
    mask = np.isfinite(tau) & (tau > 0)
    if mask.sum() < 8:
        return 0.5
    slope = np.polyfit(np.log(lags[mask]), np.log(tau[mask]), 1)[0]
    return float(max(0.0, min(1.0, slope * 2.0)))


def rolling_hurst(close: pd.Series, window: int) -> pd.Series:
    return close.rolling(window=window, min_periods=max(32, window // 2)).apply(hurst_exponent, raw=False).fillna(0.5)


def average_true_range_percent(df: pd.DataFrame, high_col: str, low_col: str, close_col: str, window: int) -> pd.Series:
    high = df[high_col].astype(float)
    low = df[low_col].astype(float)
    close = df[close_col].astype(float)
    prev_close = close.shift(1)
    tr = pd.concat([(high - low).abs(), (high - prev_close).abs(), (low - prev_close).abs()], axis=1).max(axis=1)
    atr = tr.rolling(window=window, min_periods=max(5, window // 3)).mean()
    return (atr / close.replace(0, np.nan)).fillna(0.0)


def garch_volatility_forecast(log_returns: pd.Series, window: int, refit_every: int) -> pd.Series:
    require_exact_dependencies()
    from arch import arch_model

    returns = pd.Series(log_returns).replace([np.inf, -np.inf], np.nan).fillna(0.0) * 100.0
    forecasts = np.full(len(returns), np.nan, dtype=float)
    min_obs = max(80, window // 2)
    refit_every = max(1, int(refit_every))
    for idx in range(min_obs, len(returns)):
        if (idx - min_obs) % refit_every != 0 and not np.isnan(forecasts[idx - 1]):
            forecasts[idx] = forecasts[idx - 1]
            continue
        start = max(0, idx - window)
        sample = returns.iloc[start:idx].astype(float)
        if sample.std() <= 1e-12:
            forecasts[idx] = 0.0
            continue
        model = arch_model(sample, mean="Zero", vol="GARCH", p=1, q=1, dist="normal", rescale=False)
        result = model.fit(disp="off", show_warning=False)
        variance = float(result.forecast(horizon=1).variance.iloc[-1, 0])
        forecasts[idx] = math.sqrt(max(variance, 0.0)) / 100.0
    return pd.Series(forecasts, index=log_returns.index).bfill().fillna(0.0)


def compute_market_state_features(
    raw_df: pd.DataFrame,
    symbol: str = "UNKNOWN",
    timeframe: str = "UNKNOWN",
    window: int = 96,
    garch_refit_every: int = 25,
) -> pd.DataFrame:
    require_exact_dependencies()
    df = raw_df.copy()
    close_col = _detect_column(df, ["close", "Close", "c"])
    high_col = _detect_column(df, ["high", "High", "h"])
    low_col = _detect_column(df, ["low", "Low", "l"])
    open_col = _detect_column(df, ["open", "Open", "o"])

    timestamp_col: Optional[str] = None
    for candidate in ["timestamp", "open_time", "date", "datetime", "time"]:
        if candidate in {c.lower(): c for c in df.columns}:
            timestamp_col = {c.lower(): c for c in df.columns}[candidate]
            break

    close = df[close_col].astype(float)
    features = pd.DataFrame(index=df.index)
    features["symbol"] = symbol
    features["timeframe"] = timeframe
    if timestamp_col:
        features["timestamp"] = df[timestamp_col]
    else:
        features["timestamp"] = np.arange(len(df))
    features["open"] = df[open_col].astype(float)
    features["high"] = df[high_col].astype(float)
    features["low"] = df[low_col].astype(float)
    features["close"] = close
    features["return_1"] = close.pct_change().replace([np.inf, -np.inf], np.nan).fillna(0.0)
    features["log_return_1"] = np.log(close / close.shift(1)).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    features["rolling_return_mean"] = features["log_return_1"].rolling(window, min_periods=max(10, window // 4)).mean().fillna(0.0)
    features["rolling_volatility"] = features["log_return_1"].rolling(window, min_periods=max(10, window // 4)).std().fillna(0.0)
    features["atr_percent"] = average_true_range_percent(df, high_col, low_col, close_col, window)
    features["garch_volatility_forecast"] = garch_volatility_forecast(features["log_return_1"], window, garch_refit_every)
    features["hurst_exponent"] = rolling_hurst(close, window)
    features["skewness"] = features["log_return_1"].rolling(window, min_periods=max(20, window // 3)).skew().fillna(0.0)
    features["kurtosis"] = features["log_return_1"].rolling(window, min_periods=max(20, window // 3)).kurt().fillna(0.0)
    x = np.arange(window, dtype=float)

    def _slope(values: np.ndarray) -> float:
        if len(values) < 8 or np.nanstd(values) == 0:
            return 0.0
        xx = np.arange(len(values), dtype=float)
        y = np.log(np.maximum(values.astype(float), 1e-12))
        return float(np.polyfit(xx, y, 1)[0])

    features["trend_slope"] = close.rolling(window, min_periods=max(20, window // 3)).apply(_slope, raw=True).fillna(0.0)
    rolling_high = df[high_col].astype(float).rolling(window, min_periods=max(10, window // 4)).max()
    rolling_low = df[low_col].astype(float).rolling(window, min_periods=max(10, window // 4)).min()
    price_range = ((rolling_high - rolling_low) / close.replace(0, np.nan)).replace([np.inf, -np.inf], np.nan)
    features["range_compression"] = (1.0 / (1.0 + price_range.fillna(0.0))).clip(0.0, 1.0)
    vol_ma = features["rolling_volatility"].rolling(window, min_periods=max(10, window // 4)).mean().replace(0, np.nan)
    features["volatility_expansion"] = (features["rolling_volatility"] / vol_ma).replace([np.inf, -np.inf], np.nan).fillna(1.0)
    return features.replace([np.inf, -np.inf], np.nan).fillna(0.0)


def discover_candle_csvs(input_dir: Path) -> List[Path]:
    candidates = []
    for path in input_dir.rglob("*.csv"):
        name = path.name.lower()
        if any(token in name for token in ["kline", "candle", "ohlcv", "binance", "market"]):
            candidates.append(path)
    if not candidates:
        for path in input_dir.rglob("*.csv"):
            try:
                header = pd.read_csv(path, nrows=2)
                cols = {c.lower() for c in header.columns}
                if {"open", "high", "low", "close"}.issubset(cols):
                    candidates.append(path)
            except Exception:
                continue
    return sorted(set(candidates))
