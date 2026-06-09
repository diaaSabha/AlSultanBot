from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd

from research.intraday_opportunity_scoring_constants import (
    DECISION_APPROVED,
    DECISION_KILL_SWITCH,
    DECISION_REJECTED,
    DECISION_SELECTOR_REJECTED,
    IMPLEMENTATION_SCOPE,
    OUTPUT_FILENAMES,
    STATE_SCORE_MULTIPLIERS,
    STRATEGY_SCORE_MINIMUMS,
    VERSION,
)
from research.intraday_opportunity_virtual_trader import run_intraday_opportunity_virtual_trader

REQUIRED_SELECTOR_FILES = {
    "selector_report": "adaptive_strategy_selector_report.json",
    "selector_decisions": "adaptive_strategy_selector_decisions.csv",
    "selector_virtual": "adaptive_strategy_virtual_trader_decisions.csv",
}
REQUIRED_MSE_FILES = {
    "features": "market_state_features.csv",
    "timeline": "market_state_timeline.csv",
}


def _load_required_inputs(selector_input_dir: Path, mse_input_dir: Path) -> Dict[str, object]:
    missing: List[str] = []
    selector_paths = {k: selector_input_dir / v for k, v in REQUIRED_SELECTOR_FILES.items()}
    mse_paths = {k: mse_input_dir / v for k, v in REQUIRED_MSE_FILES.items()}
    for path in list(selector_paths.values()) + list(mse_paths.values()):
        if not path.exists():
            missing.append(str(path))
    if missing:
        raise FileNotFoundError("Missing required opportunity scoring input files: " + "; ".join(missing))

    selector_report = json.loads(selector_paths["selector_report"].read_text(encoding="utf-8"))
    if selector_report.get("selector_decision") != "ADAPTIVE_STRATEGY_SELECTOR_READY_FOR_OPPORTUNITY_SCORING_REVIEW":
        raise RuntimeError("Selector report is not ready for opportunity scoring review: " + str(selector_report.get("selector_decision")))
    if selector_report.get("real_data_only") is not True:
        raise RuntimeError("Selector report must be real_data_only=true.")
    if selector_report.get("real_money_execution_enabled") is not False:
        raise RuntimeError("Selector report must not enable real money execution.")

    return {
        "selector_report": selector_report,
        "selector_decisions": pd.read_csv(selector_paths["selector_decisions"]),
        "selector_virtual": pd.read_csv(selector_paths["selector_virtual"]),
        "features": pd.read_csv(mse_paths["features"]),
        "timeline": pd.read_csv(mse_paths["timeline"]),
    }


def _merge_inputs(selector_decisions: pd.DataFrame, selector_virtual: pd.DataFrame, features: pd.DataFrame, timeline: pd.DataFrame) -> pd.DataFrame:
    base = selector_decisions.copy()

    # v0.45.6.0-r2: carry the actual virtual-trader size from the selector layer.
    # The selector decision file contains the strategy approval, while the selector
    # virtual-trader file contains the realized executable virtual size. Without this
    # merge, approved opportunities can be scored but never entered because size=0.
    join_cols_virtual = [c for c in ["symbol", "timeframe", "timestamp"] if c in base.columns and c in selector_virtual.columns]
    if len(join_cols_virtual) == 3:
        virtual_cols = [
            c for c in [
                "symbol",
                "timeframe",
                "timestamp",
                "virtual_decision",
                "virtual_size_multiplier",
                "virtual_realized_pnl_points",
            ]
            if c in selector_virtual.columns
        ]
        base = base.merge(
            selector_virtual[virtual_cols],
            on=join_cols_virtual,
            how="left",
            suffixes=("", "_selector_virtual"),
        )

    join_cols = [c for c in ["symbol", "timeframe", "timestamp"] if c in base.columns and c in features.columns]
    if len(join_cols) == 3:
        feature_cols = [c for c in features.columns if c not in base.columns or c in join_cols]
        base = base.merge(features[feature_cols], on=join_cols, how="left", suffixes=("", "_feature"))
    join_cols_timeline = [c for c in ["symbol", "timeframe", "timestamp"] if c in base.columns and c in timeline.columns]
    if len(join_cols_timeline) == 3:
        timeline_cols = [c for c in ["symbol", "timeframe", "timestamp", "prediction_confidence", "close"] if c in timeline.columns]
        for col in timeline_cols:
            if col in base.columns and col not in join_cols_timeline:
                timeline_cols.remove(col)
        base = base.merge(timeline[timeline_cols], on=join_cols_timeline, how="left", suffixes=("", "_timeline"))
    return base.replace([np.inf, -np.inf], np.nan).fillna(0.0)


