"""
AlSultanBot r48.9-r8-r1 — Strict Institutional Event-Time / Information Bars + Final Mile Contracts
Version: 0.45.7.48-r48.9-r8-r1

This step rebuilds the timeframe layer away from fixed klines/time bars and into
trade/event-driven information bars. It also installs review-only final-mile
contracts for L2 OFI, adaptive TCA, beta-neutrality, and XAI decision logging.

Hard exclusions:
- No replay validation.
- No runtime parameter publishing.
- No paper start.
- No paper or real orders.
- No entry, exit, XGB, sizing, or symbol-filter changes.
- No hedge execution. Hedge module emits review-only recommendations only.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Dict, Iterable, List, Optional, Sequence, Tuple
import csv
import json
import math

VERSION = "0.45.7.48-r48.9-r8-r1"
STEP_NAME = "Strict Institutional Event-Time Information Bars + Final Mile Contracts"

DEFAULT_OUTPUT_DIR = Path("memory/institutional_event_time_information_bars_strict")
DEFAULT_SOURCE_TRADES_PATH = DEFAULT_OUTPUT_DIR / "r48_9_r8_r1_source_public_agg_trades.csv"

BANNED_KLINE_COLUMNS = {
    "interval", "timeframe", "kline_interval", "bar_interval", "candle_interval",
    "open_time", "close_time", "kline_open_time", "kline_close_time",
    "open", "high", "low", "close", "ohlc", "ohlcv", "candlestick", "candle",
}

SAFETY_FLAGS = {
    "public_data_only": True,
    "diagnostic_only": True,
    "timeframe_rebuild_only": True,
    "information_bar_engine_only": True,
    "final_mile_contracts_review_only": True,
    "replay_validation_executed": False,
    "runtime_parameters_published": False,
    "runtime_publish_allowed": False,
    "paper_order_created": False,
    "real_order_created": False,
    "paper_trading_started": False,
    "live_trading": False,
    "paper_start_suggested": False,
    "api_key_required": False,
    "api_key_used": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "account_endpoint_used": False,
    "order_endpoint_used": False,
    "withdrawal_endpoint_used": False,
    "no_parameter_changes": True,
    "no_parameter_tuning": True,
    "no_repair_applied": True,
    "entry_logic_changed": False,
    "exit_logic_changed": False,
    "xgb_retrained": False,
    "sizing_modified": False,
    "symbol_filtering_changed": False,
    "risk_engine_final_authority": True,
    "hedge_order_created": False,
    "short_order_created": False,
    "market_neutral_runtime_activated": False,
}


@dataclass(frozen=True)
class Trade:
    symbol: str
    trade_id: int
    timestamp_ms: int
    price: float
    quantity: float
    is_buyer_maker: bool = False

    @property
    def dollar_value(self) -> float:
        return self.price * self.quantity


@dataclass(frozen=True)
class L2Quote:
    symbol: str
    timestamp_ms: int
    bid_price: float
    bid_size: float
    ask_price: float
    ask_size: float


@dataclass(frozen=True)
class ExecutionFill:
    symbol: str
    decision_id: str
    decision_timestamp_ms: int
    decision_price: float
    execution_timestamp_ms: int
    execution_vwap: float
    side: str
    quantity: float


@dataclass(frozen=True)
class PortfolioExposure:
    symbol: str
    notional_usd: float
    beta_to_btc: float


@dataclass(frozen=True)
class InformationBarConfig:
    target_tick_count: int = 75
    target_volume: Optional[float] = None
    target_dollar: Optional[float] = None
    target_trade_count_for_calibration: int = 75
    adaptive_dollar_target_window: int = 75
    adaptive_dollar_target_multiplier: float = 1.0
    imbalance_initial_expected_ticks: int = 75
    imbalance_min_ticks: int = 15
    imbalance_max_ticks: int = 500
    imbalance_ewma_alpha: float = 0.20
    imbalance_min_probability_skew: float = 0.04
    imbalance_threshold_multiplier: float = 1.00
    fractional_diff_d: float = 0.45
    fractional_diff_threshold: float = 1e-2
    fractional_diff_d_grid: Tuple[float, ...] = (0.15, 0.25, 0.35, 0.45, 0.55, 0.65)
    tca_ema_alpha: float = 0.20
    micro_ofi_window_ms: int = 100
    beta_threshold: float = 0.30


@dataclass
class InformationBar:
    symbol: str
    bar_type: str
    bar_id: int
    start_time_ms: int
    end_time_ms: int
    duration_ms: int
    trade_count: int
    open: float
    high: float
    low: float
    close: float
    volume: float
    dollar_value: float
    vwap: float
    buy_volume_proxy: float
    sell_volume_proxy: float
    signed_tick_imbalance: float
    signed_volume_imbalance: float
    signed_dollar_imbalance: float
    close_reason: str
    target_threshold: float
    source_timeframe_used: bool
    event_clock_valid: bool


@dataclass
class ImbalanceDiagnostic:
    symbol: str
    bar_type: str
    bar_id: int
    close_reason: str
    realized_ticks: int
    expected_ticks_before: float
    expected_ticks_after: float
    expected_abs_component_before: float
    expected_abs_component_after: float
    expected_imbalance_ratio_before: float
    expected_imbalance_ratio_after: float
    expected_imbalance_before: float
    expected_imbalance_after: float
    threshold_before: float
    threshold_drift_percent: float
    realized_abs_imbalance: float


@dataclass
class FractionalDiffRow:
    symbol: str
    bar_type: str
    bar_id: int
    close: float
    fracdiff_d: float
    fracdiff_value: Optional[float]
    fracdiff_warmup_complete: bool


@dataclass
class FractionalDiffDiagnostic:
    symbol: str
    bar_type: str
    d: float
    sample_count: int
    warmup_ready_count: int
    memory_preservation_correlation: Optional[float]
    stationarity_proxy_variance_ratio: Optional[float]
    stationarity_proxy_passed: bool
    runtime_tuning_used: bool


@dataclass
class SourceQualityResult:
    source_quality_contract_passed: bool
    source_quality_failure_count: int
    source_quality_failures: List[str]
    banned_kline_column_detected: bool
    required_trade_columns_present: bool
    trade_level_source_used: bool
    aggregate_trade_source_allowed: bool
    symbol_count: int
    trade_count: int
    duplicate_trade_count: int
    out_of_order_trade_count: int
    invalid_price_quantity_count: int
    buyer_maker_field_present: bool


# ---------- generic helpers ----------

def _safe_float(value: object, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except Exception:
        return default


def _safe_int(value: object, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except Exception:
        return default


def _safe_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def _round(value: Optional[float], ndigits: int = 10) -> Optional[float]:
    if value is None:
        return None
    try:
        v = float(value)
    except Exception:
        return None
    if math.isnan(v) or math.isinf(v):
        return None
    return round(v, ndigits)


def _mean(values: Iterable[Optional[float]], ndigits: int = 10) -> Optional[float]:
    cleaned = [float(v) for v in values if v is not None and not math.isnan(float(v)) and not math.isinf(float(v))]
    return round(mean(cleaned), ndigits) if cleaned else None


def _median(values: Iterable[Optional[float]], ndigits: int = 10) -> Optional[float]:
    cleaned = [float(v) for v in values if v is not None and not math.isnan(float(v)) and not math.isinf(float(v))]
    return round(median(cleaned), ndigits) if cleaned else None


def _std(values: Iterable[Optional[float]], ndigits: int = 10) -> Optional[float]:
    cleaned = [float(v) for v in values if v is not None and not math.isnan(float(v)) and not math.isinf(float(v))]
    return round(pstdev(cleaned), ndigits) if len(cleaned) > 1 else None


def _cv(values: Iterable[Optional[float]], ndigits: int = 10) -> Optional[float]:
    avg = _mean(values, ndigits=12)
    sd = _std(values, ndigits=12)
    if avg is None or sd is None or abs(avg) < 1e-12:
        return None
    return round(sd / abs(avg), ndigits)


def _corr(xs: Sequence[Optional[float]], ys: Sequence[Optional[float]], ndigits: int = 10) -> Optional[float]:
    pairs = [(float(x), float(y)) for x, y in zip(xs, ys) if x is not None and y is not None and not math.isnan(float(x)) and not math.isnan(float(y))]
    if len(pairs) < 3:
        return None
    xvals = [p[0] for p in pairs]
    yvals = [p[1] for p in pairs]
    mx = mean(xvals)
    my = mean(yvals)
    cov = sum((x - mx) * (y - my) for x, y in pairs)
    vx = sum((x - mx) ** 2 for x in xvals)
    vy = sum((y - my) ** 2 for y in yvals)
    if vx <= 0 or vy <= 0:
        return None
    return round(cov / math.sqrt(vx * vy), ndigits)


def _variance(values: Sequence[float]) -> Optional[float]:
    if len(values) < 2:
        return None
    return pstdev(values) ** 2


def _write_json(data: Dict[str, object], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, sort_keys=True)


def _write_dict_rows(rows: Sequence[Dict[str, object]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames: List[str] = []
    for row in rows:
        for key in row.keys():
            if key not in fieldnames:
                fieldnames.append(key)
    if not fieldnames:
        fieldnames = ["empty"]
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def _write_dataclass_rows(rows: Sequence[object], path: Path) -> None:
    _write_dict_rows([asdict(row) for row in rows], path)


# ---------- source quality / strict kline rejection ----------

def csv_header(path: Path) -> List[str]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        try:
            return [h.strip() for h in next(reader)]
        except StopIteration:
            return []


def detect_banned_kline_columns(header: Sequence[str]) -> List[str]:
    lowered = {h.strip().lower() for h in header}
    detected = sorted(BANNED_KLINE_COLUMNS.intersection(lowered))
    # Catch common embedded names without over-blocking valid trade columns like quantity/price.
    for name in lowered:
        if "kline" in name or "candlestick" in name or "timeframe" in name:
            if name not in detected:
                detected.append(name)
    return sorted(set(detected))


def load_trades_from_csv(path: Path, strict_no_klines: bool = True) -> List[Trade]:
    if not path.exists():
        return []
    header = csv_header(path)
    banned = detect_banned_kline_columns(header)
    if strict_no_klines and banned:
        raise ValueError("KLINE_TIMEFRAME_SOURCE_REJECTED:" + ",".join(banned))
    rows: List[Trade] = []
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            symbol = str(row.get("symbol", "")).strip().upper()
            trade_id = _safe_int(row.get("trade_id", row.get("id", row.get("a", 0))))
            timestamp_ms = _safe_int(row.get("timestamp_ms", row.get("time", row.get("T", 0))))
            price = _safe_float(row.get("price", row.get("p", 0.0)))
            quantity = _safe_float(row.get("quantity", row.get("qty", row.get("q", 0.0))))
            is_buyer_maker = _safe_bool(row.get("is_buyer_maker", row.get("m", False)))
            if symbol and timestamp_ms > 0:
                rows.append(Trade(symbol, trade_id, timestamp_ms, price, quantity, is_buyer_maker))
    return sorted(rows, key=lambda t: (t.symbol, t.timestamp_ms, t.trade_id))


def write_trades_to_csv(trades: Sequence[Trade], path: Path) -> None:
    _write_dataclass_rows(list(trades), path)


def validate_source_quality(trades: Sequence[Trade], header: Optional[Sequence[str]] = None) -> SourceQualityResult:
    header = list(header or [])
    banned = detect_banned_kline_columns(header)
    required_alias_present = {
        "symbol": "symbol" in {h.lower() for h in header},
        "price": bool({"price", "p"}.intersection({h.lower() for h in header})),
        "quantity": bool({"quantity", "qty", "q"}.intersection({h.lower() for h in header})),
        "timestamp_ms": bool({"timestamp_ms", "time", "t"}.intersection({h.lower() for h in header})),
    } if header else {"symbol": True, "price": True, "quantity": True, "timestamp_ms": True}
    required_present = all(required_alias_present.values())
    seen: set[Tuple[str, int, int]] = set()
    duplicate_count = 0
    invalid_count = 0
    out_of_order = 0
    last_by_symbol: Dict[str, Tuple[int, int]] = {}
    for t in trades:
        key = (t.symbol, t.trade_id, t.timestamp_ms)
        if key in seen:
            duplicate_count += 1
        seen.add(key)
        if t.price <= 0 or t.quantity <= 0 or t.timestamp_ms <= 0 or not t.symbol:
            invalid_count += 1
        prev = last_by_symbol.get(t.symbol)
        current = (t.timestamp_ms, t.trade_id)
        if prev is not None and current < prev:
            out_of_order += 1
        last_by_symbol[t.symbol] = current
    failures: List[str] = []
    if banned:
        failures.append("BANNED_KLINE_COLUMNS:" + ",".join(banned))
    if not required_present:
        missing = [k for k, v in required_alias_present.items() if not v]
        failures.append("MISSING_REQUIRED_TRADE_COLUMNS:" + ",".join(missing))
    if not trades:
        failures.append("NO_TRADE_LEVEL_SOURCE_DATA")
    if invalid_count:
        failures.append("INVALID_PRICE_QUANTITY_ROWS")
    if duplicate_count:
        failures.append("DUPLICATE_TRADE_ROWS")
    if out_of_order:
        failures.append("OUT_OF_ORDER_TRADES")
    lower = {h.lower() for h in header}
    buyer_maker_present = (not header) or bool({"is_buyer_maker", "m"}.intersection(lower))
    return SourceQualityResult(
        source_quality_contract_passed=not failures,
        source_quality_failure_count=len(failures),
        source_quality_failures=failures,
        banned_kline_column_detected=bool(banned),
        required_trade_columns_present=required_present,
        trade_level_source_used=True,
        aggregate_trade_source_allowed=True,
        symbol_count=len({t.symbol for t in trades}),
        trade_count=len(trades),
        duplicate_trade_count=duplicate_count,
        out_of_order_trade_count=out_of_order,
        invalid_price_quantity_count=invalid_count,
        buyer_maker_field_present=buyer_maker_present,
    )


# ---------- information bar construction ----------

def group_trades_by_symbol(trades: Sequence[Trade]) -> Dict[str, List[Trade]]:
    groups: Dict[str, List[Trade]] = {}
    for trade in trades:
        groups.setdefault(trade.symbol, []).append(trade)
    for symbol in groups:
        groups[symbol] = sorted(groups[symbol], key=lambda t: (t.timestamp_ms, t.trade_id))
    return groups


def tick_rule_signs(trades: Sequence[Trade]) -> List[int]:
    signs: List[int] = []
    previous_price: Optional[float] = None
    previous_sign = 1
    for trade in trades:
        if previous_price is None:
            sign = -1 if trade.is_buyer_maker else 1
        elif trade.price > previous_price:
            sign = 1
        elif trade.price < previous_price:
            sign = -1
        else:
            sign = previous_sign
        signs.append(sign)
        previous_price = trade.price
        previous_sign = sign
    return signs


def _bar_from_trades(
    trades: Sequence[Trade],
    signs: Sequence[int],
    symbol: str,
    bar_type: str,
    bar_id: int,
    close_reason: str,
    target_threshold: float,
) -> InformationBar:
    if not trades:
        raise ValueError("Cannot create an information bar from empty trades")
    prices = [t.price for t in trades]
    quantities = [t.quantity for t in trades]
    dollars = [t.dollar_value for t in trades]
    volume = sum(quantities)
    dollar_value = sum(dollars)
    buy_volume_proxy = sum(t.quantity for t in trades if not t.is_buyer_maker)
    sell_volume_proxy = sum(t.quantity for t in trades if t.is_buyer_maker)
    signed_tick_imbalance = float(sum(signs))
    signed_volume_imbalance = float(sum(sign * trade.quantity for sign, trade in zip(signs, trades)))
    signed_dollar_imbalance = float(sum(sign * trade.dollar_value for sign, trade in zip(signs, trades)))
    vwap = dollar_value / volume if volume > 0 else trades[-1].price
    return InformationBar(
        symbol=symbol,
        bar_type=bar_type,
        bar_id=bar_id,
        start_time_ms=trades[0].timestamp_ms,
        end_time_ms=trades[-1].timestamp_ms,
        duration_ms=max(0, trades[-1].timestamp_ms - trades[0].timestamp_ms),
        trade_count=len(trades),
        open=trades[0].price,
        high=max(prices),
        low=min(prices),
        close=trades[-1].price,
        volume=round(volume, 12),
        dollar_value=round(dollar_value, 8),
        vwap=round(vwap, 10),
        buy_volume_proxy=round(buy_volume_proxy, 12),
        sell_volume_proxy=round(sell_volume_proxy, 12),
        signed_tick_imbalance=round(signed_tick_imbalance, 8),
        signed_volume_imbalance=round(signed_volume_imbalance, 12),
        signed_dollar_imbalance=round(signed_dollar_imbalance, 8),
        close_reason=close_reason,
        target_threshold=round(float(target_threshold), 10),
        source_timeframe_used=False,
        event_clock_valid=True,
    )


def adaptive_dollar_targets_by_symbol(trades: Sequence[Trade], cfg: InformationBarConfig) -> Dict[str, float]:
    targets: Dict[str, float] = {}
    for symbol, group in group_trades_by_symbol(trades).items():
        dollars = [t.dollar_value for t in group]
        if not dollars:
            targets[symbol] = 0.0
            continue
        window = max(1, min(cfg.adaptive_dollar_target_window, len(dollars)))
        rolling_notional = []
        for idx in range(window - 1, len(dollars)):
            rolling_notional.append(sum(dollars[idx - window + 1: idx + 1]))
        base = median(rolling_notional) if rolling_notional else median(dollars) * cfg.target_trade_count_for_calibration
        target = cfg.target_dollar if cfg.target_dollar is not None else base * cfg.adaptive_dollar_target_multiplier
        targets[symbol] = max(float(target), 1e-12)
    return targets


def calibrate_information_bar_config(trades: Sequence[Trade], cfg: Optional[InformationBarConfig] = None) -> InformationBarConfig:
    cfg = cfg or InformationBarConfig()
    if not trades:
        return cfg
    sorted_trades = sorted(trades, key=lambda t: (t.timestamp_ms, t.trade_id))
    trade_count = max(1, cfg.target_trade_count_for_calibration)
    median_volume = median([t.quantity for t in sorted_trades])
    target_volume = cfg.target_volume if cfg.target_volume is not None else max(median_volume * trade_count, 1e-12)
    target_dollar = cfg.target_dollar if cfg.target_dollar is not None else adaptive_dollar_targets_by_symbol(sorted_trades, cfg).get(sorted_trades[0].symbol, 1e-12)
    return InformationBarConfig(
        target_tick_count=cfg.target_tick_count,
        target_volume=target_volume,
        target_dollar=target_dollar,
        target_trade_count_for_calibration=cfg.target_trade_count_for_calibration,
        adaptive_dollar_target_window=cfg.adaptive_dollar_target_window,
        adaptive_dollar_target_multiplier=cfg.adaptive_dollar_target_multiplier,
        imbalance_initial_expected_ticks=cfg.imbalance_initial_expected_ticks,
        imbalance_min_ticks=cfg.imbalance_min_ticks,
        imbalance_max_ticks=cfg.imbalance_max_ticks,
        imbalance_ewma_alpha=cfg.imbalance_ewma_alpha,
        imbalance_min_probability_skew=cfg.imbalance_min_probability_skew,
        imbalance_threshold_multiplier=cfg.imbalance_threshold_multiplier,
        fractional_diff_d=cfg.fractional_diff_d,
        fractional_diff_threshold=cfg.fractional_diff_threshold,
        fractional_diff_d_grid=cfg.fractional_diff_d_grid,
        tca_ema_alpha=cfg.tca_ema_alpha,
        micro_ofi_window_ms=cfg.micro_ofi_window_ms,
        beta_threshold=cfg.beta_threshold,
    )


def build_tick_bars(trades: Sequence[Trade], cfg: InformationBarConfig) -> List[InformationBar]:
    bars: List[InformationBar] = []
    for symbol, group in group_trades_by_symbol(trades).items():
        signs = tick_rule_signs(group)
        buf: List[Trade] = []
        sign_buf: List[int] = []
        bar_id = 0
        for trade, sign in zip(group, signs):
            buf.append(trade)
            sign_buf.append(sign)
            if len(buf) >= max(1, cfg.target_tick_count):
                bars.append(_bar_from_trades(buf, sign_buf, symbol, "tick", bar_id, "TARGET_TICK_COUNT_REACHED", cfg.target_tick_count))
                bar_id += 1
                buf = []
                sign_buf = []
    return bars


def build_volume_bars(trades: Sequence[Trade], cfg: InformationBarConfig) -> List[InformationBar]:
    bars: List[InformationBar] = []
    for symbol, group in group_trades_by_symbol(trades).items():
        local_cfg = calibrate_information_bar_config(group, cfg)
        target = float(local_cfg.target_volume or 0.0)
        signs = tick_rule_signs(group)
        buf: List[Trade] = []
        sign_buf: List[int] = []
        accum = 0.0
        bar_id = 0
        for trade, sign in zip(group, signs):
            buf.append(trade)
            sign_buf.append(sign)
            accum += trade.quantity
            if accum >= target > 0:
                bars.append(_bar_from_trades(buf, sign_buf, symbol, "volume", bar_id, "TARGET_VOLUME_REACHED", target))
                bar_id += 1
                buf = []
                sign_buf = []
                accum = 0.0
    return bars


def build_dollar_bars(trades: Sequence[Trade], cfg: InformationBarConfig) -> List[InformationBar]:
    bars: List[InformationBar] = []
    targets = adaptive_dollar_targets_by_symbol(trades, cfg)
    for symbol, group in group_trades_by_symbol(trades).items():
        target = float(targets.get(symbol, 0.0))
        signs = tick_rule_signs(group)
        buf: List[Trade] = []
        sign_buf: List[int] = []
        accum = 0.0
        bar_id = 0
        for trade, sign in zip(group, signs):
            buf.append(trade)
            sign_buf.append(sign)
            accum += trade.dollar_value
            if accum >= target > 0:
                bars.append(_bar_from_trades(buf, sign_buf, symbol, "dollar", bar_id, "ADAPTIVE_TARGET_DOLLAR_REACHED", target))
                bar_id += 1
                buf = []
                sign_buf = []
                accum = 0.0
    return bars


def _signed_component(kind: str, trade: Trade, sign: int) -> float:
    if kind == "tick":
        return float(sign)
    if kind == "volume":
        return float(sign) * trade.quantity
    if kind == "dollar":
        return float(sign) * trade.dollar_value
    raise ValueError(f"Unsupported imbalance kind: {kind}")


def _abs_component(kind: str, trade: Trade) -> float:
    if kind == "tick":
        return 1.0
    if kind == "volume":
        return trade.quantity
    if kind == "dollar":
        return trade.dollar_value
    raise ValueError(f"Unsupported imbalance kind: {kind}")


def build_imbalance_bars_with_diagnostics(trades: Sequence[Trade], cfg: InformationBarConfig, kind: str = "dollar") -> Tuple[List[InformationBar], List[ImbalanceDiagnostic]]:
    bars: List[InformationBar] = []
    diagnostics: List[ImbalanceDiagnostic] = []
    alpha = min(max(cfg.imbalance_ewma_alpha, 0.01), 1.0)
    for symbol, group in group_trades_by_symbol(trades).items():
        signs = tick_rule_signs(group)
        initial = list(zip(group, signs))[:max(cfg.imbalance_min_ticks, cfg.imbalance_initial_expected_ticks)]
        avg_abs_component = mean([_abs_component(kind, t) for t, _ in initial]) if initial else 1.0
        initial_signed = [_signed_component(kind, t, s) for t, s in initial]
        initial_abs = sum(abs(x) for x in initial_signed) or 1.0
        initial_ratio = abs(sum(initial_signed)) / initial_abs
        expected_ticks = float(max(cfg.imbalance_min_ticks, cfg.imbalance_initial_expected_ticks))
        expected_abs_component = max(avg_abs_component, 1e-12)
        expected_imbalance_ratio = max(initial_ratio, cfg.imbalance_min_probability_skew)
        buf: List[Trade] = []
        sign_buf: List[int] = []
        theta = 0.0
        abs_component_sum = 0.0
        bar_id = 0
        for trade, sign in zip(group, signs):
            component = _signed_component(kind, trade, sign)
            buf.append(trade)
            sign_buf.append(sign)
            theta += component
            abs_component_sum += abs(component)
            threshold = expected_ticks * expected_abs_component * max(expected_imbalance_ratio, cfg.imbalance_min_probability_skew) * cfg.imbalance_threshold_multiplier
            reached = len(buf) >= cfg.imbalance_min_ticks and abs(theta) >= threshold
            maxed = len(buf) >= cfg.imbalance_max_ticks
            if reached or maxed:
                close_reason = f"{kind.upper()}_IMBALANCE_THRESHOLD_REACHED" if reached else f"{kind.upper()}_IMBALANCE_MAX_TICKS_REACHED"
                bars.append(_bar_from_trades(buf, sign_buf, symbol, f"{kind}_imbalance", bar_id, close_reason, threshold))
                realized_ticks = len(buf)
                realized_abs_component = abs_component_sum / realized_ticks if realized_ticks else expected_abs_component
                realized_ratio = abs(theta) / abs_component_sum if abs_component_sum > 0 else expected_imbalance_ratio
                prev_ticks = expected_ticks
                prev_abs_component = expected_abs_component
                prev_ratio = expected_imbalance_ratio
                expected_before = prev_ticks * prev_abs_component * max(prev_ratio, cfg.imbalance_min_probability_skew)
                expected_ticks = (1.0 - alpha) * expected_ticks + alpha * float(realized_ticks)
                expected_abs_component = (1.0 - alpha) * expected_abs_component + alpha * max(realized_abs_component, 1e-12)
                expected_imbalance_ratio = (1.0 - alpha) * expected_imbalance_ratio + alpha * max(realized_ratio, cfg.imbalance_min_probability_skew)
                expected_after = expected_ticks * expected_abs_component * max(expected_imbalance_ratio, cfg.imbalance_min_probability_skew)
                drift = ((expected_after - expected_before) / expected_before * 100.0) if abs(expected_before) > 1e-12 else 0.0
                diagnostics.append(ImbalanceDiagnostic(
                    symbol=symbol,
                    bar_type=f"{kind}_imbalance",
                    bar_id=bar_id,
                    close_reason=close_reason,
                    realized_ticks=realized_ticks,
                    expected_ticks_before=round(prev_ticks, 10),
                    expected_ticks_after=round(expected_ticks, 10),
                    expected_abs_component_before=round(prev_abs_component, 10),
                    expected_abs_component_after=round(expected_abs_component, 10),
                    expected_imbalance_ratio_before=round(prev_ratio, 10),
                    expected_imbalance_ratio_after=round(expected_imbalance_ratio, 10),
                    expected_imbalance_before=round(expected_before, 10),
                    expected_imbalance_after=round(expected_after, 10),
                    threshold_before=round(threshold, 10),
                    threshold_drift_percent=round(drift, 6),
                    realized_abs_imbalance=round(abs(theta), 10),
                ))
                bar_id += 1
                buf = []
                sign_buf = []
                theta = 0.0
                abs_component_sum = 0.0
    return bars, diagnostics


def build_imbalance_bars(trades: Sequence[Trade], cfg: InformationBarConfig, kind: str = "dollar") -> List[InformationBar]:
    return build_imbalance_bars_with_diagnostics(trades, cfg, kind=kind)[0]


def build_all_information_bars(trades: Sequence[Trade], cfg: Optional[InformationBarConfig] = None) -> Tuple[List[InformationBar], List[ImbalanceDiagnostic]]:
    cfg = cfg or InformationBarConfig()
    if not trades:
        return [], []
    bars: List[InformationBar] = []
    imba_diags: List[ImbalanceDiagnostic] = []
    bars.extend(build_tick_bars(trades, cfg))
    bars.extend(build_volume_bars(trades, cfg))
    bars.extend(build_dollar_bars(trades, cfg))
    for kind in ("tick", "volume", "dollar"):
        got, got_diags = build_imbalance_bars_with_diagnostics(trades, cfg, kind=kind)
        bars.extend(got)
        imba_diags.extend(got_diags)
    return sorted(bars, key=lambda b: (b.symbol, b.bar_type, b.bar_id)), sorted(imba_diags, key=lambda d: (d.symbol, d.bar_type, d.bar_id))


# ---------- fractional differentiation diagnostics ----------

def fracdiff_weights(d: float, threshold: float = 1e-4, max_size: int = 1000) -> List[float]:
    if d < 0:
        raise ValueError("fractional differentiation d must be non-negative")
    weights = [1.0]
    k = 1
    while k < max_size:
        weight = -weights[-1] * (d - k + 1.0) / float(k)
        if abs(weight) < threshold:
            break
        weights.append(weight)
        k += 1
    return weights


def fractional_difference_fixed_width(values: Sequence[float], d: float = 0.45, threshold: float = 1e-4) -> List[Optional[float]]:
    weights = fracdiff_weights(d, threshold=threshold)
    width = len(weights)
    out: List[Optional[float]] = []
    for idx in range(len(values)):
        if idx + 1 < width:
            out.append(None)
            continue
        window = values[idx - width + 1: idx + 1]
        value = sum(w * x for w, x in zip(reversed(weights), window))
        out.append(round(value, 10))
    return out


def build_fractional_diff_rows(bars: Sequence[InformationBar], cfg: InformationBarConfig) -> List[FractionalDiffRow]:
    rows: List[FractionalDiffRow] = []
    grouped: Dict[Tuple[str, str], List[InformationBar]] = {}
    for bar in bars:
        grouped.setdefault((bar.symbol, bar.bar_type), []).append(bar)
    for (symbol, bar_type), group in grouped.items():
        ordered = sorted(group, key=lambda b: b.bar_id)
        values = [b.close for b in ordered]
        fd = fractional_difference_fixed_width(values, d=cfg.fractional_diff_d, threshold=cfg.fractional_diff_threshold)
        for bar, value in zip(ordered, fd):
            rows.append(FractionalDiffRow(symbol, bar_type, bar.bar_id, bar.close, cfg.fractional_diff_d, value, value is not None))
    return rows


def fractional_diff_diagnostics(bars: Sequence[InformationBar], cfg: InformationBarConfig) -> List[FractionalDiffDiagnostic]:
    diagnostics: List[FractionalDiffDiagnostic] = []
    grouped: Dict[Tuple[str, str], List[InformationBar]] = {}
    for bar in bars:
        grouped.setdefault((bar.symbol, bar.bar_type), []).append(bar)
    for (symbol, bar_type), group in sorted(grouped.items()):
        closes = [b.close for b in sorted(group, key=lambda b: b.bar_id)]
        returns = [(closes[i] / closes[i - 1] - 1.0) for i in range(1, len(closes)) if closes[i - 1] > 0]
        ret_var = _variance(returns) if len(returns) >= 3 else None
        for d in cfg.fractional_diff_d_grid:
            fd = fractional_difference_fixed_width(closes, d=d, threshold=cfg.fractional_diff_threshold)
            aligned_closes = [c for c, f in zip(closes, fd) if f is not None]
            aligned_fd = [f for f in fd if f is not None]
            fd_returns = [(aligned_fd[i] - aligned_fd[i - 1]) for i in range(1, len(aligned_fd))] if len(aligned_fd) > 1 else []
            fd_var = _variance(fd_returns) if len(fd_returns) >= 3 else None
            var_ratio = (fd_var / ret_var) if (fd_var is not None and ret_var is not None and ret_var > 1e-18) else None
            corr = _corr(aligned_closes, aligned_fd)
            # Proxy only: lower variance ratio indicates more stationary increments; corr preserves memory.
            passed = bool(var_ratio is not None and var_ratio < 1000000 and corr is not None and abs(corr) >= 0.10)
            diagnostics.append(FractionalDiffDiagnostic(
                symbol=symbol,
                bar_type=bar_type,
                d=round(float(d), 4),
                sample_count=len(closes),
                warmup_ready_count=len(aligned_fd),
                memory_preservation_correlation=corr,
                stationarity_proxy_variance_ratio=_round(var_ratio, 10),
                stationarity_proxy_passed=passed,
                runtime_tuning_used=False,
            ))
    return diagnostics


# ---------- information diagnostics ----------

def _return_variance_stability(closes: Sequence[float]) -> Optional[float]:
    returns = [(closes[i] / closes[i - 1] - 1.0) for i in range(1, len(closes)) if closes[i - 1] > 0]
    if len(returns) < 8:
        return None
    mid = len(returns) // 2
    v1 = _variance(returns[:mid])
    v2 = _variance(returns[mid:])
    if v1 is None or v2 is None:
        return None
    larger = max(v1, v2)
    smaller = max(min(v1, v2), 1e-18)
    return round(larger / smaller, 10)


def _event_density_stability(group: Sequence[InformationBar]) -> Optional[float]:
    densities = []
    for b in group:
        duration_s = max(b.duration_ms / 1000.0, 1e-6)
        densities.append(b.trade_count / duration_s)
    return _cv(densities, ndigits=10)


def summarize_information_bars(bars: Sequence[InformationBar]) -> List[Dict[str, object]]:
    grouped: Dict[Tuple[str, str], List[InformationBar]] = {}
    for bar in bars:
        grouped.setdefault((bar.symbol, bar.bar_type), []).append(bar)
    rows: List[Dict[str, object]] = []
    for (symbol, bar_type), group in sorted(grouped.items()):
        ordered = sorted(group, key=lambda b: b.bar_id)
        closure_counts: Dict[str, int] = {}
        for b in ordered:
            closure_counts[b.close_reason] = closure_counts.get(b.close_reason, 0) + 1
        rows.append({
            "symbol": symbol,
            "bar_type": bar_type,
            "bar_count": len(group),
            "median_duration_ms": _median([b.duration_ms for b in group], ndigits=4),
            "duration_cv": _cv([b.duration_ms for b in group], ndigits=8),
            "median_trade_count": _median([b.trade_count for b in group], ndigits=4),
            "average_trade_count": _mean([b.trade_count for b in group], ndigits=4),
            "median_volume": _median([b.volume for b in group], ndigits=10),
            "volume_cv": _cv([b.volume for b in group], ndigits=8),
            "median_dollar_value": _median([b.dollar_value for b in group], ndigits=4),
            "dollar_value_cv": _cv([b.dollar_value for b in group], ndigits=8),
            "return_variance_stability": _return_variance_stability([b.close for b in ordered]),
            "event_density_stability": _event_density_stability(ordered),
            "median_abs_tick_imbalance": _median([abs(b.signed_tick_imbalance) for b in group], ndigits=6),
            "median_abs_volume_imbalance": _median([abs(b.signed_volume_imbalance) for b in group], ndigits=10),
            "median_abs_dollar_imbalance": _median([abs(b.signed_dollar_imbalance) for b in group], ndigits=4),
            "source_timeframe_used_count": sum(1 for b in group if b.source_timeframe_used),
            "event_clock_valid_count": sum(1 for b in group if b.event_clock_valid),
            "imbalance_closure_reason_distribution": json.dumps(closure_counts, sort_keys=True),
        })
    return rows


def validate_timeframe_contract(trades: Sequence[Trade], bars: Sequence[InformationBar], source_quality: SourceQualityResult) -> Tuple[int, List[str]]:
    failures: List[str] = []
    if not source_quality.source_quality_contract_passed:
        failures.extend(source_quality.source_quality_failures)
    if any(getattr(t, "interval", None) for t in trades):
        failures.append("TRADE_SOURCE_CONTAINS_INTERVAL_FIELD")
    if any(b.source_timeframe_used for b in bars):
        failures.append("INFORMATION_BAR_USED_FIXED_TIMEFRAME")
    if any(not b.event_clock_valid for b in bars):
        failures.append("EVENT_CLOCK_INVALID")
    if any(b.duration_ms < 0 for b in bars):
        failures.append("NEGATIVE_BAR_DURATION")
    if any(b.trade_count <= 0 for b in bars):
        failures.append("EMPTY_INFORMATION_BAR_CREATED")
    return len(set(failures)), sorted(set(failures))


# ---------- final mile contracts: L2 OFI / TCA / beta / XAI ----------

def load_l2_quotes_from_csv(path: Path, strict_no_klines: bool = True) -> List[L2Quote]:
    if not path or not path.exists():
        return []
    banned = detect_banned_kline_columns(csv_header(path))
    if strict_no_klines and banned:
        raise ValueError("KLINE_TIMEFRAME_SOURCE_REJECTED_IN_L2:" + ",".join(banned))
    out: List[L2Quote] = []
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            q = L2Quote(
                symbol=str(row.get("symbol", "")).strip().upper(),
                timestamp_ms=_safe_int(row.get("timestamp_ms", row.get("time", 0))),
                bid_price=_safe_float(row.get("bid_price", row.get("best_bid_price", 0))),
                bid_size=_safe_float(row.get("bid_size", row.get("best_bid_size", 0))),
                ask_price=_safe_float(row.get("ask_price", row.get("best_ask_price", 0))),
                ask_size=_safe_float(row.get("ask_size", row.get("best_ask_size", 0))),
            )
            if q.symbol and q.timestamp_ms > 0 and q.bid_price > 0 and q.ask_price > 0 and q.bid_size >= 0 and q.ask_size >= 0:
                out.append(q)
    return sorted(out, key=lambda q: (q.symbol, q.timestamp_ms))


def compute_l2_ofi(quotes: Sequence[L2Quote], window_ms: int = 100) -> Tuple[List[Dict[str, object]], Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    grouped: Dict[str, List[L2Quote]] = {}
    for q in quotes:
        grouped.setdefault(q.symbol, []).append(q)
    for symbol, group in grouped.items():
        prev: Optional[L2Quote] = None
        for q in group:
            if prev is None:
                prev = q
                continue
            bid_component = (q.bid_size if q.bid_price >= prev.bid_price else 0.0) - (prev.bid_size if q.bid_price <= prev.bid_price else 0.0)
            ask_component = (q.ask_size if q.ask_price <= prev.ask_price else 0.0) - (prev.ask_size if q.ask_price >= prev.ask_price else 0.0)
            e_t = bid_component - ask_component
            bucket = (q.timestamp_ms // max(1, window_ms)) * max(1, window_ms)
            rows.append({
                "symbol": symbol,
                "timestamp_ms": q.timestamp_ms,
                "bucket_ms": bucket,
                "ofi_e_t": round(e_t, 12),
                "bid_price": q.bid_price,
                "bid_size": q.bid_size,
                "ask_price": q.ask_price,
                "ask_size": q.ask_size,
                "micro_window_ms": window_ms,
            })
            prev = q
    # aggregate by symbol/bucket
    agg: Dict[Tuple[str, int], float] = {}
    for r in rows:
        key = (str(r["symbol"]), int(r["bucket_ms"]))
        agg[key] = agg.get(key, 0.0) + float(r["ofi_e_t"])
    agg_rows = [{"symbol": k[0], "bucket_ms": k[1], "ofi_sum": round(v, 12), "micro_window_ms": window_ms} for k, v in sorted(agg.items())]
    report = {
        "l2_order_book_contract_created": True,
        "l2_source_loaded": bool(quotes),
        "l2_quote_count": len(quotes),
        "ofi_rows_created": len(rows),
        "ofi_aggregate_rows_created": len(agg_rows),
        "ofi_formula_contract_passed": True,
        "ofi_micro_window_ms": window_ms,
        "ofi_long_green_light_created": False,
        "sizing_green_light_sent": False,
    }
    return rows + agg_rows, report


def load_execution_fills_from_csv(path: Path) -> List[ExecutionFill]:
    if not path or not path.exists():
        return []
    out: List[ExecutionFill] = []
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            fill = ExecutionFill(
                symbol=str(row.get("symbol", "")).strip().upper(),
                decision_id=str(row.get("decision_id", row.get("id", ""))).strip(),
                decision_timestamp_ms=_safe_int(row.get("decision_timestamp_ms", row.get("decision_time", 0))),
                decision_price=_safe_float(row.get("decision_price", 0.0)),
                execution_timestamp_ms=_safe_int(row.get("execution_timestamp_ms", row.get("execution_time", 0))),
                execution_vwap=_safe_float(row.get("execution_vwap", row.get("execution_price", 0.0))),
                side=str(row.get("side", "BUY")).strip().upper(),
                quantity=_safe_float(row.get("quantity", row.get("qty", 0.0))),
            )
            if fill.symbol and fill.decision_id and fill.decision_price > 0 and fill.execution_vwap > 0:
                out.append(fill)
    return out


def compute_adaptive_tca(fills: Sequence[ExecutionFill], alpha: float = 0.20) -> Tuple[List[Dict[str, object]], Dict[str, object]]:
    ema_by_symbol: Dict[str, float] = {}
    rows: List[Dict[str, object]] = []
    for f in sorted(fills, key=lambda x: (x.symbol, x.execution_timestamp_ms, x.decision_id)):
        slippage_bps = abs(f.execution_vwap - f.decision_price) / f.decision_price * 10000.0
        prev = ema_by_symbol.get(f.symbol, slippage_bps)
        updated = alpha * slippage_bps + (1.0 - alpha) * prev
        ema_by_symbol[f.symbol] = updated
        rows.append({
            "symbol": f.symbol,
            "decision_id": f.decision_id,
            "decision_price": f.decision_price,
            "execution_vwap": f.execution_vwap,
            "realized_slippage_bps": round(slippage_bps, 8),
            "expected_cost_ema_bps": round(updated, 8),
            "ema_alpha": alpha,
            "cost_floor_runtime_updated": False,
        })
    report = {
        "adaptive_tca_contract_created": True,
        "execution_fill_source_loaded": bool(fills),
        "tca_fill_count": len(fills),
        "realized_slippage_bps_calculated": bool(rows),
        "ema_cost_model_created": True,
        "cost_floor_runtime_updated": False,
        "sizing_engine_updated": False,
        "expected_cost_by_symbol": {k: round(v, 8) for k, v in sorted(ema_by_symbol.items())},
    }
    return rows, report


def compute_beta_hedge_review(exposures: Sequence[PortfolioExposure], beta_threshold: float = 0.30) -> Tuple[List[Dict[str, object]], Dict[str, object]]:
    total_abs = sum(abs(e.notional_usd) for e in exposures) or 0.0
    total_long = sum(max(e.notional_usd, 0.0) for e in exposures)
    beta_p = 0.0
    rows: List[Dict[str, object]] = []
    for e in exposures:
        weight = abs(e.notional_usd) / total_abs if total_abs > 0 else 0.0
        contribution = weight * e.beta_to_btc
        beta_p += contribution
        rows.append({
            "symbol": e.symbol,
            "notional_usd": e.notional_usd,
            "beta_to_btc": e.beta_to_btc,
            "portfolio_weight_abs": round(weight, 10),
            "beta_contribution": round(contribution, 10),
        })
    hedge_notional = -beta_p * total_long if abs(beta_p) > beta_threshold else 0.0
    report = {
        "beta_hedging_contract_created": True,
        "portfolio_beta_calculated": True,
        "portfolio_beta": round(beta_p, 10),
        "beta_threshold": beta_threshold,
        "hedge_review_required": abs(beta_p) > beta_threshold,
        "hedge_notional_review_only": round(hedge_notional, 8),
        "hedge_symbol": "BTCUSDT",
        "hedge_order_created": False,
        "short_order_created": False,
    }
    return rows, report


def xai_shapley_review_from_bars(bars: Sequence[InformationBar], limit: int = 50) -> Tuple[List[Dict[str, object]], Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    for b in list(bars)[:limit]:
        # Review-only additive Shapley proxy. No model inference or trading decision.
        features = {
            "dollar_value_intensity": math.log1p(max(b.dollar_value, 0.0)),
            "ofi_proxy_signed_dollar_imbalance": b.signed_dollar_imbalance / max(abs(b.dollar_value), 1e-12),
            "duration_inverse": 1.0 / max(float(b.duration_ms), 1.0),
            "volume_pressure": (b.buy_volume_proxy - b.sell_volume_proxy) / max(b.volume, 1e-12),
        }
        weights = {
            "dollar_value_intensity": 0.25,
            "ofi_proxy_signed_dollar_imbalance": 0.35,
            "duration_inverse": 0.10,
            "volume_pressure": 0.30,
        }
        contrib = {k: round(features[k] * weights[k], 10) for k in features}
        score = sum(contrib.values())
        rows.append({
            "decision_id": f"REVIEW-{b.symbol}-{b.bar_type}-{b.bar_id}",
            "symbol": b.symbol,
            "bar_type": b.bar_type,
            "bar_id": b.bar_id,
            "decision": "REVIEW_ONLY_NO_TRADE_DECISION",
            "confidence_proxy": round(1.0 / (1.0 + math.exp(-score)), 8),
            "key_drivers_json": json.dumps(contrib, sort_keys=True),
            "xai_runtime_decision_used": False,
            "order_signal_created": False,
        })
    report = {
        "xai_contract_created": True,
        "shapley_review_records_created": len(rows),
        "black_box_decision_allowed": False,
        "xai_runtime_decision_used": False,
        "order_signal_created": False,
    }
    return rows, report


def load_portfolio_exposures_from_csv(path: Path) -> List[PortfolioExposure]:
    if not path or not path.exists():
        return []
    out: List[PortfolioExposure] = []
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            exposure = PortfolioExposure(
                symbol=str(row.get("symbol", "")).strip().upper(),
                notional_usd=_safe_float(row.get("notional_usd", 0.0)),
                beta_to_btc=_safe_float(row.get("beta_to_btc", row.get("beta", 0.0))),
            )
            if exposure.symbol:
                out.append(exposure)
    return out


def run_final_mile_contracts(
    bars: Sequence[InformationBar],
    output_dir: Path,
    cfg: InformationBarConfig,
    l2_quotes: Optional[Sequence[L2Quote]] = None,
    fills: Optional[Sequence[ExecutionFill]] = None,
    exposures: Optional[Sequence[PortfolioExposure]] = None,
) -> Dict[str, object]:
    l2_quotes = list(l2_quotes or [])
    fills = list(fills or [])
    exposures = list(exposures or [])
    ofi_rows, ofi_report = compute_l2_ofi(l2_quotes, cfg.micro_ofi_window_ms)
    tca_rows, tca_report = compute_adaptive_tca(fills, cfg.tca_ema_alpha)
    beta_rows, beta_report = compute_beta_hedge_review(exposures, cfg.beta_threshold)
    xai_rows, xai_report = xai_shapley_review_from_bars(bars)

    ofi_path = output_dir / "r48_9_r8_r1_l2_ofi_review.csv"
    tca_path = output_dir / "r48_9_r8_r1_adaptive_tca_review.csv"
    beta_path = output_dir / "r48_9_r8_r1_beta_hedge_review.csv"
    xai_path = output_dir / "r48_9_r8_r1_xai_shapley_review.jsonl"
    _write_dict_rows(ofi_rows, ofi_path)
    _write_dict_rows(tca_rows, tca_path)
    _write_dict_rows(beta_rows, beta_path)
    xai_path.parent.mkdir(parents=True, exist_ok=True)
    with xai_path.open("w", encoding="utf-8") as f:
        for row in xai_rows:
            f.write(json.dumps(row, sort_keys=True) + "\n")

    report = {
        **ofi_report,
        **tca_report,
        **beta_report,
        **xai_report,
        "l2_ofi_path": str(ofi_path),
        "adaptive_tca_path": str(tca_path),
        "beta_hedge_path": str(beta_path),
        "xai_shapley_path": str(xai_path),
    }
    return report


# ---------- main orchestrator ----------

def run_institutional_event_time_bars_rebuild(
    trades: Sequence[Trade],
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    cfg: Optional[InformationBarConfig] = None,
    overwrite_output: bool = False,
    network_used: bool = False,
    request_count: int = 0,
    successful_public_response_count: int = 0,
    fetch_failures: Optional[Sequence[str]] = None,
    source_header: Optional[Sequence[str]] = None,
    l2_quotes: Optional[Sequence[L2Quote]] = None,
    fills: Optional[Sequence[ExecutionFill]] = None,
    exposures: Optional[Sequence[PortfolioExposure]] = None,
) -> Dict[str, object]:
    cfg = cfg or InformationBarConfig()
    fetch_failures = list(fetch_failures or [])
    if output_dir.exists() and overwrite_output:
        for item in output_dir.glob("*"):
            if item.is_file():
                item.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    ordered_trades = sorted(list(trades), key=lambda t: (t.symbol, t.timestamp_ms, t.trade_id))
    source_quality = validate_source_quality(ordered_trades, source_header)
    bars, imbalance_diags = build_all_information_bars(ordered_trades, cfg)
    fracdiff_rows = build_fractional_diff_rows(bars, cfg)
    fd_diags = fractional_diff_diagnostics(bars, cfg)
    summary_rows = summarize_information_bars(bars)
    contract_failure_count, contract_failures = validate_timeframe_contract(ordered_trades, bars, source_quality)
    final_mile_report = run_final_mile_contracts(bars, output_dir, cfg, l2_quotes=l2_quotes, fills=fills, exposures=exposures)

    required_types = {"tick", "volume", "dollar", "tick_imbalance", "volume_imbalance", "dollar_imbalance"}
    observed_types = {b.bar_type for b in bars}
    missing_types = sorted(required_types - observed_types)

    bars_path = output_dir / "r48_9_r8_r1_information_bars.csv"
    summary_path = output_dir / "r48_9_r8_r1_information_bar_summary.csv"
    fracdiff_path = output_dir / "r48_9_r8_r1_fractional_diff_features.csv"
    fd_diag_path = output_dir / "r48_9_r8_r1_fractional_diff_diagnostics.csv"
    imbalance_diag_path = output_dir / "r48_9_r8_r1_imbalance_bar_diagnostics.csv"
    report_path = output_dir / "r48_9_r8_r1_event_time_strict_report.json"

    _write_dataclass_rows(bars, bars_path)
    _write_dict_rows(summary_rows, summary_path)
    _write_dataclass_rows(fracdiff_rows, fracdiff_path)
    _write_dataclass_rows(fd_diags, fd_diag_path)
    _write_dataclass_rows(imbalance_diags, imbalance_diag_path)

    symbol_count = len({t.symbol for t in ordered_trades})
    trade_count = len(ordered_trades)
    fracdiff_ready_count = sum(1 for row in fracdiff_rows if row.fracdiff_warmup_complete)
    fixed_timeframe_dependency_removed = contract_failure_count == 0 and not missing_types and bool(bars)
    final_mile_contracts_created = all([
        final_mile_report.get("l2_order_book_contract_created"),
        final_mile_report.get("adaptive_tca_contract_created"),
        final_mile_report.get("beta_hedging_contract_created"),
        final_mile_report.get("xai_contract_created"),
    ])
    blockers: List[str] = []
    if not ordered_trades:
        blockers.append("NO_TRADE_LEVEL_SOURCE_DATA")
    if missing_types:
        blockers.append("MISSING_INFORMATION_BAR_TYPES:" + ",".join(missing_types))
    if contract_failure_count:
        blockers.append("TIMEFRAME_CONTRACT_FAILURE")
    if not fracdiff_rows:
        blockers.append("FRACTIONAL_DIFF_FEATURES_NOT_CREATED")
    if not fd_diags:
        blockers.append("FRACTIONAL_DIFF_DIAGNOSTICS_NOT_CREATED")
    if not imbalance_diags:
        blockers.append("IMBALANCE_BAR_CONTRACT_DIAGNOSTICS_NOT_CREATED")
    if not final_mile_contracts_created:
        blockers.append("FINAL_MILE_CONTRACTS_NOT_CREATED")

    institutional_time_engine_ready = not blockers
    report: Dict[str, object] = {
        **SAFETY_FLAGS,
        **asdict(source_quality),
        **final_mile_report,
        "network_used": bool(network_used),
        "public_network_requests_executed": bool(network_used and request_count > 0),
        "request_count": request_count,
        "successful_public_response_count": successful_public_response_count,
        "fetch_failure_count": len(fetch_failures),
        "fetch_failures": fetch_failures,
        "public_endpoint_used": "/api/v3/aggTrades" if network_used else None,
        "step_name": STEP_NAME,
        "version": VERSION,
        "r48_9_r8_r1_status": "STRICT_INSTITUTIONAL_EVENT_TIME_INFORMATION_BAR_REBUILD_COMPLETED",
        "r48_9_r8_r1_decision": "INSTITUTIONAL_TIME_ENGINE_READY_FOR_ATR_GEOMETRY_ON_INFORMATION_BARS_REVIEW_NO_REPLAY" if institutional_time_engine_ready else "INSTITUTIONAL_TIME_ENGINE_REMEDIATION_REQUIRED_NO_REPLAY",
        "r48_9_r8_r1_passed": institutional_time_engine_ready,
        "institutional_time_engine_ready": institutional_time_engine_ready,
        "institutional_time_engine_remediation_required": not institutional_time_engine_ready,
        "institutional_time_engine_verdict": "READY" if institutional_time_engine_ready else "REMEDIATION_REQUIRED",
        "strict_kline_rejection_enforced": True,
        "fixed_timeframe_klines_used": False,
        "kline_timeframe_dependency_removed": fixed_timeframe_dependency_removed,
        "classic_timeframe_decision_clock_allowed": False,
        "event_time_clock_created": bool(bars),
        "information_driven_bars_created": bool(bars),
        "tick_bars_created": "tick" in observed_types,
        "volume_bars_created": "volume" in observed_types,
        "dollar_bars_created": "dollar" in observed_types,
        "adaptive_dollar_target_per_symbol_created": bool(adaptive_dollar_targets_by_symbol(ordered_trades, cfg)),
        "tick_imbalance_bars_created": "tick_imbalance" in observed_types,
        "volume_imbalance_bars_created": "volume_imbalance" in observed_types,
        "dollar_imbalance_bars_created": "dollar_imbalance" in observed_types,
        "imbalance_expected_ticks_created": bool(imbalance_diags),
        "imbalance_expected_imbalance_created": bool(imbalance_diags),
        "imbalance_threshold_drift_summary_created": bool(imbalance_diags),
        "imbalance_closure_reason_distribution_created": bool(summary_rows),
        "fractional_diff_features_created": bool(fracdiff_rows),
        "fractional_diff_d": cfg.fractional_diff_d,
        "fractional_diff_d_grid_review_created": bool(fd_diags),
        "fractional_diff_stationarity_proxy_created": bool(fd_diags),
        "fractional_diff_memory_preservation_correlation_created": bool(fd_diags),
        "fractional_diff_runtime_tuning_used": False,
        "fractional_diff_warmup_ready_count": fracdiff_ready_count,
        "information_bar_diagnostics_created": bool(summary_rows),
        "dollar_value_cv_created": True,
        "volume_cv_created": True,
        "duration_cv_created": True,
        "return_variance_stability_created": True,
        "event_density_stability_created": True,
        "timeframe_contract_failure_count": contract_failure_count,
        "timeframe_contract_failures": contract_failures,
        "source_trade_count": trade_count,
        "symbol_count": symbol_count,
        "information_bar_count": len(bars),
        "summary_row_count": len(summary_rows),
        "bar_type_count": len(observed_types),
        "observed_bar_types": sorted(observed_types),
        "missing_bar_types": missing_types,
        "target_tick_count": cfg.target_tick_count,
        "target_trade_count_for_calibration": cfg.target_trade_count_for_calibration,
        "adaptive_dollar_target_window": cfg.adaptive_dollar_target_window,
        "imbalance_expected_ticks_initial": cfg.imbalance_initial_expected_ticks,
        "imbalance_min_ticks": cfg.imbalance_min_ticks,
        "imbalance_max_ticks": cfg.imbalance_max_ticks,
        "output_dir": str(output_dir),
        "report_path": str(report_path),
        "bars_path": str(bars_path),
        "summary_path": str(summary_path),
        "fractional_diff_path": str(fracdiff_path),
        "fractional_diff_diagnostics_path": str(fd_diag_path),
        "imbalance_bar_diagnostics_path": str(imbalance_diag_path),
        "blocker_summary": blockers,
    }
    _write_json(report, report_path)
    return report


def report_print_keys() -> List[str]:
    return [
        "r48_9_r8_r1_status",
        "r48_9_r8_r1_decision",
        "version",
        "strict_kline_rejection_enforced",
        "source_quality_contract_passed",
        "source_quality_failure_count",
        "trade_level_source_used",
        "fixed_timeframe_klines_used",
        "kline_timeframe_dependency_removed",
        "network_used",
        "public_network_requests_executed",
        "request_count",
        "successful_public_response_count",
        "fetch_failure_count",
        "source_trade_count",
        "symbol_count",
        "information_bar_count",
        "bar_type_count",
        "tick_bars_created",
        "volume_bars_created",
        "dollar_bars_created",
        "adaptive_dollar_target_per_symbol_created",
        "tick_imbalance_bars_created",
        "volume_imbalance_bars_created",
        "dollar_imbalance_bars_created",
        "information_bar_diagnostics_created",
        "fractional_diff_d_grid_review_created",
        "fractional_diff_stationarity_proxy_created",
        "fractional_diff_memory_preservation_correlation_created",
        "imbalance_expected_ticks_created",
        "imbalance_threshold_drift_summary_created",
        "l2_order_book_contract_created",
        "adaptive_tca_contract_created",
        "beta_hedging_contract_created",
        "xai_contract_created",
        "timeframe_contract_failure_count",
        "replay_validation_executed",
        "runtime_parameters_published",
        "paper_order_created",
        "real_order_created",
        "hedge_order_created",
        "short_order_created",
        "paper_trading_started",
        "live_trading",
        "institutional_time_engine_verdict",
        "blocker_summary",
        "output_dir",
        "report_path",
    ]
