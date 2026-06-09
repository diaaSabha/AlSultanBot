from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

import numpy as np
import pandas as pd

from research.intraday_opportunity_virtual_trader import run_intraday_opportunity_virtual_trader
from research.opportunity_filter_validation_constants import (
    APPROVED,
    BASE_READY_DECISION,
    DECISION_HELD,
    DECISION_READY,
    FALSE_ENTRY_RISK_CAPS,
    IMPLEMENTATION_SCOPE,
    KILL_SWITCH_REJECTED,
    MAX_APPROVED_SHARE_FOR_READY,
    MIN_IMPROVEMENT_POINTS_FOR_READY,
    MIN_VIRTUAL_ENTERS_FOR_READY,
    MIN_VIRTUAL_ENTERS_FOR_SELECTION,
    MIN_APPROVED_OPPORTUNITIES_FOR_SELECTION,
    OPPORTUNITY_SCORE_THRESHOLDS,
    OUTPUT_FILENAMES,
    REJECTED,
    REWARD_RISK_MINIMUMS,
    SELECTOR_REJECTED,
    STATUS_COMPLETED,
    TIMING_QUALITY_MINIMUMS,
    VERSION,
)

REQUIRED_INPUT_FILES = {
    "opportunity_report": "intraday_opportunity_scoring_report.json",
    "opportunity_scores": "intraday_opportunity_scores.csv",
    "opportunity_decisions": "intraday_opportunity_decisions.csv",
    "opportunity_virtual": "intraday_opportunity_virtual_trader_decisions.csv",
}


@dataclass(frozen=True)
class ThresholdConfig:
    opportunity_score_threshold: float
    false_entry_risk_cap: float
    reward_risk_minimum: float
    timing_quality_minimum: float


def _ensure_output_dir(output_dir: Path, overwrite: bool) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    if overwrite:
        for name in OUTPUT_FILENAMES.values():
            p = output_dir / name
            if p.exists():
                p.unlink()


def _load_inputs(opportunity_input_dir: Path) -> Dict[str, object]:
    paths = {k: opportunity_input_dir / v for k, v in REQUIRED_INPUT_FILES.items()}
    missing = [str(p) for p in paths.values() if not p.exists()]
    if missing:
        raise FileNotFoundError("Missing required opportunity filter validation inputs: " + "; ".join(missing))

    report = json.loads(paths["opportunity_report"].read_text(encoding="utf-8"))
    if report.get("opportunity_decision") != BASE_READY_DECISION:
        raise RuntimeError(
            "Opportunity scoring report is not ready for filter validation review: "
            + str(report.get("opportunity_decision"))
        )
    if report.get("real_data_only") is not True:
        raise RuntimeError("Opportunity scoring report must be real_data_only=true.")
    if report.get("real_money_execution_enabled") is not False:
        raise RuntimeError("Opportunity scoring report must have real_money_execution_enabled=false.")

    return {
        "report": report,
        "scores": pd.read_csv(paths["opportunity_scores"]),
        "decisions": pd.read_csv(paths["opportunity_decisions"]),
        "virtual": pd.read_csv(paths["opportunity_virtual"]),
    }


def _numeric(df: pd.DataFrame, col: str, default: float = 0.0) -> pd.Series:
    if col not in df.columns:
        return pd.Series([default] * len(df), index=df.index, dtype=float)
    return pd.to_numeric(df[col], errors="coerce").fillna(default)