def _clip_score(value: float) -> float:
    return round(float(max(0.0, min(100.0, value))), 6)


def _safe_abs(value: object) -> float:
    try:
        return abs(float(value))
    except Exception:
        return 0.0


def build_opportunity_scores(merged: pd.DataFrame) -> pd.DataFrame:
    rows = []
    closes = pd.to_numeric(merged.get("close", pd.Series([0.0] * len(merged))), errors="coerce").fillna(0.0)
    close_change = closes.diff().fillna(0.0).abs()
    median_change = float(close_change.rolling(80, min_periods=5).median().replace(0, np.nan).median() or 0.0)
    if median_change <= 0:
        median_change = float(close_change.mean() or 1.0)
    if median_change <= 0:
        median_change = 1.0

    for i, row in merged.iterrows():
        state = str(row.get("engine_market_state", ""))
        strategy = str(row.get("selected_strategy", "NONE"))
        selector_decision = str(row.get("selector_decision", ""))
        direction = str(row.get("strategy_direction", "NONE"))
        confidence = float(row.get("prediction_confidence", row.get("prediction_confidence_timeline", 0.0)))
        strategy_score = float(row.get("strategy_score", 0.0))
        hurst = float(row.get("hurst_exponent", 0.5))
        trend_slope = float(row.get("trend_slope", 0.0))
        volatility_expansion = float(row.get("volatility_expansion", 1.0))
        range_compression = float(row.get("range_compression", 0.0))
        skewness = float(row.get("skewness", 0.0))
        kurtosis = float(row.get("kurtosis", 0.0))
        atr = _safe_abs(row.get("atr", row.get("atr_14", 0.0)))
        rolling_vol = _safe_abs(row.get("rolling_volatility", row.get("volatility", 0.0)))
        ret1 = float(row.get("return_1", 0.0))
        rolling_return_mean = float(row.get("rolling_return_mean", 0.0))
        size_multiplier = float(row.get("virtual_size_multiplier", 0.0)) if "virtual_size_multiplier" in row.index else 0.0

        trend_alignment = 0.0
        if direction == "LONG":
            trend_alignment = max(0.0, trend_slope * 1000.0) + max(0.0, rolling_return_mean * 10000.0)
        elif direction == "SHORT":
            trend_alignment = max(0.0, -trend_slope * 1000.0) + max(0.0, -rolling_return_mean * 10000.0)

        setup_quality_score = _clip_score(0.45 * strategy_score + 35.0 * confidence + 8.0 * min(3.0, trend_alignment))
        if strategy == "MEAN_REVERSION":
            setup_quality_score = _clip_score(0.45 * strategy_score + 28.0 * confidence + 18.0 * max(0.0, 0.55 - hurst) + 8.0 * range_compression)

        current_change = float(close_change.iloc[i]) if i < len(close_change) else 0.0
        momentum_ratio = current_change / median_change if median_change else 0.0
        entry_quality_score = _clip_score(45.0 + 20.0 * confidence + 12.0 * min(2.0, momentum_ratio) + 6.0 * min(2.0, abs(ret1) * 1000.0))
        volatility_quality_score = _clip_score(55.0 + 18.0 * min(2.5, volatility_expansion) - 9.0 * max(0.0, volatility_expansion - 2.4) + 5.0 * min(4.0, atr * 1000.0))
        liquidity_quality_score = _clip_score(62.0 + 8.0 * min(2.0, range_compression) - 6.0 * max(0.0, kurtosis - 5.0))
        false_entry_risk_score = _clip_score(45.0 * (1.0 - min(1.0, confidence)) + 16.0 * (1.0 if state == "CHOPPY_RANDOM_WALK" else 0.0) + 9.0 * max(0.0, 0.5 - hurst) + 7.0 * max(0.0, volatility_expansion - 2.0) + 4.0 * max(0.0, kurtosis - 3.5))
        reward_risk_score = _clip_score(50.0 + 0.25 * strategy_score + 10.0 * max(0.0, hurst - 0.5) + 5.0 * min(2.0, volatility_expansion) - 0.30 * false_entry_risk_score)
        timing_quality_score = _clip_score(42.0 + 30.0 * confidence + 10.0 * min(2.0, momentum_ratio) - 0.20 * false_entry_risk_score)

        raw_score = (
            0.22 * setup_quality_score
            + 0.17 * entry_quality_score
            + 0.14 * volatility_quality_score
            + 0.12 * liquidity_quality_score
            + 0.18 * reward_risk_score
            + 0.17 * timing_quality_score
            - 0.22 * false_entry_risk_score
        )
        score = _clip_score(raw_score * STATE_SCORE_MULTIPLIERS.get(state, 0.85))
        min_required = float(STRATEGY_SCORE_MINIMUMS.get(strategy, 64.0))
        if selector_decision != "SELECTOR_VIRTUAL_CANDIDATE":
            opportunity_decision = DECISION_SELECTOR_REJECTED
            reason = "selector did not approve virtual candidate"
        elif state == "CHOPPY_RANDOM_WALK":
            opportunity_decision = DECISION_KILL_SWITCH
            reason = "MSE kill switch state blocks opportunity"
        elif score < min_required:
            opportunity_decision = DECISION_REJECTED
            reason = f"opportunity_score {score} below required {min_required} for {strategy}"
        elif false_entry_risk_score >= 62.0:
            opportunity_decision = DECISION_REJECTED
            reason = f"false_entry_risk_score {false_entry_risk_score} too high"
        else:
            opportunity_decision = DECISION_APPROVED
            reason = "opportunity score, false-entry risk, and selector permission approved"

        rows.append({
            "symbol": row.get("symbol", "UNKNOWN"),
            "timeframe": row.get("timeframe", "UNKNOWN"),
            "timestamp": row.get("timestamp", 0),
            "close": float(row.get("close", row.get("close_timeline", 0.0))),
            "engine_market_state": state,
            "selected_strategy": strategy,
            "strategy_direction": direction,
            "selector_decision": selector_decision,
            "strategy_score": round(strategy_score, 6),
            "prediction_confidence": round(confidence, 8),
            "setup_quality_score": setup_quality_score,
            "entry_quality_score": entry_quality_score,
            "volatility_quality_score": volatility_quality_score,
            "liquidity_quality_score": liquidity_quality_score,
            "false_entry_risk_score": false_entry_risk_score,
            "reward_risk_score": reward_risk_score,
            "timing_quality_score": timing_quality_score,
            "opportunity_score": score,
            "minimum_required_opportunity_score": min_required,
            "opportunity_decision": opportunity_decision,
            "opportunity_reason": reason,
            "virtual_size_multiplier": round(size_multiplier, 6),
        })
    return pd.DataFrame(rows)


