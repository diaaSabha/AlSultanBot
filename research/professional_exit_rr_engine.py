
"""True Dynamic Zone Entry/Exit Engine + MFE/MAE Objective Alignment Hard Repair and Scoped Diagnostics.

Implements the requested institutional-style Dynamic Zone architecture:

- DynamicZoneExit class with update_zone()
- Lower Bound / defensive trailing floor:
    Long:  Lower_Bound = max(Previous_Lower, Current_Price - (sigma * ATR * alpha_time * ai_factor))
    Short: Upper_Stop  = min(Previous_Upper_Stop, Current_Price + (sigma * ATR * alpha_time * ai_factor))
- Liquidity ceiling/floor from nearest HVN using local volume profile
- Search_for_Exhaustion upper-zone state
- Hard exit on defensive lower/upper penetration
- Time-stop only when trade fails to move
- TP1 free-ride scale-out and breakeven + slippage
- TP2 structural liquidity scale-out
- TP3 runner managed by Chandelier + vacuum effect
- Virtual orders stored in memory state only
"""

from __future__ import annotations

import argparse
import json
import math
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np
import pandas as pd

from research.professional_exit_rr_constants import (
    VERSION,
    IMPLEMENTATION_SCOPE,
    REAL_DATA_ONLY,
    VIRTUAL_TRADER_ONLY,
    REAL_MONEY_EXECUTION_ENABLED,
    REAL_ORDER_REQUEST_CREATED,
    LIVE_TRADING_ENABLED,
    PENDING_EXCHANGE_ORDERS_USED,
    VIRTUAL_ORDERS_MEMORY_STATE_USED,
    ATR_PERIOD,
    ROLLING_SIGMA_PERIOD,
    INITIAL_HARD_STOP_ATR,
    BASE_VOLATILITY_MULTIPLIER,
    HVN_ATR_BUFFER,
    MARKET_STATE_K,
    AVOID_TRADING_STATES,
    TIME_DECAY_START_BARS,
    TIME_DECAY_PER_BAR,
    MIN_TIME_ALPHA,
    MIN_TIME_PENALTY,
    PROFIT_TIGHTENING_START_R,
    PROFIT_TIGHTENING_PER_R,
    MIN_PROFIT_ALPHA,
    MIN_AI_PROBABILITY,
    MAX_AI_PROBABILITY,
    AI_CONVICTION_MIN_MULTIPLIER,
    AI_CONVICTION_MAX_MULTIPLIER,
    MIN_STRUCTURAL_RR,
    MIN_ENTRY_EDGE_SCORE,
    RANGE_EDGE_LONG_MAX_POSITION,
    RANGE_EDGE_SHORT_MIN_POSITION,
    BREAKOUT_RISK_VOLUME_Z,
    WICK_REJECTION_MIN_RATIO,
    TP1_CLOSE_FRACTION,
    TP2_CLOSE_FRACTION,
    TP3_RUNNER_FRACTION,
    TP1_R_TARGET,
    BREAKEVEN_PLUS_SLIPPAGE_R,
    RUNNER_CHANDELIER_MULTIPLIER,
    CHANDELIER_LOOKBACK_BARS,
    UPPER_ZONE_PROXIMITY,
    SEARCH_FOR_EXHAUSTION_MAX_BARS,
    MOMENTUM_CONTINUATION_MIN_Z,
    MOMENTUM_DECAY_THRESHOLD,
    VOLUME_CLIMAX_Z,
    MICRO_DIVERGENCE_MIN_WICK_RATIO,
    VACUUM_IMPULSE_ATR_MULTIPLIER,
    VACUUM_VOLUME_Z,
    VACUUM_TIGHT_TRAIL_ATR,
    MAX_HOLDING_BARS_BY_TIMEFRAME,
    DEFAULT_MAX_HOLDING_BARS,
    TIME_STOP_FLOATING_R_THRESHOLD,
    VOLUME_PROFILE_LOOKBACK_BY_TIMEFRAME,
    DEFAULT_VOLUME_PROFILE_LOOKBACK,
    VOLUME_PROFILE_BIN_COUNT,
    SWING_LOOKBACK_BY_TIMEFRAME,
    DEFAULT_SWING_LOOKBACK,
    MIN_ATR_FLOOR,
    RISK_FLOOR_ATR_MULTIPLIER,
    MAX_ABS_TRADE_R,
    MIN_REQUIRED_OHLC_COVERAGE_PERCENT,
    REPORT_FILENAME,
    TRADE_LEVEL_FILENAME,
    ZONE_TIMELINE_FILENAME,
    ENTRY_DIAGNOSTICS_FILENAME,
    OHLC_COVERAGE_FILENAME,
    ATTRIBUTION_FILENAME,
    MFE_MAE_OPPORTUNITY_INPUT_DIR_DEFAULT,
    MFE_MAE_PREDICTIVE_SCORE_FILENAME,
    MFE_MAE_EXECUTION_MATRIX_FILENAME,
    ALLOW_ONLY_MFE_MAE_ALLOWED_ENTRIES,
    MIN_ALLOWED_OPPORTUNITY_SCORE,
    SNIPER_TP1_EXPANSION_DEFAULT,
    STANDARD_DSL_STRICTNESS_DEFAULT,
    OBJECTIVE_ALIGNMENT_FILENAME,
    LOWER_BOUND_DIAGNOSTICS_FILENAME,
    GATE_REJECTION_DIAGNOSTICS_FILENAME,
    ALIGNMENT_VARIANT_DIAGNOSTICS_FILENAME,
    BYPASS_DYNAMIC_ZONE_GEOMETRY_GATE_AFTER_MFE_MAE_PASS,
    PREVENT_SAME_CANDLE_FLOOR_LOOKAHEAD_EXIT,
    MIN_OBJECTIVE_ALIGNMENT_COVERAGE_PERCENT,
    MAX_TP1_DSL_ALIGNMENT_DIFF_POINTS,
    DIAGNOSTIC_VARIANTS,
    OBJECTIVE_ALIGNMENT_HARD_REPAIR_ENABLED,
    SCOPED_DIAGNOSTICS_FIX_ENABLED,
    COUNTER_SCOPE_INCONSISTENCY_BLOCKER,
    TP1_DSL_ALIGNMENT_FAILED_BLOCKER,
    OBJECTIVE_ALIGNMENT_BELOW_MINIMUM_BLOCKER,
)