def _prepare_base(scores: pd.DataFrame, decisions: pd.DataFrame) -> pd.DataFrame:
    base = decisions.copy()
    join_cols = [c for c in ["symbol", "timeframe", "timestamp"] if c in base.columns and c in scores.columns]
    if len(join_cols) == 3:
        extra_cols = [
            c for c in [
                "symbol",
                "timeframe",
                "timestamp",
                "setup_quality_score",
                "entry_quality_score",
                "volatility_quality_score",
                "liquidity_quality_score",
                "false_entry_risk_score",
                "reward_risk_score",
                "timing_quality_score",
                "opportunity_score",
                "minimum_required_opportunity_score",
                "virtual_size_multiplier",
            ]
            if c in scores.columns
        ]
        base = base.merge(scores[extra_cols], on=join_cols, how="left", suffixes=("", "_score"))

    for col in [
        "opportunity_score",
        "false_entry_risk_score",
        "reward_risk_score",
        "timing_quality_score",
        "virtual_size_multiplier",
        "close",
    ]:
        if col not in base.columns:
            base[col] = 0.0
        base[col] = pd.to_numeric(base[col], errors="coerce").fillna(0.0)

    if "opportunity_decision" not in base.columns:
        base["opportunity_decision"] = ""
    if "selector_decision" not in base.columns:
        base["selector_decision"] = ""
    if "engine_market_state" not in base.columns:
        base["engine_market_state"] = "UNKNOWN"
    if "selected_strategy" not in base.columns:
        base["selected_strategy"] = "NONE"
    if "strategy_direction" not in base.columns:
        base["strategy_direction"] = "NONE"
    return base.replace([np.inf, -np.inf], np.nan).fillna(0.0)


def _threshold_grid() -> Iterable[ThresholdConfig]:
    for score in OPPORTUNITY_SCORE_THRESHOLDS:
        for false_cap in FALSE_ENTRY_RISK_CAPS:
            for rr_min in REWARD_RISK_MINIMUMS:
                for timing_min in TIMING_QUALITY_MINIMUMS:
                    yield ThresholdConfig(score, false_cap, rr_min, timing_min)


def apply_threshold_config(base: pd.DataFrame, cfg: ThresholdConfig) -> pd.DataFrame:
    out = base.copy()
    original = out["opportunity_decision"].astype(str)
    is_selector_rejected = original.eq(SELECTOR_REJECTED)
    is_kill_switch = original.eq(KILL_SWITCH_REJECTED) | out["engine_market_state"].astype(str).eq("CHOPPY_RANDOM_WALK")
    base_candidate = original.eq(APPROVED)
    score_ok = _numeric(out, "opportunity_score") >= cfg.opportunity_score_threshold
    false_ok = _numeric(out, "false_entry_risk_score", 100.0) <= cfg.false_entry_risk_cap
    rr_ok = _numeric(out, "reward_risk_score") >= cfg.reward_risk_minimum
    timing_ok = _numeric(out, "timing_quality_score") >= cfg.timing_quality_minimum
    size_ok = _numeric(out, "virtual_size_multiplier") > 0.0

    approved = base_candidate & score_ok & false_ok & rr_ok & timing_ok & size_ok & ~is_kill_switch

    reasons = []
    for idx, row in out.iterrows():
        if is_selector_rejected.loc[idx]:
            reasons.append("selector rejected before filter validation")
        elif is_kill_switch.loc[idx]:
            reasons.append("kill switch state blocks calibrated opportunity")
        elif not base_candidate.loc[idx]:
            reasons.append("base opportunity scoring did not approve candidate")
        elif not size_ok.loc[idx]:
            reasons.append("virtual size multiplier is zero")
        elif not score_ok.loc[idx]:
            reasons.append(f"opportunity_score below calibrated threshold {cfg.opportunity_score_threshold}")
        elif not false_ok.loc[idx]:
            reasons.append(f"false_entry_risk_score above calibrated cap {cfg.false_entry_risk_cap}")
        elif not rr_ok.loc[idx]:
            reasons.append(f"reward_risk_score below calibrated minimum {cfg.reward_risk_minimum}")
        elif not timing_ok.loc[idx]:
            reasons.append(f"timing_quality_score below calibrated minimum {cfg.timing_quality_minimum}")
        else:
            reasons.append("calibrated threshold filter approved virtual candidate")

    out["pre_filter_opportunity_decision"] = original
    out["calibrated_opportunity_score_threshold"] = cfg.opportunity_score_threshold
    out["calibrated_false_entry_risk_cap"] = cfg.false_entry_risk_cap
    out["calibrated_reward_risk_minimum"] = cfg.reward_risk_minimum
    out["calibrated_timing_quality_minimum"] = cfg.timing_quality_minimum
    out["opportunity_decision"] = np.where(approved, APPROVED, REJECTED)
    out.loc[is_selector_rejected, "opportunity_decision"] = SELECTOR_REJECTED
    out.loc[is_kill_switch, "opportunity_decision"] = KILL_SWITCH_REJECTED
    out["opportunity_reason"] = reasons
    return out