def summarize_quality(scores: pd.DataFrame, virtual: pd.DataFrame) -> pd.DataFrame:
    if scores.empty:
        return pd.DataFrame()

    required_virtual_cols = ["symbol", "timeframe", "timestamp", "virtual_realized_pnl_points"]
    for col in required_virtual_cols:
        if col not in virtual.columns:
            virtual[col] = 0.0 if col == "virtual_realized_pnl_points" else ""

    merged = scores.merge(
        virtual[required_virtual_cols],
        on=["symbol", "timeframe", "timestamp"],
        how="left",
    )
    merged["virtual_realized_pnl_points"] = pd.to_numeric(
        merged["virtual_realized_pnl_points"], errors="coerce"
    ).fillna(0.0)

    rows = []
    for (state, strategy), group in merged.groupby(["engine_market_state", "selected_strategy"], dropna=False):
        approved = group[group["opportunity_decision"] == DECISION_APPROVED]
        pnl = group["virtual_realized_pnl_points"].fillna(0.0)
        approved_pnl = approved["virtual_realized_pnl_points"].fillna(0.0) if len(approved) else pd.Series(dtype=float)
        gross_win = float(approved_pnl[approved_pnl > 0].sum())
        gross_loss = float(abs(approved_pnl[approved_pnl < 0].sum()))
        pf = 999.0 if gross_loss == 0 and gross_win > 0 else (gross_win / gross_loss if gross_loss > 0 else 0.0)
        rows.append({
            "engine_market_state": state,
            "selected_strategy": strategy,
            "record_count": int(len(group)),
            "approved_opportunity_count": int(len(approved)),
            "average_opportunity_score": round(float(group["opportunity_score"].mean()), 6),
            "average_false_entry_risk_score": round(float(group["false_entry_risk_score"].mean()), 6),
            "virtual_net_pnl_points_all": round(float(pnl.sum()), 10),
            "virtual_net_pnl_points_approved": round(float(approved_pnl.sum()) if len(approved_pnl) else 0.0, 10),
            "approved_profit_factor_points": round(float(pf), 6),
        })
    return pd.DataFrame(rows).sort_values(["engine_market_state", "selected_strategy"]).reset_index(drop=True)


