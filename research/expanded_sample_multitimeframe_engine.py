"""CleanFull v0.45.6.12
Expanded Sample Size + Multi-Timeframe Robustness Validation.

This module increases validation coverage before portfolio-cap/allocation design. It uses only
local real candle CSV files and previous review outputs. It does not contact exchanges and it does
not create any executable order path.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from research.expanded_sample_multitimeframe_constants import (
    API_KEY_REQUIRED,
    DECISION_HELD_FOR_PERFORMANCE_REVIEW,
    DECISION_HELD_FOR_ROBUSTNESS_RECALIBRATION,
    DECISION_HELD_FOR_SAMPLE_EXPANSION,
    DECISION_READY_FOR_ALLOCATION_REVIEW,
    DECISION_READY_FOR_PORTFOLIO_CAP_REVIEW,
    DEFAULT_EVENT_HORIZON_BARS,
    IMPLEMENTATION_SCOPE,
    LIVE_TRADING_ENABLED,
    MAX_FILES_TO_PROCESS,
    MAX_SINGLE_PERIOD_CONCENTRATION_PERCENT,
    MAX_SINGLE_SYMBOL_CONCENTRATION_PERCENT,
    MAX_SINGLE_TIMEFRAME_CONCENTRATION_PERCENT,
    MIN_CANDLE_RECORD_COUNT,
    MIN_FILE_RECORDS,
    MIN_POSITIVE_PERIOD_SHARE_PERCENT,
    MIN_SOURCE_FILE_COUNT,
    MIN_SYMBOL_COUNT,
    MIN_TIMEFRAME_COUNT,
    MIN_VALIDATION_EVENT_COUNT,
    MIN_WITHOUT_LEADING_PNL_RATIO,
    NETWORK_USED,
    OUTPUT_DIR_NAME,
    REAL_DATA_ONLY,
    REAL_MONEY_EXECUTION_ENABLED,
    REAL_ORDER_REQUEST_CREATED,
    ROLLING_WINDOW,
    VERSION,
    VIRTUAL_TRADER_ONLY,
)

OHLC_ALIASES = {
    "open": ["open", "o"],
    "high": ["high", "h"],
    "low": ["low", "l"],
    "close": ["close", "c"],
    "volume": ["volume", "vol", "v"],
    "timestamp": ["timestamp", "open_time", "close_time", "time", "date", "datetime"],
}
TIMEFRAME_ORDER = {"1m": 1, "3m": 3, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "2h": 120, "4h": 240, "6h": 360, "8h": 480, "12h": 720, "1d": 1440}
TIMEFRAME_REGEX = re.compile(r"(?<![A-Za-z0-9])(1m|3m|5m|15m|30m|1h|2h|4h|6h|8h|12h|1d)(?![A-Za-z0-9])", re.IGNORECASE)
SYMBOL_REGEX = re.compile(r"([A-Z0-9]{2,15}USDT)", re.IGNORECASE)


@dataclass(frozen=True)
class CandleFile:
    path: Path
    symbol: str
    timeframe: str
    row_count_estimate: int


def _safe_float(value: object, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        value = float(value)
        if math.isnan(value) or math.isinf(value):
            return default
        return value
    except Exception:
        return default


def _safe_int(value: object, default: int = 0) -> int:
    try:
        if value is None:
            return default
        return int(float(value))
    except Exception:
        return default


def _read_json(path: Path) -> Dict[str, object]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _find_alias(columns: Sequence[str], aliases: Sequence[str]) -> Optional[str]:
    lookup = {str(c).strip().lower(): c for c in columns}
    for alias in aliases:
        if alias.lower() in lookup:
            return lookup[alias.lower()]
    return None


def _infer_symbol_timeframe(path: Path) -> Tuple[str, str]:
    blob = "_".join([path.stem] + [p for p in path.parts[-5:]])
    symbol_match = SYMBOL_REGEX.search(blob.upper())
    timeframe_match = TIMEFRAME_REGEX.search(blob)
    symbol = symbol_match.group(1).upper() if symbol_match else "UNKNOWN_SYMBOL"
    timeframe = timeframe_match.group(1).lower() if timeframe_match else "UNKNOWN_TIMEFRAME"
    return symbol, timeframe


def _estimate_rows(path: Path) -> int:
    try:
        with path.open("rb") as handle:
            return max(0, sum(1 for _ in handle) - 1)
    except Exception:
        return 0


def _is_probable_candle_file(path: Path) -> Optional[CandleFile]:
    if path.suffix.lower() != ".csv":
        return None
    lowered = str(path).replace("\\", "/").lower()
    excluded_parts = [
        "/memory/expanded_sample_multitimeframe_robustness_validation/",
        "/memory/expanded_robustness_loso_validation/",
        "/memory/exit_concentration_hard_exit_recalibration/",
        "/memory/exit_rr_forward_walk_validation/",
        "/memory/exit_rr_optimization_integrity_audit/",
        "/memory/professional_exit_rr_review/",
        "/memory/professional_dynamic_threshold_engine/",
        "/tests/",
    ]
    if any(part in lowered for part in excluded_parts):
        return None
    try:
        header = pd.read_csv(path, nrows=0)
    except Exception:
        return None
    columns = list(header.columns)
    if not all(_find_alias(columns, OHLC_ALIASES[key]) is not None for key in ["open", "high", "low", "close"]):
        return None
    rows = _estimate_rows(path)
    if rows < MIN_FILE_RECORDS:
        return None
    symbol, timeframe = _infer_symbol_timeframe(path)
    return CandleFile(path=path, symbol=symbol, timeframe=timeframe, row_count_estimate=rows)


def discover_candle_files(input_dir: Path) -> List[CandleFile]:
    priority_roots = [
        input_dir / "data",
        input_dir / "datasets",
        input_dir / "historical_data",
        input_dir / "market_data",
        input_dir / "memory" / "expanded_replay_coverage_validation" / "prepared_real_data_sample",
        input_dir,
    ]
    seen: set[Path] = set()
    found: List[CandleFile] = []
    for root in priority_roots:
        if not root.exists():
            continue
        for path in root.rglob("*.csv"):
            resolved = path.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            item = _is_probable_candle_file(path)
            if item is not None:
                found.append(item)
    found.sort(key=lambda item: (
        item.symbol == "UNKNOWN_SYMBOL",
        item.timeframe == "UNKNOWN_TIMEFRAME",
        item.symbol,
        TIMEFRAME_ORDER.get(item.timeframe, 999999),
        str(item.path),
    ))
    return found[:MAX_FILES_TO_PROCESS]


def _read_candle_frame(item: CandleFile) -> pd.DataFrame:
    header = pd.read_csv(item.path, nrows=0)
    columns = list(header.columns)
    selected: Dict[str, str] = {}
    for canonical, aliases in OHLC_ALIASES.items():
        col = _find_alias(columns, aliases)
        if col is not None:
            selected[canonical] = col
    usecols = list(dict.fromkeys(selected.values()))
    raw = pd.read_csv(item.path, usecols=usecols)
    rename = {v: k for k, v in selected.items()}
    df = raw.rename(columns=rename)
    for col in ["open", "high", "low", "close", "volume"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    if "volume" not in df.columns:
        df["volume"] = 0.0
    if "timestamp" in df.columns:
        # Numeric exchange timestamps and parseable datetimes both end as sortable ranks.
        numeric_ts = pd.to_numeric(df["timestamp"], errors="coerce")
        if numeric_ts.notna().mean() >= 0.75:
            df["timestamp"] = numeric_ts
        else:
            df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce").astype("int64", errors="ignore")
    else:
        df["timestamp"] = np.arange(len(df), dtype=np.int64)
    df = df.dropna(subset=["open", "high", "low", "close"]).reset_index(drop=True)
    df["symbol"] = item.symbol
    df["timeframe"] = item.timeframe
    return df


def _state_from_features(momentum: pd.Series, vol_z: pd.Series, range_ratio: pd.Series) -> pd.Series:
    state = pd.Series("QUIET_RANGE", index=momentum.index, dtype="object")
    state[(momentum > 0.0015) & (vol_z <= 1.0)] = "QUIET_BULL"
    state[(momentum > 0.0015) & (vol_z > 1.0)] = "VOLATILE_BULL"
    state[(momentum < -0.0015) & (vol_z <= 1.0)] = "QUIET_BEAR"
    state[(momentum < -0.0015) & (vol_z > 1.0)] = "VOLATILE_BEAR"
    state[(range_ratio > range_ratio.rolling(ROLLING_WINDOW, min_periods=8).quantile(0.80).fillna(range_ratio.median())) & (momentum.abs() < 0.003)] = "CHOPPY_RANDOM_WALK"
    return state


def _build_events_for_file(item: CandleFile) -> Tuple[pd.DataFrame, Dict[str, object]]:
    try:
        candles = _read_candle_frame(item)
    except Exception as exc:
        return pd.DataFrame(), {"path": str(item.path), "symbol": item.symbol, "timeframe": item.timeframe, "loaded": False, "error": str(exc)[:180]}
    if len(candles) < MIN_FILE_RECORDS:
        return pd.DataFrame(), {"path": str(item.path), "symbol": item.symbol, "timeframe": item.timeframe, "loaded": False, "error": "record_count_too_low"}

    close = candles["close"].astype(float)
    high = candles["high"].astype(float)
    low = candles["low"].astype(float)
    volume = candles["volume"].astype(float)
    ret = close.pct_change().fillna(0.0)
    momentum_fast = close.pct_change(12).fillna(0.0)
    momentum_slow = close.pct_change(48).fillna(0.0)
    rolling_vol = ret.rolling(ROLLING_WINDOW, min_periods=12).std().fillna(ret.std() if ret.std() else 0.0)
    vol_mean = rolling_vol.rolling(ROLLING_WINDOW * 2, min_periods=12).mean().replace(0, np.nan)
    vol_std = rolling_vol.rolling(ROLLING_WINDOW * 2, min_periods=12).std().replace(0, np.nan)
    vol_z = ((rolling_vol - vol_mean) / vol_std).replace([np.inf, -np.inf], 0).fillna(0.0)
    atr_proxy = ((high - low).abs() / close.replace(0, np.nan)).replace([np.inf, -np.inf], 0).fillna(0.0)
    range_ratio = atr_proxy / rolling_vol.replace(0, np.nan)
    range_ratio = range_ratio.replace([np.inf, -np.inf], 0).fillna(0.0)
    liquidity_rank = volume.rolling(ROLLING_WINDOW, min_periods=12).rank(pct=True).fillna(0.5)

    state = _state_from_features(momentum_slow, vol_z, range_ratio)
    direction = pd.Series(0, index=candles.index, dtype="int64")
    direction[(state.isin(["QUIET_BULL", "VOLATILE_BULL"])) & (momentum_fast > 0)] = 1
    direction[(state.isin(["QUIET_BEAR", "VOLATILE_BEAR"])) & (momentum_fast < 0)] = -1
    direction[(state.eq("QUIET_RANGE")) & (momentum_fast < -rolling_vol * 0.50)] = 1
    direction[(state.eq("QUIET_RANGE")) & (momentum_fast > rolling_vol * 0.50)] = -1

    horizon = DEFAULT_EVENT_HORIZON_BARS
    future_return = (close.shift(-horizon) / close - 1.0).replace([np.inf, -np.inf], np.nan)
    # Candle-derived virtual validation PnL. Entry features are current/past; future return is used only for realized evaluation.
    pnl_points = direction * future_return * 10000.0
    setup_quality = (momentum_fast.abs() / rolling_vol.replace(0, np.nan)).replace([np.inf, -np.inf], 0).fillna(0.0)
    setup_quality = setup_quality.clip(lower=0, upper=6)
    event_mask = (
        direction.ne(0)
        & future_return.notna()
        & setup_quality.ge(0.35)
        & liquidity_rank.ge(0.20)
        & state.ne("CHOPPY_RANDOM_WALK")
    )
    events = pd.DataFrame({
        "symbol": item.symbol,
        "timeframe": item.timeframe,
        "timestamp": candles["timestamp"],
        "engine_market_state": state,
        "direction": direction,
        "setup_quality_score": setup_quality * 100.0 / 6.0,
        "rolling_volatility": rolling_vol,
        "atr_proxy": atr_proxy,
        "liquidity_rank": liquidity_rank,
        "future_return_horizon_bars": future_return,
        "pnl_points": pnl_points,
    }).loc[event_mask].copy()
    events["validation_source_file"] = str(item.path)
    events["validation_event_id"] = [f"{item.symbol}-{item.timeframe}-{i}" for i in range(len(events))]
    events["pnl_points"] = pd.to_numeric(events["pnl_points"], errors="coerce").fillna(0.0)
    events = events.replace([np.inf, -np.inf], 0).fillna(0.0)
    meta = {
        "path": str(item.path),
        "symbol": item.symbol,
        "timeframe": item.timeframe,
        "loaded": True,
        "candle_record_count": int(len(candles)),
        "validation_event_count": int(len(events)),
        "pnl_points": float(events["pnl_points"].sum()) if not events.empty else 0.0,
    }
    return events, meta


def _aggregate(df: pd.DataFrame, group_col: str) -> pd.DataFrame:
    if df.empty or group_col not in df.columns:
        return pd.DataFrame(columns=[group_col, "validation_event_count", "pnl_points", "pnl_concentration_percent", "average_pnl_points", "win_rate_percent"])
    grouped = df.groupby(group_col, dropna=False).agg(
        validation_event_count=("pnl_points", "size"),
        pnl_points=("pnl_points", "sum"),
        win_count=("pnl_points", lambda s: int((s > 0).sum())),
        loss_count=("pnl_points", lambda s: int((s < 0).sum())),
    ).reset_index()
    positive_total = grouped.loc[grouped["pnl_points"] > 0, "pnl_points"].sum()
    if positive_total <= 0:
        positive_total = grouped["pnl_points"].abs().sum()
    grouped["pnl_concentration_percent"] = np.where(positive_total > 0, grouped["pnl_points"].abs() / positive_total * 100.0, 0.0)
    grouped["average_pnl_points"] = grouped["pnl_points"] / grouped["validation_event_count"].replace(0, np.nan)
    grouped["win_rate_percent"] = grouped["win_count"] / grouped["validation_event_count"].replace(0, np.nan) * 100.0
    return grouped.fillna(0.0).sort_values("pnl_points", ascending=False).reset_index(drop=True)


def _period_stability(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["period_rank", "validation_event_count", "pnl_points", "positive_period", "period_concentration_percent"])
    ranks = pd.to_numeric(pd.Series(df["timestamp"]).rank(method="first"), errors="coerce").fillna(0)
    q = min(12, max(1, len(df)))
    df = df.copy()
    df["period_rank"] = pd.qcut(ranks, q=q, labels=False, duplicates="drop") if len(df) > 1 else 0
    df["period_rank"] = pd.to_numeric(df["period_rank"], errors="coerce").fillna(0).astype(int)
    out = df.groupby("period_rank", dropna=False).agg(
        validation_event_count=("pnl_points", "size"),
        pnl_points=("pnl_points", "sum"),
    ).reset_index()
    out["positive_period"] = out["pnl_points"] > 0
    total_abs = out["pnl_points"].abs().sum()
    out["period_concentration_percent"] = np.where(total_abs > 0, out["pnl_points"].abs() / total_abs * 100.0, 0.0)
    return out.sort_values("period_rank").reset_index(drop=True)


def _loso(df: pd.DataFrame, symbol_attr: pd.DataFrame) -> pd.DataFrame:
    full_pnl = float(df["pnl_points"].sum()) if not df.empty else 0.0
    rows = []
    for _, row in symbol_attr.iterrows():
        symbol = str(row["symbol"])
        remaining = df[df["symbol"].astype(str) != symbol]
        remaining_pnl = float(remaining["pnl_points"].sum()) if not remaining.empty else 0.0
        rows.append({
            "removed_symbol": symbol,
            "removed_symbol_event_count": int(row["validation_event_count"]),
            "removed_symbol_pnl_points": float(row["pnl_points"]),
            "full_portfolio_pnl_points": full_pnl,
            "remaining_event_count": int(len(remaining)),
            "remaining_pnl_points": remaining_pnl,
            "remaining_pnl_ratio_vs_full": remaining_pnl / full_pnl if full_pnl else 0.0,
            "remaining_positive": remaining_pnl > 0,
        })
    return pd.DataFrame(rows)


def _load_previous_reports(input_dir: Path) -> Dict[str, object]:
    return {
        "loso_report": _read_json(input_dir / "memory" / "expanded_robustness_loso_validation" / "expanded_robustness_loso_report.json"),
        "exit_recalibration_report": _read_json(input_dir / "memory" / "exit_concentration_hard_exit_recalibration" / "exit_concentration_hard_exit_recalibration_report.json"),
        "forward_walk_report": _read_json(input_dir / "memory" / "exit_rr_forward_walk_validation" / "exit_rr_forward_walk_validation_report.json"),
    }


def _make_decision(files: List[CandleFile], file_meta: pd.DataFrame, events: pd.DataFrame, symbol_attr: pd.DataFrame, timeframe_attr: pd.DataFrame, period: pd.DataFrame, loso: pd.DataFrame) -> Tuple[str, List[str], Dict[str, object]]:
    blockers: List[str] = []
    prepared_source_file_count = len(files)
    prepared_symbols = sorted({f.symbol for f in files if f.symbol != "UNKNOWN_SYMBOL"})
    prepared_timeframes = sorted({f.timeframe for f in files if f.timeframe != "UNKNOWN_TIMEFRAME"}, key=lambda x: TIMEFRAME_ORDER.get(x, 999999))
    candle_record_count = int(file_meta["candle_record_count"].sum()) if not file_meta.empty and "candle_record_count" in file_meta.columns else 0
    validation_event_count = int(len(events))
    full_pnl = float(events["pnl_points"].sum()) if not events.empty else 0.0
    leading_symbol = str(symbol_attr.iloc[0]["symbol"]) if not symbol_attr.empty else "NONE"
    leading_concentration = _safe_float(symbol_attr.iloc[0].get("pnl_concentration_percent")) if not symbol_attr.empty else 0.0
    top_timeframe = str(timeframe_attr.iloc[0]["timeframe"]) if not timeframe_attr.empty else "NONE"
    top_timeframe_concentration = _safe_float(timeframe_attr.iloc[0].get("pnl_concentration_percent")) if not timeframe_attr.empty else 0.0
    positive_period_share = float(period["positive_period"].mean() * 100.0) if not period.empty else 0.0
    max_period_concentration = float(period["period_concentration_percent"].max()) if not period.empty else 0.0
    leading_loso_row = loso[loso["removed_symbol"].astype(str) == leading_symbol].iloc[0].to_dict() if not loso.empty and leading_symbol in set(loso["removed_symbol"].astype(str)) else {}
    pnl_without_leading = _safe_float(leading_loso_row.get("remaining_pnl_points"))
    ratio_without_leading = _safe_float(leading_loso_row.get("remaining_pnl_ratio_vs_full"))

    if prepared_source_file_count < MIN_SOURCE_FILE_COUNT:
        blockers.append("EXPANDED_SAMPLE_SOURCE_FILE_COUNT_TOO_LOW")
    if len(prepared_symbols) < MIN_SYMBOL_COUNT:
        blockers.append("EXPANDED_SAMPLE_SYMBOL_COUNT_TOO_LOW")
    if len(prepared_timeframes) < MIN_TIMEFRAME_COUNT:
        blockers.append("EXPANDED_SAMPLE_TIMEFRAME_COUNT_TOO_LOW")
    if candle_record_count < MIN_CANDLE_RECORD_COUNT:
        blockers.append("EXPANDED_SAMPLE_CANDLE_RECORD_COUNT_TOO_LOW")
    if validation_event_count < MIN_VALIDATION_EVENT_COUNT:
        blockers.append("EXPANDED_SAMPLE_VALIDATION_EVENT_COUNT_TOO_LOW")
    if full_pnl <= 0:
        blockers.append("EXPANDED_SAMPLE_PNL_NOT_POSITIVE")
    if positive_period_share < MIN_POSITIVE_PERIOD_SHARE_PERCENT:
        blockers.append("EXPANDED_SAMPLE_POSITIVE_PERIOD_SHARE_TOO_LOW")
    if pnl_without_leading <= 0:
        blockers.append("EXPANDED_SAMPLE_WITHOUT_LEADING_SYMBOL_NOT_POSITIVE")
    if full_pnl > 0 and ratio_without_leading < MIN_WITHOUT_LEADING_PNL_RATIO:
        blockers.append("EXPANDED_SAMPLE_WITHOUT_LEADING_SYMBOL_RATIO_TOO_LOW")
    if max_period_concentration > MAX_SINGLE_PERIOD_CONCENTRATION_PERCENT:
        blockers.append("EXPANDED_SAMPLE_SINGLE_PERIOD_CONCENTRATION_TOO_HIGH")
    if top_timeframe_concentration > MAX_SINGLE_TIMEFRAME_CONCENTRATION_PERCENT:
        blockers.append("EXPANDED_SAMPLE_SINGLE_TIMEFRAME_CONCENTRATION_TOO_HIGH")

    sample_blockers = [b for b in blockers if b.startswith("EXPANDED_SAMPLE_SOURCE") or b.startswith("EXPANDED_SAMPLE_SYMBOL") or b.startswith("EXPANDED_SAMPLE_TIMEFRAME") or b.startswith("EXPANDED_SAMPLE_CANDLE")]
    if sample_blockers:
        decision = DECISION_HELD_FOR_SAMPLE_EXPANSION
    elif any(b.endswith("PNL_NOT_POSITIVE") or b.endswith("NOT_POSITIVE") for b in blockers):
        decision = DECISION_HELD_FOR_PERFORMANCE_REVIEW
    elif blockers:
        decision = DECISION_HELD_FOR_ROBUSTNESS_RECALIBRATION
    elif leading_concentration > MAX_SINGLE_SYMBOL_CONCENTRATION_PERCENT:
        decision = DECISION_READY_FOR_PORTFOLIO_CAP_REVIEW
    else:
        decision = DECISION_READY_FOR_ALLOCATION_REVIEW

    metrics = {
        "prepared_source_file_count": prepared_source_file_count,
        "prepared_symbol_count": len(prepared_symbols),
        "prepared_timeframe_count": len(prepared_timeframes),
        "prepared_symbols": prepared_symbols,
        "prepared_timeframes": prepared_timeframes,
        "expanded_candle_record_count": candle_record_count,
        "expanded_validation_event_count": validation_event_count,
        "expanded_full_portfolio_pnl_points": full_pnl,
        "leading_symbol": leading_symbol,
        "leading_symbol_pnl_concentration_percent": leading_concentration,
        "top_timeframe": top_timeframe,
        "top_timeframe_pnl_concentration_percent": top_timeframe_concentration,
        "pnl_without_leading_symbol_points": pnl_without_leading,
        "pnl_ratio_without_leading_symbol": ratio_without_leading,
        "positive_period_share_percent": positive_period_share,
        "max_period_pnl_concentration_percent": max_period_concentration,
    }
    return decision, blockers, metrics


def run_expanded_sample_multitimeframe_validation(input_dir: str | Path = ".", output_dir: str | Path | None = None, overwrite: bool = False, progress: bool = False) -> Dict[str, object]:
    input_path = Path(input_dir)
    output_path = Path(output_dir) if output_dir is not None else input_path / "memory" / OUTPUT_DIR_NAME
    output_path.mkdir(parents=True, exist_ok=True)

    files = discover_candle_files(input_path)
    event_frames: List[pd.DataFrame] = []
    file_rows: List[Dict[str, object]] = []
    for item in files:
        events, meta = _build_events_for_file(item)
        file_rows.append(meta)
        if not events.empty:
            event_frames.append(events)
        if progress:
            status = "OK" if meta.get("loaded") else "SKIP"
            print(f"expanded_sample_file={status}|symbol={item.symbol}|timeframe={item.timeframe}|rows={meta.get('candle_record_count', 0)}|events={meta.get('validation_event_count', 0)}")

    events = pd.concat(event_frames, ignore_index=True) if event_frames else pd.DataFrame(columns=["symbol", "timeframe", "timestamp", "engine_market_state", "pnl_points"])
    file_meta = pd.DataFrame(file_rows)
    symbol_attr = _aggregate(events, "symbol")
    timeframe_attr = _aggregate(events, "timeframe")
    state_attr = _aggregate(events, "engine_market_state")
    period = _period_stability(events)
    loso = _loso(events, symbol_attr)
    decision, blockers, metrics = _make_decision(files, file_meta, events, symbol_attr, timeframe_attr, period, loso)
    previous = _load_previous_reports(input_path)

    output_files = {
        "source_file_inventory": str(output_path / "expanded_sample_source_file_inventory.csv"),
        "validation_events": str(output_path / "expanded_sample_multitimeframe_validation_events.csv"),
        "symbol_attribution": str(output_path / "expanded_sample_symbol_attribution.csv"),
        "timeframe_attribution": str(output_path / "expanded_sample_timeframe_attribution.csv"),
        "market_state_attribution": str(output_path / "expanded_sample_market_state_attribution.csv"),
        "leave_one_symbol_out": str(output_path / "expanded_sample_leave_one_symbol_out.csv"),
        "period_stability": str(output_path / "expanded_sample_period_stability.csv"),
        "report": str(output_path / "expanded_sample_multitimeframe_robustness_report.json"),
    }
    file_meta.to_csv(output_files["source_file_inventory"], index=False)
    events.to_csv(output_files["validation_events"], index=False)
    symbol_attr.to_csv(output_files["symbol_attribution"], index=False)
    timeframe_attr.to_csv(output_files["timeframe_attribution"], index=False)
    state_attr.to_csv(output_files["market_state_attribution"], index=False)
    loso.to_csv(output_files["leave_one_symbol_out"], index=False)
    period.to_csv(output_files["period_stability"], index=False)

    report: Dict[str, object] = {
        "expanded_sample_multitimeframe_status": "EXPANDED_SAMPLE_MULTI_TIMEFRAME_ROBUSTNESS_VALIDATION_COMPLETED",
        "expanded_sample_multitimeframe_decision": decision,
        "version": VERSION,
        "implementation_scope": IMPLEMENTATION_SCOPE,
        "real_data_only": REAL_DATA_ONLY,
        "virtual_trader_only": VIRTUAL_TRADER_ONLY,
        "real_money_execution_enabled": REAL_MONEY_EXECUTION_ENABLED,
        "real_order_request_created": REAL_ORDER_REQUEST_CREATED,
        "live_trading_enabled": LIVE_TRADING_ENABLED,
        "api_key_required": API_KEY_REQUIRED,
        "network_used": NETWORK_USED,
        "source_loso_decision": previous["loso_report"].get("expanded_robustness_loso_decision", "UNKNOWN"),
        "source_exit_concentration_decision": previous["exit_recalibration_report"].get("exit_concentration_recalibration_decision", "UNKNOWN"),
        "source_forward_walk_decision": previous["forward_walk_report"].get("exit_rr_forward_walk_decision", "UNKNOWN"),
        "source_loso_full_portfolio_pnl_points": _safe_float(previous["loso_report"].get("full_portfolio_pnl_points")),
        "source_loso_pnl_without_leading_symbol_points": _safe_float(previous["loso_report"].get("pnl_without_leading_symbol_points")),
        **metrics,
        "symbol_attribution_row_count": int(len(symbol_attr)),
        "timeframe_attribution_row_count": int(len(timeframe_attr)),
        "market_state_attribution_row_count": int(len(state_attr)),
        "leave_one_symbol_out_row_count": int(len(loso)),
        "period_stability_window_count": int(len(period)),
        "min_source_file_count": MIN_SOURCE_FILE_COUNT,
        "min_symbol_count": MIN_SYMBOL_COUNT,
        "min_timeframe_count": MIN_TIMEFRAME_COUNT,
        "min_candle_record_count": MIN_CANDLE_RECORD_COUNT,
        "max_single_symbol_pnl_concentration_percent": MAX_SINGLE_SYMBOL_CONCENTRATION_PERCENT,
        "max_single_timeframe_pnl_concentration_percent": MAX_SINGLE_TIMEFRAME_CONCENTRATION_PERCENT,
        "max_single_period_pnl_concentration_percent": MAX_SINGLE_PERIOD_CONCENTRATION_PERCENT,
        "blocker_summary": blockers,
        "output_files": output_files,
    }
    Path(output_files["report"]).write_text(json.dumps(report, indent=2), encoding="utf-8")

    if progress:
        keys = [
            "expanded_sample_multitimeframe_status",
            "expanded_sample_multitimeframe_decision",
            "prepared_source_file_count",
            "prepared_symbol_count",
            "prepared_timeframe_count",
            "expanded_candle_record_count",
            "expanded_validation_event_count",
            "expanded_full_portfolio_pnl_points",
            "leading_symbol",
            "leading_symbol_pnl_concentration_percent",
            "pnl_without_leading_symbol_points",
            "pnl_ratio_without_leading_symbol",
            "positive_period_share_percent",
            "blocker_summary",
        ]
        for key in keys:
            print(f"{key}={report.get(key)}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="CleanFull v0.45.6.12 Expanded Sample Size + Multi-Timeframe Robustness Validation")
    parser.add_argument("--input-dir", default=".")
    parser.add_argument("--output-dir", default="memory/expanded_sample_multitimeframe_robustness_validation")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_expanded_sample_multitimeframe_validation(args.input_dir, args.output_dir, args.overwrite, args.progress)


if __name__ == "__main__":
    main()