def _virtual_metrics(virtual: pd.DataFrame) -> Dict[str, float]:
    if virtual.empty:
        return {
            "virtual_enter_count": 0,
            "virtual_exit_count": 0,
            "virtual_skip_count": 0,
            "virtual_net_pnl_points": 0.0,
            "virtual_gross_win_points": 0.0,
            "virtual_gross_loss_points": 0.0,
            "virtual_profit_factor_points": 0.0,
        }
    pnl = _numeric(virtual, "virtual_realized_pnl_points")
    gross_win = float(pnl[pnl > 0].sum())
    gross_loss = float(abs(pnl[pnl < 0].sum()))
    pf = round(gross_win / gross_loss, 6) if gross_loss > 0 else (999.0 if gross_win > 0 else 0.0)
    vd = virtual.get("virtual_decision", pd.Series([""] * len(virtual))).astype(str)
    return {
        "virtual_enter_count": int(vd.eq("OPPORTUNITY_VIRTUAL_ENTER").sum()),
        "virtual_exit_count": int(vd.eq("OPPORTUNITY_VIRTUAL_EXIT").sum()),
        "virtual_skip_count": int(vd.eq("OPPORTUNITY_VIRTUAL_SKIP").sum()),
        "virtual_net_pnl_points": round(float(pnl.sum()), 10),
        "virtual_gross_win_points": round(gross_win, 10),
        "virtual_gross_loss_points": round(gross_loss, 10),
        "virtual_profit_factor_points": pf,
    }


