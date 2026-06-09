from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

import numpy as np
import pandas as pd

from research.dynamic_opportunity_threshold_constants import (
    APPROVED,
    BLOCKED_STATES,
    DECISION_HELD,
    DECISION_READY,
    GUARDRAILS,
    IMPLEMENTATION_SCOPE,
    KILL_SWITCH_REJECTED,
    MAX_APPROVED_SHARE_FOR_READY,
    MIN_CELL_RECORD_COUNT,
    MIN_CELLS_WITH_TRADES_FOR_READY,
    MIN_IMPROVEMENT_POINTS_FOR_READY,
    MIN_POSITIVE_CELL_SHARE_FOR_READY,
    MIN_TRADE_COUNT_GLOBAL,
    MIN_TRADE_COUNT_PER_CELL,
    OUTPUT_FILENAMES,
    REJECTED,
    ROLLING_PERFORMANCE_WINDOWS,
    SCORE_BANDS,
    SELECTOR_REJECTED,
    SOURCE_READY_DECISION,
    STATUS_COMPLETED,
    VERSION,
)
from research.intraday_opportunity_virtual_trader import run_intraday_opportunity_virtual_trader

REQUIRED_INPUT_FILES = {
    "opportunity_report": "intraday_opportunity_scoring_report.json",
    "scores": "intraday_opportunity_scores.csv",
    "decisions": "intraday_opportunity_decisions.csv",
    "virtual": "intraday_opportunity_virtual_trader_decisions.csv",
}

CELL_KEYS = ["engine_market_state", "selected_strategy", "symbol", "timeframe"]


@dataclass(frozen=True)
class DynamicThreshold:
    engine_market_state: str
    selected_strategy: str
    symbol: str
    timeframe: str
    record_count: int
    selected_trade_count: int
    selected_opportunity_threshold: float
    selected_false_entry_cap: float
    selected_reward_risk_minimum: float
    selected_timing_quality_minimum: float
    threshold_selection_mode: str
    threshold_quality_score: float
    cell_net_pnl_points: float
    cell_profit_factor_points: float
    cell_win_rate_percent: float
    cell_false_entry_rate_percent: float
    cell_average_score: float
    recent_performance_adjustment: float
    final_dynamic_threshold: float


def _ensure_output_dir(output_dir: Path, overwrite: bool) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    if overwrite:
        for name in OUTPUT_FILENAMES.values():
            p = output_dir / name
            if p.exists():
                p.unlink()


def _load_inputs(opportunity_input_dir: Path) -> Dict[str, object]:
    paths = {k: opportunity_input_dir / v for k, v in REQUIRED_INPUT_FILES.items()}
    missing = [str(p) for p in paths.values() if not p.exists()]
    if missing:
        raise FileNotFoundError("Missing required dynamic threshold inputs: " + "; ".join(missing))

    report = json.loads(paths["opportunity_report"].read_text(encoding="utf-8"))
    if report.get("opportunity_decision") != SOURCE_READY_DECISION:
        raise RuntimeError(
            "Opportunity scoring report is not ready for dynamic threshold review: "
            + str(report.get("opportunity_decision"))
        )
    if report.get("real_data_only") is not True:
        raise RuntimeError("Opportunity scoring report must be real_data_only=true.")
    if report.get("real_money_execution_enabled") is not False:
        raise RuntimeError("Opportunity scoring report must have real_money_execution_enabled=false.")

    return {
        "report": report,
        "scores": pd.read_csv(paths["scores"]),
        "decisions": pd.read_csv(paths["decisions"]),
        "virtual": pd.read_csv(paths["virtual"]),
    }


def _numeric(df: pd.DataFrame, col: str, default: float = 0.0) -> pd.Series:
    if col not in df.columns:
        return pd.Series([default] * len(df), index=df.index, dtype=float)
    return pd.to_numeric(df[col], errors="coerce").fillna(default)


