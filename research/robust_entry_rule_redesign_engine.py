"""CleanFull v0.45.6.11-r3 Robust Entry Rule Redesign for Dynamic Zone Exit.

This module redesigns entry rules using interpretable, geometry/confidence based filters,
not PnL-only worst-cell deletion. It reads the corrected Dynamic Zone Exit trade-level
ledger and the Professional Dynamic Threshold records, then evaluates robust entry-rule
variants for forward revalidation.

Safety: Real Data Only, Virtual Trader Only, No Real Money Execution. This module never
creates order requests, never sends orders, never uses API keys, and never uses network.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

import numpy as np
import pandas as pd

from research.robust_entry_rule_redesign_constants import (
    CELL_KEYS,
    CHOPPY_STATES,
    FORWARD_REVALIDATION_REQUIRED,
    IMPLEMENTATION_SCOPE,
    MAX_INITIAL_RISK_ATR_OPTIONS,
    MAX_STRUCTURAL_RR_OPTIONS,
    MEAN_REVERSION_STRATEGIES,
    MIN_DYNAMIC_MARGIN_OPTIONS,
    MIN_IMPROVEMENT_POINTS,
    MIN_TRADE_COUNT,
    MIN_TRADE_RETENTION_SHARE,
    MIN_XGB_PROBABILITY_OPTIONS,
    OUTPUT_FILES,
    PNL_COLUMN,
    PNL_R_COLUMN,
    QUIET_RANGE_STATES,
    REQUIRED_DYNAMIC_FILES,
    REQUIRED_PROFESSIONAL_FILES,
    VERSION,
)


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def _read_json(path: Path) -> Dict[str, object]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _to_datetime_key(series: pd.Series) -> pd.Series:
    parsed = pd.to_datetime(series, errors="coerce", utc=True)
    return parsed.astype(str).replace({"NaT": ""})


def _load_inputs(professional_input_dir: Path, dynamic_input_dir: Path) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, Dict[str, object], List[str]]:
    blockers: List[str] = []
    trades_path = professional_input_dir / REQUIRED_PROFESSIONAL_FILES["trades"]
    report_path = professional_input_dir / REQUIRED_PROFESSIONAL_FILES["report"]
    trades = _read_csv(trades_path)
    report = _read_json(report_path)
    if trades.empty:
        blockers.append("MISSING_DYNAMIC_ZONE_TRADE_LEVEL_FILE")
    if PNL_COLUMN not in trades.columns:
        blockers.append("MISSING_TRADE_LEVEL_PNL_COLUMN")
    if PNL_R_COLUMN not in trades.columns:
        blockers.append("MISSING_TRADE_LEVEL_PNL_R_COLUMN")

    dynamic_decisions = _read_csv(dynamic_input_dir / REQUIRED_DYNAMIC_FILES["decisions"])
    dynamic_thresholds = _read_csv(dynamic_input_dir / REQUIRED_DYNAMIC_FILES["thresholds"])
    if dynamic_decisions.empty and dynamic_thresholds.empty:
        blockers.append("MISSING_DYNAMIC_THRESHOLD_CONTEXT")
    return trades, dynamic_decisions, dynamic_thresholds, report, blockers


def _standardize_dynamic_context(dynamic_decisions: pd.DataFrame, dynamic_thresholds: pd.DataFrame) -> pd.DataFrame:
    frames: List[pd.DataFrame] = []
    for df in [dynamic_thresholds, dynamic_decisions]:
        if df.empty:
            continue
        base = df.copy()
        if "timestamp" not in base.columns and "entry_timestamp" in base.columns:
            base["timestamp"] = base["entry_timestamp"]
        keep = [c for c in [
            "symbol", "timeframe", "timestamp", "engine_market_state", "selected_strategy",
            "xgb_probability", "final_dynamic_threshold", "optimized_confidence_threshold",
            "current_volatility", "price_z_score", "false_entry_risk_score", "reward_risk_score",
            "timing_quality_score", "professional_dynamic_decision"
        ] if c in base.columns]
        if keep:
            frames.append(base[keep].copy())
    if not frames:
        return pd.DataFrame(columns=["symbol", "timeframe", "timestamp_key"])
    ctx = pd.concat(frames, ignore_index=True, sort=False)
    for col in ["symbol", "timeframe", "engine_market_state", "selected_strategy"]:
        if col in ctx.columns:
            ctx[col] = ctx[col].astype(str)
    if "timestamp" in ctx.columns:
        ctx["timestamp_key"] = _to_datetime_key(ctx["timestamp"])
    else:
        ctx["timestamp_key"] = ""
    for col in ["xgb_probability", "final_dynamic_threshold", "optimized_confidence_threshold", "current_volatility", "price_z_score", "false_entry_risk_score", "reward_risk_score", "timing_quality_score"]:
        if col not in ctx.columns:
            ctx[col] = np.nan
        ctx[col] = pd.to_numeric(ctx[col], errors="coerce")
    ctx = ctx.drop_duplicates(subset=["symbol", "timeframe", "timestamp_key"], keep="first")
    return ctx


def _prepare_trade_frame(trades: pd.DataFrame, dynamic_decisions: pd.DataFrame, dynamic_thresholds: pd.DataFrame) -> pd.DataFrame:
    out = trades.copy()
    for col in ["symbol", "timeframe", "engine_market_state", "selected_strategy", "position_side", "exit_review_action", "exit_reason"]:
        if col not in out.columns:
            out[col] = "UNKNOWN"
        out[col] = out[col].astype(str)
    if "entry_timestamp" not in out.columns:
        out["entry_timestamp"] = ""
    out["timestamp_key"] = _to_datetime_key(out["entry_timestamp"])

    ctx = _standardize_dynamic_context(dynamic_decisions, dynamic_thresholds)
    if not ctx.empty:
        merge_cols = ["symbol", "timeframe", "timestamp_key"]
        out = out.merge(ctx, on=merge_cols, how="left", suffixes=("", "_dynamic"))
        # Prefer trade-level state/strategy; fill missing from dynamic only.
        for col in ["engine_market_state", "selected_strategy"]:
            dyn_col = f"{col}_dynamic"
            if dyn_col in out.columns:
                out[col] = out[col].where(out[col].astype(str).str.len() > 0, out[dyn_col])
    for col in [PNL_COLUMN, PNL_R_COLUMN, "entry_price", "exit_price", "atr_at_entry", "initial_risk_points", "tp1_free_ride_target", "tp2_structural_liquidity_target", "stop_loss_price", "bars_held", "xgb_probability", "final_dynamic_threshold", "optimized_confidence_threshold", "current_volatility", "price_z_score", "false_entry_risk_score", "reward_risk_score", "timing_quality_score"]:
        if col not in out.columns:
            out[col] = np.nan
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out[PNL_COLUMN] = out[PNL_COLUMN].fillna(0.0)
    out[PNL_R_COLUMN] = out[PNL_R_COLUMN].fillna(0.0)
    out["xgb_probability"] = out["xgb_probability"].fillna(0.0)
    # Some earlier decision files use optimized confidence threshold as the operational threshold.
    threshold = out["final_dynamic_threshold"].where(out["final_dynamic_threshold"].notna(), out["optimized_confidence_threshold"])
    out["entry_confidence_threshold"] = threshold.fillna(0.0)
    out["dynamic_margin"] = out["xgb_probability"] - out["entry_confidence_threshold"]
    atr = out["atr_at_entry"].replace(0, np.nan).abs()
    risk = out["initial_risk_points"].replace(0, np.nan).abs()
    out["initial_risk_atr"] = (risk / atr).replace([np.inf, -np.inf], np.nan).fillna(999.0)
    out["structural_rr"] = ((out["tp2_structural_liquidity_target"] - out["entry_price"]).abs() / risk).replace([np.inf, -np.inf], np.nan).fillna(999.0)
    out["tp1_rr"] = ((out["tp1_free_ride_target"] - out["entry_price"]).abs() / risk).replace([np.inf, -np.inf], np.nan).fillna(999.0)
    out["is_quiet_range_mean_reversion"] = out["engine_market_state"].isin(QUIET_RANGE_STATES) & out["selected_strategy"].isin(MEAN_REVERSION_STRATEGIES)
    out["is_choppy_state"] = out["engine_market_state"].isin(CHOPPY_STATES)
    out["dsl_exit"] = out["exit_review_action"].astype(str).str.contains("DYNAMIC_STOP_LOSS", regex=False) | out["exit_reason"].astype(str).str.contains("DYNAMIC_STOP_LOSS", regex=False)
    out["tp1_closed"] = out.get("tp1_closed", False).astype(str).str.lower().isin(["true", "1", "yes"])
    out["tp2_closed"] = out.get("tp2_closed", False).astype(str).str.lower().isin(["true", "1", "yes"])
    return out


def _metrics(df: pd.DataFrame, baseline_pnl: float) -> Dict[str, object]:
    if df.empty:
        return {
            "trade_count": 0, "net_pnl_points": 0.0, "net_pnl_r": 0.0, "win_rate_percent": 0.0,
            "trade_retention_share_percent": 0.0, "difference_vs_baseline_points": -baseline_pnl,
            "dsl_exit_share_percent": 0.0, "tp1_reached_share_percent": 0.0, "tp2_reached_share_percent": 0.0,
        }
    pnl = pd.to_numeric(df[PNL_COLUMN], errors="coerce").fillna(0.0)
    pnl_r = pd.to_numeric(df[PNL_R_COLUMN], errors="coerce").fillna(0.0)
    return {
        "trade_count": int(len(df)),
        "net_pnl_points": float(pnl.sum()),
        "net_pnl_r": float(pnl_r.sum()),
        "win_rate_percent": float((pnl > 0).mean() * 100.0),
        "trade_retention_share_percent": 0.0,  # filled by caller
        "difference_vs_baseline_points": float(pnl.sum() - baseline_pnl),
        "dsl_exit_share_percent": float(df["dsl_exit"].mean() * 100.0) if "dsl_exit" in df else 0.0,
        "tp1_reached_share_percent": float(df["tp1_closed"].mean() * 100.0) if "tp1_closed" in df else 0.0,
        "tp2_reached_share_percent": float(df["tp2_closed"].mean() * 100.0) if "tp2_closed" in df else 0.0,
    }


def _apply_variant(df: pd.DataFrame, variant_id: str, params: Dict[str, float]) -> pd.Series:
    keep = pd.Series(True, index=df.index)
    # Universal risk-proxy guard: never evaluate choppy states as entries in this review.
    keep &= ~df["is_choppy_state"]
    if variant_id == "KEEP_BASELINE_NO_CHOPPY_ONLY":
        return keep

    min_prob = float(params.get("min_xgb_probability", 0.0))
    min_margin = float(params.get("min_dynamic_margin", -999.0))
    max_risk_atr = float(params.get("max_initial_risk_atr", 999.0))
    max_struct_rr = float(params.get("max_structural_rr", 999.0))

    keep &= df["xgb_probability"] >= min_prob
    keep &= df["dynamic_margin"] >= min_margin
    keep &= df["initial_risk_atr"] <= max_risk_atr

    if variant_id.startswith("QUIET_RANGE_STRUCTURAL_GUARD"):
        qrmr = df["is_quiet_range_mean_reversion"]
        # Quiet-range MR should have reachable structural target and clear confidence margin.
        quiet_ok = (df["structural_rr"] <= max_struct_rr) & (df["dynamic_margin"] >= min_margin) & (df["xgb_probability"] >= min_prob)
        keep &= (~qrmr) | quiet_ok
    elif variant_id.startswith("STRUCTURAL_RR_GUARD"):
        keep &= df["structural_rr"] <= max_struct_rr
    elif variant_id.startswith("RISK_GEOMETRY_GUARD"):
        keep &= (df["initial_risk_atr"] <= max_risk_atr) & (df["structural_rr"] <= max_struct_rr)
    elif variant_id.startswith("CONFIDENCE_GEOMETRY_GUARD"):
        # Broad general rule, not symbol-specific: require threshold margin + reasonable risk/target geometry.
        keep &= (df["structural_rr"] <= max_struct_rr) & (df["initial_risk_atr"] <= max_risk_atr)
    return keep


def _evaluate_variants(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    baseline_pnl = float(df[PNL_COLUMN].sum()) if not df.empty else 0.0
    total = int(len(df))
    rows: List[Dict[str, object]] = []
    decision_frames: List[pd.DataFrame] = []

    variants: List[Tuple[str, Dict[str, float]]] = [("KEEP_BASELINE_NO_CHOPPY_ONLY", {})]
    for min_prob in MIN_XGB_PROBABILITY_OPTIONS:
        for min_margin in MIN_DYNAMIC_MARGIN_OPTIONS:
            for max_risk_atr in MAX_INITIAL_RISK_ATR_OPTIONS:
                for max_struct_rr in MAX_STRUCTURAL_RR_OPTIONS:
                    variants.append(("CONFIDENCE_GEOMETRY_GUARD", {
                        "min_xgb_probability": min_prob,
                        "min_dynamic_margin": min_margin,
                        "max_initial_risk_atr": max_risk_atr,
                        "max_structural_rr": max_struct_rr,
                    }))
                    variants.append(("QUIET_RANGE_STRUCTURAL_GUARD", {
                        "min_xgb_probability": min_prob,
                        "min_dynamic_margin": min_margin,
                        "max_initial_risk_atr": max_risk_atr,
                        "max_structural_rr": max_struct_rr,
                    }))

    for idx, (family, params) in enumerate(variants):
        keep = _apply_variant(df, family, params)
        selected = df[keep].copy()
        m = _metrics(selected, baseline_pnl)
        m["variant_id"] = f"{family}_{idx:04d}"
        m["variant_family"] = family
        m.update(params)
        m["trade_retention_share_percent"] = float((len(selected) / total) * 100.0) if total else 0.0
        m["eligible_for_forward_review"] = bool(
            m["trade_count"] >= MIN_TRADE_COUNT
            and m["trade_retention_share_percent"] >= MIN_TRADE_RETENTION_SHARE
            and m["difference_vs_baseline_points"] > MIN_IMPROVEMENT_POINTS
        )
        rows.append(m)
        if m["eligible_for_forward_review"]:
            temp = df.copy()
            temp["robust_entry_rule_keep"] = keep.values
            temp["robust_entry_variant_id"] = m["variant_id"]
            temp["robust_entry_variant_family"] = family
            for k, v in params.items():
                temp[k] = v
            decision_frames.append(temp)

    summary = pd.DataFrame(rows)
    if not summary.empty:
        summary = summary.sort_values(["eligible_for_forward_review", "net_pnl_points", "difference_vs_baseline_points", "trade_count"], ascending=[False, False, False, False]).reset_index(drop=True)
    selected_decisions = pd.DataFrame()
    if not summary.empty:
        best_id = str(summary.iloc[0]["variant_id"])
        family = str(summary.iloc[0]["variant_family"])
        params = {k: float(summary.iloc[0].get(k, 0.0) or 0.0) for k in ["min_xgb_probability", "min_dynamic_margin", "max_initial_risk_atr", "max_structural_rr"] if k in summary.columns}
        keep = _apply_variant(df, family, params)
        selected_decisions = df.copy()
        selected_decisions["robust_entry_rule_keep"] = keep.values
        selected_decisions["robust_entry_variant_id"] = best_id
        selected_decisions["robust_entry_variant_family"] = family
        selected_decisions["robust_entry_rule_reason"] = np.where(keep.values, "KEEP_BY_GENERAL_CONFIDENCE_GEOMETRY_RULE", "FILTERED_BY_GENERAL_CONFIDENCE_GEOMETRY_RULE")
    rule_audit = _build_rule_audit(summary)
    return summary, selected_decisions, rule_audit


def _build_rule_audit(summary: pd.DataFrame) -> pd.DataFrame:
    checks = [
        ("NO_SYMBOL_SPECIFIC_DISABLE_RULE", True, "Rule families do not hard-code symbols."),
        ("NO_PNL_ONLY_WORST_CELL_DISABLE", True, "Rules use confidence/risk/structural geometry, not only cell PnL."),
        ("FORWARD_REVALIDATION_REQUIRED", FORWARD_REVALIDATION_REQUIRED, "Selected variant must be forward revalidated before approval."),
        ("NO_REAL_MONEY_EXECUTION", True, "No order creation, no exchange execution."),
    ]
    if summary.empty:
        checks.append(("VARIANT_SWEEP_CREATED", False, "No variants were evaluated."))
    else:
        checks.append(("VARIANT_SWEEP_CREATED", True, f"{len(summary)} variants evaluated."))
        checks.append(("ELIGIBLE_VARIANT_FOUND", bool(summary["eligible_for_forward_review"].any()), "At least one variant improved baseline and retained enough trades."))
    return pd.DataFrame([{"check": c, "passed": bool(p), "detail": d} for c, p, d in checks])


def _attribution(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=CELL_KEYS + ["trade_count", "net_pnl_points", "net_pnl_r", "win_rate_percent", "dsl_exit_share_percent", "tp1_reached_share_percent"])
    rows = []
    for keys, g in df.groupby(CELL_KEYS, dropna=False):
        m = _metrics(g, 0.0)
        rows.append({**dict(zip(CELL_KEYS, keys)), **m})
    return pd.DataFrame(rows).sort_values("net_pnl_points", ascending=True)


def _threshold_bands(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["dynamic_margin_band", "trade_count", "net_pnl_points", "win_rate_percent"])
    out = df.copy()
    bins = [-999, -0.10, -0.05, 0.0, 0.02, 0.04, 0.06, 0.10, 999]
    labels = ["<-10%", "-10:-5%", "-5:0%", "0:2%", "2:4%", "4:6%", "6:10%", ">=10%"]
    out["dynamic_margin_band"] = pd.cut(out["dynamic_margin"], bins=bins, labels=labels, include_lowest=True)
    rows = []
    for band, g in out.groupby("dynamic_margin_band", observed=False):
        m = _metrics(g, 0.0)
        rows.append({"dynamic_margin_band": str(band), **m})
    return pd.DataFrame(rows)


def _forward_plan(selected_row: pd.Series | None) -> pd.DataFrame:
    if selected_row is None:
        return pd.DataFrame([{"forward_revalidation_required": True, "selected_variant_id": "NONE", "reason": "NO_ELIGIBLE_VARIANT"}])
    return pd.DataFrame([{
        "forward_revalidation_required": True,
        "selected_variant_id": selected_row.get("variant_id", "NONE"),
        "selected_variant_family": selected_row.get("variant_family", "NONE"),
        "train_selection_allowed": True,
        "oos_approval_required": True,
        "no_live_trading": True,
        "no_real_money_execution": True,
    }])


def run_robust_entry_rule_redesign(professional_input_dir: str | Path, dynamic_input_dir: str | Path, output_dir: str | Path, overwrite: bool = False, progress: bool = False) -> Dict[str, object]:
    professional_input_dir = Path(professional_input_dir)
    dynamic_input_dir = Path(dynamic_input_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    trades, dynamic_decisions, dynamic_thresholds, source_report, blockers = _load_inputs(professional_input_dir, dynamic_input_dir)
    prepared = _prepare_trade_frame(trades, dynamic_decisions, dynamic_thresholds) if not trades.empty else pd.DataFrame()
    baseline_pnl = float(prepared[PNL_COLUMN].sum()) if not prepared.empty and PNL_COLUMN in prepared.columns else 0.0
    baseline_r = float(prepared[PNL_R_COLUMN].sum()) if not prepared.empty and PNL_R_COLUMN in prepared.columns else 0.0
    pnl_integrity = bool(not prepared.empty and PNL_COLUMN in prepared.columns and abs(baseline_pnl - float(source_report.get("exit_rr_virtual_net_pnl_points", baseline_pnl))) < 1e-6)
    if not pnl_integrity:
        blockers.append("BASELINE_PNL_RECONCILIATION_REVIEW_REQUIRED")

    variant_summary, redesigned_decisions, rule_audit = _evaluate_variants(prepared) if not prepared.empty else (pd.DataFrame(), pd.DataFrame(), _build_rule_audit(pd.DataFrame()))
    attribution = _attribution(prepared)
    bands = _threshold_bands(prepared)

    selected = variant_summary.iloc[0] if not variant_summary.empty else None
    selected_id = str(selected.get("variant_id", "NONE")) if selected is not None else "NONE"
    selected_family = str(selected.get("variant_family", "NONE")) if selected is not None else "NONE"
    selected_pnl = float(selected.get("net_pnl_points", 0.0)) if selected is not None else 0.0
    selected_r = float(selected.get("net_pnl_r", 0.0)) if selected is not None else 0.0
    selected_trades = int(selected.get("trade_count", 0)) if selected is not None else 0
    selected_improvement = float(selected.get("difference_vs_baseline_points", -baseline_pnl)) if selected is not None else -baseline_pnl
    eligible = bool(selected.get("eligible_for_forward_review", False)) if selected is not None else False
    if not eligible:
        blockers.append("NO_ROBUST_ENTRY_RULE_VARIANT_READY_FOR_FORWARD_REVALIDATION")

    forward_plan = _forward_plan(selected)
    for df, key in [
        (variant_summary, "variant_summary"),
        (redesigned_decisions, "redesigned_decisions"),
        (rule_audit, "rule_audit"),
        (attribution, "attribution"),
        (bands, "threshold_bands"),
        (forward_plan, "forward_plan"),
    ]:
        df.to_csv(output_dir / OUTPUT_FILES[key], index=False)

    decision = "ROBUST_ENTRY_RULE_REDESIGN_READY_FOR_FORWARD_REVALIDATION" if not blockers else "ROBUST_ENTRY_RULE_REDESIGN_HELD_FOR_RULE_REVIEW"
    report = {
        "robust_entry_rule_status": "ROBUST_ENTRY_RULE_REDESIGN_COMPLETED",
        "robust_entry_rule_decision": decision,
        "version": VERSION,
        "implementation_scope": IMPLEMENTATION_SCOPE,
        "real_data_only": True,
        "virtual_trader_only": True,
        "real_money_execution_enabled": False,
        "real_order_request_created": False,
        "live_trading_enabled": False,
        "entry_rule_redesign_mode": "GENERAL_CONFIDENCE_GEOMETRY_RULES_NOT_PNL_ONLY_CELL_DISABLE",
        "source_dynamic_zone_decision": source_report.get("professional_exit_rr_decision", "UNKNOWN"),
        "trade_level_record_count": int(len(prepared)),
        "pnl_integrity_passed": pnl_integrity,
        "baseline_net_pnl_points": baseline_pnl,
        "baseline_net_pnl_r": baseline_r,
        "baseline_win_rate_percent": float((prepared[PNL_COLUMN] > 0).mean() * 100.0) if not prepared.empty else 0.0,
        "variant_count": int(len(variant_summary)),
        "eligible_variant_count": int(variant_summary["eligible_for_forward_review"].sum()) if not variant_summary.empty and "eligible_for_forward_review" in variant_summary else 0,
        "selected_robust_entry_variant_id": selected_id,
        "selected_robust_entry_variant_family": selected_family,
        "selected_robust_entry_net_pnl_points": selected_pnl,
        "selected_robust_entry_net_pnl_r": selected_r,
        "selected_robust_entry_difference_vs_baseline_points": selected_improvement,
        "selected_robust_entry_trade_count": selected_trades,
        "selected_robust_entry_trade_retention_share_percent": float(selected.get("trade_retention_share_percent", 0.0)) if selected is not None else 0.0,
        "selected_robust_entry_forward_revalidation_required": True,
        "symbol_specific_disable_used": False,
        "pnl_only_cell_disable_used": False,
        "worst_cell_disable_used": False,
        "blocker_summary": sorted(set(blockers)),
        "output_files": {k: str(output_dir / v) for k, v in OUTPUT_FILES.items() if k != "report"},
    }
    (output_dir / OUTPUT_FILES["report"]).write_text(json.dumps(report, indent=2), encoding="utf-8")
    if progress:
        for key in [
            "robust_entry_rule_status", "robust_entry_rule_decision", "trade_level_record_count", "pnl_integrity_passed",
            "baseline_net_pnl_points", "baseline_net_pnl_r", "baseline_win_rate_percent", "variant_count", "eligible_variant_count",
            "selected_robust_entry_variant_id", "selected_robust_entry_variant_family", "selected_robust_entry_net_pnl_points",
            "selected_robust_entry_net_pnl_r", "selected_robust_entry_difference_vs_baseline_points", "selected_robust_entry_trade_count",
            "selected_robust_entry_forward_revalidation_required", "blocker_summary"
        ]:
            print(f"{key}={report[key]}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run CleanFull v0.45.6.11-r3 Robust Entry Rule Redesign")
    parser.add_argument("--professional-input-dir", required=True)
    parser.add_argument("--dynamic-input-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_robust_entry_rule_redesign(args.professional_input_dir, args.dynamic_input_dir, args.output_dir, overwrite=args.overwrite, progress=args.progress)


if __name__ == "__main__":
    main()
