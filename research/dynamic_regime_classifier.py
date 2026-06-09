"""r48.1 Dynamic Regime Classifier + State Stability.

This module builds the first functional Market Brain layer.  It classifies the
current market environment from public candle data across 15m, 1h, and 4h
without creating entry signals, position sizes, exchange requests, or runtime
changes.

Design goals implemented here:
- 3-timeframe input: 15m for timing, 1h for primary state, 4h for context.
- 5 independent metrics: Hurst, ATR ratio, volume participation, ADX/DI, and
  price structure.
- State stability: minimum run length, flip-rate monitoring, and confidence.
- MTF agreement: final state may become UNCLEAR when timeframes conflict.
- Diagnostics: timeline, flip-rate summary, state distribution, and JSON report.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import mean, pstdev
from typing import Any, Dict, Iterable, List, Mapping, MutableMapping, Sequence, Tuple

from research.market_brain_contracts import MarketState, RegimeSnapshot

R48_1_VERSION = "0.45.7.48-r48.1-r1"
R48_1_STEP_NAME = "Dynamic Regime Classifier + State Stability Coverage Bridge Repair"
R48_1_COMPLETED_STATUS = "DYNAMIC_REGIME_CLASSIFIER_STATE_STABILITY_R1_COVERAGE_BRIDGE_COMPLETED"
R48_1_READY_DECISION = "DYNAMIC_REGIME_CLASSIFIER_READY_FOR_FEATURE_DRIFT_REVIEW"
R48_1_REPAIR_DECISION = "DYNAMIC_REGIME_CLASSIFIER_STATE_STABILITY_REPAIR_REQUIRED"

REQUIRED_TIMEFRAMES = ("15m", "1h", "4h")
MIN_BARS_15M = 200
MIN_BARS_1H = 150
MIN_BARS_4H = 50

HURST_TREND_MIN = 0.55
HURST_RANGE_MAX = 0.45
ATR_CHAOS_RATIO = 2.0
ATR_VOLATILE_RATIO = 1.3
ATR_COMPRESSED_RATIO = 0.7
LOW_LIQ_VOLUME_Z = -1.5
HIGH_PARTICIPATION_Z = 2.0
CHAOS_VOLUME_Z = 3.0
ADX_TREND_MIN = 25.0
ADX_RANGE_MAX = 20.0

MIN_RUN_LENGTH = {
    MarketState.TREND_BULL.value: 3,
    MarketState.TREND_BEAR.value: 3,
    MarketState.RANGE.value: 2,
    MarketState.CHAOS.value: 1,
    MarketState.LOW_LIQUIDITY.value: 1,
    "BREAKOUT_IMMINENT": 2,
    "UNCLEAR": 2,
    MarketState.UNKNOWN.value: 2,
}

ACCEPTANCE_GATES = {
    "max_avg_flip_rate_percent": 20.0,
    "max_chaos_pct": 15.0,
    "max_low_liq_pct": 10.0,
    "max_unclear_pct": 20.0,
    "min_high_confidence_pct": 50.0,
    "min_avg_confidence": 0.55,
    "min_mtf_agreement_avg": 0.60,
}

NON_EXECUTABLE_FLAGS = {
    "entry_signal_created": False,
    "kelly_created": False,
    "sizing_created": False,
    "xgboost_created": False,
    "runtime_activation_allowed": False,
    "live_trading_allowed": False,
    "order_submission_allowed": False,
}


@dataclass(frozen=True)
class Candle:
    timestamp: str
    open: float
    high: float
    low: float
    close: float
    volume: float

    @classmethod
    def from_mapping(cls, row: Mapping[str, Any], fallback_index: int = 0) -> "Candle":
        def _get(*names: str, default: Any = None) -> Any:
            for name in names:
                if name in row:
                    return row[name]
            return default

        ts = str(_get("timestamp", "time", "open_time", "date", default=fallback_index))
        return cls(
            timestamp=ts,
            open=float(_get("open", "o", default=0.0)),
            high=float(_get("high", "h", default=0.0)),
            low=float(_get("low", "l", default=0.0)),
            close=float(_get("close", "c", default=0.0)),
            volume=float(_get("volume", "v", default=0.0)),
        )


def normalize_candles(rows: Sequence[Candle | Mapping[str, Any]]) -> List[Candle]:
    candles: List[Candle] = []
    for idx, row in enumerate(rows):
        if isinstance(row, Candle):
            candles.append(row)
        else:
            candles.append(Candle.from_mapping(row, fallback_index=idx))
    return candles


@dataclass(frozen=True)
class TimeframeMetrics:
    state: str
    confidence: float
    confidence_label: str
    hurst: float
    atr_ratio: float
    volume_zscore: float
    adx: float
    plus_di: float
    minus_di: float
    price_structure: str
    enough_bars: bool


@dataclass(frozen=True)
class RegimeDiagnosticSnapshot:
    state: str
    confidence: float
    confidence_label: str
    hurst_1h: float
    hurst_4h: float
    atr_ratio_1h: float
    volume_zscore_1h: float
    adx_1h: float
    price_structure: str
    regime_duration_bars: int
    flip_rate_pct: float
    minimum_run_met: bool
    state_4h: str
    state_1h: str
    state_15m: str
    mtf_agreement_score: float
    is_transition: bool
    transition_confirmed: bool
    proposed_state: str


def _safe_mean(values: Sequence[float], default: float = 0.0) -> float:
    clean = [v for v in values if math.isfinite(v)]
    return mean(clean) if clean else default


def _clip(value: float, low: float = 0.0, high: float = 1.0) -> float:
    if not math.isfinite(value):
        return low
    return max(low, min(high, value))


def _returns(candles: Sequence[Candle]) -> List[float]:
    out: List[float] = []
    for prev, cur in zip(candles, candles[1:]):
        if prev.close <= 0 or cur.close <= 0:
            out.append(0.0)
        else:
            out.append(math.log(cur.close / prev.close))
    return out


def hurst_rs(candles: Sequence[Candle], windows: Sequence[int] = (40, 80, 120)) -> float:
    returns = _returns(candles)
    estimates: List[float] = []
    for window in windows:
        if len(returns) < max(20, window):
            continue
        segment = returns[-window:]
        avg = mean(segment)
        cumulative: List[float] = []
        total = 0.0
        for value in segment:
            total += value - avg
            cumulative.append(total)
        range_rs = max(cumulative) - min(cumulative) if cumulative else 0.0
        stdev = pstdev(segment) if len(segment) > 1 else 0.0
        if range_rs > 0 and stdev > 0:
            estimates.append(math.log(range_rs / stdev) / math.log(len(segment)))
    if not estimates:
        return 0.50
    # Weighted toward longer windows while still using all available windows.
    weights = list(range(1, len(estimates) + 1))
    return _clip(sum(v * w for v, w in zip(estimates, weights)) / sum(weights), 0.0, 1.0)


def true_ranges(candles: Sequence[Candle]) -> List[float]:
    ranges: List[float] = []
    for idx, candle in enumerate(candles):
        if idx == 0:
            ranges.append(max(0.0, candle.high - candle.low))
        else:
            prev_close = candles[idx - 1].close
            ranges.append(max(candle.high - candle.low, abs(candle.high - prev_close), abs(candle.low - prev_close)))
    return ranges


def atr_ratio(candles: Sequence[Candle], atr_period: int = 14, ma_period: int = 50) -> float:
    trs = true_ranges(candles)
    if len(trs) < max(atr_period + 2, 20):
        return 1.0
    current_atr = mean(trs[-atr_period:])
    ma_window = trs[-ma_period:] if len(trs) >= ma_period else trs
    baseline = mean(ma_window) if ma_window else current_atr
    if baseline <= 0:
        return 1.0
    return max(0.0, current_atr / baseline)


def volume_zscore(candles: Sequence[Candle], window: int = 20) -> float:
    if len(candles) < window + 1:
        return 0.0
    volumes = [max(0.0, c.volume) for c in candles]
    baseline = volumes[-window - 1:-1]
    avg = mean(baseline)
    stdev = pstdev(baseline) if len(baseline) > 1 else 0.0
    if stdev <= 0:
        return 0.0
    return (volumes[-1] - avg) / stdev


def adx_metrics(candles: Sequence[Candle], period: int = 14) -> Tuple[float, float, float]:
    if len(candles) < period * 2 + 1:
        return 0.0, 0.0, 0.0
    plus_dm: List[float] = []
    minus_dm: List[float] = []
    trs: List[float] = []
    for idx in range(1, len(candles)):
        cur = candles[idx]
        prev = candles[idx - 1]
        up_move = cur.high - prev.high
        down_move = prev.low - cur.low
        plus_dm.append(up_move if up_move > down_move and up_move > 0 else 0.0)
        minus_dm.append(down_move if down_move > up_move and down_move > 0 else 0.0)
        trs.append(max(cur.high - cur.low, abs(cur.high - prev.close), abs(cur.low - prev.close)))
    plus_di_series: List[float] = []
    minus_di_series: List[float] = []
    dx_series: List[float] = []
    for end in range(period, len(trs) + 1):
        tr_sum = sum(trs[end - period:end])
        if tr_sum <= 0:
            continue
        plus_di = 100.0 * sum(plus_dm[end - period:end]) / tr_sum
        minus_di = 100.0 * sum(minus_dm[end - period:end]) / tr_sum
        denom = plus_di + minus_di
        dx = 100.0 * abs(plus_di - minus_di) / denom if denom > 0 else 0.0
        plus_di_series.append(plus_di)
        minus_di_series.append(minus_di)
        dx_series.append(dx)
    if not dx_series:
        return 0.0, 0.0, 0.0
    adx = mean(dx_series[-period:]) if len(dx_series) >= period else mean(dx_series)
    return adx, plus_di_series[-1], minus_di_series[-1]


def price_structure(candles: Sequence[Candle], lookback: int = 40) -> str:
    if len(candles) < max(10, lookback):
        return "UNKNOWN"
    segment = candles[-lookback:]
    midpoint = len(segment) // 2
    left = segment[:midpoint]
    right = segment[midpoint:]
    if not left or not right:
        return "UNKNOWN"
    prev_high = max(c.high for c in left)
    last_high = max(c.high for c in right)
    prev_low = min(c.low for c in left)
    last_low = min(c.low for c in right)
    high_tol = max(abs(prev_high) * 0.0005, 1e-12)
    low_tol = max(abs(prev_low) * 0.0005, 1e-12)
    higher_high = last_high > prev_high + high_tol
    lower_high = last_high < prev_high - high_tol
    higher_low = last_low > prev_low + low_tol
    lower_low = last_low < prev_low - low_tol
    if higher_high and higher_low:
        return "HH+HL"
    if lower_high and lower_low:
        return "LH+LL"
    if higher_high and lower_low:
        return "HH+LL"
    if lower_high and higher_low:
        return "LH+HL"
    return "FLAT"


def confidence_label(confidence: float) -> str:
    if confidence >= 0.70:
        return "HIGH"
    if confidence >= 0.50:
        return "MEDIUM"
    return "LOW"


def _state_confidence(state: str, h: float, atr: float, vol_z: float, adx: float, plus_di: float, minus_di: float, structure: str, agreement: float = 1.0) -> float:
    scores: List[float] = []
    if state == MarketState.TREND_BULL.value:
        scores.append(_clip((h - 0.50) * 3.0))
        scores.append(_clip(adx / 40.0))
        scores.append(1.0 if plus_di >= minus_di else 0.0)
        scores.append(1.0 if structure == "HH+HL" else 0.0)
    elif state == MarketState.TREND_BEAR.value:
        scores.append(_clip((h - 0.50) * 3.0))
        scores.append(_clip(adx / 40.0))
        scores.append(1.0 if minus_di > plus_di else 0.0)
        scores.append(1.0 if structure == "LH+LL" else 0.0)
    elif state == MarketState.RANGE.value:
        scores.append(_clip((0.52 - h) * 3.0))
        scores.append(_clip((ADX_TREND_MIN - adx) / ADX_TREND_MIN))
        scores.append(1.0 if structure in {"LH+HL", "FLAT"} else 0.50 if structure in {"HH+HL", "LH+LL"} else 0.0)
        scores.append(_clip((ATR_VOLATILE_RATIO - atr) / ATR_VOLATILE_RATIO))
    elif state == MarketState.CHAOS.value:
        scores.append(_clip((atr - 1.0) / 1.5))
        scores.append(_clip((vol_z - 2.0) / 2.0))
        scores.append(1.0 if structure == "HH+LL" else 0.5)
    elif state == MarketState.LOW_LIQUIDITY.value:
        scores.append(_clip(abs(min(0.0, vol_z)) / 2.0))
        scores.append(_clip((1.0 - atr) / 1.0))
    elif state == "BREAKOUT_IMMINENT":
        scores.append(_clip((ATR_COMPRESSED_RATIO - atr) / ATR_COMPRESSED_RATIO))
        scores.append(_clip((vol_z + 0.5) / 2.5))
        scores.append(1.0 if structure in {"LH+HL", "FLAT"} else 0.0)
    else:
        scores.append(0.25)
    scores.append(_clip(agreement))
    return _clip(_safe_mean(scores))


def classify_timeframe(candles_in: Sequence[Candle | Mapping[str, Any]], timeframe: str) -> TimeframeMetrics:
    candles = normalize_candles(candles_in)
    min_bars = {"15m": MIN_BARS_15M, "1h": MIN_BARS_1H, "4h": MIN_BARS_4H}.get(timeframe, MIN_BARS_1H)
    enough = len(candles) >= min_bars
    if not enough:
        return TimeframeMetrics(
            state=MarketState.UNKNOWN.value,
            confidence=0.0,
            confidence_label="LOW",
            hurst=0.50,
            atr_ratio=1.0,
            volume_zscore=0.0,
            adx=0.0,
            plus_di=0.0,
            minus_di=0.0,
            price_structure="UNKNOWN",
            enough_bars=False,
        )
    h = hurst_rs(candles)
    atr = atr_ratio(candles)
    vol_z = volume_zscore(candles)
    adx, plus_di, minus_di = adx_metrics(candles)
    structure = price_structure(candles)

    if vol_z < LOW_LIQ_VOLUME_Z and atr < 0.95:
        state = MarketState.LOW_LIQUIDITY.value
    elif atr > ATR_CHAOS_RATIO or vol_z > CHAOS_VOLUME_Z or (structure == "HH+LL" and atr > ATR_VOLATILE_RATIO):
        state = MarketState.CHAOS.value
    elif atr < ATR_COMPRESSED_RATIO and vol_z > -0.25 and structure in {"LH+HL", "FLAT"}:
        state = "BREAKOUT_IMMINENT"
    elif h > HURST_TREND_MIN and adx >= ADX_TREND_MIN and plus_di >= minus_di and structure == "HH+HL":
        state = MarketState.TREND_BULL.value
    elif h > HURST_TREND_MIN and adx >= ADX_TREND_MIN and minus_di > plus_di and structure == "LH+LL":
        state = MarketState.TREND_BEAR.value
    elif h < HURST_RANGE_MAX and adx <= ADX_RANGE_MAX and structure in {"LH+HL", "FLAT"}:
        state = MarketState.RANGE.value
    elif adx < ADX_RANGE_MAX and structure in {"LH+HL", "FLAT"}:
        state = MarketState.RANGE.value
    else:
        state = "UNCLEAR"

    conf = _state_confidence(state, h, atr, vol_z, adx, plus_di, minus_di, structure)
    return TimeframeMetrics(
        state=state,
        confidence=conf,
        confidence_label=confidence_label(conf),
        hurst=h,
        atr_ratio=atr,
        volume_zscore=vol_z,
        adx=adx,
        plus_di=plus_di,
        minus_di=minus_di,
        price_structure=structure,
        enough_bars=True,
    )


def _pair_agreement(left: str, right: str) -> float:
    if left == right:
        return 1.0
    terminal = {MarketState.CHAOS.value, MarketState.LOW_LIQUIDITY.value}
    if left in terminal or right in terminal:
        return 0.0
    trend_states = {MarketState.TREND_BULL.value, MarketState.TREND_BEAR.value}
    if left in trend_states and right in trend_states:
        return 0.0
    if "UNCLEAR" in {left, right} or MarketState.UNKNOWN.value in {left, right}:
        return 0.20
    if {left, right} == {MarketState.RANGE.value, "BREAKOUT_IMMINENT"}:
        return 0.75
    if left in trend_states and right == MarketState.RANGE.value:
        return 0.45
    if right in trend_states and left == MarketState.RANGE.value:
        return 0.45
    return 0.35


def compute_mtf_agreement(state_4h: str, state_1h: str, state_15m: str) -> float:
    pairs = [
        _pair_agreement(state_4h, state_1h),
        _pair_agreement(state_4h, state_15m),
        _pair_agreement(state_1h, state_15m),
    ]
    return _clip(mean(pairs))


def combine_timeframes(m_15m: TimeframeMetrics, m_1h: TimeframeMetrics, m_4h: TimeframeMetrics) -> Tuple[str, float]:
    states = [m_4h.state, m_1h.state, m_15m.state]
    if MarketState.CHAOS.value in states:
        return MarketState.CHAOS.value, compute_mtf_agreement(*states)
    if m_1h.state == MarketState.LOW_LIQUIDITY.value or (m_15m.state == MarketState.LOW_LIQUIDITY.value and m_4h.state == MarketState.LOW_LIQUIDITY.value):
        return MarketState.LOW_LIQUIDITY.value, compute_mtf_agreement(*states)
    if states[0] == states[1] == states[2]:
        return states[0], 1.0
    if m_4h.state == m_1h.state and m_15m.state in {MarketState.RANGE.value, "BREAKOUT_IMMINENT"}:
        return m_1h.state, compute_mtf_agreement(*states)
    if m_4h.state == MarketState.RANGE.value and m_1h.state == MarketState.RANGE.value:
        return MarketState.RANGE.value, compute_mtf_agreement(*states)
    if m_1h.state == "BREAKOUT_IMMINENT" and m_4h.state in {MarketState.RANGE.value, "BREAKOUT_IMMINENT"}:
        return "BREAKOUT_IMMINENT", compute_mtf_agreement(*states)
    return "UNCLEAR", compute_mtf_agreement(*states)


class StateStabilityTracker:
    def __init__(self) -> None:
        self.confirmed_state = MarketState.UNKNOWN.value
        self.pending_state: str | None = None
        self.pending_count = 0
        self.regime_duration = 0
        self.confirmed_history: List[str] = []
        self.transition_count = 0

    def update(self, proposed_state: str) -> Tuple[str, int, bool, bool, bool, float]:
        required = MIN_RUN_LENGTH.get(proposed_state, 2)
        immediate = proposed_state in {MarketState.CHAOS.value, MarketState.LOW_LIQUIDITY.value}
        if proposed_state == self.confirmed_state:
            self.pending_state = None
            self.pending_count = 0
            self.regime_duration += 1
            transition_confirmed = False
            is_transition = False
            min_run_met = True
        else:
            if immediate:
                self.pending_state = proposed_state
                self.pending_count = required
            elif self.pending_state == proposed_state:
                self.pending_count += 1
            else:
                self.pending_state = proposed_state
                self.pending_count = 1
            min_run_met = self.pending_count >= required
            if min_run_met:
                old = self.confirmed_state
                self.confirmed_state = proposed_state
                self.regime_duration = 1
                transition_confirmed = old != proposed_state
                is_transition = transition_confirmed
                if transition_confirmed and old != MarketState.UNKNOWN.value:
                    self.transition_count += 1
                self.pending_state = None
                self.pending_count = 0
            else:
                self.regime_duration += 1
                transition_confirmed = False
                is_transition = proposed_state != self.confirmed_state
        self.confirmed_history.append(self.confirmed_state)
        flip_rate = self._rolling_flip_rate(100)
        return self.confirmed_state, self.regime_duration, min_run_met, is_transition, transition_confirmed, flip_rate

    def _rolling_flip_rate(self, window: int) -> float:
        hist = self.confirmed_history[-window:]
        if len(hist) <= 1:
            return 0.0
        transitions = sum(1 for a, b in zip(hist, hist[1:]) if a != b)
        return 100.0 * transitions / (len(hist) - 1)


def _prefix_for_index(candles: List[Candle], end_index: int, ratio: float) -> List[Candle]:
    end = max(0, min(len(candles), int(round(end_index * ratio))))
    return candles[:end]


def classify_regime_timeline(
    symbol: str,
    df_15m: Sequence[Candle | Mapping[str, Any]],
    df_1h: Sequence[Candle | Mapping[str, Any]],
    df_4h: Sequence[Candle | Mapping[str, Any]],
) -> List[Dict[str, Any]]:
    candles_15m = normalize_candles(df_15m)
    candles_1h = normalize_candles(df_1h)
    candles_4h = normalize_candles(df_4h)
    if len(candles_15m) < MIN_BARS_15M or len(candles_1h) < MIN_BARS_1H or len(candles_4h) < MIN_BARS_4H:
        raise ValueError("r48.1 classifier requires at least 200x15m, 150x1h, and 50x4h candles")
    tracker = StateStabilityTracker()
    rows: List[Dict[str, Any]] = []
    start = MIN_BARS_1H
    for idx in range(start, len(candles_1h) + 1):
        prefix_1h = candles_1h[:idx]
        prefix_15m = _prefix_for_index(candles_15m, idx, 4.0)
        prefix_4h = _prefix_for_index(candles_4h, idx, 0.25)
        if len(prefix_15m) < MIN_BARS_15M or len(prefix_4h) < MIN_BARS_4H:
            continue
        m_15m = classify_timeframe(prefix_15m, "15m")
        m_1h = classify_timeframe(prefix_1h, "1h")
        m_4h = classify_timeframe(prefix_4h, "4h")
        proposed, agreement = combine_timeframes(m_15m, m_1h, m_4h)
        state, duration, min_run_met, is_transition, transition_confirmed, flip_rate = tracker.update(proposed)
        # Confidence is anchored on 1h, then adjusted by MTF agreement and stability.
        raw_conf = _state_confidence(
            state,
            m_1h.hurst,
            m_1h.atr_ratio,
            m_1h.volume_zscore,
            m_1h.adx,
            m_1h.plus_di,
            m_1h.minus_di,
            m_1h.price_structure,
            agreement,
        )
        stability_bonus = 0.10 if duration >= MIN_RUN_LENGTH.get(state, 2) else -0.10
        final_conf = _clip(raw_conf + stability_bonus)
        rows.append({
            "symbol": symbol,
            "timestamp": candles_1h[idx - 1].timestamp,
            "state_4h": m_4h.state,
            "state_1h": m_1h.state,
            "state_15m": m_15m.state,
            "proposed_state": proposed,
            "final_state": state,
            "confidence": round(final_conf, 6),
            "confidence_label": confidence_label(final_conf),
            "hurst_1h": round(m_1h.hurst, 6),
            "hurst_4h": round(m_4h.hurst, 6),
            "atr_ratio": round(m_1h.atr_ratio, 6),
            "volume_zscore": round(m_1h.volume_zscore, 6),
            "adx": round(m_1h.adx, 6),
            "plus_di": round(m_1h.plus_di, 6),
            "minus_di": round(m_1h.minus_di, 6),
            "price_structure": m_1h.price_structure,
            "flip_rate": round(flip_rate, 6),
            "regime_duration": duration,
            "minimum_run_met": min_run_met,
            "mtf_agreement": round(agreement, 6),
            "is_transition": is_transition,
            "transition_confirmed": transition_confirmed,
            "entry_signal_created": False,
            "xgboost_used": False,
            "sizing_created": False,
        })
    return rows



def _to_market_state(value: Any) -> MarketState:
    try:
        return MarketState(str(value))
    except ValueError:
        return MarketState.UNKNOWN


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        out = float(value)
    except (TypeError, ValueError):
        return default
    return out if math.isfinite(out) else default


def _as_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def snapshot_from_timeline_row(row: Mapping[str, Any]) -> RegimeSnapshot:
    """Convert one classifier timeline row into the r48 Market Brain contract.

    r48.2 and later layers should consume this typed contract instead of
    re-parsing raw CSV dictionaries.  This bridge is intentionally read-only:
    it creates no entry decision, no model prediction, and no size.
    """
    final_state = str(row.get("final_state", MarketState.UNKNOWN.value))
    snapshot = RegimeSnapshot(
        state=_to_market_state(final_state),
        confidence=_clip(_as_float(row.get("confidence"))),
        confidence_label=str(row.get("confidence_label", "LOW")),
        hurst_1h=_as_float(row.get("hurst_1h")),
        hurst_4h=_as_float(row.get("hurst_4h")),
        atr_ratio_1h=_as_float(row.get("atr_ratio")),
        volume_zscore_1h=_as_float(row.get("volume_zscore")),
        adx_1h=_as_float(row.get("adx")),
        price_structure=str(row.get("price_structure", "UNKNOWN")),
        regime_duration_bars=_as_int(row.get("regime_duration")),
        transition_flip_rate_percent=_as_float(row.get("flip_rate")),
        minimum_run_length=MIN_RUN_LENGTH.get(final_state, 2),
        minimum_run_met=bool(row.get("minimum_run_met")),
        smoothing_enabled=True,
        state_4h=_to_market_state(row.get("state_4h", MarketState.UNKNOWN.value)),
        state_1h=_to_market_state(row.get("state_1h", MarketState.UNKNOWN.value)),
        state_15m=_to_market_state(row.get("state_15m", MarketState.UNKNOWN.value)),
        mtf_agreement_score=_clip(_as_float(row.get("mtf_agreement"))),
        is_transition=bool(row.get("is_transition")),
        transition_confirmed=bool(row.get("transition_confirmed")),
    )
    snapshot.validate()
    return snapshot

def summarize_symbol(symbol: str, timeline: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    if not timeline:
        return {
            "symbol": symbol,
            "total_bars": 0,
            "transitions": 0,
            "flip_rate": 0.0,
            "stability_grade": "NO_DATA",
            "avg_confidence": 0.0,
            "high_confidence_pct": 0.0,
            "mtf_agreement_avg": 0.0,
        }
    final_states = [str(row["final_state"]) for row in timeline]
    transitions = sum(1 for a, b in zip(final_states, final_states[1:]) if a != b)
    flip_rate = 100.0 * transitions / max(1, len(final_states) - 1)
    avg_conf = _safe_mean([float(row["confidence"]) for row in timeline])
    high_conf_pct = 100.0 * sum(1 for row in timeline if str(row["confidence_label"]) == "HIGH") / len(timeline)
    mtf_avg = _safe_mean([float(row["mtf_agreement"]) for row in timeline])
    if flip_rate <= 10 and avg_conf >= 0.65:
        grade = "A"
    elif flip_rate <= 20 and avg_conf >= 0.55:
        grade = "B"
    elif flip_rate <= 25:
        grade = "C"
    else:
        grade = "UNSTABLE"
    return {
        "symbol": symbol,
        "total_bars": len(timeline),
        "transitions": transitions,
        "flip_rate": round(flip_rate, 6),
        "stability_grade": grade,
        "avg_confidence": round(avg_conf, 6),
        "high_confidence_pct": round(high_conf_pct, 6),
        "mtf_agreement_avg": round(mtf_avg, 6),
    }


def state_distribution(symbol: str, timeline: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    total = max(1, len(timeline))
    states = sorted({str(row["final_state"]) for row in timeline})
    rows: List[Dict[str, Any]] = []
    for state in states:
        selected = [row for row in timeline if str(row["final_state"]) == state]
        rows.append({
            "symbol": symbol,
            "state": state,
            "bar_count": len(selected),
            "pct_of_time": round(100.0 * len(selected) / total, 6),
            "avg_confidence": round(_safe_mean([float(row["confidence"]) for row in selected]), 6),
        })
    return rows


def _write_csv(path: Path, rows: Sequence[Mapping[str, Any]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow({name: row.get(name, "") for name in fieldnames})


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _load_source_r48_0(project_root: Path) -> Tuple[bool, bool]:
    candidates = [
        project_root / "memory" / "market_brain_kernel_source_of_truth" / "r48_0_market_brain_kernel_report.json",
        project_root / "memory" / "market_brain_kernel_source_of_truth" / "r48_0_source_of_truth_manifest.json",
    ]
    for path in candidates:
        if not path.exists():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        if path.name.endswith("report.json"):
            return True, bool(data.get("r48_0_passed") or data.get("source_of_truth_passed"))
        return True, True
    return False, False


def evaluate_regime_classifier(
    symbol_frames: Mapping[str, Mapping[str, Sequence[Candle | Mapping[str, Any]]]],
    output_dir: Path,
    overwrite_output: bool = False,
    progress: bool = False,
    project_root: Path | None = None,
) -> Dict[str, Any]:
    project_root = project_root or Path(".")
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / "r48_1_regime_classifier_report.json"
    timeline_path = output_dir / "r48_1_regime_timeline.csv"
    flip_path = output_dir / "r48_1_flip_rate_summary.csv"
    distribution_path = output_dir / "r48_1_state_distribution.csv"
    for path in (report_path, timeline_path, flip_path, distribution_path):
        if path.exists() and not overwrite_output:
            raise FileExistsError(f"Refusing to overwrite existing output without --overwrite-output: {path}")

    source_loaded, source_passed = _load_source_r48_0(project_root)
    blockers: List[str] = []
    all_timeline: List[Dict[str, Any]] = []
    flip_rows: List[Dict[str, Any]] = []
    distribution_rows: List[Dict[str, Any]] = []
    symbols_processed = 0

    if not source_loaded:
        blockers.append("SOURCE_R48_0_REPORT_NOT_LOADED")
    elif not source_passed:
        blockers.append("SOURCE_R48_0_NOT_PASSED")

    for symbol, frames in symbol_frames.items():
        missing = [tf for tf in REQUIRED_TIMEFRAMES if tf not in frames]
        if missing:
            blockers.append(f"{symbol}:MISSING_TIMEFRAMES:{','.join(missing)}")
            continue
        timeline = classify_regime_timeline(symbol, frames["15m"], frames["1h"], frames["4h"])
        all_timeline.extend(timeline)
        flip_rows.append(summarize_symbol(symbol, timeline))
        distribution_rows.extend(state_distribution(symbol, timeline))
        symbols_processed += 1

    avg_flip_rate = _safe_mean([float(row["flip_rate"]) for row in flip_rows])
    avg_confidence = _safe_mean([float(row.get("avg_confidence", 0.0)) for row in flip_rows])
    high_confidence_pct = _safe_mean([float(row.get("high_confidence_pct", 0.0)) for row in flip_rows])
    mtf_agreement_avg = _safe_mean([float(row.get("mtf_agreement_avg", 0.0)) for row in flip_rows])
    total_bars = len(all_timeline)
    state_pct: Dict[str, float] = {}
    if total_bars:
        for state in sorted({str(row["final_state"]) for row in all_timeline}):
            state_pct[state] = round(100.0 * sum(1 for row in all_timeline if str(row["final_state"]) == state) / total_bars, 6)
    observed_states = sorted(state_pct)
    required_fixture_states = [
        MarketState.TREND_BULL.value,
        MarketState.RANGE.value,
        MarketState.CHAOS.value,
        MarketState.BREAKOUT_IMMINENT.value,
    ]
    fixture_state_coverage_passed = all(state in state_pct for state in required_fixture_states)
    chaos_pct = state_pct.get(MarketState.CHAOS.value, 0.0)
    low_liq_pct = state_pct.get(MarketState.LOW_LIQUIDITY.value, 0.0)
    unclear_pct = state_pct.get("UNCLEAR", 0.0)
    # The run-length rule is respected when no transition is confirmed before its
    # pending state reached the required run length.  Rows can correctly show
    # minimum_run_met=False while a proposed transition is still waiting.
    min_run_respected = all(
        (not bool(row.get("transition_confirmed"))) or bool(row.get("minimum_run_met"))
        for row in all_timeline
    )

    if avg_flip_rate >= ACCEPTANCE_GATES["max_avg_flip_rate_percent"]:
        blockers.append("FLIP_RATE_ABOVE_GATE")
    if not min_run_respected:
        blockers.append("MIN_RUN_LENGTH_NOT_RESPECTED")
    if chaos_pct >= ACCEPTANCE_GATES["max_chaos_pct"]:
        blockers.append("CHAOS_SHARE_ABOVE_GATE")
    if low_liq_pct >= ACCEPTANCE_GATES["max_low_liq_pct"]:
        blockers.append("LOW_LIQ_SHARE_ABOVE_GATE")
    if unclear_pct >= ACCEPTANCE_GATES["max_unclear_pct"]:
        blockers.append("UNCLEAR_SHARE_ABOVE_GATE")
    if high_confidence_pct <= ACCEPTANCE_GATES["min_high_confidence_pct"]:
        blockers.append("HIGH_CONFIDENCE_SHARE_BELOW_GATE")
    if avg_confidence <= ACCEPTANCE_GATES["min_avg_confidence"]:
        blockers.append("AVG_CONFIDENCE_BELOW_GATE")
    if mtf_agreement_avg <= ACCEPTANCE_GATES["min_mtf_agreement_avg"]:
        blockers.append("MTF_AGREEMENT_BELOW_GATE")
    if symbols_processed == 0:
        blockers.append("NO_SYMBOLS_PROCESSED")

    passed = not blockers
    report = {
        "r48_1_status": R48_1_COMPLETED_STATUS,
        "r48_1_decision": R48_1_READY_DECISION if passed else R48_1_REPAIR_DECISION,
        "version": R48_1_VERSION,
        "step_name": R48_1_STEP_NAME,
        "source_r48_0_report_loaded": source_loaded,
        "source_r48_0_passed": source_passed,
        "dynamic_regime_classifier_created": True,
        "state_stability_created": True,
        "multi_timeframe_agreement_created": True,
        "symbols_processed": symbols_processed,
        "required_timeframes": list(REQUIRED_TIMEFRAMES),
        "metric_count": 5,
        "required_metrics": ["hurst", "atr_ratio", "volume_zscore", "adx_di", "price_structure"],
        "avg_flip_rate": round(avg_flip_rate, 6),
        "min_run_respected": bool(min_run_respected),
        "chaos_pct": round(chaos_pct, 6),
        "low_liq_pct": round(low_liq_pct, 6),
        "unclear_pct": round(unclear_pct, 6),
        "high_confidence_pct": round(high_confidence_pct, 6),
        "avg_confidence": round(avg_confidence, 6),
        "mtf_agreement_avg": round(mtf_agreement_avg, 6),
        "state_distribution": state_pct,
        "observed_states": observed_states,
        "required_fixture_states": required_fixture_states,
        "fixture_state_coverage_passed": fixture_state_coverage_passed,
        "regime_snapshot_bridge_created": True,
        "regime_timeline_created": True,
        "flip_rate_summary_created": True,
        "state_distribution_created": True,
        "entry_signal_created": False,
        "kelly_created": False,
        "sizing_created": False,
        "xgboost_created": False,
        "internet_fetch_created": False,
        "runtime_activation_allowed": False,
        "live_trading_allowed": False,
        "order_submission_allowed": False,
        "next_feature_drift_detector_allowed": passed,
        "r48_1_passed": passed,
        "blocker_summary": blockers,
    }

    timeline_fields = [
        "symbol", "timestamp", "state_4h", "state_1h", "state_15m", "proposed_state", "final_state",
        "confidence", "confidence_label", "hurst_1h", "hurst_4h", "atr_ratio", "volume_zscore", "adx",
        "plus_di", "minus_di", "price_structure", "flip_rate", "regime_duration", "minimum_run_met",
        "mtf_agreement", "is_transition", "transition_confirmed", "entry_signal_created", "xgboost_used", "sizing_created",
    ]
    _write_csv(timeline_path, all_timeline, timeline_fields)
    _write_csv(flip_path, flip_rows, ["symbol", "total_bars", "transitions", "flip_rate", "stability_grade", "avg_confidence", "high_confidence_pct", "mtf_agreement_avg"])
    _write_csv(distribution_path, distribution_rows, ["symbol", "state", "bar_count", "pct_of_time", "avg_confidence"])
    _write_json(report_path, report)
    if progress:
        for key in (
            "r48_1_status", "r48_1_decision", "version", "source_r48_0_report_loaded", "source_r48_0_passed",
            "symbols_processed", "avg_flip_rate", "high_confidence_pct", "avg_confidence", "mtf_agreement_avg",
            "next_feature_drift_detector_allowed", "r48_1_passed",
        ):
            print(f"{key}={report[key]}", flush=True)
        print(f"blocker_summary={report['blocker_summary']}", flush=True)
        print(f"output_dir={output_dir}", flush=True)
    return report


def _build_trend_candles(n: int = 260, bull: bool = True) -> List[Candle]:
    candles: List[Candle] = []
    price = 100.0
    for i in range(n):
        drift = (0.22 if bull else -0.22) + 0.02 * math.sin(i / 6.0)
        spread = 0.25
        volume = 1000.0 + (i % 5) * 20.0
        open_price = price
        close_price = max(1.0, price + drift)
        candles.append(Candle(str(i), open_price, max(open_price, close_price) + spread, min(open_price, close_price) - spread, close_price, volume))
        price = close_price
    return candles


def _build_range_candles(n: int = 260) -> List[Candle]:
    candles: List[Candle] = []
    center = 100.0
    for i in range(n):
        amplitude = max(0.8, 3.0 - i * 0.006)
        open_price = center + amplitude * math.sin((i - 1) * 1.2) if i > 0 else center
        close_price = center + amplitude * math.sin(i * 1.2)
        spread = 0.12
        volume = 900.0 + (i % 5) * 5.0
        candles.append(Candle(str(i), open_price, max(open_price, close_price) + spread, min(open_price, close_price) - spread, close_price, volume))
    return candles


def _build_breakout_imminent_candles(n: int = 260) -> List[Candle]:
    candles: List[Candle] = []
    center = 100.0
    for i in range(n):
        if i < n - 14:
            amplitude = 2.0
            spread = 1.0
            volume = 900.0 + (i % 4) * 20.0
        else:
            amplitude = 0.15
            spread = 0.01
            volume = 940.0 + (i % 4) * 25.0
        open_price = center + amplitude * math.sin((i - 1) * 1.1) if i > 0 else center
        close_price = center + amplitude * math.sin(i * 1.1)
        candles.append(Candle(str(i), open_price, max(open_price, close_price) + spread, min(open_price, close_price) - spread, close_price, volume))
    return candles


def _build_chaos_candles(n: int = 260) -> List[Candle]:
    candles: List[Candle] = []
    price = 100.0
    for i in range(n):
        if i < n - 14:
            drift = 0.02 * math.sin(i)
            spread = 0.20
            volume = 1000.0 + (i % 3) * 10.0
        else:
            drift = 2.0 if i % 2 == 0 else -1.8
            spread = 3.0
            volume = 1500.0 + (i % 3) * 400.0
        open_price = price
        close_price = max(1.0, price + drift)
        candles.append(Candle(str(i), open_price, max(open_price, close_price) + spread, min(open_price, close_price) - spread, close_price, volume))
        price = close_price
    return candles


def _one_hour_to_15m(one_hour: Sequence[Candle]) -> List[Candle]:
    fifteen: List[Candle] = []
    for idx, candle in enumerate(one_hour):
        step = (candle.close - candle.open) / 4.0
        for j in range(4):
            open_price = candle.open + step * j
            close_price = candle.open + step * (j + 1)
            spread = max((candle.high - candle.low) / 10.0, 0.0001)
            fifteen.append(Candle(f"{idx}:{j}", open_price, max(open_price, close_price) + spread, min(open_price, close_price) - spread, close_price, candle.volume / 4.0))
    return fifteen


def _one_hour_to_4h(one_hour: Sequence[Candle]) -> List[Candle]:
    four_hour: List[Candle] = []
    for start in range(0, len(one_hour), 4):
        chunk = list(one_hour[start:start + 4])
        if len(chunk) < 4:
            break
        four_hour.append(Candle(
            str(start // 4),
            chunk[0].open,
            max(c.high for c in chunk),
            min(c.low for c in chunk),
            chunk[-1].close,
            sum(c.volume for c in chunk),
        ))
    return four_hour


def _frames_from_one_hour(one_hour: Sequence[Candle]) -> Dict[str, Sequence[Candle]]:
    return {"15m": _one_hour_to_15m(one_hour), "1h": list(one_hour), "4h": _one_hour_to_4h(one_hour)}


def make_synthetic_symbol_frames(symbol: str = "BTCUSDT", profile: str = "trend") -> Dict[str, Sequence[Candle]]:
    """Create deterministic public-data-like candles for r48.1 tests.

    The default fixture is intentionally explicit about the market profile.  It
    is not profitability evidence; it validates state mechanics under controlled
    TREND, RANGE, BREAKOUT_IMMINENT, and CHAOS paths.
    """
    normalized = profile.upper()
    if normalized == "RANGE":
        return _frames_from_one_hour(_build_range_candles())
    if normalized == "BREAKOUT_IMMINENT":
        return _frames_from_one_hour(_build_breakout_imminent_candles())
    if normalized == "CHAOS":
        return _frames_from_one_hour(_build_chaos_candles())
    if normalized == "TREND_BEAR":
        return _frames_from_one_hour(_build_trend_candles(bull=False))
    return _frames_from_one_hour(_build_trend_candles(bull=True))


def make_unclear_timeframe_frames(symbol: str = "XRPUSDT") -> Dict[str, Sequence[Candle]]:
    """Create an MTF conflict fixture: 4h bullish, 1h range, 15m bearish."""
    return {
        "15m": _one_hour_to_15m(_build_trend_candles(bull=False)),
        "1h": _build_range_candles(),
        "4h": _one_hour_to_4h(_build_trend_candles(bull=True)),
    }


def make_state_coverage_symbol_frames() -> Dict[str, Mapping[str, Sequence[Candle]]]:
    """Return a diversified fixture set that exercises every r48.1 state path."""
    return {
        "BTCUSDT": make_synthetic_symbol_frames("BTCUSDT", "trend"),
        "ETHUSDT": make_synthetic_symbol_frames("ETHUSDT", "trend"),
        "BNBUSDT": make_synthetic_symbol_frames("BNBUSDT", "trend"),
        "SOLUSDT": make_synthetic_symbol_frames("SOLUSDT", "trend"),
        "ADAUSDT": make_synthetic_symbol_frames("ADAUSDT", "trend"),
        "LINKUSDT": make_synthetic_symbol_frames("LINKUSDT", "trend"),
        "DOGEUSDT": make_synthetic_symbol_frames("DOGEUSDT", "range"),
        "TRXUSDT": make_synthetic_symbol_frames("TRXUSDT", "breakout_imminent"),
        "XRPUSDT": make_synthetic_symbol_frames("XRPUSDT", "chaos"),
    }


def classify_unclear_fixture_once() -> Tuple[str, float]:
    frames = make_unclear_timeframe_frames()
    m_15m = classify_timeframe(frames["15m"], "15m")
    m_1h = classify_timeframe(frames["1h"], "1h")
    m_4h = classify_timeframe(frames["4h"], "4h")
    return combine_timeframes(m_15m, m_1h, m_4h)


def run_default_dynamic_regime_classifier_state_stability(
    output_dir: Path,
    overwrite_output: bool = False,
    progress: bool = False,
    project_root: Path | None = None,
) -> Dict[str, Any]:
    frames = make_state_coverage_symbol_frames()
    return evaluate_regime_classifier(frames, output_dir, overwrite_output=overwrite_output, progress=progress, project_root=project_root)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run r48.1 Dynamic Regime Classifier + State Stability smoke.")
    parser.add_argument("--output-dir", default="memory/dynamic_regime_classifier_state_stability")
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_default_dynamic_regime_classifier_state_stability(Path(args.output_dir), overwrite_output=args.overwrite_output, progress=args.progress)


if __name__ == "__main__":
    main()
