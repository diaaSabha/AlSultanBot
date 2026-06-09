"""MFE/MAE Opportunity Scorer + Dynamic Zone Entry Quality Engine.

This module implements the requested professional Opportunity Score architecture exactly at the
candle/volume-profile research layer:

1. Normalize historical price path quality using TP1 and DSL distances:
   MFE_Ratio = favorable_move / TP1_distance
   MAE_Ratio = adverse_move / DSL_distance
2. Efficiency_Score = MFE_Ratio / (MAE_Ratio + epsilon)
3. Predictive OpScore before entry:
   OpScore = (W1 * AI_Prob) * (W2 * historical_mu_mfe/mu_mae) * (1 - Volatility_Penalty)
   normalized to 0..100
4. Execution Matrix:
   > 85  = SNIPER_SETUP, 100% virtual size, TP1 expansion allowed
   50-85 = STANDARD_SETUP, 50% virtual size, strict DSL
   < 50  = TRASH_SETUP, virtual veto

No live trading, no real orders, no network, no API/private/order endpoints.
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np
import pandas as pd

from research.dynamic_zone_opportunity_scorer_constants import (
    VERSION,
    IMPLEMENTATION_SCOPE,
    REAL_DATA_ONLY,
    VIRTUAL_TRADER_ONLY,
    REAL_MONEY_EXECUTION_ENABLED,
    REAL_ORDER_REQUEST_CREATED,
    LIVE_TRADING_ENABLED,
    API_KEY_REQUIRED,
    PRIVATE_ENDPOINT_USED,
    ORDER_ENDPOINT_USED,
    NETWORK_USED,
    EPSILON,
    W_AI_PROBABILITY,
    W_HISTORICAL_EFFICIENCY,
    NORMALIZATION_DIVISOR,
    SNIPER_THRESHOLD,
    STANDARD_THRESHOLD,
    SNIPER_POSITION_SIZE,
    STANDARD_POSITION_SIZE,
    TRASH_POSITION_SIZE,
    SNIPER_TP1_EXPANSION_MULTIPLIER,
    STANDARD_DSL_STRICTNESS_MULTIPLIER,
    ATR_PERIOD,
    ROLLING_SIGMA_PERIOD,
    MIN_ATR_FLOOR,
    RISK_FLOOR_ATR_MULTIPLIER,
    TP1_R_TARGET,
    MARKET_STATE_K,
    AVOID_TRADING_STATES,
    SWING_LOOKBACK_BY_TIMEFRAME,
    DEFAULT_SWING_LOOKBACK,
    MAX_HOLDING_BARS_BY_TIMEFRAME,
    DEFAULT_MAX_HOLDING_BARS,
    VOLUME_PROFILE_LOOKBACK_BY_TIMEFRAME,
    DEFAULT_VOLUME_PROFILE_LOOKBACK,
    RANGE_EDGE_LONG_MAX_POSITION,
    RANGE_EDGE_SHORT_MIN_POSITION,
    BREAKOUT_RISK_VOLUME_Z,
    WICK_REJECTION_MIN_RATIO,
    HIGH_VOLATILITY_PERCENTILE,
    MAX_VOLATILITY_PENALTY,
    DSL_COMPRESSION_RISK_THRESHOLD,
    MIN_HISTORY_FOR_GROUP_PROFILE,
    MIN_PROFILE_TRADE_COUNT_FOR_DECISION,
    REPORT_FILENAME,
    HISTORICAL_EFFICIENCY_FILENAME,
    PROFILE_MARKET_STATE_FILENAME,
    PROFILE_STRATEGY_FILENAME,
    PROFILE_SYMBOL_TIMEFRAME_FILENAME,
    PROFILE_DYNAMIC_ZONE_SUBSTATE_FILENAME,
    PREDICTIVE_SCORE_FILENAME,
    EXECUTION_MATRIX_FILENAME,
    FEATURE_TRUTH_FILENAME,
)


def _safe_timestamp(series: pd.Series) -> pd.Series:
    out = pd.to_datetime(series, errors="coerce", utc=True)
    return out.dt.tz_convert(None)


def _num(series: pd.Series | float | int, default: float = 0.0, index: Optional[pd.Index] = None) -> pd.Series:
    if isinstance(series, pd.Series):
        return pd.to_numeric(series, errors="coerce").fillna(default)
    if index is None:
        raise ValueError("index is required when building numeric default series")
    return pd.Series(default, index=index, dtype=float)


def _as_float(value, default: float = 0.0) -> float:
    try:
        if value is None or pd.isna(value):
            return default
        return float(value)
    except Exception:
        return default


def _lookback(mapping: Dict[str, int], timeframe: str, default: int) -> int:
    return int(mapping.get(str(timeframe), default))


def _timeframe_max_holding(timeframe: str) -> int:
    return int(MAX_HOLDING_BARS_BY_TIMEFRAME.get(str(timeframe), DEFAULT_MAX_HOLDING_BARS))


def _infer_side(row: pd.Series) -> str:
    side = str(row.get("position_side", "")).upper()
    if side in {"LONG", "SHORT"}:
        return side
    strategy = str(row.get("selected_strategy", "")).upper()
    state = str(row.get("engine_market_state", "")).upper()
    if "SHORT" in strategy or "BEAR" in strategy or "SELL" in strategy or state.endswith("BEAR"):
        return "SHORT"
    return "LONG"


def _compute_atr(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    for col in ["open", "high", "low", "close", "volume"]:
        out[col] = pd.to_numeric(out[col], errors="coerce")
    prev_close = out["close"].shift(1)
    tr = pd.concat([
        out["high"] - out["low"],
        (out["high"] - prev_close).abs(),
        (out["low"] - prev_close).abs(),
    ], axis=1).max(axis=1)
    out["atr"] = tr.rolling(ATR_PERIOD, min_periods=3).mean().ffill().bfill().clip(lower=MIN_ATR_FLOOR)
    out["rolling_sigma"] = out["close"].pct_change().rolling(ROLLING_SIGMA_PERIOD, min_periods=3).std().ffill().bfill().fillna(0.0)
    vol_mean = out["volume"].rolling(ROLLING_SIGMA_PERIOD, min_periods=3).mean()
    vol_std = out["volume"].rolling(ROLLING_SIGMA_PERIOD, min_periods=3).std().replace(0, np.nan)
    out["volume_z"] = ((out["volume"] - vol_mean) / vol_std).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    out["wick_ratio_lower"] = ((out[["open", "close"]].min(axis=1) - out["low"]) / (out["high"] - out["low"]).replace(0, np.nan)).fillna(0.0)
    out["wick_ratio_upper"] = ((out["high"] - out[["open", "close"]].max(axis=1)) / (out["high"] - out["low"]).replace(0, np.nan)).fillna(0.0)
    return out


def _discover_ohlc_files(input_root: Path) -> List[Path]:
    preferred = input_root / "memory" / "expanded_replay_coverage_validation" / "prepared_real_data_sample"
    files: List[Path] = []
    if preferred.exists():
        files.extend(sorted(preferred.glob("expanded_real_binance_public_klines_*_*.csv")))
    if not files:
        patterns = ["**/*klines*15m*.csv", "**/*klines*1h*.csv", "**/*klines*5m*.csv", "**/*klines*30m*.csv", "**/*klines*4h*.csv"]
        for pat in patterns:
            files.extend(sorted(input_root.glob(pat)))
    blocked = {"professional_exit_rr_review", "dynamic_zone_entry_objective_relabeling", "mfe_mae_opportunity_scorer"}
    clean = []
    for f in files:
        if any(part in blocked for part in f.parts):
            continue
        clean.append(f)
    return sorted(set(clean))


def _load_ohlc_map(input_root: Path) -> Tuple[Dict[Tuple[str, str], pd.DataFrame], int]:
    mapping: Dict[Tuple[str, str], pd.DataFrame] = {}
    for file in _discover_ohlc_files(input_root):
        try:
            df = pd.read_csv(file)
        except Exception:
            continue
        required = {"symbol", "timeframe", "open_time", "open", "high", "low", "close", "volume"}
        if not required.issubset(set(df.columns)):
            continue
        symbol = str(df["symbol"].dropna().astype(str).iloc[0]).upper() if not df.empty else "UNKNOWN"
        timeframe = str(df["timeframe"].dropna().astype(str).iloc[0]) if not df.empty else "UNKNOWN"
        if symbol == "UNKNOWN" or timeframe == "UNKNOWN":
            continue
        df = df.copy()
        df["timestamp"] = _safe_timestamp(df["open_time"])
        df = df.dropna(subset=["timestamp"]).sort_values("timestamp").drop_duplicates("timestamp")
        df = _compute_atr(df)
        mapping[(symbol, timeframe)] = df.reset_index(drop=True)
    return mapping, len(mapping)


def _load_dynamic_entries(dynamic_input_dir: Path) -> pd.DataFrame:
    candidates = [
        dynamic_input_dir / "professional_dynamic_threshold_decisions.csv",
        dynamic_input_dir / "professional_dynamic_thresholds.csv",
    ]
    chosen = None
    for c in candidates:
        if c.exists():
            chosen = c
            break
    if chosen is None:
        raise FileNotFoundError(f"No dynamic threshold input CSV found in {dynamic_input_dir}")
    df = pd.read_csv(chosen)
    if "timestamp" not in df.columns:
        raise ValueError("dynamic threshold input requires timestamp")
    if "symbol.1" in df.columns and "symbol" not in df.columns:
        df["symbol"] = df["symbol.1"]
    if "timeframe.1" in df.columns and "timeframe" not in df.columns:
        df["timeframe"] = df["timeframe.1"]
    if "symbol.1" in df.columns:
        df["symbol"] = df["symbol"].fillna(df["symbol.1"])
    if "timeframe.1" in df.columns:
        df["timeframe"] = df["timeframe"].fillna(df["timeframe.1"])
    df["timestamp"] = _safe_timestamp(df["timestamp"])
    df = df.dropna(subset=["timestamp", "symbol", "timeframe"]).copy()
    df["symbol"] = df["symbol"].astype(str).str.upper()
    df["timeframe"] = df["timeframe"].astype(str)
    if "entry_id" not in df.columns:
        df["entry_id"] = np.arange(len(df), dtype=int)
    for col, default in [
        ("xgb_probability", 0.50),
        ("final_dynamic_threshold", 0.50),
        ("source_opportunity_pnl_points", 0.0),
        ("edge_disable_pnl_points", 0.0),
    ]:
        if col not in df.columns:
            df[col] = default
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(default)
    if "engine_market_state" not in df.columns:
        df["engine_market_state"] = "UNKNOWN_STATE"
    if "selected_strategy" not in df.columns:
        df["selected_strategy"] = "UNKNOWN_STRATEGY"
    return df.sort_values("timestamp").reset_index(drop=True)


@dataclass
class HistoricalEfficiencyDB:
    profiles: pd.DataFrame
    eps: float = EPSILON

    def _match_profile(self, row: pd.Series) -> Optional[pd.Series]:
        keys = [
            ("engine_market_state", row.get("engine_market_state")),
            ("selected_strategy", row.get("selected_strategy")),
            ("symbol", row.get("symbol")),
            ("timeframe", row.get("timeframe")),
            ("position_side", row.get("position_side")),
            ("dynamic_zone_substate", row.get("dynamic_zone_substate")),
        ]
        if self.profiles.empty:
            return None
        mask = pd.Series(True, index=self.profiles.index)
        for col, val in keys:
            if col in self.profiles.columns:
                mask &= self.profiles[col].astype(str).eq(str(val))
        exact = self.profiles[mask]
        if not exact.empty:
            return exact.sort_values("historical_trade_count", ascending=False).iloc[0]
        # back off to market_state + strategy + timeframe
        mask = pd.Series(True, index=self.profiles.index)
        for col in ["engine_market_state", "selected_strategy", "timeframe"]:
            if col in self.profiles.columns:
                mask &= self.profiles[col].astype(str).eq(str(row.get(col)))
        backoff = self.profiles[mask]
        if not backoff.empty:
            return backoff.sort_values("historical_trade_count", ascending=False).iloc[0]
        return self.profiles.sort_values("historical_trade_count", ascending=False).iloc[0]

    def get_avg_mfe(self, current_market_state: str, row: Optional[pd.Series] = None) -> float:
        if row is not None:
            prof = self._match_profile(row)
            if prof is not None:
                return float(prof.get("mu_mfe_ratio", 0.0))
        subset = self.profiles[self.profiles.get("engine_market_state", pd.Series(dtype=str)).astype(str).eq(str(current_market_state))]
        if subset.empty:
            return float(self.profiles["mu_mfe_ratio"].mean()) if not self.profiles.empty else 0.0
        return float(subset["mu_mfe_ratio"].mean())

    def get_avg_mae(self, current_market_state: str, row: Optional[pd.Series] = None) -> float:
        if row is not None:
            prof = self._match_profile(row)
            if prof is not None:
                return float(prof.get("mu_mae_ratio", 0.0))
        subset = self.profiles[self.profiles.get("engine_market_state", pd.Series(dtype=str)).astype(str).eq(str(current_market_state))]
        if subset.empty:
            return float(self.profiles["mu_mae_ratio"].mean()) if not self.profiles.empty else 0.0
        return float(subset["mu_mae_ratio"].mean())


class OpportunityScorer:
    """MFE/MAE-based opportunity scoring class requested by the user."""

    def __init__(self, eps: float = EPSILON):
        self.eps = eps

    def calculate_historical_efficiency(self, entry, max_high, min_low, tp1, dsl, is_long: bool = True):
        """Calculate historical trade efficiency for model training.

        For LONG:
            MFE_Ratio = (Max_Price_Reached - Entry_Price) / (TP1 - Entry_Price)
            MAE_Ratio = (Entry_Price - Min_Price_Reached) / (Entry_Price - DSL)
        For SHORT the favorable/adverse directions are reversed.
        """
        entry = float(entry)
        max_high = float(max_high)
        min_low = float(min_low)
        tp1 = float(tp1)
        dsl = float(dsl)
        if is_long:
            mfe = max_high - entry
            mae = entry - min_low
            tp_dist = tp1 - entry
            sl_dist = entry - dsl
        else:
            mfe = entry - min_low
            mae = max_high - entry
            tp_dist = entry - tp1
            sl_dist = dsl - entry
        mfe_ratio = mfe / tp_dist if tp_dist > 0 else 0.0
        mae_ratio = mae / sl_dist if sl_dist > 0 else 0.0
        e_score = mfe_ratio / (mae_ratio + self.eps)
        return float(mfe_ratio), float(mae_ratio), float(e_score)

    def predict_opportunity_score(self, ai_prob, current_market_state, historical_db: HistoricalEfficiencyDB, row: Optional[pd.Series] = None, volatility_penalty: float = 0.0):
        """Predict current opportunity score, normalized from 0 to 100."""
        ai_prob = min(max(float(ai_prob), 0.0), 1.0)
        mu_mfe_ratio = historical_db.get_avg_mfe(current_market_state, row=row)
        mu_mae_ratio = historical_db.get_avg_mae(current_market_state, row=row)
        expected_e_score = mu_mfe_ratio / (mu_mae_ratio + self.eps)
        base_score = (W_AI_PROBABILITY * ai_prob) * (W_HISTORICAL_EFFICIENCY * expected_e_score) * (1.0 - min(max(float(volatility_penalty), 0.0), MAX_VOLATILITY_PENALTY))
        normalized_score = min(max((base_score / NORMALIZATION_DIVISOR) * 100.0, 0.0), 100.0)
        return float(normalized_score)


def _nearest_index(frame: pd.DataFrame, ts: pd.Timestamp) -> Optional[int]:
    if frame.empty:
        return None
    pos = frame["timestamp"].searchsorted(ts, side="left")
    if pos >= len(frame):
        return None
    return int(pos)


def _entry_context(row: pd.Series, frame: pd.DataFrame, entry_idx: int) -> Dict[str, float | str | bool]:
    timeframe = str(row.get("timeframe"))
    side = _infer_side(row)
    entry_candle = frame.iloc[entry_idx]
    entry_price = _as_float(row.get("close"), _as_float(entry_candle.get("close")))
    atr = max(_as_float(entry_candle.get("atr"), MIN_ATR_FLOOR), MIN_ATR_FLOOR)
    state = str(row.get("engine_market_state", "UNKNOWN_STATE"))
    k = float(MARKET_STATE_K.get(state, 1.5))
    swing_lookback = _lookback(SWING_LOOKBACK_BY_TIMEFRAME, timeframe, DEFAULT_SWING_LOOKBACK)
    start = max(0, entry_idx - swing_lookback)
    hist = frame.iloc[start:entry_idx + 1]
    swing_low = _as_float(hist["low"].min(), entry_price - atr)
    swing_high = _as_float(hist["high"].max(), entry_price + atr)
    risk_floor = max(atr * RISK_FLOOR_ATR_MULTIPLIER, MIN_ATR_FLOOR)
    if side == "LONG":
        dsl = min(entry_price - risk_floor, swing_low - k * atr)
        risk = max(entry_price - dsl, risk_floor)
        tp1 = entry_price + TP1_R_TARGET * risk
    else:
        dsl = max(entry_price + risk_floor, swing_high + k * atr)
        risk = max(dsl - entry_price, risk_floor)
        tp1 = entry_price - TP1_R_TARGET * risk
    # Range geometry from rolling high/low, not symbol-delete logic.
    range_lookback = _lookback(VOLUME_PROFILE_LOOKBACK_BY_TIMEFRAME, timeframe, DEFAULT_VOLUME_PROFILE_LOOKBACK)
    rstart = max(0, entry_idx - range_lookback)
    rhist = frame.iloc[rstart:entry_idx + 1]
    range_high = _as_float(rhist["high"].max(), entry_price + atr)
    range_low = _as_float(rhist["low"].min(), entry_price - atr)
    width = max(range_high - range_low, risk_floor)
    range_position = (entry_price - range_low) / width
    if side == "SHORT":
        range_edge_distance = max(0.0, RANGE_EDGE_SHORT_MIN_POSITION - range_position)
    else:
        range_edge_distance = max(0.0, range_position - RANGE_EDGE_LONG_MAX_POSITION)
    if state == "QUIET_RANGE" and ((side == "LONG" and range_position <= RANGE_EDGE_LONG_MAX_POSITION) or (side == "SHORT" and range_position >= RANGE_EDGE_SHORT_MIN_POSITION)):
        edge = True
    elif state == "QUIET_RANGE":
        edge = False
    else:
        edge = True
    lower_wick = _as_float(entry_candle.get("wick_ratio_lower"), 0.0)
    upper_wick = _as_float(entry_candle.get("wick_ratio_upper"), 0.0)
    rejection = bool((side == "LONG" and lower_wick >= WICK_REJECTION_MIN_RATIO) or (side == "SHORT" and upper_wick >= WICK_REJECTION_MIN_RATIO))
    breakout_risk = bool(_as_float(entry_candle.get("volume_z"), 0.0) >= BREAKOUT_RISK_VOLUME_Z and state == "QUIET_RANGE")
    if state == "QUIET_RANGE" and breakout_risk:
        substate = "QUIET_RANGE_BREAKOUT_RISK"
    elif state == "QUIET_RANGE" and edge and rejection:
        substate = "QUIET_RANGE_EDGE_REJECTION"
    elif state == "QUIET_RANGE" and edge:
        substate = "QUIET_RANGE_EDGE_NO_REJECTION"
    elif state == "QUIET_RANGE":
        substate = "QUIET_RANGE_MIDDLE_NO_TRADE"
    else:
        substate = state
    # DSL compression penalty: if risk is small relative to ATR, MAE danger is higher.
    risk_atr = risk / atr
    return {
        "position_side": side,
        "entry_price": entry_price,
        "atr_at_entry": atr,
        "dsl_price": dsl,
        "tp1_price": tp1,
        "tp1_distance": abs(tp1 - entry_price),
        "dsl_distance": risk,
        "risk_atr": risk_atr,
        "range_high": range_high,
        "range_low": range_low,
        "range_width": width,
        "range_position_score": float(range_position),
        "distance_to_range_edge_r": float(range_edge_distance * width / risk),
        "rejection_confirmation": rejection,
        "breakout_risk_before_entry": breakout_risk,
        "dynamic_zone_substate": substate,
    }


def _scan_future_path(row: pd.Series, frame: pd.DataFrame, entry_idx: int, context: Dict[str, float | str | bool]) -> Dict[str, float | int | bool]:
    timeframe = str(row.get("timeframe"))
    side = str(context["position_side"])
    entry = float(context["entry_price"])
    tp1 = float(context["tp1_price"])
    dsl = float(context["dsl_price"])
    max_bars = _timeframe_max_holding(timeframe)
    scan = frame.iloc[entry_idx + 1:min(len(frame), entry_idx + max_bars + 1)]
    if scan.empty:
        return {
            "max_high_reached": entry,
            "min_low_reached": entry,
            "time_to_tp1_bars": None,
            "time_to_dsl_bars": None,
            "tp1_hit": False,
            "dsl_hit": False,
            "tp1_before_dsl": False,
            "dsl_before_tp1": False,
            "mfe_raw": 0.0,
            "mae_raw": 0.0,
        }
    max_high = float(scan["high"].max())
    min_low = float(scan["low"].min())
    tp1_hit_bar = None
    dsl_hit_bar = None
    for i, (_, candle) in enumerate(scan.iterrows(), start=1):
        high = _as_float(candle.get("high"))
        low = _as_float(candle.get("low"))
        if side == "LONG":
            tp_hit = high >= tp1
            sl_hit = low <= dsl
        else:
            tp_hit = low <= tp1
            sl_hit = high >= dsl
        # conservative same-candle rule: DSL first if both happen in same candle.
        if sl_hit and dsl_hit_bar is None:
            dsl_hit_bar = i
        if tp_hit and tp1_hit_bar is None and not sl_hit:
            tp1_hit_bar = i
        elif tp_hit and tp1_hit_bar is None and sl_hit:
            # same candle, DSL first; TP1 is not considered before DSL.
            tp1_hit_bar = i
        if tp1_hit_bar is not None and dsl_hit_bar is not None:
            break
    if side == "LONG":
        mfe_raw = max_high - entry
        mae_raw = entry - min_low
    else:
        mfe_raw = entry - min_low
        mae_raw = max_high - entry
    tp1_before_dsl = bool(tp1_hit_bar is not None and (dsl_hit_bar is None or tp1_hit_bar < dsl_hit_bar))
    dsl_before_tp1 = bool(dsl_hit_bar is not None and (tp1_hit_bar is None or dsl_hit_bar <= tp1_hit_bar))
    return {
        "max_high_reached": max_high,
        "min_low_reached": min_low,
        "time_to_tp1_bars": tp1_hit_bar,
        "time_to_dsl_bars": dsl_hit_bar,
        "tp1_hit": tp1_hit_bar is not None,
        "dsl_hit": dsl_hit_bar is not None,
        "tp1_before_dsl": tp1_before_dsl,
        "dsl_before_tp1": dsl_before_tp1,
        "mfe_raw": float(mfe_raw),
        "mae_raw": float(mae_raw),
    }


def _volatility_penalty(atr: float, risk: float, group_atr_median: float, rolling_sigma: float) -> float:
    atr = max(float(atr), MIN_ATR_FLOOR)
    group_atr_median = max(float(group_atr_median), MIN_ATR_FLOOR)
    vol_ratio = atr / group_atr_median
    high_vol_penalty = max(0.0, min(MAX_VOLATILITY_PENALTY, (vol_ratio - 1.0) * 0.20))
    compression_penalty = 0.0
    risk_atr = risk / atr
    if risk_atr < DSL_COMPRESSION_RISK_THRESHOLD:
        compression_penalty = min(MAX_VOLATILITY_PENALTY, (DSL_COMPRESSION_RISK_THRESHOLD - risk_atr) * 0.35)
    sigma_penalty = min(MAX_VOLATILITY_PENALTY, max(0.0, rolling_sigma * 10.0))
    return float(min(MAX_VOLATILITY_PENALTY, high_vol_penalty + compression_penalty + sigma_penalty))


def _build_efficiency_dataset(dynamic: pd.DataFrame, ohlc_map: Dict[Tuple[str, str], pd.DataFrame], progress: bool = False) -> Tuple[pd.DataFrame, int, int]:
    scorer = OpportunityScorer(EPSILON)
    rows = []
    matched = 0
    missing = 0
    for idx, row in dynamic.iterrows():
        key = (str(row.get("symbol")).upper(), str(row.get("timeframe")))
        frame = ohlc_map.get(key)
        if frame is None:
            missing += 1
            continue
        entry_idx = _nearest_index(frame, row["timestamp"])
        if entry_idx is None:
            missing += 1
            continue
        matched += 1
        context = _entry_context(row, frame, entry_idx)
        scan = _scan_future_path(row, frame, entry_idx, context)
        mfe_ratio, mae_ratio, efficiency_score = scorer.calculate_historical_efficiency(
            context["entry_price"],
            scan["max_high_reached"],
            scan["min_low_reached"],
            context["tp1_price"],
            context["dsl_price"],
            is_long=(context["position_side"] == "LONG"),
        )
        atr_median = float(frame["atr"].median()) if "atr" in frame.columns else float(context["atr_at_entry"])
        entry_candle = frame.iloc[entry_idx]
        vol_pen = _volatility_penalty(
            float(context["atr_at_entry"]),
            float(context["dsl_distance"]),
            atr_median,
            _as_float(entry_candle.get("rolling_sigma"), 0.0),
        )
        ai_prob = _as_float(row.get("xgb_probability"), 0.50)
        dyn_threshold = _as_float(row.get("final_dynamic_threshold"), 0.50)
        out = {
            "entry_id": row.get("entry_id"),
            "symbol": key[0],
            "timeframe": key[1],
            "timestamp": str(row.get("timestamp")),
            "engine_market_state": row.get("engine_market_state"),
            "selected_strategy": row.get("selected_strategy"),
            "position_side": context["position_side"],
            "entry_price": context["entry_price"],
            "atr_at_entry": context["atr_at_entry"],
            "dsl_price": context["dsl_price"],
            "tp1_price": context["tp1_price"],
            "tp1_distance": context["tp1_distance"],
            "dsl_distance": context["dsl_distance"],
            "risk_atr": context["risk_atr"],
            "max_high_reached": scan["max_high_reached"],
            "min_low_reached": scan["min_low_reached"],
            "mfe_raw": scan["mfe_raw"],
            "mae_raw": scan["mae_raw"],
            "mfe_ratio": mfe_ratio,
            "mae_ratio": mae_ratio,
            "efficiency_score": efficiency_score,
            "time_to_tp1_bars": scan["time_to_tp1_bars"],
            "time_to_dsl_bars": scan["time_to_dsl_bars"],
            "label_tp1_before_dsl": int(scan["tp1_before_dsl"]),
            "label_dsl_before_tp1": int(scan["dsl_before_tp1"]),
            "label_mfe_reached_1r": int(mfe_ratio >= 1.0),
            "label_good_mfe_mae_entry": int(scan["tp1_before_dsl"] and mfe_ratio >= 1.0 and mae_ratio < 1.0),
            "xgb_probability": ai_prob,
            "final_dynamic_threshold": dyn_threshold,
            "dynamic_margin": ai_prob - dyn_threshold,
            "volatility_penalty": vol_pen,
            "range_high": context["range_high"],
            "range_low": context["range_low"],
            "range_width": context["range_width"],
            "range_position_score": context["range_position_score"],
            "distance_to_range_edge_r": context["distance_to_range_edge_r"],
            "rejection_confirmation": context["rejection_confirmation"],
            "breakout_risk_before_entry": context["breakout_risk_before_entry"],
            "dynamic_zone_substate": context["dynamic_zone_substate"],
            "source_opportunity_pnl_points": row.get("source_opportunity_pnl_points", 0.0),
            "edge_disable_pnl_points": row.get("edge_disable_pnl_points", 0.0),
        }
        rows.append(out)
        if progress and len(rows) % 500 == 0:
            print(f"mfe_mae_efficiency_progress=rows:{len(rows)}")
    return pd.DataFrame(rows), matched, missing


def _profile(df: pd.DataFrame, keys: List[str]) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    grouped = df.groupby(keys, dropna=False).agg(
        historical_trade_count=("entry_id", "count"),
        mu_mfe_ratio=("mfe_ratio", "mean"),
        mu_mae_ratio=("mae_ratio", "mean"),
        median_efficiency_score=("efficiency_score", "median"),
        mean_efficiency_score=("efficiency_score", "mean"),
        tp1_before_dsl_rate_percent=("label_tp1_before_dsl", lambda s: float(np.mean(s) * 100.0)),
        dsl_before_tp1_rate_percent=("label_dsl_before_tp1", lambda s: float(np.mean(s) * 100.0)),
        good_entry_rate_percent=("label_good_mfe_mae_entry", lambda s: float(np.mean(s) * 100.0)),
        average_volatility_penalty=("volatility_penalty", "mean"),
    ).reset_index()
    grouped["historical_efficiency_ratio"] = grouped["mu_mfe_ratio"] / (grouped["mu_mae_ratio"] + EPSILON)
    return grouped.sort_values(["historical_trade_count", "historical_efficiency_ratio"], ascending=[False, False])


def _build_predictive_scores(eff: pd.DataFrame) -> pd.DataFrame:
    if eff.empty:
        return pd.DataFrame()
    score_rows = []
    # Use historical profiles available before each entry; never use future entries for the current OpScore.
    eff_sorted = eff.sort_values("timestamp").reset_index(drop=True)
    scorer = OpportunityScorer(EPSILON)
    history_cols = ["engine_market_state", "selected_strategy", "symbol", "timeframe", "position_side", "dynamic_zone_substate"]
    for i, row in eff_sorted.iterrows():
        hist = eff_sorted.iloc[:i]
        if len(hist) < MIN_HISTORY_FOR_GROUP_PROFILE:
            mu_mfe = float(hist["mfe_ratio"].mean()) if len(hist) else float(eff_sorted["mfe_ratio"].expanding().mean().iloc[i])
            mu_mae = float(hist["mae_ratio"].mean()) if len(hist) else float(eff_sorted["mae_ratio"].expanding().mean().iloc[i])
            hist_count = int(len(hist))
        else:
            mask = pd.Series(True, index=hist.index)
            for col in history_cols:
                mask &= hist[col].astype(str).eq(str(row.get(col)))
            group_hist = hist[mask]
            if len(group_hist) < MIN_PROFILE_TRADE_COUNT_FOR_DECISION:
                mask = hist["engine_market_state"].astype(str).eq(str(row.get("engine_market_state"))) & hist["selected_strategy"].astype(str).eq(str(row.get("selected_strategy")))
                group_hist = hist[mask]
            if len(group_hist) < MIN_PROFILE_TRADE_COUNT_FOR_DECISION:
                group_hist = hist
            mu_mfe = float(group_hist["mfe_ratio"].mean())
            mu_mae = float(group_hist["mae_ratio"].mean())
            hist_count = int(len(group_hist))
        profile_df = pd.DataFrame([{
            "engine_market_state": row.get("engine_market_state"),
            "selected_strategy": row.get("selected_strategy"),
            "symbol": row.get("symbol"),
            "timeframe": row.get("timeframe"),
            "position_side": row.get("position_side"),
            "dynamic_zone_substate": row.get("dynamic_zone_substate"),
            "historical_trade_count": hist_count,
            "mu_mfe_ratio": mu_mfe,
            "mu_mae_ratio": mu_mae,
        }])
        hdb = HistoricalEfficiencyDB(profile_df, EPSILON)
        score = scorer.predict_opportunity_score(
            row.get("xgb_probability", 0.50),
            row.get("engine_market_state"),
            hdb,
            row=row,
            volatility_penalty=row.get("volatility_penalty", 0.0),
        )
        if score > SNIPER_THRESHOLD:
            decision = "SNIPER_SETUP"
            size = SNIPER_POSITION_SIZE
            tp1_mult = SNIPER_TP1_EXPANSION_MULTIPLIER
            dsl_mult = 1.0
        elif score > STANDARD_THRESHOLD:
            decision = "STANDARD_SETUP"
            size = STANDARD_POSITION_SIZE
            tp1_mult = 1.0
            dsl_mult = STANDARD_DSL_STRICTNESS_MULTIPLIER
        else:
            decision = "TRASH_SETUP_VETO"
            size = TRASH_POSITION_SIZE
            tp1_mult = 1.0
            dsl_mult = 0.0
        score_rows.append({
            **row.to_dict(),
            "historical_profile_trade_count_used": hist_count,
            "historical_mu_mfe_ratio_used": mu_mfe,
            "historical_mu_mae_ratio_used": mu_mae,
            "historical_expected_efficiency_used": mu_mfe / (mu_mae + EPSILON),
            "mfe_mae_opportunity_score": score,
            "execution_matrix_decision": decision,
            "virtual_position_size_multiplier": size,
            "tp1_expansion_multiplier": tp1_mult,
            "dsl_strictness_multiplier": dsl_mult,
            "virtual_entry_allowed": decision != "TRASH_SETUP_VETO" and str(row.get("engine_market_state")) not in AVOID_TRADING_STATES,
        })
    return pd.DataFrame(score_rows)


def _spearman(df: pd.DataFrame, x: str, y: str) -> float:
    if df.empty or x not in df.columns or y not in df.columns:
        return 0.0
    xs = pd.to_numeric(df[x], errors="coerce")
    ys = pd.to_numeric(df[y], errors="coerce")
    valid = xs.notna() & ys.notna()
    if valid.sum() < 5 or xs[valid].nunique() < 2 or ys[valid].nunique() < 2:
        return 0.0
    return float(xs[valid].rank().corr(ys[valid].rank()))


def _feature_truth(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    targets = ["label_tp1_before_dsl", "mfe_ratio", "efficiency_score", "label_good_mfe_mae_entry"]
    features = ["xgb_probability", "dynamic_margin", "source_opportunity_pnl_points", "edge_disable_pnl_points", "mfe_mae_opportunity_score", "historical_expected_efficiency_used"]
    for f in features:
        for t in targets:
            if f in df.columns and t in df.columns:
                rows.append({"feature": f, "target": t, "spearman_correlation": _spearman(df, f, t)})
    return pd.DataFrame(rows)


def run_dynamic_zone_opportunity_scorer(dynamic_input_dir: str | Path, input_root: str | Path, output_dir: str | Path, overwrite: bool = False, progress: bool = False) -> Dict[str, object]:
    dynamic_input_dir = Path(dynamic_input_dir)
    input_root = Path(input_root)
    output_dir = Path(output_dir)
    if output_dir.exists() and any(output_dir.iterdir()) and not overwrite:
        raise FileExistsError(f"Output directory already has files: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)

    dynamic = _load_dynamic_entries(dynamic_input_dir)
    ohlc_map, accepted_ohlc_count = _load_ohlc_map(input_root)
    eff, matched, missing = _build_efficiency_dataset(dynamic, ohlc_map, progress=progress)
    coverage = (matched / max(len(dynamic), 1)) * 100.0

    profile_market = _profile(eff, ["engine_market_state"])
    profile_strategy = _profile(eff, ["engine_market_state", "selected_strategy"])
    profile_symtf = _profile(eff, ["symbol", "timeframe"])
    profile_sub = _profile(eff, ["engine_market_state", "selected_strategy", "symbol", "timeframe", "position_side", "dynamic_zone_substate"])

    predictive = _build_predictive_scores(eff)
    truth = _feature_truth(predictive)

    # Decision matrix counts.
    sniper_count = int((predictive.get("execution_matrix_decision", pd.Series(dtype=str)) == "SNIPER_SETUP").sum()) if not predictive.empty else 0
    standard_count = int((predictive.get("execution_matrix_decision", pd.Series(dtype=str)) == "STANDARD_SETUP").sum()) if not predictive.empty else 0
    trash_count = int((predictive.get("execution_matrix_decision", pd.Series(dtype=str)) == "TRASH_SETUP_VETO").sum()) if not predictive.empty else 0
    allowed_count = int(predictive.get("virtual_entry_allowed", pd.Series(dtype=bool)).sum()) if not predictive.empty else 0

    tp1_rate = float(eff["label_tp1_before_dsl"].mean() * 100.0) if not eff.empty else 0.0
    dsl_rate = float(eff["label_dsl_before_tp1"].mean() * 100.0) if not eff.empty else 0.0
    mfe1_rate = float(eff["label_mfe_reached_1r"].mean() * 100.0) if not eff.empty else 0.0
    good_rate = float(eff["label_good_mfe_mae_entry"].mean() * 100.0) if not eff.empty else 0.0
    avg_score = float(predictive["mfe_mae_opportunity_score"].mean()) if not predictive.empty else 0.0
    median_score = float(predictive["mfe_mae_opportunity_score"].median()) if not predictive.empty else 0.0
    xgb_corr = float(truth[(truth["feature"] == "xgb_probability") & (truth["target"] == "label_tp1_before_dsl")]["spearman_correlation"].iloc[0]) if not truth.empty and not truth[(truth["feature"] == "xgb_probability") & (truth["target"] == "label_tp1_before_dsl")].empty else 0.0
    opp_corr = float(truth[(truth["feature"] == "source_opportunity_pnl_points") & (truth["target"] == "mfe_ratio")]["spearman_correlation"].iloc[0]) if not truth.empty and not truth[(truth["feature"] == "source_opportunity_pnl_points") & (truth["target"] == "mfe_ratio")].empty else 0.0
    score_corr = float(truth[(truth["feature"] == "mfe_mae_opportunity_score") & (truth["target"] == "label_tp1_before_dsl")]["spearman_correlation"].iloc[0]) if not truth.empty and not truth[(truth["feature"] == "mfe_mae_opportunity_score") & (truth["target"] == "label_tp1_before_dsl")].empty else 0.0

    blocker_summary: List[str] = []
    if matched == 0:
        blocker_summary.append("NO_DYNAMIC_ENTRIES_MATCHED_TO_OHLC")
    if coverage < 95.0:
        blocker_summary.append("MFE_MAE_OHLC_COVERAGE_BELOW_95_PERCENT")
    if len(eff) < 100:
        blocker_summary.append("MFE_MAE_TRADE_COUNT_TOO_LOW")
    if allowed_count == 0:
        blocker_summary.append("OPPORTUNITY_SCORER_ALLOWED_NO_ENTRIES")

    if blocker_summary:
        decision = "MFE_MAE_OPPORTUNITY_SCORER_HELD_FOR_DATA_OR_SCORE_REVIEW"
    else:
        decision = "MFE_MAE_OPPORTUNITY_SCORER_READY_FOR_DYNAMIC_ZONE_ENTRY_FILTER_REVIEW"

    eff.to_csv(output_dir / HISTORICAL_EFFICIENCY_FILENAME, index=False)
    profile_market.to_csv(output_dir / PROFILE_MARKET_STATE_FILENAME, index=False)
    profile_strategy.to_csv(output_dir / PROFILE_STRATEGY_FILENAME, index=False)
    profile_symtf.to_csv(output_dir / PROFILE_SYMBOL_TIMEFRAME_FILENAME, index=False)
    profile_sub.to_csv(output_dir / PROFILE_DYNAMIC_ZONE_SUBSTATE_FILENAME, index=False)
    predictive.to_csv(output_dir / PREDICTIVE_SCORE_FILENAME, index=False)
    predictive[[c for c in ["entry_id", "symbol", "timeframe", "timestamp", "engine_market_state", "selected_strategy", "position_side", "mfe_mae_opportunity_score", "execution_matrix_decision", "virtual_position_size_multiplier", "tp1_expansion_multiplier", "dsl_strictness_multiplier", "virtual_entry_allowed"] if c in predictive.columns]].to_csv(output_dir / EXECUTION_MATRIX_FILENAME, index=False)
    truth.to_csv(output_dir / FEATURE_TRUTH_FILENAME, index=False)

    report = {
        "mfe_mae_opportunity_scorer_status": "MFE_MAE_OPPORTUNITY_SCORER_COMPLETED",
        "mfe_mae_opportunity_scorer_decision": decision,
        "version": VERSION,
        "implementation_scope": IMPLEMENTATION_SCOPE,
        "real_data_only": REAL_DATA_ONLY,
        "virtual_trader_only": VIRTUAL_TRADER_ONLY,
        "real_money_execution_enabled": REAL_MONEY_EXECUTION_ENABLED,
        "real_order_request_created": REAL_ORDER_REQUEST_CREATED,
        "live_trading_enabled": LIVE_TRADING_ENABLED,
        "api_key_required": API_KEY_REQUIRED,
        "private_endpoint_used": PRIVATE_ENDPOINT_USED,
        "order_endpoint_used": ORDER_ENDPOINT_USED,
        "network_used": NETWORK_USED,
        "accepted_ohlc_file_count": accepted_ohlc_count,
        "dynamic_entry_count": int(len(dynamic)),
        "matched_entry_count": int(matched),
        "missing_entry_count": int(missing),
        "ohlc_entry_coverage_percent": round(float(coverage), 6),
        "historical_efficiency_record_count": int(len(eff)),
        "tp1_before_dsl_rate_percent": round(tp1_rate, 6),
        "dsl_before_tp1_rate_percent": round(dsl_rate, 6),
        "mfe_reached_1r_rate_percent": round(mfe1_rate, 6),
        "good_mfe_mae_entry_rate_percent": round(good_rate, 6),
        "average_mfe_mae_opportunity_score": round(avg_score, 6),
        "median_mfe_mae_opportunity_score": round(median_score, 6),
        "sniper_setup_count": sniper_count,
        "standard_setup_count": standard_count,
        "trash_setup_veto_count": trash_count,
        "virtual_entry_allowed_count": allowed_count,
        "xgb_probability_spearman_to_tp1_before_dsl": round(xgb_corr, 6),
        "source_opportunity_proxy_spearman_to_mfe_ratio": round(opp_corr, 6),
        "mfe_mae_opscore_spearman_to_tp1_before_dsl": round(score_corr, 6),
        "execution_matrix": {
            "OpScore > 85": "SNIPER_SETUP: 100% virtual size, TP1 expansion allowed",
            "50 < OpScore <= 85": "STANDARD_SETUP: 50% virtual size, strict DSL",
            "OpScore <= 50": "TRASH_SETUP_VETO: reject signal",
        },
        "output_files": {
            "historical_efficiency": str(output_dir / HISTORICAL_EFFICIENCY_FILENAME),
            "profile_market_state": str(output_dir / PROFILE_MARKET_STATE_FILENAME),
            "profile_strategy": str(output_dir / PROFILE_STRATEGY_FILENAME),
            "profile_symbol_timeframe": str(output_dir / PROFILE_SYMBOL_TIMEFRAME_FILENAME),
            "profile_dynamic_zone_substate": str(output_dir / PROFILE_DYNAMIC_ZONE_SUBSTATE_FILENAME),
            "predictive_scores": str(output_dir / PREDICTIVE_SCORE_FILENAME),
            "execution_matrix": str(output_dir / EXECUTION_MATRIX_FILENAME),
            "feature_truth": str(output_dir / FEATURE_TRUTH_FILENAME),
            "report": str(output_dir / REPORT_FILENAME),
        },
        "blocker_summary": blocker_summary,
    }
    with (output_dir / REPORT_FILENAME).open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    if progress:
        for k in [
            "mfe_mae_opportunity_scorer_status",
            "mfe_mae_opportunity_scorer_decision",
            "accepted_ohlc_file_count",
            "dynamic_entry_count",
            "matched_entry_count",
            "missing_entry_count",
            "ohlc_entry_coverage_percent",
            "historical_efficiency_record_count",
            "tp1_before_dsl_rate_percent",
            "dsl_before_tp1_rate_percent",
            "mfe_reached_1r_rate_percent",
            "good_mfe_mae_entry_rate_percent",
            "average_mfe_mae_opportunity_score",
            "sniper_setup_count",
            "standard_setup_count",
            "trash_setup_veto_count",
            "virtual_entry_allowed_count",
            "xgb_probability_spearman_to_tp1_before_dsl",
            "source_opportunity_proxy_spearman_to_mfe_ratio",
            "mfe_mae_opscore_spearman_to_tp1_before_dsl",
            "blocker_summary",
        ]:
            print(f"{k}={report[k]}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run MFE/MAE Opportunity Scorer + Dynamic Zone Entry Quality Engine")
    parser.add_argument("--dynamic-input-dir", required=True)
    parser.add_argument("--input-root", default=".")
    parser.add_argument("--output-dir", default="memory/mfe_mae_opportunity_scorer")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_dynamic_zone_opportunity_scorer(args.dynamic_input_dir, args.input_root, args.output_dir, overwrite=args.overwrite, progress=args.progress)


if __name__ == "__main__":
    main()
