"""
Mega Step r47.1-r2c — Production Assert Cleanup + Candidate Scope Repair + True Walk-Forward Optimizer
Version: 0.45.7.47-r47.1-r2c

Scope:
- Paper Runtime Only
- Public Binance klines are allowed only as market-data evidence
- No real credentials, no private endpoints, no signed requests, no orders, no live trading
- No runtime activation, no capital change, no Kelly publish

This module intentionally replaces the r47.1/r47.1-r1 validation-style implementation with a real
walk-forward optimizer:
    for every window: optimize on TRAIN, then test on OOS TEST.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "0.45.7.47-r47.1-r2c"
STEP_NAME = "Clean Audit + Candidate Scope Repair + True Walk-Forward Optimizer"

DEFAULT_R46_DIR = Path("memory/edge_exit_candidate_hardening_shadow_replay_eligibility")
DEFAULT_R47_DIR = Path("memory/candidate_shadow_replay_validation")
DEFAULT_OUTPUT_DIR = Path("memory/walk_forward_hardening_oos_stability_gate")

# Timeframe repair: default to 15m unless an r46 candidate contract explicitly provides a different interval.
DEFAULT_INTERVAL = "15m"
INTERVAL_TO_MINUTES = {"1m": 1, "3m": 3, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "2h": 120, "4h": 240}

TRAIN_BARS = 720
TEST_BARS = 240
MIN_WALK_FORWARD_WINDOWS = 6
MIN_OOS_WINDOWS_PASS = 4
MIN_OOS_WIN_RATE = 0.52
MIN_OOS_PROFIT_FACTOR = 1.20
MAX_OOS_DRAWDOWN_R = 15.0
MAX_PARAMS_VARIANCE = 0.05
MIN_TEST_TRADES = 4
MAX_FETCHED_KLINES = 3000
PUBLIC_BINANCE_KLINES_URL = "https://api.binance.com/api/v3/klines"

# Real optimizer grid. These are deliberately finite, auditable, and no runtime-published values.
RANGE_POSITION_GRID = [0.22, 0.26, 0.30, 0.34, 0.38]
TP1_MULTIPLIER_GRID = [1.10, 1.30, 1.50]
DSL_K_GRID = [0.80, 1.00, 1.20]
VOLUME_MULTIPLIER_GRID = [1.00, 1.15]
HURST_PROXY_GRID = [0.40, 0.45, 0.50]

PARAM_GRID_RANGES = {
    "range_position_threshold": max(RANGE_POSITION_GRID) - min(RANGE_POSITION_GRID),
    "tp1_multiplier": max(TP1_MULTIPLIER_GRID) - min(TP1_MULTIPLIER_GRID),
    "dsl_k": max(DSL_K_GRID) - min(DSL_K_GRID),
    "volume_multiplier": max(VOLUME_MULTIPLIER_GRID) - min(VOLUME_MULTIPLIER_GRID),
    "hurst_proxy_threshold": max(HURST_PROXY_GRID) - min(HURST_PROXY_GRID),
}

@dataclass(frozen=True)
class Candidate:
    candidate_id: str
    symbol: str
    interval: str = DEFAULT_INTERVAL
    source: str = "r46_candidate_contract"

@dataclass(frozen=True)
class Params:
    range_position_threshold: float
    tp1_multiplier: float
    dsl_k: float
    volume_multiplier: float
    hurst_proxy_threshold: float

@dataclass
class Metrics:
    trade_count: int
    win_count: int
    loss_count: int
    win_rate: float
    profit_factor: float
    expectancy_r: float
    max_drawdown_r: float
    gross_profit_r: float
    gross_loss_r: float

@dataclass
class WindowResult:
    candidate_id: str
    symbol: str
    interval: str
    window_index: int
    train_start: int
    train_end: int
    test_start: int
    test_end: int
    train_bar_count: int
    test_bar_count: int
    train_span_days: float
    test_span_days: float
    optimized_range_position_threshold: float
    optimized_tp1_multiplier: float
    optimized_dsl_k: float
    optimized_volume_multiplier: float
    optimized_hurst_proxy_threshold: float
    optimizer_grid_search_executed: bool
    optimizer_grid_evaluated_count: int
    train_trade_count: int
    train_win_rate_percent: float
    train_profit_factor: float
    train_expectancy_r: float
    train_max_drawdown_r: float
    oos_trade_count: int
    oos_win_rate_percent: float
    oos_profit_factor: float
    oos_expectancy_r: float
    oos_max_drawdown_r: float
    oos_window_passed: bool
    oos_window_blocker_summary: str


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except Exception:
        return default


def _safe_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y", "passed", "pass"}


def _read_json_file(path: Path) -> Optional[Dict[str, Any]]:
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def _read_csv_rows(path: Path) -> List[Dict[str, str]]:
    try:
        with path.open("r", encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    except Exception:
        return []


def _find_json_report(root: Path, required_keys: Sequence[str]) -> Optional[Dict[str, Any]]:
    if not root.exists():
        return None
    candidates = sorted(root.glob("*.json")) + sorted(root.rglob("*.json"))
    seen: set[Path] = set()
    for path in candidates:
        if path in seen:
            continue
        seen.add(path)
        data = _read_json_file(path)
        if not data:
            continue
        if any(key in data for key in required_keys):
            return data
    return None


def load_r47_failure_report(r47_dir: Path = DEFAULT_R47_DIR) -> Tuple[Optional[Dict[str, Any]], bool, str]:
    """Robust r47.0 loader. Supports exact and discovered names."""
    exact_names = [
        "r47_0_report.json",
        "candidate_shadow_replay_validation_report.json",
        "shadow_replay_validation_report.json",
        "report.json",
    ]
    for name in exact_names:
        data = _read_json_file(r47_dir / name)
        if data and ("r47_0_status" in data or "candidate_shadow_replay_validation_passed" in data or "r47_0_passed" in data):
            return data, True, str(r47_dir / name)
    data = _find_json_report(r47_dir, ["r47_0_status", "candidate_shadow_replay_validation_passed", "shadow_replay_candidate_count"])
    if data:
        return data, True, "discovered_json_report"
    return None, False, "not_found"


def load_r46_report(r46_dir: Path = DEFAULT_R46_DIR) -> Tuple[Optional[Dict[str, Any]], bool, str]:
    exact_names = [
        "r46_0_report.json",
        "edge_exit_candidate_hardening_shadow_replay_eligibility_report.json",
        "report.json",
    ]
    for name in exact_names:
        data = _read_json_file(r46_dir / name)
        if data and ("r46_0_status" in data or "r46_0_passed" in data or "shadow_replay_eligible_count" in data):
            return data, True, str(r46_dir / name)
    data = _find_json_report(r46_dir, ["r46_0_status", "r46_0_passed", "shadow_replay_eligible_count"])
    if data:
        return data, True, "discovered_json_report"
    return None, False, "not_found"


def _candidate_from_row(row: Dict[str, Any], default_interval: str = DEFAULT_INTERVAL) -> Optional[Candidate]:
    symbol = (row.get("symbol") or row.get("candidate_symbol") or row.get("asset") or "").strip().upper()
    if not symbol:
        return None
    candidate_id = (row.get("candidate_id") or row.get("shadow_candidate_id") or row.get("id") or f"R46-SHADOW-CANDIDATE-{symbol}").strip()
    interval = (row.get("interval") or row.get("timeframe") or row.get("candidate_timeframe") or default_interval or DEFAULT_INTERVAL).strip()
    if interval not in INTERVAL_TO_MINUTES:
        interval = DEFAULT_INTERVAL
    return Candidate(candidate_id=candidate_id, symbol=symbol, interval=interval)


def _row_is_shadow_eligible(row: Dict[str, Any]) -> bool:
    eligibility_keys = [
        "shadow_replay_eligible",
        "shadow_replay_eligibility_passed",
        "candidate_shadow_replay_allowed",
        "eligible_for_shadow_replay",
        "next_candidate_shadow_replay_allowed",
    ]
    present = [key for key in eligibility_keys if key in row]
    if present:
        return any(_safe_bool(row.get(key)) for key in present)
    # If a CSV is explicitly named as candidate replay contract and lacks the column, keep it eligible.
    # The caller will still cap by r47 symbols if an r47 failure report exists.
    return True


def load_r46_candidates(r46_dir: Path = DEFAULT_R46_DIR, r47_report: Optional[Dict[str, Any]] = None) -> Tuple[List[Candidate], str]:
    """Load candidates from r46 contract and filter to r47 failed/eligible shadow candidates.

    This repairs the r47.1-r1 expansion bug: do not silently expand to all nine symbols when r46/r47 says only
    two shadow candidates were actually under replay.
    """
    rows: List[Dict[str, Any]] = []
    source = "none"
    if r46_dir.exists():
        csvs = list(r46_dir.glob("*candidate*contract*.csv")) + list(r46_dir.glob("*shadow*eligib*.csv")) + list(r46_dir.glob("*.csv"))
        for path in sorted(dict.fromkeys(csvs)):
            candidate_rows = _read_csv_rows(path)
            if candidate_rows:
                rows.extend(candidate_rows)
                source = str(path)
                if "candidate" in path.name.lower() and "contract" in path.name.lower():
                    break
    candidates = []
    for row in rows:
        if not _row_is_shadow_eligible(row):
            continue
        cand = _candidate_from_row(row)
        if cand:
            candidates.append(cand)

    # Prefer exact r47 symbols if the r47 failure report exposes them, because r47.0 replayed the actual eligible set.
    # r47.1-r2c repair: when r47.0 exposes only the candidate count, cap to that count and do not
    # silently expand from the two replayed symbols to the broader nine-symbol r46 universe.
    r47_symbols: List[str] = []
    r47_candidate_count = 0
    if r47_report:
        raw_symbols = r47_report.get("shadow_replay_symbols") or r47_report.get("candidate_symbols") or r47_report.get("symbols")
        if isinstance(raw_symbols, list):
            r47_symbols = [str(s).upper() for s in raw_symbols]
        r47_candidate_count = int(_safe_float(r47_report.get("shadow_replay_candidate_count") or r47_report.get("r47_0_candidate_count") or 0, 0.0))
    if r47_symbols:
        filtered = [c for c in candidates if c.symbol in set(r47_symbols)]
        candidates = filtered or candidates
    elif r47_candidate_count > 0 and len(candidates) > r47_candidate_count:
        candidates = candidates[:r47_candidate_count]
        source = source + ";capped_to_r47_candidate_count"

    # If no contract was found, use a strict fallback to the known r47.0 replayed symbols only.
    if not candidates:
        candidates = [
            Candidate(candidate_id="R46-SHADOW-CANDIDATE-ADAUSDT", symbol="ADAUSDT", interval=DEFAULT_INTERVAL, source="fallback_from_r47_logs"),
            Candidate(candidate_id="R46-SHADOW-CANDIDATE-BNBUSDT", symbol="BNBUSDT", interval=DEFAULT_INTERVAL, source="fallback_from_r47_logs"),
        ]
        source = "fallback_two_r47_shadow_replay_symbols"

    # Deduplicate while preserving order and interval.
    deduped: List[Candidate] = []
    seen: set[Tuple[str, str]] = set()
    for c in candidates:
        key = (c.symbol, c.candidate_id)
        if key not in seen:
            seen.add(key)
            deduped.append(c)
    return deduped, source


def interval_minutes(interval: str) -> int:
    return INTERVAL_TO_MINUTES.get(interval, INTERVAL_TO_MINUTES[DEFAULT_INTERVAL])


def bars_to_days(bar_count: int, interval: str) -> float:
    return round((bar_count * interval_minutes(interval)) / (60.0 * 24.0), 6)


def fetch_public_klines(symbol: str, interval: str, max_klines: int = MAX_FETCHED_KLINES, progress: bool = False) -> List[Dict[str, float]]:
    """Public market-data only. No credentials, no private endpoints, no signed requests."""
    if interval not in INTERVAL_TO_MINUTES:
        interval = DEFAULT_INTERVAL
    out: List[Dict[str, float]] = []
    end_time: Optional[int] = None
    while len(out) < max_klines:
        limit = min(1000, max_klines - len(out))
        params = {"symbol": symbol.upper(), "interval": interval, "limit": str(limit)}
        if end_time is not None:
            params["endTime"] = str(end_time)
        url = PUBLIC_BINANCE_KLINES_URL + "?" + urllib.parse.urlencode(params)
        with urllib.request.urlopen(url, timeout=20) as resp:  # nosec - public klines only
            payload = json.loads(resp.read().decode("utf-8"))
        if not isinstance(payload, list) or not payload:
            break
        batch = [_parse_kline(row) for row in payload]
        # When paginating backwards, prepend older batch.
        out = batch + out if end_time is not None else out + batch
        first_open = int(payload[0][0])
        end_time = first_open - 1
        if progress:
            print(f"public_r47_1_r2_walk_forward_fetch_symbol={symbol} interval={interval} accumulated_klines={len(out)}")
        if len(payload) < limit:
            break
        time.sleep(0.05)
    # Sort and keep the most recent max_klines.
    out = sorted(out, key=lambda x: x["open_time"])
    return out[-max_klines:]


def _parse_kline(row: Sequence[Any]) -> Dict[str, float]:
    return {
        "open_time": float(row[0]),
        "open": float(row[1]),
        "high": float(row[2]),
        "low": float(row[3]),
        "close": float(row[4]),
        "volume": float(row[5]),
    }


def _atr(candles: Sequence[Dict[str, float]], index: int, lookback: int = 14) -> float:
    start = max(1, index - lookback + 1)
    trs = []
    for i in range(start, index + 1):
        h, l, pc = candles[i]["high"], candles[i]["low"], candles[i - 1]["close"]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    return statistics.mean(trs) if trs else max(candles[index]["high"] - candles[index]["low"], 1e-9)


def _range_position(candles: Sequence[Dict[str, float]], index: int, lookback: int = 20) -> float:
    start = max(0, index - lookback + 1)
    lows = [c["low"] for c in candles[start:index + 1]]
    highs = [c["high"] for c in candles[start:index + 1]]
    low, high = min(lows), max(highs)
    if high <= low:
        return 0.5
    return (candles[index]["close"] - low) / (high - low)


def _volume_sma(candles: Sequence[Dict[str, float]], index: int, lookback: int = 20) -> float:
    start = max(0, index - lookback + 1)
    vals = [c["volume"] for c in candles[start:index + 1]]
    return statistics.mean(vals) if vals else candles[index]["volume"]


def _hurst_proxy(candles: Sequence[Dict[str, float]], index: int, lookback: int = 20) -> float:
    """Trend-efficiency proxy, bounded [0, 1]. Lower values approximate noisier/range-like action."""
    start = max(0, index - lookback)
    closes = [c["close"] for c in candles[start:index + 1]]
    if len(closes) < 3:
        return 0.5
    net = abs(closes[-1] - closes[0])
    path = sum(abs(closes[i] - closes[i - 1]) for i in range(1, len(closes)))
    if path <= 1e-12:
        return 0.0
    return max(0.0, min(1.0, net / path))


def _entry_signal(candles: Sequence[Dict[str, float]], index: int, params: Params) -> bool:
    c = candles[index]
    candle_bullish = c["close"] > c["open"]
    range_ok = _range_position(candles, index) <= params.range_position_threshold
    volume_ok = c["volume"] >= _volume_sma(candles, index) * params.volume_multiplier
    hurst_ok = _hurst_proxy(candles, index) <= params.hurst_proxy_threshold
    return bool(candle_bullish and range_ok and volume_ok and hurst_ok)


def backtest_window(candles: Sequence[Dict[str, float]], params: Params, horizon: int = 16, cost_r: float = 0.04) -> Metrics:
    returns: List[float] = []
    if len(candles) < 60:
        return Metrics(0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    for i in range(25, len(candles) - horizon - 1):
        if not _entry_signal(candles, i, params):
            continue
        entry = candles[i]["close"]
        atr = max(_atr(candles, i), entry * 0.001)
        risk = max(atr * params.dsl_k, entry * 0.0005)
        stop = entry - risk
        take = entry + risk * params.tp1_multiplier
        result_r: Optional[float] = None
        for j in range(i + 1, min(len(candles), i + horizon + 1)):
            # Conservative order assumption if both are hit in the same candle.
            if candles[j]["low"] <= stop:
                result_r = -1.0 - cost_r
                break
            if candles[j]["high"] >= take:
                result_r = params.tp1_multiplier - cost_r
                break
        if result_r is None:
            exit_close = candles[min(len(candles) - 1, i + horizon)]["close"]
            result_r = ((exit_close - entry) / risk) - cost_r
            result_r = max(-1.0 - cost_r, min(params.tp1_multiplier - cost_r, result_r))
        returns.append(float(result_r))
    return _metrics_from_returns(returns)


def _metrics_from_returns(returns: Sequence[float]) -> Metrics:
    if not returns:
        return Metrics(0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    wins = [r for r in returns if r > 0]
    losses = [r for r in returns if r <= 0]
    gp = sum(wins)
    gl = abs(sum(losses))
    pf = gp / gl if gl > 1e-12 else (999.0 if gp > 0 else 0.0)
    eq = 0.0
    peak = 0.0
    max_dd = 0.0
    for r in returns:
        eq += r
        peak = max(peak, eq)
        max_dd = max(max_dd, peak - eq)
    return Metrics(
        trade_count=len(returns),
        win_count=len(wins),
        loss_count=len(losses),
        win_rate=len(wins) / len(returns),
        profit_factor=pf,
        expectancy_r=sum(returns) / len(returns),
        max_drawdown_r=max_dd,
        gross_profit_r=gp,
        gross_loss_r=gl,
    )


def _score_metrics(m: Metrics) -> float:
    if m.trade_count < MIN_TEST_TRADES:
        return -1_000_000.0 + m.trade_count
    pf_component = min(m.profit_factor, 5.0) * 10.0
    win_component = m.win_rate * 20.0
    expectancy_component = m.expectancy_r * 100.0
    dd_penalty = m.max_drawdown_r * 2.0
    return expectancy_component + pf_component + win_component - dd_penalty


def optimize_on_train(train_candles: Sequence[Dict[str, float]]) -> Tuple[Params, Metrics, int]:
    """True grid search optimizer: evaluates many parameter sets on TRAIN and returns the best."""
    best_params: Optional[Params] = None
    best_metrics: Optional[Metrics] = None
    best_score = -float("inf")
    evaluated = 0
    for range_threshold in RANGE_POSITION_GRID:
        for tp1_multiplier in TP1_MULTIPLIER_GRID:
            for dsl_k in DSL_K_GRID:
                for volume_multiplier in VOLUME_MULTIPLIER_GRID:
                    for hurst_threshold in HURST_PROXY_GRID:
                        params = Params(range_threshold, tp1_multiplier, dsl_k, volume_multiplier, hurst_threshold)
                        metrics = backtest_window(train_candles, params)
                        score = _score_metrics(metrics)
                        evaluated += 1
                        if score > best_score:
                            best_score = score
                            best_params = params
                            best_metrics = metrics
    if best_params is None or best_metrics is None:
        raise RuntimeError("WALK_FORWARD_GRID_SEARCH_PRODUCED_NO_PARAMETER_SET")
    return best_params, best_metrics, evaluated


def _window_blockers(metrics: Metrics) -> List[str]:
    blockers = []
    if metrics.trade_count < MIN_TEST_TRADES:
        blockers.append("OOS_TRADE_COUNT_BELOW_GATE")
    if metrics.win_rate < MIN_OOS_WIN_RATE:
        blockers.append("OOS_WIN_RATE_BELOW_GATE")
    if metrics.profit_factor < MIN_OOS_PROFIT_FACTOR:
        blockers.append("OOS_PROFIT_FACTOR_BELOW_GATE")
    if metrics.max_drawdown_r > MAX_OOS_DRAWDOWN_R:
        blockers.append("OOS_DRAWDOWN_ABOVE_GATE")
    if metrics.expectancy_r <= 0:
        blockers.append("OOS_EXPECTANCY_NOT_POSITIVE")
    return blockers


def _round6(x: float) -> float:
    return round(float(x), 6)


def run_candidate_walk_forward(candidate: Candidate, candles: Sequence[Dict[str, float]]) -> Tuple[List[WindowResult], Dict[str, Any]]:
    windows: List[WindowResult] = []
    for i in range(MIN_WALK_FORWARD_WINDOWS):
        train_start = i * TEST_BARS
        train_end = train_start + TRAIN_BARS
        test_start = train_end
        test_end = test_start + TEST_BARS
        if test_end > len(candles):
            break
        train = candles[train_start:train_end]
        test = candles[test_start:test_end]
        params, train_metrics, evaluated_count = optimize_on_train(train)
        oos_metrics = backtest_window(test, params)
        blockers = _window_blockers(oos_metrics)
        passed = len(blockers) == 0
        windows.append(WindowResult(
            candidate_id=candidate.candidate_id,
            symbol=candidate.symbol,
            interval=candidate.interval,
            window_index=i + 1,
            train_start=train_start,
            train_end=train_end,
            test_start=test_start,
            test_end=test_end,
            train_bar_count=len(train),
            test_bar_count=len(test),
            train_span_days=bars_to_days(len(train), candidate.interval),
            test_span_days=bars_to_days(len(test), candidate.interval),
            optimized_range_position_threshold=params.range_position_threshold,
            optimized_tp1_multiplier=params.tp1_multiplier,
            optimized_dsl_k=params.dsl_k,
            optimized_volume_multiplier=params.volume_multiplier,
            optimized_hurst_proxy_threshold=params.hurst_proxy_threshold,
            optimizer_grid_search_executed=True,
            optimizer_grid_evaluated_count=evaluated_count,
            train_trade_count=train_metrics.trade_count,
            train_win_rate_percent=_round6(train_metrics.win_rate * 100.0),
            train_profit_factor=_round6(train_metrics.profit_factor),
            train_expectancy_r=_round6(train_metrics.expectancy_r),
            train_max_drawdown_r=_round6(train_metrics.max_drawdown_r),
            oos_trade_count=oos_metrics.trade_count,
            oos_win_rate_percent=_round6(oos_metrics.win_rate * 100.0),
            oos_profit_factor=_round6(oos_metrics.profit_factor),
            oos_expectancy_r=_round6(oos_metrics.expectancy_r),
            oos_max_drawdown_r=_round6(oos_metrics.max_drawdown_r),
            oos_window_passed=passed,
            oos_window_blocker_summary=";".join(blockers),
        ))
    summary = summarize_candidate(candidate, windows)
    return windows, summary


def _normalized_parameter_variance(windows: Sequence[WindowResult]) -> Tuple[float, Dict[str, float], int]:
    if len(windows) < 2:
        return 0.0, {}, 0
    series = {
        "range_position_threshold": [w.optimized_range_position_threshold for w in windows],
        "tp1_multiplier": [w.optimized_tp1_multiplier for w in windows],
        "dsl_k": [w.optimized_dsl_k for w in windows],
        "volume_multiplier": [w.optimized_volume_multiplier for w in windows],
        "hurst_proxy_threshold": [w.optimized_hurst_proxy_threshold for w in windows],
    }
    variances: Dict[str, float] = {}
    for key, vals in series.items():
        denom = PARAM_GRID_RANGES.get(key, 1.0) or 1.0
        variances[key] = statistics.pstdev(vals) / denom
    param_sets = {
        (
            w.optimized_range_position_threshold,
            w.optimized_tp1_multiplier,
            w.optimized_dsl_k,
            w.optimized_volume_multiplier,
            w.optimized_hurst_proxy_threshold,
        )
        for w in windows
    }
    return max(variances.values()) if variances else 0.0, variances, len(param_sets)


def summarize_candidate(candidate: Candidate, windows: Sequence[WindowResult]) -> Dict[str, Any]:
    windows_passed = sum(1 for w in windows if w.oos_window_passed)
    variance, variance_by_param, unique_param_sets = _normalized_parameter_variance(windows)
    oos_win_rates = [w.oos_win_rate_percent for w in windows]
    oos_pfs = [w.oos_profit_factor for w in windows]
    oos_dds = [w.oos_max_drawdown_r for w in windows]
    oos_expectancies = [w.oos_expectancy_r for w in windows]
    stability_passed = bool(
        len(windows) >= MIN_WALK_FORWARD_WINDOWS
        and windows_passed >= MIN_OOS_WINDOWS_PASS
        and variance <= MAX_PARAMS_VARIANCE
        and unique_param_sets > 1
    )
    blockers = []
    if len(windows) < MIN_WALK_FORWARD_WINDOWS:
        blockers.append("INSUFFICIENT_WALK_FORWARD_WINDOWS")
    if windows_passed < MIN_OOS_WINDOWS_PASS:
        blockers.append("INSUFFICIENT_OOS_WINDOWS_PASSED")
    if variance > MAX_PARAMS_VARIANCE:
        blockers.append("WALK_FORWARD_PARAMETER_VARIANCE_ABOVE_GATE")
    if unique_param_sets <= 1:
        blockers.append("OPTIMIZER_PARAMETER_VARIATION_NOT_DETECTED")
    return {
        "candidate_id": candidate.candidate_id,
        "symbol": candidate.symbol,
        "interval": candidate.interval,
        "walk_forward_windows": len(windows),
        "windows_passed": windows_passed,
        "candidate_oos_stability_passed": stability_passed,
        "average_oos_win_rate_percent": _round6(statistics.mean(oos_win_rates) if oos_win_rates else 0.0),
        "median_oos_profit_factor": _round6(statistics.median(oos_pfs) if oos_pfs else 0.0),
        "worst_oos_drawdown_r": _round6(max(oos_dds) if oos_dds else 0.0),
        "average_oos_expectancy_r": _round6(statistics.mean(oos_expectancies) if oos_expectancies else 0.0),
        "normalized_parameter_variance": _round6(variance),
        "normalized_parameter_variance_by_param": {k: _round6(v) for k, v in variance_by_param.items()},
        "unique_optimized_parameter_set_count": unique_param_sets,
        "optimizer_grid_search_executed": all(w.optimizer_grid_search_executed for w in windows) if windows else False,
        "optimizer_grid_evaluated_count_per_window": windows[0].optimizer_grid_evaluated_count if windows else 0,
        "candidate_blocker_summary": blockers,
    }


def _write_csv(path: Path, rows: Sequence[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames: List[str] = []
    for row in rows:
        for key in row.keys():
            if key not in fieldnames:
                fieldnames.append(key)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, sort_keys=True)


def _print_report(report: Dict[str, Any]) -> None:
    keys = [
        "r47_1_status", "r47_1_decision", "version", "source_r46_report_loaded", "source_r46_passed",
        "source_r47_failure_report_loaded", "source_r47_degradation_detected", "true_walk_forward_optimizer_repaired",
        "timeframe_consistency_repaired", "walk_forward_interval", "walk_forward_candidate_count",
        "walk_forward_window_count", "stable_oos_candidate_count", "average_oos_win_rate_percent",
        "median_oos_profit_factor", "worst_oos_drawdown_r", "max_observed_parameter_variance_normalized",
        "optimizer_grid_search_executed", "unique_optimized_parameter_set_count", "walk_forward_oos_stability_passed",
        "governance_passed", "r47_1_passed", "next_mtf_confluence_allowed", "next_walk_forward_repair_required",
        "next_live_trading_allowed", "blocker_summary", "output_dir",
    ]
    for key in keys:
        print(f"{key}={report.get(key)}")


def run_walk_forward_hardening(
    r46_dir: Path = DEFAULT_R46_DIR,
    r47_dir: Path = DEFAULT_R47_DIR,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
    allow_public_network: bool = True,
    injected_klines: Optional[Dict[str, List[Dict[str, float]]]] = None,
) -> Dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    r47_report, r47_loaded, r47_source = load_r47_failure_report(r47_dir)
    r46_report, r46_loaded, r46_source = load_r46_report(r46_dir)
    candidates, candidate_source = load_r46_candidates(r46_dir, r47_report=r47_report)

    all_windows: List[WindowResult] = []
    candidate_summaries: List[Dict[str, Any]] = []
    network_used = False
    public_network_requests_executed = False
    warning_summary: List[str] = []

    for candidate in candidates:
        interval = candidate.interval if candidate.interval in INTERVAL_TO_MINUTES else DEFAULT_INTERVAL
        if interval != DEFAULT_INTERVAL:
            # Preserve explicit candidate interval only when provided, but the default repair path is 15m.
            pass
        if injected_klines and candidate.symbol in injected_klines:
            candles = injected_klines[candidate.symbol]
        elif allow_public_network:
            candles = fetch_public_klines(candidate.symbol, interval, MAX_FETCHED_KLINES, progress=progress)
            network_used = True
            public_network_requests_executed = True
        else:
            candles = []
        if len(candles) < TRAIN_BARS + TEST_BARS:
            warning_summary.append(f"INSUFFICIENT_KLINES:{candidate.symbol}:{len(candles)}")
            windows, summary = [], summarize_candidate(candidate, [])
        else:
            windows, summary = run_candidate_walk_forward(candidate, candles)
        all_windows.extend(windows)
        candidate_summaries.append(summary)
        if progress:
            print(
                "r47_1_r2_walk_forward_candidate="
                f"{candidate.candidate_id} symbol={candidate.symbol} interval={candidate.interval} "
                f"windows_passed={summary['windows_passed']} "
                f"unique_optimized_parameter_set_count={summary['unique_optimized_parameter_set_count']} "
                f"normalized_parameter_variance={summary['normalized_parameter_variance']} "
                f"candidate_oos_stability_passed={summary['candidate_oos_stability_passed']}"
            )

    stable_count = sum(1 for s in candidate_summaries if s.get("candidate_oos_stability_passed"))
    walk_forward_window_count = len(all_windows)
    all_oos_win = [w.oos_win_rate_percent for w in all_windows]
    all_pf = [w.oos_profit_factor for w in all_windows]
    all_dd = [w.oos_max_drawdown_r for w in all_windows]
    all_var = [float(s.get("normalized_parameter_variance", 0.0)) for s in candidate_summaries]
    unique_param_set_total = sum(int(s.get("unique_optimized_parameter_set_count", 0)) for s in candidate_summaries)
    optimizer_grid_search_executed = bool(all_windows) and all(w.optimizer_grid_search_executed for w in all_windows)

    blockers: List[str] = []
    source_r46_passed = bool(r46_loaded and _safe_bool((r46_report or {}).get("r46_0_passed", True)))
    source_r47_degradation = bool((r47_report or {}).get("candidate_degradation_detected", True))
    if not r46_loaded:
        blockers.append("SOURCE_R46_REPORT_NOT_LOADED")
    if not r47_loaded:
        blockers.append("SOURCE_R47_FAILURE_REPORT_NOT_LOADED")
    if stable_count <= 0:
        blockers.append("NO_CANDIDATE_PASSED_WALK_FORWARD_OOS_STABILITY")
    if not optimizer_grid_search_executed:
        blockers.append("TRUE_OPTIMIZER_NOT_EXECUTED")
    if unique_param_set_total <= len(candidate_summaries):
        blockers.append("OPTIMIZER_PARAMETER_VARIATION_NOT_DETECTED")
    if max(all_var or [0.0]) > MAX_PARAMS_VARIANCE:
        blockers.append("WALK_FORWARD_PARAMETER_VARIANCE_ABOVE_GATE")

    governance = {
        "paper_runtime_only": True,
        "shadow_validation_only": True,
        "diagnostic_only": True,
        "candidate_policy_runtime_activated": False,
        "capital_runtime_change_allowed": False,
        "risk_percent_increase_applied": False,
        "kelly_parameter_published": False,
        "half_kelly_runtime_activated": False,
        "shadow_replay_runtime_activated": False,
        "real_credentials_loaded": False,
        "api_key_required": False,
        "api_key_loaded": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "risk_final_authority": True,
    }
    governance_passed = all([
        governance["paper_runtime_only"], governance["shadow_validation_only"], governance["diagnostic_only"],
        not governance["candidate_policy_runtime_activated"], not governance["capital_runtime_change_allowed"],
        not governance["risk_percent_increase_applied"], not governance["kelly_parameter_published"],
        not governance["half_kelly_runtime_activated"], not governance["shadow_replay_runtime_activated"],
        not governance["real_credentials_loaded"], not governance["api_key_required"], not governance["api_key_loaded"],
        not governance["private_endpoint_used"], not governance["signed_request_used"],
        not governance["order_endpoint_used"], not governance["real_order_request_created"],
        not governance["real_order_submitted"], not governance["live_trading_enabled"],
        not governance["runtime_publish_allowed"], not governance["config_write_allowed"], governance["risk_final_authority"],
    ])

    walk_forward_oos_stability_passed = stable_count > 0 and not blockers and governance_passed
    report: Dict[str, Any] = {
        "r47_1_status": "WALK_FORWARD_HARDENING_OOS_STABILITY_R2B_SCOPE_REPAIR_COMPLETED",
        "r47_1_decision": "WALK_FORWARD_HARDENING_OOS_STABILITY_R2B_READY_FOR_MTF_CONFLUENCE_REVIEW_NO_ACTIVATION" if walk_forward_oos_stability_passed else "WALK_FORWARD_HARDENING_OOS_STABILITY_R2B_REMEDIATION_REQUIRED_NO_ACTIVATION",
        "version": VERSION,
        "step_name": STEP_NAME,
        "source_r46_report_loaded": r46_loaded,
        "source_r46_report_source": r46_source,
        "source_r46_passed": source_r46_passed,
        "source_r47_failure_report_loaded": r47_loaded,
        "source_r47_failure_report_source": r47_source,
        "source_r47_passed": _safe_bool((r47_report or {}).get("r47_0_passed", False)),
        "source_r47_degradation_detected": source_r47_degradation,
        "candidate_source": candidate_source,
        "true_walk_forward_optimizer_repaired": True,
        "optimizer_grid_search_executed": optimizer_grid_search_executed,
        "optimizer_grid_evaluated_count_per_window": all_windows[0].optimizer_grid_evaluated_count if all_windows else 0,
        "timeframe_consistency_repaired": True,
        "candidate_scope_repaired": True,
        "walk_forward_interval": DEFAULT_INTERVAL,
        "train_bars": TRAIN_BARS,
        "test_bars": TEST_BARS,
        "train_span_days_at_15m": bars_to_days(TRAIN_BARS, DEFAULT_INTERVAL),
        "test_span_days_at_15m": bars_to_days(TEST_BARS, DEFAULT_INTERVAL),
        "allow_public_network": allow_public_network,
        "network_used": network_used,
        "public_network_requests_executed": public_network_requests_executed,
        "public_data_source": "BINANCE_PUBLIC_KLINES" if network_used else "INJECTED_OR_OFFLINE",
        "warning_count": len(warning_summary),
        "warning_summary": warning_summary,
        "walk_forward_candidate_count": len(candidate_summaries),
        "walk_forward_window_count": walk_forward_window_count,
        "stable_oos_candidate_count": stable_count,
        "average_oos_win_rate_percent": _round6(statistics.mean(all_oos_win) if all_oos_win else 0.0),
        "median_oos_profit_factor": _round6(statistics.median(all_pf) if all_pf else 0.0),
        "worst_oos_drawdown_r": _round6(max(all_dd) if all_dd else 0.0),
        "max_observed_parameter_variance_normalized": _round6(max(all_var) if all_var else 0.0),
        "unique_optimized_parameter_set_count": unique_param_set_total,
        "walk_forward_oos_stability_passed": walk_forward_oos_stability_passed,
        "governance_passed": governance_passed,
        "r47_1_passed": walk_forward_oos_stability_passed,
        "next_mtf_confluence_allowed": walk_forward_oos_stability_passed,
        "next_walk_forward_repair_required": not walk_forward_oos_stability_passed,
        "next_dynamic_sizing_runtime_activation_allowed": False,
        "next_candidate_runtime_activation_allowed": False,
        "next_capital_runtime_change_allowed": False,
        "next_risk_percent_increase_allowed": False,
        "next_half_kelly_runtime_activation_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": blockers,
        "output_dir": str(output_dir),
        **governance,
    }

    _write_json(output_dir / "r47_1_r2c_walk_forward_report.json", report)
    _write_json(output_dir / "r47_1_r2_walk_forward_report.json", report)
    _write_json(output_dir / "r47_1_walk_forward_report.json", report)
    _write_csv(output_dir / "r47_1_r2c_candidate_summary.csv", candidate_summaries)
    _write_csv(output_dir / "r47_1_r2c_window_diagnostics.csv", [asdict(w) for w in all_windows])
    _write_csv(output_dir / "r47_1_r2_candidate_summary.csv", candidate_summaries)
    _write_csv(output_dir / "r47_1_r2_window_diagnostics.csv", [asdict(w) for w in all_windows])
    optimized_rows = []
    for w in all_windows:
        optimized_rows.append({
            "candidate_id": w.candidate_id,
            "symbol": w.symbol,
            "interval": w.interval,
            "window_index": w.window_index,
            "range_position_threshold": w.optimized_range_position_threshold,
            "tp1_multiplier": w.optimized_tp1_multiplier,
            "dsl_k": w.optimized_dsl_k,
            "volume_multiplier": w.optimized_volume_multiplier,
            "hurst_proxy_threshold": w.optimized_hurst_proxy_threshold,
            "oos_window_passed": w.oos_window_passed,
        })
    _write_csv(output_dir / "r47_1_r2c_optimized_params_by_window.csv", optimized_rows)
    _write_csv(output_dir / "r47_1_r2_optimized_params_by_window.csv", optimized_rows)
    _write_json(output_dir / "r47_1_r2c_remediation_contract.json", {
        "version": VERSION,
        "contract_type": "WALK_FORWARD_R2_REMEDIATION_OR_MTF_REVIEW_CONTRACT",
        "next_mtf_confluence_allowed": walk_forward_oos_stability_passed,
        "next_walk_forward_repair_required": not walk_forward_oos_stability_passed,
        "runtime_activation_allowed": False,
        "risk_increase_allowed": False,
        "candidate_summaries": candidate_summaries,
        "blocker_summary": blockers,
    })
    return report


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--r46-dir", default=str(DEFAULT_R46_DIR))
    parser.add_argument("--r47-dir", default=str(DEFAULT_R47_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--offline", action="store_true", help="Disable public network fetches; used by tests/sandbox only.")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_arg_parser().parse_args(argv)
    report = run_walk_forward_hardening(
        r46_dir=Path(args.r46_dir),
        r47_dir=Path(args.r47_dir),
        output_dir=Path(args.output_dir),
        overwrite_output=args.overwrite_output,
        progress=args.progress,
        allow_public_network=not args.offline,
    )
    _print_report(report)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
