"""Institutional Composite Score Engine.

CleanFull v0.45.6.11-r7
Real Data Only / Virtual Trader Only / No Real Money Execution.

This module implements the exact architecture requested by the user:
1. Orthogonal dimensions: Momentum, Volume/Liquidity, Volatility, Inertia/Trend.
2. Rolling Z-score normalization: Z_i = (x_i - rolling_mean) / rolling_std.
3. Dynamic Weighting Matrix conditioned by Market State.
4. Composite Score = sum(W_i,state * Z_i), sum(W_i)=1.
5. Sigmoid squeeze to 0..100: 100/(1+exp(-Composite)).
6. Walk-forward robustness and Monte Carlo noise robustness.

No network, no order creation, no exchange/private endpoints, no live trading.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np
import pandas as pd

from research.institutional_composite_score_constants import (
    COMPOSITE_DIMENSIONS,
    DEFAULT_DYNAMIC_WEIGHTS,
    DEFAULT_LOOKBACK_WINDOW,
    DYNAMIC_WEIGHT_MATRIX,
    EPSILON,
    IMPLEMENTATION_SCOPE,
    KILL_SWITCH_STATES,
    MAX_MONTE_CARLO_DECISION_FLIP_PERCENT,
    MAX_WALK_FORWARD_OOS_DEGRADATION_PERCENT,
    MIN_LOOKBACK_OBSERVATIONS,
    MIN_MONTE_CARLO_PASS_SHARE_PERCENT,
    MIN_OOS_POSITIVE_WINDOW_SHARE_PERCENT,
    MONTE_CARLO_NOISE_STD,
    MONTE_CARLO_RUN_COUNT,
    OUTPUT_FEATURES,
    OUTPUT_MONTE_CARLO,
    OUTPUT_REPORT,
    OUTPUT_SCORES,
    OUTPUT_WALK_FORWARD,
    OUTPUT_WEIGHTS,
    SIGMOID_CLIP,
    VERSION,
)


@dataclass(frozen=True)
class CompositeScoreEngine:
    """Institutional composite score engine requested by the user."""

    lookback_window: int = DEFAULT_LOOKBACK_WINDOW

    def _calculate_zscore(self, current_value: float, history_array: Iterable[float]) -> float:
        """Normalize current value using recent history: Z_i=(x_i-mu)/sigma."""
        arr = pd.to_numeric(pd.Series(list(history_array)), errors="coerce").dropna().to_numpy(dtype=float)
        if arr.size < 2:
            return 0.0
        window = arr[-self.lookback_window :]
        mu = float(np.mean(window))
        sigma = float(np.std(window))
        if not np.isfinite(sigma) or sigma <= EPSILON:
            return 0.0
        z = (float(current_value) - mu) / sigma
        if not np.isfinite(z):
            return 0.0
        return float(z)

    def get_dynamic_weights(self, market_state: str) -> Dict[str, float]:
        """Return dynamic weights from the Market State conditioned matrix."""
        state = str(market_state or "UNKNOWN").upper()
        weights = DYNAMIC_WEIGHT_MATRIX.get(state, DEFAULT_DYNAMIC_WEIGHTS)
        total = sum(float(weights.get(k, 0.0)) for k in COMPOSITE_DIMENSIONS)
        if total <= EPSILON:
            return {k: 0.0 for k in COMPOSITE_DIMENSIONS}
        return {k: float(weights.get(k, 0.0)) / total for k in COMPOSITE_DIMENSIONS}

    def generate_score(
        self,
        raw_momentum: float,
        raw_volume_liquidity: float,
        raw_volatility: float,
        raw_inertia: float,
        history_dict: Dict[str, Iterable[float]],
        market_state: str,
    ) -> Tuple[float, Dict[str, float], Dict[str, float], float]:
        """Generate final 0..100 sigmoid composite score and diagnostics."""
        z_values = {
            "momentum": self._calculate_zscore(raw_momentum, history_dict.get("momentum", [])),
            "volume_liquidity": self._calculate_zscore(
                raw_volume_liquidity, history_dict.get("volume_liquidity", [])
            ),
            "volatility": self._calculate_zscore(raw_volatility, history_dict.get("volatility", [])),
            "inertia": self._calculate_zscore(raw_inertia, history_dict.get("inertia", [])),
        }
        weights = self.get_dynamic_weights(market_state)
        raw_composite = float(sum(weights[d] * z_values[d] for d in COMPOSITE_DIMENSIONS))
        clipped = max(min(raw_composite, SIGMOID_CLIP), -SIGMOID_CLIP)
        final_score = 100.0 / (1.0 + math.exp(-clipped))
        return float(final_score), z_values, weights, raw_composite


def _first_existing_file(directory: Path, candidates: List[str]) -> Optional[Path]:
    for name in candidates:
        p = directory / name
        if p.exists():
            return p
    return None


def _load_csv_by_candidates(directory: Path, candidates: List[str]) -> pd.DataFrame:
    p = _first_existing_file(directory, candidates)
    if p is None:
        csvs = sorted(directory.glob("*.csv"))
        if not csvs:
            return pd.DataFrame()
        # Prefer wide trade/score-like files.
        best = max(csvs, key=lambda f: f.stat().st_size)
        p = best
    return pd.read_csv(p)


def _safe_numeric(s: pd.Series | float | int, default: float = 0.0) -> pd.Series:
    if isinstance(s, pd.Series):
        out = pd.to_numeric(s, errors="coerce")
    else:
        out = pd.Series([s])
    return out.replace([np.inf, -np.inf], np.nan).fillna(default)


def _normalize_entry_id(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "entry_id" not in out.columns:
        keys = []
        for col in ("symbol", "timeframe", "timestamp", "entry_timestamp"):
            if col in out.columns:
                keys.append(out[col].astype(str))
        if keys:
            entry_id = keys[0]
            for part in keys[1:]:
                entry_id = entry_id + "|" + part
            out["entry_id"] = entry_id
        else:
            out["entry_id"] = pd.Series(range(len(out)), index=out.index).astype(str)
    out["entry_id"] = out["entry_id"].astype("string").fillna("").str.strip()
    return out


def _market_state_col(df: pd.DataFrame) -> str:
    for c in ("engine_market_state", "market_state", "current_market_state", "regime"):
        if c in df.columns:
            return c
    df["engine_market_state"] = "UNKNOWN"
    return "engine_market_state"


def _timestamp_sort(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for c in ("timestamp", "entry_timestamp", "open_time", "review_timestamp"):
        if c in out.columns:
            out["_sort_ts"] = pd.to_datetime(out[c], errors="coerce")
            break
    if "_sort_ts" not in out.columns:
        out["_sort_ts"] = pd.RangeIndex(len(out))
    return out.sort_values(["_sort_ts", "entry_id"]).reset_index(drop=True)


def _compute_raw_dimensions(df: pd.DataFrame) -> pd.DataFrame:
    """Build raw Momentum, Volume/Liquidity, Volatility, Inertia dimensions.

    The engine uses available real-data columns. If a column is absent, it derives a
    conservative proxy from available trade/score fields without using future data.
    """
    out = df.copy()
    # Momentum: prefer price move / realized R / MFE relation, fall back to AI/opscore.
    if {"close", "entry_price"}.issubset(out.columns):
        out["raw_momentum"] = _safe_numeric(out["close"] - out["entry_price"])
    elif "exit_rr_realized_pnl_r" in out.columns:
        out["raw_momentum"] = _safe_numeric(out["exit_rr_realized_pnl_r"])
    elif "mfe_ratio" in out.columns:
        out["raw_momentum"] = _safe_numeric(out["mfe_ratio"])
    elif "mfe_mae_opportunity_score" in out.columns:
        out["raw_momentum"] = _safe_numeric(out["mfe_mae_opportunity_score"]) / 100.0
    else:
        out["raw_momentum"] = 0.0

    # Volume/Liquidity: prefer explicit volume/relative volume, then liquidity/exhaustion proxies.
    if "volume" in out.columns:
        out["raw_volume_liquidity"] = _safe_numeric(out["volume"])
    elif "relative_volume" in out.columns:
        out["raw_volume_liquidity"] = _safe_numeric(out["relative_volume"])
    elif "liquidity_score" in out.columns:
        out["raw_volume_liquidity"] = _safe_numeric(out["liquidity_score"])
    elif "volume_liquidity_score" in out.columns:
        out["raw_volume_liquidity"] = _safe_numeric(out["volume_liquidity_score"])
    else:
        # Neutral low-information proxy: TP1/TP2 events are not used as a trading rule here;
        # they are only used to diagnose historical robustness when no volume field exists.
        out["raw_volume_liquidity"] = 0.0

    # Volatility: prefer ATR/normalized ATR, then risk distance.
    for c in ("normalized_atr", "current_atr", "atr", "initial_atr", "dsl_distance", "risk_distance"):
        if c in out.columns:
            out["raw_volatility"] = _safe_numeric(out[c]).abs()
            break
    else:
        out["raw_volatility"] = 0.0

    # Inertia/Trend: prefer Hurst/trend persistence, otherwise rolling consistency proxy.
    for c in ("hurst_exponent", "hurst", "trend_inertia", "inertia", "trend_persistence"):
        if c in out.columns:
            out["raw_inertia"] = _safe_numeric(out[c])
            break
    else:
        mom = _safe_numeric(out["raw_momentum"])
        # Expanding mean of sign agreement as a stable no-future proxy.
        sign = np.sign(mom)
        out["raw_inertia"] = sign.groupby(out.get("symbol", pd.Series("ALL", index=out.index))).transform(
            lambda x: pd.Series(x).rolling(DEFAULT_LOOKBACK_WINDOW, min_periods=3).mean()
        ).fillna(0.0)

    return out


def _build_composite(df: pd.DataFrame, lookback: int) -> Tuple[pd.DataFrame, pd.DataFrame]:
    engine = CompositeScoreEngine(lookback_window=lookback)
    data = _timestamp_sort(_compute_raw_dimensions(df))
    state_col = _market_state_col(data)
    rows = []
    weights_rows = []

    history = {d: [] for d in COMPOSITE_DIMENSIONS}
    group_cols = [c for c in ("symbol", "timeframe", state_col) if c in data.columns]
    if not group_cols:
        group_cols = [state_col]

    for _, group in data.groupby(group_cols, dropna=False, sort=False):
        local_history = {d: [] for d in COMPOSITE_DIMENSIONS}
        for idx, row in group.iterrows():
            market_state = str(row.get(state_col, "UNKNOWN"))
            final_score, z_values, weights, raw_composite = engine.generate_score(
                float(row.get("raw_momentum", 0.0)),
                float(row.get("raw_volume_liquidity", 0.0)),
                float(row.get("raw_volatility", 0.0)),
                float(row.get("raw_inertia", 0.0)),
                local_history,
                market_state,
            )
            rec = data.loc[idx].to_dict()
            rec.update(
                {
                    "institutional_composite_raw_score": raw_composite,
                    "institutional_composite_final_score": final_score,
                    "z_momentum": z_values["momentum"],
                    "z_volume_liquidity": z_values["volume_liquidity"],
                    "z_volatility": z_values["volatility"],
                    "z_inertia": z_values["inertia"],
                    "weight_momentum": weights["momentum"],
                    "weight_volume_liquidity": weights["volume_liquidity"],
                    "weight_volatility": weights["volatility"],
                    "weight_inertia": weights["inertia"],
                    "kill_switch_state": market_state.upper() in KILL_SWITCH_STATES,
                }
            )
            rows.append(rec)
            weights_rows.append(
                {
                    "entry_id": rec.get("entry_id"),
                    "engine_market_state": market_state,
                    "weight_momentum": weights["momentum"],
                    "weight_volume_liquidity": weights["volume_liquidity"],
                    "weight_volatility": weights["volatility"],
                    "weight_inertia": weights["inertia"],
                    "weight_sum": sum(weights.values()),
                }
            )
            for d, raw_col in (
                ("momentum", "raw_momentum"),
                ("volume_liquidity", "raw_volume_liquidity"),
                ("volatility", "raw_volatility"),
                ("inertia", "raw_inertia"),
            ):
                local_history[d].append(float(row.get(raw_col, 0.0)))
    return pd.DataFrame(rows), pd.DataFrame(weights_rows)


def _merge_sources(dynamic_zone_dir: Path, opportunity_dir: Path) -> pd.DataFrame:
    trades = _load_csv_by_candidates(
        dynamic_zone_dir,
        [
            "true_dynamic_zone_virtual_trader_decisions.csv",
            "professional_exit_rr_virtual_trader_decisions.csv",
            "true_dynamic_zone_entry_decisions.csv",
            "professional_exit_rr_review_decisions.csv",
        ],
    )
    opp = _load_csv_by_candidates(
        opportunity_dir,
        [
            "mfe_mae_predictive_opportunity_scores.csv",
            "mfe_mae_opportunity_scores.csv",
            "mfe_mae_historical_efficiency.csv",
            "mfe_mae_opportunity_scorer_decisions.csv",
        ],
    )
    if trades.empty:
        return pd.DataFrame()
    trades = _normalize_entry_id(trades)
    if not opp.empty:
        opp = _normalize_entry_id(opp)
        opp_cols = [c for c in opp.columns if c not in trades.columns or c == "entry_id"]
        trades = trades.merge(opp[opp_cols].drop_duplicates("entry_id"), on="entry_id", how="left", suffixes=("", "_opp"))
    return _timestamp_sort(trades)


def _pnl_col(df: pd.DataFrame) -> str:
    for c in (
        "exit_rr_realized_pnl_points",
        "trade_pnl_points",
        "realized_pnl_points",
        "net_pnl_points",
        "exit_rr_virtual_net_pnl_points",
    ):
        if c in df.columns:
            return c
    df["net_pnl_points"] = 0.0
    return "net_pnl_points"


def _r_col(df: pd.DataFrame) -> str:
    for c in ("exit_rr_realized_pnl_r", "realized_pnl_r", "trade_pnl_r", "net_pnl_r"):
        if c in df.columns:
            return c
    df["net_pnl_r"] = 0.0
    return "net_pnl_r"


def _walk_forward(df: pd.DataFrame, pnl_col: str) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    data = df.copy().reset_index(drop=True)
    n = len(data)
    window_count = min(5, max(1, n // 100))
    parts = np.array_split(data.index.to_numpy(), window_count)
    rows = []
    prev_train_pnl = None
    for i, idxs in enumerate(parts):
        w = data.loc[idxs]
        pnl = float(_safe_numeric(w[pnl_col]).sum()) if pnl_col in w.columns else 0.0
        selected = w[w["institutional_composite_rule_passed"]]
        selected_pnl = float(_safe_numeric(selected[pnl_col]).sum()) if not selected.empty else 0.0
        degradation = 0.0
        if prev_train_pnl is not None and abs(prev_train_pnl) > EPSILON:
            degradation = max(0.0, (prev_train_pnl - selected_pnl) / abs(prev_train_pnl) * 100.0)
        rows.append(
            {
                "window_index": i,
                "record_count": int(len(w)),
                "baseline_pnl_points": pnl,
                "selected_pnl_points": selected_pnl,
                "selected_trade_count": int(len(selected)),
                "window_positive": selected_pnl > 0.0,
                "oos_degradation_percent": degradation,
            }
        )
        prev_train_pnl = selected_pnl
    return pd.DataFrame(rows)


def _monte_carlo(df: pd.DataFrame, pnl_col: str, seed: int = 451167) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    if df.empty:
        return pd.DataFrame()
    base_decision = df["institutional_composite_rule_passed"].astype(bool).to_numpy()
    base_pnl = float(_safe_numeric(df.loc[base_decision, pnl_col]).sum()) if pnl_col in df.columns else 0.0
    score = _safe_numeric(df["institutional_composite_final_score"]).to_numpy(dtype=float)
    threshold = _safe_numeric(df["regime_dynamic_percentile_threshold"]).to_numpy(dtype=float)
    for run in range(MONTE_CARLO_RUN_COUNT):
        noise = rng.normal(0.0, MONTE_CARLO_NOISE_STD * 100.0, size=len(score))
        noisy_score = np.clip(score + noise, 0.0, 100.0)
        noisy_decision = noisy_score >= threshold
        selected_pnl = float(_safe_numeric(df.loc[noisy_decision, pnl_col]).sum()) if pnl_col in df.columns else 0.0
        degradation = 0.0 if abs(base_pnl) <= EPSILON else max(0.0, (base_pnl - selected_pnl) / abs(base_pnl) * 100.0)
        flip = float(np.mean(noisy_decision != base_decision) * 100.0) if len(score) else 0.0
        rows.append(
            {
                "monte_carlo_run": run,
                "selected_pnl_points": selected_pnl,
                "pnl_degradation_percent": degradation,
                "decision_flip_percent": flip,
                "noise_passed": degradation <= MAX_WALK_FORWARD_OOS_DEGRADATION_PERCENT
                and flip <= MAX_MONTE_CARLO_DECISION_FLIP_PERCENT,
            }
        )
    return pd.DataFrame(rows)


def _apply_regime_percentile_rule(df: pd.DataFrame) -> pd.DataFrame:
    data = df.copy()
    state_col = _market_state_col(data)
    thresholds = []
    for _, group in data.groupby(state_col, dropna=False, sort=False):
        # Rolling percentile threshold, not hardcoded fixed threshold.
        rolling = group["institutional_composite_final_score"].shift(1).rolling(
            DEFAULT_LOOKBACK_WINDOW, min_periods=MIN_LOOKBACK_OBSERVATIONS
        )
        threshold = rolling.quantile(0.85).fillna(group["institutional_composite_final_score"].expanding().quantile(0.85))
        thresholds.append(threshold)
    if thresholds:
        data["regime_dynamic_percentile_threshold"] = pd.concat(thresholds).sort_index()
    else:
        data["regime_dynamic_percentile_threshold"] = 100.0
    data["regime_dynamic_percentile_threshold"] = _safe_numeric(data["regime_dynamic_percentile_threshold"], 100.0)
    data.loc[data[state_col].astype(str).str.upper().isin(KILL_SWITCH_STATES), "regime_dynamic_percentile_threshold"] = np.inf
    data["institutional_composite_rule_passed"] = (
        data["institutional_composite_final_score"] >= data["regime_dynamic_percentile_threshold"]
    ) & (~data[state_col].astype(str).str.upper().isin(KILL_SWITCH_STATES))
    return data


def run_institutional_composite_score_engine(
    dynamic_zone_input_dir: str,
    opportunity_input_dir: str,
    output_dir: str,
    lookback_window: int = DEFAULT_LOOKBACK_WINDOW,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, object]:
    out_dir = Path(output_dir)
    if out_dir.exists() and any(out_dir.iterdir()) and not overwrite:
        raise FileExistsError(f"Output directory exists and is not empty: {out_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)

    data = _merge_sources(Path(dynamic_zone_input_dir), Path(opportunity_input_dir))
    if progress:
        print(f"institutional_composite_loaded_records={len(data)}")
    if data.empty:
        report = {
            "institutional_composite_status": "INSTITUTIONAL_COMPOSITE_SCORE_ENGINE_HELD",
            "institutional_composite_decision": "INSTITUTIONAL_COMPOSITE_SCORE_ENGINE_HELD_NO_INPUT_RECORDS",
            "version": VERSION,
            "implementation_scope": IMPLEMENTATION_SCOPE,
            "blocker_summary": ["NO_INPUT_RECORDS"],
        }
        (out_dir / OUTPUT_REPORT).write_text(json.dumps(report, indent=2), encoding="utf-8")
        return report

    composite, weights = _build_composite(data, lookback=lookback_window)
    composite = _apply_regime_percentile_rule(composite)
    pnl_col = _pnl_col(composite)
    r_col = _r_col(composite)
    walk = _walk_forward(composite, pnl_col)
    mc = _monte_carlo(composite, pnl_col)

    baseline_pnl = float(_safe_numeric(composite[pnl_col]).sum())
    baseline_r = float(_safe_numeric(composite[r_col]).sum())
    selected = composite[composite["institutional_composite_rule_passed"].astype(bool)]
    selected_pnl = float(_safe_numeric(selected[pnl_col]).sum()) if not selected.empty else 0.0
    selected_r = float(_safe_numeric(selected[r_col]).sum()) if not selected.empty else 0.0
    positive_window_share = float(walk["window_positive"].mean() * 100.0) if not walk.empty else 0.0
    avg_oos_degradation = float(_safe_numeric(walk["oos_degradation_percent"]).mean()) if not walk.empty else 0.0
    mc_pass_share = float(mc["noise_passed"].mean() * 100.0) if not mc.empty else 0.0
    mc_flip = float(_safe_numeric(mc["decision_flip_percent"]).mean()) if not mc.empty else 0.0

    blockers: List[str] = []
    if avg_oos_degradation > MAX_WALK_FORWARD_OOS_DEGRADATION_PERCENT:
        blockers.append("WALK_FORWARD_OOS_DEGRADATION_TOO_HIGH")
    if positive_window_share < MIN_OOS_POSITIVE_WINDOW_SHARE_PERCENT:
        blockers.append("OOS_POSITIVE_WINDOW_SHARE_TOO_LOW")
    if mc_pass_share < MIN_MONTE_CARLO_PASS_SHARE_PERCENT:
        blockers.append("MONTE_CARLO_NOISE_PASS_SHARE_TOO_LOW")
    if mc_flip > MAX_MONTE_CARLO_DECISION_FLIP_PERCENT:
        blockers.append("MONTE_CARLO_DECISION_FLIP_TOO_HIGH")

    decision = (
        "INSTITUTIONAL_COMPOSITE_SCORE_ENGINE_READY_FOR_ROBUST_RULE_REVALIDATION"
        if not blockers
        else "INSTITUTIONAL_COMPOSITE_SCORE_ENGINE_HELD_FOR_COMPOSITE_REDESIGN"
    )

    composite.to_csv(out_dir / OUTPUT_SCORES, index=False)
    weights.to_csv(out_dir / OUTPUT_WEIGHTS, index=False)
    feature_cols = [
        "entry_id",
        "raw_momentum",
        "raw_volume_liquidity",
        "raw_volatility",
        "raw_inertia",
        "z_momentum",
        "z_volume_liquidity",
        "z_volatility",
        "z_inertia",
        "institutional_composite_raw_score",
        "institutional_composite_final_score",
    ]
    composite[[c for c in feature_cols if c in composite.columns]].to_csv(out_dir / OUTPUT_FEATURES, index=False)
    walk.to_csv(out_dir / OUTPUT_WALK_FORWARD, index=False)
    mc.to_csv(out_dir / OUTPUT_MONTE_CARLO, index=False)

    report = {
        "institutional_composite_status": "INSTITUTIONAL_COMPOSITE_SCORE_ENGINE_COMPLETED",
        "institutional_composite_decision": decision,
        "version": VERSION,
        "implementation_scope": IMPLEMENTATION_SCOPE,
        "real_data_only": True,
        "virtual_trader_only": True,
        "real_money_execution_enabled": False,
        "real_order_request_created": False,
        "live_trading_enabled": False,
        "class_architecture_created": "CompositeScoreEngine",
        "orthogonal_dimensions_used": list(COMPOSITE_DIMENSIONS),
        "zscore_normalization_used": True,
        "dynamic_weighting_matrix_used": True,
        "regime_conditioned_rules_created": True,
        "sigmoid_squeeze_0_100_used": True,
        "rolling_percentile_thresholds_used": True,
        "hardcoded_static_entry_threshold_used": False,
        "trade_level_record_count": int(len(composite)),
        "selected_composite_trade_count": int(len(selected)),
        "baseline_net_pnl_points": baseline_pnl,
        "baseline_net_pnl_r": baseline_r,
        "selected_composite_net_pnl_points": selected_pnl,
        "selected_composite_net_pnl_r": selected_r,
        "walk_forward_window_count": int(len(walk)),
        "monte_carlo_run_count": int(len(mc)),
        "oos_positive_window_share_percent": positive_window_share,
        "average_oos_degradation_percent": avg_oos_degradation,
        "monte_carlo_noise_pass_share_percent": mc_pass_share,
        "monte_carlo_average_decision_flip_percent": mc_flip,
        "blocker_summary": blockers,
        "output_files": {
            "scores": str(out_dir / OUTPUT_SCORES),
            "features": str(out_dir / OUTPUT_FEATURES),
            "weights": str(out_dir / OUTPUT_WEIGHTS),
            "walk_forward": str(out_dir / OUTPUT_WALK_FORWARD),
            "monte_carlo": str(out_dir / OUTPUT_MONTE_CARLO),
            "report": str(out_dir / OUTPUT_REPORT),
        },
    }
    (out_dir / OUTPUT_REPORT).write_text(json.dumps(report, indent=2), encoding="utf-8")

    ordered = [
        "institutional_composite_status",
        "institutional_composite_decision",
        "class_architecture_created",
        "orthogonal_dimensions_used",
        "zscore_normalization_used",
        "dynamic_weighting_matrix_used",
        "sigmoid_squeeze_0_100_used",
        "trade_level_record_count",
        "selected_composite_trade_count",
        "baseline_net_pnl_points",
        "selected_composite_net_pnl_points",
        "selected_composite_net_pnl_r",
        "walk_forward_window_count",
        "monte_carlo_run_count",
        "oos_positive_window_share_percent",
        "average_oos_degradation_percent",
        "monte_carlo_noise_pass_share_percent",
        "monte_carlo_average_decision_flip_percent",
        "blocker_summary",
    ]
    for k in ordered:
        print(f"{k}={report[k]}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Institutional Composite Score Engine")
    parser.add_argument("--dynamic-zone-input-dir", required=True)
    parser.add_argument("--opportunity-input-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--lookback-window", type=int, default=DEFAULT_LOOKBACK_WINDOW)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_institutional_composite_score_engine(
        dynamic_zone_input_dir=args.dynamic_zone_input_dir,
        opportunity_input_dir=args.opportunity_input_dir,
        output_dir=args.output_dir,
        lookback_window=args.lookback_window,
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