def evaluate_thresholds(base: pd.DataFrame, baseline_net_pnl: float) -> Tuple[pd.DataFrame, ThresholdConfig, pd.DataFrame, pd.DataFrame]:
    rows: List[Dict[str, object]] = []
    best_key = None
    best_cfg = None
    best_decisions = None
    best_virtual = None
    best_selection_mode = "NO_ELIGIBLE_CONFIG_SELECTED_BY_FALLBACK"
    eligible_threshold_count = 0

    for cfg in _threshold_grid():
        decisions = apply_threshold_config(base, cfg)
        virtual = run_intraday_opportunity_virtual_trader(decisions)
        metrics = _virtual_metrics(virtual)
        approved_count = int(decisions["opportunity_decision"].astype(str).eq(APPROVED).sum())
        approved_share = round(float(approved_count / len(decisions)), 6) if len(decisions) else 0.0
        improvement = round(float(metrics["virtual_net_pnl_points"] - baseline_net_pnl), 10)
        eligible_for_selection = (
            int(metrics["virtual_enter_count"]) >= MIN_VIRTUAL_ENTERS_FOR_SELECTION
            and approved_count >= MIN_APPROVED_OPPORTUNITIES_FOR_SELECTION
        )
        if eligible_for_selection:
            eligible_threshold_count += 1
        row = {
            "opportunity_score_threshold": cfg.opportunity_score_threshold,
            "false_entry_risk_cap": cfg.false_entry_risk_cap,
            "reward_risk_minimum": cfg.reward_risk_minimum,
            "timing_quality_minimum": cfg.timing_quality_minimum,
            "approved_opportunity_count": approved_count,
            "approved_opportunity_share": approved_share,
            "eligible_for_selection": bool(eligible_for_selection),
            **metrics,
            "virtual_pnl_improvement_vs_opportunity_points": improvement,
        }
        rows.append(row)

        # r1 fix: never choose a flat/no-trade configuration as the calibrated best.
        # Primary path ranks only configurations with enough virtual entries. If no
        # eligible configuration exists, fallback chooses the most active configuration
        # so the report exposes the failure instead of hiding it behind zero trades.
        if eligible_for_selection:
            key = (
                1,
                float(metrics["virtual_net_pnl_points"]),
                improvement,
                float(metrics["virtual_profit_factor_points"]),
                -int(metrics["virtual_enter_count"]),
                -approved_count,
                -cfg.false_entry_risk_cap,
                cfg.opportunity_score_threshold,
            )
            mode = "ELIGIBLE_MIN_TRADE_CONFIG_SELECTED"
        else:
            key = (
                0,
                int(metrics["virtual_enter_count"]),
                approved_count,
                float(metrics["virtual_net_pnl_points"]),
                improvement,
                -cfg.false_entry_risk_cap,
                cfg.opportunity_score_threshold,
            )
            mode = "NO_ELIGIBLE_CONFIG_SELECTED_BY_FALLBACK"

        if best_key is None or key > best_key:
            best_key = key
            best_cfg = cfg
            best_decisions = decisions
            best_virtual = virtual
            best_selection_mode = mode

    if not (best_cfg is not None and best_decisions is not None and best_virtual is not None):
        raise ValueError("Opportunity filter validation assertion failed")
    sweep = pd.DataFrame(rows)
    sweep.attrs["eligible_threshold_count"] = eligible_threshold_count
    sweep.attrs["calibration_selection_mode"] = best_selection_mode
    return sweep, best_cfg, best_decisions, best_virtual


def build_score_band_attribution(scores: pd.DataFrame, virtual: pd.DataFrame) -> pd.DataFrame:
    base = scores.copy()
    if "opportunity_score" not in base.columns:
        base["opportunity_score"] = 0.0
    base["opportunity_score"] = pd.to_numeric(base["opportunity_score"], errors="coerce").fillna(0.0)
    bins = [0, 50, 55, 60, 65, 70, 75, 80, 85, 90, 100]
    labels = ["000_050", "050_055", "055_060", "060_065", "065_070", "070_075", "075_080", "080_085", "085_090", "090_100"]
    base["opportunity_score_band"] = pd.cut(base["opportunity_score"], bins=bins, labels=labels, include_lowest=True, right=False)

    join_cols = [c for c in ["symbol", "timeframe", "timestamp"] if c in base.columns and c in virtual.columns]
    if len(join_cols) == 3:
        pnl_cols = join_cols + ["virtual_decision", "virtual_realized_pnl_points"]
        pnl_cols = [c for c in pnl_cols if c in virtual.columns]
        base = base.merge(virtual[pnl_cols], on=join_cols, how="left", suffixes=("", "_virtual"))
    if "virtual_realized_pnl_points" not in base.columns:
        base["virtual_realized_pnl_points"] = 0.0
    base["virtual_realized_pnl_points"] = pd.to_numeric(base["virtual_realized_pnl_points"], errors="coerce").fillna(0.0)

    rows = []
    for band, g in base.groupby("opportunity_score_band", dropna=False):
        pnl = g["virtual_realized_pnl_points"]
        rows.append({
            "opportunity_score_band": str(band),
            "record_count": int(len(g)),
            "approved_count": int(g.get("opportunity_decision", pd.Series([""] * len(g))).astype(str).eq(APPROVED).sum()),
            "net_pnl_points": round(float(pnl.sum()), 10),
            "avg_pnl_points": round(float(pnl.mean() if len(pnl) else 0.0), 10),
            "gross_win_points": round(float(pnl[pnl > 0].sum()), 10),
            "gross_loss_points": round(float(abs(pnl[pnl < 0].sum())), 10),
        })
    return pd.DataFrame(rows)


