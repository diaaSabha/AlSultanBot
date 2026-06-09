from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

from research.adaptive_strategy_permission_matrix import build_strategy_permission_matrix, is_strategy_allowed
from research.adaptive_strategy_selector_constants import (
    IMPLEMENTATION_SCOPE,
    MARKET_STATES,
    STATE_TO_PRIMARY_STRATEGY,
    STRATEGY_BREAKOUT_MOMENTUM_LONG,
    STRATEGY_MEAN_REVERSION,
    STRATEGY_NONE,
    STRATEGY_PANIC_SHORT_DEFENSE,
    STRATEGY_SHORT_TREND_FOLLOWING,
    STRATEGY_TREND_FOLLOWING_LONG,
    VERSION,
)
from research.adaptive_strategy_virtual_trader import run_adaptive_strategy_virtual_trader

REQUIRED_INPUT_FILES = {
    "mse_report": "market_state_engine_report.json",
    "timeline": "market_state_timeline.csv",
    "features": "market_state_features.csv",
    "mse_permissions": "permission_matrix_decisions.csv",
    "mse_exit_directives": "exit_intelligence_directives.csv",
    "mse_position_sizing": "position_sizing_directives.csv",
}


def _load_required_inputs(mse_input_dir: Path) -> Dict[str, object]:
    missing = []
    paths: Dict[str, Path] = {}
    for key, name in REQUIRED_INPUT_FILES.items():
        path = mse_input_dir / name
        paths[key] = path
        if not path.exists():
            missing.append(str(path))
    if missing:
        raise FileNotFoundError("Missing required MSE output files: " + "; ".join(missing))

    report = json.loads(paths["mse_report"].read_text(encoding="utf-8"))
    if report.get("mse_decision") != "MARKET_STATE_ENGINE_READY_FOR_STRATEGY_SELECTOR_REVIEW":
        raise RuntimeError("MSE report is not ready for selector review: " + str(report.get("mse_decision")))
    if report.get("real_data_only") is not True:
        raise RuntimeError("MSE report must be real_data_only=true.")
    if report.get("fallback_used") is True or report.get("proxy_models_used") is True:
        raise RuntimeError("MSE report indicates fallback/proxy usage; selector requires exact MSE outputs.")

    data = {
        "report": report,
        "timeline": pd.read_csv(paths["timeline"]),
        "features": pd.read_csv(paths["features"]),
        "mse_permissions": pd.read_csv(paths["mse_permissions"]),
        "mse_exit_directives": pd.read_csv(paths["mse_exit_directives"]),
        "mse_position_sizing": pd.read_csv(paths["mse_position_sizing"]),
    }
    return data


def _merge_timeline_features(timeline: pd.DataFrame, features: pd.DataFrame) -> pd.DataFrame:
    join_cols = [c for c in ["symbol", "timeframe", "timestamp"] if c in timeline.columns and c in features.columns]
    if len(join_cols) == 3:
        feature_cols = [
            c for c in features.columns
            if c not in timeline.columns or c in join_cols
        ]
        merged = timeline.merge(features[feature_cols], on=join_cols, how="left", suffixes=("", "_feature"))
    else:
        merged = timeline.copy()
        for c in features.columns:
            if c not in merged.columns:
                merged[c] = features[c].reindex(merged.index).values[: len(merged)]
    return merged.replace([np.inf, -np.inf], np.nan).fillna(0.0)


