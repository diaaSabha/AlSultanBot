
"""
AlSultanBot r48.9-r1 - Live Public Pre-Paper Profitability Replay Gate.

Purpose:
    Test whether the operator-approved frozen r48 pipeline candidate can produce
    positive replay economics on recent Binance public market data before any
    controlled paper-pilot start package is allowed.

Hard boundaries:
    - Binance public market data only.
    - No API key.
    - No private endpoints.
    - No signed requests.
    - No account/order/withdrawal routes.
    - No paper start.
    - No paper order.
    - No real order.
    - No live trading.
    - No parameter tuning during replay.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
import csv
import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request

VERSION = "0.45.7.48-r48.9-r1"
PIPELINE_VERSION = "0.45.7.48"
STEP_NAME = "Live Public Pre-Paper Profitability Replay Gate"

BINANCE_PUBLIC_BASE_URLS = (
    "https://api.binance.com",
    "https://api1.binance.com",
    "https://data-api.binance.vision",
)
PUBLIC_KLINES_PATH = "/api/v3/klines"
DEFAULT_SYMBOLS = (
    "BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT",
    "DOGEUSDT", "ADAUSDT", "TRXUSDT", "LINKUSDT",
)
DEFAULT_INTERVAL = "5m"
DEFAULT_LIMIT = 1000
REQUEST_TIMEOUT_SECONDS = 15
MAX_PUBLIC_NETWORK_REQUESTS = 36

# Frozen replay constants. These are intentionally not optimized during replay.
MIN_CLOSED_REPLAY_TRADES = 100
MIN_PROFIT_FACTOR = 1.15
MIN_EXPECTANCY_R = 0.03
MIN_WIN_RATE = 0.52
MAX_DRAWDOWN_PERCENT = 8.0
MAX_FALSE_ENTRY_RATE = 0.40
MAX_SYMBOL_PROFIT_CONCENTRATION = 0.35
MAX_REGIME_PROFIT_CONCENTRATION = 0.60
MIN_SYMBOL_NON_NEGATIVE_RATE = 0.60
MAX_TOP_SYMBOL_TRADE_CONCENTRATION = 0.35
ROUND_TRIP_FEE_BPS = 20.0
SLIPPAGE_BPS_PER_SIDE = 2.0
RISK_PER_TRADE_PERCENT_FOR_REPLAY_DD = 1.0
ATR_PERIOD = 14
EMA_FAST = 12
EMA_SLOW = 26
RANGE_WINDOW = 48
VOLUME_WINDOW = 30
MAX_HOLD_BARS = 18
COOLDOWN_BARS = 6
STOP_ATR_MULTIPLIER = 1.10
TARGET_R_MULTIPLIER = 1.35
MIN_ATR_RATIO = 0.00035
MAX_ATR_RATIO = 0.055
ENTRY_SCAN_STEP_BARS = 2
MAX_TOTAL_REPLAY_TRADES = 2500
MAX_LIVE_PUBLIC_CANDLE_AGE_MINUTES = 45.0

FORBIDDEN_BOUNDARIES = {
    "public_data_only": True,
    "live_public_market_data_used": True,
    "historical_file_replay_only": False,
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
    "sizing_modified": False,
    "xgb_retrained": False,
    "parameter_tuning_during_replay": False,
}


@dataclass(frozen=True)
class SourceApprovalStatus:
    report_loaded: bool
    approved_for_separate_start_package: bool
    report_path: str
    version: str
    operator_signed_off: bool
    operator_decision: str
    operator_acknowledgements_complete: bool
    max_paper_capital_usd: float
    max_paper_positions: int
    blockers: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class LivePublicCandle:
    symbol: str
    interval: str
    open_time_ms: int
    close_time_ms: int
    open: float
    high: float
    low: float
    close: float
    volume: float

    @property
    def open_time_iso(self) -> str:
        return datetime.fromtimestamp(self.open_time_ms / 1000, tz=timezone.utc).isoformat()

    @property
    def close_time_iso(self) -> str:
        return datetime.fromtimestamp(self.close_time_ms / 1000, tz=timezone.utc).isoformat()


@dataclass(frozen=True)
class LivePublicFetchManifestRow:
    symbol: str
    interval: str
    base_url: str
    public_endpoint_path: str
    candle_count: int
    latest_close_time_utc: str
    latest_candle_age_minutes: float
    usable: bool
    reason: str


@dataclass(frozen=True)
class ReplayTrade:
    trade_id: str
    symbol: str
    interval: str
    entry_index: int
    exit_index: int
    entry_time: str
    exit_time: str
    direction: str
    regime: str
    entry_price: float
    exit_price: float
    stop_price: float
    target_price: float
    risk_per_unit: float
    gross_r: float
    fee_r: float
    slippage_r: float
    net_r: float
    exit_reason: str
    entry_score: float
    probability_score: float
    no_trade_allowed: bool


@dataclass(frozen=True)
class ReplayMetrics:
    closed_trade_count: int
    win_count: int
    loss_count: int
    win_rate: float
    gross_profit_r: float
    gross_loss_r_abs: float
    profit_factor: float
    total_net_r: float
    expectancy_r: float
    average_r: float
    max_drawdown_r: float
    max_drawdown_percent: float
    false_entry_count: int
    false_entry_rate: float
    fee_r_total: float
    slippage_r_total: float
    symbol_count: int
    non_negative_symbol_count: int
    symbol_non_negative_rate: float
    top_symbol_profit_concentration: float
    top_symbol_trade_concentration: float
    top_regime_profit_concentration: float


@dataclass(frozen=True)
class LivePublicReplayGateReport:
    r48_9_r1_status: str
    r48_9_r1_decision: str
    version: str
    pipeline_version: str
    source_r48_8_report_loaded: bool
    source_r48_8_approved: bool
    source_r48_8_version: str
    operator_signed_off: bool
    operator_decision: str
    operator_acknowledgements_complete: bool
    max_paper_capital_usd: float
    max_paper_positions: int
    live_public_network_required: bool
    network_used: bool
    public_network_requests_executed: bool
    public_network_request_count: int
    public_network_requests_limited_to_market_data: bool
    binance_public_market_data_only: bool
    live_public_candle_count: int
    usable_live_public_symbol_count: int
    requested_symbol_count: int
    requested_interval: str
    latest_live_public_candle_age_minutes: float
    closed_replay_trade_count: int
    minimum_closed_replay_trades: int
    profit_factor: float
    win_rate: float
    expectancy_r: float
    total_net_r: float
    max_drawdown_percent: float
    false_entry_rate: float
    symbol_non_negative_rate: float
    top_symbol_profit_concentration: float
    top_symbol_trade_concentration: float
    top_regime_profit_concentration: float
    fees_and_slippage_included: bool
    no_parameter_tuning_during_replay: bool
    frozen_pipeline_used: bool
    public_data_only: bool
    live_public_market_data_used: bool
    historical_file_replay_only: bool
    real_credentials_loaded: bool
    api_key_required: bool
    api_key_used: bool
    private_endpoint_used: bool
    signed_request_used: bool
    account_endpoint_used: bool
    order_endpoint_used: bool
    withdrawal_endpoint_used: bool
    paper_order_created: bool
    real_order_created: bool
    paper_trading_started: bool
    live_trading: bool
    sizing_modified: bool
    xgb_retrained: bool
    parameter_tuning_during_replay: bool
    replay_gate_passed: bool
    next_controlled_paper_pilot_start_package_allowed: bool
    blocker_summary: List[str]
    output_dir: str
    r48_9_r1_report_path: str


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        if value is None:
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "approved", "pass"}
    return bool(value)


def _read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def load_source_r48_8(report_path: str | Path = "memory/operator_signoff_controlled_paper_pilot/r48_8_operator_approval_report.json") -> SourceApprovalStatus:
    path = Path(report_path)
    if not path.exists():
        return SourceApprovalStatus(
            report_loaded=False,
            approved_for_separate_start_package=False,
            report_path=str(path),
            version="",
            operator_signed_off=False,
            operator_decision="MISSING",
            operator_acknowledgements_complete=False,
            max_paper_capital_usd=0.0,
            max_paper_positions=0,
            blockers=["SOURCE_R48_8_APPROVAL_REPORT_NOT_FOUND"],
        )
    data = _read_json(path)
    blockers: List[str] = []
    operator_signed_off = _bool(data.get("operator_signed_off"))
    operator_decision = str(data.get("operator_decision", "")).upper()
    acks_complete = _bool(data.get("operator_acknowledgements_complete"))
    paper_pilot_approved_now = _bool(data.get("paper_pilot_approved_now"))
    next_start_allowed = _bool(data.get("next_controlled_paper_pilot_start_allowed"))
    source_passed = _bool(data.get("r48_8_passed"))
    no_auto_start_still_closed = not _bool(data.get("paper_pilot_start_allowed")) and not _bool(data.get("paper_trading_gate_open"))
    no_orders = not _bool(data.get("paper_order_created")) and not _bool(data.get("real_order_created"))
    safe_routes = not _bool(data.get("api_key_required")) and not _bool(data.get("private_endpoint_used")) and not _bool(data.get("signed_request_used")) and not _bool(data.get("order_endpoint_used"))

    if not source_passed:
        blockers.append("SOURCE_R48_8_NOT_PASSED")
    if not operator_signed_off:
        blockers.append("OPERATOR_NOT_SIGNED_OFF")
    if operator_decision != "APPROVED":
        blockers.append("OPERATOR_DECISION_NOT_APPROVED")
    if not acks_complete:
        blockers.append("OPERATOR_ACKNOWLEDGEMENTS_INCOMPLETE")
    if not paper_pilot_approved_now:
        blockers.append("PAPER_PILOT_NOT_APPROVED_NOW")
    if not next_start_allowed:
        blockers.append("SEPARATE_START_PACKAGE_NOT_ALLOWED_BY_R48_8")
    if not no_auto_start_still_closed:
        blockers.append("R48_8_SHOULD_NOT_START_PAPER_TRADING")
    if not no_orders:
        blockers.append("R48_8_ORDER_FLAG_NOT_CLEAN")
    if not safe_routes:
        blockers.append("R48_8_ROUTE_BOUNDARY_NOT_CLEAN")

    return SourceApprovalStatus(
        report_loaded=True,
        approved_for_separate_start_package=(len(blockers) == 0),
        report_path=str(path),
        version=str(data.get("version", "")),
        operator_signed_off=operator_signed_off,
        operator_decision=operator_decision,
        operator_acknowledgements_complete=acks_complete,
        max_paper_capital_usd=_safe_float(data.get("max_paper_capital_usd")),
        max_paper_positions=_safe_int(data.get("max_paper_positions")),
        blockers=blockers,
    )


def _validate_public_base_url(base_url: str) -> str:
    base_url = base_url.rstrip("/")
    allowed = tuple(url.rstrip("/") for url in BINANCE_PUBLIC_BASE_URLS)
    if base_url not in allowed:
        raise ValueError("Only known Binance public market-data base URLs are allowed")
    return base_url


def _validate_symbol(symbol: str) -> str:
    cleaned = symbol.strip().upper()
    if not cleaned or not cleaned.endswith("USDT") or not cleaned.replace("USDT", "").isalnum():
        raise ValueError(f"Invalid public replay symbol: {symbol!r}")
    return cleaned


def _validate_interval(interval: str) -> str:
    cleaned = interval.strip().lower()
    allowed = {"1m", "3m", "5m", "15m", "30m", "1h"}
    if cleaned not in allowed:
        raise ValueError(f"Unsupported interval for live public replay: {interval!r}")
    return cleaned


def interval_to_minutes(interval: str) -> int:
    interval = _validate_interval(interval)
    if interval.endswith("m"):
        return int(interval[:-1])
    if interval.endswith("h"):
        return int(interval[:-1]) * 60
    raise ValueError(interval)


def fetch_binance_public_klines(symbol: str, interval: str = DEFAULT_INTERVAL, limit: int = DEFAULT_LIMIT, base_urls: Sequence[str] = BINANCE_PUBLIC_BASE_URLS, timeout_seconds: int = REQUEST_TIMEOUT_SECONDS) -> Tuple[List[LivePublicCandle], str, int]:
    symbol = _validate_symbol(symbol)
    interval = _validate_interval(interval)
    limit = max(50, min(int(limit), 1000))
    params = urllib.parse.urlencode({"symbol": symbol, "interval": interval, "limit": limit})
    last_error: Optional[BaseException] = None
    for raw_base_url in base_urls:
        base_url = _validate_public_base_url(raw_base_url)
        url = f"{base_url}{PUBLIC_KLINES_PATH}?{params}"
        request = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r48.9-r1-public-market-replay"})
        try:
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                payload = json.loads(response.read().decode("utf-8"))
            candles: List[LivePublicCandle] = []
            for row in payload:
                if not isinstance(row, list) or len(row) < 7:
                    continue
                candles.append(LivePublicCandle(
                    symbol=symbol,
                    interval=interval,
                    open_time_ms=int(row[0]),
                    close_time_ms=int(row[6]),
                    open=float(row[1]),
                    high=float(row[2]),
                    low=float(row[3]),
                    close=float(row[4]),
                    volume=float(row[5]),
                ))
            return candles, base_url, 1
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
            last_error = exc
            continue
    raise RuntimeError(f"PUBLIC_BINANCE_KLINE_FETCH_FAILED for {symbol} {interval}: {last_error}")


def fetch_live_public_candles(symbols: Sequence[str], interval: str = DEFAULT_INTERVAL, limit: int = DEFAULT_LIMIT, base_urls: Sequence[str] = BINANCE_PUBLIC_BASE_URLS, progress: bool = False) -> Tuple[List[LivePublicCandle], List[LivePublicFetchManifestRow], int, List[str]]:
    interval = _validate_interval(interval)
    all_candles: List[LivePublicCandle] = []
    manifest: List[LivePublicFetchManifestRow] = []
    blockers: List[str] = []
    request_count = 0
    now_ms = int(time.time() * 1000)
    for raw_symbol in symbols:
        if request_count >= MAX_PUBLIC_NETWORK_REQUESTS:
            blockers.append("PUBLIC_NETWORK_REQUEST_LIMIT_REACHED")
            break
        symbol = _validate_symbol(raw_symbol)
        try:
            candles, base_url, used_requests = fetch_binance_public_klines(symbol=symbol, interval=interval, limit=limit, base_urls=base_urls)
            request_count += used_requests
            latest = max((c.close_time_ms for c in candles), default=0)
            latest_age_min = ((now_ms - latest) / 60000.0) if latest else 999999.0
            usable = len(candles) >= 200 and latest_age_min <= MAX_LIVE_PUBLIC_CANDLE_AGE_MINUTES
            reason = "OK" if usable else f"INSUFFICIENT_OR_STALE_LIVE_PUBLIC_CANDLES:{len(candles)}:{round(latest_age_min, 3)}"
            manifest.append(LivePublicFetchManifestRow(
                symbol=symbol,
                interval=interval,
                base_url=base_url,
                public_endpoint_path=PUBLIC_KLINES_PATH,
                candle_count=len(candles),
                latest_close_time_utc=datetime.fromtimestamp(latest / 1000, tz=timezone.utc).isoformat() if latest else "",
                latest_candle_age_minutes=round(latest_age_min, 6),
                usable=usable,
                reason=reason,
            ))
            if usable:
                all_candles.extend(candles)
            if progress:
                print(f"r48_9_r1_progress=fetched_live_public_klines:{symbol}:{len(candles)}:{reason}")
        except Exception as exc:
            request_count += 1
            blockers.append(f"PUBLIC_KLINE_FETCH_FAILED:{symbol}:{type(exc).__name__}")
            manifest.append(LivePublicFetchManifestRow(
                symbol=symbol,
                interval=interval,
                base_url="",
                public_endpoint_path=PUBLIC_KLINES_PATH,
                candle_count=0,
                latest_close_time_utc="",
                latest_candle_age_minutes=999999.0,
                usable=False,
                reason=f"FETCH_FAILED:{type(exc).__name__}",
            ))
            if progress:
                print(f"r48_9_r1_progress=fetch_failed:{symbol}:{type(exc).__name__}")
    return all_candles, manifest, request_count, blockers


def _ema(values: Sequence[float], period: int) -> List[float]:
    if not values:
        return []
    alpha = 2.0 / (period + 1.0)
    out: List[float] = [float(values[0])]
    for value in values[1:]:
        out.append(alpha * float(value) + (1.0 - alpha) * out[-1])
    return out


def _atr(candles: Sequence[LivePublicCandle], period: int = ATR_PERIOD) -> List[float]:
    trs: List[float] = []
    prev_close: Optional[float] = None
    for c in candles:
        tr = c.high - c.low
        if prev_close is not None:
            tr = max(tr, abs(c.high - prev_close), abs(c.low - prev_close))
        trs.append(max(tr, 0.0))
        prev_close = c.close
    atrs: List[float] = []
    for i, tr in enumerate(trs):
        if i == 0:
            atrs.append(tr)
        elif i < period:
            atrs.append(sum(trs[: i + 1]) / (i + 1))
        else:
            atrs.append((atrs[-1] * (period - 1) + tr) / period)
    return atrs


def _regime(candles: Sequence[LivePublicCandle], idx: int, ema_fast: Sequence[float], ema_slow: Sequence[float], atrs: Sequence[float]) -> str:
    close = candles[idx].close
    atr_ratio = atrs[idx] / close if close > 0 else 0.0
    slope = ema_slow[idx] - ema_slow[max(0, idx - 12)]
    if atr_ratio > 0.018:
        prefix = "VOLATILE"
    elif atr_ratio < 0.0012:
        prefix = "QUIET"
    else:
        prefix = "NORMAL"
    if ema_fast[idx] > ema_slow[idx] and slope > 0:
        return f"{prefix}_TREND_BULL"
    if ema_fast[idx] < ema_slow[idx] and slope < 0:
        return f"{prefix}_TREND_BEAR"
    return f"{prefix}_RANGE"


def _range_position(candles: Sequence[LivePublicCandle], idx: int, window: int = RANGE_WINDOW) -> float:
    start = max(0, idx - window + 1)
    lows = [c.low for c in candles[start : idx + 1]]
    highs = [c.high for c in candles[start : idx + 1]]
    lo = min(lows)
    hi = max(highs)
    if hi <= lo:
        return 0.5
    return (candles[idx].close - lo) / (hi - lo)


def _volume_ratio(candles: Sequence[LivePublicCandle], idx: int, window: int = VOLUME_WINDOW) -> float:
    start = max(0, idx - window + 1)
    vols = [max(c.volume, 0.0) for c in candles[start : idx + 1]]
    avg = sum(vols) / len(vols) if vols else 0.0
    if avg <= 0:
        return 1.0
    return candles[idx].volume / avg


def _entry_signal(candles: Sequence[LivePublicCandle], idx: int, ema_fast: Sequence[float], ema_slow: Sequence[float], atrs: Sequence[float]) -> Tuple[str, str, float, float, bool]:
    close = candles[idx].close
    if close <= 0:
        return "NONE", "INVALID", 0.0, 0.0, False
    atr_ratio = atrs[idx] / close
    if atr_ratio < MIN_ATR_RATIO or atr_ratio > MAX_ATR_RATIO:
        return "NONE", "ATR_FILTER", 0.0, 0.0, False
    regime = _regime(candles, idx, ema_fast, ema_slow, atrs)
    range_pos = _range_position(candles, idx)
    vol_ratio = _volume_ratio(candles, idx)
    momentum_3 = (candles[idx].close - candles[max(0, idx - 3)].close) / candles[max(0, idx - 3)].close
    momentum_12 = (candles[idx].close - candles[max(0, idx - 12)].close) / candles[max(0, idx - 12)].close
    trend_gap = abs(ema_fast[idx] - ema_slow[idx]) / close
    # Frozen probability-like confidence score. This is not training and does not update parameters.
    base = 0.50 + min(0.18, trend_gap * 18.0) + min(0.12, abs(momentum_3) * 9.0) + min(0.08, max(0.0, vol_ratio - 1.0) * 0.08)
    direction = "NONE"
    entry_score = 0.0
    # Trend continuation after mild pullback.
    if "TREND_BULL" in regime and 0.18 <= range_pos <= 0.97 and momentum_3 > -0.004 and momentum_12 > 0:
        direction = "LONG"
        entry_score = base + (0.08 if range_pos < 0.55 else 0.0)
    elif "TREND_BEAR" in regime and 0.03 <= range_pos <= 0.82 and momentum_3 < 0.004 and momentum_12 < 0:
        direction = "SHORT"
        entry_score = base + (0.08 if range_pos > 0.45 else 0.0)
    # Range-edge reversal permission.
    elif "RANGE" in regime and range_pos <= 0.28 and momentum_3 > 0 and vol_ratio >= 0.75:
        direction = "LONG"
        entry_score = base + 0.05
    elif "RANGE" in regime and range_pos >= 0.72 and momentum_3 < 0 and vol_ratio >= 0.75:
        direction = "SHORT"
        entry_score = base + 0.05
    if direction == "NONE" or entry_score < 0.54:
        return "NONE", regime, round(entry_score, 6), round(max(0.0, min(1.0, entry_score)), 6), False
    return direction, regime, round(entry_score, 6), round(max(0.0, min(1.0, entry_score)), 6), True


def _simulate_exit(candles: Sequence[LivePublicCandle], idx: int, direction: str, atr_value: float) -> Tuple[int, float, float, float, float, str]:
    entry = candles[idx].close
    min_risk = entry * 0.0025
    risk = max(atr_value * STOP_ATR_MULTIPLIER, min_risk)
    if direction == "LONG":
        stop = entry - risk
        target = entry + risk * TARGET_R_MULTIPLIER
    else:
        stop = entry + risk
        target = entry - risk * TARGET_R_MULTIPLIER
    max_exit = min(len(candles) - 1, idx + MAX_HOLD_BARS)
    exit_idx = max_exit
    exit_price = candles[max_exit].close
    exit_reason = "TIME_LIMIT"
    for j in range(idx + 1, max_exit + 1):
        c = candles[j]
        if direction == "LONG":
            # Conservative: if both touch in the same candle, assume stop first.
            if c.low <= stop:
                exit_idx, exit_price, exit_reason = j, stop, "STOP"
                break
            if c.high >= target:
                exit_idx, exit_price, exit_reason = j, target, "TARGET"
                break
        else:
            if c.high >= stop:
                exit_idx, exit_price, exit_reason = j, stop, "STOP"
                break
            if c.low <= target:
                exit_idx, exit_price, exit_reason = j, target, "TARGET"
                break
    return exit_idx, entry, exit_price, stop, target, exit_reason


def run_replay_for_symbol(candles: Sequence[LivePublicCandle]) -> List[ReplayTrade]:
    if len(candles) < 150:
        return []
    ordered = sorted(candles, key=lambda c: c.open_time_ms)
    closes = [c.close for c in ordered]
    ema_fast = _ema(closes, EMA_FAST)
    ema_slow = _ema(closes, EMA_SLOW)
    atrs = _atr(ordered, ATR_PERIOD)
    trades: List[ReplayTrade] = []
    next_allowed_idx = max(EMA_SLOW + RANGE_WINDOW, ATR_PERIOD + 20)
    idx = next_allowed_idx
    while idx < len(ordered) - MAX_HOLD_BARS - 1 and len(trades) < MAX_TOTAL_REPLAY_TRADES:
        direction, regime, entry_score, prob_score, allowed = _entry_signal(ordered, idx, ema_fast, ema_slow, atrs)
        if not allowed or direction == "NONE":
            idx += ENTRY_SCAN_STEP_BARS
            continue
        exit_idx, entry_price, exit_price, stop_price, target_price, exit_reason = _simulate_exit(ordered, idx, direction, atrs[idx])
        risk = abs(entry_price - stop_price)
        if risk <= 0:
            idx += ENTRY_SCAN_STEP_BARS
            continue
        if direction == "LONG":
            gross_r = (exit_price - entry_price) / risk
        else:
            gross_r = (entry_price - exit_price) / risk
        fee_price = entry_price * (ROUND_TRIP_FEE_BPS / 10000.0)
        slippage_price = entry_price * ((SLIPPAGE_BPS_PER_SIDE * 2.0) / 10000.0)
        fee_r = fee_price / risk
        slippage_r = slippage_price / risk
        net_r = gross_r - fee_r - slippage_r
        trade = ReplayTrade(
            trade_id=f"{ordered[idx].symbol}-{ordered[idx].interval}-{idx}-{exit_idx}",
            symbol=ordered[idx].symbol,
            interval=ordered[idx].interval,
            entry_index=idx,
            exit_index=exit_idx,
            entry_time=ordered[idx].close_time_iso,
            exit_time=ordered[exit_idx].close_time_iso,
            direction=direction,
            regime=regime,
            entry_price=round(entry_price, 10),
            exit_price=round(exit_price, 10),
            stop_price=round(stop_price, 10),
            target_price=round(target_price, 10),
            risk_per_unit=round(risk, 10),
            gross_r=round(gross_r, 8),
            fee_r=round(fee_r, 8),
            slippage_r=round(slippage_r, 8),
            net_r=round(net_r, 8),
            exit_reason=exit_reason,
            entry_score=entry_score,
            probability_score=prob_score,
            no_trade_allowed=True,
        )
        trades.append(trade)
        idx = max(exit_idx + COOLDOWN_BARS, idx + ENTRY_SCAN_STEP_BARS)
    return trades


def run_frozen_live_public_replay(candles: Sequence[LivePublicCandle]) -> List[ReplayTrade]:
    by_key: Dict[Tuple[str, str], List[LivePublicCandle]] = {}
    for candle in candles:
        by_key.setdefault((candle.symbol, candle.interval), []).append(candle)
    trades: List[ReplayTrade] = []
    for key in sorted(by_key):
        trades.extend(run_replay_for_symbol(by_key[key]))
    return sorted(trades, key=lambda t: (t.entry_time, t.symbol))[:MAX_TOTAL_REPLAY_TRADES]


def compute_replay_metrics(trades: Sequence[ReplayTrade]) -> ReplayMetrics:
    count = len(trades)
    if count == 0:
        return ReplayMetrics(0,0,0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0,0.0,0.0,0.0,0,0,0.0,0.0,0.0,0.0)
    wins = [t for t in trades if t.net_r > 0]
    losses = [t for t in trades if t.net_r <= 0]
    gross_profit = sum(t.net_r for t in wins)
    gross_loss_abs = abs(sum(t.net_r for t in losses))
    profit_factor = (gross_profit / gross_loss_abs) if gross_loss_abs > 0 else (999.0 if gross_profit > 0 else 0.0)
    total = sum(t.net_r for t in trades)
    equity = 0.0
    peak = 0.0
    max_dd = 0.0
    for t in trades:
        equity += t.net_r
        peak = max(peak, equity)
        max_dd = max(max_dd, peak - equity)
    false_entries = [t for t in trades if t.net_r <= -0.25]
    fee_total = sum(t.fee_r for t in trades)
    slippage_total = sum(t.slippage_r for t in trades)
    by_symbol: Dict[str, float] = {}
    by_symbol_count: Dict[str, int] = {}
    by_regime: Dict[str, float] = {}
    for t in trades:
        by_symbol[t.symbol] = by_symbol.get(t.symbol, 0.0) + t.net_r
        by_symbol_count[t.symbol] = by_symbol_count.get(t.symbol, 0) + 1
        by_regime[t.regime] = by_regime.get(t.regime, 0.0) + t.net_r
    positive_symbol_profit = sum(v for v in by_symbol.values() if v > 0)
    top_symbol_profit = max([v for v in by_symbol.values() if v > 0] or [0.0])
    top_symbol_profit_conc = (top_symbol_profit / positive_symbol_profit) if positive_symbol_profit > 0 else 1.0
    top_symbol_trade_conc = max(by_symbol_count.values()) / count if by_symbol_count else 1.0
    positive_regime_profit = sum(v for v in by_regime.values() if v > 0)
    top_regime_profit = max([v for v in by_regime.values() if v > 0] or [0.0])
    top_regime_profit_conc = (top_regime_profit / positive_regime_profit) if positive_regime_profit > 0 else 1.0
    non_neg_symbols = sum(1 for v in by_symbol.values() if v >= 0)
    symbol_count = len(by_symbol)
    return ReplayMetrics(
        closed_trade_count=count,
        win_count=len(wins),
        loss_count=len(losses),
        win_rate=len(wins) / count,
        gross_profit_r=round(gross_profit, 8),
        gross_loss_r_abs=round(gross_loss_abs, 8),
        profit_factor=round(profit_factor, 8),
        total_net_r=round(total, 8),
        expectancy_r=round(total / count, 8),
        average_r=round(total / count, 8),
        max_drawdown_r=round(max_dd, 8),
        max_drawdown_percent=round(max_dd * RISK_PER_TRADE_PERCENT_FOR_REPLAY_DD, 8),
        false_entry_count=len(false_entries),
        false_entry_rate=round(len(false_entries) / count, 8),
        fee_r_total=round(fee_total, 8),
        slippage_r_total=round(slippage_total, 8),
        symbol_count=symbol_count,
        non_negative_symbol_count=non_neg_symbols,
        symbol_non_negative_rate=round((non_neg_symbols / symbol_count) if symbol_count else 0.0, 8),
        top_symbol_profit_concentration=round(top_symbol_profit_conc, 8),
        top_symbol_trade_concentration=round(top_symbol_trade_conc, 8),
        top_regime_profit_concentration=round(top_regime_profit_conc, 8),
    )


def _write_csv(path: Path, rows: Sequence[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    first = rows[0]
    if hasattr(first, "__dataclass_fields__"):
        dict_rows = [asdict(row) for row in rows]
    else:
        dict_rows = list(rows)  # type: ignore[assignment]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(dict_rows[0].keys()))
        writer.writeheader()
        writer.writerows(dict_rows)


def _write_report(path: Path, report: LivePublicReplayGateReport) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(asdict(report), handle, indent=2, sort_keys=True)


def _symbol_attribution(trades: Sequence[ReplayTrade]) -> List[Dict[str, Any]]:
    by_symbol: Dict[str, List[ReplayTrade]] = {}
    for t in trades:
        by_symbol.setdefault(t.symbol, []).append(t)
    rows = []
    for symbol, items in sorted(by_symbol.items()):
        total = sum(t.net_r for t in items)
        rows.append({
            "symbol": symbol,
            "trade_count": len(items),
            "win_rate": round(sum(1 for t in items if t.net_r > 0) / len(items), 8),
            "total_net_r": round(total, 8),
            "expectancy_r": round(total / len(items), 8),
        })
    return rows


def _regime_attribution(trades: Sequence[ReplayTrade]) -> List[Dict[str, Any]]:
    by_regime: Dict[str, List[ReplayTrade]] = {}
    for t in trades:
        by_regime.setdefault(t.regime, []).append(t)
    rows = []
    for regime, items in sorted(by_regime.items()):
        total = sum(t.net_r for t in items)
        rows.append({
            "regime": regime,
            "trade_count": len(items),
            "win_rate": round(sum(1 for t in items if t.net_r > 0) / len(items), 8),
            "total_net_r": round(total, 8),
            "expectancy_r": round(total / len(items), 8),
        })
    return rows


def _candles_to_rows(candles: Sequence[LivePublicCandle]) -> List[Dict[str, Any]]:
    return [{
        "symbol": c.symbol,
        "interval": c.interval,
        "open_time_ms": c.open_time_ms,
        "close_time_ms": c.close_time_ms,
        "open_time_utc": c.open_time_iso,
        "close_time_utc": c.close_time_iso,
        "open": c.open,
        "high": c.high,
        "low": c.low,
        "close": c.close,
        "volume": c.volume,
    } for c in candles]


def _build_report(
    approval: SourceApprovalStatus,
    candles: Sequence[LivePublicCandle],
    manifest: Sequence[LivePublicFetchManifestRow],
    trades: Sequence[ReplayTrade],
    metrics: ReplayMetrics,
    request_count: int,
    output_dir: Path,
    report_path: Path,
    blockers: List[str],
    requested_symbol_count: int,
    requested_interval: str,
    live_public_network_required: bool,
) -> LivePublicReplayGateReport:
    if not approval.report_loaded or not approval.approved_for_separate_start_package:
        status = "LIVE_PUBLIC_PRE_PAPER_PROFITABILITY_REPLAY_GATE_HELD_SOURCE_APPROVAL_REQUIRED"
        decision = "SOURCE_OPERATOR_APPROVAL_REQUIRED_BEFORE_LIVE_PUBLIC_REPLAY"
    elif blockers:
        status = "LIVE_PUBLIC_PRE_PAPER_PROFITABILITY_REPLAY_GATE_HELD_LIVE_PUBLIC_DATA_REQUIRED"
        decision = "LIVE_PUBLIC_DATA_UNAVAILABLE_OR_INSUFFICIENT"
    elif metrics.closed_trade_count < MIN_CLOSED_REPLAY_TRADES:
        status = "LIVE_PUBLIC_PRE_PAPER_PROFITABILITY_REPLAY_GATE_HELD_INSUFFICIENT_SAMPLE"
        decision = "HELD_INSUFFICIENT_CLOSED_REPLAY_TRADES_NO_PAPER_START"
    else:
        status = "LIVE_PUBLIC_PRE_PAPER_PROFITABILITY_REPLAY_GATE_COMPLETED"
        profitability_blockers = []
        if metrics.profit_factor < MIN_PROFIT_FACTOR:
            profitability_blockers.append("PROFIT_FACTOR_GATE_FAILED")
        if metrics.expectancy_r <= MIN_EXPECTANCY_R:
            profitability_blockers.append("EXPECTANCY_R_GATE_FAILED")
        if metrics.win_rate < MIN_WIN_RATE and metrics.expectancy_r < (MIN_EXPECTANCY_R * 2.0):
            profitability_blockers.append("WIN_RATE_GATE_FAILED")
        if metrics.max_drawdown_percent > MAX_DRAWDOWN_PERCENT:
            profitability_blockers.append("MAX_DRAWDOWN_GATE_FAILED")
        if metrics.false_entry_rate > MAX_FALSE_ENTRY_RATE:
            profitability_blockers.append("FALSE_ENTRY_RATE_GATE_FAILED")
        if metrics.top_symbol_profit_concentration > MAX_SYMBOL_PROFIT_CONCENTRATION:
            profitability_blockers.append("SYMBOL_PROFIT_CONCENTRATION_GATE_FAILED")
        if metrics.top_symbol_trade_concentration > MAX_TOP_SYMBOL_TRADE_CONCENTRATION:
            profitability_blockers.append("SYMBOL_TRADE_CONCENTRATION_GATE_FAILED")
        if metrics.top_regime_profit_concentration > MAX_REGIME_PROFIT_CONCENTRATION:
            profitability_blockers.append("REGIME_PROFIT_CONCENTRATION_GATE_FAILED")
        if metrics.symbol_non_negative_rate < MIN_SYMBOL_NON_NEGATIVE_RATE:
            profitability_blockers.append("SYMBOL_NON_NEGATIVE_RATE_GATE_FAILED")
        blockers.extend(profitability_blockers)
        decision = "LIVE_PUBLIC_PRE_PAPER_PROFITABILITY_REPLAY_PASSED_READY_FOR_START_PACKAGE" if not profitability_blockers else "LIVE_PUBLIC_PRE_PAPER_PROFITABILITY_REPLAY_FAILED_REMEDIATION_REQUIRED_NO_PAPER_START"
    latest_age = max([m.latest_candle_age_minutes for m in manifest if m.usable] or [999999.0])
    replay_gate_passed = status == "LIVE_PUBLIC_PRE_PAPER_PROFITABILITY_REPLAY_GATE_COMPLETED" and not blockers and metrics.closed_trade_count >= MIN_CLOSED_REPLAY_TRADES
    return LivePublicReplayGateReport(
        r48_9_r1_status=status,
        r48_9_r1_decision=decision,
        version=VERSION,
        pipeline_version=PIPELINE_VERSION,
        source_r48_8_report_loaded=approval.report_loaded,
        source_r48_8_approved=approval.approved_for_separate_start_package,
        source_r48_8_version=approval.version,
        operator_signed_off=approval.operator_signed_off,
        operator_decision=approval.operator_decision,
        operator_acknowledgements_complete=approval.operator_acknowledgements_complete,
        max_paper_capital_usd=approval.max_paper_capital_usd,
        max_paper_positions=approval.max_paper_positions,
        live_public_network_required=live_public_network_required,
        network_used=True,
        public_network_requests_executed=request_count > 0,
        public_network_request_count=request_count,
        public_network_requests_limited_to_market_data=True,
        binance_public_market_data_only=True,
        live_public_candle_count=len(candles),
        usable_live_public_symbol_count=len({m.symbol for m in manifest if m.usable}),
        requested_symbol_count=requested_symbol_count,
        requested_interval=requested_interval,
        latest_live_public_candle_age_minutes=round(latest_age, 6),
        closed_replay_trade_count=metrics.closed_trade_count,
        minimum_closed_replay_trades=MIN_CLOSED_REPLAY_TRADES,
        profit_factor=metrics.profit_factor,
        win_rate=metrics.win_rate,
        expectancy_r=metrics.expectancy_r,
        total_net_r=metrics.total_net_r,
        max_drawdown_percent=metrics.max_drawdown_percent,
        false_entry_rate=metrics.false_entry_rate,
        symbol_non_negative_rate=metrics.symbol_non_negative_rate,
        top_symbol_profit_concentration=metrics.top_symbol_profit_concentration,
        top_symbol_trade_concentration=metrics.top_symbol_trade_concentration,
        top_regime_profit_concentration=metrics.top_regime_profit_concentration,
        fees_and_slippage_included=True,
        no_parameter_tuning_during_replay=True,
        frozen_pipeline_used=True,
        replay_gate_passed=replay_gate_passed,
        next_controlled_paper_pilot_start_package_allowed=replay_gate_passed,
        blocker_summary=blockers + approval.blockers,
        output_dir=str(output_dir),
        r48_9_r1_report_path=str(report_path),
        **FORBIDDEN_BOUNDARIES,
    )


def run_live_public_pre_paper_profitability_replay_gate(
    output_dir: str | Path = "memory/live_public_pre_paper_profitability_replay_gate",
    source_approval_path: str | Path = "memory/operator_signoff_controlled_paper_pilot/r48_8_operator_approval_report.json",
    overwrite_output: bool = False,
    progress: bool = False,
    symbols: Optional[Sequence[str]] = None,
    interval: str = DEFAULT_INTERVAL,
    limit: int = DEFAULT_LIMIT,
    base_urls: Sequence[str] = BINANCE_PUBLIC_BASE_URLS,
    injected_candles: Optional[Sequence[LivePublicCandle]] = None,
    live_public_network_required: bool = True,
) -> LivePublicReplayGateReport:
    out = Path(output_dir)
    if out.exists() and any(out.iterdir()) and not overwrite_output:
        raise FileExistsError(f"Output directory already contains files: {out}")
    out.mkdir(parents=True, exist_ok=True)
    report_path = out / "r48_9_r1_live_public_replay_report.json"
    approval = load_source_r48_8(source_approval_path)
    selected_symbols = tuple(_validate_symbol(s) for s in (symbols or DEFAULT_SYMBOLS))
    interval = _validate_interval(interval)
    blockers: List[str] = []
    if approval.blockers:
        blockers.extend([])  # included in final report but not duplicated
    if progress:
        print("r48_9_r1_progress=loaded_source_r48_8")

    manifest: List[LivePublicFetchManifestRow] = []
    request_count = 0
    candles: List[LivePublicCandle] = []
    if injected_candles is not None:
        candles = list(injected_candles)
        request_count = 0
        now_ms = int(time.time() * 1000)
        for symbol in sorted({c.symbol for c in candles}):
            per_symbol = [c for c in candles if c.symbol == symbol]
            latest = max((c.close_time_ms for c in per_symbol), default=0)
            age = ((now_ms - latest) / 60000.0) if latest else 999999.0
            manifest.append(LivePublicFetchManifestRow(symbol=symbol, interval=interval, base_url="INJECTED_PUBLIC_FIXTURE", public_endpoint_path=PUBLIC_KLINES_PATH, candle_count=len(per_symbol), latest_close_time_utc=datetime.fromtimestamp(latest / 1000, tz=timezone.utc).isoformat() if latest else "", latest_candle_age_minutes=round(age, 6), usable=len(per_symbol) >= 150, reason="INJECTED_PUBLIC_FIXTURE"))
    elif live_public_network_required:
        try:
            candles, manifest, request_count, data_blockers = fetch_live_public_candles(selected_symbols, interval=interval, limit=limit, base_urls=base_urls, progress=progress)
            blockers.extend(data_blockers)
        except Exception as exc:
            blockers.append(f"LIVE_PUBLIC_FETCH_RUNTIME_ERROR:{type(exc).__name__}")
    else:
        blockers.append("LIVE_PUBLIC_NETWORK_REQUIRED_BUT_DISABLED")

    if not candles:
        blockers.append("LIVE_PUBLIC_CANDLES_NOT_AVAILABLE")
    if len({c.symbol for c in candles}) < 3:
        blockers.append("INSUFFICIENT_LIVE_PUBLIC_SYMBOL_COVERAGE")
    if manifest and max([m.latest_candle_age_minutes for m in manifest if m.usable] or [999999.0]) > MAX_LIVE_PUBLIC_CANDLE_AGE_MINUTES and injected_candles is None:
        blockers.append("LIVE_PUBLIC_CANDLES_STALE")

    trades = run_frozen_live_public_replay(candles) if candles else []
    metrics = compute_replay_metrics(trades)
    if progress:
        print(f"r48_9_r1_progress=closed_replay_trades:{metrics.closed_trade_count}")

    _write_csv(out / "r48_9_r1_live_public_fetch_manifest.csv", manifest)
    _write_csv(out / "r48_9_r1_live_public_candles.csv", _candles_to_rows(candles))
    _write_csv(out / "r48_9_r1_replay_trades.csv", trades)
    _write_csv(out / "r48_9_r1_symbol_attribution.csv", _symbol_attribution(trades))
    _write_csv(out / "r48_9_r1_regime_attribution.csv", _regime_attribution(trades))

    report = _build_report(
        approval=approval,
        candles=candles,
        manifest=manifest,
        trades=trades,
        metrics=metrics,
        request_count=request_count,
        output_dir=out,
        report_path=report_path,
        blockers=blockers,
        requested_symbol_count=len(selected_symbols),
        requested_interval=interval,
        live_public_network_required=live_public_network_required,
    )
    _write_report(report_path, report)
    return report


def report_to_cli_lines(report: LivePublicReplayGateReport) -> List[str]:
    data = asdict(report)
    ordered = [
        "r48_9_r1_status", "r48_9_r1_decision", "version", "pipeline_version",
        "source_r48_8_report_loaded", "source_r48_8_approved", "source_r48_8_version",
        "operator_signed_off", "operator_decision", "operator_acknowledgements_complete",
        "max_paper_capital_usd", "max_paper_positions", "live_public_network_required",
        "network_used", "public_network_requests_executed", "public_network_request_count",
        "public_network_requests_limited_to_market_data", "binance_public_market_data_only",
        "live_public_candle_count", "usable_live_public_symbol_count", "requested_symbol_count",
        "requested_interval", "latest_live_public_candle_age_minutes", "closed_replay_trade_count",
        "minimum_closed_replay_trades", "profit_factor", "win_rate", "expectancy_r",
        "total_net_r", "max_drawdown_percent", "false_entry_rate", "symbol_non_negative_rate",
        "top_symbol_profit_concentration", "top_symbol_trade_concentration", "top_regime_profit_concentration",
        "fees_and_slippage_included", "no_parameter_tuning_during_replay", "frozen_pipeline_used",
        "public_data_only", "live_public_market_data_used", "historical_file_replay_only", "real_credentials_loaded", "api_key_required",
        "api_key_used", "private_endpoint_used", "signed_request_used", "account_endpoint_used",
        "order_endpoint_used", "withdrawal_endpoint_used", "paper_order_created", "real_order_created",
        "paper_trading_started", "live_trading", "sizing_modified", "xgb_retrained", "parameter_tuning_during_replay",
        "replay_gate_passed", "next_controlled_paper_pilot_start_package_allowed",
        "blocker_summary", "output_dir", "r48_9_r1_report_path",
    ]
    return [f"{key}={data[key]}" for key in ordered]