def build_quality_summary(calibrated_decisions: pd.DataFrame, calibrated_virtual: pd.DataFrame) -> pd.DataFrame:
    join_cols = ["symbol", "timeframe", "timestamp"]
    merged = calibrated_decisions.merge(
        calibrated_virtual[[c for c in join_cols + ["virtual_realized_pnl_points"] if c in calibrated_virtual.columns]],
        on=join_cols,
        how="left",
    )
    if "virtual_realized_pnl_points" not in merged.columns:
        merged["virtual_realized_pnl_points"] = 0.0
    merged["virtual_realized_pnl_points"] = pd.to_numeric(merged["virtual_realized_pnl_points"], errors="coerce").fillna(0.0)

    rows = []
    for (state, strategy), g in merged.groupby(["engine_market_state", "selected_strategy"], dropna=False):
        pnl = g["virtual_realized_pnl_points"]
        approved = g["opportunity_decision"].astype(str).eq(APPROVED)
        rows.append({
            "engine_market_state": state,
            "selected_strategy": strategy,
            "record_count": int(len(g)),
            "approved_count": int(approved.sum()),
            "avg_opportunity_score": round(float(_numeric(g, "opportunity_score").mean()), 6),
            "avg_false_entry_risk_score": round(float(_numeric(g, "false_entry_risk_score").mean()), 6),
            "net_pnl_points": round(float(pnl.sum()), 10),
            "avg_pnl_points": round(float(pnl.mean() if len(pnl) else 0.0), 10),
        })
    return pd.DataFrame(rows)