def _score_strategy(row: pd.Series, strategy: str) -> Tuple[float, str, str]:
    state = str(row.get("engine_market_state", ""))
    confidence = float(row.get("prediction_confidence", 0.0))
    trend_slope = float(row.get("trend_slope", 0.0))
    hurst = float(row.get("hurst_exponent", 0.5))
    volatility_expansion = float(row.get("volatility_expansion", 1.0))
    range_compression = float(row.get("range_compression", 0.0))
    rolling_return_mean = float(row.get("rolling_return_mean", 0.0))
    skewness = float(row.get("skewness", 0.0))
    kurtosis = float(row.get("kurtosis", 0.0))

    if state == "CHOPPY_RANDOM_WALK" or strategy == STRATEGY_NONE:
        return 0.0, "NONE", "CHOPPY_RANDOM_WALK kill switch blocks strategy selection"

    if strategy == STRATEGY_TREND_FOLLOWING_LONG:
        direction_ok = trend_slope > 0.0 or rolling_return_mean > 0.0
        quality = 100.0 * confidence + 25.0 * max(trend_slope, 0.0) * 1000.0 + 10.0 * max(hurst - 0.5, 0.0)
        direction = "LONG"
        reason = "QUIET_BULL trend-following requires positive slope/return and persistent confidence"
        return (quality if direction_ok else quality * 0.45), direction, reason

    if strategy == STRATEGY_BREAKOUT_MOMENTUM_LONG:
        direction_ok = (trend_slope > 0.0 or rolling_return_mean > 0.0) and volatility_expansion >= 1.0
        quality = 100.0 * confidence + 15.0 * max(volatility_expansion - 1.0, 0.0) + 8.0 * max(skewness, 0.0)
        direction = "LONG"
        reason = "VOLATILE_BULL breakout requires upside pressure and volatility expansion"
        return (quality if direction_ok else quality * 0.40), direction, reason

    if strategy == STRATEGY_SHORT_TREND_FOLLOWING:
        direction_ok = trend_slope < 0.0 or rolling_return_mean < 0.0
        quality = 100.0 * confidence + 25.0 * abs(min(trend_slope, 0.0)) * 1000.0 + 10.0 * max(hurst - 0.5, 0.0)
        direction = "SHORT"
        reason = "QUIET_BEAR virtual short trend-following requires negative slope/return"
        return (quality if direction_ok else quality * 0.45), direction, reason

    if strategy == STRATEGY_PANIC_SHORT_DEFENSE:
        direction_ok = (trend_slope < 0.0 or rolling_return_mean < 0.0) and volatility_expansion >= 1.0
        quality = 100.0 * confidence + 12.0 * max(volatility_expansion - 1.0, 0.0) + 3.0 * max(kurtosis, 0.0)
        direction = "SHORT"
        reason = "VOLATILE_BEAR panic defense uses virtual short bias with fast-exit and reduced size"
        return (quality if direction_ok else quality * 0.35), direction, reason

    if strategy == STRATEGY_MEAN_REVERSION:
        range_ok = hurst < 0.52 or range_compression >= 0.75
        quality = 100.0 * confidence + 15.0 * max(0.5 - hurst, 0.0) + 10.0 * range_compression
        direction = "LONG" if float(row.get("return_1", 0.0)) < 0 else "SHORT"
        reason = "QUIET_RANGE mean-reversion requires Hurst/range compression confirmation"
        return (quality if range_ok else quality * 0.50), direction, reason

    return 0.0, "NONE", "No compatible selector rule"


def build_adaptive_strategy_decisions(
    merged: pd.DataFrame,
    min_strategy_score: float,
    min_prediction_confidence: float,
) -> pd.DataFrame:
    rows = []
    for _, row in merged.iterrows():
        state = str(row.get("engine_market_state", ""))
        confidence = float(row.get("prediction_confidence", 0.0))
        strategy = STATE_TO_PRIMARY_STRATEGY.get(state, STRATEGY_NONE)
        allowed = is_strategy_allowed(state, strategy)
        score, direction, reason = _score_strategy(row, strategy)
        confidence_ok = confidence >= min_prediction_confidence
        score_ok = score >= min_strategy_score
        kill_switch = state == "CHOPPY_RANDOM_WALK"
        if kill_switch:
            selector_decision = "SELECTOR_KILL_SWITCH_SKIP"
        elif not allowed:
            selector_decision = "SELECTOR_STRATEGY_BLOCKED"
        elif not confidence_ok:
            selector_decision = "SELECTOR_CONFIDENCE_SKIP"
        elif not score_ok:
            selector_decision = "SELECTOR_SCORE_SKIP"
        else:
            selector_decision = "SELECTOR_VIRTUAL_CANDIDATE"
        rows.append({
            "symbol": row.get("symbol", "UNKNOWN"),
            "timeframe": row.get("timeframe", "UNKNOWN"),
            "timestamp": row.get("timestamp", 0),
            "close": float(row.get("close", 0.0)),
            "engine_market_state": state,
            "prediction_confidence": confidence,
            "selected_strategy": strategy,
            "strategy_direction": direction,
            "strategy_score": round(float(score), 6),
            "strategy_allowed": bool(allowed),
            "selector_decision": selector_decision,
            "selector_reason": reason,
            "hurst_exponent": float(row.get("hurst_exponent", 0.5)),
            "trend_slope": float(row.get("trend_slope", 0.0)),
            "volatility_expansion": float(row.get("volatility_expansion", 1.0)),
            "range_compression": float(row.get("range_compression", 0.0)),
        })
    return pd.DataFrame(rows)


