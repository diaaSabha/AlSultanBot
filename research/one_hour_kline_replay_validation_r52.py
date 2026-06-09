"""
AlSultanBot r52.0 - One-Hour Kline Replay Validation.

Purpose:
    Validate the original r48.9-r1 kline signal on 1h Binance public klines
    before continuing any information-bar alpha rebuild path.

Design correction tested:
    - Preserve the original r48.9 signal: EMA + range_position + momentum + ATR filter.
    - Change only the replay interval to 1h to test whether cost_r geometry improves
      without replacing the signal with information-bar price-extension logic.

Hard boundaries:
    - Binance public klines only.
    - No API key.
    - No private endpoints.
    - No signed requests.
    - No account/order routes.
    - No paper start.
    - No paper order.
    - No real order.
    - No live trading.
    - No runtime parameter publishing.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from statistics import median
from typing import Any, Dict, List, Optional, Sequence, Tuple
import argparse
import csv
import json
import time
from datetime import datetime, timezone

from research.live_public_pre_paper_profitability_replay_gate import (
    DEFAULT_SYMBOLS,
    LivePublicCandle,
    LivePublicFetchManifestRow,
    ReplayTrade,
    fetch_binance_public_klines,
    run_replay_for_symbol,
    _validate_symbol,
    _validate_interval,
)

VERSION = "0.45.7.52-r52.0"
STEP_NAME = "One-Hour Kline Replay Validation / Original r48.9 Signal / No Activation"
DEFAULT_INTERVAL = "1h"
DEFAULT_LIMIT = 1000
MIN_CLOSED_REPLAY_TRADES = 100
MIN_GROSS_EXPECTANCY_R = 0.03
MIN_NET_EXPECTANCY_R = 0.03
MIN_NET_PROFIT_FACTOR = 1.15
MIN_NET_WIN_RATE = 0.52
MAX_NET_DRAWDOWN_R = 120.0
MAX_TOP_SYMBOL_TRADE_CONCENTRATION = 0.45
MAX_ONE_HOUR_LATEST_CANDLE_AGE_MINUTES = 95.0
R48_R9_R5_REPORT_PATH = "memory/live_public_timeframe_risk_geometry_diagnostic/r48_9_r5_timeframe_risk_geometry_report.json"
R51_2_REPORT_PATH = "memory/direction_brain_gate_reconstruction_r51_2/r51_2_direction_brain_gate_reconstruction_report.json"

FORBIDDEN_BOUNDARIES: Dict[str, Any] = {
    "public_data_only": True,
    "binance_public_klines_only": True,
    "live_public_market_data_used": True,
    "information_bars_used": False,
    "price_extension_signal_used": False,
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
    "parameter_tuning_during_replay": False,
}


@dataclass(frozen=True)
class SourceDiagnosticStatus:
    r48_9_r5_report_loaded: bool
    r48_9_r5_decision: str
    one_hour_cost_geometry_improved_vs_5m: bool
    current_1h_median_cost_r: float
    current_5m_median_cost_r: float
    current_1h_floor_activated_percent: float
    current_5m_floor_activated_percent: float
    current_1h_median_required_break_even_win_rate: float
    r51_2_report_loaded: bool
    r51_2_decision: str
    r51_2_confirmed_no_information_bar_edge: bool
    blockers: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class DualReplayMetrics:
    closed_trade_count: int
    win_count_gross: int
    win_count_net: int
    gross_win_rate: float
    net_win_rate: float
    gross_profit_r: float
    gross_loss_r_abs: float
    gross_profit_factor: float
    net_profit_r: float
    net_loss_r_abs: float
    net_profit_factor: float
    total_gross_r: float
    total_net_r: float
    gross_expectancy_r: float
    net_expectancy_r: float
    median_cost_r: float
    average_cost_r: float
    p75_cost_r: float
    max_drawdown_r: float
    false_entry_rate_net: float
    symbol_count: int
    non_negative_gross_symbol_count: int
    non_negative_net_symbol_count: int
    gross_symbol_non_negative_rate: float
    net_symbol_non_negative_rate: float
    top_symbol_trade_concentration: float


@dataclass(frozen=True)
class R52Report:
    r52_status: str
    r52_decision: str
    version: str
    step_name: str
    source_r48_9_r5_report_loaded: bool
    source_r48_9_r5_decision: str
    source_one_hour_cost_geometry_improved_vs_5m: bool
    source_current_1h_median_cost_r: float
    source_current_5m_median_cost_r: float
    source_current_1h_floor_activated_percent: float
    source_current_5m_floor_activated_percent: float
    source_current_1h_median_required_break_even_win_rate: float
    source_r51_2_report_loaded: bool
    source_r51_2_decision: str
    source_r51_2_confirmed_no_information_bar_edge: bool
    original_r48_9_signal_preserved: bool
    only_interval_changed_to_1h: bool
    requested_interval: str
    requested_symbol_count: int
    usable_live_public_symbol_count: int
    live_public_candle_count: int
    latest_live_public_candle_age_minutes: float
    public_network_request_count: int
    closed_replay_trade_count: int
    minimum_closed_replay_trades: int
    gross_win_rate: float
    net_win_rate: float
    gross_profit_factor: float
    net_profit_factor: float
    total_gross_r: float
    total_net_r: float
    gross_expectancy_r: float
    net_expectancy_r: float
    median_cost_r: float
    average_cost_r: float
    p75_cost_r: float
    max_drawdown_r: float
    false_entry_rate_net: float
    gross_symbol_non_negative_rate: float
    net_symbol_non_negative_rate: float
    top_symbol_trade_concentration: float
    gross_edge_candidate_found: bool
    net_edge_candidate_found: bool
    one_hour_kline_hypothesis_supported: bool
    next_step_allowed: str
    edge_evidence_approved_for_activation: bool
    paper_start_allowed: bool
    blocker_summary: List[str]
    output_dir: str
    r52_report_path: str
    public_data_only: bool
    binance_public_klines_only: bool
    live_public_market_data_used: bool
    information_bars_used: bool
    price_extension_signal_used: bool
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
    runtime_parameters_published: bool
    sizing_modified: bool
    xgb_retrained: bool
    parameter_tuning_during_replay: bool


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "pass", "passed", "approved"}
    return bool(value)


def _read_json_if_exists(path: str | Path) -> Dict[str, Any]:
    p = Path(path)
    if not p.exists():
        return {}
    try:
        with p.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except Exception:
        return {}


def load_source_diagnostics(
    r48_9_r5_report_path: str | Path = R48_R9_R5_REPORT_PATH,
    r51_2_report_path: str | Path = R51_2_REPORT_PATH,
) -> SourceDiagnosticStatus:
    blockers: List[str] = []
    r48 = _read_json_if_exists(r48_9_r5_report_path)
    r51 = _read_json_if_exists(r51_2_report_path)
    r48_loaded = bool(r48)
    r51_loaded = bool(r51)
    one_hour_improved = _safe_bool(r48.get("one_hour_cost_geometry_improved_vs_5m"))
    current_1h_cost = _safe_float(r48.get("current_1h_median_cost_r"))
    current_5m_cost = _safe_float(r48.get("current_5m_median_cost_r"))
    if not r48_loaded:
        blockers.append("SOURCE_R48_9_R5_TIMEFRAME_GEOMETRY_REPORT_NOT_FOUND_WARNING")
    elif not one_hour_improved:
        blockers.append("SOURCE_R48_9_R5_DID_NOT_CONFIRM_1H_COST_GEOMETRY_WARNING")
    r51_no_edge = (
        str(r51.get("r51_2_decision", "")).upper() == "DIRECTION_BRAIN_GATE_RECONSTRUCTION_HELD_NO_EDGE_VARIANT_NO_ACTIVATION"
        or not _safe_bool(r51.get("diagnostic_edge_candidate_found", True))
    ) if r51_loaded else False
    if not r51_loaded:
        blockers.append("SOURCE_R51_2_REPORT_NOT_FOUND_WARNING")
    return SourceDiagnosticStatus(
        r48_9_r5_report_loaded=r48_loaded,
        r48_9_r5_decision=str(r48.get("r48_9_r5_decision", "MISSING")),
        one_hour_cost_geometry_improved_vs_5m=one_hour_improved,
        current_1h_median_cost_r=current_1h_cost,
        current_5m_median_cost_r=current_5m_cost,
        current_1h_floor_activated_percent=_safe_float(r48.get("current_1h_floor_activated_percent")),
        current_5m_floor_activated_percent=_safe_float(r48.get("current_5m_floor_activated_percent")),
        current_1h_median_required_break_even_win_rate=_safe_float(r48.get("current_1h_median_required_break_even_win_rate")),
        r51_2_report_loaded=r51_loaded,
        r51_2_decision=str(r51.get("r51_2_decision", "MISSING")),
        r51_2_confirmed_no_information_bar_edge=r51_no_edge,
        blockers=blockers,
    )


def fetch_one_hour_public_candles(
    symbols: Sequence[str],
    limit: int = DEFAULT_LIMIT,
    progress: bool = False,
) -> Tuple[List[LivePublicCandle], List[LivePublicFetchManifestRow], int, List[str]]:
    selected = [_validate_symbol(s) for s in symbols]
    limit = max(200, min(int(limit), 1000))
    all_candles: List[LivePublicCandle] = []
    manifest: List[LivePublicFetchManifestRow] = []
    blockers: List[str] = []
    request_count = 0
    now_ms = int(time.time() * 1000)
    for symbol in selected:
        try:
            candles, base_url, used_requests = fetch_binance_public_klines(symbol=symbol, interval=DEFAULT_INTERVAL, limit=limit)
            request_count += used_requests
            latest = max((c.close_time_ms for c in candles), default=0)
            age = ((now_ms - latest) / 60000.0) if latest else 999999.0
            usable = len(candles) >= 200 and age <= MAX_ONE_HOUR_LATEST_CANDLE_AGE_MINUTES
            reason = "OK" if usable else f"INSUFFICIENT_OR_STALE_1H_KLINES:{len(candles)}:{round(age, 3)}"
            manifest.append(LivePublicFetchManifestRow(
                symbol=symbol,
                interval=DEFAULT_INTERVAL,
                base_url=base_url,
                public_endpoint_path="/api/v3/klines",
                candle_count=len(candles),
                latest_close_time_utc=datetime.fromtimestamp(latest / 1000, tz=timezone.utc).isoformat() if latest else "",
                latest_candle_age_minutes=round(age, 6),
                usable=usable,
                reason=reason,
            ))
            if usable:
                all_candles.extend(candles)
            if progress:
                print(f"r52_progress=fetched_1h_klines:{symbol}:{len(candles)}:{reason}")
        except Exception as exc:
            request_count += 1
            blockers.append(f"PUBLIC_1H_KLINE_FETCH_FAILED:{symbol}:{type(exc).__name__}")
            manifest.append(LivePublicFetchManifestRow(
                symbol=symbol,
                interval=DEFAULT_INTERVAL,
                base_url="",
                public_endpoint_path="/api/v3/klines",
                candle_count=0,
                latest_close_time_utc="",
                latest_candle_age_minutes=999999.0,
                usable=False,
                reason=f"FETCH_FAILED:{type(exc).__name__}",
            ))
    return all_candles, manifest, request_count, blockers


def run_original_signal_one_hour_replay(candles: Sequence[LivePublicCandle]) -> List[ReplayTrade]:
    by_symbol: Dict[str, List[LivePublicCandle]] = {}
    for candle in candles:
        if _validate_interval(candle.interval) != DEFAULT_INTERVAL:
            continue
        by_symbol.setdefault(candle.symbol, []).append(candle)
    trades: List[ReplayTrade] = []
    for symbol in sorted(by_symbol):
        trades.extend(run_replay_for_symbol(sorted(by_symbol[symbol], key=lambda c: c.open_time_ms)))
    return sorted(trades, key=lambda t: (t.entry_time, t.symbol))


def _percentile(values: Sequence[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = int(round((len(ordered) - 1) * q))
    return ordered[max(0, min(idx, len(ordered) - 1))]


def compute_dual_metrics(trades: Sequence[ReplayTrade]) -> DualReplayMetrics:
    count = len(trades)
    if count == 0:
        return DualReplayMetrics(
            closed_trade_count=0,
            win_count_gross=0,
            win_count_net=0,
            gross_win_rate=0.0,
            net_win_rate=0.0,
            gross_profit_r=0.0,
            gross_loss_r_abs=0.0,
            gross_profit_factor=0.0,
            net_profit_r=0.0,
            net_loss_r_abs=0.0,
            net_profit_factor=0.0,
            total_gross_r=0.0,
            total_net_r=0.0,
            gross_expectancy_r=0.0,
            net_expectancy_r=0.0,
            median_cost_r=0.0,
            average_cost_r=0.0,
            p75_cost_r=0.0,
            max_drawdown_r=0.0,
            false_entry_rate_net=0.0,
            symbol_count=0,
            non_negative_gross_symbol_count=0,
            non_negative_net_symbol_count=0,
            gross_symbol_non_negative_rate=0.0,
            net_symbol_non_negative_rate=0.0,
            top_symbol_trade_concentration=0.0,
        )
    gross_wins = [t for t in trades if t.gross_r > 0]
    net_wins = [t for t in trades if t.net_r > 0]
    gross_profit = sum(t.gross_r for t in trades if t.gross_r > 0)
    gross_loss = abs(sum(t.gross_r for t in trades if t.gross_r <= 0))
    net_profit = sum(t.net_r for t in trades if t.net_r > 0)
    net_loss = abs(sum(t.net_r for t in trades if t.net_r <= 0))
    total_gross = sum(t.gross_r for t in trades)
    total_net = sum(t.net_r for t in trades)
    equity = 0.0
    peak = 0.0
    max_dd = 0.0
    for t in trades:
        equity += t.net_r
        peak = max(peak, equity)
        max_dd = max(max_dd, peak - equity)
    costs = [max(0.0, t.fee_r + t.slippage_r) for t in trades]
    by_symbol_gross: Dict[str, float] = {}
    by_symbol_net: Dict[str, float] = {}
    by_symbol_count: Dict[str, int] = {}
    for t in trades:
        by_symbol_gross[t.symbol] = by_symbol_gross.get(t.symbol, 0.0) + t.gross_r
        by_symbol_net[t.symbol] = by_symbol_net.get(t.symbol, 0.0) + t.net_r
        by_symbol_count[t.symbol] = by_symbol_count.get(t.symbol, 0) + 1
    symbol_count = len(by_symbol_count)
    return DualReplayMetrics(
        closed_trade_count=count,
        win_count_gross=len(gross_wins),
        win_count_net=len(net_wins),
        gross_win_rate=round(len(gross_wins) / count, 8),
        net_win_rate=round(len(net_wins) / count, 8),
        gross_profit_r=round(gross_profit, 8),
        gross_loss_r_abs=round(gross_loss, 8),
        gross_profit_factor=round((gross_profit / gross_loss) if gross_loss > 0 else (999.0 if gross_profit > 0 else 0.0), 8),
        net_profit_r=round(net_profit, 8),
        net_loss_r_abs=round(net_loss, 8),
        net_profit_factor=round((net_profit / net_loss) if net_loss > 0 else (999.0 if net_profit > 0 else 0.0), 8),
        total_gross_r=round(total_gross, 8),
        total_net_r=round(total_net, 8),
        gross_expectancy_r=round(total_gross / count, 8),
        net_expectancy_r=round(total_net / count, 8),
        median_cost_r=round(median(costs), 8),
        average_cost_r=round(sum(costs) / len(costs), 8),
        p75_cost_r=round(_percentile(costs, 0.75), 8),
        max_drawdown_r=round(max_dd, 8),
        false_entry_rate_net=round(sum(1 for t in trades if t.net_r <= -0.25) / count, 8),
        symbol_count=symbol_count,
        non_negative_gross_symbol_count=sum(1 for v in by_symbol_gross.values() if v >= 0),
        non_negative_net_symbol_count=sum(1 for v in by_symbol_net.values() if v >= 0),
        gross_symbol_non_negative_rate=round((sum(1 for v in by_symbol_gross.values() if v >= 0) / symbol_count) if symbol_count else 0.0, 8),
        net_symbol_non_negative_rate=round((sum(1 for v in by_symbol_net.values() if v >= 0) / symbol_count) if symbol_count else 0.0, 8),
        top_symbol_trade_concentration=round((max(by_symbol_count.values()) / count) if by_symbol_count else 1.0, 8),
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


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)


def _symbol_attribution(trades: Sequence[ReplayTrade]) -> List[Dict[str, Any]]:
    by_symbol: Dict[str, List[ReplayTrade]] = {}
    for t in trades:
        by_symbol.setdefault(t.symbol, []).append(t)
    rows: List[Dict[str, Any]] = []
    for symbol, items in sorted(by_symbol.items()):
        gross = sum(t.gross_r for t in items)
        net = sum(t.net_r for t in items)
        costs = [t.fee_r + t.slippage_r for t in items]
        rows.append({
            "symbol": symbol,
            "trade_count": len(items),
            "gross_win_rate": round(sum(1 for t in items if t.gross_r > 0) / len(items), 8),
            "net_win_rate": round(sum(1 for t in items if t.net_r > 0) / len(items), 8),
            "total_gross_r": round(gross, 8),
            "total_net_r": round(net, 8),
            "gross_expectancy_r": round(gross / len(items), 8),
            "net_expectancy_r": round(net / len(items), 8),
            "median_cost_r": round(median(costs), 8) if costs else 0.0,
        })
    return rows


def _build_report(
    source: SourceDiagnosticStatus,
    candles: Sequence[LivePublicCandle],
    manifest: Sequence[LivePublicFetchManifestRow],
    trades: Sequence[ReplayTrade],
    metrics: DualReplayMetrics,
    request_count: int,
    output_dir: Path,
    report_path: Path,
    data_blockers: Sequence[str],
    requested_symbol_count: int,
) -> R52Report:
    blockers: List[str] = list(data_blockers)
    warning_blockers = list(source.blockers)
    if len({m.symbol for m in manifest if m.usable}) < 3:
        blockers.append("INSUFFICIENT_1H_SYMBOL_COVERAGE")
    if metrics.closed_trade_count < MIN_CLOSED_REPLAY_TRADES:
        blockers.append("INSUFFICIENT_1H_REPLAY_TRADE_SAMPLE")
    if metrics.top_symbol_trade_concentration > MAX_TOP_SYMBOL_TRADE_CONCENTRATION:
        blockers.append("TOP_SYMBOL_TRADE_CONCENTRATION_WARNING")

    gross_edge = (
        metrics.closed_trade_count >= MIN_CLOSED_REPLAY_TRADES
        and metrics.gross_expectancy_r >= MIN_GROSS_EXPECTANCY_R
        and metrics.gross_profit_factor > 1.0
    )
    net_edge = (
        gross_edge
        and metrics.net_expectancy_r >= MIN_NET_EXPECTANCY_R
        and metrics.net_profit_factor >= MIN_NET_PROFIT_FACTOR
        and metrics.net_win_rate >= MIN_NET_WIN_RATE
        and metrics.max_drawdown_r <= MAX_NET_DRAWDOWN_R
        and metrics.top_symbol_trade_concentration <= MAX_TOP_SYMBOL_TRADE_CONCENTRATION
    )
    hypothesis_supported = bool(source.one_hour_cost_geometry_improved_vs_5m and gross_edge)
    if metrics.closed_trade_count >= MIN_CLOSED_REPLAY_TRADES and not gross_edge:
        blockers.append("ORIGINAL_R48_SIGNAL_1H_GROSS_EDGE_NOT_PROVEN")
    elif gross_edge and not net_edge:
        blockers.append("ONE_HOUR_GROSS_EDGE_FOUND_NET_EDGE_NOT_PROVEN")
    if net_edge:
        decision = "ONE_HOUR_ORIGINAL_SIGNAL_NET_EDGE_CANDIDATE_READY_FOR_EXPANDED_FORWARD_CONFIRMATION_NO_ACTIVATION"
        status = "ONE_HOUR_KLINE_REPLAY_VALIDATION_COMPLETED"
        next_step = "R52_1_EXPANDED_1H_FORWARD_WALK_REPLAY_NO_ACTIVATION"
    elif gross_edge:
        decision = "ONE_HOUR_ORIGINAL_SIGNAL_GROSS_EDGE_FOUND_NET_COST_OR_DRAWDOWN_REMEDIATION_REQUIRED_NO_ACTIVATION"
        status = "ONE_HOUR_KLINE_REPLAY_VALIDATION_COMPLETED"
        next_step = "R52_1_COST_DRAWDOWN_REMEDIATION_ON_ORIGINAL_1H_SIGNAL_NO_ACTIVATION"
    else:
        decision = "ONE_HOUR_ORIGINAL_SIGNAL_REPLAY_HELD_GROSS_EDGE_NOT_PROVEN_NO_ACTIVATION"
        status = "ONE_HOUR_KLINE_REPLAY_VALIDATION_COMPLETED" if metrics.closed_trade_count >= MIN_CLOSED_REPLAY_TRADES else "ONE_HOUR_KLINE_REPLAY_VALIDATION_HELD_SAMPLE_REQUIRED"
        next_step = "R52_1_ORIGINAL_SIGNAL_FEATURE_ATTRIBUTION_OR_REBUILD_NO_ACTIVATION"

    latest_age = max([m.latest_candle_age_minutes for m in manifest if m.usable] or [999999.0])
    return R52Report(
        r52_status=status,
        r52_decision=decision,
        version=VERSION,
        step_name=STEP_NAME,
        source_r48_9_r5_report_loaded=source.r48_9_r5_report_loaded,
        source_r48_9_r5_decision=source.r48_9_r5_decision,
        source_one_hour_cost_geometry_improved_vs_5m=source.one_hour_cost_geometry_improved_vs_5m,
        source_current_1h_median_cost_r=source.current_1h_median_cost_r,
        source_current_5m_median_cost_r=source.current_5m_median_cost_r,
        source_current_1h_floor_activated_percent=source.current_1h_floor_activated_percent,
        source_current_5m_floor_activated_percent=source.current_5m_floor_activated_percent,
        source_current_1h_median_required_break_even_win_rate=source.current_1h_median_required_break_even_win_rate,
        source_r51_2_report_loaded=source.r51_2_report_loaded,
        source_r51_2_decision=source.r51_2_decision,
        source_r51_2_confirmed_no_information_bar_edge=source.r51_2_confirmed_no_information_bar_edge,
        original_r48_9_signal_preserved=True,
        only_interval_changed_to_1h=True,
        requested_interval=DEFAULT_INTERVAL,
        requested_symbol_count=requested_symbol_count,
        usable_live_public_symbol_count=len({m.symbol for m in manifest if m.usable}),
        live_public_candle_count=len(candles),
        latest_live_public_candle_age_minutes=round(latest_age, 6),
        public_network_request_count=request_count,
        closed_replay_trade_count=metrics.closed_trade_count,
        minimum_closed_replay_trades=MIN_CLOSED_REPLAY_TRADES,
        gross_win_rate=metrics.gross_win_rate,
        net_win_rate=metrics.net_win_rate,
        gross_profit_factor=metrics.gross_profit_factor,
        net_profit_factor=metrics.net_profit_factor,
        total_gross_r=metrics.total_gross_r,
        total_net_r=metrics.total_net_r,
        gross_expectancy_r=metrics.gross_expectancy_r,
        net_expectancy_r=metrics.net_expectancy_r,
        median_cost_r=metrics.median_cost_r,
        average_cost_r=metrics.average_cost_r,
        p75_cost_r=metrics.p75_cost_r,
        max_drawdown_r=metrics.max_drawdown_r,
        false_entry_rate_net=metrics.false_entry_rate_net,
        gross_symbol_non_negative_rate=metrics.gross_symbol_non_negative_rate,
        net_symbol_non_negative_rate=metrics.net_symbol_non_negative_rate,
        top_symbol_trade_concentration=metrics.top_symbol_trade_concentration,
        gross_edge_candidate_found=gross_edge,
        net_edge_candidate_found=net_edge,
        one_hour_kline_hypothesis_supported=hypothesis_supported,
        next_step_allowed=next_step,
        edge_evidence_approved_for_activation=False,
        paper_start_allowed=False,
        blocker_summary=blockers + warning_blockers,
        output_dir=str(output_dir),
        r52_report_path=str(report_path),
        **FORBIDDEN_BOUNDARIES,
    )


def run_one_hour_kline_replay_validation_r52(
    output_dir: str | Path = "memory/one_hour_kline_replay_validation_r52",
    overwrite_output: bool = False,
    progress: bool = False,
    symbols: Optional[Sequence[str]] = None,
    limit: int = DEFAULT_LIMIT,
    injected_candles: Optional[Sequence[LivePublicCandle]] = None,
    live_public_network_required: bool = True,
) -> R52Report:
    out = Path(output_dir)
    if out.exists() and any(out.iterdir()) and not overwrite_output:
        raise FileExistsError(f"Output directory already contains files: {out}")
    out.mkdir(parents=True, exist_ok=True)
    selected_symbols = tuple(_validate_symbol(s) for s in (symbols or DEFAULT_SYMBOLS))
    source = load_source_diagnostics()
    blockers: List[str] = []
    manifest: List[LivePublicFetchManifestRow] = []
    request_count = 0
    candles: List[LivePublicCandle] = []
    if injected_candles is not None:
        candles = [c for c in injected_candles if c.interval == DEFAULT_INTERVAL]
        now_ms = int(time.time() * 1000)
        for symbol in sorted({c.symbol for c in candles}):
            per_symbol = [c for c in candles if c.symbol == symbol]
            latest = max((c.close_time_ms for c in per_symbol), default=0)
            age = ((now_ms - latest) / 60000.0) if latest else 999999.0
            manifest.append(LivePublicFetchManifestRow(
                symbol=symbol,
                interval=DEFAULT_INTERVAL,
                base_url="INJECTED_PUBLIC_FIXTURE",
                public_endpoint_path="/api/v3/klines",
                candle_count=len(per_symbol),
                latest_close_time_utc=datetime.fromtimestamp(latest / 1000, tz=timezone.utc).isoformat() if latest else "",
                latest_candle_age_minutes=round(age, 6),
                usable=len(per_symbol) >= 150,
                reason="INJECTED_PUBLIC_FIXTURE",
            ))
    elif live_public_network_required:
        candles, manifest, request_count, blockers = fetch_one_hour_public_candles(selected_symbols, limit=limit, progress=progress)
    else:
        blockers.append("LIVE_PUBLIC_NETWORK_REQUIRED_BUT_DISABLED")
    if not candles:
        blockers.append("ONE_HOUR_PUBLIC_KLINES_NOT_AVAILABLE")
    trades = run_original_signal_one_hour_replay(candles) if candles else []
    metrics = compute_dual_metrics(trades)
    if progress:
        print(f"r52_progress=closed_1h_replay_trades:{metrics.closed_trade_count}")
    _write_csv(out / "r52_1h_public_fetch_manifest.csv", manifest)
    _write_csv(out / "r52_1h_replay_trades.csv", trades)
    _write_csv(out / "r52_1h_symbol_attribution.csv", _symbol_attribution(trades))
    report_path = out / "r52_one_hour_kline_replay_validation_report.json"
    report = _build_report(
        source=source,
        candles=candles,
        manifest=manifest,
        trades=trades,
        metrics=metrics,
        request_count=request_count,
        output_dir=out,
        report_path=report_path,
        data_blockers=blockers,
        requested_symbol_count=len(selected_symbols),
    )
    _write_json(report_path, asdict(report))
    return report


def report_to_cli_lines(report: R52Report) -> List[str]:
    data = asdict(report)
    ordered = [
        "r52_status", "r52_decision", "version",
        "source_r48_9_r5_report_loaded", "source_one_hour_cost_geometry_improved_vs_5m",
        "source_current_1h_median_cost_r", "source_current_5m_median_cost_r",
        "source_current_1h_floor_activated_percent", "source_current_5m_floor_activated_percent",
        "source_r51_2_report_loaded", "source_r51_2_confirmed_no_information_bar_edge",
        "original_r48_9_signal_preserved", "only_interval_changed_to_1h",
        "information_bars_used", "price_extension_signal_used",
        "requested_interval", "live_public_candle_count", "usable_live_public_symbol_count",
        "closed_replay_trade_count", "minimum_closed_replay_trades",
        "gross_win_rate", "net_win_rate", "gross_profit_factor", "net_profit_factor",
        "total_gross_r", "total_net_r", "gross_expectancy_r", "net_expectancy_r",
        "median_cost_r", "average_cost_r", "p75_cost_r", "max_drawdown_r",
        "gross_symbol_non_negative_rate", "net_symbol_non_negative_rate", "top_symbol_trade_concentration",
        "gross_edge_candidate_found", "net_edge_candidate_found", "one_hour_kline_hypothesis_supported",
        "next_step_allowed", "edge_evidence_approved_for_activation", "paper_start_allowed",
        "real_order_created", "runtime_parameters_published", "blocker_summary",
    ]
    return [f"{key}={data[key]}" for key in ordered]


def main() -> None:
    parser = argparse.ArgumentParser(description="Run r52 one-hour kline replay validation with original r48.9 signal.")
    parser.add_argument("--output-dir", default="memory/one_hour_kline_replay_validation_r52")
    parser.add_argument("--symbols", default=",".join(DEFAULT_SYMBOLS))
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    symbols = [s.strip() for s in args.symbols.split(",") if s.strip()]
    report = run_one_hour_kline_replay_validation_r52(
        output_dir=args.output_dir,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
        symbols=symbols,
        limit=args.limit,
        live_public_network_required=True,
    )
    for line in report_to_cli_lines(report):
        print(line)


if __name__ == "__main__":
    main()
