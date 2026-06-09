"""CleanFull v0.45.6.9-r3 Entry Recalibration Review for Dynamic Zone Exit.

This module is review-only. It reads the Dynamic Zone Exit trade-level output from
v0.45.6.7-r4-r1 and the Professional Dynamic Threshold outputs, then evaluates
entry-level filters without changing runtime behavior and without real orders.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

import numpy as np
import pandas as pd

from .entry_recalibration_dynamic_zone_constants import (
    CELL_COLUMNS,
    DYNAMIC_REQUIRED_FILES,
    DYNAMIC_THRESHOLD_MARGIN_SWEEP,
    IMPLEMENTATION_SCOPE,
    MAX_ABS_TRADE_R_FOR_INTEGRITY,
    MAX_DISABLE_CELL_SHARE,
    MAX_DROPPED_TRADE_SHARE,
    MIN_RECALIBRATION_TRADE_COUNT,
    MIN_TRADE_COUNT_FOR_CELL_DECISION,
    OUTPUT_FILES,
    PNL_POINTS_COLUMN,
    PNL_R_COLUMN,
    PNL_RECONCILIATION_TOLERANCE_POINTS,
    PROBABILITY_BANDS,
    PROFESSIONAL_EXIT_REQUIRED_FILES,
    TRADE_KEY_COLUMNS,
    VERSION,
    XGB_THRESHOLD_SWEEP,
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


def _path_map(base: Path, required: Dict[str, str]) -> Dict[str, Path]:
    return {k: base / v for k, v in required.items()}


def _standardize_timestamp(series: pd.Series) -> pd.Series:
    if series.empty:
        return series.astype(str)
    # Preserve exact values for string timestamps while making numeric timestamps comparable.
    out = series.astype(str)
    out = out.str.replace(r"\.0$", "", regex=True)
    return out


def _normalize_trade_frame(professional_input_dir: Path, dynamic_input_dir: Path) -> Tuple[pd.DataFrame, Dict[str, object], List[str]]:
    blockers: List[str] = []
    prof_paths = _path_map(professional_input_dir, PROFESSIONAL_EXIT_REQUIRED_FILES)
    dyn_paths = _path_map(dynamic_input_dir, DYNAMIC_REQUIRED_FILES)
    trades = _read_csv(prof_paths["trades"])
    exit_report = _read_json(prof_paths["report"])
    dyn_decisions = _read_csv(dyn_paths["decisions"])
    dyn_thresholds = _read_csv(dyn_paths["thresholds"])
    dyn_report = _read_json(dyn_paths["report"])

    if trades.empty:
        blockers.append("NO_DYNAMIC_ZONE_TRADE_LEVEL_FILE")
        return pd.DataFrame(), {"exit_report": exit_report, "dynamic_report": dyn_report}, blockers

    required_trade_cols = set(TRADE_KEY_COLUMNS + ["engine_market_state", "selected_strategy", "exit_review_action", PNL_POINTS_COLUMN, PNL_R_COLUMN])
    missing = sorted(required_trade_cols - set(trades.columns))
    if missing:
        blockers.append("MISSING_REQUIRED_TRADE_COLUMNS:" + ",".join(missing))
        return pd.DataFrame(), {"exit_report": exit_report, "dynamic_report": dyn_report}, blockers

    out = trades.copy()
    out["symbol"] = out["symbol"].astype(str)
    out["timeframe"] = out["timeframe"].astype(str)
    out["entry_timestamp_key"] = _standardize_timestamp(out["entry_timestamp"])
    out[PNL_POINTS_COLUMN] = pd.to_numeric(out[PNL_POINTS_COLUMN], errors="coerce").fillna(0.0)
    out[PNL_R_COLUMN] = pd.to_numeric(out[PNL_R_COLUMN], errors="coerce").fillna(0.0)
    out["win_flag"] = out[PNL_POINTS_COLUMN] > 0
    out["loss_flag"] = out[PNL_POINTS_COLUMN] < 0
    out["exit_reason_family"] = out.get("exit_review_action", out.get("exit_reason", "UNKNOWN")).astype(str)
    out.loc[out["exit_reason_family"].str.contains("DYNAMIC_STOP_LOSS", regex=False), "exit_reason_family"] = "DYNAMIC_STOP_LOSS"
    out.loc[out["exit_reason_family"].str.contains("TP1", regex=False), "exit_reason_family"] = "TP1_FREE_RIDE"
    out.loc[out["exit_reason_family"].str.contains("TP2", regex=False), "exit_reason_family"] = "TP2_STRUCTURAL_LIQUIDITY"
    out.loc[out["exit_reason_family"].str.contains("FRONT_RUN", regex=False), "exit_reason_family"] = "FRONT_RUN"
    out.loc[out["exit_reason_family"].str.contains("CHANDELIER", regex=False), "exit_reason_family"] = "CHANDELIER_RUNNER"
    out.loc[out["exit_reason_family"].str.contains("TIME", regex=False), "exit_reason_family"] = "TIME_STOP"

    # Merge pre-entry dynamic threshold features. The key must be trade entry timestamp = dynamic timestamp.
    merged = out
    dyn_frames: List[pd.DataFrame] = []
    for df in (dyn_decisions, dyn_thresholds):
        if not df.empty and {"symbol", "timeframe", "timestamp"}.issubset(df.columns):
            tmp = df.copy()
            tmp["symbol"] = tmp["symbol"].astype(str)
            tmp["timeframe"] = tmp["timeframe"].astype(str)
            tmp["entry_timestamp_key"] = _standardize_timestamp(tmp["timestamp"])
            keep_cols = [c for c in [
                "symbol", "timeframe", "entry_timestamp_key", "xgb_probability", "final_dynamic_threshold",
                "professional_dynamic_decision", "source_opportunity_pnl_points", "edge_disable_pnl_points",
                "optimized_confidence_threshold", "price_z_score", "current_volatility", "drawdown_penalty",
                "false_entry_adjustment", "reward_risk_adjustment", "timing_quality_adjustment",
            ] if c in tmp.columns]
            dyn_frames.append(tmp[keep_cols].drop_duplicates(subset=["symbol", "timeframe", "entry_timestamp_key"]))
    if dyn_frames:
        dyn_feature = dyn_frames[0]
        for extra in dyn_frames[1:]:
            dyn_feature = dyn_feature.merge(extra, on=["symbol", "timeframe", "entry_timestamp_key"], how="outer", suffixes=("", "_extra"))
            for col in list(dyn_feature.columns):
                if col.endswith("_extra"):
                    base = col[:-6]
                    if base in dyn_feature.columns:
                        dyn_feature[base] = dyn_feature[base].combine_first(dyn_feature[col])
                        dyn_feature = dyn_feature.drop(columns=[col])
        merged = merged.merge(dyn_feature, on=["symbol", "timeframe", "entry_timestamp_key"], how="left")
    else:
        blockers.append("DYNAMIC_THRESHOLD_FEATURES_NOT_FOUND_FOR_REVIEW")

    for col in ["xgb_probability", "final_dynamic_threshold", "optimized_confidence_threshold", "price_z_score", "current_volatility", "drawdown_penalty"]:
        if col not in merged.columns:
            merged[col] = np.nan
        merged[col] = pd.to_numeric(merged[col], errors="coerce")

    merged["xgb_available"] = merged["xgb_probability"].notna()
    merged["dynamic_margin"] = merged["xgb_probability"] - merged["final_dynamic_threshold"]
    merged["tp_progress_bucket"] = "NO_TP1"
    if "tp1_closed" in merged.columns:
        merged.loc[merged["tp1_closed"].astype(str).str.lower().isin(["true", "1"]), "tp_progress_bucket"] = "TP1_ONLY"
    if "tp2_closed" in merged.columns:
        merged.loc[merged["tp2_closed"].astype(str).str.lower().isin(["true", "1"]), "tp_progress_bucket"] = "TP2_REACHED"

    source_total = float(exit_report.get("exit_rr_virtual_net_pnl_points", merged[PNL_POINTS_COLUMN].sum()))
    diff = float(merged[PNL_POINTS_COLUMN].sum() - source_total)
    if abs(diff) > PNL_RECONCILIATION_TOLERANCE_POINTS:
        blockers.append("TRADE_LEVEL_PNL_RECONCILIATION_FAILED")
    if (merged[PNL_R_COLUMN].abs() > MAX_ABS_TRADE_R_FOR_INTEGRITY + 1e-9).any():
        blockers.append("R_INTEGRITY_MAX_ABS_TRADE_R_EXCEEDED")

    meta = {
        "exit_report": exit_report,
        "dynamic_report": dyn_report,
        "source_exit_rr_virtual_net_pnl_points": source_total,
        "pnl_reconciliation_difference_points": diff,
    }
    return merged, meta, blockers


def _aggregate(df: pd.DataFrame, keys: List[str]) -> pd.DataFrame:
    cols = keys + ["trade_count", "net_pnl_points", "net_pnl_r", "win_rate_percent", "average_pnl_points", "average_pnl_r", "dsl_count", "time_stop_count", "tp1_count", "tp2_count"]
    if df.empty:
        return pd.DataFrame(columns=cols)
    rows = []
    for key_vals, g in df.groupby(keys, dropna=False):
        if not isinstance(key_vals, tuple):
            key_vals = (key_vals,)
        pnl = pd.to_numeric(g[PNL_POINTS_COLUMN], errors="coerce").fillna(0.0)
        pnl_r = pd.to_numeric(g[PNL_R_COLUMN], errors="coerce").fillna(0.0)
        reason = g["exit_reason_family"].astype(str)
        rows.append({
            **dict(zip(keys, key_vals)),
            "trade_count": int(len(g)),
            "net_pnl_points": float(pnl.sum()),
            "net_pnl_r": float(pnl_r.sum()),
            "win_rate_percent": float((pnl > 0).mean() * 100.0) if len(pnl) else 0.0,
            "average_pnl_points": float(pnl.mean()) if len(pnl) else 0.0,
            "average_pnl_r": float(pnl_r.mean()) if len(pnl_r) else 0.0,
            "dsl_count": int((reason == "DYNAMIC_STOP_LOSS").sum()),
            "time_stop_count": int((reason == "TIME_STOP").sum()),
            "tp1_count": int((g["tp_progress_bucket"] != "NO_TP1").sum()) if "tp_progress_bucket" in g else 0,
            "tp2_count": int((g["tp_progress_bucket"] == "TP2_REACHED").sum()) if "tp_progress_bucket" in g else 0,
        })
    return pd.DataFrame(rows).sort_values(["net_pnl_points", "trade_count"], ascending=[True, False])


def _probability_band_attribution(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["probability_band", "trade_count", "net_pnl_points", "net_pnl_r", "win_rate_percent"])
    rows = []
    for lo, hi, name in PROBABILITY_BANDS:
        mask = (df["xgb_probability"].fillna(-1.0) >= lo) & (df["xgb_probability"].fillna(-1.0) < hi)
        g = df[mask]
        pnl = pd.to_numeric(g[PNL_POINTS_COLUMN], errors="coerce").fillna(0.0)
        pnl_r = pd.to_numeric(g[PNL_R_COLUMN], errors="coerce").fillna(0.0)
        rows.append({
            "probability_band": name,
            "probability_min": lo,
            "probability_max": hi,
            "trade_count": int(len(g)),
            "net_pnl_points": float(pnl.sum()) if len(g) else 0.0,
            "net_pnl_r": float(pnl_r.sum()) if len(g) else 0.0,
            "win_rate_percent": float((pnl > 0).mean() * 100.0) if len(g) else 0.0,
        })
    return pd.DataFrame(rows)


def _candidate_cells(cell_df: pd.DataFrame) -> pd.DataFrame:
    if cell_df.empty:
        return pd.DataFrame()
    out = cell_df.copy()
    out["candidate_reason"] = "KEEP"
    mask = (out["trade_count"] >= MIN_TRADE_COUNT_FOR_CELL_DECISION) & (out["net_pnl_points"] < 0)
    out.loc[mask, "candidate_reason"] = "DISABLE_OR_RAISE_ENTRY_THRESHOLD_NEGATIVE_CELL"
    mask2 = (out["trade_count"] >= MIN_TRADE_COUNT_FOR_CELL_DECISION) & (out["net_pnl_points"] < 0) & (out["dsl_count"] > out["tp1_count"])
    out.loc[mask2, "candidate_reason"] = "RECALIBRATE_ENTRY_BEFORE_DSL_DOMINANT_CELL"
    return out.sort_values(["candidate_reason", "net_pnl_points"], ascending=[False, True])


def _scenario_metrics(df: pd.DataFrame, name: str, keep_mask: pd.Series, rule_description: str) -> Dict[str, object]:
    kept = df[keep_mask].copy()
    dropped = len(df) - len(kept)
    pnl = pd.to_numeric(kept[PNL_POINTS_COLUMN], errors="coerce").fillna(0.0)
    pnl_r = pd.to_numeric(kept[PNL_R_COLUMN], errors="coerce").fillna(0.0)
    total = len(df)
    return {
        "variant_id": name,
        "rule_description": rule_description,
        "kept_trade_count": int(len(kept)),
        "dropped_trade_count": int(dropped),
        "dropped_trade_share_percent": float(dropped / total * 100.0) if total else 0.0,
        "net_pnl_points": float(pnl.sum()) if len(kept) else 0.0,
        "net_pnl_r": float(pnl_r.sum()) if len(kept) else 0.0,
        "win_rate_percent": float((pnl > 0).mean() * 100.0) if len(kept) else 0.0,
        "average_pnl_points": float(pnl.mean()) if len(kept) else 0.0,
        "average_pnl_r": float(pnl_r.mean()) if len(kept) else 0.0,
    }


def _threshold_sweep(df: pd.DataFrame, cell_df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    rows: List[Dict[str, object]] = []
    base_mask = pd.Series(True, index=df.index)
    rows.append(_scenario_metrics(df, "BASELINE_KEEP_ALL", base_mask, "No entry recalibration applied; reference only."))

    # Disable negative cells discovered by the current review. This is review-only and must be validated forward later.
    neg_cells = cell_df[(cell_df["trade_count"] >= MIN_TRADE_COUNT_FOR_CELL_DECISION) & (cell_df["net_pnl_points"] < 0)] if not cell_df.empty else pd.DataFrame()
    if not neg_cells.empty:
        keys = set(tuple(row[c] for c in CELL_COLUMNS) for _, row in neg_cells.iterrows())
        cell_tuples = df[CELL_COLUMNS].apply(lambda r: tuple(r[c] for c in CELL_COLUMNS), axis=1)
        keep = ~cell_tuples.isin(keys)
        rows.append(_scenario_metrics(df, "DISABLE_NEGATIVE_ENTRY_CELLS", keep, "Disable symbol/timeframe/state/strategy cells with negative R-based Dynamic Zone PnL."))

        worst_n = max(1, min(3, len(neg_cells)))
        worst = neg_cells.nsmallest(worst_n, "net_pnl_points")
        worst_keys = set(tuple(row[c] for c in CELL_COLUMNS) for _, row in worst.iterrows())
        keep_worst = ~cell_tuples.isin(worst_keys)
        rows.append(_scenario_metrics(df, f"DISABLE_WORST_{worst_n}_CELLS", keep_worst, "Disable only the worst negative entry cells."))

    if df["xgb_probability"].notna().any():
        for threshold in XGB_THRESHOLD_SWEEP:
            keep = df["xgb_probability"].fillna(-1.0) >= threshold
            rows.append(_scenario_metrics(df, f"XGB_PROBABILITY_MIN_{threshold:.2f}".replace(".", "P"), keep, f"Keep entries with xgb_probability >= {threshold:.2f}."))
    if df["dynamic_margin"].notna().any():
        for margin in DYNAMIC_THRESHOLD_MARGIN_SWEEP:
            keep = df["dynamic_margin"].fillna(-999.0) >= margin
            rows.append(_scenario_metrics(df, f"DYNAMIC_MARGIN_MIN_{margin:.2f}".replace(".", "P"), keep, f"Keep entries with xgb_probability - final_dynamic_threshold >= {margin:.2f}."))

    # Combined conservative review: remove negative cells and require non-negative dynamic margin where available.
    if not neg_cells.empty and df["dynamic_margin"].notna().any():
        keys = set(tuple(row[c] for c in CELL_COLUMNS) for _, row in neg_cells.iterrows())
        cell_tuples = df[CELL_COLUMNS].apply(lambda r: tuple(r[c] for c in CELL_COLUMNS), axis=1)
        keep = (~cell_tuples.isin(keys)) & (df["dynamic_margin"].fillna(-999.0) >= 0.0)
        rows.append(_scenario_metrics(df, "DISABLE_NEGATIVE_CELLS_AND_REQUIRE_DYNAMIC_MARGIN", keep, "Disable negative cells and require xgb_probability to exceed final_dynamic_threshold."))

    sweep = pd.DataFrame(rows)
    if sweep.empty:
        return sweep
    baseline = float(sweep.loc[sweep["variant_id"] == "BASELINE_KEEP_ALL", "net_pnl_points"].iloc[0]) if (sweep["variant_id"] == "BASELINE_KEEP_ALL").any() else 0.0
    sweep["pnl_difference_vs_baseline_points"] = sweep["net_pnl_points"] - baseline
    sweep["eligible_for_review"] = (
        (sweep["kept_trade_count"] >= MIN_RECALIBRATION_TRADE_COUNT) &
        (sweep["dropped_trade_share_percent"] <= MAX_DROPPED_TRADE_SHARE * 100.0)
    )
    sweep = sweep.sort_values(["eligible_for_review", "net_pnl_points", "kept_trade_count"], ascending=[False, False, False])
    return sweep


def _selected_decisions(df: pd.DataFrame, sweep: pd.DataFrame) -> Tuple[pd.DataFrame, str, Dict[str, object]]:
    if df.empty or sweep.empty:
        return pd.DataFrame(), "NONE", {}
    eligible = sweep[sweep["eligible_for_review"]].copy()
    if eligible.empty:
        selected = sweep.iloc[0]
    else:
        selected = eligible.iloc[0]
    variant_id = str(selected["variant_id"])
    keep = pd.Series(True, index=df.index)
    rule = str(selected["rule_description"])

    if variant_id.startswith("DISABLE_NEGATIVE_ENTRY_CELLS") or variant_id == "DISABLE_NEGATIVE_CELLS_AND_REQUIRE_DYNAMIC_MARGIN":
        cell_df = _aggregate(df, CELL_COLUMNS)
        neg = cell_df[(cell_df["trade_count"] >= MIN_TRADE_COUNT_FOR_CELL_DECISION) & (cell_df["net_pnl_points"] < 0)]
        keys = set(tuple(row[c] for c in CELL_COLUMNS) for _, row in neg.iterrows())
        tuples = df[CELL_COLUMNS].apply(lambda r: tuple(r[c] for c in CELL_COLUMNS), axis=1)
        keep = ~tuples.isin(keys)
        if variant_id == "DISABLE_NEGATIVE_CELLS_AND_REQUIRE_DYNAMIC_MARGIN":
            keep = keep & (df["dynamic_margin"].fillna(-999.0) >= 0.0)
    elif variant_id.startswith("DISABLE_WORST_"):
        try:
            n = int(variant_id.split("_")[2])
        except Exception:
            n = 3
        cell_df = _aggregate(df, CELL_COLUMNS)
        neg = cell_df[(cell_df["trade_count"] >= MIN_TRADE_COUNT_FOR_CELL_DECISION) & (cell_df["net_pnl_points"] < 0)].nsmallest(n, "net_pnl_points")
        keys = set(tuple(row[c] for c in CELL_COLUMNS) for _, row in neg.iterrows())
        tuples = df[CELL_COLUMNS].apply(lambda r: tuple(r[c] for c in CELL_COLUMNS), axis=1)
        keep = ~tuples.isin(keys)
    elif variant_id.startswith("XGB_PROBABILITY_MIN_"):
        val = float(variant_id.rsplit("_", 1)[-1].replace("P", "."))
        keep = df["xgb_probability"].fillna(-1.0) >= val
    elif variant_id.startswith("DYNAMIC_MARGIN_MIN_"):
        val = float(variant_id.rsplit("_", 1)[-1].replace("P", "."))
        keep = df["dynamic_margin"].fillna(-999.0) >= val

    out = df.copy()
    out["entry_recalibration_selected"] = keep
    out["entry_recalibration_variant_id"] = variant_id
    out["entry_recalibration_rule_description"] = rule
    return out, variant_id, selected.to_dict()


def run_entry_recalibration_review(professional_input_dir: str | Path, dynamic_input_dir: str | Path, output_dir: str | Path, overwrite: bool = False, progress: bool = False) -> Dict[str, object]:
    professional_input_dir = Path(professional_input_dir)
    dynamic_input_dir = Path(dynamic_input_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    trades, meta, blockers = _normalize_trade_frame(professional_input_dir, dynamic_input_dir)
    cell_df = _aggregate(trades, CELL_COLUMNS)
    symbol_df = _aggregate(trades, ["symbol"])
    timeframe_df = _aggregate(trades, ["timeframe"])
    state_df = _aggregate(trades, ["engine_market_state"])
    strategy_df = _aggregate(trades, ["selected_strategy"])
    exit_df = _aggregate(trades, ["exit_reason_family"])
    prob_df = _probability_band_attribution(trades)
    candidates_df = _candidate_cells(cell_df)
    sweep_df = _threshold_sweep(trades, cell_df)
    selected_df, selected_variant, selected_metrics = _selected_decisions(trades, sweep_df)

    for df, key in [
        (trades, "normalized_trades"), (cell_df, "cell_attribution"), (symbol_df, "symbol_attribution"),
        (timeframe_df, "timeframe_attribution"), (state_df, "market_state_attribution"), (strategy_df, "strategy_attribution"),
        (exit_df, "exit_reason_attribution"), (prob_df, "probability_band_attribution"), (sweep_df, "threshold_sweep"),
        (candidates_df, "candidate_cells"), (selected_df, "selected_decisions"),
    ]:
        df.to_csv(output_dir / OUTPUT_FILES[key], index=False)

    pnl = pd.to_numeric(trades.get(PNL_POINTS_COLUMN, pd.Series(dtype=float)), errors="coerce").fillna(0.0)
    pnl_r = pd.to_numeric(trades.get(PNL_R_COLUMN, pd.Series(dtype=float)), errors="coerce").fillna(0.0)
    negative_cells = int(((cell_df["trade_count"] >= MIN_TRADE_COUNT_FOR_CELL_DECISION) & (cell_df["net_pnl_points"] < 0)).sum()) if not cell_df.empty else 0
    worst_symbol = str(symbol_df.iloc[0]["symbol"]) if not symbol_df.empty else "NONE"
    worst_timeframe = str(timeframe_df.iloc[0]["timeframe"]) if not timeframe_df.empty else "NONE"
    worst_state = str(state_df.iloc[0]["engine_market_state"]) if not state_df.empty else "NONE"
    worst_strategy = str(strategy_df.iloc[0]["selected_strategy"]) if not strategy_df.empty else "NONE"
    worst_exit_reason = str(exit_df.iloc[0]["exit_reason_family"]) if not exit_df.empty else "NONE"
    disable_count = int((candidates_df.get("candidate_reason", pd.Series(dtype=str)).astype(str) != "KEEP").sum()) if not candidates_df.empty else 0

    selected_net = float(selected_metrics.get("net_pnl_points", 0.0)) if selected_metrics else 0.0
    selected_r = float(selected_metrics.get("net_pnl_r", 0.0)) if selected_metrics else 0.0
    baseline = float(pnl.sum()) if len(pnl) else 0.0
    decision = "ENTRY_RECALIBRATION_REVIEW_READY_FOR_FORWARD_REVALIDATION" if not blockers else "ENTRY_RECALIBRATION_REVIEW_HELD_FOR_SOURCE_REPAIR"
    if not blockers and selected_variant in {"NONE", "BASELINE_KEEP_ALL"}:
        decision = "ENTRY_RECALIBRATION_REVIEW_HELD_NO_IMPROVING_ENTRY_RECALIBRATION_FOUND"

    report = {
        "entry_recalibration_status": "ENTRY_RECALIBRATION_REVIEW_COMPLETED",
        "entry_recalibration_decision": decision,
        "version": VERSION,
        "implementation_scope": IMPLEMENTATION_SCOPE,
        "real_data_only": True,
        "virtual_trader_only": True,
        "real_money_execution_enabled": False,
        "real_order_request_created": False,
        "live_trading_enabled": False,
        "review_only": True,
        "source_professional_exit_decision": meta.get("exit_report", {}).get("professional_exit_rr_decision", "UNKNOWN"),
        "trade_level_record_count": int(len(trades)),
        "pnl_integrity_passed": "TRADE_LEVEL_PNL_RECONCILIATION_FAILED" not in blockers,
        "trade_level_pnl_sum_points": float(pnl.sum()) if len(pnl) else 0.0,
        "trade_level_pnl_sum_r": float(pnl_r.sum()) if len(pnl_r) else 0.0,
        "pnl_reconciliation_difference_points": float(meta.get("pnl_reconciliation_difference_points", 0.0)),
        "invalid_r_count": int(pnl_r.isna().sum()) if len(pnl_r) else 0,
        "r_overflow_suspect_count": int((pnl_r.abs() > MAX_ABS_TRADE_R_FOR_INTEGRITY).sum()) if len(pnl_r) else 0,
        "net_pnl_points": float(pnl.sum()) if len(pnl) else 0.0,
        "net_pnl_r": float(pnl_r.sum()) if len(pnl_r) else 0.0,
        "win_rate_percent": float((pnl > 0).mean() * 100.0) if len(pnl) else 0.0,
        "negative_cell_count": negative_cells,
        "worst_symbol": worst_symbol,
        "worst_timeframe": worst_timeframe,
        "worst_market_state": worst_state,
        "worst_strategy": worst_strategy,
        "worst_exit_reason_family": worst_exit_reason,
        "disable_or_recalibrate_candidate_count": disable_count,
        "threshold_sweep_count": int(len(sweep_df)),
        "selected_entry_recalibration_variant_id": selected_variant,
        "selected_entry_recalibration_net_pnl_points": selected_net,
        "selected_entry_recalibration_net_pnl_r": selected_r,
        "selected_entry_recalibration_difference_vs_baseline_points": selected_net - baseline,
        "selected_entry_recalibration_trade_count": int(selected_metrics.get("kept_trade_count", 0)) if selected_metrics else 0,
        "selected_entry_recalibration_dropped_trade_share_percent": float(selected_metrics.get("dropped_trade_share_percent", 0.0)) if selected_metrics else 0.0,
        "next_forward_revalidation_required": True,
        "performance_approval_allowed": False,
        "live_readiness_allowed": False,
        "parameter_publish_allowed": False,
        "blocker_summary": blockers,
        "output_files": {k: str(output_dir / v) for k, v in OUTPUT_FILES.items()},
    }
    (output_dir / OUTPUT_FILES["report"]).write_text(json.dumps(report, indent=2), encoding="utf-8")

    if progress:
        for key in [
            "entry_recalibration_status", "entry_recalibration_decision", "trade_level_record_count", "pnl_integrity_passed",
            "net_pnl_points", "net_pnl_r", "win_rate_percent", "negative_cell_count", "worst_symbol", "worst_timeframe",
            "worst_market_state", "worst_strategy", "worst_exit_reason_family", "disable_or_recalibrate_candidate_count",
            "selected_entry_recalibration_variant_id", "selected_entry_recalibration_net_pnl_points",
            "selected_entry_recalibration_difference_vs_baseline_points", "selected_entry_recalibration_trade_count", "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Entry Recalibration Review for Dynamic Zone Exit")
    parser.add_argument("--professional-input-dir", default="memory/professional_exit_rr_review")
    parser.add_argument("--dynamic-input-dir", default="memory/professional_dynamic_threshold_engine")
    parser.add_argument("--output-dir", default="memory/entry_recalibration_dynamic_zone_review")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_entry_recalibration_review(args.professional_input_dir, args.dynamic_input_dir, args.output_dir, args.overwrite, args.progress)


if __name__ == "__main__":
    main()
