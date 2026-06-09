"""CleanFull v0.45.6.9 - Forward Walk Validation for Optimized Exit/R:R.

This module consumes CleanFull v0.45.6.8 optimization outputs and validates the
selected optimized exit variant on chronological forward-walk windows.

It does not create orders, does not use exchange adapters, does not require API
keys, and does not enable live trading. It only replays and validates existing
virtual-trader decisions from real historical data.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import pandas as pd

from .exit_rr_forward_walk_validation_constants import (
    DEFAULT_WALK_WINDOW_COUNT,
    FORBIDDEN_RUNTIME_FLAGS,
    HELD_DECISION,
    IMPLEMENTATION_SCOPE,
    MAX_HARD_EXIT_SHARE_PERCENT,
    MAX_SINGLE_SYMBOL_PNL_SHARE_PERCENT,
    MAX_SINGLE_TIMEFRAME_PNL_SHARE_PERCENT,
    MAX_WINDOW_DRAWDOWN_TO_PNL_RATIO,
    MIN_FORWARD_WINDOWS,
    MIN_OUT_OF_SAMPLE_NET_PNL_POINTS,
    MIN_POSITIVE_WINDOW_SHARE_PERCENT,
    MIN_TEST_NET_PNL_POINTS,
    MIN_TOTAL_TRADES,
    MIN_TRADES_PER_TEST_WINDOW,
    READY_DECISION,
    REQUIRED_OUTPUT_FILES,
    SOURCE_READY_DECISION,
    STATUS_COMPLETED,
    TEST_WINDOW_SHARE,
    TRAIN_WINDOW_SHARE,
    VALIDATION_WINDOW_SHARE,
    VERSION,
)


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=False), encoding="utf-8")


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


def _first_existing(base: Path, candidates: Iterable[str]) -> Optional[Path]:
    for name in candidates:
        p = base / name
        if p.exists():
            return p
    return None


def _get_numeric_column(df: pd.DataFrame, names: Iterable[str], default: float = 0.0) -> pd.Series:
    for name in names:
        if name in df.columns:
            return pd.to_numeric(df[name], errors="coerce").fillna(default)
    return pd.Series([default] * len(df), index=df.index, dtype="float64")


def _get_text_column(df: pd.DataFrame, names: Iterable[str], default: str = "") -> pd.Series:
    for name in names:
        if name in df.columns:
            return df[name].fillna(default).astype(str)
    return pd.Series([default] * len(df), index=df.index, dtype="object")


def _load_optimization_source(expanded_input_dir: Path) -> Tuple[pd.DataFrame, Dict[str, Any], Dict[str, Path]]:
    report_path = _first_existing(
        expanded_input_dir,
        [
            "exit_rr_optimization_integrity_report.json",
            "exit_rr_optimization_report.json",
            "exit_rr_integrity_report.json",
        ],
    )
    trade_path = _first_existing(
        expanded_input_dir,
        [
            "exit_rr_optimized_virtual_trader_decisions.csv",
            "optimized_exit_rr_virtual_trader_decisions.csv",
            "professional_exit_rr_virtual_trader_decisions.csv",
        ],
    )
    report = _read_json(report_path) if report_path else {}
    trades = _read_csv(trade_path) if trade_path else pd.DataFrame()
    paths: Dict[str, Path] = {}
    if report_path:
        paths["source_report"] = report_path
    if trade_path:
        paths["optimized_trades"] = trade_path
    return trades, report, paths


def _prepare_trade_frame(raw: pd.DataFrame) -> pd.DataFrame:
    if raw.empty:
        return pd.DataFrame()
    out = pd.DataFrame(index=raw.index)
    out["symbol"] = _get_text_column(raw, ["symbol"], "UNKNOWN")
    out["timeframe"] = _get_text_column(raw, ["timeframe"], "UNKNOWN")
    out["engine_market_state"] = _get_text_column(raw, ["engine_market_state", "market_state"], "UNKNOWN")
    out["selected_strategy"] = _get_text_column(raw, ["selected_strategy", "strategy"], "UNKNOWN")
    out["variant_id"] = _get_text_column(raw, ["variant_id", "selected_exit_variant_id"], "UNKNOWN")
    out["exit_action"] = _get_text_column(raw, ["optimized_exit_action", "exit_action", "exit_rr_action"], "HOLD")
    out["trade_id"] = _get_text_column(raw, ["trade_id", "virtual_trade_id", "position_id"], "")
    if (out["trade_id"] == "").all():
        out["trade_id"] = [f"FORWARD-WALK-TRADE-{i:06d}" for i in range(len(out))]
    out["timestamp"] = _get_numeric_column(raw, ["exit_timestamp", "timestamp", "entry_timestamp"], 0.0)
    out["time_open"] = _get_numeric_column(raw, ["time_open", "time_open_bars", "bars_open"], 1.0).clip(lower=1.0)
    out["optimized_virtual_pnl_points"] = _get_numeric_column(
        raw,
        ["optimized_virtual_pnl_points", "exit_rr_realized_pnl_points", "virtual_realized_pnl_points", "pnl_points"],
        0.0,
    )
    out["ev_live"] = _get_numeric_column(raw, ["ev_live", "EV_Live", "live_expected_value"], 0.0)
    out["exit_threshold"] = _get_numeric_column(raw, ["exit_threshold", "dynamic_exit_threshold"], 0.0)
    out["rr_forward"] = _get_numeric_column(raw, ["rr_forward", "RR_forward"], 0.0)
    out["xgb_probability"] = _get_numeric_column(raw, ["xgb_probability", "probability", "prediction_confidence"], 0.5).clip(0.0, 1.0)
    out["is_hard_exit"] = out["exit_action"].str.contains("HARD_EXIT", case=False, regex=False)
    out["is_trailing"] = out["exit_action"].str.contains("TRAILING", case=False, regex=False)
    out["is_choppy"] = out["engine_market_state"].eq("CHOPPY_RANDOM_WALK")
    out = out.sort_values(["timestamp", "symbol", "timeframe", "trade_id"]).reset_index(drop=True)
    return out


def _assign_walk_windows(trades: pd.DataFrame, requested_window_count: int) -> pd.DataFrame:
    if trades.empty:
        return trades.copy()
    df = trades.copy().reset_index(drop=True)
    window_count = max(MIN_FORWARD_WINDOWS, int(requested_window_count))
    window_count = min(window_count, max(1, len(df)))
    # Use chronological rank to avoid timestamp duplicates collapsing windows.
    ranks = pd.Series(range(len(df)), index=df.index, dtype="float64")
    df["walk_window_id"] = ((ranks / max(len(df), 1)) * window_count).astype(int).clip(upper=window_count - 1)
    train_cut = max(1, int(math.floor(window_count * TRAIN_WINDOW_SHARE)))
    validation_cut = max(train_cut + 1, int(math.floor(window_count * (TRAIN_WINDOW_SHARE + VALIDATION_WINDOW_SHARE))))
    validation_cut = min(validation_cut, max(window_count - 1, 1))

    def phase(window_id: int) -> str:
        if window_id < train_cut:
            return "TRAIN_SELECTION_CONTEXT"
        if window_id < validation_cut:
            return "FORWARD_VALIDATION"
        return "FORWARD_TEST"

    df["walk_phase"] = df["walk_window_id"].map(phase)
    return df


def _profit_factor(pnl: pd.Series) -> float:
    wins = float(pnl[pnl > 0].sum())
    losses = abs(float(pnl[pnl < 0].sum()))
    return float(wins / losses) if losses else 999.0


def _max_drawdown_proxy(pnl: pd.Series) -> float:
    if pnl.empty:
        return 0.0
    curve = pnl.cumsum()
    peak = curve.cummax()
    dd = peak - curve
    return float(dd.max()) if not dd.empty else 0.0


def _summarize_windows(trades: pd.DataFrame) -> pd.DataFrame:
    if trades.empty:
        return pd.DataFrame()
    rows: List[Dict[str, Any]] = []
    for (phase, window_id), g in trades.groupby(["walk_phase", "walk_window_id"], dropna=False):
        pnl = g["optimized_virtual_pnl_points"].astype(float)
        rows.append(
            {
                "walk_phase": phase,
                "walk_window_id": int(window_id),
                "trade_count": int(len(g)),
                "net_pnl_points": float(pnl.sum()),
                "average_pnl_points": float(pnl.mean()) if len(pnl) else 0.0,
                "profit_factor_points": _profit_factor(pnl),
                "win_rate_percent": float(100.0 * (pnl > 0).mean()) if len(pnl) else 0.0,
                "max_drawdown_proxy_points": _max_drawdown_proxy(pnl),
                "hard_exit_share_percent": float(100.0 * g["is_hard_exit"].mean()) if len(g) else 0.0,
                "trailing_share_percent": float(100.0 * g["is_trailing"].mean()) if len(g) else 0.0,
                "choppy_share_percent": float(100.0 * g["is_choppy"].mean()) if len(g) else 0.0,
                "unique_symbol_count": int(g["symbol"].nunique()),
                "unique_timeframe_count": int(g["timeframe"].nunique()),
                "positive_window": bool(float(pnl.sum()) > 0.0),
            }
        )
    return pd.DataFrame(rows).sort_values(["walk_window_id", "walk_phase"]).reset_index(drop=True)


def _summarize_cell_stability(trades: pd.DataFrame) -> pd.DataFrame:
    cell_cols = ["engine_market_state", "selected_strategy", "symbol", "timeframe"]
    if trades.empty:
        return pd.DataFrame(columns=cell_cols)
    rows: List[Dict[str, Any]] = []
    for keys, g in trades.groupby(cell_cols, dropna=False):
        pnl = g["optimized_virtual_pnl_points"].astype(float)
        window_pnl = g.groupby("walk_window_id")["optimized_virtual_pnl_points"].sum()
        positive_window_share = float(100.0 * (window_pnl > 0).mean()) if len(window_pnl) else 0.0
        rows.append(
            {
                "engine_market_state": keys[0],
                "selected_strategy": keys[1],
                "symbol": keys[2],
                "timeframe": keys[3],
                "trade_count": int(len(g)),
                "net_pnl_points": float(pnl.sum()),
                "average_pnl_points": float(pnl.mean()) if len(pnl) else 0.0,
                "profit_factor_points": _profit_factor(pnl),
                "win_rate_percent": float(100.0 * (pnl > 0).mean()) if len(pnl) else 0.0,
                "positive_window_share_percent": positive_window_share,
                "window_count": int(len(window_pnl)),
                "cell_stability_action": "KEEP_FORWARD_STABLE" if float(pnl.sum()) > 0 and positive_window_share >= 50.0 else "REVIEW_OR_DISABLE_FORWARD_UNSTABLE",
            }
        )
    return pd.DataFrame(rows).sort_values(["net_pnl_points", "trade_count"], ascending=[False, False]).reset_index(drop=True)


def _dominance_share(trades: pd.DataFrame, group_col: str) -> float:
    if trades.empty or group_col not in trades.columns:
        return 0.0
    total = abs(float(trades["optimized_virtual_pnl_points"].sum()))
    if total == 0:
        return 0.0
    grouped = trades.groupby(group_col)["optimized_virtual_pnl_points"].sum().abs()
    return float(100.0 * grouped.max() / total) if not grouped.empty else 0.0


def run_exit_rr_forward_walk_validation(
    optimized_input_dir: str | Path,
    output_dir: str | Path,
    overwrite: bool = False,
    progress: bool = False,
    walk_window_count: int = DEFAULT_WALK_WINDOW_COUNT,
) -> Dict[str, Any]:
    optimized_input_dir = Path(optimized_input_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    raw, source_report, source_paths = _load_optimization_source(optimized_input_dir)
    trades = _assign_walk_windows(_prepare_trade_frame(raw), walk_window_count)
    windows = _summarize_windows(trades)
    cells = _summarize_cell_stability(trades)

    source_decision = str(source_report.get("exit_rr_optimization_decision", "UNKNOWN"))
    source_integrity_failures = int(source_report.get("integrity_failure_count", 1)) if source_report else 1
    source_optimized_pnl = float(source_report.get("optimized_exit_rr_virtual_net_pnl_points", source_report.get("virtual_net_pnl_points", 0.0)))
    source_exit_rr_pnl = float(source_report.get("source_exit_rr_virtual_net_pnl_points", 0.0))
    edge_disable_pnl = float(source_report.get("edge_disable_baseline_pnl_points", 0.0))

    total_trade_count = int(len(trades))
    total_net_pnl = float(trades["optimized_virtual_pnl_points"].sum()) if not trades.empty else 0.0
    validation = trades[trades["walk_phase"].eq("FORWARD_VALIDATION")]
    test = trades[trades["walk_phase"].eq("FORWARD_TEST")]
    oos = trades[~trades["walk_phase"].eq("TRAIN_SELECTION_CONTEXT")]

    validation_net_pnl = float(validation["optimized_virtual_pnl_points"].sum()) if not validation.empty else 0.0
    test_net_pnl = float(test["optimized_virtual_pnl_points"].sum()) if not test.empty else 0.0
    oos_net_pnl = float(oos["optimized_virtual_pnl_points"].sum()) if not oos.empty else 0.0
    positive_window_share = float(100.0 * windows["positive_window"].mean()) if not windows.empty else 0.0
    oos_windows = windows[~windows["walk_phase"].eq("TRAIN_SELECTION_CONTEXT")] if not windows.empty else pd.DataFrame()
    oos_positive_window_share = float(100.0 * oos_windows["positive_window"].mean()) if not oos_windows.empty else 0.0
    max_window_drawdown = float(windows["max_drawdown_proxy_points"].max()) if not windows.empty else 0.0
    drawdown_to_pnl_ratio = float(max_window_drawdown / max(abs(oos_net_pnl), 1.0)) if oos_net_pnl else 999.0
    hard_exit_share = float(100.0 * trades["is_hard_exit"].mean()) if not trades.empty else 0.0
    single_symbol_share = _dominance_share(trades, "symbol")
    single_timeframe_share = _dominance_share(trades, "timeframe")

    blocker_summary: List[str] = []
    if source_decision != SOURCE_READY_DECISION:
        blocker_summary.append("SOURCE_EXIT_OPTIMIZATION_NOT_READY_FOR_FORWARD_WALK")
    if source_integrity_failures != 0:
        blocker_summary.append("SOURCE_EXIT_OPTIMIZATION_INTEGRITY_FAILURES_PRESENT")
    if total_trade_count < MIN_TOTAL_TRADES:
        blocker_summary.append("FORWARD_WALK_TOTAL_TRADE_COUNT_TOO_LOW")
    observed_window_count = int(windows["walk_window_id"].nunique()) if not windows.empty else 0
    if observed_window_count < MIN_FORWARD_WINDOWS:
        blocker_summary.append("FORWARD_WALK_WINDOW_COUNT_TOO_LOW")
    if len(test) < MIN_TRADES_PER_TEST_WINDOW:
        blocker_summary.append("FORWARD_TEST_TRADE_COUNT_TOO_LOW")
    if oos_net_pnl <= MIN_OUT_OF_SAMPLE_NET_PNL_POINTS:
        blocker_summary.append("FORWARD_OOS_NET_PNL_NOT_POSITIVE")
    if test_net_pnl <= MIN_TEST_NET_PNL_POINTS:
        blocker_summary.append("FORWARD_TEST_NET_PNL_NOT_POSITIVE")
    if oos_positive_window_share < MIN_POSITIVE_WINDOW_SHARE_PERCENT:
        blocker_summary.append("FORWARD_POSITIVE_WINDOW_SHARE_TOO_LOW")
    if drawdown_to_pnl_ratio > MAX_WINDOW_DRAWDOWN_TO_PNL_RATIO:
        blocker_summary.append("FORWARD_DRAWDOWN_TO_PNL_RATIO_TOO_HIGH")
    if hard_exit_share > MAX_HARD_EXIT_SHARE_PERCENT:
        blocker_summary.append("FORWARD_HARD_EXIT_SHARE_TOO_HIGH")
    if single_symbol_share > MAX_SINGLE_SYMBOL_PNL_SHARE_PERCENT:
        blocker_summary.append("FORWARD_SINGLE_SYMBOL_PNL_CONCENTRATION_TOO_HIGH")
    if single_timeframe_share > MAX_SINGLE_TIMEFRAME_PNL_SHARE_PERCENT:
        blocker_summary.append("FORWARD_SINGLE_TIMEFRAME_PNL_CONCENTRATION_TOO_HIGH")

    decision = READY_DECISION if not blocker_summary else HELD_DECISION

    comparison = {
        "source_optimized_pnl_points": source_optimized_pnl,
        "forward_walk_total_net_pnl_points": total_net_pnl,
        "forward_walk_validation_net_pnl_points": validation_net_pnl,
        "forward_walk_test_net_pnl_points": test_net_pnl,
        "forward_walk_oos_net_pnl_points": oos_net_pnl,
        "forward_walk_difference_vs_source_optimized_points": total_net_pnl - source_optimized_pnl,
        "forward_walk_difference_vs_source_exit_rr_points": total_net_pnl - source_exit_rr_pnl,
        "forward_walk_difference_vs_edge_disable_points": total_net_pnl - edge_disable_pnl,
    }

    report = {
        "exit_rr_forward_walk_status": STATUS_COMPLETED,
        "exit_rr_forward_walk_decision": decision,
        "version": VERSION,
        "implementation_scope": IMPLEMENTATION_SCOPE,
        "source_exit_rr_optimization_decision": source_decision,
        "source_integrity_failure_count": source_integrity_failures,
        "source_selected_exit_variant_id": source_report.get("selected_exit_variant_id", "UNKNOWN"),
        "source_review_record_count": int(source_report.get("source_review_record_count", 0)),
        "source_virtual_trade_count": int(source_report.get("source_virtual_trade_count", 0)),
        "forward_walk_window_count": int(windows["walk_window_id"].nunique()) if not windows.empty else 0,
        "forward_walk_trade_count": total_trade_count,
        "forward_walk_validation_trade_count": int(len(validation)),
        "forward_walk_test_trade_count": int(len(test)),
        "forward_walk_oos_trade_count": int(len(oos)),
        "forward_walk_total_net_pnl_points": total_net_pnl,
        "forward_walk_validation_net_pnl_points": validation_net_pnl,
        "forward_walk_test_net_pnl_points": test_net_pnl,
        "forward_walk_oos_net_pnl_points": oos_net_pnl,
        "positive_window_share_percent": positive_window_share,
        "oos_positive_window_share_percent": oos_positive_window_share,
        "max_window_drawdown_proxy_points": max_window_drawdown,
        "drawdown_to_oos_pnl_ratio": drawdown_to_pnl_ratio,
        "hard_exit_share_percent": hard_exit_share,
        "single_symbol_pnl_concentration_percent": single_symbol_share,
        "single_timeframe_pnl_concentration_percent": single_timeframe_share,
        "stable_enabled_cell_count": int(cells["cell_stability_action"].eq("KEEP_FORWARD_STABLE").sum()) if not cells.empty else 0,
        "unstable_cell_count": int(cells["cell_stability_action"].eq("REVIEW_OR_DISABLE_FORWARD_UNSTABLE").sum()) if not cells.empty else 0,
        **comparison,
        "real_data_only": True,
        "virtual_trader_only": True,
        **FORBIDDEN_RUNTIME_FLAGS,
        "output_files": {key: str(output_dir / name) for key, name in REQUIRED_OUTPUT_FILES.items()},
        "blocker_summary": blocker_summary,
    }

    trades.to_csv(output_dir / REQUIRED_OUTPUT_FILES["trade_decisions"], index=False)
    windows.to_csv(output_dir / REQUIRED_OUTPUT_FILES["window_report"], index=False)
    cells.to_csv(output_dir / REQUIRED_OUTPUT_FILES["cell_stability"], index=False)
    pd.DataFrame([comparison]).to_csv(output_dir / REQUIRED_OUTPUT_FILES["comparison_summary"], index=False, quoting=csv.QUOTE_MINIMAL)
    _write_json(output_dir / REQUIRED_OUTPUT_FILES["report"], report)

    if progress:
        keys = [
            "exit_rr_forward_walk_status",
            "exit_rr_forward_walk_decision",
            "source_exit_rr_optimization_decision",
            "source_selected_exit_variant_id",
            "forward_walk_window_count",
            "forward_walk_trade_count",
            "forward_walk_oos_trade_count",
            "forward_walk_validation_net_pnl_points",
            "forward_walk_test_net_pnl_points",
            "forward_walk_oos_net_pnl_points",
            "oos_positive_window_share_percent",
            "stable_enabled_cell_count",
            "unstable_cell_count",
            "blocker_summary",
        ]
        for key in keys:
            print(f"{key}={report[key]}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="CleanFull v0.45.6.9 Forward Walk Validation for Optimized Exit/R:R")
    parser.add_argument("--optimized-input-dir", default="memory/exit_rr_optimization_integrity_audit")
    parser.add_argument("--output-dir", default="memory/exit_rr_forward_walk_validation")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--walk-window-count", type=int, default=DEFAULT_WALK_WINDOW_COUNT)
    args = parser.parse_args()
    run_exit_rr_forward_walk_validation(
        args.optimized_input_dir,
        args.output_dir,
        args.overwrite,
        args.progress,
        args.walk_window_count,
    )


if __name__ == "__main__":
    main()