def _as_float(value, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        if pd.isna(value):
            return default
        return float(value)
    except Exception:
        return default


def _safe_timestamp(series: pd.Series) -> pd.Series:
    out = pd.to_datetime(series, errors="coerce", utc=True)
    return out.dt.tz_convert(None)


def _infer_side(row: pd.Series) -> str:
    if "position_side" in row and str(row.get("position_side", "")).upper() in {"LONG", "SHORT"}:
        return str(row.get("position_side")).upper()
    strategy = str(row.get("selected_strategy", "")).upper()
    if "SHORT" in strategy or "BEAR" in strategy:
        return "SHORT"
    return "LONG"


def _timeframe_max_hold(timeframe: str) -> int:
    return int(MAX_HOLDING_BARS_BY_TIMEFRAME.get(str(timeframe), DEFAULT_MAX_HOLDING_BARS))


def _lookback(map_obj: Dict[str, int], timeframe: str, default: int) -> int:
    return int(map_obj.get(str(timeframe), default))


def _true_range(df: pd.DataFrame) -> pd.Series:
    prev_close = df["close"].shift(1)
    return pd.concat(
        [
            (df["high"] - df["low"]).abs(),
            (df["high"] - prev_close).abs(),
            (df["low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)


def _prepare_ohlc_file(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    required = ["symbol", "timeframe", "open", "high", "low", "close", "volume"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"{path} missing OHLC columns: {missing}")
    if "open_time_utc" in df.columns:
        df["timestamp"] = _safe_timestamp(df["open_time_utc"])
    elif "timestamp" in df.columns:
        df["timestamp"] = _safe_timestamp(df["timestamp"])
    elif "open_time" in df.columns:
        raw = df["open_time"]
        # Binance open_time is often ms.
        numeric = pd.to_numeric(raw, errors="coerce")
        if numeric.notna().sum() > 0:
            unit = "ms" if numeric.dropna().median() > 10_000_000_000 else "s"
            df["timestamp"] = pd.to_datetime(numeric, unit=unit, errors="coerce", utc=True).dt.tz_convert(None)
        else:
            df["timestamp"] = _safe_timestamp(raw)
    else:
        raise ValueError(f"{path} has no timestamp/open_time column")
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["symbol"] = df["symbol"].astype(str).str.upper()
    df["timeframe"] = df["timeframe"].astype(str)
    df = df.dropna(subset=["timestamp", "open", "high", "low", "close"]).sort_values("timestamp")
    df = df.drop_duplicates(subset=["symbol", "timeframe", "timestamp"], keep="last").reset_index(drop=True)
    if df.empty:
        raise ValueError(f"{path} has no usable rows")
    tr = _true_range(df)
    df["atr"] = tr.rolling(ATR_PERIOD, min_periods=1).mean().clip(lower=MIN_ATR_FLOOR)
    df["rolling_sigma"] = df["close"].pct_change().rolling(ROLLING_SIGMA_PERIOD, min_periods=2).std().fillna(0.0)
    # Convert return sigma into price/ATR scale and clamp. This is the sigma zone width factor.
    df["sigma_multiplier"] = (1.0 + (df["rolling_sigma"] * 100.0)).clip(lower=0.75, upper=3.0)
    df["volume_mean"] = df["volume"].rolling(ROLLING_SIGMA_PERIOD, min_periods=2).mean()
    df["volume_std"] = df["volume"].rolling(ROLLING_SIGMA_PERIOD, min_periods=2).std().replace(0, np.nan)
    df["volume_z"] = ((df["volume"] - df["volume_mean"]) / df["volume_std"]).replace([np.inf, -np.inf], 0).fillna(0.0)
    df["candle_body"] = (df["close"] - df["open"]).abs()
    df["upper_wick"] = df["high"] - df[["open", "close"]].max(axis=1)
    df["lower_wick"] = df[["open", "close"]].min(axis=1) - df["low"]
    candle_range = (df["high"] - df["low"]).replace(0, np.nan)
    df["upper_wick_ratio"] = (df["upper_wick"] / candle_range).replace([np.inf, -np.inf], 0).fillna(0.0)
    df["lower_wick_ratio"] = (df["lower_wick"] / candle_range).replace([np.inf, -np.inf], 0).fillna(0.0)
    return df


def _load_ohlc(input_root: Path) -> Tuple[Dict[Tuple[str, str], pd.DataFrame], pd.DataFrame]:
    preferred = input_root / "memory" / "expanded_replay_coverage_validation" / "prepared_real_data_sample"
    candidates: List[Path] = []
    if preferred.exists():
        candidates.extend(sorted(preferred.glob("expanded_real_binance_public_klines_*_*.csv")))
    if not candidates:
        for pattern in [
            "**/expanded_real_binance_public_klines_*_*.csv",
            "**/*binance*klines*15m*.csv",
            "**/*binance*klines*1h*.csv",
        ]:
            candidates.extend(sorted(input_root.glob(pattern)))
    frames: Dict[Tuple[str, str], pd.DataFrame] = {}
    manifest_rows = []
    for path in candidates:
        # Avoid reading prior analytics outputs as market data.
        p = str(path).replace("\\", "/").lower()
        if "/professional_exit_rr_review/" in p or "/dynamic_zone" in p:
            continue
        try:
            df = _prepare_ohlc_file(path)
        except Exception as exc:
            manifest_rows.append({
                "file_path": str(path),
                "accepted": False,
                "reject_reason": str(exc),
            })
            continue
        key = (str(df["symbol"].iloc[0]).upper(), str(df["timeframe"].iloc[0]))
        # Keep the largest / richest file if duplicates exist.
        old = frames.get(key)
        if old is None or len(df) > len(old):
            frames[key] = df
        manifest_rows.append({
            "file_path": str(path),
            "accepted": True,
            "symbol": key[0],
            "timeframe": key[1],
            "row_count": int(len(df)),
            "min_timestamp": str(df["timestamp"].min()),
            "max_timestamp": str(df["timestamp"].max()),
        })
    return frames, pd.DataFrame(manifest_rows)


def _load_dynamic(dynamic_input_dir: Path) -> Tuple[pd.DataFrame, Dict[str, Path], dict]:
    paths = {}
    report = {}
    report_path = dynamic_input_dir / "professional_dynamic_threshold_report.json"
    if report_path.exists():
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
        except Exception:
            report = {}
    vt_path = dynamic_input_dir / "professional_dynamic_threshold_virtual_trader_decisions.csv"
    th_path = dynamic_input_dir / "professional_dynamic_thresholds.csv"
    dec_path = dynamic_input_dir / "professional_dynamic_threshold_decisions.csv"
    if not vt_path.exists():
        raise FileNotFoundError(f"Missing {vt_path}")
    vt = pd.read_csv(vt_path)
    paths["virtual_trader_decisions"] = vt_path
    if "timestamp" not in vt.columns:
        raise ValueError("professional_dynamic_threshold_virtual_trader_decisions.csv must contain timestamp")
    vt["timestamp"] = _safe_timestamp(vt["timestamp"])
    vt["symbol"] = vt["symbol"].astype(str).str.upper()
    vt["timeframe"] = vt["timeframe"].astype(str)
    # Keep only approved/open virtual entries.
    if "virtual_decision" in vt.columns:
        vd = vt["virtual_decision"].astype(str).str.upper()
        vt = vt[~vd.str.contains("SKIP|REJECT|NO_TRADE|KILL", na=False)].copy()
    # Do NOT filter by virtual_position_open here.
    # In prior project outputs this field means "position remains open after the row",
    # not "this row is an entry candidate". Filtering on it can remove all valid
    # closed virtual entries and produce dynamic_entry_count=0. Entry selection is
    # governed by virtual_decision only.
    extra = None
    if th_path.exists():
        th = pd.read_csv(th_path)
        paths["professional_dynamic_thresholds"] = th_path
        if "timestamp" in th.columns:
            th["timestamp"] = _safe_timestamp(th["timestamp"])
            th["symbol"] = th["symbol"].astype(str).str.upper()
            th["timeframe"] = th["timeframe"].astype(str)
            extra = th
    elif dec_path.exists():
        dec = pd.read_csv(dec_path)
        paths["professional_dynamic_threshold_decisions"] = dec_path
        if "timestamp" in dec.columns:
            dec["timestamp"] = _safe_timestamp(dec["timestamp"])
            dec["symbol"] = dec["symbol"].astype(str).str.upper()
            dec["timeframe"] = dec["timeframe"].astype(str)
            extra = dec
    if extra is not None:
        wanted_cols = [
            "symbol", "timeframe", "timestamp", "engine_market_state", "selected_strategy",
            "xgb_probability", "final_dynamic_threshold", "dynamic_threshold_passed",
            "professional_dynamic_decision", "close", "rolling_sigma_price", "current_volatility",
            "price_z_score"
        ]
        use = [c for c in wanted_cols if c in extra.columns]
        merged = vt.merge(extra[use].drop_duplicates(["symbol", "timeframe", "timestamp"]), on=["symbol", "timeframe", "timestamp"], how="left", suffixes=("", "_dyn"))
    else:
        merged = vt
    for col, default in [
        ("xgb_probability", 0.50),
        ("final_dynamic_threshold", 0.50),
        ("current_volatility", 0.0),
        ("price_z_score", 0.0),
    ]:
        if col not in merged.columns:
            merged[col] = default
        merged[col] = pd.to_numeric(merged[col], errors="coerce").fillna(default)
    if "engine_market_state" not in merged.columns:
        merged["engine_market_state"] = "UNKNOWN_STATE"
    if "selected_strategy" not in merged.columns:
        merged["selected_strategy"] = "UNKNOWN_STRATEGY"
    merged["entry_id"] = (
        merged["symbol"].astype(str) + "|" +
        merged["timeframe"].astype(str) + "|" +
        merged["timestamp"].astype(str) + "|" +
        merged.index.astype(str)
    )
    return merged.reset_index(drop=True), paths, report



def _load_mfe_mae_opportunity_scores(opportunity_input_dir: Path) -> Tuple[pd.DataFrame, dict]:
    """Load MFE/MAE predictive opportunity scores and execution matrix.

    The integration gate is based on the user's requested execution matrix:
    - SNIPER_SETUP: 100% virtual size + TP1 expansion
    - STANDARD_SETUP: 50% virtual size + strict DSL
    - TRASH_SETUP_VETO: no virtual entry
    """
    info = {
        "opportunity_input_dir": str(opportunity_input_dir),
        "mfe_mae_scores_loaded": False,
        "mfe_mae_score_record_count": 0,
        "mfe_mae_score_source_file": "",
    }
    candidates = [
        opportunity_input_dir / MFE_MAE_PREDICTIVE_SCORE_FILENAME,
        opportunity_input_dir / MFE_MAE_EXECUTION_MATRIX_FILENAME,
    ]
    score_path = next((c for c in candidates if c.exists()), None)
    if score_path is None:
        return pd.DataFrame(), info
    scores = pd.read_csv(score_path)
    if "timestamp" not in scores.columns:
        return pd.DataFrame(), info
    scores["timestamp"] = _safe_timestamp(scores["timestamp"])
    for col in ["symbol", "timeframe"]:
        if col in scores.columns:
            scores[col] = scores[col].astype(str)
    if "symbol" in scores.columns:
        scores["symbol"] = scores["symbol"].str.upper()
    # Ensure required columns exist with conservative defaults.
    defaults = {
        "mfe_mae_opportunity_score": 0.0,
        "execution_matrix_decision": "TRASH_SETUP_VETO",
        "virtual_position_size_multiplier": 0.0,
        "tp1_expansion_multiplier": 1.0,
        "dsl_strictness_multiplier": 1.0,
        "virtual_entry_allowed": False,
        "historical_profile_trade_count_used": 0,
        "historical_mu_mfe_ratio_used": 0.0,
        "historical_mu_mae_ratio_used": 0.0,
        "historical_expected_efficiency_used": 0.0,
        "mfe_ratio": 0.0,
        "mae_ratio": 0.0,
        "efficiency_score": 0.0,
        "label_tp1_before_dsl": 0,
        "label_dsl_before_tp1": 0,
        "label_good_mfe_mae_entry": 0,
        "dsl_price": np.nan,
        "tp1_price": np.nan,
        "tp1_distance": np.nan,
        "dsl_distance": np.nan,
        "risk_atr": np.nan,
        "dynamic_zone_substate": "UNKNOWN_SUBSTATE",
    }
    for col, default in defaults.items():
        if col not in scores.columns:
            scores[col] = default
    for col in ["mfe_mae_opportunity_score", "virtual_position_size_multiplier", "tp1_expansion_multiplier", "dsl_strictness_multiplier", "historical_profile_trade_count_used", "historical_mu_mfe_ratio_used", "historical_mu_mae_ratio_used", "historical_expected_efficiency_used", "mfe_ratio", "mae_ratio", "efficiency_score", "label_tp1_before_dsl", "label_dsl_before_tp1", "label_good_mfe_mae_entry", "dsl_price", "tp1_price", "tp1_distance", "dsl_distance", "risk_atr"]:
        scores[col] = pd.to_numeric(scores[col], errors="coerce")
    scores["execution_matrix_decision"] = scores["execution_matrix_decision"].astype(str)
    # Normalize boolean field from CSV strings.
    scores["virtual_entry_allowed"] = scores["virtual_entry_allowed"].astype(str).str.upper().isin({"TRUE", "1", "YES"})
    keep_cols = [c for c in [
        "symbol", "timeframe", "timestamp", "mfe_mae_opportunity_score", "execution_matrix_decision",
        "virtual_position_size_multiplier", "tp1_expansion_multiplier", "dsl_strictness_multiplier",
        "virtual_entry_allowed", "historical_profile_trade_count_used", "historical_mu_mfe_ratio_used",
        "historical_mu_mae_ratio_used", "historical_expected_efficiency_used", "mfe_ratio", "mae_ratio",
        "efficiency_score", "label_tp1_before_dsl", "label_dsl_before_tp1", "label_good_mfe_mae_entry",
        "dsl_price", "tp1_price", "tp1_distance", "dsl_distance", "risk_atr", "dynamic_zone_substate",
    ] if c in scores.columns]
    scores = scores[keep_cols].dropna(subset=["timestamp", "symbol", "timeframe"]).drop_duplicates(["symbol", "timeframe", "timestamp"], keep="last")
    info.update({
        "mfe_mae_scores_loaded": True,
        "mfe_mae_score_record_count": int(len(scores)),
        "mfe_mae_score_source_file": str(score_path),
    })
    return scores, info


def _merge_mfe_mae_scores(dynamic: pd.DataFrame, opportunity_input_dir: Path) -> Tuple[pd.DataFrame, dict]:
    scores, info = _load_mfe_mae_opportunity_scores(opportunity_input_dir)
    merged = dynamic.copy()
    if scores.empty:
        merged["mfe_mae_score_loaded_for_entry"] = False
        merged["mfe_mae_opportunity_score"] = 0.0
        merged["execution_matrix_decision"] = "TRASH_SETUP_VETO"
        merged["virtual_position_size_multiplier"] = 0.0
        merged["tp1_expansion_multiplier"] = 1.0
        merged["dsl_strictness_multiplier"] = 1.0
        merged["virtual_entry_allowed"] = False
        info["mfe_mae_score_merge_match_count"] = 0
        return merged, info
    merged = merged.merge(scores, on=["symbol", "timeframe", "timestamp"], how="left", suffixes=("", "_mfe_mae"))
    matched = merged["mfe_mae_opportunity_score"].notna().sum() if "mfe_mae_opportunity_score" in merged.columns else 0
    merged["mfe_mae_score_loaded_for_entry"] = merged["mfe_mae_opportunity_score"].notna()
    defaults = {
        "mfe_mae_opportunity_score": 0.0,
        "execution_matrix_decision": "TRASH_SETUP_VETO",
        "virtual_position_size_multiplier": 0.0,
        "tp1_expansion_multiplier": 1.0,
        "dsl_strictness_multiplier": 1.0,
        "virtual_entry_allowed": False,
    }
    for col, default in defaults.items():
        if col not in merged.columns:
            merged[col] = default
        if isinstance(default, (int, float)):
            merged[col] = pd.to_numeric(merged[col], errors="coerce").fillna(default)
        elif isinstance(default, bool):
            merged[col] = merged[col].astype(str).str.upper().isin({"TRUE", "1", "YES"})
        else:
            merged[col] = merged[col].fillna(default).astype(str)
    # Hard safety: only execution matrix allowed entries can pass the gate.
    allowed_decisions = {"SNIPER_SETUP", "STANDARD_SETUP"}
    merged["mfe_mae_gate_passed"] = (
        merged["mfe_mae_score_loaded_for_entry"] &
        merged["virtual_entry_allowed"].astype(bool) &
        merged["execution_matrix_decision"].astype(str).isin(allowed_decisions) &
        (pd.to_numeric(merged["mfe_mae_opportunity_score"], errors="coerce").fillna(0.0) >= MIN_ALLOWED_OPPORTUNITY_SCORE)
    )
    info["mfe_mae_score_merge_match_count"] = int(matched)
    info["mfe_mae_gate_pass_count"] = int(merged["mfe_mae_gate_passed"].sum())
    return merged, info

def _nearest_hvn(current_price: float, hist: pd.DataFrame, side: str, atr: float) -> Optional[float]:
    """Nearest high-volume node from local volume profile."""
    if hist.empty or hist["close"].nunique() < 3:
        return None
    prices = hist["close"].to_numpy(dtype=float)
    volumes = hist["volume"].to_numpy(dtype=float)
    lo, hi = np.nanmin(prices), np.nanmax(prices)
    if not np.isfinite(lo) or not np.isfinite(hi) or hi <= lo:
        return None
    bins = np.linspace(lo, hi, VOLUME_PROFILE_BIN_COUNT + 1)
    if len(bins) < 3:
        return None
    idx = np.digitize(prices, bins) - 1
    profile = {}
    for i, v in zip(idx, volumes):
        if 0 <= i < VOLUME_PROFILE_BIN_COUNT:
            profile[i] = profile.get(i, 0.0) + float(v if np.isfinite(v) else 0.0)
    if not profile:
        return None
    # HVN candidates sorted by volume descending.
    candidates = []
    for i, vol in sorted(profile.items(), key=lambda kv: kv[1], reverse=True):
        mid = (bins[i] + bins[i + 1]) / 2.0
        if side == "LONG" and mid > current_price:
            candidates.append(mid + HVN_ATR_BUFFER * atr)
        elif side == "SHORT" and mid < current_price:
            candidates.append(mid - HVN_ATR_BUFFER * atr)
    if not candidates:
        return None
    return float(min(candidates, key=lambda x: abs(x - current_price)))


def _swing_levels(hist: pd.DataFrame, side: str) -> Tuple[float, float]:
    if hist.empty:
        return np.nan, np.nan
    swing_low = float(hist["low"].min())
    swing_high = float(hist["high"].max())
    return swing_low, swing_high


def _range_position(price: float, swing_low: float, swing_high: float) -> float:
    width = max(swing_high - swing_low, MIN_ATR_FLOOR)
    return float(np.clip((price - swing_low) / width, 0.0, 1.0))


def _momentum_z(hist: pd.DataFrame) -> float:
    if len(hist) < 4:
        return 0.0
    returns = hist["close"].diff()
    mean = returns.rolling(10, min_periods=3).mean().iloc[-1]
    std = returns.rolling(10, min_periods=3).std().iloc[-1]
    last = returns.iloc[-1]
    if not np.isfinite(std) or abs(std) < MIN_ATR_FLOOR:
        return 0.0
    return float((last - mean) / std)


@dataclass
class VirtualOrderMemoryState:
    """Virtual SL/TP state. No exchange pending orders are used."""
    entry_id: str
    side: str
    entry_price: float
    initial_atr: float
    ai_confidence_at_entry: float
    current_floor: float
    current_ceiling: float
    bars_in_trade: int = 0
    tp1_done: bool = False
    tp2_done: bool = False
    runner_remaining: bool = False
    search_for_exhaustion_active: bool = False
    search_for_exhaustion_bars: int = 0
    remaining_fraction: float = 1.0
    realized_pnl_points: float = 0.0
    realized_pnl_r: float = 0.0
    exit_events: List[str] = field(default_factory=list)


class DynamicZoneExit:
    """Institutional-style dynamic zone manager.

    This class is intentionally stateful. It updates the defensive floor/ceiling
    and liquidity ceiling/floor with every candle, using volatility, time decay,
    AI conviction and volume-profile liquidity nodes.
    """

    def __init__(
        self,
        entry_id: str,
        side: str,
        entry_price: float,
        initial_atr: float,
        ai_confidence: float,
        initial_floor: float,
        initial_ceiling: float,
        timeframe: str,
        position_size_multiplier: float = 1.0,
        tp1_expansion_multiplier: float = 1.0,
        dsl_strictness_multiplier: float = 1.0,
        locked_tp1_price: float | None = None,
    ):
        self.side = side
        self.timeframe = timeframe
        self.entry_id = entry_id
        self.position_size_multiplier = float(np.clip(position_size_multiplier, 0.0, 1.0))
        self.tp1_r_target = float(max(TP1_R_TARGET * max(tp1_expansion_multiplier, 0.25), 0.25))
        self.locked_tp1_price = float(locked_tp1_price) if locked_tp1_price is not None and np.isfinite(locked_tp1_price) else None
        self.dsl_strictness_multiplier = float(np.clip(dsl_strictness_multiplier, 0.25, 2.0))
        self.ai_confidence = float(np.clip(ai_confidence, MIN_AI_PROBABILITY, MAX_AI_PROBABILITY))
        self.initial_risk_points = max(abs(entry_price - initial_floor if side == "LONG" else initial_ceiling - entry_price), initial_atr * RISK_FLOOR_ATR_MULTIPLIER, MIN_ATR_FLOOR)
        self.state = VirtualOrderMemoryState(
            entry_id=entry_id,
            side=side,
            entry_price=float(entry_price),
            initial_atr=max(float(initial_atr), MIN_ATR_FLOOR),
            ai_confidence_at_entry=self.ai_confidence,
            current_floor=float(initial_floor),
            current_ceiling=float(initial_ceiling),
        )

    def _time_alpha(self) -> float:
        bars = self.state.bars_in_trade
        if bars <= TIME_DECAY_START_BARS:
            base = 1.0
        else:
            base = max(MIN_TIME_PENALTY, 1.0 - ((bars - TIME_DECAY_START_BARS) * TIME_DECAY_PER_BAR))
        floating_r = self._floating_r(self._last_price)
        if floating_r > PROFIT_TIGHTENING_START_R:
            profit_alpha = max(MIN_PROFIT_ALPHA, 1.0 - ((floating_r - PROFIT_TIGHTENING_START_R) * PROFIT_TIGHTENING_PER_R))
        else:
            profit_alpha = 1.0
        return float(max(MIN_TIME_ALPHA, min(base, profit_alpha)))

    def _ai_factor(self, current_ai_prob: float) -> float:
        prob = float(np.clip(current_ai_prob, MIN_AI_PROBABILITY, MAX_AI_PROBABILITY))
        ratio = prob / max(self.ai_confidence, MIN_AI_PROBABILITY)
        return float(np.clip(ratio, AI_CONVICTION_MIN_MULTIPLIER, AI_CONVICTION_MAX_MULTIPLIER))

    def _floating_points(self, price: float) -> float:
        if self.side == "LONG":
            return price - self.state.entry_price
        return self.state.entry_price - price

    def _floating_r(self, price: float) -> float:
        return self._floating_points(price) / max(self.initial_risk_points, MIN_ATR_FLOOR)

    def update_zone(
        self,
        candle: pd.Series,
        history: pd.DataFrame,
        current_ai_prob: float,
        volume_profile: pd.DataFrame,
    ) -> Tuple[float, float, dict]:
        """Update dynamic floor/ceiling using volatility, time decay and AI conviction."""
        self.state.bars_in_trade += 1
        price = _as_float(candle.get("close"), self.state.entry_price)
        self._last_price = price
        atr = max(_as_float(candle.get("atr"), self.state.initial_atr), MIN_ATR_FLOOR)
        sigma = max(_as_float(candle.get("sigma_multiplier"), 1.0), 0.5)
        alpha_time = self._time_alpha()
        ai_factor = self._ai_factor(current_ai_prob)
        vol_buffer = sigma * atr * BASE_VOLATILITY_MULTIPLIER * alpha_time * ai_factor

        if self.side == "LONG":
            new_floor = price - vol_buffer
            self.state.current_floor = max(self.state.current_floor, new_floor)
            hvn = _nearest_hvn(price, volume_profile, self.side, atr)
            if hvn is not None:
                self.state.current_ceiling = hvn
        else:
            new_defensive_ceiling = price + vol_buffer
            # For shorts the protective stop only moves down.
            self.state.current_ceiling = min(self.state.current_ceiling, new_defensive_ceiling)
            hvn = _nearest_hvn(price, volume_profile, self.side, atr)
            if hvn is not None:
                self.state.current_floor = hvn

        # Vacuum effect: violent favorable candle pulls the defensive bound tightly.
        open_price = _as_float(candle.get("open"), price)
        high = _as_float(candle.get("high"), price)
        low = _as_float(candle.get("low"), price)
        volume_z = _as_float(candle.get("volume_z"), 0.0)
        favorable_impulse = (price - open_price) if self.side == "LONG" else (open_price - price)
        vacuum_active = favorable_impulse > (VACUUM_IMPULSE_ATR_MULTIPLIER * atr) and volume_z >= VACUUM_VOLUME_Z
        if vacuum_active:
            if self.side == "LONG":
                vacuum_floor = low - (VACUUM_TIGHT_TRAIL_ATR * atr)
                self.state.current_floor = max(self.state.current_floor, vacuum_floor)
            else:
                vacuum_ceiling = high + (VACUUM_TIGHT_TRAIL_ATR * atr)
                self.state.current_ceiling = min(self.state.current_ceiling, vacuum_ceiling)

        info = {
            "bars_in_trade": self.state.bars_in_trade,
            "atr": atr,
            "sigma_multiplier": sigma,
            "alpha_time": alpha_time,
            "ai_factor": ai_factor,
            "vol_buffer": vol_buffer,
            "vacuum_effect_active": bool(vacuum_active),
            "floating_r": self._floating_r(price),
            "current_floor": self.state.current_floor,
            "current_ceiling": self.state.current_ceiling,
        }
        return self.state.current_floor, self.state.current_ceiling, info

    def _close_fraction(self, fraction: float, exit_price: float, reason: str) -> dict:
        fraction = min(max(float(fraction), 0.0), self.state.remaining_fraction)
        if fraction <= 0:
            return {"closed": False}
        points = self._floating_points(exit_price)
        pnl_points = points * fraction * self.position_size_multiplier
        pnl_r = np.clip((points / max(self.initial_risk_points, MIN_ATR_FLOOR)) * fraction * self.position_size_multiplier, -MAX_ABS_TRADE_R, MAX_ABS_TRADE_R)
        self.state.remaining_fraction -= fraction
        self.state.realized_pnl_points += pnl_points
        self.state.realized_pnl_r += pnl_r
        self.state.exit_events.append(reason)
        return {
            "closed": True,
            "closed_fraction": fraction,
            "exit_price": float(exit_price),
            "exit_reason": reason,
            "partial_pnl_points": float(pnl_points),
            "partial_pnl_r": float(pnl_r),
            "remaining_fraction": float(self.state.remaining_fraction),
        }

    def _upper_zone_penetrated(self, candle: pd.Series) -> bool:
        high = _as_float(candle.get("high"))
        low = _as_float(candle.get("low"))
        price = _as_float(candle.get("close"))
        if self.side == "LONG":
            target = self.state.current_ceiling
            if target <= self.state.entry_price:
                return False
            distance = target - self.state.entry_price
            return high >= self.state.entry_price + (UPPER_ZONE_PROXIMITY * distance)
        target = self.state.current_floor
        if target >= self.state.entry_price:
            return False
        distance = self.state.entry_price - target
        return low <= self.state.entry_price - (UPPER_ZONE_PROXIMITY * distance)

    def _defensive_penetrated(self, candle: pd.Series) -> bool:
        if self.side == "LONG":
            return _as_float(candle.get("low")) <= self.state.current_floor
        return _as_float(candle.get("high")) >= self.state.current_ceiling

    def _exhaustion_detected(self, candle: pd.Series, hist: pd.DataFrame) -> bool:
        momentum = _momentum_z(hist)
        volume_z = _as_float(candle.get("volume_z"), 0.0)
        upper_wick_ratio = _as_float(candle.get("upper_wick_ratio"), 0.0)
        lower_wick_ratio = _as_float(candle.get("lower_wick_ratio"), 0.0)
        if self.side == "LONG":
            micro_divergence = momentum <= MOMENTUM_DECAY_THRESHOLD and upper_wick_ratio >= MICRO_DIVERGENCE_MIN_WICK_RATIO
        else:
            micro_divergence = momentum >= abs(MOMENTUM_DECAY_THRESHOLD) and lower_wick_ratio >= MICRO_DIVERGENCE_MIN_WICK_RATIO
        volume_climax = volume_z >= VOLUME_CLIMAX_Z
        return bool(micro_divergence or volume_climax)

    def in_zone_execution_logic(self, candle: pd.Series, hist: pd.DataFrame) -> List[dict]:
        """Execute hard lower-zone exits, upper-zone search_for_exhaustion and DTP matrix."""
        events = []
        close = _as_float(candle.get("close"), self.state.entry_price)
        high = _as_float(candle.get("high"), close)
        low = _as_float(candle.get("low"), close)

        # Lower zone penetration = hard exit. No negotiation.
        if self._defensive_penetrated(candle):
            exit_price = self.state.current_floor if self.side == "LONG" else self.state.current_ceiling
            events.append(self._close_fraction(self.state.remaining_fraction, exit_price, "DYNAMIC_LOWER_ZONE_HARD_EXIT"))
            return events

        floating_r = self._floating_r(close)

        # TP1 Free-Ride target: when MFE/MAE scorer provides TP1, use that exact price.
        if self.locked_tp1_price is not None:
            tp1_hit = (high >= self.locked_tp1_price) if self.side == "LONG" else (low <= self.locked_tp1_price)
            tp1_exit_price = self.locked_tp1_price
        else:
            tp1_hit = floating_r >= self.tp1_r_target
            tp1_exit_price = close
        if not self.state.tp1_done and tp1_hit:
            events.append(self._close_fraction(TP1_CLOSE_FRACTION, tp1_exit_price, "TP1_FREE_RIDE_SCALE_OUT"))
            be_adjust = BREAKEVEN_PLUS_SLIPPAGE_R * self.initial_risk_points
            if self.side == "LONG":
                self.state.current_floor = max(self.state.current_floor, self.state.entry_price + be_adjust)
            else:
                self.state.current_ceiling = min(self.state.current_ceiling, self.state.entry_price - be_adjust)
            self.state.tp1_done = True
            self.state.runner_remaining = True

        # Upper zone penetration does not close immediately. It enters Search_for_Exhaustion.
        if self._upper_zone_penetrated(candle):
            self.state.search_for_exhaustion_active = True

        if self.state.search_for_exhaustion_active:
            self.state.search_for_exhaustion_bars += 1
            momentum = _momentum_z(hist)
            continuation = (momentum >= MOMENTUM_CONTINUATION_MIN_Z) if self.side == "LONG" else (momentum <= -MOMENTUM_CONTINUATION_MIN_Z)
            exhaustion = self._exhaustion_detected(candle, hist)
            if exhaustion:
                events.append(self._close_fraction(self.state.remaining_fraction, close, "UPPER_ZONE_EXHAUSTION_MARKET_EXIT"))
                return events
            if continuation and self.state.search_for_exhaustion_bars <= SEARCH_FOR_EXHAUSTION_MAX_BARS:
                # Keep the runner alive.
                pass
            elif self.state.search_for_exhaustion_bars > SEARCH_FOR_EXHAUSTION_MAX_BARS:
                if self.state.tp1_done and not self.state.tp2_done:
                    events.append(self._close_fraction(TP2_CLOSE_FRACTION, close, "TP2_STRUCTURAL_LIQUIDITY_SCALE_OUT"))
                    self.state.tp2_done = True
                self.state.search_for_exhaustion_active = False

        # TP2 structural liquidity: if actual bound is touched, close 30%.
        if self.state.tp1_done and not self.state.tp2_done:
            if (self.side == "LONG" and high >= self.state.current_ceiling) or (self.side == "SHORT" and low <= self.state.current_floor):
                target = self.state.current_ceiling if self.side == "LONG" else self.state.current_floor
                events.append(self._close_fraction(TP2_CLOSE_FRACTION, target, "TP2_STRUCTURAL_LIQUIDITY_SCALE_OUT"))
                self.state.tp2_done = True

        # TP3 runner managed by Chandelier.
        if self.state.remaining_fraction > 0 and self.state.tp1_done:
            atr = max(_as_float(candle.get("atr"), self.state.initial_atr), MIN_ATR_FLOOR)
            chandelier_hist = hist.tail(CHANDELIER_LOOKBACK_BARS)
            if self.side == "LONG":
                chandelier_stop = float(chandelier_hist["high"].max() - RUNNER_CHANDELIER_MULTIPLIER * atr)
                self.state.current_floor = max(self.state.current_floor, chandelier_stop)
                if low <= self.state.current_floor:
                    events.append(self._close_fraction(self.state.remaining_fraction, self.state.current_floor, "TP3_RUNNER_CHANDELIER_EXIT"))
                    return events
            else:
                chandelier_stop = float(chandelier_hist["low"].min() + RUNNER_CHANDELIER_MULTIPLIER * atr)
                self.state.current_ceiling = min(self.state.current_ceiling, chandelier_stop)
                if high >= self.state.current_ceiling:
                    events.append(self._close_fraction(self.state.remaining_fraction, self.state.current_ceiling, "TP3_RUNNER_CHANDELIER_EXIT"))
                    return events

        # Time stop: only for trades that did not prove themselves.
        max_hold = _timeframe_max_hold(self.timeframe)
        if self.state.bars_in_trade >= max_hold and not self.state.tp1_done and floating_r < TIME_STOP_FLOATING_R_THRESHOLD:
            events.append(self._close_fraction(self.state.remaining_fraction, close, "TIME_STOP_NO_FOLLOW_THROUGH_EXIT"))
            return events

        return events


def _entry_gate(row: pd.Series, hist: pd.DataFrame, side: str, entry_price: float, atr: float, mse_k: float) -> Tuple[bool, dict]:
    """Dynamic Zone Entry gate: verifies geometry before the virtual order is allowed."""
    swing_low, swing_high = _swing_levels(hist, side)
    range_pos = _range_position(entry_price, swing_low, swing_high)
    state = str(row.get("engine_market_state", "UNKNOWN_STATE"))
    strategy = str(row.get("selected_strategy", "UNKNOWN_STRATEGY"))
    xgb_probability = _as_float(row.get("xgb_probability"), 0.50)
    final_threshold = _as_float(row.get("final_dynamic_threshold"), 0.50)
    dynamic_margin = xgb_probability - final_threshold

    if state in AVOID_TRADING_STATES:
        return False, {"entry_reject_reason": "CHOPPY_RANDOM_WALK_AVOID_TRADING", "range_position_score": range_pos}

    # Invalidation stop from swing + K*ATR.
    if side == "LONG":
        initial_floor = swing_low - (mse_k * atr)
        initial_ceiling = _nearest_hvn(entry_price, hist, side, atr)
        rejection = hist["lower_wick_ratio"].iloc[-1] >= WICK_REJECTION_MIN_RATIO if not hist.empty else False
        edge_ok = range_pos <= RANGE_EDGE_LONG_MAX_POSITION if "RANGE" in state or "MEAN_REVERSION" in strategy.upper() else True
    else:
        initial_ceiling = swing_high + (mse_k * atr)
        initial_floor = _nearest_hvn(entry_price, hist, side, atr)
        rejection = hist["upper_wick_ratio"].iloc[-1] >= WICK_REJECTION_MIN_RATIO if not hist.empty else False
        edge_ok = range_pos >= RANGE_EDGE_SHORT_MIN_POSITION if "RANGE" in state or "MEAN_REVERSION" in strategy.upper() else True

    if initial_ceiling is None or not np.isfinite(initial_ceiling):
        # Fallback to recent structural extreme. Still candle-only, no exchange order book.
        initial_ceiling = swing_high + HVN_ATR_BUFFER * atr if side == "LONG" else swing_low - HVN_ATR_BUFFER * atr
    if initial_floor is None or not np.isfinite(initial_floor):
        initial_floor = swing_low - HVN_ATR_BUFFER * atr if side == "LONG" else swing_high + HVN_ATR_BUFFER * atr

    if side == "LONG":
        risk = max(entry_price - initial_floor, atr * RISK_FLOOR_ATR_MULTIPLIER, MIN_ATR_FLOOR)
        reward = max(initial_ceiling - entry_price, 0.0)
    else:
        risk = max(initial_ceiling - entry_price, atr * RISK_FLOOR_ATR_MULTIPLIER, MIN_ATR_FLOOR)
        reward = max(entry_price - initial_floor, 0.0)
    structural_rr = reward / max(risk, MIN_ATR_FLOOR)

    volume_z = float(hist["volume_z"].iloc[-1]) if not hist.empty and "volume_z" in hist.columns else 0.0
    breakout_risk = volume_z >= BREAKOUT_RISK_VOLUME_Z and not rejection
    # Entry score is deliberately interpretable and non-symbol-specific.
    entry_edge_score = (
        0.30 * max(dynamic_margin, 0.0) +
        0.25 * min(structural_rr / 2.0, 1.0) +
        0.20 * (1.0 if edge_ok else 0.0) +
        0.15 * (1.0 if rejection else 0.0) +
        0.10 * (0.0 if breakout_risk else 1.0)
    )
    accept = (
        structural_rr >= MIN_STRUCTURAL_RR and
        entry_edge_score >= MIN_ENTRY_EDGE_SCORE and
        edge_ok and
        not breakout_risk
    )
    info = {
        "entry_reject_reason": "" if accept else "DYNAMIC_ZONE_ENTRY_GEOMETRY_REJECT",
        "swing_low": swing_low,
        "swing_high": swing_high,
        "range_position_score": range_pos,
        "initial_floor": initial_floor,
        "initial_ceiling": initial_ceiling,
        "initial_risk_points": risk,
        "structural_reward_points": reward,
        "structural_rr": structural_rr,
        "rejection_confirmation": bool(rejection),
        "breakout_risk_before_entry": bool(breakout_risk),
        "dynamic_margin": dynamic_margin,
        "entry_edge_score": entry_edge_score,
    }
    return bool(accept), info


def _simulate_trade(row: pd.Series, ohlc: pd.DataFrame) -> Tuple[dict, List[dict], List[dict]]:
    """Simulate one entry with MFE/MAE-objective aligned Dynamic Zone logic.

    r5-r3 repairs the r5-r2 mismatch by making the MFE/MAE scorer's TP1/DSL
    objective the source of truth whenever those fields are available. The
    dynamic-zone geometry gate becomes diagnostic after the MFE/MAE gate passes;
    it cannot silently veto a scorer-approved trade unless there is an invalid
    risk/price/OHLC condition. Lower-bound checks are evaluated against the
    previously known virtual floor before the floor is updated at candle close,
    avoiding same-candle floor lookahead exits.
    """
    symbol = str(row["symbol"]).upper()
    timeframe = str(row["timeframe"])
    entry_ts = row["timestamp"]
    side = _infer_side(row)

    idx_candidates = ohlc.index[ohlc["timestamp"] >= entry_ts].tolist()
    if not idx_candidates:
        return {"entry_id": row.get("entry_id"), "entry_reject_reason": "NO_OHLC_AFTER_ENTRY"}, [], []
    entry_idx = int(idx_candidates[0])
    entry_candle = ohlc.iloc[entry_idx]
    entry_price = _as_float(entry_candle.get("close"))
    atr = max(_as_float(entry_candle.get("atr"), MIN_ATR_FLOOR), MIN_ATR_FLOOR)
    mse_k = float(MARKET_STATE_K.get(str(row.get("engine_market_state", "")), 1.5))
    swing_lookback = _lookback(SWING_LOOKBACK_BY_TIMEFRAME, timeframe, DEFAULT_SWING_LOOKBACK)
    hist_start = max(0, entry_idx - swing_lookback)
    hist = ohlc.iloc[hist_start:entry_idx + 1].copy()

    geometry_accept, entry_info = _entry_gate(row, hist, side, entry_price, atr, mse_k)

    scorer_dsl = _as_float(row.get("dsl_price"), np.nan)
    scorer_tp1 = _as_float(row.get("tp1_price"), np.nan)
    scorer_tp1_distance = _as_float(row.get("tp1_distance"), np.nan)
    scorer_dsl_distance = _as_float(row.get("dsl_distance"), np.nan)
    scorer_has_objective = np.isfinite(scorer_dsl) and np.isfinite(scorer_tp1)

    if scorer_has_objective:
        # r5-r4 HARD REPAIR: the MFE/MAE scorer objective is the single source of truth.
        # Do not reconstruct TP1 from entry/risk and do not modify DSL after the scorer approves it.
        if side == "LONG":
            entry_info["initial_floor"] = float(scorer_dsl)
            entry_info["initial_ceiling"] = max(float(entry_info.get("initial_ceiling", scorer_tp1)), float(scorer_tp1))
            aligned_risk = max(float(entry_price - scorer_dsl), atr * RISK_FLOOR_ATR_MULTIPLIER, MIN_ATR_FLOOR)
        else:
            entry_info["initial_ceiling"] = float(scorer_dsl)
            entry_info["initial_floor"] = min(float(entry_info.get("initial_floor", scorer_tp1)), float(scorer_tp1))
            aligned_risk = max(float(scorer_dsl - entry_price), atr * RISK_FLOOR_ATR_MULTIPLIER, MIN_ATR_FLOOR)
        aligned_tp1_price = float(scorer_tp1)
        entry_info["initial_risk_points"] = aligned_risk
        entry_info["structural_reward_points"] = abs(float(scorer_tp1) - entry_price)
        entry_info["structural_rr"] = entry_info["structural_reward_points"] / max(aligned_risk, MIN_ATR_FLOOR)
        entry_info["objective_alignment_source"] = "MFE_MAE_SCORER_TP1_DSL_HARD_LOCK"
    else:
        aligned_risk = max(float(entry_info.get("initial_risk_points", atr)), atr * RISK_FLOOR_ATR_MULTIPLIER, MIN_ATR_FLOOR)
        aligned_tp1_price = entry_price + aligned_risk if side == "LONG" else entry_price - aligned_risk
        entry_info["objective_alignment_source"] = "DYNAMIC_ZONE_INTERNAL_GEOMETRY"

    dsl_alignment_diff = abs(float(entry_info["initial_floor"] if side == "LONG" else entry_info["initial_ceiling"]) - scorer_dsl) if scorer_has_objective else np.nan
    tp1_alignment_diff = abs(aligned_tp1_price - scorer_tp1) if scorer_has_objective else np.nan
    objective_alignment_passed = bool(
        scorer_has_objective
        and dsl_alignment_diff <= MAX_TP1_DSL_ALIGNMENT_DIFF_POINTS
        and tp1_alignment_diff <= MAX_TP1_DSL_ALIGNMENT_DIFF_POINTS
        and aligned_risk > 0
    )

    diag = {
        "entry_id": row.get("entry_id"),
        "symbol": symbol,
        "timeframe": timeframe,
        "entry_timestamp": str(entry_ts),
        "engine_market_state": row.get("engine_market_state"),
        "selected_strategy": row.get("selected_strategy"),
        "position_side": side,
        "entry_price": entry_price,
        "atr_at_entry": atr,
        "mse_k": mse_k,
        "entry_accepted_by_dynamic_zone": geometry_accept,
        "geometry_gate_original_accept": geometry_accept,
        "geometry_gate_original_reject_reason": entry_info.get("entry_reject_reason", ""),
        "scorer_dsl_price": scorer_dsl,
        "scorer_tp1_price": scorer_tp1,
        "scorer_tp1_distance": scorer_tp1_distance,
        "scorer_dsl_distance": scorer_dsl_distance,
        "dynamic_zone_initial_dsl": float(entry_info["initial_floor"] if side == "LONG" else entry_info["initial_ceiling"]),
        "dynamic_zone_tp1_price": aligned_tp1_price,
        "dsl_alignment_diff_points": dsl_alignment_diff,
        "tp1_alignment_diff_points": tp1_alignment_diff,
        "objective_alignment_passed": objective_alignment_passed,
        **entry_info,
    }

    op_decision = str(row.get("execution_matrix_decision", "TRASH_SETUP_VETO"))
    op_score = _as_float(row.get("mfe_mae_opportunity_score"), 0.0)
    op_allowed = bool(row.get("mfe_mae_gate_passed", False))
    diag.update({
        "mfe_mae_score_loaded_for_entry": bool(row.get("mfe_mae_score_loaded_for_entry", False)),
        "mfe_mae_opportunity_score": op_score,
        "execution_matrix_decision": op_decision,
        "virtual_position_size_multiplier": _as_float(row.get("virtual_position_size_multiplier"), 0.0),
        "tp1_expansion_multiplier": _as_float(row.get("tp1_expansion_multiplier"), 1.0),
        "dsl_strictness_multiplier": _as_float(row.get("dsl_strictness_multiplier"), 1.0),
        "mfe_mae_gate_passed": op_allowed,
        "mfe_ratio": _as_float(row.get("mfe_ratio"), np.nan),
        "mae_ratio": _as_float(row.get("mae_ratio"), np.nan),
        "efficiency_score": _as_float(row.get("efficiency_score"), np.nan),
        "label_tp1_before_dsl": int(_as_float(row.get("label_tp1_before_dsl"), 0)),
        "label_dsl_before_tp1": int(_as_float(row.get("label_dsl_before_tp1"), 0)),
        "label_good_mfe_mae_entry": int(_as_float(row.get("label_good_mfe_mae_entry"), 0)),
    })
    if not op_allowed:
        diag["entry_accepted_by_dynamic_zone"] = False
        diag["entry_reject_reason"] = "MFE_MAE_OPPORTUNITY_GATE_VETO" if op_decision == "TRASH_SETUP_VETO" else "MFE_MAE_OPPORTUNITY_GATE_NOT_PASSED"
        return diag, [], []

    if not geometry_accept and BYPASS_DYNAMIC_ZONE_GEOMETRY_GATE_AFTER_MFE_MAE_PASS:
        diag["geometry_gate_bypassed_after_mfe_mae_pass"] = True
        diag["entry_reject_reason"] = "GEOMETRY_GATE_BYPASSED_AFTER_MFE_MAE_PASS"
        geometry_accept = True
    elif not geometry_accept:
        return diag, [], []
    else:
        diag["geometry_gate_bypassed_after_mfe_mae_pass"] = False

    position_size_multiplier = _as_float(row.get("virtual_position_size_multiplier"), 0.0)
    # Objective alignment: execution matrix controls size only in r5-r3; TP1/DSL
    # geometry is locked to the MFE/MAE scorer objective to remove mismatch.
    tp1_expansion_multiplier = 1.0
    dsl_strictness_multiplier = 1.0

    dz = DynamicZoneExit(
        entry_id=str(row.get("entry_id")),
        side=side,
        entry_price=entry_price,
        initial_atr=atr,
        ai_confidence=_as_float(row.get("xgb_probability"), 0.50),
        initial_floor=entry_info["initial_floor"],
        initial_ceiling=entry_info["initial_ceiling"],
        timeframe=timeframe,
        position_size_multiplier=position_size_multiplier,
        tp1_expansion_multiplier=tp1_expansion_multiplier,
        dsl_strictness_multiplier=dsl_strictness_multiplier,
        locked_tp1_price=aligned_tp1_price if scorer_has_objective else None,
    )

    zone_rows = []
    events = []
    max_hold = _timeframe_max_hold(timeframe)
    volume_lookback = _lookback(VOLUME_PROFILE_LOOKBACK_BY_TIMEFRAME, timeframe, DEFAULT_VOLUME_PROFILE_LOOKBACK)
    scan_end = min(len(ohlc), entry_idx + max_hold * 3 + 1)
    first_favorable_move_seen = False
    hard_exit_before_first_favorable_move = False
    hard_exit_before_tp1 = False

    for i in range(entry_idx + 1, scan_end):
        candle = ohlc.iloc[i]
        hist_window = ohlc.iloc[max(0, i - max(swing_lookback, CHANDELIER_LOOKBACK_BARS)):i + 1].copy()
        volume_profile = ohlc.iloc[max(0, i - volume_lookback):i + 1].copy()
        pre_floor = dz.state.current_floor
        pre_ceiling = dz.state.current_ceiling
        close_price = _as_float(candle.get("close"), entry_price)
        if dz._floating_points(close_price) > 0:
            first_favorable_move_seen = True

        if PREVENT_SAME_CANDLE_FLOOR_LOOKAHEAD_EXIT:
            step_events = dz.in_zone_execution_logic(candle, hist_window)
            for ev in step_events:
                if ev.get("closed"):
                    if "DYNAMIC_LOWER_ZONE_HARD_EXIT" in str(ev.get("exit_reason")):
                        hard_exit_before_tp1 = not dz.state.tp1_done
                        hard_exit_before_first_favorable_move = not first_favorable_move_seen
                    ev.update({
                        "entry_id": row.get("entry_id"),
                        "symbol": symbol,
                        "timeframe": timeframe,
                        "exit_timestamp": str(candle["timestamp"]),
                        "bars_held": dz.state.bars_in_trade,
                    })
                    events.append(ev)
            if dz.state.remaining_fraction <= 1e-9:
                break

        floor, ceiling, info = dz.update_zone(
            candle=candle,
            history=hist_window,
            current_ai_prob=_as_float(row.get("xgb_probability"), 0.50),
            volume_profile=volume_profile,
        )
        post_floor = dz.state.current_floor
        post_ceiling = dz.state.current_ceiling
        zone_row = {
            "entry_id": row.get("entry_id"),
            "symbol": symbol,
            "timeframe": timeframe,
            "review_timestamp": str(candle["timestamp"]),
            "current_price": close_price,
            "side": side,
            "pre_update_floor": pre_floor,
            "pre_update_ceiling": pre_ceiling,
            "post_update_floor": post_floor,
            "post_update_ceiling": post_ceiling,
            "lower_bound": floor if side == "LONG" else dz.state.current_floor,
            "upper_bound": ceiling if side == "LONG" else dz.state.current_ceiling,
            "floor_distance_r_pre_update": (close_price - pre_floor) / max(dz.initial_risk_points, MIN_ATR_FLOOR) if side == "LONG" else (pre_ceiling - close_price) / max(dz.initial_risk_points, MIN_ATR_FLOOR),
            "floor_distance_r_post_update": (close_price - post_floor) / max(dz.initial_risk_points, MIN_ATR_FLOOR) if side == "LONG" else (post_ceiling - close_price) / max(dz.initial_risk_points, MIN_ATR_FLOOR),
            "floor_tightened_this_candle": bool(post_floor > pre_floor) if side == "LONG" else bool(post_ceiling < pre_ceiling),
            **info,
        }
        zone_rows.append(zone_row)

        if not PREVENT_SAME_CANDLE_FLOOR_LOOKAHEAD_EXIT:
            step_events = dz.in_zone_execution_logic(candle, hist_window)
            for ev in step_events:
                if ev.get("closed"):
                    ev.update({
                        "entry_id": row.get("entry_id"),
                        "symbol": symbol,
                        "timeframe": timeframe,
                        "exit_timestamp": str(candle["timestamp"]),
                        "bars_held": dz.state.bars_in_trade,
                    })
                    events.append(ev)
        if dz.state.remaining_fraction <= 1e-9:
            break

    if dz.state.remaining_fraction > 1e-9:
        last = ohlc.iloc[scan_end - 1]
        ev = dz._close_fraction(dz.state.remaining_fraction, _as_float(last.get("close")), "SCAN_LIMIT_MARKET_EXIT")
        ev.update({
            "entry_id": row.get("entry_id"),
            "symbol": symbol,
            "timeframe": timeframe,
            "exit_timestamp": str(last["timestamp"]),
            "bars_held": dz.state.bars_in_trade,
        })
        events.append(ev)

    diag.update({
        "entry_accepted_by_dynamic_zone": True,
        "virtual_orders_memory_state_used": VIRTUAL_ORDERS_MEMORY_STATE_USED,
        "pending_exchange_orders_used": PENDING_EXCHANGE_ORDERS_USED,
        "final_remaining_fraction": dz.state.remaining_fraction,
        "exit_event_sequence": "|".join(dz.state.exit_events),
        "realized_pnl_points": dz.state.realized_pnl_points,
        "realized_pnl_r": dz.state.realized_pnl_r,
        "bars_held": dz.state.bars_in_trade,
        "hard_exit_before_first_favorable_move": hard_exit_before_first_favorable_move,
        "hard_exit_before_tp1": hard_exit_before_tp1,
        "same_candle_floor_lookahead_prevention_enabled": PREVENT_SAME_CANDLE_FLOOR_LOOKAHEAD_EXIT,
        "tp1_dsl_locked_to_mfe_mae_objective": scorer_has_objective,
        "objective_alignment_hard_repair_enabled": OBJECTIVE_ALIGNMENT_HARD_REPAIR_ENABLED,
        "locked_tp1_price_used": aligned_tp1_price if scorer_has_objective else np.nan,
    })
    return diag, zone_rows, events

def run_true_dynamic_zone_entry_engine(
    professional_input_dir: str | Path,
    input_root: str | Path,
    output_dir: str | Path,
    opportunity_input_dir: str | Path | None = None,
    overwrite: bool = False,
    progress: bool = False,
) -> dict:
    professional_input_dir = Path(professional_input_dir)
    input_root = Path(input_root)
    output_dir = Path(output_dir)
    opportunity_input_dir = Path(opportunity_input_dir or (input_root / MFE_MAE_OPPORTUNITY_INPUT_DIR_DEFAULT))
    if output_dir.exists() and not overwrite:
        raise FileExistsError(f"{output_dir} exists; pass --overwrite")
    output_dir.mkdir(parents=True, exist_ok=True)

    dynamic, dynamic_paths, source_report = _load_dynamic(professional_input_dir)
    dynamic, mfe_mae_gate_info = _merge_mfe_mae_scores(dynamic, opportunity_input_dir)
    ohlc_map, manifest = _load_ohlc(input_root)

    trade_rows = []
    zone_rows: List[dict] = []
    event_rows: List[dict] = []
    diag_rows = []
    missing_groups = 0
    matched_entries = 0
    for _, row in dynamic.iterrows():
        key = (str(row["symbol"]).upper(), str(row["timeframe"]))
        frame = ohlc_map.get(key)
        if frame is None:
            missing_groups += 1
            diag_rows.append({
                "entry_id": row.get("entry_id"),
                "symbol": key[0],
                "timeframe": key[1],
                "entry_accepted_by_dynamic_zone": False,
                "entry_reject_reason": "MISSING_OHLC_GROUP",
            })
            continue
        matched_entries += 1
        diag, zones, events = _simulate_trade(row, frame)
        diag_rows.append(diag)
        zone_rows.extend(zones)
        event_rows.extend(events)

        if diag.get("entry_accepted_by_dynamic_zone") and events:
            exit_reasons = "|".join([str(e.get("exit_reason")) for e in events])
            trade_rows.append({
                "entry_id": row.get("entry_id"),
                "symbol": row.get("symbol"),
                "timeframe": row.get("timeframe"),
                "entry_timestamp": str(row.get("timestamp")),
                "engine_market_state": row.get("engine_market_state"),
                "selected_strategy": row.get("selected_strategy"),
                "mfe_mae_opportunity_score": row.get("mfe_mae_opportunity_score"),
                "execution_matrix_decision": row.get("execution_matrix_decision"),
                "virtual_position_size_multiplier": row.get("virtual_position_size_multiplier"),
                "tp1_expansion_multiplier": row.get("tp1_expansion_multiplier"),
                "dsl_strictness_multiplier": row.get("dsl_strictness_multiplier"),
                "position_side": diag.get("position_side"),
                "entry_price": diag.get("entry_price"),
                "atr_at_entry": diag.get("atr_at_entry"),
                "initial_floor": diag.get("initial_floor"),
                "initial_ceiling": diag.get("initial_ceiling"),
                "structural_rr": diag.get("structural_rr"),
                "range_position_score": diag.get("range_position_score"),
                "rejection_confirmation": diag.get("rejection_confirmation"),
                "breakout_risk_before_entry": diag.get("breakout_risk_before_entry"),
                "bars_held": diag.get("bars_held"),
                "exit_reason_sequence": exit_reasons,
                "tp1_free_ride_done": any("TP1_FREE_RIDE" in str(e.get("exit_reason")) for e in events),
                "tp2_structural_done": any("TP2_STRUCTURAL" in str(e.get("exit_reason")) for e in events),
                "search_for_exhaustion_exit": any("EXHAUSTION" in str(e.get("exit_reason")) for e in events),
                "vacuum_effect_seen": any(bool(z.get("vacuum_effect_active")) for z in zones),
                "true_dynamic_zone_realized_pnl_points": diag.get("realized_pnl_points"),
                "true_dynamic_zone_realized_pnl_r": diag.get("realized_pnl_r"),
                "virtual_position_open": False,
            })
        if progress and len(diag_rows) % 500 == 0:
            print(f"dynamic_zone_progress=entries_processed:{len(diag_rows)}")

    diagnostics = pd.DataFrame(diag_rows)
    trade_level = pd.DataFrame(trade_rows)
    zone_timeline = pd.DataFrame(zone_rows)
    event_level = pd.DataFrame(event_rows)

    if not trade_level.empty:
        net_pnl_points = float(trade_level["true_dynamic_zone_realized_pnl_points"].sum())
        net_pnl_r = float(trade_level["true_dynamic_zone_realized_pnl_r"].sum())
        win_rate = float((trade_level["true_dynamic_zone_realized_pnl_points"] > 0).mean() * 100.0)
        exit_text = trade_level["exit_reason_sequence"].astype(str)
        tp1_count = int(trade_level["tp1_free_ride_done"].sum())
        tp2_count = int(trade_level["tp2_structural_done"].sum())
        exhaustion_count = int(trade_level["search_for_exhaustion_exit"].sum())
        dsl_count = int(exit_text.str.contains("DYNAMIC_LOWER_ZONE_HARD_EXIT", na=False).sum())
        runner_count = int(exit_text.str.contains("TP3_RUNNER_CHANDELIER_EXIT", na=False).sum())
        time_count = int(exit_text.str.contains("TIME_STOP", na=False).sum())
        vacuum_count = int(trade_level["vacuum_effect_seen"].sum())
        attribution = (
            trade_level.groupby(["engine_market_state", "selected_strategy", "symbol", "timeframe"], dropna=False)
            .agg(
                trade_count=("entry_id", "count"),
                net_pnl_points=("true_dynamic_zone_realized_pnl_points", "sum"),
                net_pnl_r=("true_dynamic_zone_realized_pnl_r", "sum"),
                win_rate_percent=("true_dynamic_zone_realized_pnl_points", lambda s: float((s > 0).mean() * 100.0)),
                avg_structural_rr=("structural_rr", "mean"),
                avg_range_position=("range_position_score", "mean"),
            ).reset_index()
        )
    else:
        net_pnl_points = 0.0
        net_pnl_r = 0.0
        win_rate = 0.0
        tp1_count = tp2_count = exhaustion_count = dsl_count = runner_count = time_count = vacuum_count = 0
        attribution = pd.DataFrame()

    # r5-r3 objective-alignment and lower-bound diagnostics.
    if not diagnostics.empty:
        objective_cols = [c for c in [
            "entry_id", "symbol", "timeframe", "entry_timestamp", "position_side",
            "mfe_mae_gate_passed", "execution_matrix_decision", "mfe_mae_opportunity_score",
            "scorer_dsl_price", "scorer_tp1_price", "dynamic_zone_initial_dsl", "dynamic_zone_tp1_price",
            "dsl_alignment_diff_points", "tp1_alignment_diff_points", "objective_alignment_passed",
            "geometry_gate_original_accept", "geometry_gate_bypassed_after_mfe_mae_pass", "entry_reject_reason",
            "hard_exit_before_first_favorable_move", "hard_exit_before_tp1",
        ] if c in diagnostics.columns]
        objective_alignment = diagnostics[objective_cols].copy()
        accepted_series = diagnostics.get("entry_accepted_by_dynamic_zone", pd.Series(False, index=diagnostics.index)).astype(bool)
        gate_rejections = diagnostics[~accepted_series].copy()
    else:
        objective_alignment = pd.DataFrame()
        gate_rejections = pd.DataFrame()
    lower_bound_diagnostics = zone_timeline.copy()
    alignment_variant_diagnostics = pd.DataFrame([
        {
            "variant_id": variant,
            "diagnostic_only": True,
            "purpose": "Identify whether time decay, vacuum, AI conviction, or objective-locking is responsible for lower-bound exits; no performance approval is granted here.",
        }
        for variant in DIAGNOSTIC_VARIANTS
    ])

    total_entries = int(len(dynamic))
    coverage = float((matched_entries / total_entries) * 100.0) if total_entries else 0.0
    accepted_count = int(diagnostics.get("entry_accepted_by_dynamic_zone", pd.Series(dtype=bool)).sum()) if not diagnostics.empty else 0
    rejected_count = int(total_entries - accepted_count)
    mfe_mae_gate_pass_count = int(dynamic.get("mfe_mae_gate_passed", pd.Series(dtype=bool)).sum()) if not dynamic.empty else 0
    mfe_mae_gate_veto_count = int(total_entries - mfe_mae_gate_pass_count)
    sniper_setup_count = int(dynamic.get("execution_matrix_decision", pd.Series(dtype=str)).astype(str).eq("SNIPER_SETUP").sum()) if not dynamic.empty else 0
    standard_setup_count = int(dynamic.get("execution_matrix_decision", pd.Series(dtype=str)).astype(str).eq("STANDARD_SETUP").sum()) if not dynamic.empty else 0
    trash_setup_veto_count = int(dynamic.get("execution_matrix_decision", pd.Series(dtype=str)).astype(str).eq("TRASH_SETUP_VETO").sum()) if not dynamic.empty else 0
    if not diagnostics.empty:
        mfe_gate_mask = diagnostics.get("mfe_mae_gate_passed", pd.Series(False, index=diagnostics.index)).astype(bool)
        alignment_mask = diagnostics.get("objective_alignment_passed", pd.Series(False, index=diagnostics.index)).astype(bool)
        objective_alignment_coverage_percent = float((alignment_mask & mfe_gate_mask).sum() / max(int(mfe_gate_mask.sum()), 1) * 100.0)
        accepted_mask = diagnostics.get("entry_accepted_by_dynamic_zone", pd.Series(False, index=diagnostics.index)).astype(bool)
        geometry_bypassed_count = int((diagnostics.get("geometry_gate_bypassed_after_mfe_mae_pass", pd.Series(False, index=diagnostics.index)).astype(bool) & mfe_gate_mask).sum()) if "geometry_gate_bypassed_after_mfe_mae_pass" in diagnostics.columns else 0
        hard_exit_before_tp1_count = int((diagnostics.get("hard_exit_before_tp1", pd.Series(False, index=diagnostics.index)).astype(bool) & accepted_mask).sum()) if "hard_exit_before_tp1" in diagnostics.columns else 0
        hard_exit_before_first_favorable_move_count = int((diagnostics.get("hard_exit_before_first_favorable_move", pd.Series(False, index=diagnostics.index)).astype(bool) & accepted_mask).sum()) if "hard_exit_before_first_favorable_move" in diagnostics.columns else 0
    else:
        objective_alignment_coverage_percent = 0.0
        geometry_bypassed_count = 0
        hard_exit_before_tp1_count = 0
        hard_exit_before_first_favorable_move_count = 0
    if not lower_bound_diagnostics.empty:
        avg_initial_floor_distance_r = float(pd.to_numeric(lower_bound_diagnostics.get("floor_distance_r_pre_update", pd.Series(dtype=float)), errors="coerce").replace([np.inf, -np.inf], np.nan).mean())
        avg_post_update_floor_distance_r = float(pd.to_numeric(lower_bound_diagnostics.get("floor_distance_r_post_update", pd.Series(dtype=float)), errors="coerce").replace([np.inf, -np.inf], np.nan).mean())
        floor_tightened_count = int(lower_bound_diagnostics.get("floor_tightened_this_candle", pd.Series(False, index=lower_bound_diagnostics.index)).astype(bool).sum()) if "floor_tightened_this_candle" in lower_bound_diagnostics.columns else 0
    else:
        avg_initial_floor_distance_r = 0.0
        avg_post_update_floor_distance_r = 0.0
        floor_tightened_count = 0
    counter_scope_inconsistency = False
    if geometry_bypassed_count > mfe_mae_gate_pass_count:
        counter_scope_inconsistency = True
    if hard_exit_before_tp1_count > int(len(trade_level)):
        counter_scope_inconsistency = True
    if hard_exit_before_first_favorable_move_count > int(len(trade_level)):
        counter_scope_inconsistency = True

    tp1_dsl_alignment_failed_count = 0
    if not diagnostics.empty and "mfe_mae_gate_passed" in diagnostics.columns and "objective_alignment_passed" in diagnostics.columns:
        tp1_dsl_alignment_failed_count = int((diagnostics["mfe_mae_gate_passed"].astype(bool) & ~diagnostics["objective_alignment_passed"].astype(bool)).sum())

    blocker_summary = []
    if coverage < MIN_REQUIRED_OHLC_COVERAGE_PERCENT:
        blocker_summary.append("DYNAMIC_ZONE_OHLC_COVERAGE_BELOW_MINIMUM")
    if ALLOW_ONLY_MFE_MAE_ALLOWED_ENTRIES and not bool(mfe_mae_gate_info.get("mfe_mae_scores_loaded", False)):
        blocker_summary.append("MFE_MAE_OPPORTUNITY_SCORES_NOT_LOADED")
    if ALLOW_ONLY_MFE_MAE_ALLOWED_ENTRIES and mfe_mae_gate_pass_count == 0:
        blocker_summary.append("MFE_MAE_OPPORTUNITY_GATE_NO_ALLOWED_ENTRIES")
    if mfe_mae_gate_pass_count > 0 and objective_alignment_coverage_percent < MIN_OBJECTIVE_ALIGNMENT_COVERAGE_PERCENT:
        blocker_summary.append(OBJECTIVE_ALIGNMENT_BELOW_MINIMUM_BLOCKER)
    if tp1_dsl_alignment_failed_count > 0:
        blocker_summary.append(TP1_DSL_ALIGNMENT_FAILED_BLOCKER)
    if counter_scope_inconsistency:
        blocker_summary.append(COUNTER_SCOPE_INCONSISTENCY_BLOCKER)
    if not trade_level.empty:
        invalid_r_count = int((trade_level["true_dynamic_zone_realized_pnl_r"].abs() > MAX_ABS_TRADE_R * 3).sum())
        sign_mismatch = int(((trade_level["true_dynamic_zone_realized_pnl_points"] > 0) != (trade_level["true_dynamic_zone_realized_pnl_r"] > 0)).sum())
    else:
        invalid_r_count = 0
        sign_mismatch = 0
    if invalid_r_count:
        blocker_summary.append("DYNAMIC_ZONE_R_OVERFLOW_SUSPECT")
    if sign_mismatch:
        blocker_summary.append("DYNAMIC_ZONE_PNL_R_SIGN_MISMATCH")

    decision = "TRUE_DYNAMIC_ZONE_ENTRY_ENGINE_READY_FOR_OBJECTIVE_REVALIDATION"
    if blocker_summary:
        decision = "TRUE_DYNAMIC_ZONE_ENTRY_ENGINE_HELD_FOR_INTEGRITY_REPAIR"

    # Persist outputs.
    trade_level_path = output_dir / TRADE_LEVEL_FILENAME
    zone_path = output_dir / ZONE_TIMELINE_FILENAME
    diagnostics_path = output_dir / ENTRY_DIAGNOSTICS_FILENAME
    manifest_path = output_dir / OHLC_COVERAGE_FILENAME
    attribution_path = output_dir / ATTRIBUTION_FILENAME
    objective_alignment_path = output_dir / OBJECTIVE_ALIGNMENT_FILENAME
    lower_bound_diagnostics_path = output_dir / LOWER_BOUND_DIAGNOSTICS_FILENAME
    gate_rejection_diagnostics_path = output_dir / GATE_REJECTION_DIAGNOSTICS_FILENAME
    alignment_variant_diagnostics_path = output_dir / ALIGNMENT_VARIANT_DIAGNOSTICS_FILENAME
    report_path = output_dir / REPORT_FILENAME

    trade_level.to_csv(trade_level_path, index=False)
    zone_timeline.to_csv(zone_path, index=False)
    diagnostics.to_csv(diagnostics_path, index=False)
    manifest.to_csv(manifest_path, index=False)
    attribution.to_csv(attribution_path, index=False)
    objective_alignment.to_csv(objective_alignment_path, index=False)
    lower_bound_diagnostics.to_csv(lower_bound_diagnostics_path, index=False)
    gate_rejections.to_csv(gate_rejection_diagnostics_path, index=False)
    alignment_variant_diagnostics.to_csv(alignment_variant_diagnostics_path, index=False)

    report = {
        "professional_exit_rr_status": "TRUE_DYNAMIC_ZONE_ENTRY_ENGINE_COMPLETED",
        "professional_exit_rr_decision": decision,
        "version": VERSION,
        "implementation_scope": IMPLEMENTATION_SCOPE,
        "real_data_only": REAL_DATA_ONLY,
        "virtual_trader_only": VIRTUAL_TRADER_ONLY,
        "real_money_execution_enabled": REAL_MONEY_EXECUTION_ENABLED,
        "real_order_request_created": REAL_ORDER_REQUEST_CREATED,
        "live_trading_enabled": LIVE_TRADING_ENABLED,
        "pending_exchange_orders_used": PENDING_EXCHANGE_ORDERS_USED,
        "virtual_orders_memory_state_used": VIRTUAL_ORDERS_MEMORY_STATE_USED,
        "dynamic_zone_class_implemented": True,
        "lower_bound_formula": "Long: max(previous_lower, current_price - sigma*ATR*alpha_time*ai_factor); Short: min(previous_upper_stop, current_price + sigma*ATR*alpha_time*ai_factor)",
        "upper_bound_formula": "nearest_HVN_from_volume_profile +/- 0.5*ATR",
        "search_for_exhaustion_state_implemented": True,
        "vacuum_effect_implemented": True,
        "input_record_count": int(len(dynamic)),
        "mfe_mae_opportunity_gate_integrated": True,
        "mfe_mae_scores_loaded": bool(mfe_mae_gate_info.get("mfe_mae_scores_loaded", False)),
        "mfe_mae_score_source_file": mfe_mae_gate_info.get("mfe_mae_score_source_file", ""),
        "mfe_mae_score_record_count": int(mfe_mae_gate_info.get("mfe_mae_score_record_count", 0)),
        "mfe_mae_score_merge_match_count": int(mfe_mae_gate_info.get("mfe_mae_score_merge_match_count", 0)),
        "mfe_mae_gate_pass_count": mfe_mae_gate_pass_count,
        "mfe_mae_gate_veto_count": mfe_mae_gate_veto_count,
        "objective_alignment_coverage_percent": round(objective_alignment_coverage_percent, 6),
        "tp1_dsl_alignment_failed_count": tp1_dsl_alignment_failed_count,
        "counter_scope_inconsistency": counter_scope_inconsistency,
        "scoped_diagnostics_fix_enabled": SCOPED_DIAGNOSTICS_FIX_ENABLED,
        "objective_alignment_hard_repair_enabled": OBJECTIVE_ALIGNMENT_HARD_REPAIR_ENABLED,
        "geometry_gate_bypassed_after_mfe_mae_pass_count": geometry_bypassed_count,
        "same_candle_floor_lookahead_prevention_enabled": PREVENT_SAME_CANDLE_FLOOR_LOOKAHEAD_EXIT,
        "hard_exit_before_tp1_count": hard_exit_before_tp1_count,
        "hard_exit_before_first_favorable_move_count": hard_exit_before_first_favorable_move_count,
        "average_floor_distance_r_pre_update": avg_initial_floor_distance_r,
        "average_floor_distance_r_post_update": avg_post_update_floor_distance_r,
        "floor_tightened_candle_count": floor_tightened_count,
        "sniper_setup_count": sniper_setup_count,
        "standard_setup_count": standard_setup_count,
        "trash_setup_veto_count": trash_setup_veto_count,
        "accepted_ohlc_file_count": int(len(ohlc_map)),
        "dynamic_entry_count": total_entries,
        "matched_entry_count": int(matched_entries),
        "missing_entry_count": int(total_entries - matched_entries),
        "ohlc_entry_coverage_percent": round(coverage, 6),
        "dynamic_zone_entry_accepted_count": accepted_count,
        "dynamic_zone_entry_rejected_count": rejected_count,
        "virtual_trade_count": int(len(trade_level)),
        "tp1_free_ride_exit_count": tp1_count,
        "tp2_structural_liquidity_exit_count": tp2_count,
        "search_for_exhaustion_exit_count": exhaustion_count,
        "dynamic_lower_zone_hard_exit_count": dsl_count,
        "chandelier_runner_exit_count": runner_count,
        "time_stop_exit_count": time_count,
        "vacuum_effect_trade_count": vacuum_count,
        "exit_rr_virtual_net_pnl_points": net_pnl_points,
        "exit_rr_virtual_net_pnl_r": net_pnl_r,
        "win_rate_percent": win_rate,
        "invalid_r_count": invalid_r_count,
        "pnl_r_sign_mismatch_count": sign_mismatch,
        "blocker_summary": blocker_summary,
        "output_files": {
            "trade_level": str(trade_level_path),
            "zone_timeline": str(zone_path),
            "entry_diagnostics": str(diagnostics_path),
            "ohlc_coverage_manifest": str(manifest_path),
            "attribution": str(attribution_path),
            "objective_alignment": str(objective_alignment_path),
            "lower_bound_diagnostics": str(lower_bound_diagnostics_path),
            "gate_rejection_diagnostics": str(gate_rejection_diagnostics_path),
            "alignment_variant_diagnostics": str(alignment_variant_diagnostics_path),
            "report": str(report_path),
        },
    }
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"professional_exit_rr_status={report['professional_exit_rr_status']}")
    print(f"professional_exit_rr_decision={report['professional_exit_rr_decision']}")
    print(f"mfe_mae_scores_loaded={report['mfe_mae_scores_loaded']}")
    print(f"mfe_mae_score_merge_match_count={report['mfe_mae_score_merge_match_count']}")
    print(f"mfe_mae_gate_pass_count={report['mfe_mae_gate_pass_count']}")
    print(f"mfe_mae_gate_veto_count={report['mfe_mae_gate_veto_count']}")
    print(f"objective_alignment_coverage_percent={report['objective_alignment_coverage_percent']}")
    print(f"tp1_dsl_alignment_failed_count={report['tp1_dsl_alignment_failed_count']}")
    print(f"counter_scope_inconsistency={report['counter_scope_inconsistency']}")
    print(f"geometry_gate_bypassed_after_mfe_mae_pass_count={report['geometry_gate_bypassed_after_mfe_mae_pass_count']}")
    print(f"hard_exit_before_tp1_count={report['hard_exit_before_tp1_count']}")
    print(f"hard_exit_before_first_favorable_move_count={report['hard_exit_before_first_favorable_move_count']}")
    print(f"sniper_setup_count={report['sniper_setup_count']}")
    print(f"standard_setup_count={report['standard_setup_count']}")
    print(f"trash_setup_veto_count={report['trash_setup_veto_count']}")
    print(f"accepted_ohlc_file_count={report['accepted_ohlc_file_count']}")
    print(f"dynamic_entry_count={report['dynamic_entry_count']}")
    print(f"matched_entry_count={report['matched_entry_count']}")
    print(f"missing_entry_count={report['missing_entry_count']}")
    print(f"ohlc_entry_coverage_percent={report['ohlc_entry_coverage_percent']}")
    print(f"dynamic_zone_entry_accepted_count={report['dynamic_zone_entry_accepted_count']}")
    print(f"dynamic_zone_entry_rejected_count={report['dynamic_zone_entry_rejected_count']}")
    print(f"virtual_trade_count={report['virtual_trade_count']}")
    print(f"tp1_free_ride_exit_count={report['tp1_free_ride_exit_count']}")
    print(f"tp2_structural_liquidity_exit_count={report['tp2_structural_liquidity_exit_count']}")
    print(f"search_for_exhaustion_exit_count={report['search_for_exhaustion_exit_count']}")
    print(f"dynamic_lower_zone_hard_exit_count={report['dynamic_lower_zone_hard_exit_count']}")
    print(f"chandelier_runner_exit_count={report['chandelier_runner_exit_count']}")
    print(f"time_stop_exit_count={report['time_stop_exit_count']}")
    print(f"vacuum_effect_trade_count={report['vacuum_effect_trade_count']}")
    print(f"exit_rr_virtual_net_pnl_points={report['exit_rr_virtual_net_pnl_points']}")
    print(f"exit_rr_virtual_net_pnl_r={report['exit_rr_virtual_net_pnl_r']}")
    print(f"blocker_summary={report['blocker_summary']}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--professional-input-dir", required=True)
    parser.add_argument("--input-root", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--opportunity-input-dir", default=None)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_true_dynamic_zone_entry_engine(
        professional_input_dir=args.professional_input_dir,
        input_root=args.input_root,
        output_dir=args.output_dir,
        opportunity_input_dir=args.opportunity_input_dir,
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
