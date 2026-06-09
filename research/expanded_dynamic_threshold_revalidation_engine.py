from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

import numpy as np
import pandas as pd

from research.expanded_dynamic_threshold_revalidation_constants import (
    APPROVED,
    BLOCKED_STATES,
    CELL_KEYS,
    DECISION_HELD,
    DECISION_READY,
    DISABLED_REJECTED,
    EDGE_READY_DECISIONS,
    GUARDRAILS,
    IMPLEMENTATION_SCOPE,
    KILL_SWITCH_REJECTED,
    MAX_ALLOWED_EDGE_UNDERPERFORMANCE_POINTS,
    MIN_CELL_EXITS_FOR_DYNAMIC_SELECTION,
    MIN_ENABLED_CELL_COUNT_FOR_READY,
    MIN_GLOBAL_ENTER_COUNT_FOR_READY,
    MIN_IMPROVEMENT_VS_OPPORTUNITY_FOR_READY,
    OPPORTUNITY_READY_DECISION,
    OUTPUT_FILENAMES,
    REJECTED,
    SELECTOR_REJECTED,
    SOURCE_READY_DECISION,
    STATUS_COMPLETED,
    VERSION,
    dynamic_threshold_computation_enabled,
    expanded_replay_required,
    manual_thresholds_used_for_trading,
    manual_values_used_as_guardrails_only,
    regime_aware_thresholds_enabled,
    virtual_trader_only,
)
from research.intraday_opportunity_virtual_trader import run_intraday_opportunity_virtual_trader

REQUIRED_EXPANDED_FILES = {
    "expanded_report": "expanded_replay_coverage_validation_report.json",
}
REQUIRED_OPPORTUNITY_FILES = {
    "opportunity_report": "intraday_opportunity_scoring_report.json",
    "scores": "intraday_opportunity_scores.csv",
    "decisions": "intraday_opportunity_decisions.csv",
    "virtual": "intraday_opportunity_virtual_trader_decisions.csv",
}
REQUIRED_EDGE_FILES = {
    "edge_report": "strategy_state_edge_validation_report.json",
    "disable_matrix": "strategy_state_disable_matrix.csv",
    "edge_attribution": "strategy_state_edge_attribution.csv",
}


def _ensure_output_dir(output_dir: Path, overwrite: bool) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    if overwrite:
        for name in OUTPUT_FILENAMES.values():
            path = output_dir / name
            if path.exists():
                path.unlink()


def _load_json(path: Path) -> Dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_inputs(expanded_input_dir: Path) -> Dict[str, object]:
    expanded_paths = {k: expanded_input_dir / v for k, v in REQUIRED_EXPANDED_FILES.items()}
    opportunity_dir = expanded_input_dir / "intraday_opportunity_scoring"
    edge_dir = expanded_input_dir / "strategy_state_edge_attribution"
    opportunity_paths = {k: opportunity_dir / v for k, v in REQUIRED_OPPORTUNITY_FILES.items()}
    edge_paths = {k: edge_dir / v for k, v in REQUIRED_EDGE_FILES.items()}
    missing = [str(p) for p in list(expanded_paths.values()) + list(opportunity_paths.values()) + list(edge_paths.values()) if not p.exists()]
    if missing:
        raise FileNotFoundError("Missing required expanded dynamic threshold inputs: " + "; ".join(missing))

    expanded_report = _load_json(expanded_paths["expanded_report"])
    opportunity_report = _load_json(opportunity_paths["opportunity_report"])
    edge_report = _load_json(edge_paths["edge_report"])

    if expanded_report.get("expanded_replay_coverage_decision") != SOURCE_READY_DECISION:
        raise RuntimeError("Expanded replay coverage is not ready for dynamic threshold revalidation: " + str(expanded_report.get("expanded_replay_coverage_decision")))
    if expanded_report.get("real_data_only") is not True:
        raise RuntimeError("Expanded replay coverage report must have real_data_only=true.")
    if expanded_report.get("real_money_execution_enabled") is not False:
        raise RuntimeError("Expanded replay coverage report must have real_money_execution_enabled=false.")
    if opportunity_report.get("opportunity_decision") != OPPORTUNITY_READY_DECISION:
        raise RuntimeError("Expanded opportunity report is not ready: " + str(opportunity_report.get("opportunity_decision")))
    if edge_report.get("strategy_state_edge_decision") not in EDGE_READY_DECISIONS:
        raise RuntimeError("Expanded edge attribution report is not in an accepted state: " + str(edge_report.get("strategy_state_edge_decision")))

    return {
        "expanded_report": expanded_report,
        "opportunity_report": opportunity_report,
        "edge_report": edge_report,
        "scores": pd.read_csv(opportunity_paths["scores"]),
        "decisions": pd.read_csv(opportunity_paths["decisions"]),
        "virtual": pd.read_csv(opportunity_paths["virtual"]),
        "disable_matrix": pd.read_csv(edge_paths["disable_matrix"]),
        "edge_attribution": pd.read_csv(edge_paths["edge_attribution"]),
    }