def run_opportunity_filter_validation(
    opportunity_input_dir: str | Path,
    output_dir: str | Path,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, object]:
    opportunity_input_dir = Path(opportunity_input_dir)
    output_dir = Path(output_dir)
    _ensure_output_dir(output_dir, overwrite)

    inputs = _load_inputs(opportunity_input_dir)
    report = inputs["report"]
    scores = inputs["scores"]
    decisions = inputs["decisions"]
    virtual = inputs["virtual"]
    base = _prepare_base(scores, decisions)

    baseline_net = float(report.get("virtual_net_pnl_points", 0.0))
    threshold_sweep, best_cfg, calibrated_decisions, calibrated_virtual = evaluate_thresholds(base, baseline_net)
    score_bands = build_score_band_attribution(scores, virtual)
    quality_summary = build_quality_summary(calibrated_decisions, calibrated_virtual)
    metrics = _virtual_metrics(calibrated_virtual)

    approved_count = int(calibrated_decisions["opportunity_decision"].astype(str).eq(APPROVED).sum())
    rejected_count = int(calibrated_decisions["opportunity_decision"].astype(str).eq(REJECTED).sum())
    selector_rejected_count = int(calibrated_decisions["opportunity_decision"].astype(str).eq(SELECTOR_REJECTED).sum())
    kill_switch_rejected_count = int(calibrated_decisions["opportunity_decision"].astype(str).eq(KILL_SWITCH_REJECTED).sum())
    approved_share = float(approved_count / len(calibrated_decisions)) if len(calibrated_decisions) else 0.0
    improvement = round(float(metrics["virtual_net_pnl_points"] - baseline_net), 10)

    blockers: List[str] = []
    if metrics["virtual_enter_count"] < MIN_VIRTUAL_ENTERS_FOR_READY:
        blockers.append("CALIBRATED_VIRTUAL_ENTER_COUNT_TOO_LOW")
    if approved_share > MAX_APPROVED_SHARE_FOR_READY:
        blockers.append("CALIBRATED_APPROVED_SHARE_TOO_HIGH")
    if improvement <= MIN_IMPROVEMENT_POINTS_FOR_READY:
        blockers.append("CALIBRATED_PNL_NOT_IMPROVED")
    if metrics["virtual_net_pnl_points"] < 0.0:
        blockers.append("CALIBRATED_VIRTUAL_NET_PNL_STILL_NEGATIVE")

    decision = DECISION_READY if not blockers else DECISION_HELD

    paths = {key: str(output_dir / name) for key, name in OUTPUT_FILENAMES.items()}
    threshold_sweep.to_csv(paths["threshold_sweep"], index=False)
    score_bands.to_csv(paths["score_band_attribution"], index=False)
    calibrated_decisions.to_csv(paths["calibrated_decisions"], index=False)
    calibrated_virtual.to_csv(paths["calibrated_virtual_trader"], index=False)
    quality_summary.to_csv(paths["filter_quality_summary"], index=False)

    final_report: Dict[str, object] = {
        "filter_validation_status": STATUS_COMPLETED,
        "filter_validation_decision": decision,
        "version": VERSION,
        "implementation_scope": IMPLEMENTATION_SCOPE,
        "real_data_only": True,
        "virtual_trader_enabled": True,
        "real_money_execution_enabled": False,
        "real_order_request_created": False,
        "live_trading_enabled": False,
        "source_opportunity_decision": report.get("opportunity_decision"),
        "source_virtual_net_pnl_points": baseline_net,
        "source_approved_opportunity_count": int(report.get("approved_opportunity_count", 0)),
        "source_virtual_enter_count": int(report.get("virtual_enter_count", 0)),
        "threshold_sweep_count": int(len(threshold_sweep)),
        "eligible_threshold_count": int(threshold_sweep.attrs.get("eligible_threshold_count", 0)),
        "calibration_selection_mode": str(threshold_sweep.attrs.get("calibration_selection_mode", "UNKNOWN")),
        "score_band_count": int(len(score_bands)),
        "calibrated_opportunity_score_threshold": best_cfg.opportunity_score_threshold,
        "calibrated_false_entry_risk_cap": best_cfg.false_entry_risk_cap,
        "calibrated_reward_risk_minimum": best_cfg.reward_risk_minimum,
        "calibrated_timing_quality_minimum": best_cfg.timing_quality_minimum,
        "calibrated_approved_opportunity_count": approved_count,
        "calibrated_rejected_opportunity_count": rejected_count,
        "calibrated_selector_rejected_count": selector_rejected_count,
        "calibrated_kill_switch_rejected_count": kill_switch_rejected_count,
        "calibrated_approved_share_percent": round(approved_share * 100.0, 6),
        **metrics,
        "virtual_pnl_improvement_vs_opportunity_points": improvement,
        "blocker_summary": blockers,
        "output_files": paths,
    }
    Path(paths["report"]).write_text(json.dumps(final_report, indent=2), encoding="utf-8")

    if progress:
        for key in [
            "filter_validation_status",
            "filter_validation_decision",
            "source_opportunity_decision",
            "threshold_sweep_count",
            "eligible_threshold_count",
            "calibration_selection_mode",
            "calibrated_opportunity_score_threshold",
            "calibrated_false_entry_risk_cap",
            "calibrated_reward_risk_minimum",
            "calibrated_timing_quality_minimum",
            "calibrated_approved_opportunity_count",
            "virtual_enter_count",
            "virtual_exit_count",
            "virtual_skip_count",
            "virtual_net_pnl_points",
            "virtual_pnl_improvement_vs_opportunity_points",
            "blocker_summary",
        ]:
            print(f"{key}={final_report.get(key)}")
    return final_report


def main() -> None:
    parser = argparse.ArgumentParser(description="CleanFull v0.45.6.1 Opportunity Filter Validation + Threshold Calibration")
    parser.add_argument("--opportunity-input-dir", default="memory/intraday_opportunity_scoring")
    parser.add_argument("--output-dir", default="memory/opportunity_filter_validation")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_opportunity_filter_validation(
        opportunity_input_dir=args.opportunity_input_dir,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
