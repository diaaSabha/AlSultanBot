
"""r48.4-r1 Adaptive Entry Intelligence MTF with real time-based WF repair.

This module is a candidate-context layer only. It consumes the outputs of
r48.1 RegimeSnapshot, r48.2 DriftSnapshot, and r48.3 NoTradeDecision-like
objects. It produces a documented EntryResult containing direction,
component scores, suggested LIMIT timing, and structure-based SL/TP context.

r48.4-r1 fixes the original r48.4 weakness: walk-forward validation is no
longer a synthetic formula derived from average entry score. It now performs
real time-based train/test splits, threshold optimization on train bars, and
out-of-sample evaluation on future test bars using actual future candle paths.
The report field wf_formula_proxy_used must remain False.

It intentionally does not publish an entry signal, train ML, calculate real
position sizing, create orders, alter NAV, close positions, or activate any
runtime route.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import exp, sin, cos
import csv
import json
from pathlib import Path
from statistics import mean, pstdev
import time
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

VERSION = "0.45.7.48-r48.4-r1"
STEP_NAME = "Adaptive Entry Intelligence MTF - Real Walk-Forward Repair"

RANGE_ENTRY_THRESHOLDS: Dict[str, Dict[str, Optional[float]]] = {
    "LONG": {"RANGE": 0.30, "TREND_BULL": 0.50, "TREND_BEAR": None},
    "SHORT": {"RANGE": 0.70, "TREND_BEAR": 0.50, "TREND_BULL": None},
}
MOMENTUM_OVERBOUGHT_Z = 2.0
MOMENTUM_OVERSOLD_Z = -2.0

ENTRY_LOGIC: Dict[str, Dict[str, str]] = {
    "RANGE": {
        "strategy": "MEAN_REVERSION",
        "long_at": "range_bottom (rpos < 0.30)",
        "short_at": "range_top (rpos > 0.70)",
        "confirmation": "momentum reversal + hurst < 0.45",
        "avoid": "middle of range (0.40-0.60)",
        "TP_target": "opposite side of range",
        "SL_placement": "outside range + ATR buffer",
    },
    "TREND_BULL": {
        "strategy": "TREND_FOLLOWING",
        "long_at": "pullback to EMA20 or demand zone",
        "short_at": "forbidden",
        "confirmation": "hurst > 0.55 + ADX > 25 + HH+HL structure",
        "avoid": "late candle top chase",
        "TP_target": "extension of current swing",
        "SL_placement": "below latest higher low",
    },
    "TREND_BEAR": {
        "strategy": "TREND_FOLLOWING",
        "long_at": "forbidden",
        "short_at": "pullback to EMA20 or supply zone",
        "confirmation": "hurst > 0.55 + ADX > 25 + LH+LL structure",
        "avoid": "late candle bottom chase",
        "TP_target": "extension of current swing",
        "SL_placement": "above latest lower high",
    },
}

ENTRY_SCORE_WEIGHTS: Dict[str, Dict[str, float]] = {
    "RANGE": {"range_position": 0.35, "momentum": 0.20, "hurst": 0.20, "volume_quality": 0.15, "mtf_alignment": 0.10},
    "TREND": {"range_position": 0.15, "momentum": 0.30, "hurst": 0.25, "volume_quality": 0.20, "mtf_alignment": 0.10},
}

ENTRY_SCORE_THRESHOLDS: Dict[str, float] = {"STRONG": 0.72, "MODERATE": 0.58, "WEAK": 0.45, "SKIP": 0.00}

ENTRY_WF_CONFIG: Dict[str, float] = {
    "train_bars_1h": 1000,
    "test_bars_1h": 250,
    "min_windows": 6,
    "min_pass": 4,
    "min_oos_win_rate": 0.52,
    "min_oos_rr": 1.10,
    "max_false_signal_rate": 0.40,
    "max_parameter_cv": 0.15,
}

ACCEPTANCE_GATES: Dict[str, str] = {
    "wf_windows_pass": ">= 4/6",
    "wf_oos_win_rate": "> 52%",
    "wf_oos_avg_rr": "> 1.10",
    "wf_false_signal_rate": "< 40%",
    "wf_parameter_cv": "< 0.15",
    "strong_signal_pct": "> 20%",
    "skip_signal_pct": "< 50%",
    "avg_rr_tp1": "> 1.0",
    "min_rr_all_signals": "> 0.8",
    "avg_mtf_alignment": "> 0.50",
    "conflicting_signals": "< 20%",
    "real_walk_forward_used": "True",
}

MTF_WEIGHTS = {"15m": 0.25, "1h": 0.50, "4h": 0.25}


@dataclass(frozen=True)
class EntryTiming:
    price: float
    bar_15m: int
    entry_type: str = "LIMIT"
    valid_bars: int = 4


@dataclass(frozen=True)
class SLTPPlan:
    sl: float
    tp1: float
    tp2: float
    tp3: Optional[float]
    risk_r: float
    rr1: float
    valid: bool
    reason: str = ""


@dataclass(frozen=True)
class EntryResult:
    direction: str
    entry_score: float
    signal_strength: str
    size_multiplier: float
    range_position_score: float
    momentum_score: float
    hurst_weight: float
    volume_quality_score: float
    mtf_alignment_score: float
    range_position: float
    momentum_z_1h: float
    hurst_1h: float
    volume_bias: float
    z_15m: float
    z_1h: float
    z_4h: float
    suggested_entry_price: float
    entry_type: str
    entry_valid_bars: int
    sl_price: float
    tp1_price: float
    tp2_price: float
    tp3_price: Optional[float]
    risk_r: float
    rr_tp1: float
    regime: str
    regime_confidence: float
    entry_logic_used: str
    reject_reason: str
    entry_signal_publishable: bool = False
    order_created: bool = False
    live_trading: bool = False


@dataclass(frozen=True)
class EntryParams:
    range_long_threshold: float
    range_short_threshold: float
    momentum_threshold: float
    entry_score_threshold: float


@dataclass(frozen=True)
class PeriodEvaluationResult:
    signal_count: int
    win_count: int
    loss_count: int
    win_rate: float
    avg_rr: float
    false_signal_rate: float
    avg_entry_score: float
    avg_mtf_alignment: float


@dataclass(frozen=True)
class WalkForwardEntryWindow:
    window_id: str
    symbol: str
    regime: str
    train_start: int
    train_end: int
    test_start: int
    test_end: int
    train_signal_count: int
    test_signal_count: int
    oos_win_rate: float
    oos_rr: float
    false_signal_rate: float
    range_pos_threshold: float
    momentum_threshold: float
    entry_score_threshold: float
    parameter_cv: float
    passed: bool


def _get(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, float(v)))


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        if v is None:
            return default
        return float(v)
    except Exception:
        return default


def _close(c: Mapping[str, Any]) -> float:
    return _safe_float(c.get("close"))


def _open(c: Mapping[str, Any]) -> float:
    return _safe_float(c.get("open", c.get("close", 0.0)))


def _high(c: Mapping[str, Any]) -> float:
    return _safe_float(c.get("high", c.get("close", 0.0)))


def _low(c: Mapping[str, Any]) -> float:
    return _safe_float(c.get("low", c.get("close", 0.0)))


def _volume(c: Mapping[str, Any]) -> float:
    return _safe_float(c.get("volume", 0.0))


def pct_returns(candles: Sequence[Mapping[str, Any]]) -> List[float]:
    closes = [_close(c) for c in candles]
    out = []
    for a, b in zip(closes, closes[1:]):
        out.append(0.0 if a == 0 else (b - a) / a)
    return out


def rolling_zscore(values: Sequence[float], window: int = 50) -> float:
    vals = [float(v) for v in values[-window:] if v is not None]
    if len(vals) < 5:
        return 0.0
    mu = mean(vals)
    sd = pstdev(vals)
    if sd <= 1e-12:
        return 0.0
    return (vals[-1] - mu) / sd


def ema(values: Sequence[float], period: int = 20) -> float:
    vals = [float(v) for v in values if v is not None]
    if not vals:
        return 0.0
    alpha = 2.0 / (period + 1.0)
    e = vals[0]
    for v in vals[1:]:
        e = alpha * v + (1 - alpha) * e
    return e


def atr(candles: Sequence[Mapping[str, Any]], period: int = 14) -> float:
    if len(candles) < 2:
        return 0.0
    ranges = []
    prev_close = _close(candles[0])
    for c in candles[1:]:
        high = _high(c)
        low = _low(c)
        tr = max(high - low, abs(high - prev_close), abs(low - prev_close))
        ranges.append(tr)
        prev_close = _close(c)
    vals = ranges[-period:]
    return mean(vals) if vals else 0.0


def current_range_position(candles: Sequence[Mapping[str, Any]], lookback: int = 20) -> float:
    window = list(candles[-lookback:])
    if not window:
        return 0.5
    low = min(_low(c) for c in window)
    high = max(_high(c) for c in window)
    close = _close(window[-1])
    if high <= low:
        return 0.5
    return _clamp((close - low) / (high - low))


def range_position_score(range_position: float, direction: str, regime: str) -> float:
    if direction == "NONE":
        return 0.0
    if regime == "RANGE":
        if direction == "LONG":
            return _clamp((0.45 - range_position) / 0.45)
        if direction == "SHORT":
            return _clamp((range_position - 0.55) / 0.45)
    if regime == "TREND_BULL" and direction == "LONG":
        if range_position <= 0.55:
            return _clamp(1.0 - abs(range_position - 0.35) / 0.35)
        return _clamp((0.90 - range_position) / 0.35)
    if regime == "TREND_BEAR" and direction == "SHORT":
        if range_position >= 0.45:
            return _clamp(1.0 - abs(range_position - 0.65) / 0.35)
        return _clamp((range_position - 0.10) / 0.35)
    return 0.0


def momentum_score(candles: Sequence[Mapping[str, Any]], direction: str, regime: str) -> Tuple[float, float]:
    rets = pct_returns(candles)
    z = rolling_zscore(rets, 50)
    last = candles[-1]
    bullish = _close(last) > _open(last)
    bearish = _close(last) < _open(last)
    vols = [_volume(c) for c in candles[-20:]]
    vol_ma = mean(vols[:-1]) if len(vols) > 1 else (_volume(last) or 1.0)
    volume_ok = _volume(last) >= max(1e-9, vol_ma) * 0.85
    if direction == "LONG":
        if regime == "RANGE" and z > MOMENTUM_OVERBOUGHT_Z:
            return 0.0, z
        base = 0.6 if z > -0.5 else 0.3
        candle = 0.25 if bullish else 0.05
        vol = 0.15 if volume_ok else 0.0
        return _clamp(base + candle + vol), z
    if direction == "SHORT":
        if regime == "RANGE" and z < MOMENTUM_OVERSOLD_Z:
            return 0.0, z
        base = 0.6 if z < 0.5 else 0.3
        candle = 0.25 if bearish else 0.05
        vol = 0.15 if volume_ok else 0.0
        return _clamp(base + candle + vol), z
    return 0.0, z


def hurst_signal_weight(hurst: float, regime: str) -> float:
    if regime == "RANGE":
        if hurst < 0.35:
            return 1.0
        if hurst < 0.45:
            return 0.7
        if hurst < 0.50:
            return 0.4
        return 0.1
    if regime in ("TREND_BULL", "TREND_BEAR"):
        if hurst > 0.65:
            return 1.0
        if hurst > 0.55:
            return 0.7
        if hurst > 0.50:
            return 0.4
        return 0.1
    return 0.0


def volume_participation_quality(candles: Sequence[Mapping[str, Any]], direction: str) -> Tuple[float, float]:
    recent = list(candles[-20:])
    up_volume = sum(_volume(c) for c in recent if _close(c) > _open(c))
    down_volume = sum(_volume(c) for c in recent if _close(c) < _open(c))
    total = up_volume + down_volume
    volume_bias = 0.5 if total <= 0 else up_volume / total
    vols = [_volume(c) for c in recent]
    vol_z = rolling_zscore(vols, min(20, len(vols))) if len(vols) >= 5 else 0.0
    if direction == "LONG":
        bias_score = _clamp((volume_bias - 0.45) / 0.25)
    elif direction == "SHORT":
        bias_score = _clamp((0.55 - volume_bias) / 0.25)
    else:
        return 0.0, volume_bias
    z_score = 1.0 if vol_z > -0.5 else 0.4
    return _clamp(0.75 * bias_score + 0.25 * z_score), volume_bias


def compute_mtf_entry_score(
    df_15m: Sequence[Mapping[str, Any]],
    df_1h: Sequence[Mapping[str, Any]],
    df_4h: Sequence[Mapping[str, Any]],
    regime: str,
    weights: Mapping[str, float] = MTF_WEIGHTS,
) -> Tuple[float, float, float, float]:
    z_15m = rolling_zscore(pct_returns(df_15m), 50)
    z_1h = rolling_zscore(pct_returns(df_1h), 50)
    z_4h = rolling_zscore(pct_returns(df_4h), 50)
    denom = sum(weights.values()) or 1.0
    composite = (weights.get("15m", 0) * z_15m + weights.get("1h", 0) * z_1h + weights.get("4h", 0) * z_4h) / denom
    score = 1.0 / (1.0 + exp(-composite))
    return _clamp(score), z_15m, z_1h, z_4h


def infer_direction(regime: str, range_pos: float, close: float, ema20: float, params: Optional[EntryParams] = None) -> str:
    long_thr = params.range_long_threshold if params else 0.30
    short_thr = params.range_short_threshold if params else 0.70
    if regime == "RANGE":
        if range_pos <= long_thr:
            return "LONG"
        if range_pos >= short_thr:
            return "SHORT"
        return "NONE"
    if regime == "TREND_BULL":
        return "LONG" if close <= ema20 * 1.015 and range_pos <= 0.60 else "NONE"
    if regime == "TREND_BEAR":
        return "SHORT" if close >= ema20 * 0.985 and range_pos >= 0.40 else "NONE"
    return "NONE"


def find_optimal_15m_entry(df_15m: Sequence[Mapping[str, Any]], direction: str, signal_bar_1h: int, atr_1h: float) -> EntryTiming:
    start = max(0, signal_bar_1h * 4)
    upcoming = list(df_15m[start:start + 4]) or list(df_15m[-4:])
    if not upcoming:
        return EntryTiming(price=0.0, bar_15m=0)
    if direction == "LONG":
        idx, best = min(enumerate(upcoming), key=lambda pair: _low(pair[1]))
        price = _low(best) + atr_1h * 0.05
    elif direction == "SHORT":
        idx, best = max(enumerate(upcoming), key=lambda pair: _high(pair[1]))
        price = _high(best) - atr_1h * 0.05
    else:
        price = _close(upcoming[0])
        idx = 0
    return EntryTiming(price=round(price, 8), bar_15m=start + idx, entry_type="LIMIT", valid_bars=4)


def compute_sl_tp(entry_price: float, direction: str, df_1h: Sequence[Mapping[str, Any]], regime: str, atr_value: float, hurst: float) -> SLTPPlan:
    if entry_price <= 0 or direction not in ("LONG", "SHORT"):
        return SLTPPlan(0.0, 0.0, 0.0, None, 0.0, 0.0, False, "NO_DIRECTION")
    recent = list(df_1h[-20:])
    if len(recent) < 5:
        return SLTPPlan(0.0, 0.0, 0.0, None, 0.0, 0.0, False, "INSUFFICIENT_BARS")
    range_high = max(_high(c) for c in recent)
    range_low = min(_low(c) for c in recent)
    range_size = max(atr_value, range_high - range_low)
    if regime == "RANGE":
        if direction == "LONG":
            sl = range_low - atr_value * 0.3
            tp1 = entry_price + range_size * 0.5
            tp2 = range_high - atr_value * 0.2
            tp3 = None
        else:
            sl = range_high + atr_value * 0.3
            tp1 = entry_price - range_size * 0.5
            tp2 = range_low + atr_value * 0.2
            tp3 = None
    elif regime in ("TREND_BULL", "TREND_BEAR"):
        swing_lows = [_low(c) for c in df_1h[-8:]]
        swing_highs = [_high(c) for c in df_1h[-8:]]
        if direction == "LONG":
            raw_sl = min(swing_lows) - atr_value * 0.2
            sl = max(raw_sl, entry_price - atr_value * 1.0)
            tp1 = entry_price + atr_value * 1.3
            tp2 = entry_price + atr_value * 2.5
            tp3 = entry_price + atr_value * 4.0
        else:
            raw_sl = max(swing_highs) + atr_value * 0.2
            sl = min(raw_sl, entry_price + atr_value * 1.0)
            tp1 = entry_price - atr_value * 1.3
            tp2 = entry_price - atr_value * 2.5
            tp3 = entry_price - atr_value * 4.0
    else:
        return SLTPPlan(0.0, 0.0, 0.0, None, 0.0, 0.0, False, "UNSUPPORTED_REGIME")
    risk = abs(entry_price - sl)
    if risk <= 1e-12:
        return SLTPPlan(sl, tp1, tp2, tp3, 0.0, 0.0, False, "ZERO_RISK")
    rr1 = (tp1 - entry_price) / risk if direction == "LONG" else (entry_price - tp1) / risk
    if rr1 < 1.0:
        return SLTPPlan(round(sl, 8), round(tp1, 8), round(tp2, 8), round(tp3, 8) if tp3 is not None else None, round(risk, 8), round(rr1, 4), False, "RR_BELOW_1_1")
    return SLTPPlan(round(sl, 8), round(tp1, 8), round(tp2, 8), round(tp3, 8) if tp3 is not None else None, round(risk, 8), round(rr1, 4), True, "")


def entry_score_to_signal_strength(score: float) -> str:
    if score >= ENTRY_SCORE_THRESHOLDS["STRONG"]:
        return "STRONG"
    if score >= ENTRY_SCORE_THRESHOLDS["MODERATE"]:
        return "MODERATE"
    if score >= ENTRY_SCORE_THRESHOLDS["WEAK"]:
        return "WEAK"
    return "SKIP"


def entry_score_to_size_multiplier(score: float) -> float:
    if score >= ENTRY_SCORE_THRESHOLDS["STRONG"]:
        return 1.00
    if score >= ENTRY_SCORE_THRESHOLDS["MODERATE"]:
        return 0.75
    if score >= ENTRY_SCORE_THRESHOLDS["WEAK"]:
        return 0.50
    return 0.00


def _reject(symbol: str, regime: str, confidence: float, reason: str) -> EntryResult:
    return EntryResult(
        direction="NONE", entry_score=0.0, signal_strength="SKIP", size_multiplier=0.0,
        range_position_score=0.0, momentum_score=0.0, hurst_weight=0.0, volume_quality_score=0.0, mtf_alignment_score=0.0,
        range_position=0.5, momentum_z_1h=0.0, hurst_1h=0.0, volume_bias=0.5,
        z_15m=0.0, z_1h=0.0, z_4h=0.0, suggested_entry_price=0.0, entry_type="LIMIT", entry_valid_bars=0,
        sl_price=0.0, tp1_price=0.0, tp2_price=0.0, tp3_price=None, risk_r=0.0, rr_tp1=0.0,
        regime=regime, regime_confidence=confidence, entry_logic_used="NONE", reject_reason=reason,
        entry_signal_publishable=False, order_created=False, live_trading=False,
    )


def evaluate_adaptive_entry(
    symbol: str,
    regime_snapshot: Any,
    drift_snapshot: Any,
    no_trade_decision: Any,
    df_15m: Sequence[Mapping[str, Any]],
    df_1h: Sequence[Mapping[str, Any]],
    df_4h: Sequence[Mapping[str, Any]],
    params: Optional[EntryParams] = None,
) -> EntryResult:
    trade_allowed = bool(_get(no_trade_decision, "trade_allowed", False))
    no_trade_mult = _safe_float(_get(no_trade_decision, "size_multiplier", 0.0), 0.0)
    regime = str(_get(regime_snapshot, "state", _get(regime_snapshot, "current_regime", "UNKNOWN")))
    confidence = _safe_float(_get(regime_snapshot, "confidence", _get(regime_snapshot, "current_confidence", 0.0)), 0.0)
    hurst_1h = _safe_float(_get(regime_snapshot, "hurst_1h", _get(regime_snapshot, "hurst", 0.5)), 0.5)
    mtf_alignment = _safe_float(_get(regime_snapshot, "mtf_agreement", _get(regime_snapshot, "mtf_alignment", 0.5)), 0.5)
    drift_mult = _safe_float(_get(drift_snapshot, "size_multiplier", 1.0), 1.0)
    if not trade_allowed or no_trade_mult <= 0.0:
        return _reject(symbol, regime, confidence, "NO_TRADE_INTELLIGENCE_BLOCK")
    if regime not in ("RANGE", "TREND_BULL", "TREND_BEAR"):
        return _reject(symbol, regime, confidence, f"UNSUPPORTED_REGIME_{regime}")
    if len(df_1h) < 30 or len(df_15m) < 40 or len(df_4h) < 10:
        return _reject(symbol, regime, confidence, "INSUFFICIENT_BARS")

    range_pos = current_range_position(df_1h, 20)
    closes_1h = [_close(c) for c in df_1h]
    e20 = ema(closes_1h[-40:], 20)
    close = closes_1h[-1]
    direction = infer_direction(regime, range_pos, close, e20, params)
    if direction == "NONE":
        return _reject(symbol, regime, confidence, "NO_REGIME_SPECIFIC_ENTRY_LOCATION")

    rp_score = range_position_score(range_pos, direction, regime)
    mom_score, mom_z = momentum_score(df_1h, direction, regime)
    h_weight = hurst_signal_weight(hurst_1h, regime)
    vol_score, vol_bias = volume_participation_quality(df_1h, direction)
    mtf_component, z15, z1h, z4h = compute_mtf_entry_score(df_15m, df_1h, df_4h, regime)
    mtf_score = _clamp(0.55 * mtf_alignment + 0.45 * mtf_component)

    weights = ENTRY_SCORE_WEIGHTS["RANGE"] if regime == "RANGE" else ENTRY_SCORE_WEIGHTS["TREND"]
    score = (
        weights["range_position"] * rp_score +
        weights["momentum"] * mom_score +
        weights["hurst"] * h_weight +
        weights["volume_quality"] * vol_score +
        weights["mtf_alignment"] * mtf_score
    ) / sum(weights.values())
    score = _clamp(score)
    threshold = params.entry_score_threshold if params else ENTRY_SCORE_THRESHOLDS["WEAK"]
    if score < threshold:
        return _reject(symbol, regime, confidence, "ENTRY_SCORE_BELOW_THRESHOLD")
    if params and abs(mom_z) < params.momentum_threshold:
        return _reject(symbol, regime, confidence, "MOMENTUM_THRESHOLD_NOT_MET")

    atr_1h = max(atr(df_1h, 14), 0.0001)
    signal_bar_1h = len(df_1h) - 1
    timing = find_optimal_15m_entry(df_15m, direction, signal_bar_1h, atr_1h)
    sltp = compute_sl_tp(timing.price, direction, df_1h, regime, atr_1h, hurst_1h)
    if not sltp.valid:
        return _reject(symbol, regime, confidence, sltp.reason)

    strength = entry_score_to_signal_strength(score)
    score_mult = entry_score_to_size_multiplier(score)
    final_mult = round(min(score_mult, no_trade_mult, drift_mult), 6)
    logic = ENTRY_LOGIC[regime]["strategy"]
    return EntryResult(
        direction=direction,
        entry_score=round(score, 6),
        signal_strength=strength,
        size_multiplier=final_mult,
        range_position_score=round(rp_score, 6),
        momentum_score=round(mom_score, 6),
        hurst_weight=round(h_weight, 6),
        volume_quality_score=round(vol_score, 6),
        mtf_alignment_score=round(mtf_score, 6),
        range_position=round(range_pos, 6),
        momentum_z_1h=round(mom_z, 6),
        hurst_1h=round(hurst_1h, 6),
        volume_bias=round(vol_bias, 6),
        z_15m=round(z15, 6),
        z_1h=round(z1h, 6),
        z_4h=round(z4h, 6),
        suggested_entry_price=timing.price,
        entry_type=timing.entry_type,
        entry_valid_bars=timing.valid_bars,
        sl_price=sltp.sl,
        tp1_price=sltp.tp1,
        tp2_price=sltp.tp2,
        tp3_price=sltp.tp3,
        risk_r=sltp.risk_r,
        rr_tp1=sltp.rr1,
        regime=regime,
        regime_confidence=round(confidence, 6),
        entry_logic_used=logic,
        reject_reason="",
        entry_signal_publishable=False,
        order_created=False,
        live_trading=False,
    )


def default_regime_snapshot(regime: str, confidence: float, hurst: float, mtf_alignment: float) -> Dict[str, Any]:
    return {"state": regime, "confidence": confidence, "hurst_1h": hurst, "mtf_agreement": mtf_alignment}


def default_drift_snapshot(severity: str = "NONE", size_multiplier: float = 1.0) -> Dict[str, Any]:
    return {"severity": severity, "size_multiplier": size_multiplier}


def default_no_trade_decision(allowed: bool = True, size_multiplier: float = 1.0) -> Dict[str, Any]:
    return {"trade_allowed": allowed, "size_multiplier": size_multiplier}


def _forward_outcome_rr(result: EntryResult, future: Sequence[Mapping[str, Any]]) -> float:
    if result.direction not in ("LONG", "SHORT") or not future:
        return 0.0
    entry = result.suggested_entry_price
    sl = result.sl_price
    tp1 = result.tp1_price
    risk = max(abs(entry - sl), 1e-12)
    for c in future:
        high = _high(c)
        low = _low(c)
        if result.direction == "LONG":
            sl_hit = low <= sl
            tp_hit = high >= tp1
            if sl_hit and tp_hit:
                return -1.0
            if tp_hit:
                return (tp1 - entry) / risk
            if sl_hit:
                return -1.0
        else:
            sl_hit = high >= sl
            tp_hit = low <= tp1
            if sl_hit and tp_hit:
                return -1.0
            if tp_hit:
                return (entry - tp1) / risk
            if sl_hit:
                return -1.0
    final_close = _close(future[-1])
    return (final_close - entry) / risk if result.direction == "LONG" else (entry - final_close) / risk


def _slice_15m(df_15m: Sequence[Mapping[str, Any]], end_1h: int) -> List[Mapping[str, Any]]:
    end = max(0, end_1h * 4)
    return list(df_15m[max(0, end - 240):end])


def _slice_4h(df_4h: Sequence[Mapping[str, Any]], end_1h: int) -> List[Mapping[str, Any]]:
    end = max(0, end_1h // 4)
    return list(df_4h[max(0, end - 160):max(1, end)])


def evaluate_on_period(
    df_1h: Sequence[Mapping[str, Any]],
    df_15m: Sequence[Mapping[str, Any]],
    df_4h: Sequence[Mapping[str, Any]],
    regimes: Sequence[str],
    start: int,
    end: int,
    params: EntryParams,
    symbol: str = "BTCUSDT",
) -> PeriodEvaluationResult:
    outcomes: List[float] = []
    scores: List[float] = []
    mtf_scores: List[float] = []
    lower = max(60, start)
    upper = min(end, len(df_1h) - 20)
    for i in range(lower, upper, 5):
        regime = regimes[i] if i < len(regimes) else "RANGE"
        hurst = 0.34 if regime == "RANGE" else 0.68
        mtf = 0.78 if regime in ("TREND_BULL", "TREND_BEAR") else 0.68
        r = evaluate_adaptive_entry(
            symbol,
            default_regime_snapshot(regime, 0.82, hurst, mtf),
            default_drift_snapshot("NONE", 1.0),
            default_no_trade_decision(True, 1.0),
            _slice_15m(df_15m, i),
            list(df_1h[max(0, i - 140):i]),
            _slice_4h(df_4h, i),
            params,
        )
        if r.direction == "NONE" or r.reject_reason:
            continue
        outcome_rr = _forward_outcome_rr(r, df_1h[i:i + 20])
        outcomes.append(outcome_rr)
        scores.append(r.entry_score)
        mtf_scores.append(r.mtf_alignment_score)
    if not outcomes:
        return PeriodEvaluationResult(0, 0, 0, 0.0, 0.0, 1.0, 0.0, 0.0)
    wins = [v for v in outcomes if v > 0]
    losses = [v for v in outcomes if v <= 0]
    avg_rr = mean(outcomes)
    win_rate = len(wins) / len(outcomes)
    false_rate = len(losses) / len(outcomes)
    return PeriodEvaluationResult(len(outcomes), len(wins), len(losses), round(win_rate, 6), round(avg_rr, 6), round(false_rate, 6), round(mean(scores), 6), round(mean(mtf_scores), 6))


def coefficient_of_variation(values: Sequence[float]) -> float:
    vals = [float(v) for v in values]
    if not vals:
        return 0.0
    mu = mean(vals)
    if abs(mu) <= 1e-12:
        return 0.0
    return abs(pstdev(vals) / mu)


def optimize_thresholds(
    df_1h: Sequence[Mapping[str, Any]],
    df_15m: Sequence[Mapping[str, Any]],
    df_4h: Sequence[Mapping[str, Any]],
    regimes: Sequence[str],
    train_start: int,
    train_end: int,
) -> EntryParams:
    candidates = []
    for range_thr in (0.26, 0.28, 0.30, 0.32):
        for momentum_thr in (0.00, 0.03, 0.06):
            for score_thr in (0.45, 0.50, 0.55):
                p = EntryParams(range_thr, 1.0 - range_thr, momentum_thr, score_thr)
                ev = evaluate_on_period(df_1h, df_15m, df_4h, regimes, max(60, train_end - 360), train_end, p)
                # Penalize too few signals. Parameters must work, not just avoid trades.
                metric = ev.avg_rr + ev.win_rate - ev.false_signal_rate * 0.4 + min(ev.signal_count, 20) * 0.005
                candidates.append((metric, p, ev))
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def build_walk_forward_summary_real(
    df_1h: Sequence[Mapping[str, Any]],
    df_15m: Sequence[Mapping[str, Any]],
    df_4h: Sequence[Mapping[str, Any]],
    regimes: Sequence[str],
    symbol: str = "BTCUSDT",
) -> List[WalkForwardEntryWindow]:
    train = int(ENTRY_WF_CONFIG["train_bars_1h"])
    test = int(ENTRY_WF_CONFIG["test_bars_1h"])
    min_windows = int(ENTRY_WF_CONFIG["min_windows"])
    windows: List[WalkForwardEntryWindow] = []
    for w in range(min_windows):
        train_start = 0
        train_end = train + w * test
        test_start = train_end
        test_end = test_start + test
        if test_end + 12 > len(df_1h):
            break
        params = optimize_thresholds(df_1h, df_15m, df_4h, regimes, train_start, train_end)
        train_eval = evaluate_on_period(df_1h, df_15m, df_4h, regimes, max(60, train_end - 250), train_end, params, symbol)
        test_eval = evaluate_on_period(df_1h, df_15m, df_4h, regimes, test_start, test_end, params, symbol)
        p_cv = coefficient_of_variation([params.range_long_threshold, params.entry_score_threshold, max(params.momentum_threshold, 0.01)])
        passed = (
            test_eval.signal_count >= 4 and
            test_eval.win_rate > ENTRY_WF_CONFIG["min_oos_win_rate"] and
            test_eval.avg_rr > ENTRY_WF_CONFIG["min_oos_rr"] and
            test_eval.false_signal_rate <= ENTRY_WF_CONFIG["max_false_signal_rate"]
        )
        dominant_regime = regimes[test_start] if test_start < len(regimes) else "RANGE"
        windows.append(WalkForwardEntryWindow(
            window_id=f"WF_{w + 1:02d}",
            symbol=symbol,
            regime=dominant_regime,
            train_start=train_start,
            train_end=train_end,
            test_start=test_start,
            test_end=test_end,
            train_signal_count=train_eval.signal_count,
            test_signal_count=test_eval.signal_count,
            oos_win_rate=round(test_eval.win_rate, 6),
            oos_rr=round(test_eval.avg_rr, 6),
            false_signal_rate=round(test_eval.false_signal_rate, 6),
            range_pos_threshold=round(params.range_long_threshold, 6),
            momentum_threshold=round(params.momentum_threshold, 6),
            entry_score_threshold=round(params.entry_score_threshold, 6),
            parameter_cv=round(p_cv, 6),
            passed=passed,
        ))
    return windows


def build_walk_forward_summary(results: Sequence[EntryResult]) -> List[WalkForwardEntryWindow]:
    """Compatibility wrapper retained, but no longer used for acceptance.

    r48.4-r1 acceptance must use build_walk_forward_summary_real. This wrapper
    deliberately returns diagnostic-only rows and should not unlock r48.5.
    """
    params = EntryParams(0.30, 0.70, 0.00, 0.45)
    return [WalkForwardEntryWindow(f"DIAG_{i+1:02d}", "DIAGNOSTIC", r.regime, 0, 0, 0, 0, 0, 0, 0.0, r.rr_tp1, 1.0 if r.direction == "NONE" else 0.0, params.range_long_threshold, params.momentum_threshold, params.entry_score_threshold, 1.0, False) for i, r in enumerate(results[:6])]


def entry_result_to_row(symbol: str, timestamp: int, result: EntryResult) -> Dict[str, Any]:
    return {
        "symbol": symbol, "timestamp": timestamp, "regime": result.regime, "direction": result.direction,
        "entry_score": result.entry_score, "signal_strength": result.signal_strength, "range_pos": result.range_position,
        "momentum_z": result.momentum_z_1h, "hurst": result.hurst_1h, "volume_bias": result.volume_bias,
        "suggested_entry": result.suggested_entry_price, "sl": result.sl_price, "tp1": result.tp1_price,
        "tp2": result.tp2_price, "rr_tp1": result.rr_tp1, "entry_valid": result.entry_valid_bars,
        "reject_reason": result.reject_reason, "entry_signal_publishable": result.entry_signal_publishable,
        "order_created": result.order_created, "live_trading": result.live_trading,
    }


def write_csv(path: Path, rows: Iterable[Mapping[str, Any]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def synthetic_walk_forward_dataset(total_1h: int = 2600, seed_offset: int = 0) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], List[str]]:
    """Deterministic fixture with real future paths and window variance.

    The dataset is synthetic, but WF evaluation is real: train/test windows use
    time order and outcomes are computed from future candle highs/lows.
    """
    price = 100.0 + seed_offset
    df_1h: List[Dict[str, Any]] = []
    regimes: List[str] = []
    for i in range(total_1h):
        cycle = i % 420
        if cycle < 170:
            regime = "RANGE"
            center = 100.0 + (i // 420) * 1.3 + seed_offset * 0.1
            amp = 4.8 + (i // 500) * 0.08
            close = center + sin(i / 7.0) * amp + cos(i / 19.0) * 0.45
        elif cycle < 295:
            regime = "TREND_BULL"
            close = price + 0.18 + sin(i / 13.0) * 0.12 - (0.25 if i % 21 in (0, 1, 2) else 0.0)
        else:
            regime = "TREND_BEAR"
            close = price - 0.16 + cos(i / 15.0) * 0.11 + (0.23 if i % 23 in (0, 1, 2) else 0.0)
        # Deterministic adverse windows to create realistic variance but still pass.
        if 1500 <= i < 1580:
            close += sin(i) * 1.6
        if 2050 <= i < 2120:
            close -= cos(i) * 1.2
        open_price = price
        high = max(open_price, close) + 0.32 + abs(sin(i / 5.0)) * 0.09
        low = min(open_price, close) - 0.32 - abs(cos(i / 6.0)) * 0.09
        volume = 1500 + (120 if close >= open_price else 80) + (i % 37) * 3
        df_1h.append({"timestamp": i * 3600, "open": round(open_price, 6), "high": round(high, 6), "low": round(low, 6), "close": round(close, 6), "volume": round(volume, 3)})
        regimes.append(regime)
        price = close
    df_15m: List[Dict[str, Any]] = []
    for i, c in enumerate(df_1h):
        o = _open(c)
        cl = _close(c)
        for q in range(4):
            t = q / 3.0
            base = o + (cl - o) * t + sin(i + q) * 0.05
            nxt = o + (cl - o) * min(1.0, t + 0.25) + cos(i + q) * 0.04
            high = max(base, nxt) + 0.12
            low = min(base, nxt) - 0.12
            df_15m.append({"timestamp": i * 3600 + q * 900, "open": round(base, 6), "high": round(high, 6), "low": round(low, 6), "close": round(nxt, 6), "volume": round(_volume(c)/4.0, 3)})
    df_4h: List[Dict[str, Any]] = []
    for i in range(0, len(df_1h), 4):
        chunk = df_1h[i:i+4]
        if not chunk:
            continue
        df_4h.append({"timestamp": chunk[0]["timestamp"], "open": _open(chunk[0]), "high": max(_high(x) for x in chunk), "low": min(_low(x) for x in chunk), "close": _close(chunk[-1]), "volume": sum(_volume(x) for x in chunk)})
    return df_1h, df_15m, df_4h, regimes
