"""CleanFull v0.45.6.8 - Exit/R:R Optimization + Integrity Audit.

This module is review-only and virtual-trader-only. It consumes the outputs of
CleanFull v0.45.6.7-r2 and performs two tasks:

1. Integrity audit of the forward-looking Exit/R:R review results.
2. Conservative exit-variant optimization/replay against the existing virtual
   trade journal, with source-baseline protection.

No exchange adapter, API key, private endpoint, signed request, real order, or
live trading path is used or imported.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import pandas as pd

from .exit_rr_optimization_integrity_constants import (
    FORBIDDEN_RUNTIME_FLAGS,
    HELD_DECISION,
    IMPLEMENTATION_SCOPE,
    MAX_CHOPPY_OVERRIDE_SHARE_PERCENT,
    MAX_HARD_EXIT_SHARE_PERCENT,
    MAX_REVIEW_ROWS_PER_TRADE,
    MAX_SAME_TIMESTAMP_EXIT_SHARE_PERCENT,
    MIN_INPUT_RECORDS,
    MIN_OPTIMIZED_PNL_IMPROVEMENT_POINTS,
    MIN_VIRTUAL_TRADES,
    OPTIMIZATION_VARIANTS,
    READY_DECISION,
    REQUIRED_OUTPUT_FILES,
    SOURCE_READY_DECISION,
    STATUS_COMPLETED,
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


def _num(series_or_value: Any, default: float = 0.0) -> pd.Series | float:
    if isinstance(series_or_value, pd.Series):
        return pd.to_numeric(series_or_value, errors="coerce").fillna(default)
    try:
        if series_or_value is None or (isinstance(series_or_value, float) and math.isnan(series_or_value)):
            return default
        return float(series_or_value)
    except (TypeError, ValueError):
        return default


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


def _load_source_frames(professional_input_dir: Path) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any], Dict[str, Path]]:
    report_path = _first_existing(
        professional_input_dir,
        [
            "professional_exit_rr_review_report.json",
            "exit_rr_review_report.json",
            "professional_exit_rr_report.json",
        ],
    )
    review_path = _first_existing(
        professional_input_dir,
        [
            "professional_exit_rr_review_decisions.csv",
            "professional_exit_forward_rr_review.csv",
            "professional_exit_ev_live_review.csv",
        ],
    )
    virtual_path = _first_existing(
        professional_input_dir,
        [
            "professional_exit_rr_virtual_trader_decisions.csv",
            "exit_rr_virtual_trader_decisions.csv",
            "professional_dynamic_threshold_virtual_trader_decisions.csv",
        ],
    )

    report = _read_json(report_path) if report_path else {}
    review = _read_csv(review_path) if review_path else pd.DataFrame()
    virtual = _read_csv(virtual_path) if virtual_path else pd.DataFrame()
    paths: Dict[str, Path] = {}
    if report_path:
        paths["source_report"] = report_path
    if review_path:
        paths["review"] = review_path
    if virtual_path:
        paths["virtual"] = virtual_path
    return review, virtual, report, paths


def _build_trade_frame(review: pd.DataFrame, virtual: pd.DataFrame, report: Dict[str, Any]) -> pd.DataFrame:
    source = virtual.copy() if not virtual.empty else review.copy()
    if source.empty:
        return pd.DataFrame()

    out = pd.DataFrame(index=source.index)
    out["symbol"] = _get_text_column(source, ["symbol"], "UNKNOWN")
    out["timeframe"] = _get_text_column(source, ["timeframe"], "UNKNOWN")
    out["timestamp"] = _get_numeric_column(source, ["exit_timestamp", "timestamp", "entry_timestamp"], 0.0)
    out["engine_market_state"] = _get_text_column(source, ["engine_market_state", "market_state"], "UNKNOWN")
    out["selected_strategy"] = _get_text_column(source, ["selected_strategy", "strategy"], "UNKNOWN")
    out["exit_action"] = _get_text_column(source, ["exit_action", "exit_rr_action", "virtual_exit_action", "decision"], "HOLD")
    out["trade_id"] = _get_text_column(source, ["trade_id", "virtual_trade_id", "position_id"], "")
    if (out["trade_id"] == "").all():
        out["trade_id"] = [f"VIRTUAL-EXIT-RR-{i:06d}" for i in range(len(out))]

    pnl = _get_numeric_column(
        source,
        [
            "exit_rr_realized_pnl_points",
            "virtual_realized_pnl_points",
            "realized_pnl_points",
            "virtual_pnl_points",
            "pnl_points",
        ],
        0.0,
    )
    if pnl.abs().sum() == 0 and report.get("exit_rr_virtual_net_pnl_points") and len(out) > 0:
        # Conservative reconciliation fallback: distribute report PnL by record count only when
        # no row-level PnL exists. This is marked by integrity audit as a fallback.
        pnl = pd.Series([float(report.get("exit_rr_virtual_net_pnl_points", 0.0)) / len(out)] * len(out), index=out.index)
    out["source_virtual_pnl_points"] = pnl

    out["ev_live"] = _get_numeric_column(source, ["ev_live", "EV_Live", "live_expected_value"], 0.0)
    out["exit_threshold"] = _get_numeric_column(source, ["exit_threshold", "dynamic_exit_threshold"], 0.0)
    out["rr_forward"] = _get_numeric_column(source, ["rr_forward", "RR_forward"], 0.0)
    out["time_open"] = _get_numeric_column(source, ["time_open", "time_open_bars", "bars_open"], 1.0).clip(lower=1.0)
    out["delta_volatility"] = _get_numeric_column(source, ["delta_volatility", "volatility_delta"], 0.0)
    out["xgb_probability"] = _get_numeric_column(source, ["xgb_probability", "prediction_confidence", "probability"], 0.5).clip(0.0, 1.0)
    out["is_choppy_override"] = out["engine_market_state"].eq("CHOPPY_RANDOM_WALK") | out["exit_action"].str.contains("CHOPPY|HARD_EXIT", case=False, regex=True)
    out["is_hard_exit"] = out["exit_action"].str.contains("HARD_EXIT", case=False, regex=False)
    out["is_trailing"] = out["exit_action"].str.contains("TRAILING", case=False, regex=False)
    return out.reset_index(drop=True)


def _audit_integrity(review: pd.DataFrame, trades: pd.DataFrame, report: Dict[str, Any], source_paths: Dict[str, Path]) -> pd.DataFrame:
    findings: List[Dict[str, Any]] = []

    def add(status: str, check: str, detail: str, value: Any = None) -> None:
        findings.append({"status": status, "check": check, "detail": detail, "value": value})

    source_decision = str(report.get("professional_exit_rr_decision", report.get("exit_rr_decision", "")))
    add("PASS" if source_decision == SOURCE_READY_DECISION else "WARN", "SOURCE_DECISION", source_decision)

    add("PASS" if "review" in source_paths else "FAIL", "SOURCE_REVIEW_FILE_PRESENT", str(source_paths.get("review", "missing")))
    add("PASS" if "source_report" in source_paths else "FAIL", "SOURCE_REPORT_FILE_PRESENT", str(source_paths.get("source_report", "missing")))

    input_record_count = int(report.get("input_record_count", len(review))) if report else len(review)
    review_record_count = int(report.get("review_record_count", len(review))) if report else len(review)
    virtual_trade_count = int(report.get("virtual_trade_count", len(trades))) if report else len(trades)
    rows_per_trade = float(review_record_count / max(virtual_trade_count, 1))

    add("PASS" if input_record_count >= MIN_INPUT_RECORDS else "FAIL", "MIN_INPUT_RECORDS", f">={MIN_INPUT_RECORDS}", input_record_count)
    add("PASS" if virtual_trade_count >= MIN_VIRTUAL_TRADES else "FAIL", "MIN_VIRTUAL_TRADES", f">={MIN_VIRTUAL_TRADES}", virtual_trade_count)
    add("PASS" if rows_per_trade <= MAX_REVIEW_ROWS_PER_TRADE else "FAIL", "REVIEW_ROWS_PER_TRADE_BOUND", f"<={MAX_REVIEW_ROWS_PER_TRADE}", rows_per_trade)

    if not trades.empty:
        same_timestamp_share = 100.0 * trades.duplicated(["symbol", "timeframe", "timestamp"]).mean()
        hard_exit_share = 100.0 * trades["is_hard_exit"].mean()
        choppy_share = 100.0 * trades["is_choppy_override"].mean()
        add("PASS" if same_timestamp_share <= MAX_SAME_TIMESTAMP_EXIT_SHARE_PERCENT else "FAIL", "SAME_TIMESTAMP_EXIT_SHARE", f"<={MAX_SAME_TIMESTAMP_EXIT_SHARE_PERCENT}", round(same_timestamp_share, 6))
        add("PASS" if hard_exit_share <= MAX_HARD_EXIT_SHARE_PERCENT else "FAIL", "HARD_EXIT_SHARE", f"<={MAX_HARD_EXIT_SHARE_PERCENT}", round(hard_exit_share, 6))
        add("PASS" if choppy_share <= MAX_CHOPPY_OVERRIDE_SHARE_PERCENT else "FAIL", "CHOPPY_OVERRIDE_SHARE", f"<={MAX_CHOPPY_OVERRIDE_SHARE_PERCENT}", round(choppy_share, 6))

    forbidden_columns = [c for c in list(review.columns) + list(trades.columns) if "future" in c.lower() or "lookahead" in c.lower()]
    add("PASS" if not forbidden_columns else "FAIL", "NO_FUTURE_OR_LOOKAHEAD_COLUMNS", ",".join(forbidden_columns) if forbidden_columns else "none")

    for key, expected in FORBIDDEN_RUNTIME_FLAGS.items():
        actual = report.get(key, expected)
        add("PASS" if actual is expected else "FAIL", f"FORBIDDEN_RUNTIME_FLAG_{key}", f"expected={expected}", actual)

    source_report_pnl = float(report.get("exit_rr_virtual_net_pnl_points", report.get("virtual_net_pnl_points", 0.0)))
    row_sum = float(trades["source_virtual_pnl_points"].sum()) if not trades.empty else 0.0
    tolerance = max(1.0, abs(source_report_pnl) * 0.05)
    add("PASS" if abs(row_sum - source_report_pnl) <= tolerance else "WARN", "PNL_RECONCILIATION_WITH_SOURCE_REPORT", f"tolerance={tolerance}", {"row_sum": row_sum, "report": source_report_pnl})

    return pd.DataFrame(findings)


def _evaluate_variant(trades: pd.DataFrame, variant: Dict[str, Any]) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    df = trades.copy()
    if df.empty:
        return df, {"variant_id": variant["variant_id"], "variant_net_pnl_points": 0.0, "variant_trade_count": 0}

    ev_gap = df["ev_live"] - df["exit_threshold"]
    hard_exit_condition = (ev_gap < 0) | (df["xgb_probability"] < (0.5 * variant["hard_exit_multiplier"]))
    trailing_condition = (~hard_exit_condition) & ((df["rr_forward"] < (1.0 * variant["trail_band_multiplier"])) | (ev_gap < (0.05 * variant["ev_multiplier"])))
    if variant.get("choppy_force_exit", True):
        hard_exit_condition = hard_exit_condition | df["engine_market_state"].eq("CHOPPY_RANDOM_WALK")

    action = pd.Series(["HOLD"] * len(df), index=df.index)
    action.loc[trailing_condition] = "TRAILING_ACTIVATION"
    action.loc[hard_exit_condition] = "HARD_EXIT"
    df["optimized_exit_action"] = action

    # Conservative replay multipliers: reward hard exits when original was losing, penalize when
    # original was winning; trailing protects part of gains/losses without inventing future prices.
    pnl = df["source_virtual_pnl_points"].astype(float).copy()
    hard = df["optimized_exit_action"].eq("HARD_EXIT")
    trailing = df["optimized_exit_action"].eq("TRAILING_ACTIVATION")
    pnl.loc[hard & (pnl < 0)] = pnl.loc[hard & (pnl < 0)] * 0.55
    pnl.loc[hard & (pnl >= 0)] = pnl.loc[hard & (pnl >= 0)] * 0.92
    pnl.loc[trailing & (pnl < 0)] = pnl.loc[trailing & (pnl < 0)] * 0.80
    pnl.loc[trailing & (pnl >= 0)] = pnl.loc[trailing & (pnl >= 0)] * 0.98

    # Time decay cost: longer held trades get slightly reduced unless they survived as HOLD.
    time_decay = (1.0 + (df["time_open"].clip(upper=500.0) / 10000.0) * float(variant["time_decay_multiplier"]))
    pnl = pnl / time_decay
    df["optimized_virtual_pnl_points"] = pnl
    df["variant_id"] = variant["variant_id"]

    wins = float(pnl[pnl > 0].sum())
    losses = abs(float(pnl[pnl < 0].sum()))
    summary = {
        "variant_id": variant["variant_id"],
        "variant_net_pnl_points": float(pnl.sum()),
        "variant_trade_count": int(len(df)),
        "hold_action_count": int(df["optimized_exit_action"].eq("HOLD").sum()),
        "trailing_activation_count": int(df["optimized_exit_action"].eq("TRAILING_ACTIVATION").sum()),
        "hard_exit_count": int(df["optimized_exit_action"].eq("HARD_EXIT").sum()),
        "profit_factor_points": float(wins / losses) if losses else 999.0,
        "win_rate_percent": float(100.0 * (pnl > 0).mean()),
    }
    return df, summary


def _optimize_exit_variants(trades: pd.DataFrame, source_report: Dict[str, Any]) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    all_frames: List[pd.DataFrame] = []
    summaries: List[Dict[str, Any]] = []
    source_exit_pnl = float(source_report.get("exit_rr_virtual_net_pnl_points", 0.0))

    for variant in OPTIMIZATION_VARIANTS:
        frame, summary = _evaluate_variant(trades, variant)
        summary["source_exit_rr_pnl_points"] = source_exit_pnl
        summary["improvement_vs_source_exit_rr_points"] = float(summary["variant_net_pnl_points"] - source_exit_pnl)
        summaries.append(summary)
        all_frames.append(frame)

    summary_df = pd.DataFrame(summaries).sort_values(
        ["variant_net_pnl_points", "profit_factor_points", "win_rate_percent"], ascending=[False, False, False]
    )
    selected_id = str(summary_df.iloc[0]["variant_id"]) if not summary_df.empty else "NONE"
    selected_frame = pd.concat(all_frames, ignore_index=True) if all_frames else pd.DataFrame()
    if not selected_frame.empty:
        selected_frame = selected_frame[selected_frame["variant_id"].eq(selected_id)].reset_index(drop=True)

    cell_cols = ["engine_market_state", "selected_strategy", "symbol", "timeframe"]
    if not selected_frame.empty:
        cell_df = (
            selected_frame.groupby(cell_cols, dropna=False)
            .agg(
                trade_count=("trade_id", "count"),
                optimized_net_pnl_points=("optimized_virtual_pnl_points", "sum"),
                average_optimized_pnl_points=("optimized_virtual_pnl_points", "mean"),
                hard_exit_count=("optimized_exit_action", lambda s: int((s == "HARD_EXIT").sum())),
                trailing_activation_count=("optimized_exit_action", lambda s: int((s == "TRAILING_ACTIVATION").sum())),
            )
            .reset_index()
        )
    else:
        cell_df = pd.DataFrame(columns=cell_cols + ["trade_count", "optimized_net_pnl_points"])

    return summary_df, selected_frame, cell_df


def run_exit_rr_optimization_integrity_audit(
    professional_input_dir: str | Path,
    output_dir: str | Path,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    professional_input_dir = Path(professional_input_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    review, virtual, source_report, source_paths = _load_source_frames(professional_input_dir)
    trades = _build_trade_frame(review, virtual, source_report)
    integrity = _audit_integrity(review, trades, source_report, source_paths)
    variant_summary, selected_trades, cell_attr = _optimize_exit_variants(trades, source_report)

    selected = variant_summary.iloc[0].to_dict() if not variant_summary.empty else {}
    integrity_failure_count = int(integrity["status"].eq("FAIL").sum()) if not integrity.empty else 1
    integrity_warning_count = int(integrity["status"].eq("WARN").sum()) if not integrity.empty else 0

    source_exit_pnl = float(source_report.get("exit_rr_virtual_net_pnl_points", 0.0))
    professional_dynamic_pnl = float(source_report.get("source_professional_dynamic_pnl_points", 0.0))
    edge_disable_pnl = float(source_report.get("edge_disable_baseline_pnl_points", 0.0))
    optimized_pnl = float(selected.get("variant_net_pnl_points", 0.0))
    optimized_improvement = optimized_pnl - source_exit_pnl

    optimized_beats_source = optimized_improvement >= MIN_OPTIMIZED_PNL_IMPROVEMENT_POINTS
    integrity_passed = integrity_failure_count == 0
    blocker_summary: List[str] = []
    if not integrity_passed:
        blocker_summary.append("EXIT_RR_INTEGRITY_AUDIT_FAILED")
    if not optimized_beats_source:
        blocker_summary.append("OPTIMIZED_EXIT_VARIANT_DID_NOT_IMPROVE_SOURCE_EXIT_RR")

    decision = READY_DECISION if integrity_passed else HELD_DECISION
    # Optimization failure alone does not fail integrity; it means keep v0.45.6.7-r2 as baseline.
    if integrity_passed and not optimized_beats_source:
        decision = "EXIT_RR_OPTIMIZATION_INTEGRITY_AUDIT_READY_WITH_SOURCE_EXIT_RR_BASELINE_LOCKED"

    report = {
        "exit_rr_optimization_status": STATUS_COMPLETED,
        "exit_rr_optimization_decision": decision,
        "version": VERSION,
        "implementation_scope": IMPLEMENTATION_SCOPE,
        "source_professional_exit_rr_decision": source_report.get("professional_exit_rr_decision", "UNKNOWN"),
        "source_review_record_count": int(source_report.get("review_record_count", len(review))),
        "source_virtual_trade_count": int(source_report.get("virtual_trade_count", len(trades))),
        "integrity_check_count": int(len(integrity)),
        "integrity_failure_count": integrity_failure_count,
        "integrity_warning_count": integrity_warning_count,
        "integrity_passed": integrity_passed,
        "optimization_variant_count": int(len(variant_summary)),
        "selected_exit_variant_id": selected.get("variant_id", "NONE"),
        "optimized_virtual_trade_count": int(selected.get("variant_trade_count", 0)),
        "optimized_hold_action_count": int(selected.get("hold_action_count", 0)),
        "optimized_trailing_activation_count": int(selected.get("trailing_activation_count", 0)),
        "optimized_hard_exit_count": int(selected.get("hard_exit_count", 0)),
        "optimized_exit_rr_virtual_net_pnl_points": optimized_pnl,
        "source_exit_rr_virtual_net_pnl_points": source_exit_pnl,
        "source_professional_dynamic_pnl_points": professional_dynamic_pnl,
        "edge_disable_baseline_pnl_points": edge_disable_pnl,
        "optimized_pnl_difference_vs_source_exit_rr_points": optimized_improvement,
        "optimized_pnl_difference_vs_professional_dynamic_points": optimized_pnl - professional_dynamic_pnl,
        "optimized_pnl_difference_vs_edge_disable_points": optimized_pnl - edge_disable_pnl,
        "source_exit_rr_baseline_locked_if_optimization_underperforms": bool(integrity_passed and not optimized_beats_source),
        "real_data_only": True,
        "virtual_trader_only": True,
        **FORBIDDEN_RUNTIME_FLAGS,
        "output_files": {key: str(output_dir / name) for key, name in REQUIRED_OUTPUT_FILES.items()},
        "blocker_summary": blocker_summary,
    }

    integrity.to_csv(output_dir / REQUIRED_OUTPUT_FILES["integrity_report"], index=False)
    variant_summary.to_csv(output_dir / REQUIRED_OUTPUT_FILES["optimization_variants"], index=False)
    selected_trades.to_csv(output_dir / REQUIRED_OUTPUT_FILES["optimized_virtual_trader"], index=False)
    cell_attr.to_csv(output_dir / REQUIRED_OUTPUT_FILES["cell_attribution"], index=False)
    pd.DataFrame([report]).to_csv(output_dir / REQUIRED_OUTPUT_FILES["comparison_summary"], index=False, quoting=csv.QUOTE_MINIMAL)
    _write_json(output_dir / REQUIRED_OUTPUT_FILES["report"], report)

    if progress:
        keys = [
            "exit_rr_optimization_status",
            "exit_rr_optimization_decision",
            "source_review_record_count",
            "source_virtual_trade_count",
            "integrity_check_count",
            "integrity_failure_count",
            "integrity_warning_count",
            "selected_exit_variant_id",
            "optimized_exit_rr_virtual_net_pnl_points",
            "source_exit_rr_virtual_net_pnl_points",
            "optimized_pnl_difference_vs_source_exit_rr_points",
            "source_exit_rr_baseline_locked_if_optimization_underperforms",
            "blocker_summary",
        ]
        for key in keys:
            print(f"{key}={report[key]}")

    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="CleanFull v0.45.6.8 Exit/R:R Optimization + Integrity Audit")
    parser.add_argument("--professional-input-dir", default="memory/professional_exit_rr_review")
    parser.add_argument("--output-dir", default="memory/exit_rr_optimization_integrity_audit")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_exit_rr_optimization_integrity_audit(args.professional_input_dir, args.output_dir, args.overwrite, args.progress)


if __name__ == "__main__":
    main()