def _prepare_base(scores: pd.DataFrame, decisions: pd.DataFrame, virtual: pd.DataFrame) -> pd.DataFrame:
    base = decisions.copy()
    join_cols = [c for c in ["symbol", "timeframe", "timestamp"] if c in base.columns and c in scores.columns]
    if len(join_cols) == 3:
        score_cols = [
            c
            for c in [
                "symbol",
                "timeframe",
                "timestamp",
                "close",
                "setup_quality_score",
                "entry_quality_score",
                "volatility_quality_score",
                "liquidity_quality_score",
                "false_entry_risk_score",
                "reward_risk_score",
                "timing_quality_score",
                "opportunity_score",
                "virtual_size_multiplier",
            ]
            if c in scores.columns
        ]
        base = base.merge(scores[score_cols], on=join_cols, how="left", suffixes=("", "_score"))

    if len(join_cols) == 3 and all(c in virtual.columns for c in join_cols):
        virtual_cols = [
            c
            for c in [
                "symbol",
                "timeframe",
                "timestamp",
                "virtual_decision",
                "virtual_realized_pnl_points",
                "virtual_size_multiplier",
            ]
            if c in virtual.columns
        ]
        base = base.merge(virtual[virtual_cols], on=join_cols, how="left", suffixes=("", "_base_virtual"))

    defaults = {
        "engine_market_state": "UNKNOWN",
        "selected_strategy": "NONE",
        "strategy_direction": "NONE",
        "opportunity_decision": "",
        "selector_decision": "",
    }
    for col, default in defaults.items():
        if col not in base.columns:
            base[col] = default
        base[col] = base[col].astype(str)

    for col, default in [
        ("close", 0.0),
        ("opportunity_score", 0.0),
        ("false_entry_risk_score", 100.0),
        ("reward_risk_score", 0.0),
        ("timing_quality_score", 0.0),
        ("virtual_size_multiplier", 0.0),
        ("virtual_realized_pnl_points", 0.0),
    ]:
        if col not in base.columns:
            base[col] = default
        base[col] = pd.to_numeric(base[col], errors="coerce").fillna(default)

    return base.replace([np.inf, -np.inf], np.nan).fillna(0.0)


def _score_band(value: float) -> str:
    v = float(value)
    for low, high in SCORE_BANDS:
        if low <= v < high:
            if high == 101:
                return "90+"
            return f"{low}-{high}"
    return "UNKNOWN"


def build_score_band_performance(base: pd.DataFrame) -> pd.DataFrame:
    out = base.copy()
    out["score_band"] = out["opportunity_score"].map(_score_band)
    rows: List[Dict[str, object]] = []
    for keys, group in out.groupby(CELL_KEYS + ["score_band"], dropna=False):
        pnl = _numeric(group, "virtual_realized_pnl_points")
        gross_win = float(pnl[pnl > 0].sum())
        gross_loss = float(abs(pnl[pnl < 0].sum()))
        trade_count = int(group.get("virtual_decision", pd.Series([""] * len(group))).astype(str).eq("OPPORTUNITY_VIRTUAL_EXIT").sum())
        win_count = int((pnl > 0).sum())
        loss_count = int((pnl < 0).sum())
        pf = round(gross_win / gross_loss, 6) if gross_loss > 0 else (999.0 if gross_win > 0 else 0.0)
        rows.append({
            "engine_market_state": keys[0],
            "selected_strategy": keys[1],
            "symbol": keys[2],
            "timeframe": keys[3],
            "score_band": keys[4],
            "record_count": int(len(group)),
            "trade_count": trade_count,
            "win_count": win_count,
            "loss_count": loss_count,
            "win_rate_percent": round(float(win_count / max(1, win_count + loss_count) * 100.0), 6),
            "net_pnl_points": round(float(pnl.sum()), 10),
            "gross_win_points": round(gross_win, 10),
            "gross_loss_points": round(gross_loss, 10),
            "profit_factor_points": pf,
            "average_opportunity_score": round(float(_numeric(group, "opportunity_score").mean()), 6),
            "average_false_entry_risk_score": round(float(_numeric(group, "false_entry_risk_score", 100.0).mean()), 6),
            "average_reward_risk_score": round(float(_numeric(group, "reward_risk_score").mean()), 6),
        })
    return pd.DataFrame(rows)


def _recent_performance_adjustment(group: pd.DataFrame) -> float:
    pnl = _numeric(group, "virtual_realized_pnl_points")
    if pnl.empty:
        return 0.0
    adjustments = []
    for window in ROLLING_PERFORMANCE_WINDOWS:
        tail = pnl.tail(min(window, len(pnl)))
        net = float(tail.sum())
        if net > 0:
            adjustments.append(-2.0)
        elif net < 0:
            adjustments.append(3.0)
        else:
            adjustments.append(0.0)
    return round(float(sum(adjustments)), 6)


