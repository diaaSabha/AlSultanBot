"""CleanFull v0.45.6.8-r3 Dynamic Zone Exit PnL Integrity + Failure Attribution.

Reads the repaired Professional Dynamic Zone Exit Engine output and performs only
trade-level integrity verification plus failure attribution. It does not optimize,
place orders, call the network, or create real-money execution artifacts.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np
import pandas as pd

from research.dynamic_zone_exit_failure_attribution_constants import (
    CELL_KEYS,
    IMPLEMENTATION_SCOPE,
    LOSS_SEVERITY_R_BINS,
    LOSS_SEVERITY_R_LABELS,
    MAX_REASONABLE_ABS_TRADE_R,
    MAX_R_SIGN_MISMATCH_COUNT,
    MIN_EXPECTED_OHLC_COVERAGE_PERCENT,
    OFFICIAL_PNL_COLUMN,
    OFFICIAL_R_COLUMN,
    OPTIONAL_DYNAMIC_THRESHOLD_FILES,
    OUTPUT_FILES,
    PNL_RECONCILIATION_TOLERANCE_POINTS,
    PROBABILITY_BINS,
    PROBABILITY_LABELS,
    SOURCE_FILES,
    TRADE_KEYS,
    VERSION,
)


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(str(path))
    return pd.read_csv(path)


def _find_optional(root: Path, filename: str) -> Optional[Path]:
    direct = root / filename
    if direct.exists():
        return direct
    matches = sorted(root.rglob(filename))
    if not matches:
        return None
    return sorted(matches, key=lambda p: (p.stat().st_size, str(p)), reverse=True)[0]


def _require_columns(df: pd.DataFrame, columns: Iterable[str], name: str) -> None:
    missing = [col for col in columns if col not in df.columns]
    if missing:
        raise ValueError(f"{name} missing required columns: {missing}")


def _load_source(professional_input_dir: Path) -> Tuple[Dict[str, pd.DataFrame], Dict[str, str], Dict[str, object]]:
    paths: Dict[str, str] = {}
    frames: Dict[str, pd.DataFrame] = {}
    for key, filename in SOURCE_FILES.items():
        path = professional_input_dir / filename
        if key in {"cell_attribution", "ohlc_manifest"} and not path.exists():
            continue
        if key == "report":
            if not path.exists():
                raise FileNotFoundError(str(path))
            paths[key] = str(path)
            report = json.loads(path.read_text(encoding="utf-8"))
        else:
            if not path.exists():
                raise FileNotFoundError(str(path))
            paths[key] = str(path)
            frames[key] = _read_csv(path)
    return frames, paths, report


def _load_dynamic_context(dynamic_input_dir: Optional[Path]) -> pd.DataFrame:
    if dynamic_input_dir is None:
        return pd.DataFrame()
    thresholds_path = _find_optional(dynamic_input_dir, OPTIONAL_DYNAMIC_THRESHOLD_FILES["thresholds"])
    decisions_path = _find_optional(dynamic_input_dir, OPTIONAL_DYNAMIC_THRESHOLD_FILES["decisions"])
    if thresholds_path is None:
        return pd.DataFrame()
    thresholds = _read_csv(thresholds_path)
    if "symbol.1" in thresholds.columns and "symbol" not in thresholds.columns:
        thresholds["symbol"] = thresholds["symbol.1"]
    if "timeframe.1" in thresholds.columns and "timeframe" not in thresholds.columns:
        thresholds["timeframe"] = thresholds["timeframe.1"]
    needed = ["symbol", "timeframe", "timestamp"]
    if any(col not in thresholds.columns for col in needed):
        return pd.DataFrame()
    cols = [c for c in [
        "symbol", "timeframe", "timestamp", "xgb_probability", "final_dynamic_threshold",
        "professional_dynamic_decision", "engine_market_state", "selected_strategy",
        "false_entry_risk_score", "reward_risk_score", "timing_quality_score",
    ] if c in thresholds.columns]
    context = thresholds[cols].copy()
    if decisions_path is not None:
        decisions = _read_csv(decisions_path)
        if "symbol.1" in decisions.columns and "symbol" not in decisions.columns:
            decisions["symbol"] = decisions["symbol.1"]
        if "timeframe.1" in decisions.columns and "timeframe" not in decisions.columns:
            decisions["timeframe"] = decisions["timeframe.1"]
        keep = [c for c in ["symbol", "timeframe", "timestamp", "source_opportunity_pnl_points", "edge_disable_pnl_points"] if c in decisions.columns]
        if len(keep) >= 3:
            context = context.merge(decisions[keep], on=["symbol", "timeframe", "timestamp"], how="left")
    return context


def _normalize_trade_frame(trades: pd.DataFrame) -> pd.DataFrame:
    _require_columns(trades, TRADE_KEYS + [OFFICIAL_PNL_COLUMN, OFFICIAL_R_COLUMN], "professional_exit_rr_virtual_trader_decisions")
    out = trades.copy()
    for col in ["symbol", "timeframe", "engine_market_state", "selected_strategy", "exit_review_action", "position_side"]:
        if col not in out.columns:
            out[col] = "UNKNOWN"
        out[col] = out[col].astype(str)
    out[OFFICIAL_PNL_COLUMN] = pd.to_numeric(out[OFFICIAL_PNL_COLUMN], errors="coerce").fillna(0.0)
    out[OFFICIAL_R_COLUMN] = pd.to_numeric(out[OFFICIAL_R_COLUMN], errors="coerce").fillna(0.0)
    for col in ["entry_price", "exit_price", "initial_risk_points", "risk_floor_points", "bars_held"]:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")
    for flag in ["tp1_closed", "tp2_closed", "risk_floor_applied"]:
        if flag not in out.columns:
            out[flag] = False
        out[flag] = out[flag].astype(str).str.lower().isin(["true", "1", "yes"])
    out["trade_id"] = out["symbol"].astype(str) + "|" + out["timeframe"].astype(str) + "|" + out["entry_timestamp"].astype(str)
    out["is_win"] = out[OFFICIAL_PNL_COLUMN] > 0
    out["is_loss"] = out[OFFICIAL_PNL_COLUMN] < 0
    out["abs_trade_r"] = out[OFFICIAL_R_COLUMN].abs()
    out["r_sign_mismatch"] = ((out[OFFICIAL_PNL_COLUMN] > 0) & (out[OFFICIAL_R_COLUMN] < 0)) | ((out[OFFICIAL_PNL_COLUMN] < 0) & (out[OFFICIAL_R_COLUMN] > 0))
    out["r_overflow_suspect"] = out["abs_trade_r"] > MAX_REASONABLE_ABS_TRADE_R
    out["loss_severity_r_band"] = pd.cut(out[OFFICIAL_R_COLUMN], bins=LOSS_SEVERITY_R_BINS, labels=LOSS_SEVERITY_R_LABELS, include_lowest=True)
    out["tp_progress_bucket"] = np.select(
        [out["tp2_closed"], out["tp1_closed"]],
        ["TP2_REACHED", "TP1_ONLY"],
        default="NO_TP1",
    )
    action = out["exit_review_action"].astype(str)
    out["exit_reason_family"] = np.select(
        [
            action.str.contains("DYNAMIC_STOP_LOSS", regex=False),
            action.str.contains("TIME", regex=False),
            action.str.contains("CHAND", regex=False),
            action.str.contains("FRONT_RUN", regex=False),
            action.str.contains("TP2", regex=False),
            action.str.contains("TP1", regex=False),
        ],
        ["DYNAMIC_STOP_LOSS", "TIME_STOP", "CHANDELIER_RUNNER", "FRONT_RUN", "TP2_STRUCTURAL", "TP1_FREE_RIDE"],
        default="OTHER_EXIT",
    )
    return out


def _attach_dynamic_context(trades: pd.DataFrame, context: pd.DataFrame) -> pd.DataFrame:
    if context.empty or "timestamp" not in context.columns:
        trades["xgb_probability"] = np.nan
        trades["final_dynamic_threshold"] = np.nan
        trades["probability_band"] = "UNKNOWN_PROBABILITY"
        return trades
    ctx = context.copy()
    ctx["timestamp_key"] = ctx["timestamp"].astype(str)
    out = trades.copy()
    out["timestamp_key"] = out["entry_timestamp"].astype(str)
    merge_cols = [c for c in ctx.columns if c not in {"engine_market_state", "selected_strategy"} or c not in out.columns]
    keep = [c for c in merge_cols if c in ctx.columns]
    out = out.merge(ctx[keep].drop_duplicates(["symbol", "timeframe", "timestamp_key"]), on=["symbol", "timeframe", "timestamp_key"], how="left", suffixes=("", "_dynamic"))
    if "xgb_probability" not in out.columns:
        out["xgb_probability"] = np.nan
    if "final_dynamic_threshold" not in out.columns:
        out["final_dynamic_threshold"] = np.nan
    out["xgb_probability"] = pd.to_numeric(out["xgb_probability"], errors="coerce")
    out["final_dynamic_threshold"] = pd.to_numeric(out["final_dynamic_threshold"], errors="coerce")
    out["probability_band"] = pd.cut(out["xgb_probability"], bins=PROBABILITY_BINS, labels=PROBABILITY_LABELS, include_lowest=True).astype(str)
    out.loc[out["xgb_probability"].isna(), "probability_band"] = "UNKNOWN_PROBABILITY"
    return out


def _attribution(df: pd.DataFrame, group_cols: List[str]) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=group_cols + ["trade_count", "net_pnl_points", "net_pnl_r"])
    rows: List[Dict[str, object]] = []
    for keys, g in df.groupby(group_cols, dropna=False):
        if not isinstance(keys, tuple):
            keys = (keys,)
        pnl = g[OFFICIAL_PNL_COLUMN]
        pnl_r = g[OFFICIAL_R_COLUMN]
        losses = g[g[OFFICIAL_PNL_COLUMN] < 0]
        rows.append({
            **dict(zip(group_cols, keys)),
            "trade_count": int(len(g)),
            "win_count": int((pnl > 0).sum()),
            "loss_count": int((pnl < 0).sum()),
            "win_rate_percent": float((pnl > 0).mean() * 100.0) if len(g) else 0.0,
            "net_pnl_points": float(pnl.sum()),
            "net_pnl_r": float(pnl_r.sum()),
            "average_pnl_points": float(pnl.mean()) if len(g) else 0.0,
            "average_pnl_r": float(pnl_r.mean()) if len(g) else 0.0,
            "loss_pnl_points": float(losses[OFFICIAL_PNL_COLUMN].sum()) if len(losses) else 0.0,
            "tp1_reached_count": int(g["tp1_closed"].sum()),
            "tp2_reached_count": int(g["tp2_closed"].sum()),
            "no_tp1_count": int((~g["tp1_closed"]).sum()),
            "dsl_count": int((g["exit_reason_family"] == "DYNAMIC_STOP_LOSS").sum()),
            "time_stop_count": int((g["exit_reason_family"] == "TIME_STOP").sum()),
            "chandelier_count": int((g["exit_reason_family"] == "CHANDELIER_RUNNER").sum()),
        })
    return pd.DataFrame(rows).sort_values(["net_pnl_r", "net_pnl_points"], ascending=True).reset_index(drop=True)


def _make_failure_candidates(cell: pd.DataFrame) -> pd.DataFrame:
    if cell.empty:
        return pd.DataFrame()
    out = cell.copy()
    out["tp1_reach_share_percent"] = np.where(out["trade_count"] > 0, out["tp1_reached_count"] / out["trade_count"] * 100.0, 0.0)
    out["dsl_share_percent"] = np.where(out["trade_count"] > 0, out["dsl_count"] / out["trade_count"] * 100.0, 0.0)
    out["time_stop_share_percent"] = np.where(out["trade_count"] > 0, out["time_stop_count"] / out["trade_count"] * 100.0, 0.0)
    actions = []
    for _, row in out.iterrows():
        reasons = []
        if float(row.get("net_pnl_r", 0.0)) < 0:
            reasons.append("NEGATIVE_R_CELL")
        if float(row.get("tp1_reach_share_percent", 0.0)) < 25.0:
            reasons.append("LOW_TP1_REACH_RATE")
        if float(row.get("dsl_share_percent", 0.0)) > 40.0:
            reasons.append("HIGH_DYNAMIC_STOP_LOSS_SHARE")
        if float(row.get("time_stop_share_percent", 0.0)) > 45.0:
            reasons.append("HIGH_TIME_STOP_SHARE")
        if int(row.get("trade_count", 0)) < 30:
            reasons.append("LOW_SAMPLE_SIZE")
        if not reasons:
            reasons.append("MONITOR_OR_KEEP")
        actions.append("|".join(reasons))
    out["recalibration_reason"] = actions
    out["candidate_action"] = np.select(
        [out["recalibration_reason"].str.contains("NEGATIVE_R_CELL", regex=False) & (out["trade_count"] >= 30), out["trade_count"] < 30],
        ["RECALIBRATE_OR_DISABLE_CELL", "INSUFFICIENT_SAMPLE_MONITOR"],
        default="KEEP_OR_MONITOR",
    )
    return out.sort_values(["candidate_action", "net_pnl_r", "tp1_reach_share_percent"]).reset_index(drop=True)


def _source_manifest(paths: Dict[str, str], frames: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for key, path in paths.items():
        p = Path(path)
        rows.append({
            "source_key": key,
            "path": str(p),
            "exists": p.exists(),
            "row_count": int(len(frames[key])) if key in frames else None,
            "size_bytes": int(p.stat().st_size) if p.exists() else 0,
        })
    return pd.DataFrame(rows)


def run_dynamic_zone_exit_failure_attribution(
    professional_input_dir: str | Path,
    output_dir: str | Path,
    dynamic_input_dir: str | Path | None = None,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, object]:
    professional_input_dir = Path(professional_input_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    dynamic_dir = Path(dynamic_input_dir) if dynamic_input_dir else None

    frames, paths, source_report = _load_source(professional_input_dir)
    trades = _normalize_trade_frame(frames["virtual_trader"])
    dynamic_context = _load_dynamic_context(dynamic_dir)
    trades = _attach_dynamic_context(trades, dynamic_context)

    source_report_pnl = float(source_report.get("exit_rr_virtual_net_pnl_points", 0.0))
    source_report_r = float(source_report.get("exit_rr_virtual_net_pnl_r", 0.0))
    trade_pnl_sum = float(trades[OFFICIAL_PNL_COLUMN].sum())
    trade_r_sum = float(trades[OFFICIAL_R_COLUMN].sum())
    pnl_recon_diff = trade_pnl_sum - source_report_pnl
    r_recon_diff = trade_r_sum - source_report_r

    invalid_r_count = int((~np.isfinite(trades[OFFICIAL_R_COLUMN])).sum())
    r_overflow_count = int(trades["r_overflow_suspect"].sum())
    r_sign_mismatch_count = int(trades["r_sign_mismatch"].sum())
    duplicated_trade_id_count = int(trades["trade_id"].duplicated().sum())
    ohlc_coverage_percent = float(source_report.get("ohlc_entry_coverage_percent", 0.0))

    integrity_blockers: List[str] = []
    if abs(pnl_recon_diff) > PNL_RECONCILIATION_TOLERANCE_POINTS:
        integrity_blockers.append("PNL_RECONCILIATION_FAILED")
    if invalid_r_count:
        integrity_blockers.append("INVALID_R_VALUES_FOUND")
    if r_overflow_count:
        integrity_blockers.append("R_OVERFLOW_SUSPECT_VALUES_FOUND")
    if r_sign_mismatch_count > MAX_R_SIGN_MISMATCH_COUNT:
        integrity_blockers.append("PNL_R_SIGN_MISMATCH_FOUND")
    if duplicated_trade_id_count:
        integrity_blockers.append("DUPLICATED_TRADE_ID_FOUND")
    if ohlc_coverage_percent < MIN_EXPECTED_OHLC_COVERAGE_PERCENT:
        integrity_blockers.append("OHLC_COVERAGE_BELOW_MINIMUM")

    symbol_attr = _attribution(trades, ["symbol"])
    timeframe_attr = _attribution(trades, ["timeframe"])
    state_attr = _attribution(trades, ["engine_market_state"])
    strategy_attr = _attribution(trades, ["selected_strategy"])
    cell_attr = _attribution(trades, CELL_KEYS)
    exit_attr = _attribution(trades, ["exit_reason_family"])
    tp_attr = _attribution(trades, ["tp_progress_bucket"])
    prob_attr = _attribution(trades, ["probability_band"])
    failure_candidates = _make_failure_candidates(cell_attr)

    for df, fname in [
        (trades, OUTPUT_FILES["trade_integrity"]),
        (symbol_attr, OUTPUT_FILES["symbol_attribution"]),
        (timeframe_attr, OUTPUT_FILES["timeframe_attribution"]),
        (state_attr, OUTPUT_FILES["market_state_attribution"]),
        (strategy_attr, OUTPUT_FILES["strategy_attribution"]),
        (cell_attr, OUTPUT_FILES["cell_attribution"]),
        (exit_attr, OUTPUT_FILES["exit_reason_attribution"]),
        (tp_attr, OUTPUT_FILES["tp_progress_attribution"]),
        (prob_attr, OUTPUT_FILES["probability_band_attribution"]),
        (failure_candidates, OUTPUT_FILES["failure_candidates"]),
        (_source_manifest(paths, frames), OUTPUT_FILES["source_file_manifest"]),
    ]:
        df.to_csv(output_dir / fname, index=False)

    negative_cells = int((cell_attr["net_pnl_r"] < 0).sum()) if not cell_attr.empty else 0
    worst_symbol = str(symbol_attr.iloc[0]["symbol"]) if not symbol_attr.empty else "NONE"
    worst_timeframe = str(timeframe_attr.iloc[0]["timeframe"]) if not timeframe_attr.empty else "NONE"
    worst_state = str(state_attr.iloc[0]["engine_market_state"]) if not state_attr.empty else "NONE"
    worst_exit_reason = str(exit_attr.iloc[0]["exit_reason_family"]) if not exit_attr.empty else "NONE"
    no_tp1_pnl_r = float(tp_attr.loc[tp_attr["tp_progress_bucket"].astype(str) == "NO_TP1", "net_pnl_r"].sum()) if not tp_attr.empty else 0.0
    tp1_only_pnl_r = float(tp_attr.loc[tp_attr["tp_progress_bucket"].astype(str) == "TP1_ONLY", "net_pnl_r"].sum()) if not tp_attr.empty else 0.0
    tp2_pnl_r = float(tp_attr.loc[tp_attr["tp_progress_bucket"].astype(str) == "TP2_REACHED", "net_pnl_r"].sum()) if not tp_attr.empty else 0.0

    status = "DYNAMIC_ZONE_EXIT_FAILURE_ATTRIBUTION_COMPLETED"
    if integrity_blockers:
        decision = "DYNAMIC_ZONE_EXIT_FAILURE_ATTRIBUTION_HELD_FOR_PNL_INTEGRITY_REPAIR"
    else:
        decision = "DYNAMIC_ZONE_EXIT_FAILURE_ATTRIBUTION_READY_FOR_ENTRY_RECALIBRATION_REVIEW"

    report = {
        "dynamic_zone_failure_attribution_status": status,
        "dynamic_zone_failure_attribution_decision": decision,
        "version": VERSION,
        "implementation_scope": IMPLEMENTATION_SCOPE,
        "real_data_only": True,
        "virtual_trader_only": True,
        "real_money_execution_enabled": False,
        "real_order_request_created": False,
        "live_trading_enabled": False,
        "source_professional_exit_rr_decision": source_report.get("professional_exit_rr_decision"),
        "source_virtual_trade_count": int(source_report.get("virtual_trade_count", len(trades))),
        "trade_level_record_count": int(len(trades)),
        "official_pnl_column": OFFICIAL_PNL_COLUMN,
        "official_r_column": OFFICIAL_R_COLUMN,
        "trade_level_pnl_sum_points": trade_pnl_sum,
        "source_report_pnl_points": source_report_pnl,
        "pnl_reconciliation_difference_points": pnl_recon_diff,
        "trade_level_pnl_sum_r": trade_r_sum,
        "source_report_pnl_r": source_report_r,
        "r_reconciliation_difference": r_recon_diff,
        "pnl_integrity_passed": not integrity_blockers,
        "invalid_r_count": invalid_r_count,
        "r_overflow_suspect_count": r_overflow_count,
        "pnl_r_sign_mismatch_count": r_sign_mismatch_count,
        "duplicated_trade_id_count": duplicated_trade_id_count,
        "ohlc_entry_coverage_percent": ohlc_coverage_percent,
        "net_pnl_points": trade_pnl_sum,
        "net_pnl_r": trade_r_sum,
        "winning_trade_count": int((trades[OFFICIAL_PNL_COLUMN] > 0).sum()),
        "losing_trade_count": int((trades[OFFICIAL_PNL_COLUMN] < 0).sum()),
        "win_rate_percent": float((trades[OFFICIAL_PNL_COLUMN] > 0).mean() * 100.0) if len(trades) else 0.0,
        "negative_cell_count": negative_cells,
        "worst_symbol": worst_symbol,
        "worst_timeframe": worst_timeframe,
        "worst_market_state": worst_state,
        "worst_exit_reason_family": worst_exit_reason,
        "no_tp1_pnl_r": no_tp1_pnl_r,
        "tp1_only_pnl_r": tp1_only_pnl_r,
        "tp2_reached_pnl_r": tp2_pnl_r,
        "entry_recalibration_required": bool(trade_r_sum < 0.0),
        "failure_candidate_count": int(len(failure_candidates)),
        "disable_or_recalibrate_candidate_count": int((failure_candidates.get("candidate_action", pd.Series(dtype=str)).astype(str) == "RECALIBRATE_OR_DISABLE_CELL").sum()) if not failure_candidates.empty else 0,
        "blocker_summary": sorted(set(integrity_blockers)),
        "finding_summary": [
            "DYNAMIC_ZONE_EXIT_PNL_NEGATIVE_REQUIRES_ENTRY_RECALIBRATION" if trade_pnl_sum < 0 else "DYNAMIC_ZONE_EXIT_PNL_NON_NEGATIVE",
            "TP_PROGRESS_AND_EXIT_REASON_ATTRIBUTION_CREATED",
            "CELL_LEVEL_RECALIBRATION_CANDIDATES_CREATED",
        ],
        "output_files": {key: str(output_dir / value) for key, value in OUTPUT_FILES.items() if key != "report"},
    }
    (output_dir / OUTPUT_FILES["report"]).write_text(json.dumps(report, indent=2), encoding="utf-8")

    if progress:
        for key in [
            "dynamic_zone_failure_attribution_status",
            "dynamic_zone_failure_attribution_decision",
            "trade_level_record_count",
            "pnl_integrity_passed",
            "trade_level_pnl_sum_points",
            "trade_level_pnl_sum_r",
            "pnl_reconciliation_difference_points",
            "invalid_r_count",
            "r_overflow_suspect_count",
            "pnl_r_sign_mismatch_count",
            "net_pnl_points",
            "net_pnl_r",
            "win_rate_percent",
            "negative_cell_count",
            "worst_symbol",
            "worst_timeframe",
            "worst_market_state",
            "worst_exit_reason_family",
            "disable_or_recalibrate_candidate_count",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run CleanFull v0.45.6.8-r3 Dynamic Zone Exit PnL Integrity + Failure Attribution")
    parser.add_argument("--professional-input-dir", required=True)
    parser.add_argument("--dynamic-input-dir", default="memory/professional_dynamic_threshold_engine")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_dynamic_zone_exit_failure_attribution(
        professional_input_dir=args.professional_input_dir,
        dynamic_input_dir=args.dynamic_input_dir,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
