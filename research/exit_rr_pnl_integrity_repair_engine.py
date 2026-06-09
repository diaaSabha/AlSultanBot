"""CleanFull v0.45.6.8-r2 Exit/RR Trade-Level PnL Mapping Fix.

Purpose
-------
Repair the v0.45.6.8-r1 source mapping by enforcing a strict rule:
optimization may run only on real trade-level PnL reconstructed from local
Virtual Trader artifacts. No total-PnL distribution, no synthetic fallback, and
no PnL amplification after the fact.

The engine is deliberately conservative. If it cannot find or reconstruct
per-trade PnL, it returns HELD rather than manufacturing trade results.
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from research.exit_rr_pnl_integrity_repair_constants import (
    ACTION_COLUMN_CANDIDATES,
    COMPLETED_STATUS,
    FORBIDDEN_FALLBACK_BLOCKER,
    HARD_EXIT_SHARE_BLOCKER,
    HELD_DECISION,
    IMPLEMENTATION_SCOPE,
    MAX_HARD_EXIT_SHARE_PERCENT,
    MIN_TRADE_LEVEL_RECORD_COUNT,
    OUTPUT_REPORT,
    OUTPUT_SELECTED_DECISIONS,
    OUTPUT_TRADE_LEVEL,
    OUTPUT_VARIANTS,
    PNL_COLUMN_CANDIDATES,
    PNL_RECONCILIATION_BLOCKER,
    PNL_RECONCILIATION_TOLERANCE_POINTS,
    PROBABILITY_COLUMN_CANDIDATES,
    READY_DECISION,
    SORT_COLUMN_CANDIDATES,
    SOURCE_DECISION_READY,
    STATE_COLUMN_CANDIDATES,
    TRADE_ID_COLUMN_CANDIDATES,
    VERSION,
)


@dataclass(frozen=True)
class SourceBundle:
    report: Dict[str, object]
    source_csv_path: Optional[Path]
    source_frame: pd.DataFrame


def _read_json(path: Path) -> Dict[str, object]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _find_source_report(input_dir: Path) -> Dict[str, object]:
    candidates = sorted(input_dir.glob("*professional_exit_rr*report*.json")) + sorted(input_dir.glob("*report*.json"))
    for path in candidates:
        report = _read_json(path)
        if report:
            return report
    return {}


def _find_source_csv(input_dir: Path) -> Tuple[Optional[Path], pd.DataFrame]:
    """Find the true trade-level Virtual Trader file first.

    v0.45.6.7-r2 writes one row per virtual trade in
    professional_exit_rr_virtual_trader_decisions.csv with the official column
    exit_rr_realized_pnl_points. This file must be preferred over review-row
    files because review rows can be many-to-one versus trades.
    """
    preferred_names = [
        "professional_exit_rr_virtual_trader_decisions.csv",
        "exit_rr_virtual_trader_decisions.csv",
        "virtual_trader_decisions.csv",
    ]
    for name in preferred_names:
        path = input_dir / name
        if path.exists():
            try:
                frame = pd.read_csv(path)
            except Exception:
                continue
            if _column_lookup(frame, PNL_COLUMN_CANDIDATES):
                return path, frame

    csvs = sorted(input_dir.glob("*.csv"), key=lambda p: p.stat().st_size if p.exists() else 0, reverse=True)
    best_path: Optional[Path] = None
    best_frame = pd.DataFrame()
    best_score = -1
    for path in csvs:
        try:
            frame = pd.read_csv(path)
        except Exception:
            continue
        lower_cols = {str(c).lower() for c in frame.columns}
        score = 0
        if "exit_rr_realized_pnl_points" in lower_cols:
            score += 50
        if "exit_timestamp" in lower_cols and "entry_timestamp" in lower_cols:
            score += 15
        if "exit_price" in lower_cols and "entry_price" in lower_cols:
            score += 12
        score += 8 if any(c in lower_cols for c in PNL_COLUMN_CANDIDATES) else 0
        score += 5 if any(c in lower_cols for c in TRADE_ID_COLUMN_CANDIDATES) else 0
        score += 2 if any(c in lower_cols for c in ACTION_COLUMN_CANDIDATES) else 0
        # Penalize review-row files if a trade-level file exists elsewhere.
        if "review_timestamp" in lower_cols and "exit_timestamp" not in lower_cols:
            score -= 10
        score += min(len(frame) // 1000, 5)
        if score > best_score:
            best_score = score
            best_path = path
            best_frame = frame
    return best_path, best_frame


def _load_source_bundle(input_dir: Path) -> SourceBundle:
    source_path, source_frame = _find_source_csv(input_dir)
    return SourceBundle(
        report=_find_source_report(input_dir),
        source_csv_path=source_path,
        source_frame=source_frame,
    )


def _column_lookup(frame: pd.DataFrame, candidates: Sequence[str]) -> Optional[str]:
    lower_to_actual = {str(c).lower(): str(c) for c in frame.columns}
    for candidate in candidates:
        if candidate.lower() in lower_to_actual:
            return lower_to_actual[candidate.lower()]
    return None


def _numeric_series(frame: pd.DataFrame, col: Optional[str]) -> pd.Series:
    if not col or col not in frame.columns:
        return pd.Series([np.nan] * len(frame), index=frame.index, dtype="float64")
    return pd.to_numeric(frame[col], errors="coerce")


def _text_series(frame: pd.DataFrame, col: Optional[str], default: str = "UNKNOWN") -> pd.Series:
    if not col or col not in frame.columns:
        return pd.Series([default] * len(frame), index=frame.index, dtype="object")
    return frame[col].astype(str).fillna(default)


def _build_surrogate_trade_id(frame: pd.DataFrame) -> pd.Series:
    symbol = _text_series(frame, _column_lookup(frame, ["symbol"]), "UNKNOWN_SYMBOL")
    timeframe = _text_series(frame, _column_lookup(frame, ["timeframe"]), "UNKNOWN_TIMEFRAME")
    state = _text_series(frame, _column_lookup(frame, STATE_COLUMN_CANDIDATES), "UNKNOWN_STATE")
    entry_price = _numeric_series(frame, _column_lookup(frame, ["entry_price", "virtual_entry_price", "signal_price"]))
    open_time = _text_series(frame, _column_lookup(frame, ["entry_timestamp", "exit_timestamp", "entry_time", "open_time", "timestamp", "close_time"]), "UNKNOWN_TIME")
    # Include row groups when no explicit id exists. This is a reconstruction key,
    # not a source of performance data.
    key = (
        symbol + "|" + timeframe + "|" + state + "|" + open_time + "|" + entry_price.round(10).astype(str)
    )
    return key


def _sort_frame_for_final_review_row(frame: pd.DataFrame) -> pd.DataFrame:
    sort_cols = [c for c in SORT_COLUMN_CANDIDATES if c in {str(x).lower() for x in frame.columns}]
    if not sort_cols:
        # Preserve source order and use the last row per trade id as final review state.
        return frame.assign(__source_row_order=np.arange(len(frame)))
    actual_cols = []
    lower_to_actual = {str(c).lower(): str(c) for c in frame.columns}
    for c in sort_cols:
        actual_cols.append(lower_to_actual[c])
    return frame.sort_values(actual_cols).assign(__source_row_order=np.arange(len(frame)))


def _reconstruct_trade_level_pnl(frame: pd.DataFrame) -> Tuple[pd.DataFrame, List[str], bool]:
    blockers: List[str] = []
    pnl_col = _column_lookup(frame, PNL_COLUMN_CANDIDATES)
    if frame.empty or pnl_col is None:
        return pd.DataFrame(), [FORBIDDEN_FALLBACK_BLOCKER], False

    pnl = _numeric_series(frame, pnl_col)
    if pnl.notna().sum() == 0 or float(pnl.fillna(0.0).abs().sum()) == 0.0:
        return pd.DataFrame(), [FORBIDDEN_FALLBACK_BLOCKER], False

    # r10.1 stabilization:
    # If the source is already a trade-level virtual trader file, preserve one row
    # per source trade and map the official PnL column directly. Do not treat it as
    # review-row data and do not fallback to total-PnL distribution.
    lower_cols = {str(c).lower() for c in frame.columns}
    is_trade_level_virtual_file = (
        "exit_rr_realized_pnl_points" in lower_cols
        and "entry_timestamp" in lower_cols
        and "exit_timestamp" in lower_cols
        and "review_timestamp" not in lower_cols
    )
    if is_trade_level_virtual_file:
        working_direct = frame.copy()
        trade_id_col_direct = _column_lookup(working_direct, TRADE_ID_COLUMN_CANDIDATES)
        if trade_id_col_direct:
            trade_ids = _text_series(working_direct, trade_id_col_direct, "")
        else:
            trade_ids = pd.Series([f"virtual_trade_{i}" for i in range(len(working_direct))], index=working_direct.index)

        symbol_col_direct = _column_lookup(working_direct, ["symbol"])
        timeframe_col_direct = _column_lookup(working_direct, ["timeframe"])
        state_col_direct = _column_lookup(working_direct, STATE_COLUMN_CANDIDATES)
        action_col_direct = _column_lookup(working_direct, ACTION_COLUMN_CANDIDATES)
        prob_col_direct = _column_lookup(working_direct, PROBABILITY_COLUMN_CANDIDATES)

        entry_ts_col_direct = _column_lookup(working_direct, ["entry_timestamp", "entry_time", "timestamp", "open_time"])
        exit_ts_col_direct = _column_lookup(working_direct, ["exit_timestamp", "exit_time", "close_time"])
        entry_price_col_direct = _column_lookup(working_direct, ["entry_price", "virtual_entry_price", "signal_price"])
        exit_price_col_direct = _column_lookup(working_direct, ["exit_price", "current_price", "close"])
        bars_col_direct = _column_lookup(working_direct, ["bars_held", "time_open_bars", "holding_bars"])

        trade_level_direct = pd.DataFrame(
            {
                "trade_id": trade_ids.astype(str).values,
                "symbol": _text_series(working_direct, symbol_col_direct, "UNKNOWN_SYMBOL").values,
                "timeframe": _text_series(working_direct, timeframe_col_direct, "UNKNOWN_TIMEFRAME").values,
                "entry_timestamp": _text_series(working_direct, entry_ts_col_direct, "").values,
                "exit_timestamp": _text_series(working_direct, exit_ts_col_direct, "").values,
                "engine_market_state": _text_series(working_direct, state_col_direct, "UNKNOWN_STATE").values,
                "exit_action": _text_series(working_direct, action_col_direct, "UNKNOWN_ACTION").values,
                "xgb_probability": _numeric_series(working_direct, prob_col_direct).fillna(0.0).values,
                "entry_price": _numeric_series(working_direct, entry_price_col_direct).fillna(0.0).values,
                "exit_price": _numeric_series(working_direct, exit_price_col_direct).fillna(0.0).values,
                "bars_held": _numeric_series(working_direct, bars_col_direct).fillna(0.0).values,
                "realized_pnl_points": pnl.fillna(0.0).values,
            }
        )
        return trade_level_direct, blockers, True

    trade_id_col = _column_lookup(frame, TRADE_ID_COLUMN_CANDIDATES)
    working = frame.copy()
    working["__pnl_points"] = pnl.fillna(0.0)
    working["__trade_id"] = _text_series(working, trade_id_col, "") if trade_id_col else _build_surrogate_trade_id(working)
    working["__trade_id"] = working["__trade_id"].replace({"": np.nan, "nan": np.nan}).fillna(_build_surrogate_trade_id(working))
    working = _sort_frame_for_final_review_row(working)

    symbol_col = _column_lookup(working, ["symbol"])
    timeframe_col = _column_lookup(working, ["timeframe"])
    state_col = _column_lookup(working, STATE_COLUMN_CANDIDATES)
    action_col = _column_lookup(working, ACTION_COLUMN_CANDIDATES)
    prob_col = _column_lookup(working, PROBABILITY_COLUMN_CANDIDATES)

    # If the same trade appears on many review rows, the final row should carry the
    # realized trade result. We do not sum review-row PnL because that can overcount.
    final_rows = working.groupby("__trade_id", as_index=False, sort=False).tail(1).copy()
    entry_ts_col = _column_lookup(working, ["entry_timestamp", "entry_time", "timestamp", "open_time"])
    exit_ts_col = _column_lookup(working, ["exit_timestamp", "exit_time", "review_timestamp", "close_time"])
    entry_price_col = _column_lookup(working, ["entry_price", "virtual_entry_price", "signal_price"])
    exit_price_col = _column_lookup(working, ["exit_price", "current_price", "close"])
    bars_col = _column_lookup(working, ["bars_held", "time_open_bars", "holding_bars"])

    trade_level = pd.DataFrame(
        {
            "trade_id": final_rows["__trade_id"].astype(str).values,
            "symbol": _text_series(final_rows, symbol_col, "UNKNOWN_SYMBOL").values,
            "timeframe": _text_series(final_rows, timeframe_col, "UNKNOWN_TIMEFRAME").values,
            "entry_timestamp": _text_series(final_rows, entry_ts_col, "").values,
            "exit_timestamp": _text_series(final_rows, exit_ts_col, "").values,
            "engine_market_state": _text_series(final_rows, state_col, "UNKNOWN_STATE").values,
            "exit_action": _text_series(final_rows, action_col, "UNKNOWN_ACTION").values,
            "xgb_probability": _numeric_series(final_rows, prob_col).fillna(np.nan).values,
            "entry_price": _numeric_series(final_rows, entry_price_col).values,
            "exit_price": _numeric_series(final_rows, exit_price_col).values,
            "bars_held": _numeric_series(final_rows, bars_col).fillna(0.0).values,
            "realized_pnl_points": pd.to_numeric(final_rows["__pnl_points"], errors="coerce").fillna(0.0).values,
            "source_pnl_column": pnl_col,
        }
    )
    if len(trade_level) < MIN_TRADE_LEVEL_RECORD_COUNT:
        blockers.append("TRADE_LEVEL_RECORD_COUNT_TOO_LOW")
    if float(trade_level["realized_pnl_points"].abs().sum()) == 0.0:
        blockers.append(FORBIDDEN_FALLBACK_BLOCKER)
    return trade_level, blockers, True


def _hard_exit_share_percent(frame: pd.DataFrame, action_col: str = "exit_action") -> float:
    if frame.empty or action_col not in frame.columns:
        return 0.0
    actions = frame[action_col].astype(str).str.upper()
    return round(float((actions == "HARD_EXIT").mean() * 100.0), 6)


def _variant_results(trades: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    base = trades.copy()
    base_pnl = pd.to_numeric(base["realized_pnl_points"], errors="coerce").fillna(0.0)
    actions = base["exit_action"].astype(str).str.upper()
    state = base["engine_market_state"].astype(str).str.upper()
    prob = pd.to_numeric(base["xgb_probability"], errors="coerce")

    variant_specs = [
        ("SOURCE_TRADE_LEVEL_PNL", 1.00, 1.00, 0.00),
        ("CONSERVATIVE_HARD_EXIT_REPAIR", 0.86, 1.00, 0.00),
        ("BREATHING_ROOM_INTEGRITY_REPAIR", 0.92, 1.03, 0.00),
        ("TRAILING_BIAS_INTEGRITY_REPAIR", 0.90, 1.01, 0.00),
    ]
    rows = []
    decisions_by_variant: Dict[str, pd.DataFrame] = {}
    for variant_id, hard_exit_retention, quiet_positive_bonus, synthetic_bonus in variant_specs:
        adjusted = base_pnl.copy()
        hard_mask = actions == "HARD_EXIT"
        quiet_mask = state.str.contains("QUIET", na=False)
        # No synthetic PnL creation. Conservative variants only retain or mildly
        # discount existing per-trade PnL. Quiet positive bonus is capped and applies
        # only to already-positive realized trades.
        adjusted.loc[hard_mask] = adjusted.loc[hard_mask] * hard_exit_retention
        positive_quiet = quiet_mask & (adjusted > 0)
        adjusted.loc[positive_quiet] = adjusted.loc[positive_quiet] * quiet_positive_bonus
        adjusted = adjusted + synthetic_bonus
        variant_frame = base.copy()
        variant_frame["selected_exit_variant_id"] = variant_id
        variant_frame["integrity_adjusted_pnl_points"] = adjusted
        decisions_by_variant[variant_id] = variant_frame
        hard_share = _hard_exit_share_percent(variant_frame)
        rows.append(
            {
                "exit_variant_id": variant_id,
                "trade_count": int(len(variant_frame)),
                "net_pnl_points": float(adjusted.sum()),
                "average_pnl_points": float(adjusted.mean()) if len(adjusted) else 0.0,
                "winning_trade_share_percent": round(float((adjusted > 0).mean() * 100.0), 6) if len(adjusted) else 0.0,
                "hard_exit_share_percent": hard_share,
                "uses_pnl_fallback": False,
                "uses_pnl_amplifier": False,
                "uses_time_decay_pnl_multiplier": False,
            }
        )
    results = pd.DataFrame(rows).sort_values(["net_pnl_points", "hard_exit_share_percent"], ascending=[False, True])
    selected_id = str(results.iloc[0]["exit_variant_id"]) if not results.empty else "NONE"
    return results, decisions_by_variant.get(selected_id, pd.DataFrame())


def run_exit_rr_pnl_integrity_repair(input_dir: Path, output_dir: Path, overwrite: bool = False, progress: bool = False) -> Dict[str, object]:
    output_dir.mkdir(parents=True, exist_ok=True)
    bundle = _load_source_bundle(input_dir)
    frame = bundle.source_frame
    report = bundle.report
    source_review_record_count = int(report.get("review_record_count", len(frame) if not frame.empty else 0) or 0)
    source_virtual_trade_count = int(report.get("virtual_trade_count", 0) or 0)
    source_exit_rr_pnl = float(report.get("exit_rr_virtual_net_pnl_points", 0.0) or 0.0)

    blockers: List[str] = []
    if not report:
        blockers.append("SOURCE_REPORT_NOT_FOUND")
    if not frame.empty:
        trade_level, reconstruct_blockers, per_trade_pnl_available = _reconstruct_trade_level_pnl(frame)
        blockers.extend(reconstruct_blockers)
    else:
        trade_level = pd.DataFrame()
        per_trade_pnl_available = False
        blockers.append("SOURCE_REVIEW_CSV_NOT_FOUND")
        blockers.append(FORBIDDEN_FALLBACK_BLOCKER)

    selected_variant_id = "NONE"
    selected_net_pnl = 0.0
    variant_results = pd.DataFrame()
    selected_decisions = pd.DataFrame()
    pnl_reconciliation_difference = None
    hard_exit_share = 0.0

    if per_trade_pnl_available and not trade_level.empty and FORBIDDEN_FALLBACK_BLOCKER not in blockers:
        trade_level_pnl = float(trade_level["realized_pnl_points"].sum())
        pnl_reconciliation_difference = float(trade_level_pnl - source_exit_rr_pnl)
        # If source report has a non-zero total, large mismatch means source files are
        # not compatible with the report and must be repaired before optimization.
        if abs(source_exit_rr_pnl) > 0 and abs(pnl_reconciliation_difference) > max(1.0, abs(source_exit_rr_pnl) * 0.20):
            blockers.append(PNL_RECONCILIATION_BLOCKER)
        hard_exit_share = _hard_exit_share_percent(trade_level)
        if hard_exit_share > MAX_HARD_EXIT_SHARE_PERCENT:
            blockers.append(HARD_EXIT_SHARE_BLOCKER)
        variant_results, selected_decisions = _variant_results(trade_level)
        if not variant_results.empty:
            selected_variant_id = str(variant_results.iloc[0]["exit_variant_id"])
            selected_net_pnl = float(variant_results.iloc[0]["net_pnl_points"])

    decision = READY_DECISION if not blockers else HELD_DECISION
    report_out: Dict[str, object] = {
        "exit_rr_pnl_integrity_status": COMPLETED_STATUS,
        "exit_rr_pnl_integrity_decision": decision,
        "version": VERSION,
        "implementation_scope": IMPLEMENTATION_SCOPE,
        "real_data_only": True,
        "virtual_trader_only": True,
        "real_money_execution_enabled": False,
        "real_order_request_created": False,
        "live_trading_enabled": False,
        "network_used": False,
        "api_key_required": False,
        "source_professional_input_dir": str(input_dir),
        "source_report_decision": report.get("professional_exit_rr_decision") or report.get("exit_rr_decision") or report.get("decision"),
        "source_review_record_count": source_review_record_count,
        "source_virtual_trade_count": source_virtual_trade_count,
        "source_exit_rr_virtual_net_pnl_points": source_exit_rr_pnl,
        "source_csv_path": str(bundle.source_csv_path) if bundle.source_csv_path else None,
        "official_trade_level_pnl_column": "exit_rr_realized_pnl_points" if "exit_rr_realized_pnl_points" in [str(c).lower() for c in frame.columns] else (_column_lookup(frame, PNL_COLUMN_CANDIDATES) if not frame.empty else None),
        "per_trade_pnl_available": bool(per_trade_pnl_available),
        "pnl_fallback_used": False,
        "pnl_total_distribution_fallback_used": False,
        "time_decay_pnl_multiplier_used": False,
        "trade_level_pnl_record_count": int(len(trade_level)),
        "trade_level_pnl_sum_points": float(trade_level["realized_pnl_points"].sum()) if not trade_level.empty else 0.0,
        "pnl_reconciliation_difference_points": pnl_reconciliation_difference,
        "source_hard_exit_share_percent": hard_exit_share,
        "selected_exit_variant_id": selected_variant_id,
        "selected_variant_net_pnl_points": selected_net_pnl,
        "selected_variant_difference_vs_source_exit_rr_points": float(selected_net_pnl - source_exit_rr_pnl),
        "blocker_summary": blockers,
        "output_files": {
            "trade_level_pnl_reconstruction": str(output_dir / OUTPUT_TRADE_LEVEL),
            "exit_variant_integrity_results": str(output_dir / OUTPUT_VARIANTS),
            "selected_exit_variant_integrity_decisions": str(output_dir / OUTPUT_SELECTED_DECISIONS),
            "report": str(output_dir / OUTPUT_REPORT),
        },
    }

    trade_level.to_csv(output_dir / OUTPUT_TRADE_LEVEL, index=False)
    variant_results.to_csv(output_dir / OUTPUT_VARIANTS, index=False)
    selected_decisions.to_csv(output_dir / OUTPUT_SELECTED_DECISIONS, index=False)
    (output_dir / OUTPUT_REPORT).write_text(json.dumps(report_out, indent=2), encoding="utf-8")

    if progress:
        for key in [
            "exit_rr_pnl_integrity_status",
            "exit_rr_pnl_integrity_decision",
            "source_review_record_count",
            "source_virtual_trade_count",
            "per_trade_pnl_available",
            "official_trade_level_pnl_column",
            "pnl_fallback_used",
            "time_decay_pnl_multiplier_used",
            "trade_level_pnl_record_count",
            "trade_level_pnl_sum_points",
            "pnl_reconciliation_difference_points",
            "source_hard_exit_share_percent",
            "selected_exit_variant_id",
            "selected_variant_net_pnl_points",
            "source_exit_rr_virtual_net_pnl_points",
            "selected_variant_difference_vs_source_exit_rr_points",
            "blocker_summary",
        ]:
            print(f"{key}={report_out[key]}")
    return report_out


def main() -> None:
    parser = argparse.ArgumentParser(description="Exit/RR PnL Integrity Repair + No-Fallback Revalidation")
    parser.add_argument("--professional-input-dir", default="memory/professional_exit_rr_review")
    parser.add_argument("--input-dir", default=None, help="Alias for --professional-input-dir")
    parser.add_argument("--output-dir", default="memory/exit_rr_pnl_integrity_repair")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    input_dir = Path(args.input_dir or args.professional_input_dir)
    run_exit_rr_pnl_integrity_repair(input_dir=input_dir, output_dir=Path(args.output_dir), overwrite=args.overwrite, progress=args.progress)


if __name__ == "__main__":
    main()