def _candidate_thresholds_for_cell(group: pd.DataFrame) -> Iterable[Tuple[float, float, float, float]]:
    scores = _numeric(group, "opportunity_score")
    false_risk = _numeric(group, "false_entry_risk_score", 100.0)
    rr = _numeric(group, "reward_risk_score")
    timing = _numeric(group, "timing_quality_score")
    score_candidates = sorted(set([50.0, 55.0, 60.0, 65.0, 70.0, 75.0, 80.0, 85.0] + [float(np.nanpercentile(scores, q)) for q in [40, 50, 60, 70, 80] if len(scores)]))
    false_caps = sorted(set([35.0, 45.0, 55.0, 65.0] + [float(np.nanpercentile(false_risk, q)) for q in [50, 60, 70, 80] if len(false_risk)]))
    rr_mins = sorted(set([30.0, 40.0, 45.0, 50.0, 60.0] + [float(np.nanpercentile(rr, q)) for q in [40, 50, 60, 70] if len(rr)]))
    timing_mins = sorted(set([30.0, 40.0, 45.0, 50.0, 60.0] + [float(np.nanpercentile(timing, q)) for q in [40, 50, 60, 70] if len(timing)]))
    for score in score_candidates:
        score = max(GUARDRAILS["minimum_opportunity_threshold"], min(GUARDRAILS["maximum_opportunity_threshold"], round(score, 6)))
        for false_cap in false_caps:
            false_cap = max(GUARDRAILS["minimum_false_entry_cap"], min(GUARDRAILS["maximum_false_entry_cap"], round(false_cap, 6)))
            for rr_min in rr_mins:
                rr_min = max(GUARDRAILS["minimum_reward_risk"], min(GUARDRAILS["maximum_reward_risk"], round(rr_min, 6)))
                for timing_min in timing_mins:
                    timing_min = max(GUARDRAILS["minimum_timing_quality"], min(GUARDRAILS["maximum_timing_quality"], round(timing_min, 6)))
                    yield score, false_cap, rr_min, timing_min


def _evaluate_cell_candidate(group: pd.DataFrame, score_t: float, false_cap: float, rr_min: float, timing_min: float) -> Dict[str, object]:
    mask = (
        _numeric(group, "opportunity_score") >= score_t
    ) & (
        _numeric(group, "false_entry_risk_score", 100.0) <= false_cap
    ) & (
        _numeric(group, "reward_risk_score") >= rr_min
    ) & (
        _numeric(group, "timing_quality_score") >= timing_min
    ) & (
        _numeric(group, "virtual_size_multiplier") > 0.0
    ) & (
        group["opportunity_decision"].astype(str).eq(APPROVED)
    )
    selected = group.loc[mask]
    pnl = _numeric(selected, "virtual_realized_pnl_points") if len(selected) else pd.Series(dtype=float)
    gross_win = float(pnl[pnl > 0].sum()) if len(pnl) else 0.0
    gross_loss = float(abs(pnl[pnl < 0].sum())) if len(pnl) else 0.0
    trade_count = int(len(selected))
    win_count = int((pnl > 0).sum()) if len(pnl) else 0
    loss_count = int((pnl < 0).sum()) if len(pnl) else 0
    win_rate = float(win_count / max(1, win_count + loss_count) * 100.0)
    pf = gross_win / gross_loss if gross_loss > 0 else (999.0 if gross_win > 0 else 0.0)
    false_rate = float((_numeric(selected, "false_entry_risk_score", 100.0) >= 55.0).mean() * 100.0) if len(selected) else 100.0
    net = float(pnl.sum()) if len(pnl) else 0.0
    trade_score = min(1.0, trade_count / max(1, MIN_TRADE_COUNT_PER_CELL)) * 25.0
    pnl_score = max(-25.0, min(35.0, net * 2500.0))
    win_score = (win_rate - 50.0) * 0.20
    pf_score = min(20.0, pf * 4.0) if pf < 999.0 else 20.0
    false_penalty = max(0.0, false_rate - 35.0) * 0.18
    threshold_penalty = max(0.0, score_t - 82.0) * 0.10
    quality = round(float(trade_score + pnl_score + win_score + pf_score - false_penalty - threshold_penalty), 6)
    return {
        "score_t": score_t,
        "false_cap": false_cap,
        "rr_min": rr_min,
        "timing_min": timing_min,
        "selected_trade_count": trade_count,
        "net_pnl": round(net, 10),
        "profit_factor": round(float(pf), 6),
        "win_rate": round(win_rate, 6),
        "false_entry_rate": round(false_rate, 6),
        "quality": quality,
    }