def _numeric(df: pd.DataFrame, col: str, default: float = 0.0) -> pd.Series:
    if col not in df.columns:
        return pd.Series([default] * len(df), index=df.index, dtype=float)
    return pd.to_numeric(df[col], errors="coerce").fillna(default)


def _prepare_base(scores: pd.DataFrame, decisions: pd.DataFrame, virtual: pd.DataFrame) -> pd.DataFrame:
    base = decisions.copy()
    join_cols = [c for c in ["symbol", "timeframe", "timestamp"] if c in base.columns and c in scores.columns]
    if len(join_cols) == 3:
        score_cols = [c for c in [
            "symbol", "timeframe", "timestamp", "close", "setup_quality_score", "entry_quality_score",
            "volatility_quality_score", "liquidity_quality_score", "false_entry_risk_score", "reward_risk_score",
            "timing_quality_score", "opportunity_score", "virtual_size_multiplier", "engine_market_state",
            "selected_strategy", "strategy_direction",
        ] if c in scores.columns]
        base = base.merge(scores[score_cols], on=join_cols, how="left", suffixes=("", "_score"))

    if len(join_cols) == 3 and all(c in virtual.columns for c in join_cols):
        virtual_cols = [c for c in [
            "symbol", "timeframe", "timestamp", "virtual_decision", "virtual_realized_pnl_points",
            "virtual_size_multiplier", "virtual_position_open",
        ] if c in virtual.columns]
        base = base.merge(virtual[virtual_cols], on=join_cols, how="left", suffixes=("", "_source_virtual"))

    for col, default in {
        "engine_market_state": "UNKNOWN",
        "selected_strategy": "NONE",
        "strategy_direction": "NONE",
        "opportunity_decision": "",
        "selector_decision": "",
    }.items():
        if col not in base.columns:
            base[col] = default
        base[col] = base[col].astype(str)

    for col, default in [
        ("close", 0.0),
        ("opportunity_score", 0.0),
        ("setup_quality_score", 0.0),
        ("entry_quality_score", 0.0),
        ("false_entry_risk_score", 100.0),
        ("reward_risk_score", 0.0),
        ("timing_quality_score", 0.0),
        ("virtual_size_multiplier", 0.0),
        ("virtual_realized_pnl_points", 0.0),
    ]:
        if col not in base.columns:
            base[col] = default
        base[col] = pd.to_numeric(base[col], errors="coerce").fillna(default)

    for key in CELL_KEYS:
        if key not in base.columns:
            base[key] = "UNKNOWN"
        base[key] = base[key].astype(str)

    return base.replace([np.inf, -np.inf], np.nan).fillna(0.0)


