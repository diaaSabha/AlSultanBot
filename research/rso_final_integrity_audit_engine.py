"""CleanFull v0.45.6.11-r9-r10-r1
RSO Final Integrity + Leakage + Time Concentration Audit - Symbol Adjusted Column Fix.

This step does not redesign CMAB or alter trades. It audits the r9-r9 RSO output for:
- PnL reconciliation against the source report.
- Forward-window reconciliation.
- Time / window concentration.
- Top-trade and top-10-trade concentration.
- Rule contribution concentration.
- Leakage-style column and online-order checks.
- Symbol-adjusted diagnostics are preserved as diagnostics, not hidden performance.

Real Data Only / Virtual Trader Only / No Real Money Execution.
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

import numpy as np
import pandas as pd

from research.rso_final_integrity_audit_constants import (
    FINAL_AUDIT_REPORT_FILENAME,
    FORWARD_WINDOWS_FILENAME,
    GOVERNANCE_LOCKS,
    LEAKAGE_COLUMN_AUDIT_FILENAME,
    MAX_ALLOWED_DIRECT_PNL_SELECTION_COLUMNS,
    MAX_FORWARD_RECONCILIATION_DIFF_POINTS,
    MAX_FUTURE_SELECTION_COLUMN_COUNT,
    MAX_MONTE_CARLO_DECISION_FLIP_PERCENT,
    MAX_PNL_RECONCILIATION_DIFF_POINTS,
    MAX_RULE_SELECTION_SHARE_PERCENT,
    MAX_SUSPECT_LEAKAGE_COLUMNS,
    MAX_TOP_10_TRADE_PNL_CONCENTRATION_PERCENT,
    MAX_TOP_RULE_PNL_CONCENTRATION_PERCENT,
    MAX_TOP_TIME_WINDOW_PNL_CONCENTRATION_PERCENT,
    MAX_TOP_TRADE_PNL_CONCENTRATION_PERCENT,
    MIN_MONTE_CARLO_PASS_SHARE_PERCENT,
    MIN_POSITIVE_TIME_WINDOW_SHARE_PERCENT,
    MIN_SELECTED_TRADES,
    MIN_TIME_WINDOWS,
    MONTE_CARLO_FILENAME,
    REQUIRED_SOURCE_DECISION,
    RSO_REPORT_FILENAME,
    RULE_CONTRIBUTION_FILENAME,
    RULE_FITNESS_HISTORY_FILENAME,
    SELECTED_TRADES_FILENAME,
    SELECTION_CONTROL_COLUMNS,
    SUSPECT_SELECTION_TOKENS,
    SYMBOL_ADJUSTED_SELECTED_TRADES_FILENAME,
    TIME_CONCENTRATION_FILENAME,
    TOP_TRADE_CONTRIBUTION_FILENAME,
    VERSION,
)


def _load_json(path: Path) -> Dict[str, object]:
    if not path.exists():
        raise FileNotFoundError(str(path))
    return json.loads(path.read_text(encoding="utf-8"))


def _load_csv(path: Path, required: bool = True) -> pd.DataFrame:
    if not path.exists():
        if required:
            raise FileNotFoundError(str(path))
        return pd.DataFrame()
    return pd.read_csv(path)


def _num(s, default: float = 0.0) -> pd.Series:
    if isinstance(s, pd.Series):
        return pd.to_numeric(s, errors="coerce").fillna(default)
    return pd.Series(default)


def _safe_float(value, default: float = 0.0) -> float:
    try:
        out = float(value)
        if math.isfinite(out):
            return out
    except Exception:
        pass
    return default


def _positive_concentration(values: pd.Series, top_n: int = 1) -> float:
    vals = pd.to_numeric(values, errors="coerce").fillna(0.0).clip(lower=0.0).sort_values(ascending=False)
    total = float(vals.sum())
    if total <= 0:
        return 0.0
    return float(vals.head(top_n).sum() / total * 100.0)


def _detect_time_key(selected: pd.DataFrame) -> Tuple[pd.Series, str]:
    # Prefer actual chronological columns if available. Fall back to deterministic
    # row-order windows because r9-r9 selected trades are already ordered by CMAB
    # opportunity processing.
    candidates = [
        "timestamp", "entry_timestamp", "entry_time", "open_time", "close_time", "datetime", "date", "time"
    ]
    for col in candidates:
        if col in selected.columns:
            dt = pd.to_datetime(selected[col], errors="coerce", utc=True)
            if dt.notna().sum() >= max(10, int(0.5 * len(selected))):
                # Use daily buckets for intraday data; if too few, fall through to row windows.
                key = dt.dt.strftime("%Y-%m-%d")
                if key.nunique(dropna=True) >= MIN_TIME_WINDOWS:
                    return key.fillna("UNKNOWN_TIME"), col
    n = len(selected)
    if n == 0:
        return pd.Series([], dtype="string"), "empty"
    windows = max(MIN_TIME_WINDOWS, min(12, n))
    labels = np.floor(np.arange(n) * windows / max(n, 1)).astype(int) + 1
    return pd.Series([f"ROW_WINDOW_{i:02d}" for i in labels], index=selected.index), "row_order_window"


def _time_concentration(selected: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, object]]:
    df = selected.copy()
    if "selected_rule_pnl_points" not in df.columns:
        df["selected_rule_pnl_points"] = 0.0
    df["selected_rule_pnl_points"] = _num(df["selected_rule_pnl_points"])
    time_key, method = _detect_time_key(df)
    df["_audit_time_window"] = time_key.values
    grouped = df.groupby("_audit_time_window", dropna=False).agg(
        trade_count=("selected_rule_pnl_points", "size"),
        net_pnl_points=("selected_rule_pnl_points", "sum"),
    ).reset_index().rename(columns={"_audit_time_window": "time_window"})
    grouped["positive_pnl_points"] = grouped["net_pnl_points"].clip(lower=0.0)
    total_positive = float(grouped["positive_pnl_points"].sum())
    grouped["positive_pnl_share_percent"] = np.where(
        total_positive > 0,
        grouped["positive_pnl_points"] / total_positive * 100.0,
        0.0,
    )
    grouped = grouped.sort_values("positive_pnl_share_percent", ascending=False).reset_index(drop=True)
    top_pct = float(grouped["positive_pnl_share_percent"].iloc[0]) if not grouped.empty else 0.0
    pos_share = float((grouped["net_pnl_points"] > 0).mean() * 100.0) if not grouped.empty else 0.0
    meta = {
        "time_window_method": method,
        "time_window_count": int(len(grouped)),
        "positive_time_window_share_percent": pos_share,
        "top_time_window": str(grouped["time_window"].iloc[0]) if not grouped.empty else "NONE",
        "top_time_window_pnl_concentration_percent": top_pct,
        "time_concentration_passed": bool(len(grouped) >= MIN_TIME_WINDOWS and pos_share >= MIN_POSITIVE_TIME_WINDOW_SHARE_PERCENT and top_pct <= MAX_TOP_TIME_WINDOW_PNL_CONCENTRATION_PERCENT),
    }
    return grouped, meta


def _trade_contribution(selected: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, object]]:
    df = selected.copy()
    if "selected_rule_pnl_points" not in df.columns:
        df["selected_rule_pnl_points"] = 0.0
    df["selected_rule_pnl_points"] = _num(df["selected_rule_pnl_points"])
    df["_positive_pnl"] = df["selected_rule_pnl_points"].clip(lower=0.0)
    total_pos = float(df["_positive_pnl"].sum())
    order = df.sort_values("_positive_pnl", ascending=False).reset_index(drop=False).rename(columns={"index": "source_row_index"})
    order["positive_pnl_share_percent"] = np.where(total_pos > 0, order["_positive_pnl"] / total_pos * 100.0, 0.0)
    order["cumulative_positive_pnl_share_percent"] = order["positive_pnl_share_percent"].cumsum()
    top_trade_pct = float(order["positive_pnl_share_percent"].iloc[0]) if not order.empty else 0.0
    top_10_pct = float(order["positive_pnl_share_percent"].head(10).sum()) if not order.empty else 0.0
    return order.head(50), {
        "top_trade_pnl_concentration_percent": top_trade_pct,
        "top_10_trade_pnl_concentration_percent": top_10_pct,
        "top_trade_concentration_passed": bool(top_trade_pct <= MAX_TOP_TRADE_PNL_CONCENTRATION_PERCENT and top_10_pct <= MAX_TOP_10_TRADE_PNL_CONCENTRATION_PERCENT),
    }


def _rule_contribution(selected: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, object]]:
    df = selected.copy()
    if "selected_rule" not in df.columns:
        df["selected_rule"] = "UNKNOWN_RULE"
    if "selected_rule_pnl_points" not in df.columns:
        df["selected_rule_pnl_points"] = 0.0
    df["selected_rule_pnl_points"] = _num(df["selected_rule_pnl_points"])
    grouped = df.groupby("selected_rule", dropna=False).agg(
        trade_count=("selected_rule_pnl_points", "size"),
        net_pnl_points=("selected_rule_pnl_points", "sum"),
    ).reset_index()
    grouped["positive_pnl_points"] = grouped["net_pnl_points"].clip(lower=0.0)
    pos_total = float(grouped["positive_pnl_points"].sum())
    grouped["positive_pnl_share_percent"] = np.where(pos_total > 0, grouped["positive_pnl_points"] / pos_total * 100.0, 0.0)
    selected_total = max(len(df), 1)
    grouped["selection_share_percent"] = grouped["trade_count"] / selected_total * 100.0
    grouped = grouped.sort_values("positive_pnl_share_percent", ascending=False).reset_index(drop=True)
    top_rule = str(grouped["selected_rule"].iloc[0]) if not grouped.empty else "NONE"
    top_pnl_pct = float(grouped["positive_pnl_share_percent"].iloc[0]) if not grouped.empty else 0.0
    top_sel_pct = float(grouped["selection_share_percent"].max()) if not grouped.empty else 0.0
    return grouped, {
        "top_rule_by_pnl": top_rule,
        "top_rule_pnl_concentration_percent": top_pnl_pct,
        "top_rule_selection_share_percent_audit": top_sel_pct,
        "rule_contribution_concentration_passed": bool(top_pnl_pct <= MAX_TOP_RULE_PNL_CONCENTRATION_PERCENT and top_sel_pct <= MAX_RULE_SELECTION_SHARE_PERCENT),
    }


def _leakage_column_audit(selected: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    future_selection_count = 0
    direct_pnl_selection_count = 0
    suspect_count = 0
    for col in selected.columns:
        lower = col.lower()
        is_selection_control = col in SELECTION_CONTROL_COLUMNS or lower.startswith("selected_") or lower.startswith("selection_") or lower.startswith("candidate_") or lower.startswith("exploration_")
        suspect_tokens = [tok for tok in SUSPECT_SELECTION_TOKENS if tok in lower]
        is_suspect = bool(suspect_tokens and is_selection_control)
        # selected_rule_pnl_* are post-trade audit columns. They are allowed in
        # the selected-trade artifact but must not be confused with selection
        # control fields. They are still recorded explicitly.
        is_post_trade_pnl = lower.startswith("selected_rule_pnl") or lower in {"pnl_points", "pnl_r"}
        if is_suspect and not is_post_trade_pnl:
            suspect_count += 1
            if "future" in lower or "label" in lower or "outcome" in lower:
                future_selection_count += 1
            if "pnl" in lower or "profit" in lower or "loss" in lower or "realized" in lower:
                direct_pnl_selection_count += 1
        rows.append({
            "column": col,
            "selection_control_like": bool(is_selection_control),
            "post_trade_pnl_column": bool(is_post_trade_pnl),
            "suspect_tokens": ",".join(suspect_tokens),
            "suspect_selection_leakage_column": bool(is_suspect and not is_post_trade_pnl),
        })
    audit_df = pd.DataFrame(rows)
    return audit_df, {
        "leakage_column_audit_created": True,
        "leakage_suspect_column_count": int(suspect_count),
        "future_selection_column_count": int(future_selection_count),
        "direct_pnl_selection_column_count": int(direct_pnl_selection_count),
        "leakage_column_audit_passed": bool(
            suspect_count <= MAX_SUSPECT_LEAKAGE_COLUMNS
            and future_selection_count <= MAX_FUTURE_SELECTION_COLUMN_COUNT
            and direct_pnl_selection_count <= MAX_ALLOWED_DIRECT_PNL_SELECTION_COLUMNS
        ),
    }


def _cmab_online_order_integrity(selected: pd.DataFrame, fitness: pd.DataFrame) -> Dict[str, object]:
    selected_count = int(len(selected))
    if fitness.empty:
        return {
            "cmab_online_order_integrity_passed": False,
            "fitness_history_record_count": 0,
            "fitness_step_monotonic": False,
            "fitness_step_within_selected_count": False,
        }
    step = pd.to_numeric(fitness.get("step", pd.Series(dtype=float)), errors="coerce").dropna()
    monotonic = bool(step.is_monotonic_increasing)
    within = bool(len(step) > 0 and int(step.max()) <= selected_count and int(step.min()) >= 1)
    return {
        "cmab_online_order_integrity_passed": bool(monotonic and within),
        "fitness_history_record_count": int(len(fitness)),
        "fitness_step_monotonic": monotonic,
        "fitness_step_within_selected_count": within,
    }


def _monte_carlo_integrity(mc: pd.DataFrame, source_report: Dict[str, object]) -> Dict[str, object]:
    if mc.empty:
        return {
            "monte_carlo_integrity_passed": False,
            "monte_carlo_run_count_audit": 0,
            "monte_carlo_pass_share_percent_audit": 0.0,
            "monte_carlo_decision_flip_percent_audit": 100.0,
        }
    pass_share = float(pd.to_numeric(mc.get("pass_run", pd.Series(False)), errors="coerce").fillna(0.0).mean() * 100.0)
    flip = float(pd.to_numeric(mc.get("decision_flip_percent", pd.Series(100.0)), errors="coerce").fillna(100.0).mean())
    reported_pass = _safe_float(source_report.get("monte_carlo_noise_pass_share_percent"), pass_share)
    reported_flip = _safe_float(source_report.get("monte_carlo_average_decision_flip_percent"), flip)
    return {
        "monte_carlo_integrity_passed": bool(pass_share >= MIN_MONTE_CARLO_PASS_SHARE_PERCENT and flip <= MAX_MONTE_CARLO_DECISION_FLIP_PERCENT and abs(pass_share - reported_pass) <= 1e-6 and abs(flip - reported_flip) <= 1e-6),
        "monte_carlo_run_count_audit": int(len(mc)),
        "monte_carlo_pass_share_percent_audit": pass_share,
        "monte_carlo_decision_flip_percent_audit": flip,
        "monte_carlo_report_reconciliation_passed": bool(abs(pass_share - reported_pass) <= 1e-6 and abs(flip - reported_flip) <= 1e-6),
    }


def _symbol_adjusted_diagnostic_only(selected: pd.DataFrame, symbol_adjusted: pd.DataFrame, source_report: Dict[str, object]) -> Dict[str, object]:
    # The symbol-adjusted file must exist as a separate diagnostic artifact and
    # must not overwrite the official selected_rule_pnl_points total.
    if symbol_adjusted.empty:
        return {
            "symbol_adjusted_diagnostic_only_passed": False,
            "symbol_adjusted_record_count": 0,
            "official_selected_pnl_unchanged_by_symbol_adjustment": False,
        }
    official_sum = float(_num(selected.get("selected_rule_pnl_points", pd.Series(dtype=float))).sum())
    adjusted_points_candidates = [
        "symbol_adjusted_pnl_points",  # official r9-r9 diagnostic column
        "symbol_adjusted_selected_rule_pnl_points",
        "adjusted_selected_rule_pnl_points",
    ]
    adjusted_col = next((c for c in adjusted_points_candidates if c in symbol_adjusted.columns), None)
    if adjusted_col is None:
        adjusted_col = "selected_rule_pnl_points" if "selected_rule_pnl_points" in symbol_adjusted.columns else None
    adjusted_sum = float(_num(symbol_adjusted[adjusted_col] if adjusted_col else pd.Series(dtype=float)).sum())

    adjusted_r_candidates = ["symbol_adjusted_pnl_r", "symbol_adjusted_selected_rule_pnl_r", "adjusted_selected_rule_pnl_r"]
    adjusted_r_col = next((c for c in adjusted_r_candidates if c in symbol_adjusted.columns), None)
    adjusted_r_sum = float(_num(symbol_adjusted[adjusted_r_col] if adjusted_r_col else pd.Series(dtype=float)).sum())

    reported_official = _safe_float(source_report.get("selected_rule_net_pnl_points"), official_sum)
    reported_adjusted = _safe_float(source_report.get("symbol_adjusted_net_pnl_points"), adjusted_sum)
    reported_adjusted_r = _safe_float(source_report.get("symbol_adjusted_net_pnl_r"), adjusted_r_sum)
    official_ok = abs(official_sum - reported_official) <= MAX_PNL_RECONCILIATION_DIFF_POINTS
    adjusted_ok = abs(adjusted_sum - reported_adjusted) <= max(MAX_PNL_RECONCILIATION_DIFF_POINTS, 1e-5)
    adjusted_r_ok = bool(adjusted_r_col is None or abs(adjusted_r_sum - reported_adjusted_r) <= 1e-6)
    diagnostic_is_separate = bool(adjusted_col is not None and adjusted_col != "selected_rule_pnl_points" and abs(official_sum - adjusted_sum) > 1e-9)
    return {
        "symbol_adjusted_diagnostic_only_passed": bool(official_ok and adjusted_ok and adjusted_r_ok and diagnostic_is_separate),
        "symbol_adjusted_record_count": int(len(symbol_adjusted)),
        "symbol_adjusted_pnl_column_used": adjusted_col or "NONE",
        "symbol_adjusted_pnl_r_column_used": adjusted_r_col or "NONE",
        "symbol_adjusted_diagnostic_separate_from_official": diagnostic_is_separate,
        "official_selected_pnl_unchanged_by_symbol_adjustment": official_ok,
        "symbol_adjusted_report_reconciliation_passed": bool(adjusted_ok and adjusted_r_ok),
        "official_selected_pnl_points_audit": official_sum,
        "symbol_adjusted_pnl_points_audit": adjusted_sum,
        "symbol_adjusted_pnl_r_audit": adjusted_r_sum,
    }


def run_rso_final_integrity_audit(rso_input_dir: str, output_dir: str, overwrite: bool = False, progress: bool = False) -> Dict[str, object]:
    source = Path(rso_input_dir)
    out = Path(output_dir)
    if out.exists() and overwrite:
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)

    source_report = _load_json(source / RSO_REPORT_FILENAME)
    selected = _load_csv(source / SELECTED_TRADES_FILENAME)
    forward = _load_csv(source / FORWARD_WINDOWS_FILENAME, required=False)
    mc = _load_csv(source / MONTE_CARLO_FILENAME, required=False)
    fitness = _load_csv(source / RULE_FITNESS_HISTORY_FILENAME, required=False)
    symbol_adjusted = _load_csv(source / SYMBOL_ADJUSTED_SELECTED_TRADES_FILENAME, required=False)

    if "selected_rule_pnl_points" not in selected.columns:
        selected["selected_rule_pnl_points"] = 0.0
    if "selected_rule_pnl_r" not in selected.columns:
        selected["selected_rule_pnl_r"] = 0.0
    selected["selected_rule_pnl_points"] = _num(selected["selected_rule_pnl_points"])
    selected["selected_rule_pnl_r"] = _num(selected["selected_rule_pnl_r"])

    selected_count = int(len(selected))
    selected_sum_points = float(selected["selected_rule_pnl_points"].sum())
    selected_sum_r = float(selected["selected_rule_pnl_r"].sum())
    source_selected_points = _safe_float(source_report.get("selected_rule_net_pnl_points"), selected_sum_points)
    source_selected_r = _safe_float(source_report.get("selected_rule_net_pnl_r"), selected_sum_r)
    pnl_diff = float(abs(selected_sum_points - source_selected_points))
    pnl_r_diff = float(abs(selected_sum_r - source_selected_r))
    pnl_reconciliation_passed = bool(pnl_diff <= MAX_PNL_RECONCILIATION_DIFF_POINTS and pnl_r_diff <= 1e-6)

    forward_sum = 0.0
    forward_count = 0
    forward_reconciliation_passed = False
    if not forward.empty:
        col = "selected_rule_net_pnl_points" if "selected_rule_net_pnl_points" in forward.columns else "net_pnl_points"
        forward_sum = float(pd.to_numeric(forward.get(col, pd.Series(dtype=float)), errors="coerce").fillna(0.0).sum())
        forward_count = int(len(forward))
        forward_reconciliation_passed = bool(abs(forward_sum - selected_sum_points) <= MAX_FORWARD_RECONCILIATION_DIFF_POINTS)

    time_df, time_meta = _time_concentration(selected)
    top_trades_df, trade_meta = _trade_contribution(selected)
    rule_df, rule_meta = _rule_contribution(selected)
    leakage_df, leakage_meta = _leakage_column_audit(selected)
    online_meta = _cmab_online_order_integrity(selected, fitness)
    mc_meta = _monte_carlo_integrity(mc, source_report)
    symbol_diag_meta = _symbol_adjusted_diagnostic_only(selected, symbol_adjusted, source_report)

    time_df.to_csv(out / TIME_CONCENTRATION_FILENAME, index=False)
    top_trades_df.to_csv(out / TOP_TRADE_CONTRIBUTION_FILENAME, index=False)
    rule_df.to_csv(out / RULE_CONTRIBUTION_FILENAME, index=False)
    leakage_df.to_csv(out / LEAKAGE_COLUMN_AUDIT_FILENAME, index=False)

    blockers: List[str] = []
    if source_report.get("rule_selection_objective_decision") != REQUIRED_SOURCE_DECISION:
        blockers.append("SOURCE_RSO_DECISION_NOT_READY")
    if selected_count < MIN_SELECTED_TRADES:
        blockers.append("SELECTED_TRADE_COUNT_BELOW_MINIMUM")
    if not pnl_reconciliation_passed:
        blockers.append("SELECTED_PNL_RECONCILIATION_FAILED")
    if not forward_reconciliation_passed:
        blockers.append("FORWARD_WINDOW_RECONCILIATION_FAILED")
    if not time_meta["time_concentration_passed"]:
        blockers.append("TIME_CONCENTRATION_AUDIT_FAILED")
    if not trade_meta["top_trade_concentration_passed"]:
        blockers.append("TOP_TRADE_CONCENTRATION_TOO_HIGH")
    if not rule_meta["rule_contribution_concentration_passed"]:
        blockers.append("RULE_CONTRIBUTION_CONCENTRATION_TOO_HIGH")
    if not leakage_meta["leakage_column_audit_passed"]:
        blockers.append("LEAKAGE_COLUMN_AUDIT_FAILED")
    if not online_meta["cmab_online_order_integrity_passed"]:
        blockers.append("CMAB_ONLINE_ORDER_INTEGRITY_FAILED")
    if not mc_meta["monte_carlo_integrity_passed"]:
        blockers.append("MONTE_CARLO_INTEGRITY_FAILED")
    if not symbol_diag_meta["symbol_adjusted_diagnostic_only_passed"]:
        blockers.append("SYMBOL_ADJUSTED_DIAGNOSTIC_ONLY_AUDIT_FAILED")

    decision = "RSO_FINAL_INTEGRITY_LEAKAGE_TIME_AUDIT_READY_FOR_REVIEW" if not blockers else "RSO_FINAL_INTEGRITY_LEAKAGE_TIME_AUDIT_HELD_FOR_REPAIR"
    report: Dict[str, object] = {
        "version": VERSION,
        "rso_final_integrity_status": "RSO_FINAL_INTEGRITY_LEAKAGE_TIME_AUDIT_COMPLETED",
        "rso_final_integrity_decision": decision,
        "source_rso_decision": source_report.get("rule_selection_objective_decision"),
        "source_rso_blocker_count": len(source_report.get("blocker_summary", []) or []),
        "selected_trade_count": selected_count,
        "selected_pnl_sum_points": selected_sum_points,
        "source_selected_rule_net_pnl_points": source_selected_points,
        "selected_pnl_reconciliation_diff_points": pnl_diff,
        "pnl_reconciliation_passed": pnl_reconciliation_passed,
        "selected_pnl_sum_r": selected_sum_r,
        "source_selected_rule_net_pnl_r": source_selected_r,
        "selected_pnl_r_reconciliation_diff": pnl_r_diff,
        "forward_window_count": forward_count,
        "forward_window_pnl_sum_points_audit": forward_sum,
        "forward_window_reconciliation_diff_points": abs(forward_sum - selected_sum_points),
        "forward_window_reconciliation_passed": forward_reconciliation_passed,
        **time_meta,
        **trade_meta,
        **rule_meta,
        **leakage_meta,
        **online_meta,
        **mc_meta,
        **symbol_diag_meta,
        **GOVERNANCE_LOCKS,
        "blocker_summary": blockers,
    }

    (out / FINAL_AUDIT_REPORT_FILENAME).write_text(json.dumps(report, indent=2), encoding="utf-8")
    for k, v in report.items():
        if k in {"version"}:
            continue
        print(f"{k}={v}", flush=True)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rso-input-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_rso_final_integrity_audit(args.rso_input_dir, args.output_dir, overwrite=args.overwrite, progress=args.progress)


if __name__ == "__main__":
    main()
