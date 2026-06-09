from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd

from research.strategy_state_edge_attribution_constants import (
    APPROVED,
    BLOCKED_STATES,
    CELL_KEYS,
    DECISION_HELD,
    DECISION_READY_REDESIGN,
    DECISION_READY_REVALIDATION,
    DISABLED,
    IMPLEMENTATION_SCOPE,
    KILL_SWITCH_REJECTED,
    MAX_FALSE_ENTRY_RISK_FOR_KEEP,
    MIN_EXITS_PER_KEEP_CELL,
    MIN_GLOBAL_ENTER_COUNT_FOR_REVALIDATION,
    MIN_PROFIT_FACTOR_FOR_KEEP,
    MIN_RECORDS_PER_CELL,
    MIN_WIN_RATE_FOR_KEEP,
    OUTPUT_FILENAMES,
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



def _ensure_output_dir(output_dir: Path, overwrite: bool) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    if overwrite:
        for name in OUTPUT_FILENAMES.values():
            path = output_dir / name
            if path.exists():
                path.unlink()



def _load_inputs(opportunity_input_dir: Path) -> Dict[str, object]:
    paths = {key: opportunity_input_dir / filename for key, filename in REQUIRED_INPUT_FILES.items()}
    missing = [str(path) for path in paths.values() if not path.exists()]
    if missing:
        raise FileNotFoundError("Missing required strategy-state edge attribution inputs: " + "; ".join(missing))

    report = json.loads(paths["opportunity_report"].read_text(encoding="utf-8"))
    if report.get("opportunity_decision") != SOURCE_READY_DECISION:
        raise RuntimeError(
            "Opportunity scoring report is not ready for strategy-state attribution: "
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
    join_cols = [col for col in ["symbol", "timeframe", "timestamp"] if col in base.columns and col in scores.columns]
    if len(join_cols) == 3:
        score_cols = [
            col for col in [
                "symbol", "timeframe", "timestamp", "close", "setup_quality_score", "entry_quality_score",
                "volatility_quality_score", "liquidity_quality_score", "false_entry_risk_score",
                "reward_risk_score", "timing_quality_score", "opportunity_score", "virtual_size_multiplier",
                "strategy_direction", "engine_market_state", "selected_strategy",
            ] if col in scores.columns
        ]
        base = base.merge(scores[score_cols], on=join_cols, how="left", suffixes=("", "_score"))

    if len(join_cols) == 3 and all(col in virtual.columns for col in join_cols):
        virtual_cols = [
            col for col in [
                "symbol", "timeframe", "timestamp", "virtual_decision", "virtual_realized_pnl_points",
                "virtual_size_multiplier", "virtual_position_open",
            ] if col in virtual.columns
        ]
        base = base.merge(virtual[virtual_cols], on=join_cols, how="left", suffixes=("", "_source_virtual"))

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



def _profit_factor(pnl: pd.Series) -> float:
    gross_win = float(pnl[pnl > 0].sum()) if len(pnl) else 0.0
    gross_loss = float(abs(pnl[pnl < 0].sum())) if len(pnl) else 0.0
    if gross_loss > 0:
        return round(gross_win / gross_loss, 6)
    return 999.0 if gross_win > 0 else 0.0



def _classify_cell(row: Dict[str, object]) -> Dict[str, str]:
    state = str(row.get("engine_market_state", ""))
    approved = int(row.get("approved_opportunity_count", 0))
    exits = int(row.get("virtual_exit_count", 0))
    records = int(row.get("record_count", 0))
    net = float(row.get("net_pnl_points", 0.0))
    pf = float(row.get("profit_factor_points", 0.0))
    win = float(row.get("win_rate_percent", 0.0))
    avg_false = float(row.get("average_false_entry_risk_score", 100.0))

    if state in BLOCKED_STATES:
        return {"cell_action": "DISABLE_KILL_SWITCH_STATE", "disable_reason": "MSE choppy/random-walk kill-switch state"}
    if records < MIN_RECORDS_PER_CELL:
        return {"cell_action": "INSUFFICIENT_DATA_DISABLE", "disable_reason": "cell has too few records for edge validation"}
    if approved <= 0 or exits <= 0:
        return {"cell_action": "DISABLE_NO_EXECUTABLE_EDGE", "disable_reason": "cell has no executable approved virtual opportunities"}
    if exits < MIN_EXITS_PER_KEEP_CELL:
        return {"cell_action": "INSUFFICIENT_TRADES_RECALIBRATE", "disable_reason": "cell has too few virtual exits to trust the edge"}
    if net > 0.0 and pf >= MIN_PROFIT_FACTOR_FOR_KEEP and win >= MIN_WIN_RATE_FOR_KEEP and avg_false <= MAX_FALSE_ENTRY_RISK_FOR_KEEP:
        return {"cell_action": "KEEP_EDGE_CELL", "disable_reason": "cell has positive edge metrics"}
    if net > 0.0:
        return {"cell_action": "KEEP_RECALIBRATE_CELL", "disable_reason": "cell is positive but does not pass all quality gates"}
    return {"cell_action": "DISABLE_NEGATIVE_EDGE_CELL", "disable_reason": "cell produced negative virtual PnL and must be disabled before further threshold work"}



def build_strategy_state_edge_attribution(base: pd.DataFrame) -> pd.DataFrame:
    rows: List[Dict[str, object]] = []
    for keys, group in base.groupby(CELL_KEYS, dropna=False):
        pnl = _numeric(group, "virtual_realized_pnl_points")
        vd = group.get("virtual_decision", pd.Series([""] * len(group))).astype(str)
        approved_mask = group["opportunity_decision"].astype(str).eq(APPROVED)
        exits = vd.eq("OPPORTUNITY_VIRTUAL_EXIT")
        trade_pnl = pnl[exits]
        win_count = int((trade_pnl > 0).sum())
        loss_count = int((trade_pnl < 0).sum())
        row: Dict[str, object] = {
            "engine_market_state": keys[0],
            "selected_strategy": keys[1],
            "symbol": keys[2],
            "timeframe": keys[3],
            "record_count": int(len(group)),
            "approved_opportunity_count": int(approved_mask.sum()),
            "virtual_enter_count": int(vd.eq("OPPORTUNITY_VIRTUAL_ENTER").sum()),
            "virtual_exit_count": int(exits.sum()),
            "virtual_skip_count": int(vd.eq("OPPORTUNITY_VIRTUAL_SKIP").sum()),
            "win_count": win_count,
            "loss_count": loss_count,
            "win_rate_percent": round(float(win_count / max(1, win_count + loss_count) * 100.0), 6),
            "net_pnl_points": round(float(trade_pnl.sum()), 10),
            "all_row_net_pnl_points": round(float(pnl.sum()), 10),
            "gross_win_points": round(float(trade_pnl[trade_pnl > 0].sum()), 10),
            "gross_loss_points": round(float(abs(trade_pnl[trade_pnl < 0].sum())), 10),
            "profit_factor_points": _profit_factor(trade_pnl),
            "average_opportunity_score": round(float(_numeric(group, "opportunity_score").mean()), 6),
            "average_false_entry_risk_score": round(float(_numeric(group, "false_entry_risk_score", 100.0).mean()), 6),
            "average_reward_risk_score": round(float(_numeric(group, "reward_risk_score").mean()), 6),
            "average_timing_quality_score": round(float(_numeric(group, "timing_quality_score").mean()), 6),
        }
        row.update(_classify_cell(row))
        rows.append(row)
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values(CELL_KEYS).reset_index(drop=True)



def _score_band(value: float) -> str:
    v = float(value)
    if v < 50:
        return "0-50"
    if v >= 90:
        return "90+"
    low = int(v // 5 * 5)
    high = low + 5
    return f"{low}-{high}"



def build_score_band_cell_attribution(base: pd.DataFrame) -> pd.DataFrame:
    working = base.copy()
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
            "record_count": int(len(group)),
            "approved_opportunity_count": int(group["opportunity_decision"].astype(str).eq(APPROVED).sum()),
            "virtual_exit_count": int(vd.eq("OPPORTUNITY_VIRTUAL_EXIT").sum()),
            "net_pnl_points": round(float(trade_pnl.sum()), 10),
            "profit_factor_points": _profit_factor(trade_pnl),
            "average_false_entry_risk_score": round(float(_numeric(group, "false_entry_risk_score", 100.0).mean()), 6),
            "average_reward_risk_score": round(float(_numeric(group, "reward_risk_score").mean()), 6),
        })
    return pd.DataFrame(rows)



def build_disable_matrix(attribution: pd.DataFrame) -> pd.DataFrame:
    if attribution.empty:
        return pd.DataFrame(columns=CELL_KEYS + ["cell_enabled", "cell_action", "disable_reason"])
    matrix = attribution[CELL_KEYS + [
        "record_count", "approved_opportunity_count", "virtual_exit_count", "net_pnl_points",
        "profit_factor_points", "win_rate_percent", "average_false_entry_risk_score", "cell_action", "disable_reason",
    ]].copy()
    matrix["cell_enabled"] = matrix["cell_action"].astype(str).isin({"KEEP_EDGE_CELL", "KEEP_RECALIBRATE_CELL"})
    return matrix



def apply_disable_matrix(base: pd.DataFrame, matrix: pd.DataFrame) -> pd.DataFrame:
    out = base.copy()
    join_cols = CELL_KEYS
    matrix_cols = join_cols + ["cell_enabled", "cell_action", "disable_reason"]
    out = out.merge(matrix[matrix_cols], on=join_cols, how="left")
    out["cell_enabled"] = out["cell_enabled"].fillna(False).astype(bool)
    out["cell_action"] = out["cell_action"].fillna("NO_MATRIX_DISABLE")
    out["disable_reason"] = out["disable_reason"].fillna("no edge attribution matrix for cell")
    original_decision = out["opportunity_decision"].astype(str)
    is_selector_rejected = original_decision.eq(SELECTOR_REJECTED)
    is_kill = original_decision.eq(KILL_SWITCH_REJECTED) | out["engine_market_state"].astype(str).isin(BLOCKED_STATES)
    is_approved = original_decision.eq(APPROVED)
    should_disable = is_approved & ~out["cell_enabled"] & ~is_kill
    out["pre_disable_opportunity_decision"] = original_decision
    out.loc[should_disable, "opportunity_decision"] = DISABLED
    out.loc[is_kill, "opportunity_decision"] = KILL_SWITCH_REJECTED
    out.loc[is_selector_rejected, "opportunity_decision"] = SELECTOR_REJECTED
    out["strategy_state_disable_reason"] = np.where(should_disable, out["disable_reason"], "cell remained enabled or was rejected upstream")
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



def run_strategy_state_edge_attribution(opportunity_input_dir: Path, output_dir: Path, overwrite: bool, progress: bool) -> Dict[str, object]:
    _ensure_output_dir(output_dir, overwrite)
    inputs = _load_inputs(opportunity_input_dir)
    source_report = inputs["report"]
    base = _prepare_base(inputs["scores"], inputs["decisions"], inputs["virtual"])
    attribution = build_strategy_state_edge_attribution(base)
    score_band_attribution = build_score_band_cell_attribution(base)
    matrix = build_disable_matrix(attribution)
    decisions = apply_disable_matrix(base, matrix)
    virtual = run_intraday_opportunity_virtual_trader(decisions)
    metrics = _virtual_metrics(virtual)

    enabled_cell_count = int(matrix["cell_enabled"].sum()) if not matrix.empty else 0
    disabled_cell_count = int((~matrix["cell_enabled"]).sum()) if not matrix.empty else 0
    negative_edge_cell_count = int(matrix["cell_action"].astype(str).eq("DISABLE_NEGATIVE_EDGE_CELL").sum()) if not matrix.empty else 0
    insufficient_data_cell_count = int(matrix["cell_action"].astype(str).str.contains("INSUFFICIENT", na=False).sum()) if not matrix.empty else 0
    source_net = float(source_report.get("virtual_net_pnl_points", 0.0))
    improvement = round(float(metrics["virtual_net_pnl_points"] - source_net), 10)

    blockers: List[str] = []
    if enabled_cell_count == 0:
        blockers.append("NO_ENABLED_EDGE_CELLS")
    if int(metrics["virtual_enter_count"]) < MIN_GLOBAL_ENTER_COUNT_FOR_REVALIDATION:
        blockers.append("DISABLE_MATRIX_VIRTUAL_ENTER_COUNT_TOO_LOW")
    if improvement < 0.0:
        blockers.append("DISABLE_MATRIX_DID_NOT_IMPROVE_SOURCE")
    if float(metrics["virtual_net_pnl_points"]) <= 0.0 and int(metrics["virtual_enter_count"]) >= MIN_GLOBAL_ENTER_COUNT_FOR_REVALIDATION:
        blockers.append("DISABLE_MATRIX_VIRTUAL_NET_PNL_NOT_POSITIVE")

    if enabled_cell_count == 0:
        decision = DECISION_HELD
    elif blockers:
        decision = DECISION_READY_REDESIGN
    else:
        decision = DECISION_READY_REVALIDATION

    disabled_reasons = matrix.loc[~matrix["cell_enabled"]].copy() if not matrix.empty else pd.DataFrame()

    report = {
        "strategy_state_edge_status": STATUS_COMPLETED,
        "strategy_state_edge_decision": decision,
        "version": VERSION,
        "implementation_scope": IMPLEMENTATION_SCOPE,
        "source_opportunity_decision": source_report.get("opportunity_decision"),
        "real_data_only": True,
        "virtual_trader_enabled": True,
        "real_money_execution_enabled": False,
        "real_order_request_created": False,
        "live_trading_enabled": False,
        "edge_attribution_enabled": True,
        "disable_matrix_enabled": True,
        "manual_disable_used_for_trading": False,
        "data_driven_disable_matrix_used": True,
        "cell_keys": CELL_KEYS,
        "source_virtual_net_pnl_points": source_net,
        "strategy_state_record_count": int(len(base)),
        "strategy_state_cell_count": int(len(matrix)),
        "enabled_cell_count": enabled_cell_count,
        "disabled_cell_count": disabled_cell_count,
        "negative_edge_cell_count": negative_edge_cell_count,
        "insufficient_data_cell_count": insufficient_data_cell_count,
        "score_band_attribution_row_count": int(len(score_band_attribution)),
        "disabled_approved_opportunity_count": int(decisions["opportunity_decision"].astype(str).eq(DISABLED).sum()),
        **metrics,
        "virtual_pnl_improvement_vs_opportunity_points": improvement,
        "blocker_summary": blockers,
        "output_files": {key: str(output_dir / value) for key, value in OUTPUT_FILENAMES.items()},
    }

    attribution.to_csv(output_dir / OUTPUT_FILENAMES["attribution"], index=False)
    matrix.to_csv(output_dir / OUTPUT_FILENAMES["disable_matrix"], index=False)
    score_band_attribution.to_csv(output_dir / OUTPUT_FILENAMES["score_band_attribution"], index=False)
    decisions.to_csv(output_dir / OUTPUT_FILENAMES["decisions"], index=False)
    virtual.to_csv(output_dir / OUTPUT_FILENAMES["virtual"], index=False)
    disabled_reasons.to_csv(output_dir / OUTPUT_FILENAMES["disabled_reasons"], index=False)
    (output_dir / OUTPUT_FILENAMES["report"]).write_text(json.dumps(report, indent=2), encoding="utf-8")

    if progress:
        for key in [
            "strategy_state_edge_status",
            "strategy_state_edge_decision",
            "source_opportunity_decision",
            "strategy_state_cell_count",
            "enabled_cell_count",
            "disabled_cell_count",
            "negative_edge_cell_count",
            "insufficient_data_cell_count",
            "disabled_approved_opportunity_count",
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
    parser = argparse.ArgumentParser(description="Run strategy-state edge attribution and disable matrix.")
    parser.add_argument("--opportunity-input-dir", default="memory/intraday_opportunity_scoring")
    parser.add_argument("--output-dir", default="memory/strategy_state_edge_attribution")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_strategy_state_edge_attribution(Path(args.opportunity_input_dir), Path(args.output_dir), args.overwrite, args.progress)


if __name__ == "__main__":
    main()
