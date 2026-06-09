"""
AlSultanBot r53.0 - Label-First Signal Quality Rebuild Dataset.

Purpose:
    Build a clean 1h kline, label-first research dataset for rebuilding signal
    quality from market labels and features instead of patching a weak replay
    signal. This step does not choose a strategy, publish parameters, start paper
    trading, or create any order route.

Scope:
    - Binance public /api/v3/klines only.
    - 1h klines only.
    - Feature dataset + triple-barrier long/short labels only.
    - No information bars.
    - No r50/r51 price-extension signal.
    - No paper runtime activation.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
import argparse
import csv
import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request

VERSION = "0.45.7.53-r53.0"
STEP_NAME = "Label-First Signal Quality Rebuild / 1h Public Klines / No Activation"

BINANCE_PUBLIC_BASE_URLS: Tuple[str, ...] = (
    "https://api.binance.com",
    "https://api1.binance.com",
    "https://data-api.binance.vision",
)
PUBLIC_KLINES_PATH = "/api/v3/klines"
DEFAULT_SYMBOLS: Tuple[str, ...] = (
    "BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT",
    "DOGEUSDT", "ADAUSDT", "TRXUSDT", "LINKUSDT",
)
DEFAULT_INTERVAL = "1h"
DEFAULT_TARGET_KLINES_PER_SYMBOL = 10_000
SMOKE_TARGET_KLINES_PER_SYMBOL = 1_000
PUBLIC_LIMIT_PER_REQUEST = 1000
REQUEST_TIMEOUT_SECONDS = 20
ROUND_TRIP_COST_BPS = 20.0
SLIPPAGE_BPS_PER_SIDE = 2.0
TOTAL_COST_BPS = ROUND_TRIP_COST_BPS + (SLIPPAGE_BPS_PER_SIDE * 2.0)
ATR_PERIOD = 14
ADX_PERIOD = 14
RSI_PERIOD = 14
EMA_FAST = 12
EMA_SLOW = 26
EMA_50 = 50
EMA_200 = 200
RANGE_WINDOW = 48
VOLUME_WINDOW = 20
MOMENTUM_FAST_BARS = 3
MOMENTUM_SLOW_BARS = 12
FOUR_HOUR_ALIGNMENT_BARS = 4
LABEL_HORIZON_BARS = 12
STOP_ATR_MULTIPLIER = 1.10
TARGET_REWARD_R = 1.35
MIN_RISK_FLOOR_PCT = 0.0025
WARMUP_BARS = 240
MIN_FEATURE_ROWS_PER_SYMBOL = 500
MIN_TARGET_FEATURE_ROWS_TOTAL = 4_500
MIN_TARGET_SYMBOLS = 9

FORBIDDEN_BOUNDARIES: Dict[str, Any] = {
    "public_data_only": True,
    "binance_public_klines_only": True,
    "requested_interval": DEFAULT_INTERVAL,
    "label_first_dataset_only": True,
    "strategy_selected": False,
    "signal_candidate_selected": False,
    "walk_forward_validation_used": False,
    "information_bars_used": False,
    "price_extension_signal_used": False,
    "r50_r51_signal_used": False,
    "real_credentials_loaded": False,
    "api_key_required": False,
    "api_key_used": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "account_endpoint_used": False,
    "order_endpoint_used": False,
    "withdrawal_endpoint_used": False,
    "paper_order_created": False,
    "real_order_created": False,
    "paper_trading_started": False,
    "live_trading": False,
    "runtime_parameters_published": False,
    "sizing_modified": False,
    "xgb_retrained": False,
    "parameter_tuning_on_oos": False,
}


@dataclass(frozen=True)
class KlineCandle:
    symbol: str
    interval: str
    open_time_ms: int
    close_time_ms: int
    open: float
    high: float
    low: float
    close: float
    volume: float
    quote_volume: float
    trade_count: int

    @property
    def open_time_iso(self) -> str:
        return datetime.fromtimestamp(self.open_time_ms / 1000, tz=timezone.utc).isoformat()

    @property
    def close_time_iso(self) -> str:
        return datetime.fromtimestamp(self.close_time_ms / 1000, tz=timezone.utc).isoformat()


@dataclass(frozen=True)
class FetchManifestRow:
    symbol: str
    interval: str
    target_klines: int
    fetched_klines: int
    request_count: int
    successful_public_response_count: int
    fetch_failure_count: int
    first_open_time_utc: str
    latest_close_time_utc: str
    latest_candle_age_minutes: float
    usable: bool
    reason: str


@dataclass(frozen=True)
class FeatureLabelRow:
    symbol: str
    interval: str
    row_index: int
    label_time: str
    entry_time: str
    open_time_ms: int
    close_time_ms: int
    entry_open_time_ms: int
    close: float
    entry_price_next_open: float
    ema_fast: float
    ema_slow: float
    ema_gap_pct: float
    ema_50: float
    ema_200: float
    trend_side: str
    range_position: float
    range_width_pct: float
    momentum_3_pct: float
    momentum_12_pct: float
    atr_14: float
    atr_pct: float
    adx_14: float
    plus_di_14: float
    minus_di_14: float
    rsi_14: float
    volume_ratio_20: float
    quote_volume_ratio_20: float
    four_hour_ema_50_proxy: float
    four_hour_alignment: str
    regime_label: str
    cost_r_estimate: float
    long_stop_price: float
    long_target_price: float
    short_stop_price: float
    short_target_price: float
    long_gross_r: float
    long_net_r: float
    long_label: int
    long_exit_reason: str
    short_gross_r: float
    short_net_r: float
    short_label: int
    short_exit_reason: str
    best_direction_label: str
    best_net_r: float
    original_r48_reference_direction: str
    original_r48_reference_score: float


@dataclass(frozen=True)
class LabelSummaryRow:
    symbol: str
    feature_rows: int
    long_positive_count: int
    short_positive_count: int
    either_positive_count: int
    long_positive_share: float
    short_positive_share: float
    either_positive_share: float
    median_cost_r: float
    average_atr_pct: float
    average_adx: float


@dataclass(frozen=True)
class R53Report:
    r53_0_status: str
    r53_0_decision: str
    version: str
    step_name: str
    requested_interval: str
    target_klines_per_symbol: int
    requested_symbol_count: int
    usable_symbol_count: int
    raw_kline_count: int
    feature_label_row_count: int
    minimum_feature_rows_per_symbol: int
    minimum_target_feature_rows_total: int
    public_network_request_count: int
    successful_public_response_count: int
    fetch_failure_count: int
    label_first_dataset_created: bool
    triple_barrier_labels_created: bool
    original_r48_features_included_for_attribution_only: bool
    strategy_selected: bool
    signal_candidate_selected: bool
    walk_forward_validation_used: bool
    information_bars_used: bool
    price_extension_signal_used: bool
    r50_r51_signal_used: bool
    median_cost_r_estimate: float
    average_cost_r_estimate: float
    long_positive_label_share: float
    short_positive_label_share: float
    either_positive_label_share: float
    dataset_contract_passed: bool
    next_step_allowed: str
    paper_start_allowed: bool
    edge_evidence_approved_for_activation: bool
    runtime_parameters_published: bool
    real_order_created: bool
    blocker_summary: List[str]
    output_dir: str
    report_path: str
    feature_dataset_path: str
    raw_kline_path: str
    label_summary_path: str
    feature_dictionary_path: str
    public_data_only: bool
    binance_public_klines_only: bool
    real_credentials_loaded: bool
    api_key_required: bool
    api_key_used: bool
    private_endpoint_used: bool
    signed_request_used: bool
    account_endpoint_used: bool
    order_endpoint_used: bool
    withdrawal_endpoint_used: bool
    paper_order_created: bool
    paper_trading_started: bool
    live_trading: bool
    sizing_modified: bool
    xgb_retrained: bool
    parameter_tuning_on_oos: bool


def _round(value: float, digits: int = 8) -> float:
    try:
        if math.isnan(value) or math.isinf(value):
            return 0.0
        return round(float(value), digits)
    except Exception:
        return 0.0


def _safe_div(numerator: float, denominator: float, default: float = 0.0) -> float:
    return numerator / denominator if denominator not in (0, 0.0) else default


def _median(values: Sequence[float]) -> float:
    clean = sorted(float(v) for v in values if not math.isnan(float(v)) and not math.isinf(float(v)))
    if not clean:
        return 0.0
    mid = len(clean) // 2
    if len(clean) % 2:
        return clean[mid]
    return (clean[mid - 1] + clean[mid]) / 2.0


def validate_symbol(symbol: str) -> str:
    cleaned = symbol.strip().upper()
    if not cleaned or not cleaned.endswith("USDT") or not cleaned.replace("USDT", "").isalnum():
        raise ValueError(f"Invalid Binance public kline symbol: {symbol!r}")
    return cleaned


def validate_interval(interval: str) -> str:
    cleaned = interval.strip().lower()
    if cleaned != DEFAULT_INTERVAL:
        raise ValueError("r53.0 is locked to 1h public klines only")
    return cleaned


def _validate_public_base_url(base_url: str) -> str:
    cleaned = base_url.rstrip("/")
    allowed = tuple(url.rstrip("/") for url in BINANCE_PUBLIC_BASE_URLS)
    if cleaned not in allowed:
        raise ValueError("Only approved Binance public market-data URLs are allowed")
    return cleaned


def _parse_kline_rows(symbol: str, interval: str, payload: Any) -> List[KlineCandle]:
    candles: List[KlineCandle] = []
    if not isinstance(payload, list):
        return candles
    for row in payload:
        if not isinstance(row, list) or len(row) < 11:
            continue
        try:
            candles.append(KlineCandle(
                symbol=symbol,
                interval=interval,
                open_time_ms=int(row[0]),
                open=float(row[1]),
                high=float(row[2]),
                low=float(row[3]),
                close=float(row[4]),
                volume=float(row[5]),
                close_time_ms=int(row[6]),
                quote_volume=float(row[7]),
                trade_count=int(row[8]),
            ))
        except (TypeError, ValueError):
            continue
    return candles


def fetch_binance_public_klines_page(
    symbol: str,
    interval: str = DEFAULT_INTERVAL,
    limit: int = PUBLIC_LIMIT_PER_REQUEST,
    end_time_ms: Optional[int] = None,
    base_urls: Sequence[str] = BINANCE_PUBLIC_BASE_URLS,
    timeout_seconds: int = REQUEST_TIMEOUT_SECONDS,
) -> Tuple[List[KlineCandle], str]:
    symbol = validate_symbol(symbol)
    interval = validate_interval(interval)
    limit = max(1, min(int(limit), PUBLIC_LIMIT_PER_REQUEST))
    params: Dict[str, Any] = {"symbol": symbol, "interval": interval, "limit": limit}
    if end_time_ms is not None:
        params["endTime"] = int(end_time_ms)
    encoded = urllib.parse.urlencode(params)
    last_error: Optional[BaseException] = None
    for raw_base_url in base_urls:
        base_url = _validate_public_base_url(raw_base_url)
        url = f"{base_url}{PUBLIC_KLINES_PATH}?{encoded}"
        request = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r53.0-public-kline-label-builder"})
        try:
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                payload = json.loads(response.read().decode("utf-8"))
            candles = _parse_kline_rows(symbol=symbol, interval=interval, payload=payload)
            return candles, base_url
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
            last_error = exc
            continue
    raise RuntimeError(f"PUBLIC_BINANCE_1H_KLINE_FETCH_FAILED:{symbol}:{last_error}")


def fetch_symbol_klines_paginated(
    symbol: str,
    interval: str = DEFAULT_INTERVAL,
    target_klines: int = DEFAULT_TARGET_KLINES_PER_SYMBOL,
    progress: bool = False,
    sleep_seconds: float = 0.02,
    base_urls: Sequence[str] = BINANCE_PUBLIC_BASE_URLS,
) -> Tuple[List[KlineCandle], FetchManifestRow]:
    symbol = validate_symbol(symbol)
    interval = validate_interval(interval)
    target_klines = max(200, int(target_klines))
    all_by_open_time: Dict[int, KlineCandle] = {}
    end_time_ms: Optional[int] = None
    request_count = 0
    success_count = 0
    failure_count = 0
    reason = "OK"
    while len(all_by_open_time) < target_klines:
        limit = min(PUBLIC_LIMIT_PER_REQUEST, target_klines - len(all_by_open_time))
        try:
            page, _base = fetch_binance_public_klines_page(
                symbol=symbol,
                interval=interval,
                limit=limit,
                end_time_ms=end_time_ms,
                base_urls=base_urls,
            )
            request_count += 1
            success_count += 1
            if not page:
                reason = "EMPTY_PUBLIC_KLINE_PAGE"
                break
            for candle in page:
                all_by_open_time[candle.open_time_ms] = candle
            earliest_open = min(c.open_time_ms for c in page)
            next_end = earliest_open - 1
            if end_time_ms is not None and next_end >= end_time_ms:
                reason = "PAGINATION_STALLED"
                break
            end_time_ms = next_end
            if progress:
                print(f"r53_0_progress=fetched_1h_klines:{symbol}:{len(all_by_open_time)}:{reason}")
            if len(page) < limit:
                break
            if sleep_seconds > 0:
                time.sleep(sleep_seconds)
        except Exception:
            request_count += 1
            failure_count += 1
            reason = "PUBLIC_KLINE_FETCH_FAILURE"
            break
    ordered = sorted(all_by_open_time.values(), key=lambda c: c.open_time_ms)[-target_klines:]
    now_ms = int(time.time() * 1000)
    latest = max((c.close_time_ms for c in ordered), default=0)
    earliest = min((c.open_time_ms for c in ordered), default=0)
    latest_age_min = ((now_ms - latest) / 60000.0) if latest else 999999.0
    usable = len(ordered) >= min(target_klines, MIN_FEATURE_ROWS_PER_SYMBOL + WARMUP_BARS + LABEL_HORIZON_BARS + 2)
    if not usable and reason == "OK":
        reason = f"INSUFFICIENT_1H_KLINES:{len(ordered)}"
    manifest = FetchManifestRow(
        symbol=symbol,
        interval=interval,
        target_klines=target_klines,
        fetched_klines=len(ordered),
        request_count=request_count,
        successful_public_response_count=success_count,
        fetch_failure_count=failure_count,
        first_open_time_utc=datetime.fromtimestamp(earliest / 1000, tz=timezone.utc).isoformat() if earliest else "",
        latest_close_time_utc=datetime.fromtimestamp(latest / 1000, tz=timezone.utc).isoformat() if latest else "",
        latest_candle_age_minutes=_round(latest_age_min, 6),
        usable=usable,
        reason=reason,
    )
    return ordered, manifest


def _ema(values: Sequence[float], period: int) -> List[float]:
    if not values:
        return []
    alpha = 2.0 / (period + 1.0)
    out: List[float] = []
    current = float(values[0])
    for value in values:
        current = alpha * float(value) + (1.0 - alpha) * current
        out.append(current)
    return out


def _sma(values: Sequence[float], period: int) -> List[float]:
    out: List[float] = []
    window: List[float] = []
    total = 0.0
    for value in values:
        v = float(value)
        window.append(v)
        total += v
        if len(window) > period:
            total -= window.pop(0)
        out.append(total / len(window))
    return out


def _true_range(candles: Sequence[KlineCandle]) -> List[float]:
    trs: List[float] = []
    prev_close: Optional[float] = None
    for candle in candles:
        if prev_close is None:
            tr = candle.high - candle.low
        else:
            tr = max(candle.high - candle.low, abs(candle.high - prev_close), abs(candle.low - prev_close))
        trs.append(max(0.0, tr))
        prev_close = candle.close
    return trs


def _atr(candles: Sequence[KlineCandle], period: int = ATR_PERIOD) -> List[float]:
    return _ema(_true_range(candles), period)


def _rsi(closes: Sequence[float], period: int = RSI_PERIOD) -> List[float]:
    if not closes:
        return []
    gains = [0.0]
    losses = [0.0]
    for idx in range(1, len(closes)):
        delta = closes[idx] - closes[idx - 1]
        gains.append(max(0.0, delta))
        losses.append(max(0.0, -delta))
    avg_gain = _ema(gains, period)
    avg_loss = _ema(losses, period)
    out: List[float] = []
    for g, l in zip(avg_gain, avg_loss):
        if l <= 0:
            out.append(100.0 if g > 0 else 50.0)
        else:
            rs = g / l
            out.append(100.0 - (100.0 / (1.0 + rs)))
    return out


def _adx(candles: Sequence[KlineCandle], period: int = ADX_PERIOD) -> Tuple[List[float], List[float], List[float]]:
    if not candles:
        return [], [], []
    tr = _true_range(candles)
    plus_dm: List[float] = [0.0]
    minus_dm: List[float] = [0.0]
    for idx in range(1, len(candles)):
        up_move = candles[idx].high - candles[idx - 1].high
        down_move = candles[idx - 1].low - candles[idx].low
        plus_dm.append(up_move if up_move > down_move and up_move > 0 else 0.0)
        minus_dm.append(down_move if down_move > up_move and down_move > 0 else 0.0)
    atr_vals = _ema(tr, period)
    plus_smoothed = _ema(plus_dm, period)
    minus_smoothed = _ema(minus_dm, period)
    plus_di: List[float] = []
    minus_di: List[float] = []
    dx: List[float] = []
    for a, p, m in zip(atr_vals, plus_smoothed, minus_smoothed):
        pdi = 100.0 * _safe_div(p, a)
        mdi = 100.0 * _safe_div(m, a)
        plus_di.append(pdi)
        minus_di.append(mdi)
        dx.append(100.0 * _safe_div(abs(pdi - mdi), pdi + mdi))
    return _ema(dx, period), plus_di, minus_di


def _rolling_range_position(candles: Sequence[KlineCandle], idx: int, window: int = RANGE_WINDOW) -> Tuple[float, float]:
    start = max(0, idx - window + 1)
    segment = candles[start: idx + 1]
    high = max(c.high for c in segment)
    low = min(c.low for c in segment)
    width = high - low
    if width <= 0:
        return 0.5, 0.0
    return (candles[idx].close - low) / width, width / candles[idx].close if candles[idx].close else 0.0


def _classify_regime(close: float, ema_fast: float, ema_slow: float, adx: float, atr_pct: float, range_width_pct: float) -> str:
    if atr_pct >= 0.018 or range_width_pct >= 0.08:
        volatility_prefix = "VOLATILE_"
    elif atr_pct <= 0.0035:
        volatility_prefix = "QUIET_"
    else:
        volatility_prefix = ""
    if adx >= 25 and ema_fast > ema_slow:
        return volatility_prefix + "TREND_BULL"
    if adx >= 25 and ema_fast < ema_slow:
        return volatility_prefix + "TREND_BEAR"
    if adx < 18:
        return volatility_prefix + "RANGE"
    return volatility_prefix + "TRANSITION"


def _four_hour_alignment(close: float, ema_fast: float, ema_slow: float, ema_4h_50: float) -> str:
    if close >= ema_4h_50 and ema_fast >= ema_slow:
        return "BULL_ALIGNED"
    if close <= ema_4h_50 and ema_fast <= ema_slow:
        return "BEAR_ALIGNED"
    return "MIXED"


def _original_r48_reference_signal(
    close: float,
    ema_fast: float,
    ema_slow: float,
    regime: str,
    range_pos: float,
    momentum_3_pct: float,
    momentum_12_pct: float,
    volume_ratio: float,
) -> Tuple[str, float]:
    trend_gap = abs(ema_fast - ema_slow) / close if close else 0.0
    base = 0.50 + min(0.18, trend_gap * 18.0) + min(0.12, abs(momentum_3_pct) * 9.0) + min(0.08, max(0.0, volume_ratio - 1.0) * 0.08)
    direction = "NONE"
    score = 0.0
    if "TREND_BULL" in regime and 0.18 <= range_pos <= 0.97 and momentum_3_pct > -0.004 and momentum_12_pct > 0:
        direction = "LONG"
        score = base + (0.08 if range_pos < 0.55 else 0.0)
    elif "TREND_BEAR" in regime and 0.03 <= range_pos <= 0.82 and momentum_3_pct < 0.004 and momentum_12_pct < 0:
        direction = "SHORT"
        score = base + (0.08 if range_pos > 0.45 else 0.0)
    elif "RANGE" in regime and range_pos <= 0.28 and momentum_3_pct > 0 and volume_ratio >= 0.75:
        direction = "LONG"
        score = base + 0.05
    elif "RANGE" in regime and range_pos >= 0.72 and momentum_3_pct < 0 and volume_ratio >= 0.75:
        direction = "SHORT"
        score = base + 0.05
    if score < 0.54:
        return "NONE", _round(score, 6)
    return direction, _round(min(1.0, max(0.0, score)), 6)


def _simulate_triple_barrier_label(
    candles: Sequence[KlineCandle],
    idx: int,
    direction: str,
    risk_per_unit: float,
    target_reward_r: float = TARGET_REWARD_R,
    horizon_bars: int = LABEL_HORIZON_BARS,
) -> Tuple[float, float, int, str, float, float]:
    entry_idx = idx + 1
    entry = candles[entry_idx].open
    if entry <= 0 or risk_per_unit <= 0:
        return 0.0, 0.0, 0, "INVALID", entry, entry
    if direction == "LONG":
        stop = entry - risk_per_unit
        target = entry + risk_per_unit * target_reward_r
    else:
        stop = entry + risk_per_unit
        target = entry - risk_per_unit * target_reward_r
    exit_price = candles[min(len(candles) - 1, entry_idx + horizon_bars)].close
    exit_reason = "TIME_LIMIT"
    last_idx = min(len(candles) - 1, entry_idx + horizon_bars)
    for j in range(entry_idx, last_idx + 1):
        candle = candles[j]
        if direction == "LONG":
            if candle.low <= stop:
                exit_price = stop
                exit_reason = "STOP"
                break
            if candle.high >= target:
                exit_price = target
                exit_reason = "TARGET"
                break
        else:
            if candle.high >= stop:
                exit_price = stop
                exit_reason = "STOP"
                break
            if candle.low <= target:
                exit_price = target
                exit_reason = "TARGET"
                break
    gross_r = (exit_price - entry) / risk_per_unit if direction == "LONG" else (entry - exit_price) / risk_per_unit
    cost_r = (entry * (TOTAL_COST_BPS / 10000.0)) / risk_per_unit
    net_r = gross_r - cost_r
    label = 1 if net_r > 0 else (-1 if net_r < 0 else 0)
    return _round(gross_r, 8), _round(net_r, 8), int(label), exit_reason, _round(stop, 10), _round(target, 10)


def build_feature_label_rows(candles: Sequence[KlineCandle]) -> List[FeatureLabelRow]:
    if not candles:
        return []
    ordered = sorted(candles, key=lambda c: c.open_time_ms)
    closes = [c.close for c in ordered]
    volumes = [c.volume for c in ordered]
    quote_volumes = [c.quote_volume for c in ordered]
    ema_fast_vals = _ema(closes, EMA_FAST)
    ema_slow_vals = _ema(closes, EMA_SLOW)
    ema_50_vals = _ema(closes, EMA_50)
    ema_200_vals = _ema(closes, EMA_200)
    atr_vals = _atr(ordered, ATR_PERIOD)
    adx_vals, plus_di_vals, minus_di_vals = _adx(ordered, ADX_PERIOD)
    rsi_vals = _rsi(closes, RSI_PERIOD)
    volume_sma = _sma(volumes, VOLUME_WINDOW)
    quote_volume_sma = _sma(quote_volumes, VOLUME_WINDOW)
    # 4h proxy from 1h closes: use a causal 200-hour EMA as approximately 50 four-hour candles.
    four_h_ema_50_proxy = _ema(closes, EMA_50 * FOUR_HOUR_ALIGNMENT_BARS)
    rows: List[FeatureLabelRow] = []
    last_usable = len(ordered) - LABEL_HORIZON_BARS - 2
    for idx in range(WARMUP_BARS, max(WARMUP_BARS, last_usable + 1)):
        candle = ordered[idx]
        entry_candle = ordered[idx + 1]
        close = candle.close
        if close <= 0:
            continue
        range_pos, range_width_pct = _rolling_range_position(ordered, idx, RANGE_WINDOW)
        atr_val = atr_vals[idx]
        atr_pct = atr_val / close if close else 0.0
        risk_per_unit = max(atr_val * STOP_ATR_MULTIPLIER, close * MIN_RISK_FLOOR_PCT)
        cost_r = (entry_candle.open * (TOTAL_COST_BPS / 10000.0)) / risk_per_unit if risk_per_unit > 0 else 0.0
        momentum_3 = (close - ordered[max(0, idx - MOMENTUM_FAST_BARS)].close) / ordered[max(0, idx - MOMENTUM_FAST_BARS)].close if ordered[max(0, idx - MOMENTUM_FAST_BARS)].close else 0.0
        momentum_12 = (close - ordered[max(0, idx - MOMENTUM_SLOW_BARS)].close) / ordered[max(0, idx - MOMENTUM_SLOW_BARS)].close if ordered[max(0, idx - MOMENTUM_SLOW_BARS)].close else 0.0
        vol_ratio = _safe_div(candle.volume, volume_sma[idx], 0.0)
        quote_vol_ratio = _safe_div(candle.quote_volume, quote_volume_sma[idx], 0.0)
        trend_side = "BULL" if ema_fast_vals[idx] > ema_slow_vals[idx] else "BEAR" if ema_fast_vals[idx] < ema_slow_vals[idx] else "FLAT"
        regime = _classify_regime(close, ema_fast_vals[idx], ema_slow_vals[idx], adx_vals[idx], atr_pct, range_width_pct)
        alignment = _four_hour_alignment(close, ema_fast_vals[idx], ema_slow_vals[idx], four_h_ema_50_proxy[idx])
        ref_dir, ref_score = _original_r48_reference_signal(
            close=close,
            ema_fast=ema_fast_vals[idx],
            ema_slow=ema_slow_vals[idx],
            regime=regime,
            range_pos=range_pos,
            momentum_3_pct=momentum_3,
            momentum_12_pct=momentum_12,
            volume_ratio=vol_ratio,
        )
        long_gross, long_net, long_label, long_reason, long_stop, long_target = _simulate_triple_barrier_label(ordered, idx, "LONG", risk_per_unit)
        short_gross, short_net, short_label, short_reason, short_stop, short_target = _simulate_triple_barrier_label(ordered, idx, "SHORT", risk_per_unit)
        if long_net > short_net and long_label > 0:
            best_direction = "LONG"
            best_net = long_net
        elif short_net > long_net and short_label > 0:
            best_direction = "SHORT"
            best_net = short_net
        else:
            best_direction = "NONE"
            best_net = max(long_net, short_net)
        rows.append(FeatureLabelRow(
            symbol=candle.symbol,
            interval=candle.interval,
            row_index=idx,
            label_time=candle.close_time_iso,
            entry_time=entry_candle.open_time_iso,
            open_time_ms=candle.open_time_ms,
            close_time_ms=candle.close_time_ms,
            entry_open_time_ms=entry_candle.open_time_ms,
            close=_round(close, 10),
            entry_price_next_open=_round(entry_candle.open, 10),
            ema_fast=_round(ema_fast_vals[idx], 10),
            ema_slow=_round(ema_slow_vals[idx], 10),
            ema_gap_pct=_round((ema_fast_vals[idx] - ema_slow_vals[idx]) / close, 8),
            ema_50=_round(ema_50_vals[idx], 10),
            ema_200=_round(ema_200_vals[idx], 10),
            trend_side=trend_side,
            range_position=_round(max(0.0, min(1.0, range_pos)), 8),
            range_width_pct=_round(range_width_pct, 8),
            momentum_3_pct=_round(momentum_3, 8),
            momentum_12_pct=_round(momentum_12, 8),
            atr_14=_round(atr_val, 10),
            atr_pct=_round(atr_pct, 8),
            adx_14=_round(adx_vals[idx], 8),
            plus_di_14=_round(plus_di_vals[idx], 8),
            minus_di_14=_round(minus_di_vals[idx], 8),
            rsi_14=_round(rsi_vals[idx], 8),
            volume_ratio_20=_round(vol_ratio, 8),
            quote_volume_ratio_20=_round(quote_vol_ratio, 8),
            four_hour_ema_50_proxy=_round(four_h_ema_50_proxy[idx], 10),
            four_hour_alignment=alignment,
            regime_label=regime,
            cost_r_estimate=_round(cost_r, 8),
            long_stop_price=long_stop,
            long_target_price=long_target,
            short_stop_price=short_stop,
            short_target_price=short_target,
            long_gross_r=long_gross,
            long_net_r=long_net,
            long_label=long_label,
            long_exit_reason=long_reason,
            short_gross_r=short_gross,
            short_net_r=short_net,
            short_label=short_label,
            short_exit_reason=short_reason,
            best_direction_label=best_direction,
            best_net_r=_round(best_net, 8),
            original_r48_reference_direction=ref_dir,
            original_r48_reference_score=ref_score,
        ))
    return rows


def summarize_labels(rows: Sequence[FeatureLabelRow]) -> List[LabelSummaryRow]:
    by_symbol: Dict[str, List[FeatureLabelRow]] = {}
    for row in rows:
        by_symbol.setdefault(row.symbol, []).append(row)
    summaries: List[LabelSummaryRow] = []
    for symbol in sorted(by_symbol):
        group = by_symbol[symbol]
        count = len(group)
        long_pos = sum(1 for r in group if r.long_label > 0)
        short_pos = sum(1 for r in group if r.short_label > 0)
        either = sum(1 for r in group if r.long_label > 0 or r.short_label > 0)
        summaries.append(LabelSummaryRow(
            symbol=symbol,
            feature_rows=count,
            long_positive_count=long_pos,
            short_positive_count=short_pos,
            either_positive_count=either,
            long_positive_share=_round(_safe_div(long_pos, count), 8),
            short_positive_share=_round(_safe_div(short_pos, count), 8),
            either_positive_share=_round(_safe_div(either, count), 8),
            median_cost_r=_round(_median([r.cost_r_estimate for r in group]), 8),
            average_atr_pct=_round(sum(r.atr_pct for r in group) / count if count else 0.0, 8),
            average_adx=_round(sum(r.adx_14 for r in group) / count if count else 0.0, 8),
        ))
    return summaries


def _write_dict_csv(path: Path, rows: Sequence[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields = list(rows[0].keys())
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _write_dataclass_csv(path: Path, rows: Sequence[Any]) -> None:
    dict_rows = [asdict(r) for r in rows]
    _write_dict_csv(path, dict_rows)


def feature_dictionary() -> Dict[str, Any]:
    return {
        "version": VERSION,
        "purpose": "Label-first 1h kline signal-quality rebuild dataset; no strategy selection in r53.0.",
        "timeframe": DEFAULT_INTERVAL,
        "labeling": {
            "entry_price": "next_bar_open_after_label_close",
            "horizon_bars": LABEL_HORIZON_BARS,
            "stop_distance": "max(ATR_14 * 1.10, close * 0.25%)",
            "target_reward_r": TARGET_REWARD_R,
            "cost_bps_in_net_label": TOTAL_COST_BPS,
            "ambiguous_touch_policy": "stop_first_conservative",
        },
        "features": [
            "ema_fast", "ema_slow", "ema_gap_pct", "ema_50", "ema_200", "trend_side",
            "range_position", "range_width_pct", "momentum_3_pct", "momentum_12_pct",
            "atr_14", "atr_pct", "adx_14", "plus_di_14", "minus_di_14", "rsi_14",
            "volume_ratio_20", "quote_volume_ratio_20", "four_hour_ema_50_proxy",
            "four_hour_alignment", "regime_label", "cost_r_estimate",
            "original_r48_reference_direction", "original_r48_reference_score",
        ],
        "forbidden": {
            "information_bars_used": False,
            "price_extension_signal_used": False,
            "strategy_selected": False,
            "paper_start_allowed": False,
            "real_order_created": False,
        },
    }


def build_report(
    output_dir: Path,
    target_klines_per_symbol: int,
    manifest_rows: Sequence[FetchManifestRow],
    raw_candles: Sequence[KlineCandle],
    feature_rows: Sequence[FeatureLabelRow],
    label_summaries: Sequence[LabelSummaryRow],
) -> R53Report:
    blockers: List[str] = []
    usable_symbols = sum(1 for row in manifest_rows if row.usable)
    request_count = sum(row.request_count for row in manifest_rows)
    success_count = sum(row.successful_public_response_count for row in manifest_rows)
    failure_count = sum(row.fetch_failure_count for row in manifest_rows)
    if failure_count > 0:
        blockers.append("PUBLIC_KLINE_FETCH_FAILURES")
    if usable_symbols < MIN_TARGET_SYMBOLS:
        blockers.append("USABLE_SYMBOL_COUNT_BELOW_TARGET")
    if len(feature_rows) < MIN_TARGET_FEATURE_ROWS_TOTAL:
        blockers.append("FEATURE_LABEL_ROW_COUNT_BELOW_TARGET")
    low_symbol_rows = [row.symbol for row in label_summaries if row.feature_rows < MIN_FEATURE_ROWS_PER_SYMBOL]
    if low_symbol_rows:
        blockers.append("FEATURE_ROWS_PER_SYMBOL_BELOW_MINIMUM")
    cost_values = [row.cost_r_estimate for row in feature_rows]
    long_pos = sum(1 for row in feature_rows if row.long_label > 0)
    short_pos = sum(1 for row in feature_rows if row.short_label > 0)
    either_pos = sum(1 for row in feature_rows if row.long_label > 0 or row.short_label > 0)
    dataset_passed = not blockers and bool(feature_rows)
    decision = (
        "LABEL_FIRST_SIGNAL_QUALITY_DATASET_READY_FOR_FEATURE_ATTRIBUTION_NO_ACTIVATION"
        if dataset_passed else
        "LABEL_FIRST_SIGNAL_QUALITY_DATASET_HELD_DATASET_CONTRACT_NOT_MET_NO_ACTIVATION"
    )
    if dataset_passed:
        next_step = "R53_1_LABEL_FIRST_FEATURE_ATTRIBUTION_NO_ACTIVATION"
    else:
        next_step = "R53_0_RERUN_EXTENDED_1H_PUBLIC_KLINE_DATASET_BUILD_NO_ACTIVATION"
    report_path = output_dir / "r53_0_label_first_signal_quality_rebuild_report.json"
    return R53Report(
        r53_0_status="LABEL_FIRST_SIGNAL_QUALITY_REBUILD_COMPLETED",
        r53_0_decision=decision,
        version=VERSION,
        step_name=STEP_NAME,
        requested_interval=DEFAULT_INTERVAL,
        target_klines_per_symbol=target_klines_per_symbol,
        requested_symbol_count=len(DEFAULT_SYMBOLS),
        usable_symbol_count=usable_symbols,
        raw_kline_count=len(raw_candles),
        feature_label_row_count=len(feature_rows),
        minimum_feature_rows_per_symbol=MIN_FEATURE_ROWS_PER_SYMBOL,
        minimum_target_feature_rows_total=MIN_TARGET_FEATURE_ROWS_TOTAL,
        public_network_request_count=request_count,
        successful_public_response_count=success_count,
        fetch_failure_count=failure_count,
        label_first_dataset_created=bool(feature_rows),
        triple_barrier_labels_created=bool(feature_rows),
        original_r48_features_included_for_attribution_only=True,
        strategy_selected=False,
        signal_candidate_selected=False,
        walk_forward_validation_used=False,
        information_bars_used=False,
        price_extension_signal_used=False,
        r50_r51_signal_used=False,
        median_cost_r_estimate=_round(_median(cost_values), 8),
        average_cost_r_estimate=_round(sum(cost_values) / len(cost_values) if cost_values else 0.0, 8),
        long_positive_label_share=_round(_safe_div(long_pos, len(feature_rows)), 8),
        short_positive_label_share=_round(_safe_div(short_pos, len(feature_rows)), 8),
        either_positive_label_share=_round(_safe_div(either_pos, len(feature_rows)), 8),
        dataset_contract_passed=dataset_passed,
        next_step_allowed=next_step,
        paper_start_allowed=False,
        edge_evidence_approved_for_activation=False,
        runtime_parameters_published=False,
        real_order_created=False,
        blocker_summary=blockers,
        output_dir=str(output_dir),
        report_path=str(report_path),
        feature_dataset_path=str(output_dir / "r53_0_label_first_feature_dataset.csv"),
        raw_kline_path=str(output_dir / "r53_0_1h_public_klines.csv"),
        label_summary_path=str(output_dir / "r53_0_label_summary_by_symbol.csv"),
        feature_dictionary_path=str(output_dir / "r53_0_feature_dictionary.json"),
        public_data_only=True,
        binance_public_klines_only=True,
        real_credentials_loaded=False,
        api_key_required=False,
        api_key_used=False,
        private_endpoint_used=False,
        signed_request_used=False,
        account_endpoint_used=False,
        order_endpoint_used=False,
        withdrawal_endpoint_used=False,
        paper_order_created=False,
        paper_trading_started=False,
        live_trading=False,
        sizing_modified=False,
        xgb_retrained=False,
        parameter_tuning_on_oos=False,
    )


def write_outputs(
    output_dir: Path,
    target_klines_per_symbol: int,
    manifest_rows: Sequence[FetchManifestRow],
    raw_candles: Sequence[KlineCandle],
    feature_rows: Sequence[FeatureLabelRow],
) -> R53Report:
    output_dir.mkdir(parents=True, exist_ok=True)
    summaries = summarize_labels(feature_rows)
    _write_dataclass_csv(output_dir / "r53_0_fetch_manifest.csv", manifest_rows)
    _write_dataclass_csv(output_dir / "r53_0_1h_public_klines.csv", raw_candles)
    _write_dataclass_csv(output_dir / "r53_0_label_first_feature_dataset.csv", feature_rows)
    _write_dataclass_csv(output_dir / "r53_0_label_summary_by_symbol.csv", summaries)
    (output_dir / "r53_0_feature_dictionary.json").write_text(json.dumps(feature_dictionary(), indent=2, sort_keys=True), encoding="utf-8")
    report = build_report(
        output_dir=output_dir,
        target_klines_per_symbol=target_klines_per_symbol,
        manifest_rows=manifest_rows,
        raw_candles=raw_candles,
        feature_rows=feature_rows,
        label_summaries=summaries,
    )
    Path(report.report_path).write_text(json.dumps(asdict(report), indent=2, sort_keys=True), encoding="utf-8")
    return report


def run_label_first_signal_quality_rebuild(
    output_dir: str | Path = "memory/label_first_signal_quality_rebuild_r53_0",
    symbols: Sequence[str] = DEFAULT_SYMBOLS,
    target_klines_per_symbol: int = DEFAULT_TARGET_KLINES_PER_SYMBOL,
    progress: bool = False,
    sleep_seconds: float = 0.02,
) -> R53Report:
    target_klines_per_symbol = max(200, int(target_klines_per_symbol))
    all_candles: List[KlineCandle] = []
    manifest_rows: List[FetchManifestRow] = []
    feature_rows: List[FeatureLabelRow] = []
    for raw_symbol in symbols:
        symbol = validate_symbol(raw_symbol)
        candles, manifest = fetch_symbol_klines_paginated(
            symbol=symbol,
            interval=DEFAULT_INTERVAL,
            target_klines=target_klines_per_symbol,
            progress=progress,
            sleep_seconds=sleep_seconds,
        )
        manifest_rows.append(manifest)
        all_candles.extend(candles)
        if manifest.usable:
            rows = build_feature_label_rows(candles)
            feature_rows.extend(rows)
            if progress:
                print(f"r53_0_progress=feature_label_rows:{symbol}:{len(rows)}")
        elif progress:
            print(f"r53_0_progress=skipped_unusable_symbol:{symbol}:{manifest.reason}")
    return write_outputs(
        output_dir=Path(output_dir),
        target_klines_per_symbol=target_klines_per_symbol,
        manifest_rows=manifest_rows,
        raw_candles=sorted(all_candles, key=lambda c: (c.symbol, c.open_time_ms)),
        feature_rows=sorted(feature_rows, key=lambda r: (r.symbol, r.open_time_ms)),
    )


def generate_fixture_candles(symbol: str = "BTCUSDT", count: int = 1200, interval: str = DEFAULT_INTERVAL) -> List[KlineCandle]:
    symbol = validate_symbol(symbol)
    interval = validate_interval(interval)
    base_time = 1_700_000_000_000
    price = 100.0
    candles: List[KlineCandle] = []
    for idx in range(count):
        drift = math.sin(idx / 34.0) * 0.0025 + math.sin(idx / 9.0) * 0.0012 + (0.00035 if (idx // 180) % 2 == 0 else -0.00025)
        open_price = price
        close_price = max(1.0, open_price * (1.0 + drift))
        high = max(open_price, close_price) * (1.0 + 0.0015 + abs(math.sin(idx / 13.0)) * 0.001)
        low = min(open_price, close_price) * (1.0 - 0.0015 - abs(math.cos(idx / 17.0)) * 0.001)
        volume = 1000.0 + 150.0 * math.sin(idx / 15.0) + (idx % 19) * 7.5
        open_time = base_time + idx * 3_600_000
        close_time = open_time + 3_599_999
        candles.append(KlineCandle(
            symbol=symbol,
            interval=interval,
            open_time_ms=open_time,
            close_time_ms=close_time,
            open=_round(open_price, 10),
            high=_round(high, 10),
            low=_round(low, 10),
            close=_round(close_price, 10),
            volume=_round(volume, 8),
            quote_volume=_round(volume * close_price, 8),
            trade_count=100 + (idx % 50),
        ))
        price = close_price
    return candles


def run_offline_fixture(output_dir: str | Path = "memory/label_first_signal_quality_rebuild_r53_0_fixture") -> R53Report:
    manifest_rows: List[FetchManifestRow] = []
    raw_candles: List[KlineCandle] = []
    feature_rows: List[FeatureLabelRow] = []
    for symbol in DEFAULT_SYMBOLS:
        candles = generate_fixture_candles(symbol=symbol, count=1200)
        raw_candles.extend(candles)
        feature_rows.extend(build_feature_label_rows(candles))
        manifest_rows.append(FetchManifestRow(
            symbol=symbol,
            interval=DEFAULT_INTERVAL,
            target_klines=1200,
            fetched_klines=len(candles),
            request_count=0,
            successful_public_response_count=0,
            fetch_failure_count=0,
            first_open_time_utc=candles[0].open_time_iso,
            latest_close_time_utc=candles[-1].close_time_iso,
            latest_candle_age_minutes=0.0,
            usable=True,
            reason="OFFLINE_FIXTURE_FOR_TESTS_NOT_EDGE_APPROVAL",
        ))
    return write_outputs(
        output_dir=Path(output_dir),
        target_klines_per_symbol=1200,
        manifest_rows=manifest_rows,
        raw_candles=raw_candles,
        feature_rows=feature_rows,
    )


def main(argv: Optional[Sequence[str]] = None) -> R53Report:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--output-dir", default="memory/label_first_signal_quality_rebuild_r53_0")
    parser.add_argument("--target-klines-per-symbol", type=int, default=DEFAULT_TARGET_KLINES_PER_SYMBOL)
    parser.add_argument("--smoke", action="store_true", help="Fetch 1,000 public 1h klines per symbol for a faster data-contract smoke run.")
    parser.add_argument("--offline-fixture", action="store_true", help="Use deterministic fixture data for local tool validation only; not an approval run.")
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    output_dir = Path(args.output_dir)
    if output_dir.exists() and args.overwrite_output:
        for child in sorted(output_dir.glob("*")):
            if child.is_file():
                child.unlink()
    if args.offline_fixture:
        report = run_offline_fixture(output_dir=output_dir)
    else:
        target = SMOKE_TARGET_KLINES_PER_SYMBOL if args.smoke else int(args.target_klines_per_symbol)
        report = run_label_first_signal_quality_rebuild(
            output_dir=output_dir,
            symbols=DEFAULT_SYMBOLS,
            target_klines_per_symbol=target,
            progress=args.progress,
        )
    print(f"r53_0_status={report.r53_0_status}")
    print(f"r53_0_decision={report.r53_0_decision}")
    print(f"version={report.version}")
    print(f"requested_interval={report.requested_interval}")
    print(f"target_klines_per_symbol={report.target_klines_per_symbol}")
    print(f"raw_kline_count={report.raw_kline_count}")
    print(f"feature_label_row_count={report.feature_label_row_count}")
    print(f"usable_symbol_count={report.usable_symbol_count}")
    print(f"public_network_request_count={report.public_network_request_count}")
    print(f"fetch_failure_count={report.fetch_failure_count}")
    print(f"median_cost_r_estimate={report.median_cost_r_estimate}")
    print(f"long_positive_label_share={report.long_positive_label_share}")
    print(f"short_positive_label_share={report.short_positive_label_share}")
    print(f"either_positive_label_share={report.either_positive_label_share}")
    print(f"dataset_contract_passed={report.dataset_contract_passed}")
    print(f"next_step_allowed={report.next_step_allowed}")
    print(f"paper_start_allowed={report.paper_start_allowed}")
    print(f"real_order_created={report.real_order_created}")
    print(f"runtime_parameters_published={report.runtime_parameters_published}")
    print(f"blocker_summary={report.blocker_summary}")
    return report


if __name__ == "__main__":
    main()