def build_dynamic_threshold_matrix(base: pd.DataFrame) -> pd.DataFrame:
    rows: List[DynamicThreshold] = []
    for keys, group in base.groupby(CELL_KEYS, dropna=False):
        state, strategy, symbol, timeframe = [str(x) for x in keys]
        record_count = int(len(group))
        avg_score = round(float(_numeric(group, "opportunity_score").mean()), 6) if record_count else 0.0
        recent_adj = _recent_performance_adjustment(group)

        if state in BLOCKED_STATES:
            rows.append(DynamicThreshold(state, strategy, symbol, timeframe, record_count, 0, 999.0, 0.0, 999.0, 999.0, "BLOCKED_MARKET_STATE", 0.0, 0.0, 0.0, 0.0, 100.0, avg_score, 0.0, 999.0))
            continue
        if record_count < MIN_CELL_RECORD_COUNT:
            threshold = max(80.0, min(92.0, avg_score + 12.0 + recent_adj))
            rows.append(DynamicThreshold(state, strategy, symbol, timeframe, record_count, 0, threshold, 45.0, 50.0, 45.0, "INSUFFICIENT_DATA_SAFE_THRESHOLD", 0.0, 0.0, 0.0, 0.0, 100.0, avg_score, recent_adj, threshold))
            continue

        best = None
        for cand in _candidate_thresholds_for_cell(group):
            metrics = _evaluate_cell_candidate(group, *cand)
            if metrics["selected_trade_count"] < MIN_TRADE_COUNT_PER_CELL:
                continue
            if best is None or (metrics["quality"], metrics["net_pnl"], metrics["selected_trade_count"]) > (best["quality"], best["net_pnl"], best["selected_trade_count"]):
                best = metrics

        if best is None:
            # Fallback is still dynamic and data-derived: it uses cell quantiles, not a fixed global threshold.
            score_t = float(np.nanpercentile(_numeric(group, "opportunity_score"), 70)) if record_count else 85.0
            false_cap = float(np.nanpercentile(_numeric(group, "false_entry_risk_score", 100.0), 60)) if record_count else 45.0
            rr_min = float(np.nanpercentile(_numeric(group, "reward_risk_score"), 50)) if record_count else 45.0
            timing_min = float(np.nanpercentile(_numeric(group, "timing_quality_score"), 50)) if record_count else 40.0
            best = _evaluate_cell_candidate(group, score_t, false_cap, rr_min, timing_min)
            mode = "DYNAMIC_QUANTILE_SAFE_FALLBACK"
        else:
            mode = "DYNAMIC_CELL_PERFORMANCE_SELECTED"

        final_threshold = max(
            GUARDRAILS["minimum_opportunity_threshold"],
            min(GUARDRAILS["maximum_opportunity_threshold"], float(best["score_t"]) + recent_adj),
        )
        rows.append(DynamicThreshold(
            state, strategy, symbol, timeframe, record_count, int(best["selected_trade_count"]), float(best["score_t"]), float(best["false_cap"]), float(best["rr_min"]), float(best["timing_min"]), mode, float(best["quality"]), float(best["net_pnl"]), float(best["profit_factor"]), float(best["win_rate"]), float(best["false_entry_rate"]), avg_score, recent_adj, round(final_threshold, 6)
        ))
    return pd.DataFrame([asdict(r) for r in rows])