def summarize_selector_quality(decisions: pd.DataFrame, virtual: pd.DataFrame) -> pd.DataFrame:
    if decisions.empty:
        return pd.DataFrame()
    merged = decisions.merge(
        virtual[["symbol", "timeframe", "timestamp", "virtual_realized_pnl_points"]],
        on=["symbol", "timeframe", "timestamp"],
        how="left",
    )
    rows = []
    for (state, strategy), group in merged.groupby(["engine_market_state", "selected_strategy"], dropna=False):
        candidate_count = int((group["selector_decision"] == "SELECTOR_VIRTUAL_CANDIDATE").sum())
        avg_score = float(group["strategy_score"].mean()) if len(group) else 0.0
        pnl = group["virtual_realized_pnl_points"].fillna(0.0)
        wins = int((pnl > 0).sum())
        losses = int((pnl < 0).sum())
        gross_win = float(pnl[pnl > 0].sum())
        gross_loss = float(abs(pnl[pnl < 0].sum()))
        pf = 999.0 if gross_loss == 0 and gross_win > 0 else (gross_win / gross_loss if gross_loss > 0 else 0.0)
        rows.append({
            "engine_market_state": state,
            "selected_strategy": strategy,
            "record_count": int(len(group)),
            "candidate_count": candidate_count,
            "average_strategy_score": round(avg_score, 6),
            "virtual_win_count": wins,
            "virtual_loss_count": losses,
            "virtual_net_pnl_points": round(float(pnl.sum()), 10),
            "virtual_profit_factor_points": round(float(pf), 6),
        })
    return pd.DataFrame(rows).sort_values(["engine_market_state", "selected_strategy"]).reset_index(drop=True)


