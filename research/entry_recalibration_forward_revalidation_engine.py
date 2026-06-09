"""CleanFull v0.45.6.10-r3 Forward Revalidation for Entry Recalibrated Dynamic Zone Exit.

This module revalidates the entry-recalibration rule from v0.45.6.9-r3 without
using future cells for forward windows. It is review-only, uses local real-data
outputs, and does not create orders or live trading behavior.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Set, Tuple

import numpy as np
import pandas as pd

from .entry_recalibration_forward_revalidation_constants import (
    CELL_COLUMNS,
    ENTRY_RECALIBRATION_REQUIRED_FILES,
    FORWARD_WINDOW_COUNT,
    IMPLEMENTATION_SCOPE,
    MAX_ABS_TRADE_R_FOR_INTEGRITY,
    MAX_DROPPED_TRADE_SHARE_PERCENT,
    MAX_SINGLE_WINDOW_PNL_CONCENTRATION_PERCENT,
    MIN_FORWARD_PNL_IMPROVEMENT_POINTS,
    MIN_FORWARD_TRADE_COUNT,
    MIN_OOS_POSITIVE_WINDOW_SHARE_PERCENT,
    MIN_TRAIN_TRADES_FOR_CELL,
    MIN_TRAIN_WINDOWS,
    OUTPUT_FILES,
    PNL_POINTS_COLUMN,
    PNL_R_COLUMN,
    PNL_RECONCILIATION_TOLERANCE_POINTS,
    SELECTED_FLAG_COLUMN,
    SELECTED_VARIANT_COLUMN,
    TRADE_TIME_COLUMN,
    VERSION,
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


def _paths(base: Path) -> Dict[str, Path]:
    return {key: base / rel for key, rel in ENTRY_RECALIBRATION_REQUIRED_FILES.items()}


def _parse_disable_worst_n(variant_id: str) -> int:
    match = re.search(r"DISABLE_WORST_(\d+)_CELLS", str(variant_id))
    if match:
        return max(1, int(match.group(1)))
    if str(variant_id) == "DISABLE_NEGATIVE_ENTRY_CELLS":
        return 999999
    if str(variant_id) == "DISABLE_NEGATIVE_CELLS_AND_REQUIRE_DYNAMIC_MARGIN":
        return 999999
    return 3


def _to_numeric(df: pd.DataFrame, col: str, default: float = 0.0) -> pd.Series:
    if col in df.columns:
        src = df[col]
    else:
        src = pd.Series(default, index=df.index)
    return pd.to_numeric(src, errors="coerce").fillna(default)


def _standardize_time(series: pd.Series) -> pd.Series:
    if series.empty:
        return pd.Series(dtype="datetime64[ns]")
    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.notna().mean() > 0.8:
        # Binance open_time usually arrives in milliseconds.
        med = float(numeric.dropna().median()) if numeric.notna().any() else 0.0
        unit = "ms" if med > 10_000_000_000 else "s"
        return pd.to_datetime(numeric, unit=unit, errors="coerce", utc=True).dt.tz_localize(None)
    return pd.to_datetime(series.astype(str), errors="coerce", utc=True).dt.tz_localize(None)


def _load_source(entry_input_dir: Path) -> Tuple[pd.DataFrame, Dict[str, object], List[str]]:
    blockers: List[str] = []
    path_map = _paths(entry_input_dir)
    report = _read_json(path_map["report"])
    trades = _read_csv(path_map["normalized_trades"])
    selected = _read_csv(path_map["selected_decisions"])

    if trades.empty and not selected.empty:
        trades = selected.copy()
    if trades.empty:
        blockers.append("NO_ENTRY_RECALIBRATION_TRADE_LEVEL_SOURCE")
        return pd.DataFrame(), report, blockers

    required_cols = set(CELL_COLUMNS + [TRADE_TIME_COLUMN, PNL_POINTS_COLUMN, PNL_R_COLUMN])
    missing = sorted(required_cols - set(trades.columns))
    if missing:
        blockers.append("MISSING_REQUIRED_FORWARD_SOURCE_COLUMNS:" + ",".join(missing))
        return pd.DataFrame(), report, blockers

    out = trades.copy()
    for col in CELL_COLUMNS:
        out[col] = out[col].astype(str)
    out[PNL_POINTS_COLUMN] = _to_numeric(out, PNL_POINTS_COLUMN, 0.0)
    out[PNL_R_COLUMN] = _to_numeric(out, PNL_R_COLUMN, 0.0)
    out["entry_time_dt"] = _standardize_time(out[TRADE_TIME_COLUMN])
    if out["entry_time_dt"].isna().all():
        out["entry_time_dt"] = pd.Series(pd.RangeIndex(len(out)), index=out.index).astype(float)
    out = out.sort_values(["entry_time_dt", "symbol", "timeframe"]).reset_index(drop=True)
    out["trade_sequence_id"] = np.arange(len(out), dtype=int)
    out["win_flag"] = out[PNL_POINTS_COLUMN] > 0

    source_total = float(report.get("selected_entry_recalibration_net_pnl_points", report.get("net_pnl_points", out[PNL_POINTS_COLUMN].sum())))
    selected_variant = str(report.get("selected_entry_recalibration_variant_id", "DISABLE_WORST_3_CELLS"))
    source_trade_count = int(report.get("selected_entry_recalibration_trade_count", 0) or 0)
    selected_df_pnl = None
    if SELECTED_FLAG_COLUMN in out.columns:
        selected_df_pnl = float(out.loc[out[SELECTED_FLAG_COLUMN].astype(str).str.lower().isin(["true", "1"]), PNL_POINTS_COLUMN].sum())

    # Baseline reconciliation is against the normalized full source, not the selected future-leaked review rule.
    baseline_report_total = float(report.get("net_pnl_points", out[PNL_POINTS_COLUMN].sum()))
    baseline_diff = float(out[PNL_POINTS_COLUMN].sum() - baseline_report_total)
    if abs(baseline_diff) > PNL_RECONCILIATION_TOLERANCE_POINTS:
        blockers.append("BASELINE_TRADE_LEVEL_PNL_RECONCILIATION_FAILED")
    if (out[PNL_R_COLUMN].abs() > MAX_ABS_TRADE_R_FOR_INTEGRITY + 1e-9).any():
        blockers.append("R_INTEGRITY_MAX_ABS_TRADE_R_EXCEEDED")

    meta = dict(report)
    meta.update({
        "source_selected_entry_recalibration_variant_id": selected_variant,
        "source_selected_entry_recalibration_net_pnl_points": source_total,
        "source_selected_entry_recalibration_trade_count": source_trade_count,
        "selected_df_pnl_points_if_available": selected_df_pnl,
        "baseline_reconciliation_difference_points": baseline_diff,
    })
    return out, meta, blockers


def _assign_windows(df: pd.DataFrame, window_count: int) -> pd.DataFrame:
    out = df.copy()
    n = len(out)
    if n == 0:
        out["forward_window_id"] = []
        return out
    window_count = max(1, min(window_count, n))
    out["forward_window_id"] = (np.floor(np.arange(n) * window_count / n).astype(int) + 1).clip(1, window_count)
    return out


def _cell_tuple_frame(df: pd.DataFrame) -> pd.Series:
    return df[CELL_COLUMNS].apply(lambda row: tuple(row[col] for col in CELL_COLUMNS), axis=1)


def _discover_disabled_cells(train: pd.DataFrame, variant_id: str, window_id: int) -> pd.DataFrame:
    n = _parse_disable_worst_n(variant_id)
    if train.empty:
        return pd.DataFrame(columns=CELL_COLUMNS + ["train_trade_count", "train_net_pnl_points", "train_net_pnl_r", "disabled_for_forward_window_id", "disable_rank"])
    rows: List[Dict[str, object]] = []
    for cell, g in train.groupby(CELL_COLUMNS, dropna=False):
        if not isinstance(cell, tuple):
            cell = (cell,)
        pnl = _to_numeric(g, PNL_POINTS_COLUMN, 0.0)
        pnl_r = _to_numeric(g, PNL_R_COLUMN, 0.0)
        rows.append({
            **dict(zip(CELL_COLUMNS, cell)),
            "train_trade_count": int(len(g)),
            "train_net_pnl_points": float(pnl.sum()),
            "train_net_pnl_r": float(pnl_r.sum()),
        })
    cell_df = pd.DataFrame(rows)
    if cell_df.empty:
        return pd.DataFrame(columns=CELL_COLUMNS + ["train_trade_count", "train_net_pnl_points", "train_net_pnl_r", "disabled_for_forward_window_id", "disable_rank"])
    candidates = cell_df[(cell_df["train_trade_count"] >= MIN_TRAIN_TRADES_FOR_CELL) & (cell_df["train_net_pnl_points"] < 0)].sort_values("train_net_pnl_points", ascending=True)
    if n < 999999:
        candidates = candidates.head(n)
    candidates = candidates.copy()
    candidates["disabled_for_forward_window_id"] = int(window_id)
    candidates["disable_rank"] = np.arange(1, len(candidates) + 1, dtype=int)
    return candidates


def _metrics(df: pd.DataFrame, label: str) -> Dict[str, object]:
    pnl = _to_numeric(df, PNL_POINTS_COLUMN, 0.0)
    pnl_r = _to_numeric(df, PNL_R_COLUMN, 0.0)
    return {
        f"{label}_trade_count": int(len(df)),
        f"{label}_net_pnl_points": float(pnl.sum()) if len(df) else 0.0,
        f"{label}_net_pnl_r": float(pnl_r.sum()) if len(df) else 0.0,
        f"{label}_win_rate_percent": float((pnl > 0).mean() * 100.0) if len(df) else 0.0,
        f"{label}_average_pnl_points": float(pnl.mean()) if len(df) else 0.0,
        f"{label}_average_pnl_r": float(pnl_r.mean()) if len(df) else 0.0,
    }


def _run_forward_windows(df: pd.DataFrame, variant_id: str) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    if df.empty:
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
    rows: List[Dict[str, object]] = []
    disabled_rows: List[pd.DataFrame] = []
    selected_parts: List[pd.DataFrame] = []
    window_ids = sorted(int(x) for x in df["forward_window_id"].dropna().unique())
    for window_id in window_ids:
        if window_id <= MIN_TRAIN_WINDOWS:
            # Training/context windows are not counted as out-of-sample.
            part = df[df["forward_window_id"] == window_id].copy()
            part["forward_role"] = "TRAIN_CONTEXT_ONLY"
            part["forward_entry_recalibration_selected"] = False
            part["forward_disabled_by_train_cell"] = False
            part["forward_revalidation_variant_id"] = variant_id
            selected_parts.append(part)
            continue
        train = df[df["forward_window_id"] < window_id].copy()
        test = df[df["forward_window_id"] == window_id].copy()
        disabled = _discover_disabled_cells(train, variant_id, window_id)
        disabled_rows.append(disabled)
        disabled_keys: Set[Tuple[str, str, str, str]] = set()
        if not disabled.empty:
            disabled_keys = set(tuple(row[col] for col in CELL_COLUMNS) for _, row in disabled.iterrows())
        tuples = _cell_tuple_frame(test)
        keep = ~tuples.isin(disabled_keys)
        selected = test[keep].copy()
        dropped = test[~keep].copy()

        part = test.copy()
        part["forward_role"] = "FORWARD_OOS"
        part["forward_entry_recalibration_selected"] = keep.values
        part["forward_disabled_by_train_cell"] = (~keep).values
        part["forward_revalidation_variant_id"] = variant_id
        selected_parts.append(part)

        row: Dict[str, object] = {
            "forward_window_id": int(window_id),
            "train_window_count": int(window_id - 1),
            "train_trade_count": int(len(train)),
            "disabled_cell_count": int(len(disabled_keys)),
            "oos_dropped_trade_count": int(len(dropped)),
            "oos_dropped_trade_share_percent": float(len(dropped) / len(test) * 100.0) if len(test) else 0.0,
        }
        row.update(_metrics(test, "baseline_oos"))
        row.update(_metrics(selected, "forward_selected_oos"))
        row.update(_metrics(dropped, "forward_dropped_oos"))
        row["forward_pnl_difference_vs_baseline_points"] = float(row["forward_selected_oos_net_pnl_points"] - row["baseline_oos_net_pnl_points"])
        row["forward_oos_positive"] = bool(row["forward_selected_oos_net_pnl_points"] > 0)
        rows.append(row)

    window_df = pd.DataFrame(rows)
    disabled_df = pd.concat([x for x in disabled_rows if not x.empty], ignore_index=True) if any(not x.empty for x in disabled_rows) else pd.DataFrame(columns=CELL_COLUMNS + ["train_trade_count", "train_net_pnl_points", "train_net_pnl_r", "disabled_for_forward_window_id", "disable_rank"])
    selected_df = pd.concat(selected_parts, ignore_index=True) if selected_parts else pd.DataFrame()
    return window_df, disabled_df, selected_df


def _aggregate_selected(df: pd.DataFrame, keys: Sequence[str]) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=list(keys) + ["trade_count", "net_pnl_points", "net_pnl_r", "win_rate_percent"])
    rows: List[Dict[str, object]] = []
    for key_vals, g in df.groupby(list(keys), dropna=False):
        if not isinstance(key_vals, tuple):
            key_vals = (key_vals,)
        pnl = _to_numeric(g, PNL_POINTS_COLUMN, 0.0)
        pnl_r = _to_numeric(g, PNL_R_COLUMN, 0.0)
        rows.append({
            **dict(zip(keys, key_vals)),
            "trade_count": int(len(g)),
            "net_pnl_points": float(pnl.sum()),
            "net_pnl_r": float(pnl_r.sum()),
            "win_rate_percent": float((pnl > 0).mean() * 100.0) if len(g) else 0.0,
            "average_pnl_points": float(pnl.mean()) if len(g) else 0.0,
        })
    return pd.DataFrame(rows).sort_values(["net_pnl_points", "trade_count"], ascending=[True, False])


def _cell_stability(disabled_df: pd.DataFrame, window_df: pd.DataFrame) -> pd.DataFrame:
    if disabled_df.empty:
        return pd.DataFrame(columns=CELL_COLUMNS + ["disabled_window_count", "first_disabled_window", "last_disabled_window", "mean_train_net_pnl_points"])
    grouped = disabled_df.groupby(CELL_COLUMNS, dropna=False).agg(
        disabled_window_count=("disabled_for_forward_window_id", "nunique"),
        first_disabled_window=("disabled_for_forward_window_id", "min"),
        last_disabled_window=("disabled_for_forward_window_id", "max"),
        mean_train_net_pnl_points=("train_net_pnl_points", "mean"),
        min_train_net_pnl_points=("train_net_pnl_points", "min"),
    ).reset_index()
    return grouped.sort_values(["disabled_window_count", "mean_train_net_pnl_points"], ascending=[False, True])


def run_entry_recalibration_forward_revalidation(entry_input_dir: str | Path, output_dir: str | Path, overwrite: bool = False, progress: bool = False) -> Dict[str, object]:
    entry_input_dir = Path(entry_input_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    source, meta, blockers = _load_source(entry_input_dir)
    source = _assign_windows(source, FORWARD_WINDOW_COUNT)
    selected_variant = str(meta.get("source_selected_entry_recalibration_variant_id", "DISABLE_WORST_3_CELLS"))
    window_df, disabled_df, selected_df = _run_forward_windows(source, selected_variant)
    oos_selected = selected_df[(selected_df.get("forward_role", "") == "FORWARD_OOS") & (selected_df.get("forward_entry_recalibration_selected", False).astype(bool))].copy() if not selected_df.empty else pd.DataFrame()
    oos_all = selected_df[selected_df.get("forward_role", "") == "FORWARD_OOS"].copy() if not selected_df.empty else pd.DataFrame()

    cell_stability_df = _cell_stability(disabled_df, window_df)
    symbol_df = _aggregate_selected(oos_selected, ["symbol"])
    timeframe_df = _aggregate_selected(oos_selected, ["timeframe"])
    state_df = _aggregate_selected(oos_selected, ["engine_market_state"])

    for df, key in [
        (source, "normalized_forward_trades"),
        (window_df, "forward_window_metrics"),
        (disabled_df, "forward_disabled_cells"),
        (cell_stability_df, "forward_cell_stability"),
        (symbol_df, "forward_symbol_attribution"),
        (timeframe_df, "forward_timeframe_attribution"),
        (state_df, "forward_market_state_attribution"),
        (selected_df, "forward_selected_decisions"),
    ]:
        df.to_csv(output_dir / OUTPUT_FILES[key], index=False)

    baseline_oos_pnl = float(_to_numeric(oos_all, PNL_POINTS_COLUMN, 0.0).sum()) if not oos_all.empty else 0.0
    forward_oos_pnl = float(_to_numeric(oos_selected, PNL_POINTS_COLUMN, 0.0).sum()) if not oos_selected.empty else 0.0
    forward_oos_r = float(_to_numeric(oos_selected, PNL_R_COLUMN, 0.0).sum()) if not oos_selected.empty else 0.0
    forward_trade_count = int(len(oos_selected))
    baseline_trade_count = int(len(oos_all))
    positive_share = float((window_df["forward_selected_oos_net_pnl_points"] > 0).mean() * 100.0) if not window_df.empty else 0.0
    positive_baseline_share = float((window_df["baseline_oos_net_pnl_points"] > 0).mean() * 100.0) if not window_df.empty else 0.0
    improvement = forward_oos_pnl - baseline_oos_pnl
    dropped_share = float((baseline_trade_count - forward_trade_count) / baseline_trade_count * 100.0) if baseline_trade_count else 0.0
    window_abs_pnl = window_df["forward_selected_oos_net_pnl_points"].abs() if not window_df.empty else pd.Series(dtype=float)
    top_window_concentration = float(window_abs_pnl.max() / window_abs_pnl.sum() * 100.0) if len(window_abs_pnl) and window_abs_pnl.sum() > 0 else 0.0
    disabled_stability_count = int((cell_stability_df["disabled_window_count"] >= 2).sum()) if not cell_stability_df.empty else 0
    unstable_disabled_cell_count = int((cell_stability_df["disabled_window_count"] <= 1).sum()) if not cell_stability_df.empty else 0

    decision_blockers = list(blockers)
    if forward_trade_count < MIN_FORWARD_TRADE_COUNT:
        decision_blockers.append("FORWARD_REVALIDATION_TRADE_COUNT_TOO_LOW")
    if forward_oos_pnl <= 0:
        decision_blockers.append("FORWARD_REVALIDATED_OOS_PNL_NOT_POSITIVE")
    if improvement <= MIN_FORWARD_PNL_IMPROVEMENT_POINTS:
        decision_blockers.append("FORWARD_RECALIBRATION_DID_NOT_IMPROVE_BASELINE_OOS")
    if positive_share < MIN_OOS_POSITIVE_WINDOW_SHARE_PERCENT:
        decision_blockers.append("FORWARD_POSITIVE_WINDOW_SHARE_TOO_LOW")
    if dropped_share > MAX_DROPPED_TRADE_SHARE_PERCENT:
        decision_blockers.append("FORWARD_DROPPED_TRADE_SHARE_TOO_HIGH")
    if top_window_concentration > MAX_SINGLE_WINDOW_PNL_CONCENTRATION_PERCENT:
        decision_blockers.append("FORWARD_SINGLE_WINDOW_PNL_CONCENTRATION_TOO_HIGH")

    decision = "ENTRY_RECALIBRATION_FORWARD_REVALIDATION_READY_FOR_EXPANDED_SAMPLE_RETEST" if not decision_blockers else "ENTRY_RECALIBRATION_FORWARD_REVALIDATION_HELD_FOR_ENTRY_RULE_REDESIGN"

    report = {
        "entry_recalibration_forward_status": "ENTRY_RECALIBRATION_FORWARD_REVALIDATION_COMPLETED",
        "entry_recalibration_forward_decision": decision,
        "version": VERSION,
        "implementation_scope": IMPLEMENTATION_SCOPE,
        "real_data_only": True,
        "virtual_trader_only": True,
        "real_money_execution_enabled": False,
        "real_order_request_created": False,
        "live_trading_enabled": False,
        "review_only": True,
        "source_entry_recalibration_decision": meta.get("entry_recalibration_decision", "UNKNOWN"),
        "source_selected_entry_recalibration_variant_id": selected_variant,
        "source_selected_entry_recalibration_net_pnl_points": float(meta.get("source_selected_entry_recalibration_net_pnl_points", 0.0)),
        "source_selected_entry_recalibration_trade_count": int(meta.get("source_selected_entry_recalibration_trade_count", 0) or 0),
        "source_baseline_net_pnl_points": float(meta.get("net_pnl_points", 0.0)),
        "trade_level_record_count": int(len(source)),
        "forward_window_count": int(len(window_df)),
        "forward_train_context_window_count": int(MIN_TRAIN_WINDOWS),
        "baseline_oos_trade_count": baseline_trade_count,
        "forward_revalidated_trade_count": forward_trade_count,
        "forward_dropped_trade_share_percent": dropped_share,
        "baseline_oos_net_pnl_points": baseline_oos_pnl,
        "forward_revalidated_oos_net_pnl_points": forward_oos_pnl,
        "forward_revalidated_oos_net_pnl_r": forward_oos_r,
        "forward_oos_pnl_difference_vs_baseline_points": improvement,
        "oos_positive_window_share_percent": positive_share,
        "baseline_oos_positive_window_share_percent": positive_baseline_share,
        "top_window_pnl_concentration_percent": top_window_concentration,
        "disabled_cell_observation_count": int(len(disabled_df)),
        "stable_disabled_cell_count": disabled_stability_count,
        "unstable_disabled_cell_count": unstable_disabled_cell_count,
        "pnl_integrity_passed": "BASELINE_TRADE_LEVEL_PNL_RECONCILIATION_FAILED" not in blockers,
        "r_integrity_passed": "R_INTEGRITY_MAX_ABS_TRADE_R_EXCEEDED" not in blockers,
        "next_expanded_sample_retest_required": True,
        "performance_approval_allowed": False,
        "live_readiness_allowed": False,
        "parameter_publish_allowed": False,
        "blocker_summary": decision_blockers,
        "output_files": {k: str(output_dir / v) for k, v in OUTPUT_FILES.items()},
    }
    (output_dir / OUTPUT_FILES["report"]).write_text(json.dumps(report, indent=2), encoding="utf-8")

    if progress:
        for key in [
            "entry_recalibration_forward_status", "entry_recalibration_forward_decision",
            "source_entry_recalibration_decision", "source_selected_entry_recalibration_variant_id",
            "trade_level_record_count", "forward_window_count", "baseline_oos_trade_count",
            "forward_revalidated_trade_count", "baseline_oos_net_pnl_points",
            "forward_revalidated_oos_net_pnl_points", "forward_revalidated_oos_net_pnl_r",
            "forward_oos_pnl_difference_vs_baseline_points", "oos_positive_window_share_percent",
            "stable_disabled_cell_count", "unstable_disabled_cell_count", "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Forward Revalidation for Entry Recalibrated Dynamic Zone Exit")
    parser.add_argument("--entry-input-dir", default="memory/entry_recalibration_dynamic_zone_review")
    parser.add_argument("--output-dir", default="memory/entry_recalibration_forward_revalidation")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_entry_recalibration_forward_revalidation(args.entry_input_dir, args.output_dir, args.overwrite, args.progress)


if __name__ == "__main__":
    main()