def apply_dynamic_thresholds(base: pd.DataFrame, matrix: pd.DataFrame) -> pd.DataFrame:
    out = base.copy()
    mcols = CELL_KEYS + [
        "selected_false_entry_cap",
        "selected_reward_risk_minimum",
        "selected_timing_quality_minimum",
        "threshold_selection_mode",
        "final_dynamic_threshold",
    ]
    matrix_for_join = matrix.rename(columns={
        "selected_false_entry_cap": "selected_false_entry_cap",
        "selected_reward_risk_minimum": "selected_reward_risk_minimum",
        "selected_timing_quality_minimum": "selected_timing_quality_minimum",
    })
    out = out.merge(matrix_for_join[mcols], on=CELL_KEYS, how="left")
    out["final_dynamic_threshold"] = pd.to_numeric(out["final_dynamic_threshold"], errors="coerce").fillna(92.0)
    out["selected_false_entry_cap"] = pd.to_numeric(out["selected_false_entry_cap"], errors="coerce").fillna(45.0)
    out["selected_reward_risk_minimum"] = pd.to_numeric(out["selected_reward_risk_minimum"], errors="coerce").fillna(50.0)
    out["selected_timing_quality_minimum"] = pd.to_numeric(out["selected_timing_quality_minimum"], errors="coerce").fillna(45.0)
    out["threshold_selection_mode"] = out["threshold_selection_mode"].fillna("NO_CELL_THRESHOLD_SAFE_REJECT")

    base_candidate = out["opportunity_decision"].astype(str).eq(APPROVED)
    is_selector_rejected = out["opportunity_decision"].astype(str).eq(SELECTOR_REJECTED)
    is_kill = out["opportunity_decision"].astype(str).eq(KILL_SWITCH_REJECTED) | out["engine_market_state"].astype(str).isin(BLOCKED_STATES)
    score_ok = _numeric(out, "opportunity_score") >= _numeric(out, "final_dynamic_threshold", 92.0)
    false_ok = _numeric(out, "false_entry_risk_score", 100.0) <= _numeric(out, "selected_false_entry_cap", 45.0)
    rr_ok = _numeric(out, "reward_risk_score") >= _numeric(out, "selected_reward_risk_minimum", 50.0)
    timing_ok = _numeric(out, "timing_quality_score") >= _numeric(out, "selected_timing_quality_minimum", 45.0)
    size_ok = _numeric(out, "virtual_size_multiplier") > 0.0
    approved = base_candidate & score_ok & false_ok & rr_ok & timing_ok & size_ok & ~is_kill

    reasons = []
    for idx, row in out.iterrows():
        if is_selector_rejected.loc[idx]:
            reasons.append("selector rejected before dynamic threshold stage")
        elif is_kill.loc[idx]:
            reasons.append("dynamic threshold blocks kill-switch/choppy market state")
        elif not base_candidate.loc[idx]:
            reasons.append("base opportunity scoring rejected candidate")
        elif not size_ok.loc[idx]:
            reasons.append("virtual size multiplier is zero")
        elif not score_ok.loc[idx]:
            reasons.append(f"opportunity_score below dynamic threshold {row.get('final_dynamic_threshold')}")
        elif not false_ok.loc[idx]:
            reasons.append(f"false_entry_risk_score above dynamic cap {row.get('selected_false_entry_cap')}")
        elif not rr_ok.loc[idx]:
            reasons.append(f"reward_risk_score below dynamic minimum {row.get('selected_reward_risk_minimum')}")
        elif not timing_ok.loc[idx]:
            reasons.append(f"timing_quality_score below dynamic minimum {row.get('selected_timing_quality_minimum')}")
        else:
            reasons.append("dynamic regime-aware threshold approved virtual candidate")
    out["pre_dynamic_opportunity_decision"] = out["opportunity_decision"].astype(str)
    out["opportunity_decision"] = np.where(approved, APPROVED, REJECTED)
    out.loc[is_selector_rejected, "opportunity_decision"] = SELECTOR_REJECTED
    out.loc[is_kill, "opportunity_decision"] = KILL_SWITCH_REJECTED
    out["dynamic_threshold_reason"] = reasons
    return out