def _enabled_cell_set(disable_matrix: pd.DataFrame) -> set[Tuple[str, str, str, str]]:
    if disable_matrix.empty:
        return set()
    working = disable_matrix.copy()
    for key in CELL_KEYS:
        if key not in working.columns:
            working[key] = "UNKNOWN"
    if "cell_enabled" in working.columns:
        enabled = working[working["cell_enabled"].astype(str).str.lower().eq("true")]
    else:
        enabled = working[working.get("cell_action", "").astype(str).isin(["KEEP_EDGE_CELL", "KEEP_RECALIBRATE_CELL"])]
    return {tuple(str(row[k]) for k in CELL_KEYS) for _, row in enabled.iterrows()}


def _is_enabled_cell(row: pd.Series, enabled_cells: set[Tuple[str, str, str, str]]) -> bool:
    return tuple(str(row.get(k, "UNKNOWN")) for k in CELL_KEYS) in enabled_cells


def _profit_factor(pnl: pd.Series) -> float:
    gross_win = float(pnl[pnl > 0].sum()) if len(pnl) else 0.0
    gross_loss = float(abs(pnl[pnl < 0].sum())) if len(pnl) else 0.0
    if gross_loss > 0:
        return round(gross_win / gross_loss, 6)
    return 999.0 if gross_win > 0 else 0.0


