"""Adaptive Market Intelligence Mega-Step.

This module is a research-only foundation that builds the eight layers requested for
an adaptive trading intelligence system without activating strategy runtime, paper
trading, live trading, network access, or order paths.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

CONFIG_PATH = Path("config/adaptive_market_intelligence_mega_step.json")
OUTPUT_ROOT = Path("memory/adaptive_market_intelligence_mega_step")
RUN_ID = "LOCAL-CLEANFULL-4540-ADAPTIVE-MARKET-INTELLIGENCE-MEGA-STEP"
SAME_BAR_RESOLUTION_FIELD = "same_bar_resolution"
CONSERVATIVE_SAME_BAR_POLICY = "CONSERVATIVE_STOP_FIRST"

REQUIRED_COLUMNS = {
    "symbol",
    "timeframe",
    "open_time",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "quote_asset_volume",
    "number_of_trades",
    "taker_buy_quote_asset_volume",
}


@dataclass(frozen=True)
class Candle:
    symbol: str
    timeframe: str
    open_time: int
    open: float
    high: float
    low: float
    close: float
    volume: float
    quote_asset_volume: float
    number_of_trades: float
    taker_buy_quote_asset_volume: float


@dataclass(frozen=True)
class DatasetFile:
    symbol: str
    timeframe: str
    csv_path: Path
    metadata_path: Path
    row_count: int
    source_mode: str
    validation_status: str
    validation_detail: str


def _load_config() -> dict[str, Any]:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def _ensure_output(overwrite: bool) -> Path:
    out = OUTPUT_ROOT / RUN_ID
    if overwrite and out.exists():
        for path in sorted(out.rglob("*"), reverse=True):
            if path.is_file():
                path.unlink()
            elif path.is_dir():
                path.rmdir()
    out.mkdir(parents=True, exist_ok=True)
    return out


def _safe_float(value: str | None, default: float = 0.0) -> float:
    if value is None or value == "":
        return default
    try:
        return float(value)
    except ValueError:
        return default


def _safe_int(value: str | None, default: int = 0) -> int:
    if value is None or value == "":
        return default
    try:
        return int(float(value))
    except ValueError:
        return default


def _line_count(path: Path) -> int:
    if not path.exists():
        return 0
    count = 0
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            count += chunk.count(b"\n")
    return max(0, count - 1)


def _parse_symbol_timeframe(path: Path) -> tuple[str, str]:
    name = path.name
    parts = name.replace(".csv", "").split("_")
    symbol = ""
    timeframe = ""
    for part in parts:
        if part.endswith("USDT"):
            symbol = part
        if part in {"5m", "15m", "1h"}:
            timeframe = part
    return symbol, timeframe


def resolve_canonical_dataset(config: dict[str, Any]) -> tuple[list[DatasetFile], dict[str, Any]]:
    dataset_config = config["canonical_dataset"]
    root = Path(dataset_config["expected_root"])
    expected_symbols = set(dataset_config["expected_symbols"])
    expected_timeframes = set(dataset_config["expected_timeframes"])
    forbidden_tokens = [token.lower() for token in dataset_config["forbidden_path_tokens"]]
    required_source_mode = dataset_config["required_source_mode"]
    minimum_rows = dataset_config["minimum_rows"]

    files: list[DatasetFile] = []
    blockers: list[str] = []
    if not root.exists():
        blockers.append("CANONICAL_DATASET_ROOT_MISSING")
        return files, {
            "canonical_dataset_root": str(root),
            "canonical_dataset_found": False,
            "dataset_file_count": 0,
            "canonical_dataset_passed": False,
            "dataset_blockers": blockers,
        }

    root_text = str(root).lower()
    if any(token in root_text for token in forbidden_tokens):
        blockers.append("CANONICAL_ROOT_CONTAINS_FORBIDDEN_TOKEN")

    csv_files = sorted(root.glob("*.csv"))
    file_map: dict[tuple[str, str], Path] = {}
    for csv_path in csv_files:
        symbol, timeframe = _parse_symbol_timeframe(csv_path)
        if symbol and timeframe:
            file_map[(symbol, timeframe)] = csv_path

    for symbol in sorted(expected_symbols):
        for timeframe in sorted(expected_timeframes):
            csv_path = file_map.get((symbol, timeframe))
            if csv_path is None:
                files.append(DatasetFile(symbol, timeframe, root / f"missing_{symbol}_{timeframe}.csv", root / "missing.json", 0, "", "FAIL", "MISSING_CSV"))
                blockers.append(f"MISSING_CSV::{symbol}::{timeframe}")
                continue
            meta_path = csv_path.with_name(csv_path.stem + "_metadata.json")
            row_count = _line_count(csv_path)
            source_mode = ""
            detail: list[str] = []
            if meta_path.exists():
                try:
                    metadata = json.loads(meta_path.read_text(encoding="utf-8"))
                    source_mode = str(metadata.get("source_mode", ""))
                    if source_mode != required_source_mode:
                        detail.append("SOURCE_MODE_MISMATCH")
                except json.JSONDecodeError:
                    detail.append("METADATA_JSON_INVALID")
            else:
                detail.append("METADATA_MISSING")
            min_rows = int(minimum_rows[timeframe])
            if row_count < min_rows:
                detail.append("ROW_COUNT_BELOW_MINIMUM")
            path_text = str(csv_path).lower()
            if any(token in path_text for token in forbidden_tokens):
                detail.append("FORBIDDEN_PATH_TOKEN")
            status = "PASS" if not detail else "FAIL"
            if detail:
                blockers.append(f"{symbol}::{timeframe}::" + ";".join(detail))
            files.append(DatasetFile(symbol, timeframe, csv_path, meta_path, row_count, source_mode, status, ";".join(detail) if detail else "OK"))

    expected_count = len(expected_symbols) * len(expected_timeframes)
    passed = len(blockers) == 0 and len(files) == expected_count
    summary = {
        "canonical_dataset_root": str(root),
        "canonical_dataset_found": True,
        "dataset_file_count": len(files),
        "expected_dataset_file_count": expected_count,
        "canonical_dataset_passed": passed,
        "dataset_blockers": blockers,
    }
    return files, summary


def load_candles(csv_path: Path, max_rows: int | None = None) -> list[Candle]:
    candles: list[Candle] = []
    if not csv_path.exists():
        return candles
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        columns = set(reader.fieldnames or [])
        if not REQUIRED_COLUMNS.issubset(columns):
            return candles
        for idx, row in enumerate(reader):
            if max_rows is not None and idx >= max_rows:
                break
            candles.append(
                Candle(
                    symbol=str(row.get("symbol", "")),
                    timeframe=str(row.get("timeframe", "")),
                    open_time=_safe_int(row.get("open_time")),
                    open=_safe_float(row.get("open")),
                    high=_safe_float(row.get("high")),
                    low=_safe_float(row.get("low")),
                    close=_safe_float(row.get("close")),
                    volume=_safe_float(row.get("volume")),
                    quote_asset_volume=_safe_float(row.get("quote_asset_volume")),
                    number_of_trades=_safe_float(row.get("number_of_trades")),
                    taker_buy_quote_asset_volume=_safe_float(row.get("taker_buy_quote_asset_volume")),
                )
            )
    candles.sort(key=lambda item: item.open_time)
    return candles


def _rolling_average(values: deque[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _prepare_features(candles: list[Candle]) -> list[dict[str, float]]:
    rows: list[dict[str, float]] = []
    true_ranges: deque[float] = deque(maxlen=14)
    volumes: deque[float] = deque(maxlen=24)
    highs_48: deque[float] = deque(maxlen=48)
    lows_48: deque[float] = deque(maxlen=48)
    closes: list[float] = []
    for index, candle in enumerate(candles):
        previous_close = candles[index - 1].close if index > 0 else candle.close
        tr = max(candle.high - candle.low, abs(candle.high - previous_close), abs(candle.low - previous_close))
        true_ranges.append(tr)
        atr = _rolling_average(true_ranges)
        atr_percent = atr / candle.close if candle.close else 0.0
        volume_avg = _rolling_average(volumes)
        volume_ratio = candle.quote_asset_volume / volume_avg if volume_avg > 0 else 1.0
        taker_buy_ratio = candle.taker_buy_quote_asset_volume / candle.quote_asset_volume if candle.quote_asset_volume > 0 else 0.5
        high_48 = max(highs_48) if highs_48 else candle.high
        low_48 = min(lows_48) if lows_48 else candle.low
        ret_6h = (candle.close / closes[-6] - 1.0) if len(closes) >= 6 and closes[-6] else 0.0
        ret_24h = (candle.close / closes[-24] - 1.0) if len(closes) >= 24 and closes[-24] else 0.0
        wick_upper = (candle.high - max(candle.open, candle.close)) / (candle.high - candle.low) if candle.high > candle.low else 0.0
        wick_lower = (min(candle.open, candle.close) - candle.low) / (candle.high - candle.low) if candle.high > candle.low else 0.0
        breakout_up = 1.0 if candle.close > high_48 and index >= 48 else 0.0
        breakdown_down = 1.0 if candle.close < low_48 and index >= 48 else 0.0
        rows.append(
            {
                "open_time": float(candle.open_time),
                "close": candle.close,
                "high": candle.high,
                "low": candle.low,
                "ret_6h": ret_6h,
                "ret_24h": ret_24h,
                "atr": atr,
                "atr_percent": atr_percent,
                "volume_ratio": volume_ratio,
                "taker_buy_ratio": taker_buy_ratio,
                "upper_wick_share": wick_upper,
                "lower_wick_share": wick_lower,
                "breakout_up": breakout_up,
                "breakdown_down": breakdown_down,
            }
        )
        volumes.append(candle.quote_asset_volume)
        highs_48.append(candle.high)
        lows_48.append(candle.low)
        closes.append(candle.close)
    return rows


def build_market_states(features_by_symbol: dict[str, list[dict[str, float]]], config: dict[str, Any]) -> list[dict[str, Any]]:
    params = config["market_state_engine"]
    stride = int(params["state_stride_bars"])
    btc = features_by_symbol.get("BTCUSDT", [])
    symbols = sorted(features_by_symbol)
    rows: list[dict[str, Any]] = []
    min_len = min((len(features_by_symbol[symbol]) for symbol in symbols), default=0)
    for index in range(48, min_len, stride):
        btc_row = btc[index] if index < len(btc) else {}
        btc_ret_24h = float(btc_row.get("ret_24h", 0.0))
        btc_atr_percent = float(btc_row.get("atr_percent", 0.0))
        alt_returns = []
        alt_breakout_count = 0
        alt_volume_ratios = []
        for symbol in symbols:
            if symbol == "BTCUSDT" or index >= len(features_by_symbol[symbol]):
                continue
            row = features_by_symbol[symbol][index]
            alt_returns.append(float(row.get("ret_24h", 0.0)))
            alt_volume_ratios.append(float(row.get("volume_ratio", 1.0)))
            if float(row.get("breakout_up", 0.0)) > 0.0:
                alt_breakout_count += 1
        breadth = sum(1 for value in alt_returns if value > 0.0) / len(alt_returns) if alt_returns else 0.0
        avg_alt_return = sum(alt_returns) / len(alt_returns) if alt_returns else 0.0
        avg_alt_rs_vs_btc = avg_alt_return - btc_ret_24h
        avg_volume_ratio = sum(alt_volume_ratios) / len(alt_volume_ratios) if alt_volume_ratios else 1.0
        breakout_share = alt_breakout_count / len(alt_returns) if alt_returns else 0.0
        state = "LOW_EDGE_NO_TRADE"
        if btc_ret_24h <= float(params["btc_risk_off_24h_return_threshold"]):
            state = "RISK_OFF_SELL_PRESSURE"
        elif btc_atr_percent >= float(params["chaos_atr_percent_threshold"]):
            state = "VOLATILITY_CHAOS"
        elif breakout_share > 0.18 and avg_volume_ratio >= float(params["breakout_volume_ratio_threshold"]):
            state = "BREAKOUT_EXPANSION"
        elif btc_ret_24h >= float(params["btc_trend_up_24h_return_threshold"]) and breadth >= float(params["rotation_breadth_threshold"]):
            state = "TRENDING_UP_ROTATION"
        elif abs(btc_ret_24h) <= float(params["range_abs_btc_24h_return_threshold"]) and float(params["range_breadth_min"]) <= breadth <= float(params["range_breadth_max"]):
            state = "RANGE_MEAN_REVERSION"
        rows.append(
            {
                "open_time": int(btc_row.get("open_time", 0)),
                "market_state": state,
                "btc_ret_24h": round(btc_ret_24h, 8),
                "btc_atr_percent": round(btc_atr_percent, 8),
                "market_breadth_positive_24h": round(breadth, 8),
                "avg_alt_rs_vs_btc_24h": round(avg_alt_rs_vs_btc, 8),
                "avg_alt_volume_ratio": round(avg_volume_ratio, 8),
                "alt_breakout_share": round(breakout_share, 8),
            }
        )
    return rows


def _nearest_state_index(market_states: list[dict[str, Any]]) -> dict[int, str]:
    return {int(row["open_time"]): str(row["market_state"]) for row in market_states}


def _state_for_time(open_time: int, state_times: list[int], state_by_time: dict[int, str]) -> str:
    if not state_times:
        return "LOW_EDGE_NO_TRADE"
    lo = 0
    hi = len(state_times) - 1
    best = state_times[0]
    while lo <= hi:
        mid = (lo + hi) // 2
        if state_times[mid] <= open_time:
            best = state_times[mid]
            lo = mid + 1
        else:
            hi = mid - 1
    return state_by_time.get(best, "LOW_EDGE_NO_TRADE")


def _evaluate_barrier(features: list[dict[str, float]], index: int, tp_mult: float, sl_mult: float, lookahead: int, cost_bps: float, min_net_bps: float) -> tuple[float, str]:
    entry = float(features[index]["close"])
    atr = float(features[index]["atr"])
    if entry <= 0.0 or atr <= 0.0:
        return 0.0, "INVALID_ATR"
    tp = entry + tp_mult * atr
    sl = entry - sl_mult * atr
    max_index = min(len(features) - 1, index + lookahead)
    for forward_index in range(index + 1, max_index + 1):
        row = features[forward_index]
        hit_tp = float(row["high"]) >= tp
        hit_sl = float(row["low"]) <= sl
        if hit_sl and hit_tp:
            gross = (sl / entry - 1.0) * 10000.0
            net = gross - cost_bps
            return net, "SL_HIT_CONSERVATIVE_SAME_BAR"
        if hit_sl:
            gross = (sl / entry - 1.0) * 10000.0
            net = gross - cost_bps
            return net, "SL_HIT"
        if hit_tp:
            gross = (tp / entry - 1.0) * 10000.0
            net = gross - cost_bps
            if net < min_net_bps:
                return net, "TP_HIT_HURDLE_FAIL"
            return net, "TP_HIT"
    exit_close = float(features[max_index]["close"])
    gross = (exit_close / entry - 1.0) * 10000.0
    net = gross - cost_bps
    return net, "TIME_STOP"


def _family_event_signal(family: str, row: dict[str, float], btc_row: dict[str, float]) -> bool:
    btc_ok = float(btc_row.get("ret_24h", 0.0)) > -0.025
    rs_6h = float(row.get("ret_6h", 0.0)) - float(btc_row.get("ret_6h", 0.0))
    if family == "MOMENTUM_BREAKOUT_CONTINUATION":
        return bool(row.get("breakout_up", 0.0) > 0.0 and row.get("volume_ratio", 0.0) >= 1.8 and row.get("taker_buy_ratio", 0.5) >= 0.52 and btc_ok)
    if family == "BTC_RELATIVE_STRENGTH_ROTATION":
        return bool(rs_6h >= 0.006 and row.get("ret_6h", 0.0) >= 0.012 and row.get("volume_ratio", 0.0) >= 1.2 and btc_ok)
    if family == "RANGE_MEAN_REVERSION":
        return bool(row.get("ret_6h", 0.0) <= -0.018 and row.get("lower_wick_share", 0.0) >= 0.42 and abs(btc_row.get("ret_24h", 0.0)) <= 0.018)
    if family == "VOLATILITY_COMPRESSION_BREAKOUT":
        return bool(row.get("breakout_up", 0.0) > 0.0 and row.get("atr_percent", 1.0) <= 0.025 and row.get("volume_ratio", 0.0) >= 1.5 and btc_ok)
    if family == "LIQUIDITY_SWEEP_REVERSAL":
        return bool(row.get("lower_wick_share", 0.0) >= 0.55 and row.get("volume_ratio", 0.0) >= 1.7 and row.get("ret_6h", 0.0) < 0.0 and btc_ok)
    return False


def generate_strategy_events(features_by_symbol: dict[str, list[dict[str, float]]], market_states: list[dict[str, Any]], config: dict[str, Any]) -> list[dict[str, Any]]:
    event_config = config["event_engine"]
    families = [item for item in config["strategy_family_library"]["families"] if item != "DEFENSIVE_NO_TRADE"]
    state_by_time = _nearest_state_index(market_states)
    state_times = sorted(state_by_time)
    btc = features_by_symbol.get("BTCUSDT", [])
    events: list[dict[str, Any]] = []
    max_per_symbol_family = int(event_config["max_events_per_family_symbol"])
    for family in families:
        for symbol, features in sorted(features_by_symbol.items()):
            if symbol == "BTCUSDT":
                continue
            added = 0
            for index in range(60, len(features) - int(event_config["lookahead_bars"])):
                if index >= len(btc):
                    break
                row = features[index]
                btc_row = btc[index]
                if not _family_event_signal(family, row, btc_row):
                    continue
                net_bps, exit_reason = _evaluate_barrier(
                    features,
                    index,
                    4.0,
                    2.0,
                    int(event_config["lookahead_bars"]),
                    float(event_config["cost_bps"]),
                    float(event_config["minimum_net_bps"]),
                )
                state = _state_for_time(int(row["open_time"]), state_times, state_by_time)
                events.append(
                    {
                        "symbol": symbol,
                        "timeframe": "1h",
                        "strategy_family": family,
                        "market_state": state,
                        "open_time": int(row["open_time"]),
                        "net_bps": round(net_bps, 6),
                        "positive_label": 1 if net_bps > 0.0 else 0,
                        "exit_reason": exit_reason,
                        "ret_6h": round(float(row.get("ret_6h", 0.0)), 8),
                        "rs_vs_btc_6h": round(float(row.get("ret_6h", 0.0)) - float(btc_row.get("ret_6h", 0.0)), 8),
                        "volume_ratio": round(float(row.get("volume_ratio", 0.0)), 8),
                        "taker_buy_ratio": round(float(row.get("taker_buy_ratio", 0.0)), 8),
                        "atr_percent": round(float(row.get("atr_percent", 0.0)), 8),
                    }
                )
                added += 1
                if added >= max_per_symbol_family:
                    break
    return events


def _summarize_events(events: list[dict[str, Any]], key_fields: list[str]) -> list[dict[str, Any]]:
    grouped: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
    for event in events:
        key = tuple(event[field] for field in key_fields)
        grouped[key].append(event)
    rows: list[dict[str, Any]] = []
    for key, items in sorted(grouped.items()):
        values = [float(item["net_bps"]) for item in items]
        wins = [value for value in values if value > 0.0]
        losses = [-value for value in values if value < 0.0]
        gross_profit = sum(wins)
        gross_loss = sum(losses)
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else (999.0 if gross_profit > 0 else 0.0)
        positive_share = len(wins) / len(values) * 100.0 if values else 0.0
        expectancy = sum(values) / len(values) if values else 0.0
        row = {field: key[index] for index, field in enumerate(key_fields)}
        row.update(
            {
                "event_count": len(values),
                "positive_share_percent": round(positive_share, 6),
                "expectancy_bps": round(expectancy, 6),
                "profit_factor": round(profit_factor, 6),
                "gross_profit_bps": round(gross_profit, 6),
                "gross_loss_bps": round(gross_loss, 6),
                "sl_hit_share_percent": round(sum(1 for item in items if str(item["exit_reason"]).startswith("SL_HIT")) / len(items) * 100.0, 6) if items else 0.0,
            }
        )
        rows.append(row)
    return rows


def build_adaptive_selector(performance_rows: list[dict[str, Any]], config: dict[str, Any]) -> list[dict[str, Any]]:
    params = config["adaptive_selector"]
    selected: list[dict[str, Any]] = []
    for row in performance_rows:
        event_count = int(row["event_count"])
        expectancy = float(row["expectancy_bps"])
        profit_factor = float(row["profit_factor"])
        state = str(row.get("market_state", ""))
        family = str(row.get("strategy_family", ""))
        allowed = True
        reason = "ALLOW_FOR_RESEARCH_REVIEW"
        if family == "DEFENSIVE_NO_TRADE":
            allowed = False
            reason = "DEFENSIVE_FAMILY_NOT_A_TRADE_SIGNAL"
        elif state in {"RISK_OFF_SELL_PRESSURE", "VOLATILITY_CHAOS", "LOW_EDGE_NO_TRADE"}:
            allowed = False
            reason = "MARKET_STATE_DEFENSIVE"
        elif event_count < int(params["minimum_events_per_cell"]):
            allowed = False
            reason = "INSUFFICIENT_CELL_EVENTS"
        elif expectancy < float(params["minimum_expectancy_bps"]):
            allowed = False
            reason = "EXPECTANCY_BELOW_THRESHOLD"
        elif profit_factor < float(params["minimum_profit_factor"]):
            allowed = False
            reason = "PROFIT_FACTOR_BELOW_THRESHOLD"
        selected.append(
            {
                "strategy_family": family,
                "market_state": state,
                "event_count": event_count,
                "expectancy_bps": round(expectancy, 6),
                "profit_factor": round(profit_factor, 6),
                "selector_decision": "ALLOW" if allowed else "DISABLE",
                "selector_reason": reason,
            }
        )
    return selected


def build_online_health(events: list[dict[str, Any]], selector_rows: list[dict[str, Any]], config: dict[str, Any]) -> list[dict[str, Any]]:
    params = config["online_health_monitor"]
    allowed_keys = {(row["strategy_family"], row["market_state"]) for row in selector_rows if row["selector_decision"] == "ALLOW"}
    rows: list[dict[str, Any]] = []
    for family, state in sorted(allowed_keys):
        cell_events = [event for event in events if event["strategy_family"] == family and event["market_state"] == state]
        cell_events.sort(key=lambda item: int(item["open_time"]))
        for window in params["rolling_windows"]:
            recent = cell_events[-int(window):]
            if not recent:
                continue
            values = [float(item["net_bps"]) for item in recent]
            wins = [value for value in values if value > 0.0]
            losses = [-value for value in values if value < 0.0]
            pf = sum(wins) / sum(losses) if losses else (999.0 if wins else 0.0)
            expectancy = sum(values) / len(values)
            sl_share = sum(1 for item in recent if str(item["exit_reason"]).startswith("SL_HIT")) / len(recent) * 100.0
            status = "HEALTHY"
            if expectancy < float(params["disable_if_recent_expectancy_bps_below"]) or pf < float(params["disable_if_recent_profit_factor_below"]):
                status = "DISABLE_FOR_RECALIBRATION"
            elif sl_share > float(params["warning_if_sl_hit_share_above_percent"]):
                status = "WARNING_SL_DOMINANT"
            rows.append(
                {
                    "strategy_family": family,
                    "market_state": state,
                    "rolling_window_events": int(window),
                    "available_events": len(recent),
                    "recent_expectancy_bps": round(expectancy, 6),
                    "recent_profit_factor": round(pf, 6),
                    "recent_sl_hit_share_percent": round(sl_share, 6),
                    "health_status": status,
                }
            )
    return rows


def build_risk_governor(selector_rows: list[dict[str, Any]], health_rows: list[dict[str, Any]], config: dict[str, Any]) -> list[dict[str, Any]]:
    params = config["risk_leverage_governor"]
    latest_health: dict[tuple[str, str], str] = {}
    for row in health_rows:
        key = (str(row["strategy_family"]), str(row["market_state"]))
        latest_health[key] = str(row["health_status"])
    rows: list[dict[str, Any]] = []
    for row in selector_rows:
        family = str(row["strategy_family"])
        state = str(row["market_state"])
        decision = str(row["selector_decision"])
        health = latest_health.get((family, state), "NO_RECENT_HEALTH")
        multiplier = 0.0
        leverage_review = 0.0
        reason = "SELECTOR_DISABLED"
        if decision == "ALLOW":
            if state in {"VOLATILITY_CHAOS", "RISK_OFF_SELL_PRESSURE", "LOW_EDGE_NO_TRADE"}:
                multiplier = float(params["chaos_state_risk_multiplier"])
                reason = "DEFENSIVE_MARKET_STATE"
            elif health == "HEALTHY":
                multiplier = float(params["strong_health_risk_multiplier"])
                reason = "HEALTHY_RESEARCH_CELL"
            elif health == "WARNING_SL_DOMINANT":
                multiplier = float(params["weak_health_risk_multiplier"])
                reason = "SL_DOMINANT_WARNING_REDUCED_RISK"
            elif health == "DISABLE_FOR_RECALIBRATION":
                multiplier = float(params["unstable_health_risk_multiplier"])
                reason = "HEALTH_MONITOR_DISABLED"
            else:
                multiplier = float(params["normal_health_risk_multiplier"])
                reason = "NO_RECENT_HEALTH_DEFAULT_REDUCED"
            leverage_review = float(params["max_research_leverage_review"]) * multiplier
        rows.append(
            {
                "strategy_family": family,
                "market_state": state,
                "selector_decision": decision,
                "health_status": health,
                "risk_multiplier_review": round(multiplier, 6),
                "max_leverage_review_only": round(leverage_review, 6),
                "risk_governor_reason": reason,
                "runtime_leverage_enabled": False,
            }
        )
    return rows


def build_recalibration_loop(selector_rows: list[dict[str, Any]], health_rows: list[dict[str, Any]], performance_rows: list[dict[str, Any]], config: dict[str, Any]) -> list[dict[str, Any]]:
    actions: list[dict[str, Any]] = []
    perf_map = {(str(row["strategy_family"]), str(row["market_state"])): row for row in performance_rows}
    health_map: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in health_rows:
        health_map[(str(row["strategy_family"]), str(row["market_state"]))].append(row)
    for row in selector_rows:
        key = (str(row["strategy_family"]), str(row["market_state"]))
        perf = perf_map.get(key, {})
        cell_health = health_map.get(key, [])
        sl_share = float(perf.get("sl_hit_share_percent", 0.0))
        if row["selector_decision"] == "ALLOW" and all(item.get("health_status") == "HEALTHY" for item in cell_health if cell_health):
            action = "KEEP_AND_MONITOR"
        elif row["selector_decision"] == "ALLOW":
            action = "RECALIBRATE_BEFORE_RUNTIME"
        elif sl_share > 55.0:
            action = "BARRIER_GEOMETRY_REVIEW"
        elif int(perf.get("event_count", 0)) < 25:
            action = "WAIT_FOR_MORE_EVENTS"
        else:
            action = "DISABLE_UNTIL_NEW_REGIME_EVIDENCE"
        actions.append(
            {
                "strategy_family": key[0],
                "market_state": key[1],
                "event_count": int(perf.get("event_count", 0)),
                "expectancy_bps": round(float(perf.get("expectancy_bps", 0.0)), 6),
                "profit_factor": round(float(perf.get("profit_factor", 0.0)), 6),
                "sl_hit_share_percent": round(sl_share, 6),
                "recalibration_action": action,
                "review_cadence_days": int(config["recalibration_loop"]["review_cadence_days"]),
            }
        )
    return actions


def _write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        keys: list[str] = []
        for row in rows:
            for key in row:
                if key not in keys:
                    keys.append(key)
        fieldnames = keys
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def _dataset_manifest(files: list[DatasetFile]) -> list[dict[str, Any]]:
    return [
        {
            "symbol": item.symbol,
            "timeframe": item.timeframe,
            "csv_path": str(item.csv_path),
            "metadata_path": str(item.metadata_path),
            "row_count": item.row_count,
            "source_mode": item.source_mode,
            "validation_status": item.validation_status,
            "validation_detail": item.validation_detail,
        }
        for item in files
    ]


def run_default_adaptive_market_intelligence_mega_step(overwrite: bool = False, progress: bool = False, smoke: bool = False) -> dict[str, Any]:
    config = _load_config()
    out = _ensure_output(overwrite)

    files, dataset_summary = resolve_canonical_dataset(config)
    manifest_rows = _dataset_manifest(files)
    _write_csv(out / "canonical_dataset_manifest.csv", manifest_rows)

    if not dataset_summary["canonical_dataset_passed"]:
        report = {
            "adaptive_market_intelligence_status": "ADAPTIVE_MARKET_INTELLIGENCE_MEGA_STEP_BLOCKED",
            "adaptive_market_intelligence_decision": "CANONICAL_DATASET_INTEGRITY_FAILED",
            **dataset_summary,
            "governance": config["governance"],
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        (out / "adaptive_market_intelligence_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        return report

    one_hour_files = [item for item in files if item.timeframe == "1h" and item.validation_status == "PASS"]
    features_by_symbol: dict[str, list[dict[str, float]]] = {}
    for item in one_hour_files:
        candles = load_candles(item.csv_path)
        features_by_symbol[item.symbol] = _prepare_features(candles)
        if progress:
            print(f"[CleanFull 45.4.0] loaded {item.symbol} 1h rows={len(candles)}")

    market_states = build_market_states(features_by_symbol, config)
    _write_csv(out / "market_state_timeseries.csv", market_states)

    library_rows = [
        {"strategy_family": family, "runtime_enabled": False, "research_only": True}
        for family in config["strategy_family_library"]["families"]
    ]
    _write_csv(out / "strategy_family_library.csv", library_rows)

    events = generate_strategy_events(features_by_symbol, market_states, config)
    _write_csv(out / "adaptive_strategy_candidate_events.csv", events)

    perf_rows = _summarize_events(events, ["strategy_family", "market_state"])
    _write_csv(out / "strategy_regime_performance_matrix.csv", perf_rows)

    selector_rows = build_adaptive_selector(perf_rows, config)
    _write_csv(out / "adaptive_selector_decisions.csv", selector_rows)

    health_rows = build_online_health(events, selector_rows, config)
    _write_csv(out / "online_strategy_health_monitor.csv", health_rows)

    risk_rows = build_risk_governor(selector_rows, health_rows, config)
    _write_csv(out / "risk_leverage_governor_review.csv", risk_rows)

    recalibration_rows = build_recalibration_loop(selector_rows, health_rows, perf_rows, config)
    _write_csv(out / "recalibration_loop_plan.csv", recalibration_rows)

    allowed_count = sum(1 for row in selector_rows if row["selector_decision"] == "ALLOW")
    disabled_count = sum(1 for row in selector_rows if row["selector_decision"] == "DISABLE")
    healthy_count = sum(1 for row in health_rows if row["health_status"] == "HEALTHY")
    recalibration_count = sum(1 for row in recalibration_rows if row["recalibration_action"] != "KEEP_AND_MONITOR")
    state_counts: dict[str, int] = defaultdict(int)
    for row in market_states:
        state_counts[str(row["market_state"])] += 1

    adaptive_ready = dataset_summary["canonical_dataset_passed"] and bool(market_states) and bool(perf_rows) and bool(selector_rows)
    report = {
        "adaptive_market_intelligence_status": "ADAPTIVE_MARKET_INTELLIGENCE_MEGA_STEP_COMPLETED",
        "adaptive_market_intelligence_decision": "ADAPTIVE_MARKET_INTELLIGENCE_RESEARCH_FOUNDATION_READY_FOR_REVIEW" if adaptive_ready else "ADAPTIVE_MARKET_INTELLIGENCE_RESEARCH_FOUNDATION_HELD",
        "smoke_mode": bool(smoke),
        **dataset_summary,
        "one_hour_symbol_count": len(features_by_symbol),
        "market_state_observation_count": len(market_states),
        "market_state_distribution": dict(sorted(state_counts.items())),
        "strategy_family_count": len(library_rows),
        "strategy_candidate_event_count": len(events),
        "strategy_regime_cell_count": len(perf_rows),
        "adaptive_selector_allow_count": allowed_count,
        "adaptive_selector_disable_count": disabled_count,
        "online_health_cell_count": len(health_rows),
        "online_health_healthy_count": healthy_count,
        "risk_governor_review_row_count": len(risk_rows),
        "recalibration_action_count": len(recalibration_rows),
        "recalibration_required_cell_count": recalibration_count,
        "canonical_data_resolver_completed": True,
        "market_state_engine_completed": bool(market_states),
        "strategy_family_library_completed": bool(library_rows),
        "strategy_regime_performance_matrix_completed": bool(perf_rows),
        "adaptive_selector_completed": bool(selector_rows),
        "online_health_monitor_completed": True,
        "risk_leverage_governor_completed": True,
        "recalibration_loop_completed": True,
        "strategy_runtime_enabled": False,
        "paper_trading_enabled": False,
        "real_order_request_created": False,
        "live_trading_enabled": False,
        "network_used": False,
        "next_market_state_labeler_allowed_for_review": adaptive_ready,
        "next_strategy_runtime_allowed": False,
        "next_paper_trading_allowed": False,
        "blocker_summary": [] if adaptive_ready else ["ADAPTIVE_FOUNDATION_INCOMPLETE"],
        "report_path": str(out / "adaptive_market_intelligence_report.json"),
        "canonical_manifest_path": str(out / "canonical_dataset_manifest.csv"),
        "market_state_timeseries_path": str(out / "market_state_timeseries.csv"),
        "strategy_regime_performance_matrix_path": str(out / "strategy_regime_performance_matrix.csv"),
        "adaptive_selector_decisions_path": str(out / "adaptive_selector_decisions.csv"),
        "online_health_monitor_path": str(out / "online_strategy_health_monitor.csv"),
        "risk_leverage_governor_path": str(out / "risk_leverage_governor_review.csv"),
        "recalibration_loop_plan_path": str(out / "recalibration_loop_plan.csv"),
        "governance": config["governance"],
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    (out / "adaptive_market_intelligence_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if progress:
        print(f"[CleanFull 45.4.0] states={len(market_states)} events={len(events)} allow={allowed_count} disable={disabled_count}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run CleanFull 45.4.0 Adaptive Market Intelligence Mega-Step")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    report = run_default_adaptive_market_intelligence_mega_step(overwrite=args.overwrite, progress=args.progress, smoke=args.smoke)
    print("CLEANFULL_4540_ADAPTIVE_MARKET_INTELLIGENCE_MEGA_STEP")
    keys = [
        "adaptive_market_intelligence_status",
        "adaptive_market_intelligence_decision",
        "smoke_mode",
        "canonical_dataset_passed",
        "dataset_file_count",
        "expected_dataset_file_count",
        "one_hour_symbol_count",
        "market_state_observation_count",
        "market_state_distribution",
        "strategy_family_count",
        "strategy_candidate_event_count",
        "strategy_regime_cell_count",
        "adaptive_selector_allow_count",
        "adaptive_selector_disable_count",
        "online_health_cell_count",
        "online_health_healthy_count",
        "risk_governor_review_row_count",
        "recalibration_required_cell_count",
        "canonical_data_resolver_completed",
        "market_state_engine_completed",
        "strategy_family_library_completed",
        "strategy_regime_performance_matrix_completed",
        "adaptive_selector_completed",
        "online_health_monitor_completed",
        "risk_leverage_governor_completed",
        "recalibration_loop_completed",
        "strategy_runtime_enabled",
        "paper_trading_enabled",
        "real_order_request_created",
        "live_trading_enabled",
        "network_used",
        "next_market_state_labeler_allowed_for_review",
        "next_strategy_runtime_allowed",
        "next_paper_trading_allowed",
        "blocker_summary",
        "report_path",
    ]
    for key in keys:
        print(f"{key}={report.get(key)}")


if __name__ == "__main__":
    main()