def _virtual_metrics(virtual: pd.DataFrame) -> Dict[str, float]:
    if virtual.empty:
        return {
            "virtual_enter_count": 0,
            "virtual_exit_count": 0,
            "virtual_skip_count": 0,
            "virtual_net_pnl_points": 0.0,
            "virtual_profit_factor_points": 0.0,
        }
    vd = virtual.get("virtual_decision", pd.Series([""] * len(virtual))).astype(str)
    pnl = _numeric(virtual, "virtual_realized_pnl_points")
    gross_win = float(pnl[pnl > 0].sum())
    gross_loss = float(abs(pnl[pnl < 0].sum()))
    pf = gross_win / gross_loss if gross_loss > 0 else (999.0 if gross_win > 0 else 0.0)
    return {
        "virtual_enter_count": int(vd.eq("OPPORTUNITY_VIRTUAL_ENTER").sum()),
        "virtual_exit_count": int(vd.eq("OPPORTUNITY_VIRTUAL_EXIT").sum()),
        "virtual_skip_count": int(vd.eq("OPPORTUNITY_VIRTUAL_SKIP").sum()),
        "virtual_net_pnl_points": round(float(pnl.sum()), 10),
        "virtual_profit_factor_points": round(float(pf), 6),
    }


def build_attribution(decisions: pd.DataFrame, virtual: pd.DataFrame) -> pd.DataFrame:
    join_cols = [c for c in ["symbol", "timeframe", "timestamp"] if c in decisions.columns and c in virtual.columns]
    merged = decisions.copy()
    if len(join_cols) == 3:
        merged = merged.merge(virtual[join_cols + ["virtual_decision", "virtual_realized_pnl_points"]], on=join_cols, how="left", suffixes=("", "_dyn_virtual"))
    merged["virtual_realized_pnl_points"] = pd.to_numeric(merged.get("virtual_realized_pnl_points", 0.0), errors="coerce").fillna(0.0)
    rows = []
    for keys, group in merged.groupby(CELL_KEYS, dropna=False):
        pnl = _numeric(group, "virtual_realized_pnl_points")
        approved = int(group["opportunity_decision"].astype(str).eq(APPROVED).sum())
        rows.append({
            "engine_market_state": keys[0],
            "selected_strategy": keys[1],
            "symbol": keys[2],
            "timeframe": keys[3],
            "record_count": int(len(group)),
            "approved_count": approved,
            "net_pnl_points": round(float(pnl.sum()), 10),
            "average_dynamic_threshold": round(float(_numeric(group, "final_dynamic_threshold", 0.0).mean()), 6),
            "average_opportunity_score": round(float(_numeric(group, "opportunity_score", 0.0).mean()), 6),
            "dominant_selection_mode": str(group.get("threshold_selection_mode", pd.Series([""] * len(group))).mode().iloc[0]) if len(group) else "",
        })
    return pd.DataFrame(rows).sort_values(CELL_KEYS).reset_index(drop=True)


