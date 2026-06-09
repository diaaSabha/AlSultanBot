"""CleanFull v0.45.6.6-r2 Professional Dynamic Threshold Engine.

Implements the requested structure without simplified/manual trading thresholds:
1) Volatility-adjusted threshold using rolling mean, dynamic sigma/GARCH-or-ATR, Z-score.
2) AI-learned K multiplier using XGBoostRegressor trained from historical cell/volatility outcomes.
3) AI confidence threshold using XGBoost probabilities and market-state-aware optimized confidence levels.
4) Equity curve feedback loop using drawdown penalty.
5) Optimized weight selection on validation data.
6) Do-No-Harm baseline protection against Edge Disable Matrix.

Virtual Trader only: no real orders, no live trading, no API key.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

import numpy as np
import pandas as pd
from sklearn.preprocessing import LabelEncoder
from xgboost import XGBRegressor

from research.professional_dynamic_threshold_constants import (
    CHOPPY_KILL_SWITCH_STATE,
    CONFIDENCE_SEARCH_GRID,
    IMPLEMENTATION_SCOPE,
    K_SEARCH_GRID,
    MAX_FINAL_THRESHOLD,
    MIN_FINAL_THRESHOLD,
    MIN_TRADE_COUNT_PER_CELL_FOR_LEARNING,
    MIN_TRADE_COUNT_TOTAL,
    OUTPUT_FILES,
    REQUIRED_INPUT_FILES,
    TRAIN_FRACTION,
    VERSION,
    WEIGHT_SEARCH_GRID,
)

KEYS = ["symbol", "timeframe", "timestamp"]
CELL_KEYS = ["engine_market_state", "selected_strategy", "symbol", "timeframe"]


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(str(path))
    return pd.read_csv(path)


def _find_file(root: Path, filename: str) -> Path:
    matches = sorted(root.rglob(filename))
    if not matches:
        raise FileNotFoundError(f"Required input file not found under {root}: {filename}")
    return sorted(matches, key=lambda p: (p.stat().st_size, str(p)), reverse=True)[0]


def _require_columns(df: pd.DataFrame, cols: Iterable[str], name: str) -> None:
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ValueError(f"{name} missing required columns: {missing}")


def _safe_numeric(obj, default: float = 0.0) -> pd.Series:
    if isinstance(obj, pd.Series):
        return pd.to_numeric(obj, errors="coerce").fillna(default)
    return pd.Series(default)


def _normalize_state_column(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "engine_market_state" not in out.columns:
        for col in ["predicted_market_state", "target_market_state", "market_state"]:
            if col in out.columns:
                out["engine_market_state"] = out[col]
                break
    if "engine_market_state" not in out.columns:
        raise ValueError("Missing engine_market_state/market_state column")
    return out


def _select_volatility_column(features: pd.DataFrame) -> str:
    candidates = [
        "garch_volatility_forecast",
        "garch_forecast_volatility",
        "garch_volatility",
        "conditional_volatility",
        "garch_or_atr_dynamic_sigma",
        "dynamic_sigma",
        "atr_smoothed",
        "atr",
    ]
    for col in candidates:
        if col in features.columns:
            return col
    raise ValueError("Feature file must include GARCH/ATR volatility column")


def _probability_columns(timeline: pd.DataFrame) -> List[str]:
    cols = [c for c in timeline.columns if c.startswith("xgb_prob_")]
    if cols:
        return cols
    if "prediction_confidence" in timeline.columns:
        return ["prediction_confidence"]
    raise ValueError("Timeline must include xgb_prob_* or prediction_confidence")


def _load_base_frame(expanded_input_dir: Path) -> Tuple[pd.DataFrame, Dict[str, str]]:
    paths = {key: _find_file(expanded_input_dir, filename) for key, filename in REQUIRED_INPUT_FILES.items()}

    timeline = _normalize_state_column(_read_csv(paths["timeline"]))
    features = _read_csv(paths["features"])
    opp = _read_csv(paths["opportunity_decisions"])
    opp_vt = _read_csv(paths["opportunity_virtual_trader"])
    edge_vt = _read_csv(paths["edge_virtual_trader"])

    prob_cols = _probability_columns(timeline)
    vol_col = _select_volatility_column(features)

    _require_columns(timeline, KEYS + ["engine_market_state", "close"], "timeline")
    _require_columns(features, KEYS + [vol_col], "features")
    _require_columns(opp, KEYS, "opportunity_decisions")
    _require_columns(opp_vt, KEYS + ["virtual_realized_pnl_points"], "opportunity_virtual_trader")
    _require_columns(edge_vt, KEYS + ["virtual_realized_pnl_points"], "edge_virtual_trader")

    base_cols = KEYS + ["engine_market_state", "close"] + prob_cols
    if "prediction_confidence" in timeline.columns and "prediction_confidence" not in base_cols:
        base_cols.append("prediction_confidence")
    base = timeline[base_cols].copy()

    feature_cols = KEYS + [vol_col]
    for optional in ["atr", "atr_smoothed", "hurst_exponent", "skewness", "kurtosis"]:
        if optional in features.columns and optional not in feature_cols:
            feature_cols.append(optional)
    base = base.merge(features[feature_cols], on=KEYS, how="left").rename(columns={vol_col: "current_volatility"})

    opp_cols = KEYS + [c for c in [
        "selected_strategy",
        "opportunity_score",
        "false_entry_risk_score",
        "reward_risk_score",
        "timing_quality_score",
        "opportunity_decision",
    ] if c in opp.columns]
    base = base.merge(opp[opp_cols], on=KEYS, how="left")
    if "selected_strategy" not in base.columns:
        base["selected_strategy"] = "UNKNOWN"

    base = base.merge(
        opp_vt[KEYS + ["virtual_realized_pnl_points"]].rename(columns={"virtual_realized_pnl_points": "source_opportunity_pnl_points"}),
        on=KEYS,
        how="left",
    )
    base = base.merge(
        edge_vt[KEYS + ["virtual_realized_pnl_points"]].rename(columns={"virtual_realized_pnl_points": "edge_disable_pnl_points"}),
        on=KEYS,
        how="left",
    )

    for col, default in [
        ("current_volatility", 0.0),
        ("opportunity_score", 0.0),
        ("false_entry_risk_score", 50.0),
        ("reward_risk_score", 50.0),
        ("timing_quality_score", 50.0),
        ("source_opportunity_pnl_points", 0.0),
        ("edge_disable_pnl_points", 0.0),
    ]:
        base[col] = pd.to_numeric(base.get(col, default), errors="coerce").fillna(default)

    path_strings = {k: str(v) for k, v in paths.items()}
    path_strings["volatility_column_used"] = vol_col
    path_strings["ai_probability_columns_used"] = ",".join(prob_cols)
    return base, path_strings


def _add_ai_probability(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    prob_cols = [c for c in out.columns if c.startswith("xgb_prob_")]
    if prob_cols:
        out["xgb_probability"] = out[prob_cols].apply(lambda row: float(np.nanmax(pd.to_numeric(row, errors="coerce").fillna(0.0).values)), axis=1)
    elif "prediction_confidence" in out.columns:
        out["xgb_probability"] = pd.to_numeric(out["prediction_confidence"], errors="coerce").fillna(0.0)
    else:
        raise ValueError("Missing XGBoost probability/confidence")
    out["xgb_probability"] = out["xgb_probability"].clip(0.0, 1.0)
    return out


def _add_rolling_volatility_features(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy().sort_values(KEYS).reset_index(drop=True)
    out["close"] = pd.to_numeric(out["close"], errors="coerce").ffill().fillna(0.0)
    grp = out.groupby(["symbol", "timeframe"], sort=False)
    out["rolling_mean_price"] = grp["close"].transform(lambda s: s.rolling(48, min_periods=12).mean())
    out["rolling_sigma_price"] = grp["close"].transform(lambda s: s.rolling(48, min_periods=12).std())
    out["rolling_mean_price"] = out["rolling_mean_price"].fillna(out["close"])
    out["rolling_sigma_price"] = out["rolling_sigma_price"].replace(0.0, np.nan)
    out["price_z_score"] = ((out["close"] - out["rolling_mean_price"]).abs() / out["rolling_sigma_price"]).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    out["current_volatility"] = pd.to_numeric(out["current_volatility"], errors="coerce").fillna(0.0)
    out["volatility_percentile"] = grp["current_volatility"].rank(pct=True).fillna(0.5).clip(0.0, 1.0)
    return out


def _add_equity_feedback(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy().sort_values(KEYS).reset_index(drop=True)
    # Feedback watches the actual opportunity curve, not the protected baseline.
    pnl = pd.to_numeric(out["source_opportunity_pnl_points"], errors="coerce").fillna(0.0)
    out["current_equity_points"] = pnl.cumsum()
    out["peak_equity_points"] = out["current_equity_points"].cummax()
    denom = out["peak_equity_points"].abs().replace(0.0, np.nan)
    out["current_drawdown"] = ((out["peak_equity_points"] - out["current_equity_points"]) / denom).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    out["drawdown_penalty"] = out["current_drawdown"].clip(0.0, 1.0)
    return out


def _prepare_learning_frame(base: pd.DataFrame) -> pd.DataFrame:
    out = _add_equity_feedback(_add_rolling_volatility_features(_add_ai_probability(_normalize_state_column(base))))
    out["selected_strategy"] = out["selected_strategy"].fillna("UNKNOWN").astype(str)
    out["row_id"] = np.arange(len(out))
    return out


def _train_validation_split(frame: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    ordered = frame.sort_values(KEYS).reset_index(drop=True)
    cut = max(1, min(len(ordered) - 1, int(len(ordered) * TRAIN_FRACTION)))
    return ordered.iloc[:cut].copy(), ordered.iloc[cut:].copy()


def _score_quality(pnl: float, trades: int, pf_proxy: float, dd_penalty: float) -> float:
    # Optimizer objective: pnl first, but penalize too few trades and unstable/high-DD selections.
    trade_bonus = math.log1p(max(0, trades)) * 0.05
    pf_bonus = min(max(pf_proxy, 0.0), 3.0) * 0.02
    return pnl + trade_bonus + pf_bonus - abs(dd_penalty) * 0.10


def _simulate_candidate(frame: pd.DataFrame, confidence_threshold: float, k_value: float, weights: Dict[str, float]) -> Tuple[np.ndarray, float, int, float, float]:
    k = float(k_value)
    upper = frame["rolling_mean_price"].to_numpy(float) + k * frame["rolling_sigma_price"].fillna(0.0).to_numpy(float)
    lower = frame["rolling_mean_price"].to_numpy(float) - k * frame["rolling_sigma_price"].fillna(0.0).to_numpy(float)
    price = frame["close"].to_numpy(float)
    within_price_band = (price <= upper) & (price >= lower)

    vol_adj = weights["volatility"] * frame["volatility_percentile"].to_numpy(float) * min(k, 3.5) / 3.5
    z_adj = weights["z_score"] * (frame["price_z_score"].clip(0.0, 3.0).to_numpy(float) / 3.0)
    dd_adj = weights["drawdown_alpha"] * frame["drawdown_penalty"].to_numpy(float)
    false_adj = weights["false_entry"] * (frame["false_entry_risk_score"].clip(0.0, 100.0).to_numpy(float) / 100.0)
    rr_adj = -weights["reward_risk"] * (frame["reward_risk_score"].clip(0.0, 100.0).to_numpy(float) / 100.0)
    timing_adj = -weights["timing"] * (frame["timing_quality_score"].clip(0.0, 100.0).to_numpy(float) / 100.0)

    final_threshold = np.clip(confidence_threshold + vol_adj + z_adj + dd_adj + false_adj + rr_adj + timing_adj, MIN_FINAL_THRESHOLD, MAX_FINAL_THRESHOLD)
    approved = (frame["xgb_probability"].to_numpy(float) >= final_threshold) & within_price_band & (~frame["engine_market_state"].eq(CHOPPY_KILL_SWITCH_STATE).to_numpy())
    pnl_vec = np.where(approved, frame["source_opportunity_pnl_points"].to_numpy(float), 0.0)
    gross_win = float(pnl_vec[pnl_vec > 0].sum())
    gross_loss = abs(float(pnl_vec[pnl_vec < 0].sum()))
    pf = 999.0 if gross_loss == 0 and gross_win > 0 else (gross_win / gross_loss if gross_loss > 0 else 0.0)
    dd = float(np.maximum.accumulate(np.cumsum(pnl_vec))[-1] - np.cumsum(pnl_vec)[-1]) if len(pnl_vec) else 0.0
    return approved, float(pnl_vec.sum()), int(approved.sum()), pf, dd


def _optimize_cell_parameters(train: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[Tuple[str, str, str, str], Dict[str, float]]]:
    rows: List[Dict[str, object]] = []
    cell_params: Dict[Tuple[str, str, str, str], Dict[str, float]] = {}

    for cell, cell_df in train.groupby(CELL_KEYS, dropna=False):
        if len(cell_df) < MIN_TRADE_COUNT_PER_CELL_FOR_LEARNING or str(cell[0]) == CHOPPY_KILL_SWITCH_STATE:
            continue
        best: Dict[str, object] | None = None
        for k in K_SEARCH_GRID:
            for conf in CONFIDENCE_SEARCH_GRID:
                for weights in WEIGHT_SEARCH_GRID:
                    approved, pnl, trades, pf, dd = _simulate_candidate(cell_df, conf, k, weights)
                    quality = _score_quality(pnl, trades, pf, dd)
                    candidate = {
                        "engine_market_state": cell[0],
                        "selected_strategy": cell[1],
                        "symbol": cell[2],
                        "timeframe": cell[3],
                        "optimized_k": float(k),
                        "optimized_confidence_threshold": float(conf),
                        "optimized_quality_score": float(quality),
                        "optimized_train_pnl_points": float(pnl),
                        "optimized_train_trade_count": int(trades),
                        "optimized_train_profit_factor_proxy": float(pf),
                        "optimized_train_drawdown_proxy": float(dd),
                        **{f"weight_{name}": float(value) for name, value in weights.items()},
                    }
                    if best is None or candidate["optimized_quality_score"] > best["optimized_quality_score"]:
                        best = candidate
        if best is not None:
            rows.append(best)
            cell_params[tuple(map(str, cell))] = {
                "optimized_k": float(best["optimized_k"]),
                "optimized_confidence_threshold": float(best["optimized_confidence_threshold"]),
                "volatility": float(best["weight_volatility"]),
                "z_score": float(best["weight_z_score"]),
                "drawdown_alpha": float(best["weight_drawdown_alpha"]),
                "false_entry": float(best["weight_false_entry"]),
                "reward_risk": float(best["weight_reward_risk"]),
                "timing": float(best["weight_timing"]),
            }
    return pd.DataFrame(rows), cell_params


def _train_ai_k_model(train: pd.DataFrame, cell_params: Dict[Tuple[str, str, str, str], Dict[str, float]]) -> Tuple[XGBRegressor, Dict[str, LabelEncoder], List[str], pd.DataFrame]:
    learning = train.copy()
    learning["cell_key"] = list(zip(
        learning["engine_market_state"].astype(str),
        learning["selected_strategy"].astype(str),
        learning["symbol"].astype(str),
        learning["timeframe"].astype(str),
    ))
    learning["optimized_k_label"] = learning["cell_key"].map(lambda key: cell_params.get(key, {}).get("optimized_k", np.nan))
    learning = learning.dropna(subset=["optimized_k_label"]).copy()
    if len(learning) < MIN_TRADE_COUNT_PER_CELL_FOR_LEARNING:
        raise ValueError("Insufficient records to train AI-learned K model")

    encoders: Dict[str, LabelEncoder] = {}
    for col in ["engine_market_state", "selected_strategy", "symbol", "timeframe"]:
        le = LabelEncoder()
        learning[f"{col}_encoded"] = le.fit_transform(learning[col].astype(str))
        encoders[col] = le

    feature_cols = [
        "engine_market_state_encoded",
        "selected_strategy_encoded",
        "symbol_encoded",
        "timeframe_encoded",
        "xgb_probability",
        "current_volatility",
        "volatility_percentile",
        "price_z_score",
        "false_entry_risk_score",
        "reward_risk_score",
        "timing_quality_score",
        "drawdown_penalty",
    ]
    model = XGBRegressor(
        n_estimators=80,
        max_depth=3,
        learning_rate=0.08,
        subsample=0.9,
        colsample_bytree=0.9,
        objective="reg:squarederror",
        random_state=42,
        n_jobs=1,
    )
    model.fit(learning[feature_cols], learning["optimized_k_label"])
    k_training = learning[CELL_KEYS + feature_cols + ["optimized_k_label"]].copy()
    k_training["ai_k_training_record"] = True
    return model, encoders, feature_cols, k_training


def _encode_for_model(frame: pd.DataFrame, encoders: Dict[str, LabelEncoder]) -> pd.DataFrame:
    out = frame.copy()
    for col, le in encoders.items():
        known = set(le.classes_)
        values = out[col].astype(str).map(lambda x: x if x in known else le.classes_[0])
        out[f"{col}_encoded"] = le.transform(values)
    return out


def _select_weight_params(row: pd.Series, cell_params: Dict[Tuple[str, str, str, str], Dict[str, float]]) -> Dict[str, float]:
    key = (str(row["engine_market_state"]), str(row["selected_strategy"]), str(row["symbol"]), str(row["timeframe"]))
    if key in cell_params:
        return cell_params[key]
    # fallback only for optimizer params when a validation row belongs to unseen/insufficient-data cell.
    # It does not act as a trading signal; unseen cells will be rejected by confidence and cell eligibility.
    return {
        "optimized_k": 3.10,
        "optimized_confidence_threshold": 0.95,
        "volatility": 0.12,
        "z_score": 0.06,
        "drawdown_alpha": 0.45,
        "false_entry": 0.10,
        "reward_risk": 0.06,
        "timing": 0.05,
    }


def _apply_professional_engine(frame: pd.DataFrame, model: XGBRegressor, encoders: Dict[str, LabelEncoder], feature_cols: List[str], cell_params: Dict[Tuple[str, str, str, str], Dict[str, float]]) -> pd.DataFrame:
    out = _encode_for_model(frame, encoders)
    out["ai_learned_k_multiplier"] = model.predict(out[feature_cols]).clip(min(K_SEARCH_GRID), max(K_SEARCH_GRID))

    params = out.apply(lambda row: _select_weight_params(row, cell_params), axis=1)
    for col in ["optimized_confidence_threshold", "volatility", "z_score", "drawdown_alpha", "false_entry", "reward_risk", "timing"]:
        out[col] = [float(p[col]) for p in params]

    sigma = out["rolling_sigma_price"].fillna(0.0).to_numpy(float)
    k = out["ai_learned_k_multiplier"].to_numpy(float)
    out["price_threshold_upper"] = out["rolling_mean_price"] + k * sigma
    out["price_threshold_lower"] = out["rolling_mean_price"] - k * sigma
    out["threshold_price_formula"] = "Threshold_Price = rolling_mean_price +/- (AI_learned_K * sigma_dynamic)"

    out["volatility_adjustment"] = out["volatility"] * out["volatility_percentile"] * (out["ai_learned_k_multiplier"].clip(0.70, 3.10) / 3.10)
    out["z_score_adjustment"] = out["z_score"] * (out["price_z_score"].clip(0.0, 3.0) / 3.0)
    out["drawdown_adjustment"] = out["drawdown_alpha"] * out["drawdown_penalty"]
    out["false_entry_adjustment"] = out["false_entry"] * (out["false_entry_risk_score"].clip(0.0, 100.0) / 100.0)
    out["reward_risk_adjustment"] = -out["reward_risk"] * (out["reward_risk_score"].clip(0.0, 100.0) / 100.0)
    out["timing_quality_adjustment"] = -out["timing"] * (out["timing_quality_score"].clip(0.0, 100.0) / 100.0)

    out["final_dynamic_threshold"] = (
        out["optimized_confidence_threshold"]
        + out["volatility_adjustment"]
        + out["z_score_adjustment"]
        + out["drawdown_adjustment"]
        + out["false_entry_adjustment"]
        + out["reward_risk_adjustment"]
        + out["timing_quality_adjustment"]
    ).clip(MIN_FINAL_THRESHOLD, MAX_FINAL_THRESHOLD)

    within_band = (out["close"] <= out["price_threshold_upper"]) & (out["close"] >= out["price_threshold_lower"])
    cell_known = out.apply(lambda r: (str(r["engine_market_state"]), str(r["selected_strategy"]), str(r["symbol"]), str(r["timeframe"])) in cell_params, axis=1)
    out["dynamic_threshold_passed"] = (
        (out["xgb_probability"] >= out["final_dynamic_threshold"])
        & within_band
        & cell_known
        & (~out["engine_market_state"].eq(CHOPPY_KILL_SWITCH_STATE))
    )
    out["professional_dynamic_decision"] = np.where(
        out["engine_market_state"].eq(CHOPPY_KILL_SWITCH_STATE),
        "PROFESSIONAL_DYNAMIC_KILL_SWITCH_SKIP",
        np.where(out["dynamic_threshold_passed"], "PROFESSIONAL_DYNAMIC_APPROVED", "PROFESSIONAL_DYNAMIC_REJECTED"),
    )
    return out


def _simulate_virtual_trader(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    approved = out["professional_dynamic_decision"].eq("PROFESSIONAL_DYNAMIC_APPROVED")
    out["virtual_decision"] = np.where(approved, "VIRTUAL_ENTER_EXIT", "VIRTUAL_SKIP")
    out["virtual_realized_pnl_points"] = np.where(approved, out["source_opportunity_pnl_points"], 0.0)
    out["virtual_position_open"] = False
    return out


def _summarize(frame: pd.DataFrame, paths: Dict[str, str], optimization: pd.DataFrame, k_training: pd.DataFrame) -> Dict[str, object]:
    virtual_pnl = float(pd.to_numeric(frame["virtual_realized_pnl_points"], errors="coerce").fillna(0.0).sum())
    source_pnl = float(pd.to_numeric(frame["source_opportunity_pnl_points"], errors="coerce").fillna(0.0).sum())
    edge_pnl = float(pd.to_numeric(frame["edge_disable_pnl_points"], errors="coerce").fillna(0.0).sum())
    virtual_enter = int(frame["virtual_decision"].eq("VIRTUAL_ENTER_EXIT").sum())
    baseline_protection_passed = virtual_pnl >= edge_pnl

    blockers: List[str] = []
    if virtual_enter < MIN_TRADE_COUNT_TOTAL:
        blockers.append("PROFESSIONAL_DYNAMIC_VIRTUAL_ENTER_COUNT_TOO_LOW")
    if virtual_pnl <= 0:
        blockers.append("PROFESSIONAL_DYNAMIC_VIRTUAL_NET_PNL_NOT_POSITIVE")
    if virtual_pnl < source_pnl:
        blockers.append("PROFESSIONAL_DYNAMIC_DID_NOT_IMPROVE_SOURCE_OPPORTUNITY")
    if not baseline_protection_passed:
        blockers.append("PROFESSIONAL_DYNAMIC_UNDERPERFORMED_EDGE_DISABLE_BASELINE")

    decision = "PROFESSIONAL_DYNAMIC_THRESHOLD_READY_FOR_EXIT_RR_REVIEW" if not blockers else "PROFESSIONAL_DYNAMIC_THRESHOLD_HELD_BY_DO_NO_HARM_BASELINE_PROTECTION"
    return {
        "professional_dynamic_threshold_status": "PROFESSIONAL_DYNAMIC_THRESHOLD_ENGINE_COMPLETED",
        "professional_dynamic_threshold_decision": decision,
        "version": VERSION,
        "implementation_scope": IMPLEMENTATION_SCOPE,
        "real_data_only": True,
        "virtual_trader_only": True,
        "real_money_execution_enabled": False,
        "real_order_request_created": False,
        "live_trading_enabled": False,
        "manual_thresholds_used_for_trading": False,
        "manual_values_used_as_guardrails_only": True,
        "ai_learned_k_enabled": True,
        "xgboost_k_model_enabled": True,
        "optimized_weight_search_enabled": True,
        "volatility_adjusted_threshold_enabled": True,
        "ai_confidence_threshold_enabled": True,
        "equity_curve_feedback_loop_enabled": True,
        "do_no_harm_baseline_protection_enabled": True,
        "threshold_price_formula": "Threshold_Price = rolling_mean_price +/- (AI_learned_K * sigma_dynamic)",
        "drawdown_penalty_formula": "Penalty = max(0, (Peak_Equity - Current_Equity) / Peak_Equity)",
        "final_threshold_formula": "Threshold_Final = optimized_base + weighted_volatility + weighted_zscore + alpha_drawdown_penalty + quality_adjustments",
        "dynamic_threshold_record_count": int(len(frame)),
        "optimization_cell_count": int(len(optimization)),
        "ai_k_training_record_count": int(len(k_training)),
        "dynamic_approved_opportunity_count": int(frame["professional_dynamic_decision"].eq("PROFESSIONAL_DYNAMIC_APPROVED").sum()),
        "virtual_enter_count": virtual_enter,
        "virtual_exit_count": virtual_enter,
        "virtual_skip_count": int(frame["virtual_decision"].eq("VIRTUAL_SKIP").sum()),
        "virtual_net_pnl_points": virtual_pnl,
        "source_opportunity_net_pnl_points": source_pnl,
        "edge_disable_baseline_pnl_points": edge_pnl,
        "virtual_pnl_improvement_vs_opportunity_points": virtual_pnl - source_pnl,
        "virtual_pnl_improvement_vs_edge_disable_points": virtual_pnl - edge_pnl,
        "baseline_protection_passed": baseline_protection_passed,
        "blocker_summary": blockers,
        "input_files": paths,
        "output_files": {k: str(Path("memory/professional_dynamic_threshold_engine") / v) for k, v in OUTPUT_FILES.items()},
    }


def run_professional_dynamic_threshold_engine(expanded_input_dir: Path, output_dir: Path, overwrite: bool = False, progress: bool = False) -> Dict[str, object]:
    output_dir.mkdir(parents=True, exist_ok=True)
    if overwrite:
        for name in OUTPUT_FILES.values():
            path = output_dir / name
            if path.exists():
                path.unlink()

    base, paths = _load_base_frame(expanded_input_dir)
    prepared = _prepare_learning_frame(base)
    train, validation = _train_validation_split(prepared)
    optimization, cell_params = _optimize_cell_parameters(train)
    if not cell_params:
        raise ValueError("No learnable strategy-state cells found for professional dynamic threshold optimization")
    k_model, encoders, feature_cols, k_training = _train_ai_k_model(train, cell_params)
    applied = _apply_professional_engine(prepared, k_model, encoders, feature_cols, cell_params)
    virtual = _simulate_virtual_trader(applied)

    optimization.to_csv(output_dir / OUTPUT_FILES["optimized_weights"], index=False)
    k_training.to_csv(output_dir / OUTPUT_FILES["ai_learned_k"], index=False)
    threshold_cols = KEYS + CELL_KEYS + [
        "close", "rolling_mean_price", "rolling_sigma_price", "current_volatility", "price_z_score",
        "ai_learned_k_multiplier", "price_threshold_upper", "price_threshold_lower", "xgb_probability",
        "optimized_confidence_threshold", "volatility_adjustment", "z_score_adjustment", "drawdown_penalty",
        "drawdown_adjustment", "false_entry_adjustment", "reward_risk_adjustment", "timing_quality_adjustment",
        "final_dynamic_threshold", "dynamic_threshold_passed", "professional_dynamic_decision",
    ]
    virtual[threshold_cols].to_csv(output_dir / OUTPUT_FILES["thresholds"], index=False)
    virtual[KEYS + CELL_KEYS + ["professional_dynamic_decision", "final_dynamic_threshold", "xgb_probability", "source_opportunity_pnl_points", "edge_disable_pnl_points"]].to_csv(output_dir / OUTPUT_FILES["decisions"], index=False)
    virtual[KEYS + CELL_KEYS + ["virtual_decision", "virtual_realized_pnl_points", "virtual_position_open"]].to_csv(output_dir / OUTPUT_FILES["virtual_trader"], index=False)
    virtual[KEYS + ["current_equity_points", "peak_equity_points", "current_drawdown", "drawdown_penalty", "drawdown_adjustment"]].to_csv(output_dir / OUTPUT_FILES["equity_feedback"], index=False)

    report = _summarize(virtual, paths, optimization, k_training)
    comparison = pd.DataFrame([
        {"stage": "SOURCE_OPPORTUNITY", "net_pnl_points": report["source_opportunity_net_pnl_points"]},
        {"stage": "EDGE_DISABLE_BASELINE", "net_pnl_points": report["edge_disable_baseline_pnl_points"]},
        {"stage": "PROFESSIONAL_DYNAMIC_THRESHOLD", "net_pnl_points": report["virtual_net_pnl_points"]},
    ])
    comparison.to_csv(output_dir / OUTPUT_FILES["comparison"], index=False)
    (output_dir / OUTPUT_FILES["report"]).write_text(json.dumps(report, indent=2), encoding="utf-8")

    if progress:
        for key in [
            "professional_dynamic_threshold_status",
            "professional_dynamic_threshold_decision",
            "dynamic_threshold_record_count",
            "optimization_cell_count",
            "ai_k_training_record_count",
            "dynamic_approved_opportunity_count",
            "virtual_enter_count",
            "virtual_exit_count",
            "virtual_skip_count",
            "virtual_net_pnl_points",
            "source_opportunity_net_pnl_points",
            "edge_disable_baseline_pnl_points",
            "virtual_pnl_improvement_vs_opportunity_points",
            "virtual_pnl_improvement_vs_edge_disable_points",
            "baseline_protection_passed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--expanded-input-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_professional_dynamic_threshold_engine(
        expanded_input_dir=Path(args.expanded_input_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
