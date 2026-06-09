"""CleanFull v0.45.6.11-r4 Dynamic Zone Entry Objective Relabeling + MFE/MAE Forensics.

This is not an optimizer and it does not change trading rules.
It fixes the architectural problem: entries must be evaluated against the actual Dynamic Zone Exit objective.

The module builds trade-level objective labels:
- LABEL_TP1_BEFORE_DSL: P(TP1 before DSL) target.
- LABEL_DSL_BEFORE_TP1: entry thesis failed before free-ride target.
- LABEL_MFE_REACHED_1R and MFE_R/MAE_R.
- LABEL_STRUCTURAL_TARGET_REACHABLE: structural liquidity TP2 reachable before time horizon.

It also audits setup geometry:
- range edge vs range middle,
- rejection wick confirmation,
- structural RR,
- breakout risk before entry,
- whether xgb_probability/opportunity proxies actually correlate with TP1-before-DSL.

Real Data Only / Virtual Trader Only / No Real Money Execution.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np
import pandas as pd

from research.dynamic_zone_entry_objective_constants import (
    ATR_PERIOD,
    BREAKOUT_NEAR_EDGE_FRACTION,
    CANONICAL_PREPARED_OHLC_DIR,
    DEFAULT_FORENSIC_LOOKAHEAD_BARS,
    DEFAULT_RANGE_LOOKBACK_BARS,
    DYNAMIC_REQUIRED_FILES,
    EDGE_ZONE_FRACTION,
    FEATURE_COLUMNS_FOR_DIAGNOSTICS,
    FORENSIC_LOOKAHEAD_BARS_BY_TIMEFRAME,
    IMPLEMENTATION_SCOPE,
    MAX_ABS_REASONABLE_TRADE_R,
    MIDDLE_ZONE_HIGH,
    MIDDLE_ZONE_LOW,
    MIN_ATR_FLOOR,
    MIN_OHLC_ENTRY_COVERAGE_PERCENT,
    OHLC_REQUIRED_COLUMNS,
    OUTPUT_FILES,
    PNL_RECONCILIATION_TOLERANCE_POINTS,
    PROFESSIONAL_EXIT_REQUIRED_FILES,
    RANGE_LOOKBACK_BARS_BY_TIMEFRAME,
    REJECTION_WICK_MIN_RATIO,
    RISK_FLOOR_ATR_MULTIPLIER,
    STRUCTURAL_RR_MINIMUM,
    SWING_LOOKBACK_BARS,
    TIMESTAMP_COLUMNS,
    TP1_R_THRESHOLD,
    TP2_MIN_R_THRESHOLD,
    TRADE_REQUIRED_COLUMNS,
    VERSION,
    VOLUME_SPIKE_RATIO,
)


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


def _read_json(path: Path) -> Dict[str, object]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _standardize_timestamp(series: pd.Series) -> pd.Series:
    raw = series.copy()
    if pd.api.types.is_numeric_dtype(raw):
        return pd.to_numeric(raw, errors="coerce").astype("Int64").astype(str).str.replace("<NA>", "", regex=False)
    parsed = pd.to_datetime(raw, errors="coerce", utc=True)
    if parsed.notna().mean() >= 0.80:
        return parsed.astype("int64").astype(str)
    return raw.astype(str).str.replace(r"\.0$", "", regex=True)


def _require_columns(df: pd.DataFrame, cols: Iterable[str], name: str) -> List[str]:
    return [c for c in cols if c not in df.columns]


def _infer_symbol_timeframe(path: Path, df: pd.DataFrame) -> Tuple[str, str]:
    symbol = "UNKNOWN_SYMBOL"
    timeframe = "UNKNOWN_TIMEFRAME"
    if "symbol" in df.columns and not df["symbol"].dropna().empty:
        symbol = str(df["symbol"].dropna().iloc[0])
    if "timeframe" in df.columns and not df["timeframe"].dropna().empty:
        timeframe = str(df["timeframe"].dropna().iloc[0])
    upper_name = path.name.upper().replace("-", "_").replace(".", "_")
    lower_name = path.name.lower().replace("-", "_").replace(".", "_")
    if symbol == "UNKNOWN_SYMBOL":
        for token in upper_name.split("_"):
            if token.endswith("USDT"):
                symbol = token
                break
    if timeframe == "UNKNOWN_TIMEFRAME":
        for tf in ["5m", "15m", "30m", "1h", "4h", "1d"]:
            if f"_{tf}_" in f"_{lower_name}_":
                timeframe = tf
                break
    return symbol, timeframe


def _timestamp_source(df: pd.DataFrame) -> pd.Series:
    for col in TIMESTAMP_COLUMNS:
        if col in df.columns:
            return df[col]
    raise ValueError("OHLC file has no timestamp/open_time/open_time_utc")


def _atr(frame: pd.DataFrame) -> pd.Series:
    high = pd.to_numeric(frame["high"], errors="coerce")
    low = pd.to_numeric(frame["low"], errors="coerce")
    close = pd.to_numeric(frame["close"], errors="coerce")
    prev_close = close.shift(1)
    tr = pd.concat([(high - low).abs(), (high - prev_close).abs(), (low - prev_close).abs()], axis=1).max(axis=1)
    return tr.rolling(ATR_PERIOD, min_periods=1).mean().clip(lower=MIN_ATR_FLOOR)


def _load_one_ohlc(path: Path) -> Tuple[pd.DataFrame, Dict[str, object]]:
    raw = _read_csv(path)
    missing = _require_columns(raw, OHLC_REQUIRED_COLUMNS, str(path))
    symbol, timeframe = _infer_symbol_timeframe(path, raw)
    meta = {
        "file_path": str(path),
        "symbol": symbol,
        "timeframe": timeframe,
        "row_count": int(len(raw)),
        "accepted": False,
        "reject_reason": "",
    }
    if missing:
        meta["reject_reason"] = "MISSING_OHLC_COLUMNS:" + ",".join(missing)
        return pd.DataFrame(), meta
    if symbol == "UNKNOWN_SYMBOL" or timeframe == "UNKNOWN_TIMEFRAME":
        meta["reject_reason"] = "UNKNOWN_SYMBOL_OR_TIMEFRAME"
        return pd.DataFrame(), meta
    out = pd.DataFrame({
        "symbol": symbol,
        "timeframe": timeframe,
        "timestamp": _timestamp_source(raw),
        "open": raw["open"],
        "high": raw["high"],
        "low": raw["low"],
        "close": raw["close"],
        "volume": raw["volume"] if "volume" in raw.columns else 0.0,
    })
    out["timestamp_key"] = _standardize_timestamp(out["timestamp"])
    for col in ["open", "high", "low", "close", "volume"]:
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out = out.dropna(subset=["open", "high", "low", "close"])
    out = out.drop_duplicates(["symbol", "timeframe", "timestamp_key"], keep="last")
    out = out.sort_values("timestamp_key").reset_index(drop=True)
    if len(out) < ATR_PERIOD + 2:
        meta["reject_reason"] = "TOO_FEW_ROWS"
        return pd.DataFrame(), meta
    out["atr"] = _atr(out)
    lookback = int(RANGE_LOOKBACK_BARS_BY_TIMEFRAME.get(timeframe, DEFAULT_RANGE_LOOKBACK_BARS))
    out["range_high"] = out["high"].rolling(lookback, min_periods=2).max().shift(1)
    out["range_low"] = out["low"].rolling(lookback, min_periods=2).min().shift(1)
    out["range_mid"] = (out["range_high"] + out["range_low"]) / 2.0
    out["swing_high"] = out["high"].rolling(SWING_LOOKBACK_BARS, min_periods=2).max().shift(1)
    out["swing_low"] = out["low"].rolling(SWING_LOOKBACK_BARS, min_periods=2).min().shift(1)
    body = (out["close"] - out["open"]).abs().replace(0.0, np.nan)
    total_range = (out["high"] - out["low"]).replace(0.0, np.nan)
    out["lower_wick_ratio"] = ((out[["open", "close"]].min(axis=1) - out["low"]) / total_range).fillna(0.0)
    out["upper_wick_ratio"] = ((out["high"] - out[["open", "close"]].max(axis=1)) / total_range).fillna(0.0)
    out["body_to_range_ratio"] = (body / total_range).fillna(0.0)
    out["volume_ratio"] = (out["volume"] / out["volume"].rolling(lookback, min_periods=2).mean().replace(0.0, np.nan)).fillna(1.0)
    meta.update({
        "accepted": True,
        "min_timestamp": str(out["timestamp"].iloc[0]),
        "max_timestamp": str(out["timestamp"].iloc[-1]),
        "row_count": int(len(out)),
        "reject_reason": "",
    })
    return out, meta


def _load_canonical_ohlc(input_root: Path) -> Tuple[pd.DataFrame, pd.DataFrame]:
    canonical = input_root / CANONICAL_PREPARED_OHLC_DIR
    files = sorted(canonical.glob("expanded_real_binance_public_klines_*_*.csv")) if canonical.exists() else []
    frames: List[pd.DataFrame] = []
    manifest_rows: List[Dict[str, object]] = []
    for file in files:
        frame, meta = _load_one_ohlc(file)
        manifest_rows.append(meta)
        if not frame.empty:
            frames.append(frame)
    candles = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    manifest = pd.DataFrame(manifest_rows)
    return candles, manifest


def _load_dynamic_features(dynamic_input_dir: Path) -> Tuple[pd.DataFrame, Dict[str, object]]:
    paths = {k: dynamic_input_dir / v for k, v in DYNAMIC_REQUIRED_FILES.items()}
    thresholds = _read_csv(paths["thresholds"])
    decisions = _read_csv(paths["decisions"])
    report = _read_json(paths["report"])
    frames = []
    for frame in [thresholds, decisions]:
        if frame.empty or not {"symbol", "timeframe", "timestamp"}.issubset(frame.columns):
            continue
        tmp = frame.copy()
        if "symbol.1" in tmp.columns and "symbol" not in tmp.columns:
            tmp["symbol"] = tmp["symbol.1"]
        if "timeframe.1" in tmp.columns and "timeframe" not in tmp.columns:
            tmp["timeframe"] = tmp["timeframe.1"]
        tmp["symbol"] = tmp["symbol"].astype(str)
        tmp["timeframe"] = tmp["timeframe"].astype(str)
        tmp["entry_timestamp_key"] = _standardize_timestamp(tmp["timestamp"])
        keep = [c for c in [
            "symbol", "timeframe", "entry_timestamp_key", "xgb_probability", "final_dynamic_threshold",
            "professional_dynamic_decision", "source_opportunity_pnl_points", "edge_disable_pnl_points",
            "price_z_score", "current_volatility", "drawdown_penalty", "optimized_confidence_threshold",
            "false_entry_adjustment", "reward_risk_adjustment", "timing_quality_adjustment",
        ] if c in tmp.columns]
        frames.append(tmp[keep].drop_duplicates(["symbol", "timeframe", "entry_timestamp_key"]))
    if not frames:
        return pd.DataFrame(), report
    merged = frames[0]
    for extra in frames[1:]:
        merged = merged.merge(extra, on=["symbol", "timeframe", "entry_timestamp_key"], how="outer", suffixes=("", "_extra"))
        for col in list(merged.columns):
            if col.endswith("_extra"):
                base = col[:-6]
                if base in merged.columns:
                    merged[base] = merged[base].combine_first(merged[col])
                else:
                    merged[base] = merged[col]
                merged = merged.drop(columns=[col])
    for col in [c for c in merged.columns if c not in {"symbol", "timeframe", "entry_timestamp_key", "professional_dynamic_decision"}]:
        merged[col] = pd.to_numeric(merged[col], errors="coerce")
    if "xgb_probability" in merged and "final_dynamic_threshold" in merged:
        merged["dynamic_margin"] = merged["xgb_probability"] - merged["final_dynamic_threshold"]
    return merged, report


def _load_trades(professional_input_dir: Path) -> Tuple[pd.DataFrame, Dict[str, object], List[str]]:
    trades = _read_csv(professional_input_dir / PROFESSIONAL_EXIT_REQUIRED_FILES["trades"])
    report = _read_json(professional_input_dir / PROFESSIONAL_EXIT_REQUIRED_FILES["report"])
    blockers: List[str] = []
    if trades.empty:
        return trades, report, ["NO_DYNAMIC_ZONE_TRADE_LEVEL_FILE"]
    missing = _require_columns(trades, TRADE_REQUIRED_COLUMNS, "dynamic zone trades")
    if missing:
        blockers.append("MISSING_REQUIRED_TRADE_COLUMNS:" + ",".join(missing))
    out = trades.copy()
    out["symbol"] = out["symbol"].astype(str)
    out["timeframe"] = out["timeframe"].astype(str)
    out["entry_timestamp_key"] = _standardize_timestamp(out["entry_timestamp"])
    for col in [
        "entry_price", "stop_loss_price", "tp1_free_ride_target", "tp2_structural_liquidity_target",
        "initial_risk_points", "exit_rr_realized_pnl_points", "exit_rr_realized_pnl_r", "atr_at_entry",
    ]:
        if col not in out.columns:
            out[col] = np.nan
        out[col] = pd.to_numeric(out[col], errors="coerce")
    if "exit_review_action" not in out.columns:
        out["exit_review_action"] = out.get("exit_reason", "UNKNOWN")
    return out, report, blockers


def _direction_sign(side: object) -> int:
    value = str(side).upper()
    return -1 if "SHORT" in value or value == "SELL" else 1


def _row_at_entry(candles: pd.DataFrame, timestamp_key: str) -> Optional[int]:
    matches = candles.index[candles["timestamp_key"].astype(str) == str(timestamp_key)].tolist()
    return int(matches[0]) if matches else None


def _classify_quiet_range_substate(row: pd.Series) -> str:
    state = str(row.get("engine_market_state", ""))
    strategy = str(row.get("selected_strategy", ""))
    if state != "QUIET_RANGE" or "MEAN_REVERSION" not in strategy:
        return "NOT_QUIET_RANGE_MEAN_REVERSION"
    rpos = float(row.get("range_position_score", np.nan))
    rejection = bool(row.get("rejection_confirmation", False))
    breakout = bool(row.get("breakout_risk_before_entry", False))
    if breakout:
        return "QUIET_RANGE_BREAKOUT_RISK"
    if math.isfinite(rpos) and MIDDLE_ZONE_LOW <= rpos <= MIDDLE_ZONE_HIGH:
        return "QUIET_RANGE_MIDDLE_NO_TRADE"
    if math.isfinite(rpos) and rpos <= EDGE_ZONE_FRACTION and rejection:
        return "QUIET_RANGE_EDGE_REJECTION"
    if math.isfinite(rpos) and rpos <= EDGE_ZONE_FRACTION:
        return "QUIET_RANGE_EDGE_NO_REJECTION"
    return "QUIET_RANGE_UNCLEAR_GEOMETRY"


def _compute_trade_objective(trade: pd.Series, candles_group: pd.DataFrame) -> Dict[str, object]:
    entry_idx = _row_at_entry(candles_group, str(trade["entry_timestamp_key"]))
    if entry_idx is None:
        return {"objective_missing_reason": "ENTRY_TIMESTAMP_NOT_FOUND_IN_OHLC", "ohlc_matched": False}
    tf = str(trade["timeframe"])
    lookahead = int(FORENSIC_LOOKAHEAD_BARS_BY_TIMEFRAME.get(tf, DEFAULT_FORENSIC_LOOKAHEAD_BARS))
    end_idx = min(int(candles_group.index.max()), entry_idx + lookahead)
    entry_candle = candles_group.loc[entry_idx]
    future = candles_group.loc[entry_idx + 1:end_idx].copy()
    sign = _direction_sign(trade.get("position_side", "LONG"))
    entry_price = float(trade["entry_price"])
    atr_at_entry = float(trade.get("atr_at_entry", entry_candle.get("atr", MIN_ATR_FLOOR)))
    atr_at_entry = max(MIN_ATR_FLOOR, atr_at_entry)
    raw_risk = float(trade.get("initial_risk_points", np.nan))
    stop_loss = float(trade.get("stop_loss_price", np.nan))
    if not math.isfinite(raw_risk) or raw_risk <= MIN_ATR_FLOOR:
        if math.isfinite(stop_loss):
            raw_risk = abs(entry_price - stop_loss)
        else:
            raw_risk = atr_at_entry * RISK_FLOOR_ATR_MULTIPLIER
    risk = max(MIN_ATR_FLOOR, raw_risk, atr_at_entry * RISK_FLOOR_ATR_MULTIPLIER)
    tp1_price = float(trade.get("tp1_free_ride_target", np.nan))
    tp2_price = float(trade.get("tp2_structural_liquidity_target", np.nan))
    range_high = float(entry_candle.get("range_high", np.nan))
    range_low = float(entry_candle.get("range_low", np.nan))
    range_width = range_high - range_low if math.isfinite(range_high) and math.isfinite(range_low) else np.nan
    if sign > 0:
        range_position = (entry_price - range_low) / range_width if math.isfinite(range_width) and range_width > 0 else np.nan
        distance_to_range_edge_r = (entry_price - range_low) / risk if math.isfinite(range_low) else np.nan
        distance_to_structural_target_r = (tp2_price - entry_price) / risk if math.isfinite(tp2_price) else np.nan
        rejection_confirmation = float(entry_candle.get("lower_wick_ratio", 0.0)) >= REJECTION_WICK_MIN_RATIO
        near_breakout_edge = math.isfinite(range_high) and (range_high - entry_price) / max(range_width, MIN_ATR_FLOOR) <= BREAKOUT_NEAR_EDGE_FRACTION
        against_volume_spike = float(entry_candle.get("volume_ratio", 1.0)) >= VOLUME_SPIKE_RATIO and float(entry_candle.get("close", entry_price)) < float(entry_candle.get("open", entry_price))
    else:
        range_position = (range_high - entry_price) / range_width if math.isfinite(range_width) and range_width > 0 else np.nan
        distance_to_range_edge_r = (range_high - entry_price) / risk if math.isfinite(range_high) else np.nan
        distance_to_structural_target_r = (entry_price - tp2_price) / risk if math.isfinite(tp2_price) else np.nan
        rejection_confirmation = float(entry_candle.get("upper_wick_ratio", 0.0)) >= REJECTION_WICK_MIN_RATIO
        near_breakout_edge = math.isfinite(range_low) and (entry_price - range_low) / max(range_width, MIN_ATR_FLOOR) <= BREAKOUT_NEAR_EDGE_FRACTION
        against_volume_spike = float(entry_candle.get("volume_ratio", 1.0)) >= VOLUME_SPIKE_RATIO and float(entry_candle.get("close", entry_price)) > float(entry_candle.get("open", entry_price))
    structural_rr = distance_to_structural_target_r
    breakout_risk = bool(near_breakout_edge or against_volume_spike)

    mfe_points = 0.0
    mae_points = 0.0
    time_to_tp1: Optional[int] = None
    time_to_dsl: Optional[int] = None
    time_to_tp2: Optional[int] = None
    if future.empty:
        return {
            "ohlc_matched": True,
            "objective_missing_reason": "NO_FORWARD_CANDLES_AFTER_ENTRY",
            "lookahead_bars": lookahead,
            "initial_risk_points_for_objective": risk,
            "atr_at_entry_for_objective": atr_at_entry,
        }

    for offset, (_, c) in enumerate(future.iterrows(), start=1):
        high = float(c["high"])
        low = float(c["low"])
        if sign > 0:
            fav = max(0.0, high - entry_price)
            adv = max(0.0, entry_price - low)
            tp1_hit = math.isfinite(tp1_price) and high >= tp1_price
            tp2_hit = math.isfinite(tp2_price) and high >= tp2_price
            dsl_hit = math.isfinite(stop_loss) and low <= stop_loss
        else:
            fav = max(0.0, entry_price - low)
            adv = max(0.0, high - entry_price)
            tp1_hit = math.isfinite(tp1_price) and low <= tp1_price
            tp2_hit = math.isfinite(tp2_price) and low <= tp2_price
            dsl_hit = math.isfinite(stop_loss) and high >= stop_loss
        mfe_points = max(mfe_points, fav)
        mae_points = max(mae_points, adv)
        if tp1_hit and time_to_tp1 is None:
            time_to_tp1 = offset
        if tp2_hit and time_to_tp2 is None:
            time_to_tp2 = offset
        if dsl_hit and time_to_dsl is None:
            time_to_dsl = offset

    mfe_r = float(mfe_points / risk)
    mae_r = float(mae_points / risk)
    tp1_before_dsl = bool(time_to_tp1 is not None and (time_to_dsl is None or time_to_tp1 < time_to_dsl))
    # Conservative same-candle rule: DSL first when both occur on same candle before TP1.
    dsl_before_tp1 = bool(time_to_dsl is not None and (time_to_tp1 is None or time_to_dsl <= time_to_tp1))
    tp2_after_tp1 = bool(tp1_before_dsl and time_to_tp2 is not None and time_to_tp1 is not None and time_to_tp2 >= time_to_tp1)
    structural_target_reachable = bool(time_to_tp2 is not None)
    structural_rr_ok = bool(math.isfinite(structural_rr) and structural_rr >= STRUCTURAL_RR_MINIMUM)
    label_good = bool(tp1_before_dsl and structural_rr_ok and not breakout_risk and mfe_r >= TP1_R_THRESHOLD)
    return {
        "ohlc_matched": True,
        "objective_missing_reason": "",
        "lookahead_bars": lookahead,
        "initial_risk_points_for_objective": risk,
        "atr_at_entry_for_objective": atr_at_entry,
        "mfe_points": mfe_points,
        "mae_points": mae_points,
        "mfe_r": mfe_r,
        "mae_r": mae_r,
        "time_to_tp1_bars": -1 if time_to_tp1 is None else int(time_to_tp1),
        "time_to_dsl_bars": -1 if time_to_dsl is None else int(time_to_dsl),
        "time_to_tp2_bars": -1 if time_to_tp2 is None else int(time_to_tp2),
        "LABEL_TP1_BEFORE_DSL": tp1_before_dsl,
        "LABEL_DSL_BEFORE_TP1": dsl_before_tp1,
        "LABEL_MFE_REACHED_1R": bool(mfe_r >= TP1_R_THRESHOLD),
        "LABEL_MFE_REACHED_2R": bool(mfe_r >= 2.0),
        "LABEL_MAE_BREAKS_THESIS": dsl_before_tp1,
        "LABEL_TP2_AFTER_TP1": tp2_after_tp1,
        "LABEL_STRUCTURAL_TARGET_REACHABLE": structural_target_reachable,
        "LABEL_GOOD_DYNAMIC_ZONE_ENTRY": label_good,
        "LABEL_BAD_DSL_FIRST_ENTRY": dsl_before_tp1,
        "range_high": range_high,
        "range_low": range_low,
        "range_width": range_width,
        "range_position_score": range_position,
        "distance_to_range_edge_r": distance_to_range_edge_r,
        "distance_to_structural_target_r": distance_to_structural_target_r,
        "structural_rr": structural_rr,
        "structural_rr_ok": structural_rr_ok,
        "rejection_confirmation": rejection_confirmation,
        "breakout_risk_before_entry": breakout_risk,
        "lower_wick_ratio": float(entry_candle.get("lower_wick_ratio", 0.0)),
        "upper_wick_ratio": float(entry_candle.get("upper_wick_ratio", 0.0)),
        "volume_ratio": float(entry_candle.get("volume_ratio", 1.0)),
    }


def _build_objective_dataset(trades: pd.DataFrame, dynamic_features: pd.DataFrame, candles: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame, List[str]]:
    blockers: List[str] = []
    merged = trades.copy()
    if not dynamic_features.empty:
        merged = merged.merge(dynamic_features, on=["symbol", "timeframe", "entry_timestamp_key"], how="left")
    else:
        blockers.append("DYNAMIC_THRESHOLD_FEATURES_NOT_AVAILABLE")
    candle_groups = {key: group.reset_index(drop=True) for key, group in candles.groupby(["symbol", "timeframe"], sort=False)} if not candles.empty else {}
    rows = []
    matched = 0
    for _, trade in merged.iterrows():
        group = candle_groups.get((str(trade["symbol"]), str(trade["timeframe"])))
        if group is None:
            result = {"ohlc_matched": False, "objective_missing_reason": "NO_OHLC_GROUP_FOR_SYMBOL_TIMEFRAME"}
        else:
            result = _compute_trade_objective(trade, group)
        if result.get("ohlc_matched"):
            matched += 1
        rows.append(result)
    obj = pd.concat([merged.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
    obj["quiet_range_substate"] = obj.apply(_classify_quiet_range_substate, axis=1)
    obj["objective_label_version"] = "DYNAMIC_ZONE_TP1_DSL_MFE_MAE_V1"
    obj["target_probability_definition"] = "P(TP1 before DSL)"
    coverage = pd.DataFrame([{
        "trade_count": int(len(obj)),
        "ohlc_matched_count": int(matched),
        "ohlc_missing_count": int(len(obj) - matched),
        "ohlc_entry_coverage_percent": float(matched / len(obj) * 100.0) if len(obj) else 0.0,
    }])
    if len(obj) and float(coverage["ohlc_entry_coverage_percent"].iloc[0]) < MIN_OHLC_ENTRY_COVERAGE_PERCENT:
        blockers.append("OBJECTIVE_OHLC_ENTRY_COVERAGE_BELOW_MINIMUM")
    return obj, coverage, blockers


def _safe_rate(mask: pd.Series) -> float:
    return float(mask.mean() * 100.0) if len(mask) else 0.0


def _aggregate_objective(df: pd.DataFrame, keys: List[str]) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    rows = []
    for key_vals, g in df.groupby(keys, dropna=False):
        if not isinstance(key_vals, tuple):
            key_vals = (key_vals,)
        pnl = pd.to_numeric(g["exit_rr_realized_pnl_points"], errors="coerce").fillna(0.0)
        pnl_r = pd.to_numeric(g["exit_rr_realized_pnl_r"], errors="coerce").fillna(0.0)
        rows.append({
            **dict(zip(keys, key_vals)),
            "trade_count": int(len(g)),
            "net_pnl_points": float(pnl.sum()),
            "net_pnl_r": float(pnl_r.sum()),
            "win_rate_percent": float((pnl > 0).mean() * 100.0) if len(pnl) else 0.0,
            "tp1_before_dsl_rate_percent": _safe_rate(g["LABEL_TP1_BEFORE_DSL"].astype(bool)),
            "dsl_before_tp1_rate_percent": _safe_rate(g["LABEL_DSL_BEFORE_TP1"].astype(bool)),
            "mfe_ge_1r_rate_percent": _safe_rate(g["LABEL_MFE_REACHED_1R"].astype(bool)),
            "structural_target_reachable_rate_percent": _safe_rate(g["LABEL_STRUCTURAL_TARGET_REACHABLE"].astype(bool)),
            "good_dynamic_zone_entry_rate_percent": _safe_rate(g["LABEL_GOOD_DYNAMIC_ZONE_ENTRY"].astype(bool)),
            "avg_mfe_r": float(pd.to_numeric(g["mfe_r"], errors="coerce").mean()),
            "avg_mae_r": float(pd.to_numeric(g["mae_r"], errors="coerce").mean()),
            "avg_structural_rr": float(pd.to_numeric(g["structural_rr"], errors="coerce").mean()),
        })
    return pd.DataFrame(rows).sort_values(["net_pnl_r", "trade_count"], ascending=[True, False])


def _feature_correlations(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    targets = ["LABEL_TP1_BEFORE_DSL", "LABEL_GOOD_DYNAMIC_ZONE_ENTRY", "mfe_r", "mae_r"]
    for feature in FEATURE_COLUMNS_FOR_DIAGNOSTICS:
        if feature not in df.columns:
            continue
        x = pd.to_numeric(df[feature], errors="coerce")
        for target in targets:
            if target not in df.columns:
                continue
            y = df[target].astype(float) if df[target].dtype == bool else pd.to_numeric(df[target], errors="coerce")
            valid = x.notna() & y.notna()
            if valid.sum() < 20 or x[valid].nunique() <= 1 or y[valid].nunique() <= 1:
                corr = np.nan
                rank_corr = np.nan
            else:
                corr = float(x[valid].corr(y[valid], method="pearson"))
                rank_corr = float(x[valid].corr(y[valid], method="spearman"))
            rows.append({
                "feature": feature,
                "target": target,
                "valid_count": int(valid.sum()),
                "pearson_correlation": corr,
                "spearman_correlation": rank_corr,
                "abs_spearman_correlation": abs(rank_corr) if math.isfinite(rank_corr) else np.nan,
            })
    out = pd.DataFrame(rows)
    return out.sort_values("abs_spearman_correlation", ascending=False) if not out.empty else out


def _label_quality(df: pd.DataFrame) -> pd.DataFrame:
    labels = [
        "LABEL_TP1_BEFORE_DSL",
        "LABEL_DSL_BEFORE_TP1",
        "LABEL_MFE_REACHED_1R",
        "LABEL_MFE_REACHED_2R",
        "LABEL_TP2_AFTER_TP1",
        "LABEL_STRUCTURAL_TARGET_REACHABLE",
        "LABEL_GOOD_DYNAMIC_ZONE_ENTRY",
        "LABEL_BAD_DSL_FIRST_ENTRY",
    ]
    rows = []
    for label in labels:
        if label in df.columns:
            rows.append({
                "label": label,
                "positive_count": int(df[label].astype(bool).sum()),
                "positive_rate_percent": _safe_rate(df[label].astype(bool)),
                "negative_count": int((~df[label].astype(bool)).sum()),
            })
    return pd.DataFrame(rows)


def _recommendations(df: pd.DataFrame, corr: pd.DataFrame, substate: pd.DataFrame) -> pd.DataFrame:
    rows: List[Dict[str, object]] = []
    if df.empty:
        return pd.DataFrame()
    tp1_rate = _safe_rate(df["LABEL_TP1_BEFORE_DSL"].astype(bool)) if "LABEL_TP1_BEFORE_DSL" in df else 0.0
    good_rate = _safe_rate(df["LABEL_GOOD_DYNAMIC_ZONE_ENTRY"].astype(bool)) if "LABEL_GOOD_DYNAMIC_ZONE_ENTRY" in df else 0.0
    if tp1_rate < 50.0:
        rows.append({"priority": 1, "recommendation": "RETRAIN_ENTRY_MODEL_ON_LABEL_TP1_BEFORE_DSL", "reason": f"TP1-before-DSL rate is {tp1_rate:.2f}%"})
    if good_rate < 35.0:
        rows.append({"priority": 1, "recommendation": "BUILD_LABEL_GOOD_DYNAMIC_ZONE_ENTRY_AS_PRIMARY_TARGET", "reason": f"Good dynamic-zone entry rate is {good_rate:.2f}%"})
    xgb_rows = corr[(corr["feature"] == "xgb_probability") & (corr["target"] == "LABEL_TP1_BEFORE_DSL")] if not corr.empty else pd.DataFrame()
    if xgb_rows.empty or not math.isfinite(float(xgb_rows["spearman_correlation"].iloc[0])) or abs(float(xgb_rows["spearman_correlation"].iloc[0])) < 0.08:
        rows.append({"priority": 1, "recommendation": "STOP_USING_CURRENT_XGB_PROBABILITY_AS_MAIN_ENTRY_GATE_UNTIL_RELABELED", "reason": "xgb_probability has weak/no measured relationship with TP1-before-DSL"})
    margin_rows = corr[(corr["feature"] == "dynamic_margin") & (corr["target"] == "LABEL_TP1_BEFORE_DSL")] if not corr.empty else pd.DataFrame()
    if margin_rows.empty or not math.isfinite(float(margin_rows["spearman_correlation"].iloc[0])) or abs(float(margin_rows["spearman_correlation"].iloc[0])) < 0.08:
        rows.append({"priority": 2, "recommendation": "REBUILD_DYNAMIC_MARGIN_AS_OBJECTIVE_MARGIN_NOT_GENERIC_THRESHOLD_MARGIN", "reason": "dynamic_margin does not separate TP1-before-DSL well enough"})
    if not substate.empty:
        middle = substate[substate.get("quiet_range_substate", "") == "QUIET_RANGE_MIDDLE_NO_TRADE"]
        if not middle.empty and float(middle["trade_count"].iloc[0]) > 0:
            rows.append({"priority": 1, "recommendation": "ADD_MARKET_SUBSTATE_QUIET_RANGE_MIDDLE_NO_TRADE", "reason": "Mean-reversion entries in range middle must be separated from edge-rejection setups"})
        breakout = substate[substate.get("quiet_range_substate", "") == "QUIET_RANGE_BREAKOUT_RISK"]
        if not breakout.empty and float(breakout["trade_count"].iloc[0]) > 0:
            rows.append({"priority": 1, "recommendation": "ADD_MARKET_SUBSTATE_QUIET_RANGE_BREAKOUT_RISK", "reason": "Range entries exposed to breakout risk need a no-trade or breakout-family route"})
    rows.append({"priority": 0, "recommendation": "NEXT_BUILD_OBJECTIVE_MODEL_DATASET_ONLY_NO_TRADING_RULE_CHANGE", "reason": "Use this dataset to train P(TP1 before DSL), not to optimize PnL directly"})
    return pd.DataFrame(rows).sort_values(["priority", "recommendation"])


def run_dynamic_zone_entry_objective_relabeling(
    professional_input_dir: str | Path,
    dynamic_input_dir: str | Path,
    input_root: str | Path,
    output_dir: str | Path,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, object]:
    professional_input_dir = Path(professional_input_dir)
    dynamic_input_dir = Path(dynamic_input_dir)
    input_root = Path(input_root)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    trades, exit_report, blockers = _load_trades(professional_input_dir)
    dynamic_features, dynamic_report = _load_dynamic_features(dynamic_input_dir)
    candles, ohlc_manifest = _load_canonical_ohlc(input_root)
    dataset, coverage, dataset_blockers = _build_objective_dataset(trades, dynamic_features, candles) if not trades.empty else (pd.DataFrame(), pd.DataFrame(), ["NO_TRADES_FOR_OBJECTIVE_RELABELING"])
    blockers.extend(dataset_blockers)

    if not dataset.empty:
        pnl_points = pd.to_numeric(dataset["exit_rr_realized_pnl_points"], errors="coerce").fillna(0.0)
        pnl_r = pd.to_numeric(dataset["exit_rr_realized_pnl_r"], errors="coerce").fillna(0.0)
        source_pnl = float(exit_report.get("exit_rr_virtual_net_pnl_points", pnl_points.sum()))
        source_r = float(exit_report.get("exit_rr_virtual_net_pnl_r", pnl_r.sum()))
        pnl_diff = float(pnl_points.sum() - source_pnl)
        r_diff = float(pnl_r.sum() - source_r)
        invalid_r = int((pnl_r.abs() > MAX_ABS_REASONABLE_TRADE_R + 1e-9).sum())
        if abs(pnl_diff) > PNL_RECONCILIATION_TOLERANCE_POINTS:
            blockers.append("TRADE_LEVEL_PNL_RECONCILIATION_FAILED")
        if invalid_r:
            blockers.append("OBJECTIVE_DATASET_R_INTEGRITY_FAILED")
    else:
        pnl_points = pd.Series(dtype=float)
        pnl_r = pd.Series(dtype=float)
        source_pnl = 0.0
        source_r = 0.0
        pnl_diff = 0.0
        r_diff = 0.0
        invalid_r = 0

    geometry = _aggregate_objective(dataset, ["symbol", "timeframe", "engine_market_state", "selected_strategy", "quiet_range_substate"]) if not dataset.empty else pd.DataFrame()
    substate = _aggregate_objective(dataset, ["quiet_range_substate"]) if not dataset.empty else pd.DataFrame()
    corr = _feature_correlations(dataset) if not dataset.empty else pd.DataFrame()
    labels = _label_quality(dataset) if not dataset.empty else pd.DataFrame()
    recs = _recommendations(dataset, corr, substate) if not dataset.empty else pd.DataFrame()
    no_trade = geometry.copy()
    if not no_trade.empty:
        no_trade["recommended_review_action"] = "KEEP_FOR_OBJECTIVE_MODEL"
        bad_mask = (no_trade["trade_count"] >= 20) & (no_trade["tp1_before_dsl_rate_percent"] < 45.0)
        no_trade.loc[bad_mask, "recommended_review_action"] = "REVIEW_AS_NO_TRADE_OR_REQUIRES_NEW_SETUP_CONFIRMATION"
        no_trade = no_trade.sort_values(["recommended_review_action", "tp1_before_dsl_rate_percent", "net_pnl_r"], ascending=[False, True, True])

    # Outputs
    dataset.to_csv(output_dir / OUTPUT_FILES["objective_dataset"], index=False)
    dataset.to_csv(output_dir / OUTPUT_FILES["mfe_mae_by_trade"], index=False)
    geometry.to_csv(output_dir / OUTPUT_FILES["setup_geometry_attribution"], index=False)
    substate.to_csv(output_dir / OUTPUT_FILES["market_state_substate_diagnostics"], index=False)
    corr.to_csv(output_dir / OUTPUT_FILES["feature_signal_correlation"], index=False)
    labels.to_csv(output_dir / OUTPUT_FILES["objective_label_quality"], index=False)
    recs.to_csv(output_dir / OUTPUT_FILES["target_recommendations"], index=False)
    no_trade.to_csv(output_dir / OUTPUT_FILES["no_trade_reason_attribution"], index=False)
    ohlc_manifest.to_csv(output_dir / OUTPUT_FILES["ohlc_coverage_manifest"], index=False)

    tp1_rate = _safe_rate(dataset["LABEL_TP1_BEFORE_DSL"].astype(bool)) if "LABEL_TP1_BEFORE_DSL" in dataset else 0.0
    dsl_rate = _safe_rate(dataset["LABEL_DSL_BEFORE_TP1"].astype(bool)) if "LABEL_DSL_BEFORE_TP1" in dataset else 0.0
    mfe1_rate = _safe_rate(dataset["LABEL_MFE_REACHED_1R"].astype(bool)) if "LABEL_MFE_REACHED_1R" in dataset else 0.0
    good_rate = _safe_rate(dataset["LABEL_GOOD_DYNAMIC_ZONE_ENTRY"].astype(bool)) if "LABEL_GOOD_DYNAMIC_ZONE_ENTRY" in dataset else 0.0
    structural_rate = _safe_rate(dataset["LABEL_STRUCTURAL_TARGET_REACHABLE"].astype(bool)) if "LABEL_STRUCTURAL_TARGET_REACHABLE" in dataset else 0.0
    coverage_percent = float(coverage["ohlc_entry_coverage_percent"].iloc[0]) if not coverage.empty else 0.0
    weakest_corr = None
    xgb_tp1_corr = np.nan
    margin_tp1_corr = np.nan
    opp_mfe_corr = np.nan
    if not corr.empty:
        def _corr(feature: str, target: str) -> float:
            row = corr[(corr["feature"] == feature) & (corr["target"] == target)]
            return float(row["spearman_correlation"].iloc[0]) if not row.empty and pd.notna(row["spearman_correlation"].iloc[0]) else np.nan
        xgb_tp1_corr = _corr("xgb_probability", "LABEL_TP1_BEFORE_DSL")
        margin_tp1_corr = _corr("dynamic_margin", "LABEL_TP1_BEFORE_DSL")
        opp_mfe_corr = _corr("source_opportunity_pnl_points", "mfe_r")
        weakest_corr = corr.sort_values("abs_spearman_correlation", ascending=True).head(1).to_dict("records")

    decision = "DYNAMIC_ZONE_ENTRY_OBJECTIVE_RELABELING_READY_FOR_OBJECTIVE_MODEL_REBUILD" if not blockers else "DYNAMIC_ZONE_ENTRY_OBJECTIVE_RELABELING_HELD_FOR_DATA_INTEGRITY_REPAIR"
    report = {
        "dynamic_zone_entry_objective_status": "DYNAMIC_ZONE_ENTRY_OBJECTIVE_RELABELING_COMPLETED",
        "dynamic_zone_entry_objective_decision": decision,
        "version": VERSION,
        "implementation_scope": IMPLEMENTATION_SCOPE,
        "real_data_only": True,
        "virtual_trader_only": True,
        "real_money_execution_enabled": False,
        "real_order_request_created": False,
        "live_trading_enabled": False,
        "network_used": False,
        "entry_objective_redefined": True,
        "primary_target_definition": "P(TP1 before DSL)",
        "primary_label": "LABEL_TP1_BEFORE_DSL",
        "secondary_labels": ["LABEL_DSL_BEFORE_TP1", "LABEL_MFE_REACHED_1R", "LABEL_STRUCTURAL_TARGET_REACHABLE", "LABEL_GOOD_DYNAMIC_ZONE_ENTRY"],
        "trade_level_record_count": int(len(dataset)),
        "ohlc_entry_coverage_percent": coverage_percent,
        "pnl_integrity_passed": bool(abs(pnl_diff) <= PNL_RECONCILIATION_TOLERANCE_POINTS),
        "r_integrity_passed": bool(invalid_r == 0),
        "trade_level_pnl_sum_points": float(pnl_points.sum()) if len(pnl_points) else 0.0,
        "trade_level_pnl_sum_r": float(pnl_r.sum()) if len(pnl_r) else 0.0,
        "source_report_pnl_points": source_pnl,
        "source_report_pnl_r": source_r,
        "pnl_reconciliation_difference_points": pnl_diff,
        "r_reconciliation_difference": r_diff,
        "invalid_r_count": invalid_r,
        "tp1_before_dsl_rate_percent": tp1_rate,
        "dsl_before_tp1_rate_percent": dsl_rate,
        "mfe_reached_1r_rate_percent": mfe1_rate,
        "structural_target_reachable_rate_percent": structural_rate,
        "good_dynamic_zone_entry_rate_percent": good_rate,
        "avg_mfe_r": float(pd.to_numeric(dataset.get("mfe_r", pd.Series(dtype=float)), errors="coerce").mean()) if not dataset.empty else 0.0,
        "avg_mae_r": float(pd.to_numeric(dataset.get("mae_r", pd.Series(dtype=float)), errors="coerce").mean()) if not dataset.empty else 0.0,
        "xgb_probability_spearman_to_tp1_before_dsl": None if not math.isfinite(xgb_tp1_corr) else xgb_tp1_corr,
        "dynamic_margin_spearman_to_tp1_before_dsl": None if not math.isfinite(margin_tp1_corr) else margin_tp1_corr,
        "opportunity_proxy_spearman_to_mfe_r": None if not math.isfinite(opp_mfe_corr) else opp_mfe_corr,
        "market_substates_created": ["QUIET_RANGE_EDGE_REJECTION", "QUIET_RANGE_MIDDLE_NO_TRADE", "QUIET_RANGE_BREAKOUT_RISK"],
        "recommendation_count": int(len(recs)),
        "top_recommendations": recs.head(8).to_dict("records") if not recs.empty else [],
        "blocker_summary": sorted(set(blockers)),
        "output_files": {k: str(output_dir / v) for k, v in OUTPUT_FILES.items() if k != "report"},
    }
    (output_dir / OUTPUT_FILES["report"]).write_text(json.dumps(report, indent=2), encoding="utf-8")
    if progress:
        for key in [
            "dynamic_zone_entry_objective_status", "dynamic_zone_entry_objective_decision", "trade_level_record_count",
            "ohlc_entry_coverage_percent", "pnl_integrity_passed", "r_integrity_passed", "tp1_before_dsl_rate_percent",
            "dsl_before_tp1_rate_percent", "mfe_reached_1r_rate_percent", "structural_target_reachable_rate_percent",
            "good_dynamic_zone_entry_rate_percent", "xgb_probability_spearman_to_tp1_before_dsl",
            "dynamic_margin_spearman_to_tp1_before_dsl", "opportunity_proxy_spearman_to_mfe_r", "recommendation_count", "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run CleanFull v0.45.6.11-r4 Dynamic Zone Entry Objective Relabeling + MFE/MAE Forensics")
    parser.add_argument("--professional-input-dir", required=True)
    parser.add_argument("--dynamic-input-dir", required=True)
    parser.add_argument("--input-root", default=".")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_dynamic_zone_entry_objective_relabeling(
        professional_input_dir=args.professional_input_dir,
        dynamic_input_dir=args.dynamic_input_dir,
        input_root=args.input_root,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