def run_dynamic_opportunity_threshold_engine(opportunity_input_dir: Path, output_dir: Path, overwrite: bool, progress: bool) -> Dict[str, object]:
    _ensure_output_dir(output_dir, overwrite)
    inputs = _load_inputs(opportunity_input_dir)
    source_report = inputs["report"]
    base = _prepare_base(inputs["scores"], inputs["decisions"], inputs["virtual"])
    score_bands = build_score_band_performance(base)
    matrix = build_dynamic_threshold_matrix(base)
    decisions = apply_dynamic_thresholds(base, matrix)
    virtual = run_intraday_opportunity_virtual_trader(decisions)
    attribution = build_attribution(decisions, virtual)
    metrics = _virtual_metrics(virtual)

    source_net = float(source_report.get("virtual_net_pnl_points", 0.0))
    improvement = round(float(metrics["virtual_net_pnl_points"] - source_net), 10)
    approved_count = int(decisions["opportunity_decision"].astype(str).eq(APPROVED).sum())
    approved_share = round(float(approved_count / len(decisions)), 6) if len(decisions) else 0.0
    cells_with_trades = int((matrix["selected_trade_count"] >= MIN_TRADE_COUNT_PER_CELL).sum()) if not matrix.empty else 0
    positive_cell_count = int((matrix["cell_net_pnl_points"] > 0).sum()) if not matrix.empty else 0
    positive_share = round(float(positive_cell_count / max(1, len(matrix))), 6) if not matrix.empty else 0.0
    blocked_cell_count = int(matrix["threshold_selection_mode"].astype(str).eq("BLOCKED_MARKET_STATE").sum()) if not matrix.empty else 0
    dynamic_cell_count = int(matrix["threshold_selection_mode"].astype(str).eq("DYNAMIC_CELL_PERFORMANCE_SELECTED").sum()) if not matrix.empty else 0

    blockers = []
    if int(metrics["virtual_enter_count"]) < MIN_TRADE_COUNT_GLOBAL:
        blockers.append("DYNAMIC_VIRTUAL_ENTER_COUNT_TOO_LOW")
    if float(metrics["virtual_net_pnl_points"]) <= 0.0:
        blockers.append("DYNAMIC_VIRTUAL_NET_PNL_NOT_POSITIVE")
    if improvement <= MIN_IMPROVEMENT_POINTS_FOR_READY:
        blockers.append("DYNAMIC_THRESHOLD_DID_NOT_IMPROVE_SOURCE_OPPORTUNITY")
    if approved_share > MAX_APPROVED_SHARE_FOR_READY:
        blockers.append("DYNAMIC_APPROVED_SHARE_TOO_HIGH")
    if cells_with_trades < MIN_CELLS_WITH_TRADES_FOR_READY:
        blockers.append("INSUFFICIENT_DYNAMIC_CELLS_WITH_TRADES")
    if positive_share < MIN_POSITIVE_CELL_SHARE_FOR_READY:
        blockers.append("POSITIVE_DYNAMIC_CELL_SHARE_TOO_LOW")

    decision = DECISION_READY if not blockers else DECISION_HELD
    report = {
        "dynamic_threshold_status": STATUS_COMPLETED,
        "dynamic_threshold_decision": decision,
        "version": VERSION,
        "implementation_scope": IMPLEMENTATION_SCOPE,
        "source_opportunity_decision": source_report.get("opportunity_decision"),
        "real_data_only": True,
        "virtual_trader_enabled": True,
        "real_money_execution_enabled": False,
        "real_order_request_created": False,
        "live_trading_enabled": False,
        "manual_thresholds_used_for_trading": False,
        "manual_values_used_as_guardrails_only": True,
        "dynamic_threshold_computation_enabled": True,
        "regime_aware_thresholds_enabled": True,
        "cell_keys": CELL_KEYS,
        "guardrails": GUARDRAILS,
        "source_virtual_net_pnl_points": source_net,
        "dynamic_threshold_record_count": int(len(decisions)),
        "dynamic_threshold_cell_count": int(len(matrix)),
        "dynamic_performance_selected_cell_count": dynamic_cell_count,
        "blocked_cell_count": blocked_cell_count,
        "score_band_row_count": int(len(score_bands)),
        "dynamic_approved_opportunity_count": approved_count,
        "dynamic_approved_opportunity_share": approved_share,
        "cells_with_min_trades": cells_with_trades,
        "positive_cell_count": positive_cell_count,
        "positive_cell_share": positive_share,
        **metrics,
        "virtual_pnl_improvement_vs_opportunity_points": improvement,
        "blocker_summary": blockers,
        "output_files": {k: str(output_dir / v) for k, v in OUTPUT_FILENAMES.items()},
    }

    matrix.to_csv(output_dir / OUTPUT_FILENAMES["threshold_matrix"], index=False)
    score_bands.to_csv(output_dir / OUTPUT_FILENAMES["score_band_performance"], index=False)
    attribution.to_csv(output_dir / OUTPUT_FILENAMES["attribution"], index=False)
    decisions.to_csv(output_dir / OUTPUT_FILENAMES["decisions"], index=False)
    virtual.to_csv(output_dir / OUTPUT_FILENAMES["virtual"], index=False)
    (output_dir / OUTPUT_FILENAMES["report"]).write_text(json.dumps(report, indent=2), encoding="utf-8")

    if progress:
        for key in [
            "dynamic_threshold_status",
            "dynamic_threshold_decision",
            "source_opportunity_decision",
            "dynamic_threshold_cell_count",
            "dynamic_performance_selected_cell_count",
            "dynamic_approved_opportunity_count",
            "virtual_enter_count",
            "virtual_exit_count",
            "virtual_skip_count",
            "virtual_net_pnl_points",
            "virtual_pnl_improvement_vs_opportunity_points",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run regime-aware dynamic opportunity threshold engine.")
    parser.add_argument("--opportunity-input-dir", default="memory/intraday_opportunity_scoring")
    parser.add_argument("--output-dir", default="memory/dynamic_opportunity_thresholds")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_dynamic_opportunity_threshold_engine(Path(args.opportunity_input_dir), Path(args.output_dir), args.overwrite, args.progress)


if __name__ == "__main__":
    main()