def _score_band(value: float) -> str:
    v = float(value)
    if v < 50:
        return "0-50"
    if v >= 90:
        return "90+"
    low = int(v // 5 * 5)
    return f"{low}-{low + 5}"


def build_score_band_performance(base: pd.DataFrame, enabled_cells: set[Tuple[str, str, str, str]]) -> pd.DataFrame:
    working = base.copy()
    working["enabled_cell"] = working.apply(lambda r: _is_enabled_cell(r, enabled_cells), axis=1)
    working["score_band"] = _numeric(working, "opportunity_score").map(_score_band)
    rows: List[Dict[str, object]] = []
    for keys, group in working.groupby(CELL_KEYS + ["score_band"], dropna=False):
        pnl = _numeric(group, "virtual_realized_pnl_points")
        vd = group.get("virtual_decision", pd.Series([""] * len(group))).astype(str)
        trade_pnl = pnl[vd.eq("OPPORTUNITY_VIRTUAL_EXIT")]
        rows.append({
            "engine_market_state": keys[0],
            "selected_strategy": keys[1],
            "symbol": keys[2],
            "timeframe": keys[3],
            "score_band": keys[4],
            "enabled_cell": bool(group["enabled_cell"].any()),
            "record_count": int(len(group)),
            "approved_count": int(group.get("opportunity_decision", pd.Series([""] * len(group))).astype(str).eq(APPROVED).sum()),
            "trade_count": int(vd.eq("OPPORTUNITY_VIRTUAL_EXIT").sum()),
            "net_pnl_points": round(float(trade_pnl.sum()), 10),
            "profit_factor_points": _profit_factor(trade_pnl),
            "win_rate_percent": round(float((trade_pnl > 0).sum() / max(1, len(trade_pnl)) * 100.0), 6),
            "average_opportunity_score": round(float(_numeric(group, "opportunity_score").mean()), 6),
            "average_false_entry_risk_score": round(float(_numeric(group, "false_entry_risk_score", 100.0).mean()), 6),
            "average_reward_risk_score": round(float(_numeric(group, "reward_risk_score").mean()), 6),
            "average_timing_quality_score": round(float(_numeric(group, "timing_quality_score").mean()), 6),
        })
    return pd.DataFrame(rows)


def _threshold_quality(group: pd.DataFrame, mask: pd.Series) -> Tuple[float, int, float, float, float]:
    selected = group[mask]
    pnl = _numeric(selected, "virtual_realized_pnl_points")
    vd = selected.get("virtual_decision", pd.Series([""] * len(selected))).astype(str)
    trade_pnl = pnl[vd.eq("OPPORTUNITY_VIRTUAL_EXIT")]
    exits = int(vd.eq("OPPORTUNITY_VIRTUAL_EXIT").sum())
    net = float(trade_pnl.sum())
    pf = _profit_factor(trade_pnl)
    win = float((trade_pnl > 0).sum() / max(1, len(trade_pnl)) * 100.0)
    # Quality rewards net PnL, enough trades, PF, and not over-filtering.
    quality = net * 100000.0 + min(exits, 250) * 0.10 + min(pf, 5.0) * 2.0 + win * 0.03
    if exits < MIN_CELL_EXITS_FOR_DYNAMIC_SELECTION:
        quality -= 1000.0
    return float(quality), exits, net, pf, win


def select_thresholds(base: pd.DataFrame, enabled_cells: set[Tuple[str, str, str, str]]) -> pd.DataFrame:
    rows: List[Dict[str, object]] = []
    for keys, group in base.groupby(CELL_KEYS, dropna=False):
        cell_key = tuple(str(k) for k in keys)
        is_enabled = cell_key in enabled_cells
        group = group.copy()
        approved_base = group.get("opportunity_decision", pd.Series([""] * len(group))).astype(str).eq(APPROVED)
        if not is_enabled:
            rows.append({
                "engine_market_state": keys[0], "selected_strategy": keys[1], "symbol": keys[2], "timeframe": keys[3],
                "cell_enabled_from_disable_matrix": False,
                "dynamic_threshold_action": "CELL_DISABLED_FROM_EXPANDED_DISABLE_MATRIX",
                "selected_opportunity_threshold": 999.0,
                "selected_false_entry_cap": 0.0,
                "selected_reward_risk_minimum": 999.0,
                "selected_timing_quality_minimum": 999.0,
                "selected_trade_count": 0,
                "selected_net_pnl_points": 0.0,
                "selected_profit_factor_points": 0.0,
                "selected_win_rate_percent": 0.0,
                "threshold_quality_score": -999999.0,
            })
            continue

        score = _numeric(group, "opportunity_score")
        false_risk = _numeric(group, "false_entry_risk_score", 100.0)
        rr = _numeric(group, "reward_risk_score")
        timing = _numeric(group, "timing_quality_score")
        candidate_scores = sorted(set([float(max(GUARDRAILS["minimum_opportunity_threshold"], min(GUARDRAILS["maximum_opportunity_threshold"], q))) for q in score[approved_base].quantile([0.0, 0.10, 0.25, 0.50, 0.75]).fillna(0.0).tolist()]))
        candidate_scores += [GUARDRAILS["minimum_opportunity_threshold"]]
        candidate_false_caps = sorted(set([float(min(GUARDRAILS["maximum_false_entry_cap"], max(GUARDRAILS["minimum_false_entry_cap"], q))) for q in false_risk[approved_base].quantile([0.75, 0.90, 1.0]).fillna(GUARDRAILS["maximum_false_entry_cap"]).tolist()]))
        candidate_false_caps += [GUARDRAILS["maximum_false_entry_cap"]]
        candidate_rr = sorted(set([float(max(GUARDRAILS["minimum_reward_risk_floor"], min(GUARDRAILS["maximum_reward_risk_floor"], q))) for q in rr[approved_base].quantile([0.0, 0.10, 0.25]).fillna(0.0).tolist()]))
        candidate_rr += [GUARDRAILS["minimum_reward_risk_floor"]]
        candidate_timing = sorted(set([float(max(GUARDRAILS["minimum_timing_quality_floor"], min(GUARDRAILS["maximum_timing_quality_floor"], q))) for q in timing[approved_base].quantile([0.0, 0.10, 0.25]).fillna(0.0).tolist()]))
        candidate_timing += [GUARDRAILS["minimum_timing_quality_floor"]]

        best = None
        for s in sorted(set(candidate_scores)):
            for fcap in sorted(set(candidate_false_caps)):
                for rmin in sorted(set(candidate_rr)):
                    for tmin in sorted(set(candidate_timing)):
                        mask = approved_base & (score >= s) & (false_risk <= fcap) & (rr >= rmin) & (timing >= tmin)
                        quality, exits, net, pf, win = _threshold_quality(group, mask)
                        row = (quality, exits, net, pf, win, s, fcap, rmin, tmin)
                        if best is None or row > best:
                            best = row
        if best is None:
            best = (-999999.0, 0, 0.0, 0.0, 0.0, 999.0, 0.0, 999.0, 999.0)
        quality, exits, net, pf, win, s, fcap, rmin, tmin = best
        rows.append({
            "engine_market_state": keys[0], "selected_strategy": keys[1], "symbol": keys[2], "timeframe": keys[3],
            "cell_enabled_from_disable_matrix": True,
            "dynamic_threshold_action": "DYNAMIC_THRESHOLD_SELECTED_FOR_ENABLED_CELL" if exits >= MIN_CELL_EXITS_FOR_DYNAMIC_SELECTION else "DYNAMIC_THRESHOLD_SELECTED_LOW_TRADE_CELL",
            "selected_opportunity_threshold": round(float(s), 6),
            "selected_false_entry_cap": round(float(fcap), 6),
            "selected_reward_risk_minimum": round(float(rmin), 6),
            "selected_timing_quality_minimum": round(float(tmin), 6),
            "selected_trade_count": int(exits),
            "selected_net_pnl_points": round(float(net), 10),
            "selected_profit_factor_points": round(float(pf), 6),
            "selected_win_rate_percent": round(float(win), 6),
            "threshold_quality_score": round(float(quality), 6),
        })
    return pd.DataFrame(rows).sort_values(CELL_KEYS).reset_index(drop=True)


def apply_dynamic_thresholds(base: pd.DataFrame, matrix: pd.DataFrame) -> pd.DataFrame:
    m = matrix.set_index(CELL_KEYS).to_dict(orient="index") if not matrix.empty else {}
    rows = []
    for _, row in base.iterrows():
        out = row.to_dict()
        key = tuple(str(row.get(k, "UNKNOWN")) for k in CELL_KEYS)
        cfg = m.get(key)
        original_decision = str(row.get("opportunity_decision", ""))
        state = str(row.get("engine_market_state", ""))
        if state in BLOCKED_STATES:
            new_decision = KILL_SWITCH_REJECTED
            reason = "market state kill-switch"
        elif original_decision != APPROVED:
            new_decision = SELECTOR_REJECTED
            reason = "source opportunity not approved"
        elif not cfg or str(cfg.get("cell_enabled_from_disable_matrix", False)).lower() != "true":
            new_decision = DISABLED_REJECTED
            reason = "cell disabled by expanded edge attribution matrix"
        else:
            s = float(cfg.get("selected_opportunity_threshold", 999.0))
            fcap = float(cfg.get("selected_false_entry_cap", 0.0))
            rmin = float(cfg.get("selected_reward_risk_minimum", 999.0))
            tmin = float(cfg.get("selected_timing_quality_minimum", 999.0))
            passes = (
                float(row.get("opportunity_score", 0.0)) >= s
                and float(row.get("false_entry_risk_score", 100.0)) <= fcap
                and float(row.get("reward_risk_score", 0.0)) >= rmin
                and float(row.get("timing_quality_score", 0.0)) >= tmin
            )
            new_decision = APPROVED if passes else REJECTED
            reason = "dynamic cell threshold passed" if passes else "dynamic cell threshold rejected"
        out["source_opportunity_decision"] = original_decision
        out["opportunity_decision"] = new_decision
        out["dynamic_threshold_reason"] = reason
        rows.append(out)
    return pd.DataFrame(rows)


def summarize_cell_attribution(decisions: pd.DataFrame, virtual: pd.DataFrame) -> pd.DataFrame:
    join_cols = [c for c in ["symbol", "timeframe", "timestamp"] if c in decisions.columns and c in virtual.columns]
    base = decisions.copy()
    if len(join_cols) == 3:
        vcols = [c for c in ["symbol", "timeframe", "timestamp", "virtual_decision", "virtual_realized_pnl_points"] if c in virtual.columns]
        base = base.merge(virtual[vcols], on=join_cols, how="left", suffixes=("", "_dyn_virtual"))
    rows = []
    for keys, group in base.groupby(CELL_KEYS, dropna=False):
        vd = group.get("virtual_decision", pd.Series([""] * len(group))).astype(str)
        pnl = _numeric(group, "virtual_realized_pnl_points")
        trade_pnl = pnl[vd.eq("OPPORTUNITY_VIRTUAL_EXIT")]
        rows.append({
            "engine_market_state": keys[0], "selected_strategy": keys[1], "symbol": keys[2], "timeframe": keys[3],
            "record_count": int(len(group)),
            "dynamic_approved_count": int(group.get("opportunity_decision", pd.Series([""] * len(group))).astype(str).eq(APPROVED).sum()),
            "virtual_enter_count": int(vd.eq("OPPORTUNITY_VIRTUAL_ENTER").sum()),
            "virtual_exit_count": int(vd.eq("OPPORTUNITY_VIRTUAL_EXIT").sum()),
            "net_pnl_points": round(float(trade_pnl.sum()), 10),
            "profit_factor_points": _profit_factor(trade_pnl),
            "win_rate_percent": round(float((trade_pnl > 0).sum() / max(1, len(trade_pnl)) * 100.0), 6),
        })
    return pd.DataFrame(rows).sort_values(CELL_KEYS).reset_index(drop=True)


def _summary_from_virtual(virtual: pd.DataFrame) -> Dict[str, object]:
    vd = virtual.get("virtual_decision", pd.Series([""] * len(virtual))).astype(str)
    pnl = _numeric(virtual, "virtual_realized_pnl_points")
    return {
        "virtual_enter_count": int(vd.eq("OPPORTUNITY_VIRTUAL_ENTER").sum()),
        "virtual_exit_count": int(vd.eq("OPPORTUNITY_VIRTUAL_EXIT").sum()),
        "virtual_skip_count": int(vd.eq("OPPORTUNITY_VIRTUAL_SKIP").sum()),
        "virtual_net_pnl_points": round(float(pnl.sum()), 10),
    }


def _comparison_summary(expanded_report: Dict[str, object], opportunity_report: Dict[str, object], edge_report: Dict[str, object], dynamic_summary: Dict[str, object]) -> pd.DataFrame:
    return pd.DataFrame([
        {"stage": "SELECTOR", "net_pnl_points": float(expanded_report.get("selector_virtual_net_pnl_points", 0.0)), "enter_count": int(expanded_report.get("selector_virtual_enter_count", 0))},
        {"stage": "OPPORTUNITY", "net_pnl_points": float(opportunity_report.get("virtual_net_pnl_points", 0.0)), "enter_count": int(opportunity_report.get("virtual_enter_count", 0))},
        {"stage": "EDGE_DISABLE", "net_pnl_points": float(edge_report.get("virtual_net_pnl_points", 0.0)), "enter_count": int(edge_report.get("virtual_enter_count", 0))},
        {"stage": "EXPANDED_DYNAMIC_THRESHOLD", "net_pnl_points": float(dynamic_summary.get("virtual_net_pnl_points", 0.0)), "enter_count": int(dynamic_summary.get("virtual_enter_count", 0))},
    ])


def _decide(base: Dict[str, object]) -> Tuple[str, List[str]]:
    blockers: List[str] = []
    if int(base["dynamic_threshold_cell_count"]) <= 0:
        blockers.append("NO_DYNAMIC_THRESHOLD_CELLS")
    if int(base["dynamic_enabled_cell_count"]) < MIN_ENABLED_CELL_COUNT_FOR_READY:
        blockers.append("NO_ENABLED_DYNAMIC_THRESHOLD_CELLS")
    if int(base["virtual_enter_count"]) < MIN_GLOBAL_ENTER_COUNT_FOR_READY:
        blockers.append("DYNAMIC_VIRTUAL_ENTER_COUNT_TOO_LOW")
    if float(base["virtual_net_pnl_points"]) <= 0.0:
        blockers.append("DYNAMIC_VIRTUAL_NET_PNL_NOT_POSITIVE")
    if float(base["virtual_pnl_improvement_vs_opportunity_points"]) < MIN_IMPROVEMENT_VS_OPPORTUNITY_FOR_READY:
        blockers.append("DYNAMIC_THRESHOLD_DID_NOT_IMPROVE_EXPANDED_OPPORTUNITY")
    if float(base["virtual_pnl_improvement_vs_edge_disable_points"]) < -MAX_ALLOWED_EDGE_UNDERPERFORMANCE_POINTS:
        blockers.append("DYNAMIC_THRESHOLD_UNDERPERFORMED_EDGE_DISABLE_FLOOR")
    return (DECISION_READY if not blockers else DECISION_HELD), blockers


def run_expanded_dynamic_threshold_revalidation(
    expanded_input_dir: Path,
    output_dir: Path,
    overwrite: bool,
    progress: bool,
    max_holding_bars: int,
) -> Dict[str, object]:
    _ensure_output_dir(output_dir, overwrite)
    inputs = _load_inputs(expanded_input_dir)
    expanded_report = inputs["expanded_report"]
    opportunity_report = inputs["opportunity_report"]
    edge_report = inputs["edge_report"]
    base = _prepare_base(inputs["scores"], inputs["decisions"], inputs["virtual"])
    enabled_cells = _enabled_cell_set(inputs["disable_matrix"])

    band_perf = build_score_band_performance(base, enabled_cells)
    matrix = select_thresholds(base, enabled_cells)
    dynamic_decisions = apply_dynamic_thresholds(base, matrix)
    dynamic_virtual = run_intraday_opportunity_virtual_trader(dynamic_decisions, max_holding_bars=max_holding_bars)
    dynamic_summary = _summary_from_virtual(dynamic_virtual)
    cell_attr = summarize_cell_attribution(dynamic_decisions, dynamic_virtual)
    comparison = _comparison_summary(expanded_report, opportunity_report, edge_report, dynamic_summary)

    band_perf.to_csv(output_dir / OUTPUT_FILENAMES["score_band_performance"], index=False)
    matrix.to_csv(output_dir / OUTPUT_FILENAMES["dynamic_threshold_matrix"], index=False)
    cell_attr.to_csv(output_dir / OUTPUT_FILENAMES["cell_attribution"], index=False)
    dynamic_decisions.to_csv(output_dir / OUTPUT_FILENAMES["dynamic_decisions"], index=False)
    dynamic_virtual.to_csv(output_dir / OUTPUT_FILENAMES["dynamic_virtual"], index=False)
    comparison.to_csv(output_dir / OUTPUT_FILENAMES["comparison_summary"], index=False)

    opportunity_pnl = float(opportunity_report.get("virtual_net_pnl_points", 0.0))
    edge_pnl = float(edge_report.get("virtual_net_pnl_points", 0.0))
    report = {
        "expanded_dynamic_threshold_status": STATUS_COMPLETED,
        "expanded_dynamic_threshold_decision": "PENDING",
        "version": VERSION,
        "implementation_scope": IMPLEMENTATION_SCOPE,
        "real_data_only": True,
        "virtual_trader_enabled": True,
        "real_money_execution_enabled": False,
        "real_order_request_created": False,
        "live_trading_enabled": False,
        "expanded_replay_required": expanded_replay_required,
        "dynamic_threshold_computation_enabled": dynamic_threshold_computation_enabled,
        "regime_aware_thresholds_enabled": regime_aware_thresholds_enabled,
        "manual_thresholds_used_for_trading": manual_thresholds_used_for_trading,
        "manual_values_used_as_guardrails_only": manual_values_used_as_guardrails_only,
        "source_expanded_replay_decision": expanded_report.get("expanded_replay_coverage_decision"),
        "source_opportunity_decision": opportunity_report.get("opportunity_decision"),
        "source_edge_decision": edge_report.get("strategy_state_edge_decision"),
        "expanded_symbol_count": int(expanded_report.get("expanded_symbol_count", 0)),
        "expanded_timeframe_count": int(expanded_report.get("expanded_timeframe_count", 0)),
        "expanded_feature_record_count": int(expanded_report.get("expanded_feature_record_count", 0)),
        "dynamic_threshold_cell_count": int(len(matrix)),
        "dynamic_enabled_cell_count": int(matrix.get("cell_enabled_from_disable_matrix", pd.Series([], dtype=bool)).astype(str).str.lower().eq("true").sum()) if not matrix.empty else 0,
        "dynamic_selected_trade_count_total": int(matrix.get("selected_trade_count", pd.Series([], dtype=int)).sum()) if not matrix.empty else 0,
        "dynamic_approved_opportunity_count": int(dynamic_decisions.get("opportunity_decision", pd.Series([""] * len(dynamic_decisions))).astype(str).eq(APPROVED).sum()),
        **dynamic_summary,
        "source_opportunity_virtual_net_pnl_points": opportunity_pnl,
        "source_edge_disable_virtual_net_pnl_points": edge_pnl,
        "virtual_pnl_improvement_vs_opportunity_points": round(float(dynamic_summary["virtual_net_pnl_points"] - opportunity_pnl), 10),
        "virtual_pnl_improvement_vs_edge_disable_points": round(float(dynamic_summary["virtual_net_pnl_points"] - edge_pnl), 10),
        "output_files": {
            "dynamic_threshold_matrix": str(output_dir / OUTPUT_FILENAMES["dynamic_threshold_matrix"]),
            "score_band_performance": str(output_dir / OUTPUT_FILENAMES["score_band_performance"]),
            "cell_attribution": str(output_dir / OUTPUT_FILENAMES["cell_attribution"]),
            "dynamic_decisions": str(output_dir / OUTPUT_FILENAMES["dynamic_decisions"]),
            "dynamic_virtual": str(output_dir / OUTPUT_FILENAMES["dynamic_virtual"]),
            "comparison_summary": str(output_dir / OUTPUT_FILENAMES["comparison_summary"]),
            "report": str(output_dir / OUTPUT_FILENAMES["report"]),
        },
    }
    decision, blockers = _decide(report)
    report["expanded_dynamic_threshold_decision"] = decision
    report["blocker_summary"] = blockers
    (output_dir / OUTPUT_FILENAMES["report"]).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    if progress:
        for key in [
            "expanded_dynamic_threshold_status",
            "expanded_dynamic_threshold_decision",
            "source_expanded_replay_decision",
            "dynamic_threshold_cell_count",
            "dynamic_enabled_cell_count",
            "dynamic_selected_trade_count_total",
            "dynamic_approved_opportunity_count",
            "virtual_enter_count",
            "virtual_exit_count",
            "virtual_skip_count",
            "virtual_net_pnl_points",
            "virtual_pnl_improvement_vs_opportunity_points",
            "virtual_pnl_improvement_vs_edge_disable_points",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}", flush=True)
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--expanded-input-dir", default="memory/expanded_replay_coverage_validation")
    parser.add_argument("--output-dir", default="memory/expanded_dynamic_threshold_revalidation")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--max-holding-bars", type=int, default=8)
    args = parser.parse_args()
    run_expanded_dynamic_threshold_revalidation(
        expanded_input_dir=Path(args.expanded_input_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
        max_holding_bars=args.max_holding_bars,
    )


if __name__ == "__main__":
    main()