def run_adaptive_strategy_selector(
    mse_input_dir: Path,
    output_dir: Path,
    overwrite: bool,
    progress: bool,
    min_strategy_score: float,
    min_prediction_confidence: float,
    max_holding_bars: int,
) -> Dict[str, object]:
    inputs = _load_required_inputs(mse_input_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    timeline = inputs["timeline"]
    features = inputs["features"]
    merged = _merge_timeline_features(timeline, features)
    permission_matrix = build_strategy_permission_matrix()
    decisions = build_adaptive_strategy_decisions(merged, min_strategy_score, min_prediction_confidence)
    virtual = run_adaptive_strategy_virtual_trader(decisions, max_holding_bars=max_holding_bars)
    quality = summarize_selector_quality(decisions, virtual)

    paths = {
        "strategy_permission_matrix": output_dir / "strategy_permission_matrix.csv",
        "strategy_selector_decisions": output_dir / "adaptive_strategy_selector_decisions.csv",
        "strategy_virtual_trader": output_dir / "adaptive_strategy_virtual_trader_decisions.csv",
        "strategy_quality": output_dir / "adaptive_strategy_quality_summary.csv",
        "selector_report": output_dir / "adaptive_strategy_selector_report.json",
    }
    for path in paths.values():
        if path.exists() and not overwrite:
            raise FileExistsError(f"Refusing to overwrite existing file without --overwrite: {path}")

    permission_matrix.to_csv(paths["strategy_permission_matrix"], index=False)
    decisions.to_csv(paths["strategy_selector_decisions"], index=False)
    virtual.to_csv(paths["strategy_virtual_trader"], index=False)
    quality.to_csv(paths["strategy_quality"], index=False)

    selector_candidate_count = int((decisions["selector_decision"] == "SELECTOR_VIRTUAL_CANDIDATE").sum())
    selector_kill_switch_count = int((decisions["selector_decision"] == "SELECTOR_KILL_SWITCH_SKIP").sum())
    selector_score_skip_count = int((decisions["selector_decision"] == "SELECTOR_SCORE_SKIP").sum())
    virtual_enter_count = int((virtual["virtual_decision"] == "ADAPTIVE_VIRTUAL_ENTER").sum())
    virtual_exit_count = int((virtual["virtual_decision"] == "ADAPTIVE_VIRTUAL_EXIT").sum())
    virtual_skip_count = int(virtual["virtual_decision"].str.contains("SKIP", na=False).sum())
    selected_strategy_distribution = decisions["selected_strategy"].value_counts().to_dict()
    candidate_strategy_distribution = decisions.loc[decisions["selector_decision"] == "SELECTOR_VIRTUAL_CANDIDATE", "selected_strategy"].value_counts().to_dict()
    blocker_summary: List[str] = []
    if selector_candidate_count == 0:
        blocker_summary.append("NO_SELECTOR_VIRTUAL_CANDIDATES")
    if virtual_enter_count == 0 and selector_candidate_count > 0:
        blocker_summary.append("SELECTOR_CANDIDATES_NOT_ENTERED_BY_VIRTUAL_TRADER")
    if len(candidate_strategy_distribution) == 0:
        blocker_summary.append("NO_CANDIDATE_STRATEGY_DIVERSITY")

    decision = "ADAPTIVE_STRATEGY_SELECTOR_READY_FOR_OPPORTUNITY_SCORING_REVIEW" if not blocker_summary else "ADAPTIVE_STRATEGY_SELECTOR_HELD_FOR_SELECTOR_RECALIBRATION"
    report: Dict[str, object] = {
        "selector_status": "ADAPTIVE_STRATEGY_SELECTOR_COMPLETED",
        "selector_decision": decision,
        "version": VERSION,
        "implementation_scope": IMPLEMENTATION_SCOPE,
        "real_data_only": True,
        "source_mse_decision": inputs["report"].get("mse_decision"),
        "source_mse_version": inputs["report"].get("version"),
        "market_state_runtime_enabled": True,
        "adaptive_strategy_selector_enabled": True,
        "virtual_trader_enabled": True,
        "real_money_execution_enabled": False,
        "real_order_request_created": False,
        "live_trading_enabled": False,
        "strategy_runtime_execution_enabled": False,
        "target_market_states": MARKET_STATES,
        "strategy_permission_matrix_created": True,
        "selector_record_count": int(len(decisions)),
        "selector_candidate_count": selector_candidate_count,
        "selector_kill_switch_count": selector_kill_switch_count,
        "selector_score_skip_count": selector_score_skip_count,
        "virtual_enter_count": virtual_enter_count,
        "virtual_exit_count": virtual_exit_count,
        "virtual_skip_count": virtual_skip_count,
        "selected_strategy_distribution": selected_strategy_distribution,
        "candidate_strategy_distribution": candidate_strategy_distribution,
        "virtual_net_pnl_points": round(float(virtual["virtual_realized_pnl_points"].sum()), 10),
        "min_strategy_score": min_strategy_score,
        "min_prediction_confidence": min_prediction_confidence,
        "max_holding_bars": max_holding_bars,
        "output_files": {key: str(path) for key, path in paths.items()},
        "blocker_summary": blocker_summary,
    }
    paths["selector_report"].write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    if progress:
        for key in [
            "selector_status",
            "selector_decision",
            "source_mse_decision",
            "selector_record_count",
            "selector_candidate_count",
            "selector_kill_switch_count",
            "virtual_enter_count",
            "virtual_exit_count",
            "virtual_skip_count",
            "virtual_net_pnl_points",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}", flush=True)
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mse-input-dir", default="memory/market_state_engine")
    parser.add_argument("--output-dir", default="memory/adaptive_strategy_selector")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--min-strategy-score", type=float, default=55.0)
    parser.add_argument("--min-prediction-confidence", type=float, default=0.55)
    parser.add_argument("--max-holding-bars", type=int, default=8)
    args = parser.parse_args()
    run_adaptive_strategy_selector(
        mse_input_dir=Path(args.mse_input_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
        min_strategy_score=args.min_strategy_score,
        min_prediction_confidence=args.min_prediction_confidence,
        max_holding_bars=args.max_holding_bars,
    )


if __name__ == "__main__":
    main()
