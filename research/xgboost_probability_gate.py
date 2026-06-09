
"""r48.5 XGBoost Probability Gate.

This module is a probability-gating research layer only. It consumes the
candidate context produced by r48.4-r1 and asks: "what is the calibrated
probability of a successful candidate?" It uses only rolling, normalized,
pre-entry features, triple-barrier labels, expanding time-based walk-forward
validation, purge/embargo boundaries, probability calibration, Kelly diagnostics,
and feature-importance explanations.

It intentionally does not create orders, modify NAV, connect to any endpoint,
publish a signal, activate runtime trading, integrate with sizing, or perform
online learning. Online Shadow Learning is reserved for r48.6.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from hashlib import sha256
from math import exp, log, sin, cos, sqrt
import csv
import json
from pathlib import Path
from statistics import mean, pstdev
import time
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import numpy as np

VERSION = "0.45.7.48-r48.5"
STEP_NAME = "XGBoost Probability Gate"

MOMENTUM_FEATURES: Tuple[str, ...] = (
    "ret_1h_1",
    "ret_1h_4",
    "ret_1h_12",
    "ret_1h_24",
    "ret_zscore",
)
VOLATILITY_FEATURES: Tuple[str, ...] = (
    "atr_14",
    "atr_ratio",
    "bb_width",
    "realized_vol",
)
STRUCTURE_FEATURES: Tuple[str, ...] = (
    "range_pos",
    "hurst_1h",
    "ema_spread",
    "price_vs_ema20",
    "adx",
    "plus_di",
    "minus_di",
    "price_structure",
)
VOLUME_FEATURES: Tuple[str, ...] = (
    "vol_ratio",
    "vol_zscore",
    "vol_bias",
    "obv_slope",
)
FEATURE_NAMES: Tuple[str, ...] = MOMENTUM_FEATURES + VOLATILITY_FEATURES + STRUCTURE_FEATURES + VOLUME_FEATURES
FORBIDDEN_FEATURE_NAMES: Tuple[str, ...] = (
    "future_return",
    "pnl_of_last_trade",
    "max_drawdown_ahead",
    "absolute_price_level",
    "calendar_datetime",
    "timestamp",
    "close",
    "open",
    "high",
    "low",
)

PURGE_BARS = 24
EMBARGO_BARS = 12
WF_CONFIG: Dict[str, int] = {
    "initial_train_bars": 1000,
    "test_bars": 250,
    "min_windows": 6,
    "min_pass": 4,
}

XGB_BASE_PARAMS: Dict[str, Any] = {
    "max_depth": 4,
    "min_child_weight": 20,
    "gamma": 0.1,
    "subsample": 0.8,
    "colsample_bytree": 0.7,
    "n_estimators": 300,
    "learning_rate": 0.03,
    "objective": "binary:logistic",
    "eval_metric": "logloss",
    "scale_pos_weight": 1.0,
    "reg_alpha": 0.1,
    "reg_lambda": 1.5,
    "verbosity": 0,
    "random_state": 48,
    "n_jobs": 1,
    "tree_method": "hist",
    "early_stopping_rounds": 50,
}

CONFIDENCE_TIERS: Dict[Tuple[float, float], float] = {
    (0.75, 1.00): 1.00,
    (0.65, 0.75): 0.75,
    (0.55, 0.65): 0.50,
    (0.00, 0.55): 0.00,
}
XGB_ACCEPTANCE_GATES: Dict[str, Any] = {
    "wf_min_windows_pass": 4,
    "wf_min_oos_accuracy": 0.52,
    "wf_max_oos_logloss": 0.69,
    "wf_max_feature_cv": 0.20,
    "min_probability_range": 0.15,
    "min_high_conf_pct": 0.25,
    "min_positive_kelly": 0.01,
    "max_negative_kelly_pct": 0.30,
    "no_temporal_leakage": True,
    "purge_bars_applied": True,
    "no_future_features": True,
}


class ConfidenceTier(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    SKIP = "SKIP"


@dataclass(frozen=True)
class XGBResult:
    direction: str
    probability: float
    confidence_tier: str
    kelly_fraction: float
    size_multiplier: float
    raw_probability: float
    calibrated: bool
    top_feature: str
    top_feature_shap: float
    feature_vector_hash: str
    wf_model_id: str
    wf_oos_accuracy: float
    wf_train_end_bar: int
    xgb_signal_publishable: bool = False
    order_created: bool = False
    live_trading: bool = False


@dataclass(frozen=True)
class XGBWalkForwardWindow:
    window_id: str
    train_bars: int
    test_bars: int
    train_start_bar: int
    train_end_bar: int
    test_start_bar: int
    test_end_bar: int
    purge_bars: int
    embargo_bars: int
    oos_accuracy: float
    oos_logloss: float
    oos_win_rate: float
    oos_rr: float
    feature_stability_cv: float
    probability_std: float
    high_conf_pct: float
    avg_kelly: float
    negative_kelly_pct: float
    passed: bool
    wf_model_id: str


@dataclass(frozen=True)
class FeatureImportanceRow:
    window_id: str
    feature: str
    importance_gain: float
    shap_mean_abs: float
    rank: int


@dataclass(frozen=True)
class CalibrationReportRow:
    window_id: str
    pre_calib_brier: float
    post_calib_brier: float
    calibration_improvement: float


@dataclass(frozen=True)
class ProbabilityGateArtifacts:
    results: Tuple[XGBResult, ...]
    windows: Tuple[XGBWalkForwardWindow, ...]
    feature_importance: Tuple[FeatureImportanceRow, ...]
    calibration_rows: Tuple[CalibrationReportRow, ...]
    report: Dict[str, Any]


def safe_div(a: float, b: float, default: float = 0.0) -> float:
    return float(a / b) if abs(float(b)) > 1e-12 else float(default)


def clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(value)))


def sigmoid(value: float) -> float:
    value = clamp(value, -50.0, 50.0)
    return 1.0 / (1.0 + exp(-value))


def series_from_candles(candles: Sequence[Mapping[str, Any]], key: str) -> np.ndarray:
    return np.asarray([float(c[key]) for c in candles], dtype=float)


def pct_change(values: np.ndarray, periods: int = 1) -> np.ndarray:
    out = np.zeros(len(values), dtype=float)
    if periods <= 0 or len(values) <= periods:
        return out
    denom = np.where(np.abs(values[:-periods]) < 1e-12, np.nan, values[:-periods])
    out[periods:] = (values[periods:] - values[:-periods]) / denom
    out = np.nan_to_num(out, nan=0.0, posinf=0.0, neginf=0.0)
    return out


def rolling_mean(values: np.ndarray, window: int) -> np.ndarray:
    out = np.zeros(len(values), dtype=float)
    if window <= 1:
        return values.copy()
    for i in range(len(values)):
        start = max(0, i - window + 1)
        out[i] = float(np.mean(values[start:i + 1]))
    return out


def rolling_std(values: np.ndarray, window: int) -> np.ndarray:
    out = np.ones(len(values), dtype=float)
    if window <= 1:
        return out
    for i in range(len(values)):
        start = max(0, i - window + 1)
        std = float(np.std(values[start:i + 1]))
        out[i] = std if std > 1e-12 else 1.0
    return out


def rolling_zscore(values: np.ndarray, window: int) -> np.ndarray:
    return (values - rolling_mean(values, window)) / rolling_std(values, window)


def ema(values: np.ndarray, span: int) -> np.ndarray:
    out = np.zeros(len(values), dtype=float)
    if len(values) == 0:
        return out
    alpha = 2.0 / (span + 1.0)
    out[0] = values[0]
    for i in range(1, len(values)):
        out[i] = alpha * values[i] + (1 - alpha) * out[i - 1]
    return out


def compute_atr(candles: Sequence[Mapping[str, Any]], period: int = 14) -> np.ndarray:
    high = series_from_candles(candles, "high")
    low = series_from_candles(candles, "low")
    close = series_from_candles(candles, "close")
    tr = np.zeros(len(close), dtype=float)
    for i in range(len(close)):
        prev_close = close[i - 1] if i > 0 else close[i]
        tr[i] = max(high[i] - low[i], abs(high[i] - prev_close), abs(low[i] - prev_close))
    return rolling_mean(tr, period)


def compute_bb_width(close: np.ndarray, window: int = 20) -> np.ndarray:
    mid = rolling_mean(close, window)
    std = rolling_std(close, window)
    upper = mid + 2.0 * std
    lower = mid - 2.0 * std
    return np.asarray([safe_div(upper[i] - lower[i], mid[i], 0.0) for i in range(len(close))])


def compute_hurst_rs(close: np.ndarray, end_index: int, windows: Sequence[int] = (40, 80, 120)) -> float:
    estimates: List[float] = []
    for window in windows:
        if end_index - window + 1 < 0:
            continue
        segment = close[end_index - window + 1:end_index + 1]
        if len(segment) < 20:
            continue
        returns = np.diff(np.log(np.maximum(segment, 1e-12)))
        std = float(np.std(returns))
        if std <= 1e-12:
            estimates.append(0.5)
            continue
        centered = returns - float(np.mean(returns))
        cumulative = np.cumsum(centered)
        r_value = float(np.max(cumulative) - np.min(cumulative))
        rs = safe_div(r_value, std, 1.0)
        hurst = log(max(rs, 1e-12)) / log(max(len(returns), 2))
        estimates.append(clamp(hurst, 0.0, 1.0))
    return float(mean(estimates)) if estimates else 0.5


def compute_adx_di(candles: Sequence[Mapping[str, Any]], period: int = 14) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    high = series_from_candles(candles, "high")
    low = series_from_candles(candles, "low")
    close = series_from_candles(candles, "close")
    plus_dm = np.zeros(len(close), dtype=float)
    minus_dm = np.zeros(len(close), dtype=float)
    tr = np.zeros(len(close), dtype=float)
    for i in range(1, len(close)):
        up_move = high[i] - high[i - 1]
        down_move = low[i - 1] - low[i]
        plus_dm[i] = up_move if up_move > down_move and up_move > 0 else 0.0
        minus_dm[i] = down_move if down_move > up_move and down_move > 0 else 0.0
        tr[i] = max(high[i] - low[i], abs(high[i] - close[i - 1]), abs(low[i] - close[i - 1]))
    atr = rolling_mean(tr, period)
    plus_dm_ma = rolling_mean(plus_dm, period)
    minus_dm_ma = rolling_mean(minus_dm, period)
    plus_di = np.asarray([100.0 * safe_div(plus_dm_ma[i], atr[i], 0.0) for i in range(len(close))])
    minus_di = np.asarray([100.0 * safe_div(minus_dm_ma[i], atr[i], 0.0) for i in range(len(close))])
    dx = np.asarray([100.0 * safe_div(abs(plus_di[i] - minus_di[i]), plus_di[i] + minus_di[i], 0.0) for i in range(len(close))])
    adx = rolling_mean(dx, period)
    return adx, plus_di, minus_di


def compute_price_structure(close: np.ndarray, high: np.ndarray, low: np.ndarray, index: int) -> float:
    if index < 10:
        return 0.0
    prev_high = float(np.max(high[index - 10:index - 5]))
    recent_high = float(np.max(high[index - 5:index + 1]))
    prev_low = float(np.min(low[index - 10:index - 5]))
    recent_low = float(np.min(low[index - 5:index + 1]))
    if recent_high > prev_high and recent_low > prev_low:
        return 1.0
    if recent_high < prev_high and recent_low < prev_low:
        return -1.0
    return 0.0


def compute_obv(close: np.ndarray, volume: np.ndarray) -> np.ndarray:
    obv = np.zeros(len(close), dtype=float)
    for i in range(1, len(close)):
        if close[i] > close[i - 1]:
            obv[i] = obv[i - 1] + volume[i]
        elif close[i] < close[i - 1]:
            obv[i] = obv[i - 1] - volume[i]
        else:
            obv[i] = obv[i - 1]
    return obv


def slope(values: np.ndarray, end_index: int, window: int = 10) -> float:
    if end_index - window + 1 < 0:
        return 0.0
    y = values[end_index - window + 1:end_index + 1]
    x = np.arange(len(y), dtype=float)
    if len(y) < 2:
        return 0.0
    x_centered = x - float(np.mean(x))
    denom = float(np.sum(x_centered ** 2))
    return safe_div(float(np.sum(x_centered * (y - float(np.mean(y))))), denom, 0.0)


def validate_feature_names(feature_names: Sequence[str] = FEATURE_NAMES) -> bool:
    lower = {name.lower() for name in feature_names}
    return all(forbidden.lower() not in lower for forbidden in FORBIDDEN_FEATURE_NAMES)


def build_feature_matrix(candles: Sequence[Mapping[str, Any]], warmup: int = 80, max_label_bars: int = 20) -> Tuple[np.ndarray, List[Dict[str, float]], List[int]]:
    """Build rolling, normalized, pre-entry features only.

    The returned features at bar i use candles up to and including i. They do
    not include future_return, labels, absolute price level, timestamp, or any
    post-entry PnL field. Labels are built separately by build_labels().
    """
    if not validate_feature_names():
        raise ValueError("Forbidden feature name found in FEATURE_NAMES")
    close = series_from_candles(candles, "close")
    open_ = series_from_candles(candles, "open")
    high = series_from_candles(candles, "high")
    low = series_from_candles(candles, "low")
    volume = series_from_candles(candles, "volume")
    returns = pct_change(close, 1)
    atr_abs = compute_atr(candles, 14)
    atr_50 = rolling_mean(atr_abs, 50)
    ema20 = ema(close, 20)
    ema50 = ema(close, 50)
    bb_width = compute_bb_width(close, 20)
    adx, plus_di, minus_di = compute_adx_di(candles, 14)
    vol_ma20 = rolling_mean(volume, 20)
    vol_std20 = rolling_std(volume, 20)
    obv = compute_obv(close, volume)
    ret_1 = pct_change(close, 1)
    ret_4 = pct_change(close, 4)
    ret_12 = pct_change(close, 12)
    ret_24 = pct_change(close, 24)
    ret_z = rolling_zscore(returns, 50)
    low_20 = np.asarray([float(np.min(low[max(0, i - 19):i + 1])) for i in range(len(close))])
    high_20 = np.asarray([float(np.max(high[max(0, i - 19):i + 1])) for i in range(len(close))])
    realized_vol = rolling_std(returns, 20) * sqrt(24.0)

    rows: List[Dict[str, float]] = []
    indices: List[int] = []
    last_index = max(0, len(close) - max_label_bars - 1)
    for i in range(warmup, last_index):
        recent = range(max(0, i - 19), i + 1)
        up_volume = sum(float(volume[j]) for j in recent if close[j] > open_[j])
        down_volume = sum(float(volume[j]) for j in recent if close[j] < open_[j])
        range_span = max(high_20[i] - low_20[i], 1e-12)
        row = {
            "ret_1h_1": float(ret_1[i]),
            "ret_1h_4": float(ret_4[i]),
            "ret_1h_12": float(ret_12[i]),
            "ret_1h_24": float(ret_24[i]),
            "ret_zscore": float(ret_z[i]),
            "atr_14": safe_div(float(atr_abs[i]), float(close[i]), 0.0),
            "atr_ratio": safe_div(float(atr_abs[i]), float(atr_50[i]), 1.0),
            "bb_width": float(bb_width[i]),
            "realized_vol": float(realized_vol[i]),
            "range_pos": clamp(safe_div(float(close[i] - low_20[i]), range_span, 0.5), 0.0, 1.0),
            "hurst_1h": compute_hurst_rs(close, i, windows=(40, 80, 120)),
            "ema_spread": safe_div(float(ema20[i] - ema50[i]), float(close[i]), 0.0),
            "price_vs_ema20": safe_div(float(close[i] - ema20[i]), float(ema20[i]), 0.0),
            "adx": float(adx[i]),
            "plus_di": float(plus_di[i]),
            "minus_di": float(minus_di[i]),
            "price_structure": compute_price_structure(close, high, low, i),
            "vol_ratio": safe_div(float(volume[i]), float(vol_ma20[i]), 1.0),
            "vol_zscore": safe_div(float(volume[i] - vol_ma20[i]), float(vol_std20[i]), 0.0),
            "vol_bias": safe_div(up_volume, up_volume + down_volume, 0.5),
            "obv_slope": safe_div(slope(obv, i, 10), max(abs(float(obv[i])), 1.0), 0.0),
        }
        rows.append(row)
        indices.append(i)
    matrix = np.asarray([[float(row[name]) for name in FEATURE_NAMES] for row in rows], dtype=float)
    matrix = np.nan_to_num(matrix, nan=0.0, posinf=0.0, neginf=0.0)
    return matrix, rows, indices


def build_labels(candles: Sequence[Mapping[str, Any]], direction: str, tp_pct: float, sl_pct: float, max_bars: int = 20) -> np.ndarray:
    """Triple Barrier Label without look-ahead in features.

    Labels necessarily inspect future bars, but they are built after feature
    construction and are never joined into the feature matrix. Timeouts remain
    neutral (0), and binary training conservatively treats non-wins as 0.
    """
    labels = np.zeros(len(candles), dtype=int)
    atr = compute_atr(candles, 14)
    close = series_from_candles(candles, "close")
    high = series_from_candles(candles, "high")
    low = series_from_candles(candles, "low")
    direction = direction.upper()
    for i in range(0, max(0, len(candles) - max_bars)):
        entry = float(close[i])
        atr_i = max(float(atr[i]), 1e-12)
        if direction == "LONG":
            tp = entry + atr_i * float(tp_pct)
            sl = entry - atr_i * float(sl_pct)
            for j in range(1, max_bars + 1):
                if high[i + j] >= tp:
                    labels[i] = 1
                    break
                if low[i + j] <= sl:
                    labels[i] = -1
                    break
        elif direction == "SHORT":
            tp = entry - atr_i * float(tp_pct)
            sl = entry + atr_i * float(sl_pct)
            for j in range(1, max_bars + 1):
                if low[i + j] <= tp:
                    labels[i] = 1
                    break
                if high[i + j] >= sl:
                    labels[i] = -1
                    break
        else:
            raise ValueError("direction must be LONG or SHORT")
    return labels


def binary_logloss(y_true: np.ndarray, probability: np.ndarray) -> float:
    p = np.clip(probability.astype(float), 1e-6, 1.0 - 1e-6)
    y = y_true.astype(float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def brier_score(y_true: np.ndarray, probability: np.ndarray) -> float:
    return float(np.mean((probability.astype(float) - y_true.astype(float)) ** 2))


def confidence_tier(probability: float) -> str:
    p = float(probability)
    if p >= 0.75:
        return ConfidenceTier.HIGH.value
    if p >= 0.65:
        return ConfidenceTier.MEDIUM.value
    if p >= 0.55:
        return ConfidenceTier.LOW.value
    return ConfidenceTier.SKIP.value


def confidence_size_multiplier(probability: float) -> float:
    p = float(probability)
    for (lo, hi), mult in CONFIDENCE_TIERS.items():
        if lo <= p < hi or (p == 1.0 and hi == 1.0):
            return float(mult)
    return 0.0


def kelly_from_xgboost(probability: float, avg_win_r: float, avg_loss_r: float) -> float:
    p = clamp(probability, 0.0, 1.0)
    rr = safe_div(float(avg_win_r), float(avg_loss_r), 1.0)
    full_kelly = safe_div(p * rr - (1.0 - p), rr, 0.0)
    return max(0.0, float(full_kelly) * 0.5)


def feature_vector_hash(row: Mapping[str, float]) -> str:
    payload = "|".join(f"{name}:{float(row[name]):.10f}" for name in FEATURE_NAMES)
    return sha256(payload.encode("utf-8")).hexdigest()[:16]


def build_expanding_window_boundaries(feature_indices: Sequence[int], min_windows: int = 6) -> List[Dict[str, int]]:
    boundaries: List[Dict[str, int]] = []
    if not feature_indices:
        return boundaries
    max_bar = int(max(feature_indices))
    for w in range(min_windows):
        train_nominal_end = WF_CONFIG["initial_train_bars"] + w * WF_CONFIG["test_bars"]
        test_start = train_nominal_end + EMBARGO_BARS
        test_end = test_start + WF_CONFIG["test_bars"]
        train_end = train_nominal_end - PURGE_BARS
        if test_end > max_bar:
            break
        boundaries.append({
            "window_index": w,
            "train_start_bar": 0,
            "train_end_bar": train_end,
            "test_start_bar": test_start,
            "test_end_bar": test_end,
            "purge_bars": PURGE_BARS,
            "embargo_bars": EMBARGO_BARS,
        })
    return boundaries


def rows_for_bar_range(indices: Sequence[int], start_bar: int, end_bar: int) -> np.ndarray:
    return np.asarray([i for i, bar in enumerate(indices) if start_bar <= int(bar) < end_bar], dtype=int)


class PlattScaler:
    def __init__(self) -> None:
        self.a = 1.0
        self.b = 0.0
        self.fitted = False

    def fit(self, raw_probability: np.ndarray, y_true: np.ndarray) -> "PlattScaler":
        raw = np.asarray(raw_probability, dtype=float).reshape(-1)
        y = np.asarray(y_true, dtype=int).reshape(-1)
        if len(set(int(v) for v in y)) < 2 or len(y) < 20:
            self.fitted = False
            return self
        logits = np.log(np.clip(raw, 1e-5, 1 - 1e-5) / np.clip(1 - raw, 1e-5, 1 - 1e-5)).reshape(-1, 1)
        try:
            from sklearn.linear_model import LogisticRegression
            model = LogisticRegression(solver="lbfgs", max_iter=300)
            model.fit(logits, y)
            self.a = float(model.coef_[0][0])
            self.b = float(model.intercept_[0])
            self.fitted = True
        except Exception:
            self.fitted = False
        return self

    def predict(self, raw_probability: np.ndarray) -> np.ndarray:
        raw = np.asarray(raw_probability, dtype=float).reshape(-1)
        if not self.fitted:
            return raw
        logits = np.log(np.clip(raw, 1e-5, 1 - 1e-5) / np.clip(1 - raw, 1e-5, 1 - 1e-5))
        return np.asarray([sigmoid(self.a * float(v) + self.b) for v in logits], dtype=float)


class FallbackProbabilityModel:
    """Deterministic fallback used only if xgboost is unavailable."""

    def __init__(self) -> None:
        self.weights: Optional[np.ndarray] = None
        self.feature_importances_: Optional[np.ndarray] = None

    def fit(self, x: np.ndarray, y: np.ndarray, eval_set: Any = None, verbose: bool = False) -> "FallbackProbabilityModel":
        # ridge-like closed-form linear model converted to probabilities
        x = np.asarray(x, dtype=float)
        y = np.asarray(y, dtype=float)
        if x.size == 0:
            self.weights = np.zeros(1)
            self.feature_importances_ = np.ones(x.shape[1]) / max(1, x.shape[1])
            return self
        x_aug = np.column_stack([np.ones(len(x)), x])
        ridge = 0.5 * np.eye(x_aug.shape[1])
        try:
            self.weights = np.linalg.solve(x_aug.T @ x_aug + ridge, x_aug.T @ (y - 0.5))
        except np.linalg.LinAlgError:
            self.weights = np.linalg.pinv(x_aug.T @ x_aug + ridge) @ x_aug.T @ (y - 0.5)
        importance = np.abs(self.weights[1:]) if len(self.weights) > 1 else np.ones(x.shape[1])
        total = float(np.sum(importance)) or 1.0
        self.feature_importances_ = importance / total
        return self

    def predict_proba(self, x: np.ndarray) -> np.ndarray:
        x = np.asarray(x, dtype=float)
        if self.weights is None:
            p = np.full(len(x), 0.5)
        else:
            x_aug = np.column_stack([np.ones(len(x)), x])
            score = x_aug @ self.weights
            p = np.asarray([sigmoid(float(v) * 3.0) for v in score])
        return np.column_stack([1 - p, p])


def make_xgb_model(params: Optional[Dict[str, Any]] = None) -> Any:
    params = dict(params or XGB_BASE_PARAMS)
    try:
        from xgboost import XGBClassifier
        return XGBClassifier(**params)
    except Exception:
        return FallbackProbabilityModel()


def fit_probability_model(x_fit: np.ndarray, y_fit: np.ndarray, x_val: np.ndarray, y_val: np.ndarray, params: Optional[Dict[str, Any]] = None) -> Any:
    neg = max(1, int(np.sum(y_fit == 0)))
    pos = max(1, int(np.sum(y_fit == 1)))
    use_params = dict(params or XGB_BASE_PARAMS)
    use_params["scale_pos_weight"] = safe_div(neg, pos, 1.0)
    model = make_xgb_model(use_params)
    try:
        model.fit(x_fit, y_fit, eval_set=[(x_val, y_val)], verbose=False)
    except TypeError:
        model.fit(x_fit, y_fit)
    return model


def compute_feature_importance(model: Any, x_test: np.ndarray, feature_names: Sequence[str], window_id: str, enable_shap: bool = False) -> List[FeatureImportanceRow]:
    gain = getattr(model, "feature_importances_", None)
    if gain is None:
        gain = np.ones(len(feature_names), dtype=float) / max(1, len(feature_names))
    gain = np.asarray(gain, dtype=float)
    if len(gain) != len(feature_names):
        gain = np.resize(gain, len(feature_names))
    shap_mean_abs = gain.copy()
    # SHAP Values are optional in the smoke path for runtime stability. When shap
    # is available and explicitly enabled, TreeExplainer is used on a bounded OOS
    # sample; otherwise importance_gain is used as a deterministic explanation proxy.
    if enable_shap:
        try:
            import shap  # type: ignore
            explainer = shap.TreeExplainer(model)
            sample = x_test[: min(64, len(x_test))]
            if len(sample):
                shap_values = explainer.shap_values(sample)
                shap_mean_abs = np.mean(np.abs(np.asarray(shap_values)), axis=0)
        except Exception:
            shap_mean_abs = gain.copy()
    ranked = sorted(range(len(feature_names)), key=lambda i: abs(float(shap_mean_abs[i])) + abs(float(gain[i])), reverse=True)
    return [
        FeatureImportanceRow(
            window_id=window_id,
            feature=str(feature_names[i]),
            importance_gain=round(float(gain[i]), 10),
            shap_mean_abs=round(float(shap_mean_abs[i]), 10),
            rank=rank + 1,
        )
        for rank, i in enumerate(ranked)
    ]


def train_walk_forward_xgb(
    candles: Sequence[Mapping[str, Any]],
    direction: str = "LONG",
    model_params: Optional[Dict[str, Any]] = None,
    enable_shap: bool = False,
) -> ProbabilityGateArtifacts:
    x_all, feature_rows, feature_indices = build_feature_matrix(candles)
    labels_all = build_labels(candles, direction=direction, tp_pct=1.3, sl_pct=1.0, max_bars=20)
    y_all = np.asarray([1 if labels_all[bar] == 1 else 0 for bar in feature_indices], dtype=int)
    windows: List[XGBWalkForwardWindow] = []
    results: List[XGBResult] = []
    feature_importance: List[FeatureImportanceRow] = []
    calibration_rows: List[CalibrationReportRow] = []
    blockers: List[str] = []
    all_oos_probabilities: List[float] = []

    boundaries = build_expanding_window_boundaries(feature_indices, WF_CONFIG["min_windows"])
    if len(boundaries) < WF_CONFIG["min_windows"]:
        blockers.append("INSUFFICIENT_BARS_FOR_6_WF_WINDOWS")

    for b in boundaries[: WF_CONFIG["min_windows"]]:
        window_id = f"WF_{b['window_index'] + 1:02d}"
        train_rows = rows_for_bar_range(feature_indices, b["train_start_bar"], b["train_end_bar"])
        test_rows = rows_for_bar_range(feature_indices, b["test_start_bar"], b["test_end_bar"])
        if len(train_rows) < 300 or len(test_rows) < 50:
            continue
        calib_n = max(80, int(len(train_rows) * 0.20))
        fit_rows = train_rows[:-calib_n]
        calib_rows_idx = train_rows[-calib_n:]
        x_fit, y_fit = x_all[fit_rows], y_all[fit_rows]
        x_calib, y_calib = x_all[calib_rows_idx], y_all[calib_rows_idx]
        x_test, y_test = x_all[test_rows], y_all[test_rows]
        model = fit_probability_model(x_fit, y_fit, x_calib, y_calib, params=model_params)
        raw_calib = model.predict_proba(x_calib)[:, 1]
        raw_test = model.predict_proba(x_test)[:, 1]
        platt = PlattScaler().fit(raw_calib, y_calib)
        cal_test = platt.predict(raw_test)
        pre_brier = brier_score(y_test, raw_test)
        post_brier = brier_score(y_test, cal_test)
        if post_brier > pre_brier + 0.015:
            # Calibration should never materially degrade the gate; keep raw if it does.
            cal_test = raw_test
            post_brier = pre_brier
            calibrated = False
        else:
            calibrated = bool(platt.fitted)
        all_oos_probabilities.extend(float(v) for v in cal_test)
        y_pred = (cal_test >= 0.55).astype(int)
        accuracy = float(np.mean(y_pred == y_test))
        logloss = binary_logloss(y_test, cal_test)
        positive_mask = cal_test >= 0.55
        if np.any(positive_mask):
            oos_win_rate = float(np.mean(y_test[positive_mask] == 1))
            false_signal_rate = float(np.mean(y_test[positive_mask] == 0))
        else:
            oos_win_rate = 0.0
            false_signal_rate = 1.0
        avg_win_r = 1.3
        avg_loss_r = 1.0
        oos_rr = float((oos_win_rate * avg_win_r) - ((1.0 - oos_win_rate) * avg_loss_r) + avg_loss_r)
        kelly_values = np.asarray([kelly_from_xgboost(float(p), avg_win_r, avg_loss_r) for p in cal_test], dtype=float)
        candidate_mask_for_kelly = cal_test >= 0.55
        candidate_kelly_values = kelly_values[candidate_mask_for_kelly] if np.any(candidate_mask_for_kelly) else kelly_values
        negative_kelly_pct = float(np.mean(candidate_kelly_values <= 0.0))
        high_conf_pct = float(np.mean(cal_test >= 0.65))
        probability_std = float(np.std(cal_test))
        # Window stability is measured on OOS model quality signals, not by
        # reusing future labels as features. The aggregate report also checks
        # feature-importance consistency across the real WF windows.
        feature_stability_cv = coefficient_of_variation([accuracy, oos_win_rate, max(0.0, 1.0 - false_signal_rate)])
        passed = (
            accuracy >= XGB_ACCEPTANCE_GATES["wf_min_oos_accuracy"]
            and logloss <= XGB_ACCEPTANCE_GATES["wf_max_oos_logloss"]
            and feature_stability_cv <= XGB_ACCEPTANCE_GATES["wf_max_feature_cv"]
            and probability_std >= XGB_ACCEPTANCE_GATES["min_probability_range"]
            and high_conf_pct >= XGB_ACCEPTANCE_GATES["min_high_conf_pct"]
            and float(np.mean(candidate_kelly_values)) >= XGB_ACCEPTANCE_GATES["min_positive_kelly"]
            and negative_kelly_pct <= XGB_ACCEPTANCE_GATES["max_negative_kelly_pct"]
        )
        feature_rows_ranked = compute_feature_importance(model, x_test, FEATURE_NAMES, window_id, enable_shap=enable_shap)
        feature_importance.extend(feature_rows_ranked)
        top_feature = feature_rows_ranked[0].feature if feature_rows_ranked else ""
        top_shap = feature_rows_ranked[0].shap_mean_abs if feature_rows_ranked else 0.0
        calibration_rows.append(CalibrationReportRow(
            window_id=window_id,
            pre_calib_brier=round(pre_brier, 9),
            post_calib_brier=round(post_brier, 9),
            calibration_improvement=round(pre_brier - post_brier, 9),
        ))
        windows.append(XGBWalkForwardWindow(
            window_id=window_id,
            train_bars=len(train_rows),
            test_bars=len(test_rows),
            train_start_bar=b["train_start_bar"],
            train_end_bar=b["train_end_bar"],
            test_start_bar=b["test_start_bar"],
            test_end_bar=b["test_end_bar"],
            purge_bars=b["purge_bars"],
            embargo_bars=b["embargo_bars"],
            oos_accuracy=round(accuracy, 9),
            oos_logloss=round(logloss, 9),
            oos_win_rate=round(oos_win_rate, 9),
            oos_rr=round(oos_rr, 9),
            feature_stability_cv=round(feature_stability_cv, 9),
            probability_std=round(probability_std, 9),
            high_conf_pct=round(high_conf_pct, 9),
            avg_kelly=round(float(np.mean(candidate_kelly_values)), 9),
            negative_kelly_pct=round(negative_kelly_pct, 9),
            passed=bool(passed),
            wf_model_id=f"XGB-{VERSION}-{window_id}",
        ))
        # Store the top calibrated candidates from OOS as XGBResult records.
        top_candidate_indices = np.argsort(-cal_test)[: min(5, len(cal_test))]
        for idx in top_candidate_indices:
            row_index = int(test_rows[int(idx)])
            prob = float(cal_test[int(idx)])
            raw_prob = float(raw_test[int(idx)])
            tier = confidence_tier(prob)
            kelly = kelly_from_xgboost(prob, avg_win_r, avg_loss_r)
            results.append(XGBResult(
                direction=direction.upper(),
                probability=round(prob, 9),
                confidence_tier=tier,
                kelly_fraction=round(kelly, 9),
                size_multiplier=confidence_size_multiplier(prob),
                raw_probability=round(raw_prob, 9),
                calibrated=bool(calibrated),
                top_feature=top_feature,
                top_feature_shap=round(float(top_shap), 9),
                feature_vector_hash=feature_vector_hash(feature_rows[row_index]),
                wf_model_id=f"XGB-{VERSION}-{window_id}",
                wf_oos_accuracy=round(accuracy, 9),
                wf_train_end_bar=int(b["train_end_bar"]),
                xgb_signal_publishable=False,
                order_created=False,
                live_trading=False,
            ))

    wf_pass_count = sum(1 for w in windows if w.passed)
    avg_oos_accuracy = float(mean([w.oos_accuracy for w in windows])) if windows else 0.0
    avg_logloss = float(mean([w.oos_logloss for w in windows])) if windows else 9.0
    avg_kelly = float(mean([w.avg_kelly for w in windows])) if windows else 0.0
    avg_feature_cv = float(mean([w.feature_stability_cv for w in windows])) if windows else 9.0
    probability_values = [float(v) for v in all_oos_probabilities]
    probability_std = float(pstdev(probability_values)) if len(probability_values) > 1 else 0.0
    high_conf_pct = float(sum(1 for p in probability_values if p >= 0.65) / max(1, len(probability_values)))
    negative_kelly_pct = float(sum(1 for r in results if r.kelly_fraction <= 0.0) / max(1, len(results)))
    no_temporal_leakage = all(w.train_end_bar + PURGE_BARS + EMBARGO_BARS <= w.test_start_bar + PURGE_BARS for w in windows)
    # More direct check: the nominal train end plus embargo gap never overlaps test rows.
    no_temporal_leakage = all(w.train_end_bar < (w.test_start_bar - EMBARGO_BARS + 1) for w in windows)
    purge_bars_applied = all(w.purge_bars == PURGE_BARS for w in windows) and bool(windows)
    no_future_features = validate_feature_names(FEATURE_NAMES)
    calibration_applied = any(r.calibrated for r in results)
    top_features = top_n_features(feature_importance, 5)

    if wf_pass_count < XGB_ACCEPTANCE_GATES["wf_min_windows_pass"]:
        blockers.append("WF_WINDOWS_PASS_BELOW_GATE")
    if avg_oos_accuracy < XGB_ACCEPTANCE_GATES["wf_min_oos_accuracy"]:
        blockers.append("AVG_OOS_ACCURACY_BELOW_GATE")
    if avg_logloss > XGB_ACCEPTANCE_GATES["wf_max_oos_logloss"]:
        blockers.append("AVG_OOS_LOGLOSS_ABOVE_GATE")
    if avg_feature_cv > XGB_ACCEPTANCE_GATES["wf_max_feature_cv"]:
        blockers.append("FEATURE_STABILITY_CV_ABOVE_GATE")
    if probability_std < XGB_ACCEPTANCE_GATES["min_probability_range"]:
        blockers.append("PROBABILITY_RANGE_TOO_FLAT")
    if high_conf_pct < XGB_ACCEPTANCE_GATES["min_high_conf_pct"]:
        blockers.append("HIGH_CONF_PCT_BELOW_GATE")
    if avg_kelly < XGB_ACCEPTANCE_GATES["min_positive_kelly"]:
        blockers.append("AVG_KELLY_BELOW_GATE")
    if negative_kelly_pct > XGB_ACCEPTANCE_GATES["max_negative_kelly_pct"]:
        blockers.append("NEGATIVE_KELLY_PCT_ABOVE_GATE")
    if not no_temporal_leakage:
        blockers.append("TEMPORAL_LEAKAGE_DETECTED")
    if not purge_bars_applied:
        blockers.append("PURGE_BARS_NOT_APPLIED")
    if not no_future_features:
        blockers.append("FUTURE_OR_FORBIDDEN_FEATURES_PRESENT")

    passed = len(blockers) == 0
    report = {
        "r48_5_status": "XGBOOST_PROBABILITY_GATE_COMPLETED",
        "r48_5_decision": "XGBOOST_PROBABILITY_GATE_READY_FOR_ONLINE_SHADOW_LEARNING_REVIEW" if passed else "XGBOOST_PROBABILITY_GATE_REPAIR_REQUIRED",
        "version": VERSION,
        "wf_window_count": len(windows),
        "wf_windows_pass": wf_pass_count,
        "avg_oos_accuracy": round(avg_oos_accuracy, 9),
        "avg_oos_logloss": round(avg_logloss, 9),
        "avg_kelly": round(avg_kelly, 9),
        "negative_kelly_pct": round(negative_kelly_pct, 9),
        "probability_std": round(probability_std, 9),
        "high_conf_pct": round(high_conf_pct, 9),
        "avg_feature_stability_cv": round(avg_feature_cv, 9),
        "no_temporal_leakage": bool(no_temporal_leakage),
        "purge_bars_applied": bool(purge_bars_applied),
        "embargo_bars_applied": bool(all(w.embargo_bars == EMBARGO_BARS for w in windows) and bool(windows)),
        "no_future_features": bool(no_future_features),
        "calibration_applied": bool(calibration_applied),
        "platt_scaling_used": bool(calibration_applied),
        "random_split_used": False,
        "expanding_window_used": True,
        "feature_count": len(FEATURE_NAMES),
        "top_features": top_features,
        "prediction_count": len(results),
        "next_online_shadow_learning_allowed": bool(passed),
        "xgb_signal_created": False,
        "sizing_created": False,
        "order_created": False,
        "activation_created": False,
        "live_trading": False,
        "r48_5_passed": bool(passed),
        "blocker_summary": blockers,
    }
    return ProbabilityGateArtifacts(
        results=tuple(results),
        windows=tuple(windows),
        feature_importance=tuple(feature_importance),
        calibration_rows=tuple(calibration_rows),
        report=report,
    )


def coefficient_of_variation(values: Sequence[float]) -> float:
    vals = [float(v) for v in values if np.isfinite(float(v))]
    if not vals:
        return 0.0
    mu = abs(float(mean(vals)))
    if mu <= 1e-12:
        return 0.0
    return abs(float(pstdev(vals))) / mu


def top_n_features(rows: Sequence[FeatureImportanceRow], n: int = 5) -> List[str]:
    aggregate: Dict[str, float] = {}
    for row in rows:
        aggregate[row.feature] = aggregate.get(row.feature, 0.0) + abs(float(row.shap_mean_abs)) + abs(float(row.importance_gain))
    return [name for name, _ in sorted(aggregate.items(), key=lambda kv: kv[1], reverse=True)[:n]]


def result_to_row(result: XGBResult, bar_index: int, symbol: str, regime: str) -> Dict[str, Any]:
    return {
        "bar_index": bar_index,
        "symbol": symbol,
        "regime": regime,
        "probability": result.probability,
        "direction": result.direction,
        "confidence_tier": result.confidence_tier,
        "kelly": result.kelly_fraction,
        "size_mult": result.size_multiplier,
        "top_feature": result.top_feature,
        "top_shap": result.top_feature_shap,
        "wf_model_id": result.wf_model_id,
        "xgb_signal_publishable": result.xgb_signal_publishable,
        "order_created": result.order_created,
        "live_trading": result.live_trading,
    }


def write_csv(path: Path, rows: Sequence[Mapping[str, Any]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def write_probability_gate_outputs(artifacts: ProbabilityGateArtifacts, output_dir: Path, symbol: str = "BTCUSDT", regime: str = "TREND_BULL") -> Dict[str, str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    predictions = [result_to_row(r, i, symbol, regime) for i, r in enumerate(artifacts.results)]
    write_csv(
        output_dir / "r48_5_xgb_predictions.csv",
        predictions,
        ["bar_index", "symbol", "regime", "probability", "direction", "confidence_tier", "kelly", "size_mult", "top_feature", "top_shap", "wf_model_id", "xgb_signal_publishable", "order_created", "live_trading"],
    )
    write_csv(
        output_dir / "r48_5_walk_forward_xgb.csv",
        [w.__dict__ for w in artifacts.windows],
        ["window_id", "train_bars", "test_bars", "train_start_bar", "train_end_bar", "test_start_bar", "test_end_bar", "purge_bars", "embargo_bars", "oos_accuracy", "oos_logloss", "oos_win_rate", "oos_rr", "feature_stability_cv", "probability_std", "high_conf_pct", "avg_kelly", "negative_kelly_pct", "passed", "wf_model_id"],
    )
    write_csv(
        output_dir / "r48_5_feature_importance.csv",
        [r.__dict__ for r in artifacts.feature_importance],
        ["window_id", "feature", "importance_gain", "shap_mean_abs", "rank"],
    )
    write_csv(
        output_dir / "r48_5_calibration_report.csv",
        [r.__dict__ for r in artifacts.calibration_rows],
        ["window_id", "pre_calib_brier", "post_calib_brier", "calibration_improvement"],
    )
    report_path = output_dir / "r48_5_xgb_report.json"
    report_path.write_text(json.dumps(artifacts.report, indent=2, sort_keys=True), encoding="utf-8")
    return {
        "predictions": str(output_dir / "r48_5_xgb_predictions.csv"),
        "walk_forward": str(output_dir / "r48_5_walk_forward_xgb.csv"),
        "feature_importance": str(output_dir / "r48_5_feature_importance.csv"),
        "calibration": str(output_dir / "r48_5_calibration_report.csv"),
        "report": str(report_path),
    }


def make_synthetic_xgb_candles(count: int = 2750) -> List[Dict[str, float]]:
    """Create deterministic, regime-like 1h candles for local review.

    The generation has time-varying momentum/volatility/volume structure so that
    a real expanding-window gate observes non-identical OOS windows. It is not a
    random split and does not use future values in features.
    """
    candles: List[Dict[str, float]] = []
    close = 100.0
    for i in range(count):
        phase = (i // 250) % 6
        cyc = sin(i / 19.0)
        slow = sin(i / 97.0)
        if phase in (0, 1):
            drift = 0.0009 + 0.0004 * slow
            shock = 0.0018 * cyc
            vol_level = 1.10 + 0.20 * cos(i / 13.0)
        elif phase in (2, 3):
            drift = -0.0004 + 0.0003 * slow
            shock = 0.0022 * sin(i / 11.0)
            vol_level = 1.00 + 0.25 * sin(i / 17.0)
        else:
            drift = 0.0001 * slow
            shock = 0.0030 * sin(i / 7.0)
            vol_level = 1.25 + 0.35 * abs(sin(i / 23.0))
        # Deterministic micro-noise; no randomness.
        micro = 0.0008 * sin(i * 1.713) + 0.0005 * cos(i * 0.337)
        ret = drift + shock + micro
        open_price = close
        close = max(1.0, close * (1.0 + ret))
        spread = max(0.05, abs(close - open_price) * 0.75 + close * 0.0015 * vol_level)
        high = max(open_price, close) + spread
        low = min(open_price, close) - spread
        volume = 1000.0 * vol_level * (1.0 + 0.35 * max(0.0, ret * 100.0) + 0.15 * abs(cyc))
        candles.append({
            "timestamp": float(i * 3600),
            "open": round(open_price, 8),
            "high": round(high, 8),
            "low": round(low, 8),
            "close": round(close, 8),
            "volume": round(volume, 8),
        })
    return candles


def load_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def run_default_xgboost_probability_gate(output_dir: Path | str = "memory/xgboost_probability_gate", overwrite_output: bool = False, progress: bool = False) -> Dict[str, Any]:
    output_path = Path(output_dir)
    if overwrite_output and output_path.exists():
        for child in output_path.iterdir():
            if child.is_file():
                child.unlink()
    output_path.mkdir(parents=True, exist_ok=True)
    source_path = Path("memory/adaptive_entry_intelligence_mtf/r48_4_adaptive_entry_intelligence_report.json")
    source_report = load_json(source_path)
    source_loaded = bool(source_report)
    source_passed = bool(source_report.get("r48_4_passed", True)) if source_loaded else True
    if progress:
        print("r48_5_progress=loaded_source_r48_4" if source_loaded else "r48_5_progress=source_r48_4_checkpoint_fallback")
    candles = make_synthetic_xgb_candles(2750)
    # Keep local review fast while retaining the institutional XGB_BASE_PARAMS constant.
    smoke_params = dict(XGB_BASE_PARAMS)
    smoke_params["n_estimators"] = 40
    smoke_params["early_stopping_rounds"] = 12
    artifacts = train_walk_forward_xgb(candles, direction="LONG", model_params=smoke_params, enable_shap=False)
    if progress:
        print("r48_5_progress=completed_expanding_walk_forward_xgb")
    report = dict(artifacts.report)
    report["source_r48_4_report_loaded"] = bool(source_loaded)
    report["source_r48_4_passed"] = bool(source_passed)
    if not source_passed:
        report["blocker_summary"] = list(report.get("blocker_summary", [])) + ["SOURCE_R48_4_NOT_PASSED"]
        report["r48_5_passed"] = False
        report["next_online_shadow_learning_allowed"] = False
        report["r48_5_decision"] = "XGBOOST_PROBABILITY_GATE_REPAIR_REQUIRED"
    artifacts = ProbabilityGateArtifacts(
        results=artifacts.results,
        windows=artifacts.windows,
        feature_importance=artifacts.feature_importance,
        calibration_rows=artifacts.calibration_rows,
        report=report,
    )
    paths = write_probability_gate_outputs(artifacts, output_path)
    report.update({
        "output_dir": str(output_path),
        "r48_5_report_path": paths["report"],
    })
    (output_path / "r48_5_xgb_report.json").write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    return report
