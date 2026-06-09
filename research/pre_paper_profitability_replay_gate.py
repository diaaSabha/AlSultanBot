
"""
AlSultanBot r48.9 - Operator-Approved Pre-Paper Profitability Replay Gate.

Purpose:
    Validate whether the frozen r48 pipeline has positive replay economics before
    allowing any controlled paper pilot start package.

Boundaries:
    - Public data only.
    - Frozen pipeline constants.
    - No parameter tuning during replay.
    - No paper start.
    - No real orders.
    - No private endpoints.
    - No signed requests.
    - No live trading.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
import csv
import json
import math
import os
import re

VERSION = "0.45.7.48-r48.9"
STEP_NAME = "Operator-Approved Pre-Paper Profitability Replay Gate"
PIPELINE_VERSION = "0.45.7.48"

# Frozen replay constants. Do not mutate these during replay.
MIN_CLOSED_REPLAY_TRADES = 100
MIN_PROFIT_FACTOR = 1.15
MIN_EXPECTANCY_R = 0.03
MIN_WIN_RATE = 0.52
MAX_DRAWDOWN_PERCENT = 8.0
MAX_FALSE_ENTRY_RATE = 0.40
MAX_SYMBOL_PROFIT_CONCENTRATION = 0.35
MAX_REGIME_PROFIT_CONCENTRATION = 0.60
MIN_SYMBOL_NON_NEGATIVE_RATE = 0.60
ROUND_TRIP_FEE_BPS = 20.0
SLIPPAGE_BPS_PER_SIDE = 1.0
RISK_PER_TRADE_PERCENT_FOR_REPLAY_DD = 1.0
ATR_PERIOD = 14
EMA_FAST = 20
EMA_SLOW = 50
RANGE_WINDOW = 20
VOLUME_WINDOW = 20
MAX_HOLD_BARS = 20
STOP_ATR_MULTIPLIER = 1.20
TARGET_R_MULTIPLIER = 1.60
MIN_ATR_RATIO = 0.0004
MAX_ROWS_PER_FILE = 8000
MAX_TOTAL_REPLAY_TRADES = 2000
ENTRY_SCAN_STEP_BARS = 3

FORBIDDEN_RUNTIME_FLAGS = {
    "public_data_only": True,
    "real_credentials_loaded": False,
    "api_key_required": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "order_endpoint_used": False,
    "paper_order_created": False,
    "real_order_created": False,
    "paper_trading_started": False,
    "live_trading": False,
    "sizing_modified": False,
    "xgb_retrained": False,
    "parameter_tuning_during_replay": False,
}

CANDIDATE_DATA_ROOTS = [
    "memory",
    "data",
    "datasets",
    "historical_data",
    "public_data",
    "market_data",
    "binance_data",
    "downloads",
]

OHLC_ALIASES = {
    "timestamp": ["timestamp", "time", "date", "datetime", "open_time", "close_time"],
    "open": ["open", "o"],
    "high": ["high", "h"],
    "low": ["low", "l"],
    "close": ["close", "c"],
    "volume": ["volume", "vol", "v", "base_volume", "quote_volume"],
    "symbol": ["symbol", "pair", "market"],
    "timeframe": ["timeframe", "interval", "tf"],
}


@dataclass(frozen=True)
class SourceApprovalStatus:
    report_loaded: bool
    approved_for_separate_start_package: bool
    report_path: str
    version: str
    operator_signed_off: bool
    operator_decision: str
    max_paper_capital_usd: float
    max_paper_positions: int
    blockers: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class PublicDataManifestRow:
    path: str
    symbol: str
    timeframe: str
    row_count: int
    usable: bool
    reason: str


@dataclass(frozen=True)
class ReplayTrade:
    trade_id: str
    symbol: str
    timeframe: str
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
    top_regime_profit_concentration: float


@dataclass(frozen=True)
class ReplayGateReport:
    r48_9_status: str
    r48_9_decision: str
    version: str
    pipeline_version: str
    source_r48_8_report_loaded: bool
    source_r48_8_approved: bool
    source_r48_8_version: str
    operator_signed_off: bool
    operator_decision: str
    max_paper_capital_usd: float
    max_paper_positions: int
    public_data_file_count: int
    usable_public_data_file_count: int
    replay_symbol_count: int
    replay_timeframe_count: int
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
    top_regime_profit_concentration: float
    fees_and_slippage_included: bool
    no_parameter_tuning_during_replay: bool
    frozen_pipeline_used: bool
    public_data_only: bool
    real_credentials_loaded: bool
    api_key_required: bool
    private_endpoint_used: bool
    signed_request_used: bool
    order_endpoint_used: bool
    paper_order_created: bool
    real_order_created: bool
    paper_trading_started: bool
    live_trading: bool
    sizing_modified: bool
    xgb_retrained: bool
    replay_gate_passed: bool
    next_controlled_paper_pilot_start_package_allowed: bool
    blocker_summary: List[str]
    output_dir: str
    r48_9_report_path: str


def _load_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        return {}
    return data


def load_source_r48_8(project_root: Path) -> SourceApprovalStatus:
    report_path = project_root / "memory" / "operator_signoff_controlled_paper_pilot" / "r48_8_operator_approval_report.json"
    if not report_path.exists():
        return SourceApprovalStatus(
            report_loaded=False,
            approved_for_separate_start_package=False,
            report_path=str(report_path),
            version="",
            operator_signed_off=False,
            operator_decision="MISSING",
            max_paper_capital_usd=0.0,
            max_paper_positions=0,
            blockers=["SOURCE_R48_8_REPORT_MISSING"],
        )

    report = _load_json(report_path)
    blockers: List[str] = []
    version = str(report.get("version", ""))
    operator_signed_off = bool(report.get("operator_signed_off", False))
    operator_decision = str(report.get("operator_decision", ""))
    ack_complete = bool(report.get("operator_acknowledgements_complete", False))
    approved_now = bool(report.get("paper_pilot_approved_now", False))
    next_allowed = bool(report.get("next_controlled_paper_pilot_start_allowed", False))
    r48_8_passed = bool(report.get("r48_8_passed", False))
    gate_open = bool(report.get("paper_trading_gate_open", False))
    start_allowed = bool(report.get("paper_pilot_start_allowed", False))

    if not version.endswith("r48.8-r3"):
        blockers.append("SOURCE_R48_8_APPROVED_R3_REQUIRED")
    if not r48_8_passed:
        blockers.append("SOURCE_R48_8_NOT_PASSED")
    if not operator_signed_off:
        blockers.append("OPERATOR_NOT_SIGNED_OFF")
    if operator_decision != "APPROVED":
        blockers.append("OPERATOR_DECISION_NOT_APPROVED")
    if not ack_complete:
        blockers.append("OPERATOR_ACKNOWLEDGEMENTS_INCOMPLETE")
    if not approved_now:
        blockers.append("PAPER_PILOT_NOT_APPROVED_IN_R48_8")
    if not next_allowed:
        blockers.append("NEXT_START_PACKAGE_NOT_ALLOWED_BY_R48_8")
    if gate_open:
        blockers.append("PAPER_TRADING_GATE_SHOULD_NOT_BE_OPEN_IN_R48_8")
    if start_allowed:
        blockers.append("PAPER_START_SHOULD_NOT_ALREADY_BE_ALLOWED_IN_R48_8")
    if bool(report.get("real_order_created", False)):
        blockers.append("SOURCE_R48_8_REAL_ORDER_CREATED")
    if bool(report.get("paper_order_created", False)):
        blockers.append("SOURCE_R48_8_PAPER_ORDER_CREATED")
    if bool(report.get("live_trading", False)):
        blockers.append("SOURCE_R48_8_LIVE_TRADING_TRUE")

    return SourceApprovalStatus(
        report_loaded=True,
        approved_for_separate_start_package=(len(blockers) == 0),
        report_path=str(report_path),
        version=version,
        operator_signed_off=operator_signed_off,
        operator_decision=operator_decision,
        max_paper_capital_usd=float(report.get("max_paper_capital_usd", 0.0) or 0.0),
        max_paper_positions=int(report.get("max_paper_positions", 0) or 0),
        blockers=blockers,
    )


def _normalize_header(row: Dict[str, str]) -> Dict[str, str]:
    return {str(k).strip().lower(): k for k in row.keys()}


def _find_col(header_map: Dict[str, str], aliases: Sequence[str]) -> Optional[str]:
    for alias in aliases:
        if alias in header_map:
            return header_map[alias]
    return None


def _extract_symbol_timeframe_from_name(path: Path) -> Tuple[str, str]:
    name = path.stem.upper()
    symbol_match = re.search(r"([A-Z0-9]{3,12}USDT)", name)
    tf_match = re.search(r"(?:^|[_\-\.])(1M|3M|5M|15M|30M|1H|2H|4H|6H|8H|12H|1D)(?:$|[_\-\.])", name)
    symbol = symbol_match.group(1) if symbol_match else "UNKNOWN"
    timeframe = tf_match.group(1).lower() if tf_match else "unknown"
    return symbol, timeframe


def iter_candidate_csv_files(project_root: Path) -> Iterable[Path]:
    skipped_parts = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "site-packages"}
    roots = [project_root / name for name in CANDIDATE_DATA_ROOTS]
    for root in roots:
        if not root.exists() or not root.is_dir():
            continue
        for path in root.rglob("*.csv"):
            parts = set(path.parts)
            if skipped_parts.intersection(parts):
                continue
            if path.name.startswith("r48_9_"):
                continue
            yield path


def _read_ohlcv_csv(path: Path) -> Tuple[List[Dict[str, Any]], PublicDataManifestRow]:
    symbol_from_name, timeframe_from_name = _extract_symbol_timeframe_from_name(path)
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            if not reader.fieldnames:
                return [], PublicDataManifestRow(str(path), symbol_from_name, timeframe_from_name, 0, False, "NO_HEADER")
            header_map = {str(name).strip().lower(): name for name in reader.fieldnames}
            col_open = _find_col(header_map, OHLC_ALIASES["open"])
            col_high = _find_col(header_map, OHLC_ALIASES["high"])
            col_low = _find_col(header_map, OHLC_ALIASES["low"])
            col_close = _find_col(header_map, OHLC_ALIASES["close"])
            col_volume = _find_col(header_map, OHLC_ALIASES["volume"])
            col_ts = _find_col(header_map, OHLC_ALIASES["timestamp"])
            col_symbol = _find_col(header_map, OHLC_ALIASES["symbol"])
            col_tf = _find_col(header_map, OHLC_ALIASES["timeframe"])
            if not all([col_open, col_high, col_low, col_close, col_volume]):
                return [], PublicDataManifestRow(str(path), symbol_from_name, timeframe_from_name, 0, False, "MISSING_OHLCV_COLUMNS")
            rows: List[Dict[str, Any]] = []
            for raw in reader:
                try:
                    close = float(raw[col_close])
                    high = float(raw[col_high])
                    low = float(raw[col_low])
                    open_ = float(raw[col_open])
                    volume = float(raw[col_volume])
                    if close <= 0 or high <= 0 or low <= 0 or open_ <= 0 or high < low:
                        continue
                    row_symbol = str(raw.get(col_symbol, "") or symbol_from_name).upper()
                    row_tf = str(raw.get(col_tf, "") or timeframe_from_name).lower()
                    rows.append({
                        "timestamp": str(raw.get(col_ts, len(rows)) if col_ts else len(rows)),
                        "open": open_,
                        "high": high,
                        "low": low,
                        "close": close,
                        "volume": volume,
                        "symbol": row_symbol if row_symbol else symbol_from_name,
                        "timeframe": row_tf if row_tf else timeframe_from_name,
                    })
                except (TypeError, ValueError, KeyError):
                    continue
    except OSError as exc:
        return [], PublicDataManifestRow(str(path), symbol_from_name, timeframe_from_name, 0, False, f"READ_ERROR:{exc}")

    if len(rows) > MAX_ROWS_PER_FILE:
        rows = rows[-MAX_ROWS_PER_FILE:]
    usable = len(rows) >= (EMA_SLOW + MAX_HOLD_BARS + 20)
    reason = "USABLE" if usable else "TOO_FEW_VALID_ROWS"
    symbol = rows[0]["symbol"] if rows else symbol_from_name
    timeframe = rows[0]["timeframe"] if rows else timeframe_from_name
    return rows, PublicDataManifestRow(str(path), symbol, timeframe, len(rows), usable, reason)


def discover_public_ohlcv_datasets(project_root: Path) -> Tuple[List[Tuple[Path, List[Dict[str, Any]]]], List[PublicDataManifestRow]]:
    datasets: List[Tuple[Path, List[Dict[str, Any]]]] = []
    manifest: List[PublicDataManifestRow] = []
    for path in iter_candidate_csv_files(project_root):
        rows, row = _read_ohlcv_csv(path)
        manifest.append(row)
        if row.usable:
            datasets.append((path, rows))
    return datasets, manifest


def _ema(values: Sequence[float], period: int) -> List[Optional[float]]:
    out: List[Optional[float]] = [None] * len(values)
    if len(values) < period:
        return out
    alpha = 2.0 / (period + 1.0)
    seed = sum(values[:period]) / period
    out[period - 1] = seed
    prev = seed
    for i in range(period, len(values)):
        prev = (values[i] * alpha) + (prev * (1.0 - alpha))
        out[i] = prev
    return out


def _sma(values: Sequence[float], period: int) -> List[Optional[float]]:
    out: List[Optional[float]] = [None] * len(values)
    if len(values) < period:
        return out
    window_sum = sum(values[:period])
    out[period - 1] = window_sum / period
    for i in range(period, len(values)):
        window_sum += values[i] - values[i - period]
        out[i] = window_sum / period
    return out


def _rolling_min(values: Sequence[float], period: int) -> List[Optional[float]]:
    out: List[Optional[float]] = [None] * len(values)
    for i in range(period - 1, len(values)):
        out[i] = min(values[i - period + 1:i + 1])
    return out


def _rolling_max(values: Sequence[float], period: int) -> List[Optional[float]]:
    out: List[Optional[float]] = [None] * len(values)
    for i in range(period - 1, len(values)):
        out[i] = max(values[i - period + 1:i + 1])
    return out


def _atr(highs: Sequence[float], lows: Sequence[float], closes: Sequence[float], period: int) -> List[Optional[float]]:
    trs: List[float] = []
    for i, high in enumerate(highs):
        if i == 0:
            trs.append(high - lows[i])
        else:
            prev_close = closes[i - 1]
            trs.append(max(high - lows[i], abs(high - prev_close), abs(lows[i] - prev_close)))
    return _sma(trs, period)


def _safe_div(num: float, den: float, default: float = 0.0) -> float:
    if den == 0 or not math.isfinite(den):
        return default
    return num / den


def _classify_regime(i: int, closes: Sequence[float], ema_fast: Sequence[Optional[float]], ema_slow: Sequence[Optional[float]], atr: Sequence[Optional[float]]) -> str:
    ef = ema_fast[i]
    es = ema_slow[i]
    a = atr[i]
    if ef is None or es is None or a is None:
        return "UNKNOWN"
    atr_ratio = a / closes[i]
    if atr_ratio < MIN_ATR_RATIO:
        return "LOW_VOL"
    fast_slope = (ef - (ema_fast[i - 5] or ef)) if i >= 5 else 0.0
    if ef > es and fast_slope > 0:
        return "TREND_BULL"
    if ef < es and fast_slope < 0:
        return "TREND_BEAR"
    return "RANGE"


def _evaluate_entry(i: int, rows: Sequence[Dict[str, Any]], closes: Sequence[float], highs: Sequence[float], lows: Sequence[float], volumes: Sequence[float], ema_fast: Sequence[Optional[float]], ema_slow: Sequence[Optional[float]], atr: Sequence[Optional[float]], vol_sma: Sequence[Optional[float]], rmin: Sequence[Optional[float]], rmax: Sequence[Optional[float]]) -> Tuple[str, float, float, str]:
    close = closes[i]
    prev_close = closes[i - 1]
    a = atr[i]
    ef = ema_fast[i]
    es = ema_slow[i]
    vs = vol_sma[i]
    lo = rmin[i]
    hi = rmax[i]
    if a is None or ef is None or es is None or vs is None or lo is None or hi is None:
        return "NONE", 0.0, 0.0, "UNKNOWN"
    if a <= 0 or close <= 0 or vs <= 0:
        return "NONE", 0.0, 0.0, "UNKNOWN"
    regime = _classify_regime(i, closes, ema_fast, ema_slow, atr)
    atr_ratio = a / close
    if atr_ratio < MIN_ATR_RATIO:
        return "NONE", 0.0, 0.0, regime
    range_position = _safe_div(close - lo, hi - lo, 0.5)
    vol_ratio = volumes[i] / vs if vs else 0.0
    momentum_1 = _safe_div(close - prev_close, a, 0.0)
    near_ema = abs(close - ef) / a

    direction = "NONE"
    base = 0.0
    if regime == "TREND_BULL":
        if close > es and near_ema <= 1.3 and momentum_1 > -0.35 and vol_ratio >= 0.75:
            direction = "LONG"
            base = 0.50 + min(0.20, max(0.0, 1.3 - near_ema) * 0.10) + min(0.15, max(0.0, momentum_1) * 0.04) + min(0.15, max(0.0, vol_ratio - 0.75) * 0.08)
    elif regime == "TREND_BEAR":
        if close < es and near_ema <= 1.3 and momentum_1 < 0.35 and vol_ratio >= 0.75:
            direction = "SHORT"
            base = 0.50 + min(0.20, max(0.0, 1.3 - near_ema) * 0.10) + min(0.15, max(0.0, -momentum_1) * 0.04) + min(0.15, max(0.0, vol_ratio - 0.75) * 0.08)
    elif regime == "RANGE":
        if range_position < 0.30 and close > prev_close and vol_ratio >= 0.70:
            direction = "LONG"
            base = 0.48 + (0.30 - range_position) * 0.65 + min(0.12, max(0.0, momentum_1) * 0.04)
        elif range_position > 0.70 and close < prev_close and vol_ratio >= 0.70:
            direction = "SHORT"
            base = 0.48 + (range_position - 0.70) * 0.65 + min(0.12, max(0.0, -momentum_1) * 0.04)
    if direction == "NONE":
        return "NONE", 0.0, 0.0, regime
    entry_score = max(0.0, min(1.0, base))
    # Frozen probability gate. This is not trained or tuned during replay.
    probability_score = max(0.0, min(1.0, 0.50 + (entry_score - 0.50) * 0.90 + (0.03 if regime.startswith("TREND") else -0.01)))
    if probability_score < 0.55 or entry_score < 0.50:
        return "NONE", entry_score, probability_score, regime
    return direction, entry_score, probability_score, regime


def _simulate_trade(symbol: str, timeframe: str, rows: Sequence[Dict[str, Any]], i: int, direction: str, regime: str, entry_score: float, probability_score: float, atr_value: float) -> ReplayTrade:
    entry = float(rows[i]["close"])
    risk = max(entry * 0.001, atr_value * STOP_ATR_MULTIPLIER)
    if direction == "LONG":
        stop = entry - risk
        target = entry + (risk * TARGET_R_MULTIPLIER)
    else:
        stop = entry + risk
        target = entry - (risk * TARGET_R_MULTIPLIER)

    exit_index = min(i + MAX_HOLD_BARS, len(rows) - 1)
    exit_price = float(rows[exit_index]["close"])
    exit_reason = "TIME_LIMIT"
    for j in range(i + 1, min(i + MAX_HOLD_BARS + 1, len(rows))):
        high = float(rows[j]["high"])
        low = float(rows[j]["low"])
        # Conservative ambiguity handling: SL is assumed first if both are touched.
        if direction == "LONG":
            if low <= stop:
                exit_index, exit_price, exit_reason = j, stop, "SL"
                break
            if high >= target:
                exit_index, exit_price, exit_reason = j, target, "TP"
                break
        else:
            if high >= stop:
                exit_index, exit_price, exit_reason = j, stop, "SL"
                break
            if low <= target:
                exit_index, exit_price, exit_reason = j, target, "TP"
                break

    if direction == "LONG":
        gross_r = (exit_price - entry) / risk
    else:
        gross_r = (entry - exit_price) / risk
    fee_price = entry * (ROUND_TRIP_FEE_BPS / 10000.0)
    slip_price = entry * ((SLIPPAGE_BPS_PER_SIDE * 2.0) / 10000.0)
    fee_r = fee_price / risk
    slippage_r = slip_price / risk
    net_r = gross_r - fee_r - slippage_r
    trade_id = f"R48_9_{symbol}_{timeframe}_{i}_{direction}"
    return ReplayTrade(
        trade_id=trade_id,
        symbol=symbol,
        timeframe=timeframe,
        entry_index=i,
        exit_index=exit_index,
        entry_time=str(rows[i].get("timestamp", i)),
        exit_time=str(rows[exit_index].get("timestamp", exit_index)),
        direction=direction,
        regime=regime,
        entry_price=round(entry, 10),
        exit_price=round(exit_price, 10),
        stop_price=round(stop, 10),
        target_price=round(target, 10),
        risk_per_unit=round(risk, 10),
        gross_r=round(gross_r, 10),
        fee_r=round(fee_r, 10),
        slippage_r=round(slippage_r, 10),
        net_r=round(net_r, 10),
        exit_reason=exit_reason,
        entry_score=round(entry_score, 6),
        probability_score=round(probability_score, 6),
        no_trade_allowed=True,
    )


def run_replay_on_dataset(path: Path, rows: Sequence[Dict[str, Any]]) -> List[ReplayTrade]:
    if len(rows) < EMA_SLOW + MAX_HOLD_BARS + 20:
        return []
    symbol = str(rows[0].get("symbol") or _extract_symbol_timeframe_from_name(path)[0])
    timeframe = str(rows[0].get("timeframe") or _extract_symbol_timeframe_from_name(path)[1])
    highs = [float(r["high"]) for r in rows]
    lows = [float(r["low"]) for r in rows]
    closes = [float(r["close"]) for r in rows]
    volumes = [float(r["volume"]) for r in rows]
    atr = _atr(highs, lows, closes, ATR_PERIOD)
    ema_fast = _ema(closes, EMA_FAST)
    ema_slow = _ema(closes, EMA_SLOW)
    vol_sma = _sma(volumes, VOLUME_WINDOW)
    rmin = _rolling_min(lows, RANGE_WINDOW)
    rmax = _rolling_max(highs, RANGE_WINDOW)
    trades: List[ReplayTrade] = []
    i = max(EMA_SLOW, RANGE_WINDOW, ATR_PERIOD) + 5
    while i < len(rows) - MAX_HOLD_BARS - 1 and len(trades) < MAX_TOTAL_REPLAY_TRADES:
        direction, entry_score, probability_score, regime = _evaluate_entry(i, rows, closes, highs, lows, volumes, ema_fast, ema_slow, atr, vol_sma, rmin, rmax)
        if direction != "NONE" and atr[i] is not None:
            trade = _simulate_trade(symbol, timeframe, rows, i, direction, regime, entry_score, probability_score, float(atr[i] or 0.0))
            trades.append(trade)
            i = max(i + ENTRY_SCAN_STEP_BARS, trade.exit_index + 1)
        else:
            i += ENTRY_SCAN_STEP_BARS
    return trades


def run_pre_paper_profitability_replay(project_root: Path) -> Tuple[List[ReplayTrade], List[PublicDataManifestRow]]:
    datasets, manifest = discover_public_ohlcv_datasets(project_root)
    trades: List[ReplayTrade] = []
    for path, rows in datasets:
        if len(trades) >= MAX_TOTAL_REPLAY_TRADES:
            break
        trades.extend(run_replay_on_dataset(path, rows))
        if len(trades) >= MAX_TOTAL_REPLAY_TRADES:
            trades = trades[:MAX_TOTAL_REPLAY_TRADES]
            break
    return trades, manifest


def compute_replay_metrics(trades: Sequence[ReplayTrade]) -> ReplayMetrics:
    count = len(trades)
    wins = [t for t in trades if t.net_r > 0]
    losses = [t for t in trades if t.net_r <= 0]
    gross_profit = sum(t.net_r for t in wins)
    gross_loss_abs = abs(sum(t.net_r for t in losses))
    total_net = sum(t.net_r for t in trades)
    pf = _safe_div(gross_profit, gross_loss_abs, 999.0 if gross_profit > 0 else 0.0)
    expectancy = _safe_div(total_net, count, 0.0)
    equity = 0.0
    peak = 0.0
    max_dd = 0.0
    for t in trades:
        equity += t.net_r
        peak = max(peak, equity)
        max_dd = max(max_dd, peak - equity)
    symbol_pnl: Dict[str, float] = {}
    regime_pnl: Dict[str, float] = {}
    for t in trades:
        symbol_pnl[t.symbol] = symbol_pnl.get(t.symbol, 0.0) + t.net_r
        regime_pnl[t.regime] = regime_pnl.get(t.regime, 0.0) + t.net_r
    positive_total = sum(v for v in symbol_pnl.values() if v > 0)
    top_symbol_conc = 0.0
    if positive_total > 0:
        top_symbol_conc = max((v for v in symbol_pnl.values() if v > 0), default=0.0) / positive_total
    regime_positive_total = sum(v for v in regime_pnl.values() if v > 0)
    top_regime_conc = 0.0
    if regime_positive_total > 0:
        top_regime_conc = max((v for v in regime_pnl.values() if v > 0), default=0.0) / regime_positive_total
    nonneg_symbol_count = sum(1 for v in symbol_pnl.values() if v >= 0)
    return ReplayMetrics(
        closed_trade_count=count,
        win_count=len(wins),
        loss_count=len(losses),
        win_rate=round(_safe_div(len(wins), count, 0.0), 9),
        gross_profit_r=round(gross_profit, 9),
        gross_loss_r_abs=round(gross_loss_abs, 9),
        profit_factor=round(pf, 9),
        total_net_r=round(total_net, 9),
        expectancy_r=round(expectancy, 9),
        average_r=round(expectancy, 9),
        max_drawdown_r=round(max_dd, 9),
        max_drawdown_percent=round(max_dd * RISK_PER_TRADE_PERCENT_FOR_REPLAY_DD, 9),
        false_entry_count=len(losses),
        false_entry_rate=round(_safe_div(len(losses), count, 0.0), 9),
        fee_r_total=round(sum(t.fee_r for t in trades), 9),
        slippage_r_total=round(sum(t.slippage_r for t in trades), 9),
        symbol_count=len(symbol_pnl),
        non_negative_symbol_count=nonneg_symbol_count,
        symbol_non_negative_rate=round(_safe_div(nonneg_symbol_count, len(symbol_pnl), 0.0), 9),
        top_symbol_profit_concentration=round(top_symbol_conc, 9),
        top_regime_profit_concentration=round(top_regime_conc, 9),
    )


def _attribution(rows: Sequence[ReplayTrade], key: str) -> List[Dict[str, Any]]:
    groups: Dict[str, List[ReplayTrade]] = {}
    for t in rows:
        value = getattr(t, key)
        groups.setdefault(value, []).append(t)
    out: List[Dict[str, Any]] = []
    for value, trades in sorted(groups.items()):
        metrics = compute_replay_metrics(trades)
        out.append({
            key: value,
            "trade_count": metrics.closed_trade_count,
            "win_rate": metrics.win_rate,
            "profit_factor": metrics.profit_factor,
            "total_net_r": metrics.total_net_r,
            "expectancy_r": metrics.expectancy_r,
            "max_drawdown_percent": metrics.max_drawdown_percent,
        })
    return out


def evaluate_acceptance_gates(metrics: ReplayMetrics, source: SourceApprovalStatus, manifest: Sequence[PublicDataManifestRow]) -> Tuple[bool, str, List[str]]:
    blockers: List[str] = []
    if not source.report_loaded:
        blockers.append("SOURCE_R48_8_REPORT_MISSING")
    if not source.approved_for_separate_start_package:
        blockers.extend(source.blockers or ["SOURCE_R48_8_NOT_APPROVED"])
    usable_files = sum(1 for row in manifest if row.usable)
    if usable_files == 0:
        blockers.append("PUBLIC_OHLCV_DATA_NOT_FOUND")
    if metrics.closed_trade_count < MIN_CLOSED_REPLAY_TRADES:
        blockers.append("INSUFFICIENT_CLOSED_REPLAY_TRADES")
    if metrics.closed_trade_count >= MIN_CLOSED_REPLAY_TRADES:
        if metrics.profit_factor < MIN_PROFIT_FACTOR:
            blockers.append("PROFIT_FACTOR_GATE_FAILED")
        if metrics.expectancy_r <= MIN_EXPECTANCY_R:
            blockers.append("EXPECTANCY_R_GATE_FAILED")
        if metrics.win_rate < MIN_WIN_RATE and metrics.expectancy_r <= (MIN_EXPECTANCY_R * 2.0):
            blockers.append("WIN_RATE_OR_STRONG_EXPECTANCY_GATE_FAILED")
        if metrics.max_drawdown_percent > MAX_DRAWDOWN_PERCENT:
            blockers.append("MAX_DRAWDOWN_GATE_FAILED")
        if metrics.false_entry_rate > MAX_FALSE_ENTRY_RATE:
            blockers.append("FALSE_ENTRY_RATE_GATE_FAILED")
        if metrics.top_symbol_profit_concentration > MAX_SYMBOL_PROFIT_CONCENTRATION:
            blockers.append("SYMBOL_PROFIT_CONCENTRATION_GATE_FAILED")
        if metrics.top_regime_profit_concentration > MAX_REGIME_PROFIT_CONCENTRATION:
            blockers.append("REGIME_PROFIT_CONCENTRATION_GATE_FAILED")
        if metrics.symbol_non_negative_rate < MIN_SYMBOL_NON_NEGATIVE_RATE:
            blockers.append("SYMBOL_NON_NEGATIVE_RATE_GATE_FAILED")
    passed = len(blockers) == 0
    if passed:
        decision = "PRE_PAPER_PROFITABILITY_REPLAY_PASSED_READY_FOR_START_PACKAGE_REVIEW"
    elif "SOURCE_R48_8_REPORT_MISSING" in blockers or any(b.startswith("SOURCE_R48_8") for b in blockers):
        decision = "PRE_PAPER_PROFITABILITY_REPLAY_HELD_SOURCE_APPROVAL_REQUIRED"
    elif "PUBLIC_OHLCV_DATA_NOT_FOUND" in blockers:
        decision = "PRE_PAPER_PROFITABILITY_REPLAY_HELD_PUBLIC_DATA_REQUIRED"
    elif "INSUFFICIENT_CLOSED_REPLAY_TRADES" in blockers:
        decision = "PRE_PAPER_PROFITABILITY_REPLAY_HELD_INSUFFICIENT_SAMPLE"
    else:
        decision = "PRE_PAPER_PROFITABILITY_REPLAY_FAILED_REMEDIATION_REQUIRED"
    return passed, decision, sorted(set(blockers))


def write_csv(path: Path, rows: Sequence[Dict[str, Any]], fieldnames: Optional[List[str]] = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        keys: List[str] = []
        for row in rows:
            for key in row.keys():
                if key not in keys:
                    keys.append(key)
        fieldnames = keys
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def run_r48_9_pre_paper_profitability_gate(project_root: Path, output_dir: Optional[Path] = None, overwrite_output: bool = False) -> ReplayGateReport:
    project_root = Path(project_root)
    if output_dir is None:
        output_dir = project_root / "memory" / "pre_paper_profitability_replay_gate"
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    source = load_source_r48_8(project_root)
    trades, manifest = run_pre_paper_profitability_replay(project_root)
    metrics = compute_replay_metrics(trades)
    passed, decision, blockers = evaluate_acceptance_gates(metrics, source, manifest)

    status = "PRE_PAPER_PROFITABILITY_REPLAY_GATE_COMPLETED"
    if not source.report_loaded or not source.approved_for_separate_start_package:
        status = "PRE_PAPER_PROFITABILITY_REPLAY_GATE_HELD_SOURCE_APPROVAL_REQUIRED"
    elif sum(1 for row in manifest if row.usable) == 0:
        status = "PRE_PAPER_PROFITABILITY_REPLAY_GATE_HELD_PUBLIC_DATA_REQUIRED"
    elif metrics.closed_trade_count < MIN_CLOSED_REPLAY_TRADES:
        status = "PRE_PAPER_PROFITABILITY_REPLAY_GATE_HELD_INSUFFICIENT_SAMPLE"
    elif not passed:
        status = "PRE_PAPER_PROFITABILITY_REPLAY_GATE_FAILED"

    report_path = output_dir / "r48_9_pre_paper_profitability_replay_report.json"
    manifest_path = output_dir / "r48_9_public_data_manifest.csv"
    trades_path = output_dir / "r48_9_replay_trades.csv"
    summary_path = output_dir / "r48_9_replay_summary.csv"
    symbol_attr_path = output_dir / "r48_9_symbol_attribution.csv"
    regime_attr_path = output_dir / "r48_9_regime_attribution.csv"

    write_csv(manifest_path, [asdict(row) for row in manifest])
    write_csv(trades_path, [asdict(t) for t in trades])
    write_csv(summary_path, [asdict(metrics)])
    write_csv(symbol_attr_path, _attribution(trades, "symbol"))
    write_csv(regime_attr_path, _attribution(trades, "regime"))

    report = ReplayGateReport(
        r48_9_status=status,
        r48_9_decision=decision,
        version=VERSION,
        pipeline_version=PIPELINE_VERSION,
        source_r48_8_report_loaded=source.report_loaded,
        source_r48_8_approved=source.approved_for_separate_start_package,
        source_r48_8_version=source.version,
        operator_signed_off=source.operator_signed_off,
        operator_decision=source.operator_decision,
        max_paper_capital_usd=source.max_paper_capital_usd,
        max_paper_positions=source.max_paper_positions,
        public_data_file_count=len(manifest),
        usable_public_data_file_count=sum(1 for row in manifest if row.usable),
        replay_symbol_count=len(set(t.symbol for t in trades)),
        replay_timeframe_count=len(set(t.timeframe for t in trades)),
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
        top_regime_profit_concentration=metrics.top_regime_profit_concentration,
        fees_and_slippage_included=True,
        no_parameter_tuning_during_replay=True,
        frozen_pipeline_used=True,
        public_data_only=FORBIDDEN_RUNTIME_FLAGS["public_data_only"],
        real_credentials_loaded=FORBIDDEN_RUNTIME_FLAGS["real_credentials_loaded"],
        api_key_required=FORBIDDEN_RUNTIME_FLAGS["api_key_required"],
        private_endpoint_used=FORBIDDEN_RUNTIME_FLAGS["private_endpoint_used"],
        signed_request_used=FORBIDDEN_RUNTIME_FLAGS["signed_request_used"],
        order_endpoint_used=FORBIDDEN_RUNTIME_FLAGS["order_endpoint_used"],
        paper_order_created=FORBIDDEN_RUNTIME_FLAGS["paper_order_created"],
        real_order_created=FORBIDDEN_RUNTIME_FLAGS["real_order_created"],
        paper_trading_started=FORBIDDEN_RUNTIME_FLAGS["paper_trading_started"],
        live_trading=FORBIDDEN_RUNTIME_FLAGS["live_trading"],
        sizing_modified=FORBIDDEN_RUNTIME_FLAGS["sizing_modified"],
        xgb_retrained=FORBIDDEN_RUNTIME_FLAGS["xgb_retrained"],
        replay_gate_passed=passed,
        next_controlled_paper_pilot_start_package_allowed=passed,
        blocker_summary=blockers,
        output_dir=str(output_dir),
        r48_9_report_path=str(report_path),
    )
    with report_path.open("w", encoding="utf-8") as fh:
        json.dump(asdict(report), fh, indent=2, sort_keys=True)
    return report


def report_to_console_lines(report: ReplayGateReport) -> List[str]:
    lines: List[str] = []
    for key, value in asdict(report).items():
        lines.append(f"{key}={value}")
    return lines


__all__ = [
    "VERSION",
    "STEP_NAME",
    "SourceApprovalStatus",
    "PublicDataManifestRow",
    "ReplayTrade",
    "ReplayMetrics",
    "ReplayGateReport",
    "load_source_r48_8",
    "discover_public_ohlcv_datasets",
    "run_pre_paper_profitability_replay",
    "compute_replay_metrics",
    "evaluate_acceptance_gates",
    "run_r48_9_pre_paper_profitability_gate",
    "report_to_console_lines",
]