def run_intraday_opportunity_scoring(
    selector_input_dir: Path,
    mse_input_dir: Path,
    output_dir: Path,
    overwrite: bool,
    progress: bool,
    max_holding_bars: int,
) -> Dict[str, object]:
    inputs = _load_required_inputs(selector_input_dir, mse_input_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    merged = _merge_inputs(inputs["selector_decisions"], inputs["selector_virtual"], inputs["features"], inputs["timeline"])
    scores = build_opportunity_scores(merged)
    virtual = run_intraday_opportunity_virtual_trader(scores, max_holding_bars=max_holding_bars)
    quality = summarize_quality(scores, virtual)

    paths = {key: output_dir / name for key, name in OUTPUT_FILENAMES.items()}
    for path in paths.values():
        if path.exists() and not overwrite:
            raise FileExistsError(f"Refusing to overwrite existing file without --overwrite: {path}")

    scores.to_csv(paths["opportunity_scores"], index=False)
    scores.to_csv(paths["opportunity_decisions"], index=False)
    virtual.to_csv(paths["opportunity_virtual_trader"], index=False)
    quality.to_csv(paths["quality_summary"], index=False)

    approved_count = int((scores["opportunity_decision"] == DECISION_APPROVED).sum())
    rejected_count = int((scores["opportunity_decision"] == DECISION_REJECTED).sum())
    selector_rejected_count = int((scores["opportunity_decision"] == DECISION_SELECTOR_REJECTED).sum())
    kill_switch_count = int((scores["opportunity_decision"] == DECISION_KILL_SWITCH).sum())
    virtual_enter_count = int((virtual["virtual_decision"] == "OPPORTUNITY_VIRTUAL_ENTER").sum())
    virtual_exit_count = int((virtual["virtual_decision"] == "OPPORTUNITY_VIRTUAL_EXIT").sum())
    virtual_skip_count = int(virtual["virtual_decision"].str.contains("SKIP", na=False).sum())
    virtual_net_pnl_points = round(float(virtual["virtual_realized_pnl_points"].sum()), 10)
    selector_pnl = float(inputs["selector_report"].get("virtual_net_pnl_points", 0.0))

    blocker_summary: List[str] = []
    if approved_count == 0:
        blocker_summary.append("NO_APPROVED_OPPORTUNITIES")
    approved_size_zero_count = int(((scores["opportunity_decision"] == DECISION_APPROVED) & (pd.to_numeric(scores["virtual_size_multiplier"], errors="coerce").fillna(0.0) <= 0.0)).sum())
    if virtual_enter_count == 0 and approved_count > 0:
        blocker_summary.append("APPROVED_OPPORTUNITIES_NOT_ENTERED_BY_VIRTUAL_TRADER")

    decision = "INTRADAY_OPPORTUNITY_SCORING_READY_FOR_FILTER_VALIDATION_REVIEW" if not blocker_summary else "INTRADAY_OPPORTUNITY_SCORING_HELD_FOR_SCORING_RECALIBRATION"
    report: Dict[str, object] = {
        "opportunity_status": "INTRADAY_OPPORTUNITY_SCORING_COMPLETED",
        "opportunity_decision": decision,
        "version": VERSION,
        "implementation_scope": IMPLEMENTATION_SCOPE,
        "real_data_only": True,
        "virtual_trader_enabled": True,
        "real_money_execution_enabled": False,
        "real_order_request_created": False,
        "live_trading_enabled": False,
        "source_selector_decision": inputs["selector_report"].get("selector_decision"),
        "source_selector_version": inputs["selector_report"].get("version"),
        "source_selector_virtual_net_pnl_points": round(selector_pnl, 10),
        "opportunity_record_count": int(len(scores)),
        "approved_opportunity_count": approved_count,
        "approved_opportunity_size_zero_count": approved_size_zero_count,
        "rejected_opportunity_count": rejected_count,
        "selector_rejected_count": selector_rejected_count,
        "kill_switch_rejected_count": kill_switch_count,
        "average_opportunity_score": round(float(scores["opportunity_score"].mean()), 6) if len(scores) else 0.0,
        "average_false_entry_risk_score": round(float(scores["false_entry_risk_score"].mean()), 6) if len(scores) else 0.0,
        "virtual_enter_count": virtual_enter_count,
        "virtual_exit_count": virtual_exit_count,
        "virtual_skip_count": virtual_skip_count,
        "virtual_net_pnl_points": virtual_net_pnl_points,
        "virtual_pnl_improvement_vs_selector_points": round(float(virtual_net_pnl_points - selector_pnl), 10),
        "max_holding_bars": max_holding_bars,
        "output_files": {key: str(path) for key, path in paths.items()},
        "blocker_summary": blocker_summary,
    }
    paths["report"].write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    if progress:
        for key in [
            "opportunity_status",
            "opportunity_decision",
            "source_selector_decision",
            "opportunity_record_count",
            "approved_opportunity_count",
            "rejected_opportunity_count",
            "selector_rejected_count",
            "kill_switch_rejected_count",
            "virtual_enter_count",
            "virtual_exit_count",
            "virtual_skip_count",
            "virtual_net_pnl_points",
            "virtual_pnl_improvement_vs_selector_points",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}", flush=True)
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--selector-input-dir", default="memory/adaptive_strategy_selector")
    parser.add_argument("--mse-input-dir", default="memory/market_state_engine")
    parser.add_argument("--output-dir", default="memory/intraday_opportunity_scoring")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--max-holding-bars", type=int, default=6)
    args = parser.parse_args()
    run_intraday_opportunity_scoring(
        selector_input_dir=Path(args.selector_input_dir),
        mse_input_dir=Path(args.mse_input_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
        max_holding_bars=args.max_holding_bars,
    )


if __name__ == "__main__":
    main()
