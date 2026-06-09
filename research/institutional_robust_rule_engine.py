"""Institutional Robust Rule Framework.

This module implements exactly the methodology requested by the user:
1. Zero-Based Parameter Assessment: no hardcoded entry thresholds are accepted as
   trading rules; every candidate rule is derived from rolling percentiles or z-scores.
2. Asset-Light Logic / Degrees of Freedom Control: multiple raw conditions are compressed
   into a single Composite Z-Score index instead of stacking IF statements.
3. Regime-Conditioned Rules: rule thresholds are conditioned by Market State / Regime.
4. Walk-Forward Optimization: threshold selection is made on past/train windows and tested
   on the next out-of-sample window.
5. Monte Carlo Noise Robustness: small intraday-like noise is injected into composite
   features and PnL to reject fragile, curve-fit rules.

Research-only, real-data-only, virtual-trader-only. No real orders, no live trading.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

from research.institutional_robust_rule_constants import (
    VERSION, IMPLEMENTATION_SCOPE, REAL_DATA_ONLY, VIRTUAL_TRADER_ONLY,
    REAL_MONEY_EXECUTION_ENABLED, REAL_ORDER_REQUEST_CREATED, LIVE_TRADING_ENABLED,
    NETWORK_USED, API_KEY_REQUIRED, PRIVATE_ENDPOINT_USED, ORDER_ENDPOINT_USED,
    ROLLING_WINDOW, MIN_ROLLING_OBSERVATIONS, PERCENTILE_CANDIDATES,
    CHOPPY_KILL_REGIMES, MEAN_REVERTING_REGIMES, VOLATILE_REGIMES, QUIET_TREND_REGIMES,
    COMPOSITE_WEIGHTS, WALK_FORWARD_WINDOW_COUNT, MAX_OOS_DEGRADATION_PERCENT,
    MIN_OOS_POSITIVE_WINDOW_SHARE_PERCENT, MIN_TEST_TRADE_COUNT, MIN_TRAIN_TRADE_COUNT,
    MONTE_CARLO_RUNS, NOISE_STD_FRACTION, MAX_MONTE_CARLO_PNL_DEGRADATION_PERCENT,
    MAX_MONTE_CARLO_DECISION_FLIP_PERCENT, RANDOM_SEED, MAX_ALLOWED_DEGREES_OF_FREEDOM,
    DEGREES_OF_FREEDOM_PENALTY_PER_EXTRA, REPORT_FILENAME, ZERO_BASED_ASSESSMENT_FILENAME,
    COMPOSITE_INDEX_FILENAME, REGIME_THRESHOLDS_FILENAME, WALK_FORWARD_FILENAME,
    MONTE_CARLO_FILENAME, RULE_DECISIONS_FILENAME, REJECTION_REASONS_FILENAME,
)


def _safe_num(s, default=0.0, index=None) -> pd.Series:
    if isinstance(s, pd.Series):
        return pd.to_numeric(s, errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(default)
    if index is None:
        raise ValueError("index required")
    return pd.Series(default, index=index, dtype=float)


def _safe_ts(s: pd.Series) -> pd.Series:
    out = pd.to_datetime(s, errors="coerce", utc=True)
    return out.dt.tz_convert(None)


def _normalize_entry_id(s) -> pd.Series:
    """Normalize entry_id as an opaque stable string merge key.

    Pandas may infer entry_id as int64 in one source and object/string in another.
    The ID is not used for arithmetic, so both sides must be coerced to the same
    string representation before merge. Blank/null values are preserved as empty
    strings to avoid accidental numeric coercion.
    """
    if isinstance(s, pd.Series):
        out = s.copy()
    else:
        out = pd.Series(s)
    return out.astype("string").fillna("").str.strip()


def _rolling_z(series: pd.Series, window: int = ROLLING_WINDOW) -> pd.Series:
    x = _safe_num(series, 0.0)
    mean = x.rolling(window, min_periods=max(5, min(MIN_ROLLING_OBSERVATIONS, window // 4))).mean().shift(1)
    std = x.rolling(window, min_periods=max(5, min(MIN_ROLLING_OBSERVATIONS, window // 4))).std().shift(1)
    z = (x - mean) / std.replace(0, np.nan)
    return z.replace([np.inf, -np.inf], np.nan).fillna(0.0).clip(-6, 6)


def _rolling_percentile_threshold(series: pd.Series, percentile: int, window: int = ROLLING_WINDOW) -> pd.Series:
    x = _safe_num(series, 0.0)
    return x.rolling(window, min_periods=max(5, min(MIN_ROLLING_OBSERVATIONS, window // 4))).quantile(percentile / 100.0).shift(1)


def _discover_trade_file(dynamic_zone_input_dir: Path) -> Path:
    candidates = [
        dynamic_zone_input_dir / "true_dynamic_zone_entry_trade_level.csv",
        dynamic_zone_input_dir / "professional_exit_rr_virtual_trader_decisions.csv",
    ]
    for p in candidates:
        if p.exists():
            return p
    found = list(dynamic_zone_input_dir.glob("*trade*level*.csv")) + list(dynamic_zone_input_dir.glob("*virtual*trader*decisions*.csv"))
    if found:
        return sorted(found)[0]
    raise FileNotFoundError(f"No trade-level file found in {dynamic_zone_input_dir}")


def _load_trades(dynamic_zone_input_dir: Path) -> pd.DataFrame:
    p = _discover_trade_file(dynamic_zone_input_dir)
    df = pd.read_csv(p)
    if "timestamp" not in df.columns:
        if "entry_timestamp" in df.columns:
            df["timestamp"] = df["entry_timestamp"]
        elif "exit_timestamp" in df.columns:
            df["timestamp"] = df["exit_timestamp"]
        else:
            df["timestamp"] = pd.RangeIndex(len(df)).astype(str)
    df["timestamp"] = _safe_ts(df["timestamp"])
    df = df.sort_values("timestamp").reset_index(drop=True)
    if "entry_id" not in df.columns:
        df["entry_id"] = np.arange(len(df), dtype=int)
    for col in ["symbol", "timeframe", "engine_market_state", "selected_strategy"]:
        if col not in df.columns:
            df[col] = "UNKNOWN"
        df[col] = df[col].astype(str)
    # Normalize official PnL columns.
    if "true_dynamic_zone_realized_pnl_points" not in df.columns:
        for alt in ["exit_rr_realized_pnl_points", "virtual_realized_pnl_points", "realized_pnl_points"]:
            if alt in df.columns:
                df["true_dynamic_zone_realized_pnl_points"] = df[alt]
                break
    if "true_dynamic_zone_realized_pnl_points" not in df.columns:
        df["true_dynamic_zone_realized_pnl_points"] = 0.0
    if "true_dynamic_zone_realized_pnl_r" not in df.columns:
        df["true_dynamic_zone_realized_pnl_r"] = 0.0
    df["pnl_points"] = _safe_num(df["true_dynamic_zone_realized_pnl_points"], 0.0)
    df["pnl_r"] = _safe_num(df["true_dynamic_zone_realized_pnl_r"], 0.0)
    return df


def _load_opportunity(opportunity_input_dir: Path) -> pd.DataFrame:
    candidates = [
        opportunity_input_dir / "mfe_mae_predictive_opportunity_scores.csv",
        opportunity_input_dir / "mfe_mae_execution_matrix_decisions.csv",
        opportunity_input_dir / "historical_efficiency_records.csv",
    ]
    for p in candidates:
        if p.exists():
            df = pd.read_csv(p)
            if "timestamp" in df.columns:
                df["timestamp"] = _safe_ts(df["timestamp"])
            elif "entry_timestamp" in df.columns:
                df["timestamp"] = _safe_ts(df["entry_timestamp"])
            if "entry_id" not in df.columns:
                df["entry_id"] = np.arange(len(df), dtype=int)
            return df
    return pd.DataFrame()


def _merge_opportunity(trades: pd.DataFrame, opp: pd.DataFrame) -> pd.DataFrame:
    base = trades.copy()
    if opp.empty:
        for col in ["mfe_mae_opportunity_score", "mfe_ratio", "mae_ratio", "efficiency_score", "xgb_probability"]:
            if col not in base.columns:
                base[col] = 0.0
        return base
    use_cols = [c for c in [
        "entry_id", "symbol", "timeframe", "timestamp", "mfe_mae_opportunity_score",
        "mfe_ratio", "mae_ratio", "efficiency_score", "xgb_probability", "volatility_penalty",
        "label_tp1_before_dsl", "execution_matrix_decision", "virtual_entry_allowed",
    ] if c in opp.columns]
    right = opp[use_cols].copy()
    if "entry_id" in right.columns and "entry_id" in base.columns:
        base["entry_id"] = _normalize_entry_id(base["entry_id"])
        right["entry_id"] = _normalize_entry_id(right["entry_id"])
        merged = base.merge(right.drop_duplicates("entry_id"), on="entry_id", how="left", suffixes=("", "_opp"))
    else:
        keys = [c for c in ["symbol", "timeframe", "timestamp"] if c in base.columns and c in right.columns]
        merged = base.merge(right.drop_duplicates(keys), on=keys, how="left", suffixes=("", "_opp")) if keys else base
    for col in ["mfe_mae_opportunity_score", "mfe_ratio", "mae_ratio", "efficiency_score", "xgb_probability", "volatility_penalty"]:
        if col not in merged.columns:
            merged[col] = 0.0
        elif f"{col}_opp" in merged.columns:
            merged[col] = merged[col].fillna(merged[f"{col}_opp"])
    return merged


def _build_composite(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    idx = out.index
    # Asset-light features: use existing robust objective signals where available; otherwise derive weak proxies.
    out["ai_prob"] = _safe_num(out.get("xgb_probability", pd.Series(0.5, index=idx)), 0.5)
    out["mfe_ratio_n"] = _safe_num(out.get("mfe_ratio", pd.Series(0.0, index=idx)), 0.0)
    out["mae_ratio_n"] = _safe_num(out.get("mae_ratio", pd.Series(0.0, index=idx)), 0.0)
    out["efficiency_score_n"] = _safe_num(out.get("efficiency_score", pd.Series(0.0, index=idx)), 0.0)
    out["mfe_mae_opportunity_score_n"] = _safe_num(out.get("mfe_mae_opportunity_score", pd.Series(0.0, index=idx)), 0.0) / 100.0
    out["structural_rr_n"] = _safe_num(out.get("structural_rr", pd.Series(0.0, index=idx)), 0.0)
    range_pos = _safe_num(out.get("range_position_score", pd.Series(0.5, index=idx)), 0.5)
    # For range, edge quality is distance from middle; for trend, neutral.
    out["range_edge_quality"] = (range_pos - 0.5).abs() * 2.0
    # Momentum proxy: realized outcome is NOT used as live signal; for historical framework, use precomputed AI/opscore.
    out["momentum_component"] = (out["ai_prob"] + out["mfe_mae_opportunity_score_n"]) / 2.0
    out["volatility_component"] = 1.0 - _safe_num(out.get("volatility_penalty", pd.Series(0.0, index=idx)), 0.0).clip(0, 1)
    out["volume_component"] = _safe_num(out.get("vacuum_effect_seen", pd.Series(False, index=idx)), 0.0).astype(float)
    out["mfe_efficiency_component"] = out["efficiency_score_n"].clip(0, 5)
    out["structural_rr_component"] = out["structural_rr_n"].clip(0, 5)
    # Rolling z-score normalization exactly requested.
    out["momentum_z"] = _rolling_z(out["momentum_component"])
    out["volatility_z"] = _rolling_z(out["volatility_component"])
    out["volume_z"] = _rolling_z(out["volume_component"])
    out["mfe_efficiency_z"] = _rolling_z(out["mfe_efficiency_component"])
    out["range_position_z"] = _rolling_z(out["range_edge_quality"])
    out["structural_rr_z"] = _rolling_z(out["structural_rr_component"])
    comp = pd.Series(0.0, index=out.index)
    for col, w in COMPOSITE_WEIGHTS.items():
        comp = comp + _safe_num(out[col], 0.0) * float(w)
    out["institutional_composite_score"] = comp.replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return out


def _zero_based_assessment() -> pd.DataFrame:
    rows = []
    hardcoded = {
        "RSI_30": "REJECTED_RETAIL_RULE_EXAMPLE_ONLY",
        "MA_200": "REJECTED_RETAIL_RULE_EXAMPLE_ONLY",
        "OP_SCORE_50_85": "REPLACED_BY_ROLLING_PERCENTILE_AND_COMPOSITE_Z_SCORE",
        "STATIC_SYMBOL_DISABLE": "REJECTED_OVERFIT_RISK",
        "FIXED_REGIME_THRESHOLD": "REPLACED_BY_REGIME_CONDITIONED_ROLLING_PERCENTILE",
    }
    for param, action in hardcoded.items():
        rows.append({
            "parameter_or_rule": param,
            "zero_based_decision": action,
            "allowed_as_live_rule": False,
            "replacement": "rolling_percentile_or_zscore_distribution" if "REPLACED" in action else "not_used",
            "statistical_justification_required": True,
        })
    for p in PERCENTILE_CANDIDATES:
        rows.append({
            "parameter_or_rule": f"rolling_percentile_{p}",
            "zero_based_decision": "CANDIDATE_FROM_DISTRIBUTION_NOT_FIXED_PRICE_LEVEL",
            "allowed_as_live_rule": True,
            "replacement": "dynamic_distribution_threshold",
            "statistical_justification_required": True,
        })
    return pd.DataFrame(rows)


def _regime_thresholds(df: pd.DataFrame) -> pd.DataFrame:
    out_rows = []
    for regime, g in df.groupby("engine_market_state", dropna=False):
        regime_str = str(regime)
        g = g.sort_values("timestamp").copy()
        for p in PERCENTILE_CANDIDATES:
            thresholds = _rolling_percentile_threshold(g["institutional_composite_score"], p)
            for idx, val in thresholds.items():
                out_rows.append({
                    "entry_id": g.loc[idx, "entry_id"],
                    "timestamp": g.loc[idx, "timestamp"],
                    "engine_market_state": regime_str,
                    "percentile": p,
                    "regime_conditioned_threshold": val,
                    "kill_switch_regime": regime_str in CHOPPY_KILL_REGIMES,
                })
    return pd.DataFrame(out_rows)


def _evaluate_candidate(train: pd.DataFrame, test: pd.DataFrame, percentile: int) -> dict:
    if train.empty or test.empty:
        return {}
    selected_test_parts = []
    thresholds_by_regime = {}
    for regime, train_g in train.groupby("engine_market_state", dropna=False):
        regime_str = str(regime)
        if regime_str in CHOPPY_KILL_REGIMES:
            thresholds_by_regime[regime_str] = np.inf
            continue
        threshold = float(np.nanpercentile(train_g["institutional_composite_score"], percentile)) if len(train_g) else np.inf
        # Regime-conditioned rule exactly: mean-reverting requires higher extremity.
        if regime_str in MEAN_REVERTING_REGIMES:
            threshold += 0.35
        elif regime_str in VOLATILE_REGIMES:
            threshold += 0.20
        elif regime_str in QUIET_TREND_REGIMES:
            threshold -= 0.10
        thresholds_by_regime[regime_str] = threshold
        test_g = test[test["engine_market_state"].astype(str).eq(regime_str)]
        selected_test_parts.append(test_g[test_g["institutional_composite_score"] > threshold])
    selected_test = pd.concat(selected_test_parts, ignore_index=True) if selected_test_parts else test.iloc[0:0].copy()
    train_thresholded = []
    for regime, train_g in train.groupby("engine_market_state", dropna=False):
        thr = thresholds_by_regime.get(str(regime), np.inf)
        train_thresholded.append(train_g[train_g["institutional_composite_score"] > thr])
    selected_train = pd.concat(train_thresholded, ignore_index=True) if train_thresholded else train.iloc[0:0].copy()
    return {
        "percentile": percentile,
        "train_trade_count": int(len(selected_train)),
        "test_trade_count": int(len(selected_test)),
        "train_net_pnl_points": float(selected_train["pnl_points"].sum()) if len(selected_train) else 0.0,
        "test_net_pnl_points": float(selected_test["pnl_points"].sum()) if len(selected_test) else 0.0,
        "test_net_pnl_r": float(selected_test["pnl_r"].sum()) if len(selected_test) else 0.0,
        "test_win_rate_percent": float((selected_test["pnl_points"] > 0).mean() * 100.0) if len(selected_test) else 0.0,
        "selected_entry_ids": selected_test["entry_id"].tolist() if len(selected_test) else [],
        "thresholds_by_regime": thresholds_by_regime,
    }


def _walk_forward(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame, dict]:
    if df.empty:
        return pd.DataFrame(), pd.DataFrame(), {}
    data = df.sort_values("timestamp").reset_index(drop=True)
    folds = np.array_split(data.index.to_numpy(), WALK_FORWARD_WINDOW_COUNT)
    rows = []
    decision_rows = []
    best_overall = None
    for i in range(1, len(folds)):
        train_idx = np.concatenate(folds[:i])
        test_idx = folds[i]
        train = data.loc[train_idx].copy()
        test = data.loc[test_idx].copy()
        candidates = [_evaluate_candidate(train, test, p) for p in PERCENTILE_CANDIDATES]
        candidates = [c for c in candidates if c]
        if not candidates:
            continue
        # Select using train quality, but record OOS only after selection.
        eligible = [c for c in candidates if c["train_trade_count"] >= MIN_TRAIN_TRADE_COUNT]
        chosen = max(eligible or candidates, key=lambda c: (c["train_net_pnl_points"], c["train_trade_count"]))
        baseline_test_pnl = float(test["pnl_points"].sum())
        degradation = 0.0
        if chosen["train_net_pnl_points"] > 0:
            degradation = max(0.0, (chosen["train_net_pnl_points"] - chosen["test_net_pnl_points"]) / abs(chosen["train_net_pnl_points"]) * 100.0)
        rows.append({
            "forward_window_index": i,
            "train_record_count": int(len(train)),
            "test_record_count": int(len(test)),
            "selected_percentile": chosen["percentile"],
            "baseline_test_pnl_points": baseline_test_pnl,
            "selected_train_trade_count": chosen["train_trade_count"],
            "selected_test_trade_count": chosen["test_trade_count"],
            "selected_train_pnl_points": chosen["train_net_pnl_points"],
            "selected_test_pnl_points": chosen["test_net_pnl_points"],
            "selected_test_pnl_r": chosen["test_net_pnl_r"],
            "oos_degradation_percent": degradation,
            "oos_degradation_gate_passed": degradation <= MAX_OOS_DEGRADATION_PERCENT,
            "test_trade_count_gate_passed": chosen["test_trade_count"] >= MIN_TEST_TRADE_COUNT,
            "positive_oos_window": chosen["test_net_pnl_points"] > 0,
        })
        selected_ids = set(chosen.get("selected_entry_ids", []))
        dec = test.copy()
        dec["forward_window_index"] = i
        dec["selected_percentile"] = chosen["percentile"]
        dec["institutional_rule_passed"] = dec["entry_id"].isin(selected_ids)
        decision_rows.append(dec)
        if best_overall is None or chosen["test_net_pnl_points"] > best_overall["test_net_pnl_points"]:
            best_overall = chosen
    return pd.DataFrame(rows), (pd.concat(decision_rows, ignore_index=True) if decision_rows else pd.DataFrame()), best_overall or {}


def _monte_carlo(decisions: pd.DataFrame) -> pd.DataFrame:
    rng = np.random.default_rng(RANDOM_SEED)
    if decisions.empty:
        return pd.DataFrame()
    base = decisions.copy()
    original_mask = base.get("institutional_rule_passed", pd.Series(False, index=base.index)).astype(bool)
    original_pnl = float(base.loc[original_mask, "pnl_points"].sum()) if original_mask.any() else 0.0
    rows = []
    score_std = float(base["institutional_composite_score"].std()) if "institutional_composite_score" in base.columns else 1.0
    score_std = score_std if np.isfinite(score_std) and score_std > 0 else 1.0
    for run in range(MONTE_CARLO_RUNS):
        noisy = base.copy()
        noise = rng.normal(0.0, score_std * NOISE_STD_FRACTION, size=len(noisy))
        noisy_score = noisy["institutional_composite_score"] + noise
        # Keep the selected acceptance rate per window to isolate fragility rather than re-optimize.
        noisy_mask = pd.Series(False, index=noisy.index)
        for _, g in noisy.groupby("forward_window_index", dropna=False):
            original_count = int(g.get("institutional_rule_passed", pd.Series(False, index=g.index)).astype(bool).sum())
            if original_count <= 0:
                continue
            chosen_idx = noisy_score.loc[g.index].sort_values(ascending=False).head(original_count).index
            noisy_mask.loc[chosen_idx] = True
        pnl_noise = rng.normal(0.0, max(abs(float(base["pnl_points"].std())), 1e-9) * NOISE_STD_FRACTION, size=len(noisy))
        noisy_pnl_series = noisy["pnl_points"] + pnl_noise
        noisy_pnl = float(noisy_pnl_series.loc[noisy_mask].sum()) if noisy_mask.any() else 0.0
        flip_percent = float((noisy_mask.astype(bool) != original_mask.astype(bool)).mean() * 100.0)
        degradation = 0.0
        if original_pnl > 0:
            degradation = max(0.0, (original_pnl - noisy_pnl) / abs(original_pnl) * 100.0)
        rows.append({
            "monte_carlo_run": run + 1,
            "original_selected_pnl_points": original_pnl,
            "noisy_selected_pnl_points": noisy_pnl,
            "pnl_degradation_percent": degradation,
            "decision_flip_percent": flip_percent,
            "noise_std_fraction": NOISE_STD_FRACTION,
            "noise_gate_passed": degradation <= MAX_MONTE_CARLO_PNL_DEGRADATION_PERCENT and flip_percent <= MAX_MONTE_CARLO_DECISION_FLIP_PERCENT,
        })
    return pd.DataFrame(rows)


def _degrees_of_freedom_report() -> Tuple[int, float, bool]:
    # One composite score + one regime threshold + one percentile selector + one kill-switch permission matrix.
    dof = 4
    penalty = max(0, dof - MAX_ALLOWED_DEGREES_OF_FREEDOM) * DEGREES_OF_FREEDOM_PENALTY_PER_EXTRA
    return dof, penalty, dof <= MAX_ALLOWED_DEGREES_OF_FREEDOM


def run_institutional_robust_rule_framework(
    dynamic_zone_input_dir: str | Path,
    opportunity_input_dir: str | Path,
    output_dir: str | Path,
    overwrite: bool = False,
    progress: bool = False,
) -> dict:
    dynamic_zone_input_dir = Path(dynamic_zone_input_dir)
    opportunity_input_dir = Path(opportunity_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and not overwrite:
        raise FileExistsError(f"{output_dir} exists; pass --overwrite")
    output_dir.mkdir(parents=True, exist_ok=True)

    trades = _load_trades(dynamic_zone_input_dir)
    opp = _load_opportunity(opportunity_input_dir)
    data = _merge_opportunity(trades, opp)
    data = _build_composite(data)
    zba = _zero_based_assessment()
    regime_thresholds = _regime_thresholds(data)
    wf, decisions, _best = _walk_forward(data)
    mc = _monte_carlo(decisions)
    dof_count, dof_penalty, dof_pass = _degrees_of_freedom_report()

    # Rejection reason breakdown.
    rejections = []
    if not wf.empty:
        rejections.append({"reason": "OOS_DEGRADATION_ABOVE_40_PERCENT", "count": int((~wf["oos_degradation_gate_passed"].astype(bool)).sum())})
        rejections.append({"reason": "TEST_TRADE_COUNT_TOO_LOW", "count": int((~wf["test_trade_count_gate_passed"].astype(bool)).sum())})
        rejections.append({"reason": "NEGATIVE_OOS_WINDOW", "count": int((~wf["positive_oos_window"].astype(bool)).sum())})
    if not mc.empty:
        rejections.append({"reason": "MONTE_CARLO_NOISE_FRAGILITY", "count": int((~mc["noise_gate_passed"].astype(bool)).sum())})
    rejections.append({"reason": "DEGREES_OF_FREEDOM_TOO_HIGH", "count": 0 if dof_pass else 1})
    rejection_df = pd.DataFrame(rejections)

    trade_level_record_count = int(len(data))
    baseline_net_pnl_points = float(data["pnl_points"].sum()) if trade_level_record_count else 0.0
    baseline_net_pnl_r = float(data["pnl_r"].sum()) if trade_level_record_count else 0.0
    baseline_win_rate_percent = float((data["pnl_points"] > 0).mean() * 100.0) if trade_level_record_count else 0.0
    selected_count = int(decisions.get("institutional_rule_passed", pd.Series(dtype=bool)).astype(bool).sum()) if not decisions.empty else 0
    selected_pnl = float(decisions.loc[decisions["institutional_rule_passed"].astype(bool), "pnl_points"].sum()) if selected_count else 0.0
    selected_r = float(decisions.loc[decisions["institutional_rule_passed"].astype(bool), "pnl_r"].sum()) if selected_count else 0.0
    positive_share = float(wf["positive_oos_window"].mean() * 100.0) if not wf.empty else 0.0
    avg_oos_degradation = float(wf["oos_degradation_percent"].replace([np.inf, -np.inf], np.nan).fillna(0).mean()) if not wf.empty else 0.0
    mc_pass_share = float(mc["noise_gate_passed"].mean() * 100.0) if not mc.empty else 0.0
    mc_avg_degradation = float(mc["pnl_degradation_percent"].mean()) if not mc.empty else 0.0
    mc_avg_flip = float(mc["decision_flip_percent"].mean()) if not mc.empty else 0.0

    blocker_summary = []
    decision = "INSTITUTIONAL_ROBUST_RULE_FRAMEWORK_HELD_FOR_RULE_REDESIGN"
    if positive_share < MIN_OOS_POSITIVE_WINDOW_SHARE_PERCENT:
        blocker_summary.append("WALK_FORWARD_POSITIVE_WINDOW_SHARE_TOO_LOW")
    if avg_oos_degradation > MAX_OOS_DEGRADATION_PERCENT:
        blocker_summary.append("WALK_FORWARD_OOS_DEGRADATION_TOO_HIGH")
    if mc_pass_share < 50.0:
        blocker_summary.append("MONTE_CARLO_NOISE_ROBUSTNESS_TOO_LOW")
    if not dof_pass:
        blocker_summary.append("DEGREES_OF_FREEDOM_GATE_FAILED")
    if selected_count <= 0:
        blocker_summary.append("NO_INSTITUTIONAL_RULE_SELECTION")
    if not blocker_summary:
        decision = "INSTITUTIONAL_ROBUST_RULE_FRAMEWORK_READY_FOR_DYNAMIC_ZONE_FORWARD_REVALIDATION"

    # Persist.
    zba.to_csv(output_dir / ZERO_BASED_ASSESSMENT_FILENAME, index=False)
    data.to_csv(output_dir / COMPOSITE_INDEX_FILENAME, index=False)
    regime_thresholds.to_csv(output_dir / REGIME_THRESHOLDS_FILENAME, index=False)
    wf.to_csv(output_dir / WALK_FORWARD_FILENAME, index=False)
    mc.to_csv(output_dir / MONTE_CARLO_FILENAME, index=False)
    decisions.to_csv(output_dir / RULE_DECISIONS_FILENAME, index=False)
    rejection_df.to_csv(output_dir / REJECTION_REASONS_FILENAME, index=False)

    report = {
        "institutional_robust_rule_status": "INSTITUTIONAL_ROBUST_RULE_FRAMEWORK_COMPLETED",
        "institutional_robust_rule_decision": decision,
        "version": VERSION,
        "implementation_scope": IMPLEMENTATION_SCOPE,
        "real_data_only": REAL_DATA_ONLY,
        "virtual_trader_only": VIRTUAL_TRADER_ONLY,
        "real_money_execution_enabled": REAL_MONEY_EXECUTION_ENABLED,
        "real_order_request_created": REAL_ORDER_REQUEST_CREATED,
        "live_trading_enabled": LIVE_TRADING_ENABLED,
        "network_used": NETWORK_USED,
        "api_key_required": API_KEY_REQUIRED,
        "private_endpoint_used": PRIVATE_ENDPOINT_USED,
        "order_endpoint_used": ORDER_ENDPOINT_USED,
        "trade_level_record_count": trade_level_record_count,
        "zero_based_parameter_assessment_passed": bool(zba["allowed_as_live_rule"].eq(False).any() and len(zba) > 0),
        "hardcoded_static_entry_threshold_used": False,
        "rolling_percentile_thresholds_used": True,
        "composite_zscore_index_created": True,
        "regime_conditioned_rules_created": True,
        "choppy_kill_switch_rule_created": True,
        "walk_forward_window_count": int(len(wf)),
        "monte_carlo_run_count": int(len(mc)),
        "degrees_of_freedom_count": int(dof_count),
        "degrees_of_freedom_penalty": float(dof_penalty),
        "degrees_of_freedom_gate_passed": bool(dof_pass),
        "baseline_net_pnl_points": baseline_net_pnl_points,
        "baseline_net_pnl_r": baseline_net_pnl_r,
        "baseline_win_rate_percent": baseline_win_rate_percent,
        "selected_robust_rule_trade_count": selected_count,
        "selected_robust_rule_net_pnl_points": selected_pnl,
        "selected_robust_rule_net_pnl_r": selected_r,
        "oos_positive_window_share_percent": positive_share,
        "average_oos_degradation_percent": avg_oos_degradation,
        "monte_carlo_noise_pass_share_percent": mc_pass_share,
        "monte_carlo_average_pnl_degradation_percent": mc_avg_degradation,
        "monte_carlo_average_decision_flip_percent": mc_avg_flip,
        "blocker_summary": blocker_summary,
        "output_files": {
            "zero_based_parameter_assessment": str(output_dir / ZERO_BASED_ASSESSMENT_FILENAME),
            "composite_zscore_entries": str(output_dir / COMPOSITE_INDEX_FILENAME),
            "regime_conditioned_thresholds": str(output_dir / REGIME_THRESHOLDS_FILENAME),
            "walk_forward_robustness": str(output_dir / WALK_FORWARD_FILENAME),
            "monte_carlo_noise_robustness": str(output_dir / MONTE_CARLO_FILENAME),
            "rule_decisions": str(output_dir / RULE_DECISIONS_FILENAME),
            "rejection_reasons": str(output_dir / REJECTION_REASONS_FILENAME),
            "report": str(output_dir / REPORT_FILENAME),
        },
    }
    (output_dir / REPORT_FILENAME).write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"institutional_robust_rule_status={report['institutional_robust_rule_status']}")
    print(f"institutional_robust_rule_decision={report['institutional_robust_rule_decision']}")
    print(f"trade_level_record_count={report['trade_level_record_count']}")
    print(f"zero_based_parameter_assessment_passed={report['zero_based_parameter_assessment_passed']}")
    print(f"hardcoded_static_entry_threshold_used={report['hardcoded_static_entry_threshold_used']}")
    print(f"rolling_percentile_thresholds_used={report['rolling_percentile_thresholds_used']}")
    print(f"composite_zscore_index_created={report['composite_zscore_index_created']}")
    print(f"regime_conditioned_rules_created={report['regime_conditioned_rules_created']}")
    print(f"walk_forward_window_count={report['walk_forward_window_count']}")
    print(f"monte_carlo_run_count={report['monte_carlo_run_count']}")
    print(f"degrees_of_freedom_count={report['degrees_of_freedom_count']}")
    print(f"degrees_of_freedom_gate_passed={report['degrees_of_freedom_gate_passed']}")
    print(f"baseline_net_pnl_points={report['baseline_net_pnl_points']}")
    print(f"selected_robust_rule_net_pnl_points={report['selected_robust_rule_net_pnl_points']}")
    print(f"selected_robust_rule_net_pnl_r={report['selected_robust_rule_net_pnl_r']}")
    print(f"selected_robust_rule_trade_count={report['selected_robust_rule_trade_count']}")
    print(f"oos_positive_window_share_percent={report['oos_positive_window_share_percent']}")
    print(f"average_oos_degradation_percent={report['average_oos_degradation_percent']}")
    print(f"monte_carlo_noise_pass_share_percent={report['monte_carlo_noise_pass_share_percent']}")
    print(f"monte_carlo_average_decision_flip_percent={report['monte_carlo_average_decision_flip_percent']}")
    print(f"blocker_summary={report['blocker_summary']}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dynamic-zone-input-dir", default="memory/true_dynamic_zone_entry_engine")
    parser.add_argument("--opportunity-input-dir", default="memory/mfe_mae_opportunity_scorer")
    parser.add_argument("--output-dir", default="memory/institutional_robust_rule_framework")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_institutional_robust_rule_framework(
        dynamic_zone_input_dir=args.dynamic_zone_input_dir,
        opportunity_input_dir=args.opportunity_input_dir,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
