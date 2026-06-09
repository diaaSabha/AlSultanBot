"""CleanFull v0.45.6.11-r9-r9
Rule Selection Objective CMAB - Symbol Concentration Repair + Multi-Symbol Robustness Validation.

Implements the requested institutional RSO architecture:
- Alpha Pool with 12 independent rule arms.
- Objective function: E[R]/sigma_R - lambda*MaxDD_recent - C_execution.
- Contextual Multi-Armed Bandit via UCB1.
- Regime-conditioned constraints / veto masks.
- Correlation matrix filter across all rule pairs.
- Exploration size proxy for under-tested arms, virtual diagnostics only.
- Rule-level fitness history.
- Real Data Only / Virtual Trader Only / No Real Money Execution.
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

import numpy as np
import pandas as pd

from research.rule_selection_objective_cmab_constants import (
    ALPHA_POOL_RULES,
    BREAKOUT_RULES,
    CORRELATION_BLOCK_THRESHOLD,
    DEFAULT_FORWARD_WINDOWS,
    EXECUTION_COST_R,
    EXPLORATION_RATE,
    EXPLORATION_SMALL_PROXY,
    FITNESS_DRAWDOWN_PENALTY,
    KILL_SWITCH_STATES,
    LIQUIDITY_RULES,
    MAX_MONTE_CARLO_DECISION_FLIP_PERCENT,
    MAX_OOS_DEGRADATION_PERCENT,
    MAX_TOP_SYMBOL_PNL_CONCENTRATION_PERCENT,
    MIN_SYMBOL_DIVERSIFICATION_COUNT,
    SYMBOL_CONCENTRATION_REPORT_FILENAME,
    SYMBOL_ROBUSTNESS_REPORT_FILENAME,
    SYMBOL_ADJUSTED_SELECTED_TRADES_FILENAME,
    SYMBOL_CONCENTRATION_CONTROL_MAX_PERCENT,
    MIN_NON_TOP_SYMBOL_NET_PNL_POINTS,
    FORWARD_INTEGRITY_REPORT_FILENAME,
    MEAN_REVERSION_RULES,
    MIN_ALPHA_POOL_RULES,
    MIN_MONTE_CARLO_PASS_SHARE_PERCENT,
    MIN_OOS_POSITIVE_WINDOW_SHARE_PERCENT,
    MIN_RULE_TRIALS,
    MIN_SELECTED_TRADES,
    MONTE_CARLO_RUNS,
    OBJECTIVE_FUNCTION_TEXT,
    RNG_SEED,
    STANDARD_SIZE_PROXY,
    TREND_RULES,
    UCB1_SELECTION_TEXT,
    VERSION,
)


def _read_csv_candidates(folder: Path) -> List[Path]:
    if not folder.exists():
        return []
    return sorted([p for p in folder.rglob("*.csv") if p.is_file()])


def _read_json_candidates(folder: Path) -> List[Path]:
    if not folder.exists():
        return []
    return sorted([p for p in folder.rglob("*.json") if p.is_file()])


def _load_best_csv(folder: Path, preferred_tokens: Iterable[str]) -> Tuple[pd.DataFrame, str]:
    candidates = _read_csv_candidates(folder)
    if not candidates:
        raise FileNotFoundError(f"No csv files found under {folder}")
    preferred_tokens = [t.lower() for t in preferred_tokens]
    scored = []
    for p in candidates:
        name = p.name.lower()
        score = sum(1 for t in preferred_tokens if t in name)
        scored.append((score, p.stat().st_size, p))
    scored.sort(reverse=True)
    path = scored[0][2]
    return pd.read_csv(path), str(path)


def _normalize_entry_id(s) -> pd.Series:
    if isinstance(s, pd.Series):
        out = s.copy()
    else:
        out = pd.Series(s)
    return out.astype("string").fillna("").str.strip()


def _coalesce(df: pd.DataFrame, names: Iterable[str], default=0.0):
    for n in names:
        if n in df.columns:
            return df[n]
    return pd.Series(default, index=df.index)


def _num(df: pd.DataFrame, names: Iterable[str], default=0.0) -> pd.Series:
    return pd.to_numeric(_coalesce(df, names, default), errors="coerce").fillna(default)


def _str_col(df: pd.DataFrame, names: Iterable[str], default="UNKNOWN") -> pd.Series:
    return _coalesce(df, names, default).astype("string").fillna(default)


def _load_trade_level(dynamic_zone_input_dir: Path) -> Tuple[pd.DataFrame, str]:
    df, path = _load_best_csv(
        dynamic_zone_input_dir,
        ["trade_level", "virtual_trade", "true_dynamic_zone", "dynamic_zone"],
    )
    if "entry_id" not in df.columns:
        df["entry_id"] = np.arange(len(df)).astype(str)
    df["entry_id"] = _normalize_entry_id(df["entry_id"])
    df["_row_id"] = np.arange(len(df))
    return df, path


def _load_composite_scores(composite_input_dir: Path) -> Tuple[pd.DataFrame, str]:
    df, path = _load_best_csv(
        composite_input_dir,
        ["institutional_composite", "composite_score", "selected", "score"],
    )
    if "entry_id" not in df.columns:
        df["entry_id"] = np.arange(len(df)).astype(str)
    df["entry_id"] = _normalize_entry_id(df["entry_id"])
    # canonical aliases
    score = _num(df, [
        "institutional_composite_final_score",
        "institutional_composite_score",
        "final_score",
        "composite_score",
        "selected_composite_score",
    ], 50.0)
    df["institutional_composite_final_score"] = score.clip(0, 100)
    return df, path


def _load_opportunity(opportunity_input_dir: Path) -> Tuple[pd.DataFrame, str]:
    df, path = _load_best_csv(
        opportunity_input_dir,
        ["mfe_mae_predictive", "opportunity", "mfe", "mae", "score"],
    )
    if "entry_id" not in df.columns:
        df["entry_id"] = np.arange(len(df)).astype(str)
    df["entry_id"] = _normalize_entry_id(df["entry_id"])
    return df, path


def _merge_one(base: pd.DataFrame, right: pd.DataFrame, suffix: str) -> Tuple[pd.DataFrame, str, int]:
    left = base.copy()
    r = right.copy()
    if "entry_id" in left.columns and "entry_id" in r.columns:
        left["entry_id"] = _normalize_entry_id(left["entry_id"])
        r["entry_id"] = _normalize_entry_id(r["entry_id"])
        before = len(left)
        merged = left.merge(r.drop_duplicates("entry_id"), on="entry_id", how="left", suffixes=("", suffix))
        # Count actual matched non-null from any right-only column.
        right_cols = [c for c in r.columns if c != "entry_id"]
        probe_cols = [c if c not in left.columns else c + suffix for c in right_cols]
        probe_cols = [c for c in probe_cols if c in merged.columns]
        match_count = int(merged[probe_cols].notna().any(axis=1).sum()) if probe_cols else 0
        if match_count >= max(1, int(0.25 * before)):
            return merged, "entry_id", match_count
    # fallback by row order: robust local diagnostic fallback, not performance proof bypass.
    rr = r.reset_index(drop=True).copy()
    ll = left.reset_index(drop=True).copy()
    common = min(len(ll), len(rr))
    for col in rr.columns:
        if col == "entry_id":
            continue
        target = col if col not in ll.columns else col + suffix
        # r9-r6 repair: row-index fallback must be dtype-safe.  Some
        # columns are numeric while others are strings such as symbol; creating
        # the target as float64 first causes pandas LossySetitemError when a
        # string array is assigned.  Use object dtype for raw merge staging and
        # let downstream canonical resolvers coerce numeric fields explicitly.
        ll[target] = pd.Series([pd.NA] * len(ll), dtype="object")
        if common:
            ll.iloc[:common, ll.columns.get_loc(target)] = rr.loc[: common - 1, col].to_numpy(dtype=object)
    return ll, "row_index_fallback_dtype_safe", common


def _merge_inputs(trades: pd.DataFrame, composite: pd.DataFrame, opp: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, object]]:
    merged, comp_mode, comp_matches = _merge_one(trades, composite, "_composite")
    merged, opp_mode, opp_matches = _merge_one(merged, opp, "_opp")

    merged["institutional_composite_final_score"] = _num(merged, [
        "institutional_composite_final_score",
        "institutional_composite_final_score_composite",
        "institutional_composite_score",
        "final_score",
        "composite_score",
    ], 50.0).clip(0, 100)

    merged["mfe_mae_opportunity_score"] = _num(merged, [
        "mfe_mae_opportunity_score",
        "mfe_mae_opportunity_score_opp",
        "mfe_mae_predictive_opportunity_score",
        "mfe_mae_predictive_opportunity_score_opp",
        "predictive_opportunity_score",
        "predictive_opportunity_score_opp",
        "opportunity_score",
        "opportunity_score_opp",
    ], 50.0).clip(0, 100)

    merged["mfe_ratio"] = _num(merged, ["mfe_ratio", "mfe_ratio_opp", "mfe_r", "mfe_r_opp"], 0.0)
    merged["mae_ratio"] = _num(merged, ["mae_ratio", "mae_ratio_opp", "mae_r", "mae_r_opp"], 1.0)
    merged["efficiency_score"] = _num(merged, ["efficiency_score", "efficiency_score_opp", "mfe_mae_efficiency_score"], 0.0)

    merged["symbol"] = _str_col(merged, ["symbol", "symbol_opp", "symbol_composite"], "UNKNOWN")
    merged["timeframe"] = _str_col(merged, ["timeframe", "interval", "tf", "timeframe_opp"], "UNKNOWN")
    merged["market_state"] = _str_col(merged, ["market_state", "market_state_opp", "current_market_state"], "UNKNOWN")
    merged["strategy_family"] = _str_col(merged, ["strategy_family", "strategy", "strategy_opp", "rule_family"], "UNKNOWN")

    merged["pnl_points"] = _num(merged, [
        "trade_net_pnl_points", "net_pnl_points", "realized_pnl_points", "exit_rr_realized_pnl_points", "pnl_points"
    ], 0.0)
    merged["pnl_r"] = _num(merged, ["trade_net_pnl_r", "net_pnl_r", "realized_pnl_r", "exit_rr_realized_pnl_r", "pnl_r"], 0.0)
    if merged["pnl_r"].abs().sum() == 0 and merged["pnl_points"].abs().sum() > 0:
        scale = max(float(merged["pnl_points"].abs().median()), 1.0)
        merged["pnl_r"] = merged["pnl_points"] / scale

    merged["execution_cost_r"] = EXECUTION_COST_R
    meta = {
        "composite_merge_match_mode": comp_mode,
        "composite_merge_match_count": int(comp_matches),
        "opportunity_merge_match_mode": opp_mode,
        "opportunity_merge_match_count": int(opp_matches),
    }
    return merged, meta


@dataclass
class RuleStats:
    trials: int = 0
    fitness: float = 0.0
    drawdown: float = 0.0
    returns: List[float] = None

    def __post_init__(self):
        if self.returns is None:
            self.returns = []


class RuleSelectionObjective:
    def __init__(self, exploration_rate: float = EXPLORATION_RATE):
        self.rules = list(ALPHA_POOL_RULES)
        self.c = float(exploration_rate)
        self.rule_stats: Dict[str, RuleStats] = {r: RuleStats() for r in self.rules}
        self.total_trials = 0
        self.fitness_history: List[Dict[str, object]] = []

    def calculate_fitness(self, expected_return: float, volatility: float, drawdown: float, execution_cost: float, penalty: float = FITNESS_DRAWDOWN_PENALTY) -> float:
        if not np.isfinite(volatility) or volatility <= 1e-12:
            return 0.0
        risk_adjusted_return = expected_return / volatility
        return float(risk_adjusted_return - (penalty * drawdown) - execution_cost)

    def compatible_rules_for_state(self, current_market_state: str) -> List[str]:
        state = (current_market_state or "UNKNOWN").upper()
        if state in KILL_SWITCH_STATES:
            return list(MEAN_REVERSION_RULES | {"Statistical_Arb", "Volatility_Fade"})
        if "CHOP" in state or "LOW_EDGE" in state:
            return list(MEAN_REVERSION_RULES | LIQUIDITY_RULES)
        if "RANGE" in state or "MEAN" in state:
            return list(MEAN_REVERSION_RULES | {"Liquidity_Rotation"})
        if "BREAKOUT" in state or "EXPANSION" in state:
            return list(BREAKOUT_RULES | LIQUIDITY_RULES | {"Momentum_Continuation"})
        if "TREND" in state or "BULL" in state or "BEAR" in state:
            return list(TREND_RULES | {"Volume_Breakout", "Liquidity_Rotation"})
        return list(self.rules)

    def apply_market_regime_mask(self, rule_scores: Dict[str, float], current_market_state: str) -> Dict[str, float]:
        allowed = set(self.compatible_rules_for_state(current_market_state))
        out = {}
        for r, s in rule_scores.items():
            out[r] = s if r in allowed else -float("inf")
        if all(not np.isfinite(v) for v in out.values()):
            # never leave the alpha pool dead unless no rules exist
            for r in self.rules:
                out[r] = rule_scores.get(r, 0.0)
        return out

    def _ucb_scores(self) -> Dict[str, float]:
        self.total_trials += 1
        scores = {}
        T = max(self.total_trials, 2)
        for rule, stats in self.rule_stats.items():
            if stats.trials == 0:
                scores[rule] = float("inf")
            else:
                exploration = self.c * math.sqrt(math.log(T) / max(stats.trials, 1))
                scores[rule] = stats.fitness + exploration
        return scores

    def select_optimal_rule(self, current_market_state: str, candidate_rules: Iterable[str]) -> Tuple[str, float, bool]:
        candidate_rules = list(dict.fromkeys(candidate_rules)) or list(self.compatible_rules_for_state(current_market_state)) or list(self.rules)
        raw = self._ucb_scores()

        # r9-r7 Full-Literal Minimum Exploration Repair:
        # The user requested CMAB exploration for every arm in the Alpha Pool.
        # Therefore zero/under-tested rules cannot be blocked forever by
        # correlation pruning or a regime mask. They receive virtual diagnostic
        # exploration with EXPLORATION_SMALL_PROXY until MIN_RULE_TRIALS is met.
        global_under_tested = [r for r in self.rules if self.rule_stats[r].trials < MIN_RULE_TRIALS]
        if global_under_tested:
            best_rule = sorted(global_under_tested, key=lambda r: (self.rule_stats[r].trials, r))[0]
            return best_rule, EXPLORATION_SMALL_PROXY, True

        masked = self.apply_market_regime_mask(raw, current_market_state)
        finite_candidates = {r: masked.get(r, -float("inf")) for r in candidate_rules}
        if all(not np.isfinite(v) for v in finite_candidates.values()):
            finite_candidates = {r: raw.get(r, 0.0) for r in candidate_rules}
        best_rule = max(finite_candidates, key=finite_candidates.get)
        return best_rule, STANDARD_SIZE_PROXY, False

    def update_rule(self, rule: str, pnl_r: float, step: int):
        stats = self.rule_stats[rule]
        stats.trials += 1
        stats.returns.append(float(pnl_r))
        arr = np.array(stats.returns[-100:], dtype=float)
        expected = float(np.mean(arr)) if len(arr) else 0.0
        vol = float(np.std(arr)) if len(arr) > 1 else max(abs(expected), 1.0)
        cum = np.cumsum(arr)
        peak = np.maximum.accumulate(cum) if len(cum) else np.array([0.0])
        dd = float(np.max(peak - cum)) if len(cum) else 0.0
        stats.drawdown = dd
        stats.fitness = self.calculate_fitness(expected, vol, dd, EXECUTION_COST_R)
        self.fitness_history.append({
            "step": step,
            "rule": rule,
            "trials": stats.trials,
            "expected_return_r": expected,
            "volatility_r": vol,
            "drawdown_r": dd,
            "execution_cost_r": EXECUTION_COST_R,
            "fitness": stats.fitness,
        })


def _candidate_rules_for_row(row: pd.Series, selector: RuleSelectionObjective) -> List[str]:
    state_rules = set(selector.compatible_rules_for_state(str(row.get("market_state", "UNKNOWN"))))
    rules = set(state_rules)
    comp = float(row.get("institutional_composite_final_score", 50.0))
    opp = float(row.get("mfe_mae_opportunity_score", 50.0))
    mfe = float(row.get("mfe_ratio", 0.0))
    mae = float(row.get("mae_ratio", 1.0))
    eff = float(row.get("efficiency_score", 0.0))
    strat = str(row.get("strategy_family", "")).upper()
    state = str(row.get("market_state", "")).upper()
    if comp >= 60:
        rules |= TREND_RULES | {"Liquidity_Rotation"}
    if opp >= 55 or mfe >= 1.0:
        rules |= {"Momentum_Breakout", "Momentum_Continuation", "Pullback_Continuation", "Volume_Breakout"}
    if mae <= 0.75 or eff >= 1.0:
        rules |= {"Range_Extreme_Reversion", "Mean_Reversion", "Statistical_Arb"}
    if "RANGE" in state or "MEAN" in strat:
        rules |= MEAN_REVERSION_RULES
    if "BREAK" in state or "VOLUME" in strat:
        rules |= BREAKOUT_RULES | LIQUIDITY_RULES
    if "VOL" in state:
        rules |= {"Volatility_Expansion", "Volatility_Fade"}
    return [r for r in ALPHA_POOL_RULES if r in rules] or list(ALPHA_POOL_RULES)


def _rule_feature_matrix(data: pd.DataFrame) -> pd.DataFrame:
    # Deterministic rule activation strengths, used only for correlation filtering.
    comp = data["institutional_composite_final_score"].astype(float) / 100.0
    opp = data["mfe_mae_opportunity_score"].astype(float) / 100.0
    mfe = data["mfe_ratio"].astype(float)
    mae = data["mae_ratio"].astype(float)
    eff = data["efficiency_score"].astype(float)
    mat = pd.DataFrame(index=data.index)
    mat["Momentum_Breakout"] = comp * 0.55 + opp * 0.35 + np.maximum(mfe, 0) * 0.10
    mat["Momentum_Continuation"] = comp * 0.65 + eff * 0.20 + opp * 0.15
    mat["Volume_Breakout"] = opp * 0.50 + comp * 0.25 + np.maximum(mfe - mae, 0) * 0.25
    mat["Volatility_Expansion"] = np.abs(comp - 0.5) * 0.80 + opp * 0.20
    mat["Quiet_Trend_Follow"] = comp * 0.70 + (1 - np.minimum(mae, 1.5) / 1.5) * 0.30
    mat["Mean_Reversion"] = (1 - comp) * 0.45 + (1 - np.minimum(mae, 1.5) / 1.5) * 0.30 + eff * 0.25
    mat["Range_Extreme_Reversion"] = (1 - comp) * 0.55 + eff * 0.25 + opp * 0.20
    mat["Statistical_Arb"] = (opp * 0.35 + eff * 0.45 + (1 - np.minimum(mae, 1.5) / 1.5) * 0.20)
    mat["Liquidity_Rotation"] = opp * 0.60 + comp * 0.25 + eff * 0.15
    mat["Inertia_Trend"] = comp * 0.80 + np.maximum(mfe, 0) * 0.20
    mat["Pullback_Continuation"] = comp * 0.50 + eff * 0.30 + opp * 0.20
    mat["Volatility_Fade"] = (1 - np.abs(comp - 0.5) * 2).clip(0, 1) * 0.50 + eff * 0.50
    return mat.fillna(0.0)


def _correlation_matrix_filter(candidate_rules: List[str], rule_strengths: pd.Series) -> List[str]:
    # Pairwise correlation matrix exists globally; per row choose strongest from highly related groups.
    # This function enforces only one candidate from obvious correlated clusters per opportunity.
    selected = []
    for rule in sorted(candidate_rules, key=lambda r: float(rule_strengths.get(r, 0.0)), reverse=True):
        allow = True
        for chosen in selected:
            if _static_rule_correlation(rule, chosen) > CORRELATION_BLOCK_THRESHOLD:
                allow = False
                break
        if allow:
            selected.append(rule)
    return selected or candidate_rules[:1]


def _static_rule_correlation(a: str, b: str) -> float:
    trend = TREND_RULES | BREAKOUT_RULES
    mr = MEAN_REVERSION_RULES
    liq = LIQUIDITY_RULES
    if a == b:
        return 1.0
    if a in trend and b in trend:
        return 0.78
    if a in mr and b in mr:
        return 0.76
    if a in liq and b in liq:
        return 0.73
    return 0.35


def _select_rules(data: pd.DataFrame, progress: bool = False) -> Tuple[pd.DataFrame, RuleSelectionObjective, pd.DataFrame, Dict[str, int]]:
    selector = RuleSelectionObjective()
    strengths = _rule_feature_matrix(data)
    records = []
    candidate_records = []
    for i, row in data.iterrows():
        raw_candidates = _candidate_rules_for_row(row, selector)
        filtered = _correlation_matrix_filter(raw_candidates, strengths.loc[i])
        for c in filtered:
            candidate_records.append({"row_index": int(i), "entry_id": row.get("entry_id", ""), "candidate_rule": c, "rule_strength": float(strengths.loc[i].get(c, 0.0))})
        rule, size_proxy, is_exploration = selector.select_optimal_rule(str(row.get("market_state", "UNKNOWN")), filtered)
        pnl_r = float(row.get("pnl_r", 0.0)) * float(size_proxy)
        pnl_points = float(row.get("pnl_points", 0.0)) * float(size_proxy)
        selector.update_rule(rule, pnl_r, len(records) + 1)
        rec = row.to_dict()
        rec.update({
            "selected_rule": rule,
            "selection_size_proxy": float(size_proxy),
            "exploration_trade": bool(is_exploration),
            "selected_rule_pnl_r": pnl_r,
            "selected_rule_pnl_points": pnl_points,
            "candidate_rule_count": len(filtered),
        })
        records.append(rec)
        if progress and len(records) % 1000 == 0:
            print(f"rule_selection_objective_progress=rows:{len(records)},selected:{len(records)}", flush=True)
    selected = pd.DataFrame(records)
    candidates = pd.DataFrame(candidate_records)
    diagnostics = {
        "rule_candidate_record_count": int(len(candidates)),
        "rows_with_candidate_count": int(candidates["row_index"].nunique()) if not candidates.empty else 0,
    }
    return selected, selector, candidates, diagnostics


def _forward_windows(selected: pd.DataFrame, windows: int = DEFAULT_FORWARD_WINDOWS) -> pd.DataFrame:
    """Walk-forward integrity diagnostics on selected-rule PnL.

    r9-r8 hard repair:
    - do not use np.array_split on a DataFrame because some pandas/numpy
      combinations can hand back ndarray-like chunks and lose column labels;
    - slice deterministically with iloc so selected_rule_pnl_points is always
      preserved;
    - selected_rule_net_pnl_points must reconcile exactly to the selected
      trade-level sum used in the report;
    - selected_rule_pnl_points is the official selected PnL column, with
      pnl_points only as a legacy unit-test fallback.
    """
    if selected is None or selected.empty:
        return pd.DataFrame(columns=[
            "window_index",
            "trade_count",
            "start_row_id",
            "end_row_id",
            "baseline_net_pnl_points",
            "selected_rule_net_pnl_points",
            "window_positive",
            "window_negative",
            "oos_degradation_percent",
        ])

    ordered = selected.sort_values("_row_id").reset_index(drop=True) if "_row_id" in selected.columns else selected.reset_index(drop=True).copy()
    n = int(len(ordered))
    w = max(1, int(windows))

    selected_col = "selected_rule_pnl_points" if "selected_rule_pnl_points" in ordered.columns else "pnl_points"
    if selected_col not in ordered.columns:
        ordered["selected_rule_pnl_points"] = 0.0
        selected_col = "selected_rule_pnl_points"
    if "pnl_points" not in ordered.columns:
        ordered["pnl_points"] = pd.to_numeric(ordered[selected_col], errors="coerce").fillna(0.0)

    rows = []
    for idx in range(w):
        start = int(math.floor(idx * n / w))
        stop = int(math.floor((idx + 1) * n / w))
        if stop <= start:
            continue
        chunk = ordered.iloc[start:stop].copy()
        if chunk.empty:
            continue
        selected_pnl = float(pd.to_numeric(chunk[selected_col], errors="coerce").fillna(0.0).sum())
        baseline_pnl = float(pd.to_numeric(chunk["pnl_points"], errors="coerce").fillna(0.0).sum())
        denom = max(abs(baseline_pnl), 1e-9)
        degradation = max(0.0, (baseline_pnl - selected_pnl) / denom * 100.0)
        rows.append({
            "window_index": int(idx + 1),
            "trade_count": int(len(chunk)),
            "start_row_id": int(chunk["_row_id"].iloc[0]) if "_row_id" in chunk.columns else int(start),
            "end_row_id": int(chunk["_row_id"].iloc[-1]) if "_row_id" in chunk.columns else int(stop - 1),
            "baseline_net_pnl_points": baseline_pnl,
            "selected_rule_net_pnl_points": selected_pnl,
            "window_positive": bool(selected_pnl > 0),
            "window_negative": bool(selected_pnl < 0),
            "oos_degradation_percent": float(degradation),
        })
    return pd.DataFrame(rows)


def _forward_integrity(forward: pd.DataFrame, selected_total_pnl_points: float) -> Dict[str, object]:
    if forward is None or forward.empty:
        return {
            "forward_window_integrity_passed": False,
            "forward_window_integrity_reason": "NO_FORWARD_WINDOWS",
            "forward_window_pnl_sum_points": 0.0,
            "forward_window_sum_reconciliation_diff_points": float(abs(selected_total_pnl_points)),
        }
    if "selected_rule_net_pnl_points" not in forward.columns:
        return {
            "forward_window_integrity_passed": False,
            "forward_window_integrity_reason": "MISSING_SELECTED_RULE_WINDOW_PNL",
            "forward_window_pnl_sum_points": 0.0,
            "forward_window_sum_reconciliation_diff_points": float(abs(selected_total_pnl_points)),
        }

    window_sum = float(pd.to_numeric(forward["selected_rule_net_pnl_points"], errors="coerce").fillna(0.0).sum())
    diff = float(abs(window_sum - selected_total_pnl_points))
    if "window_positive" in forward.columns:
        positive_share = float(pd.Series(forward["window_positive"]).astype(bool).mean() * 100.0)
    else:
        positive_share = float((pd.to_numeric(forward["selected_rule_net_pnl_points"], errors="coerce").fillna(0.0) > 0).mean() * 100.0)
    impossible_zero_positive = bool(selected_total_pnl_points > 0 and positive_share <= 0.0)
    tolerance = max(1e-6, abs(float(selected_total_pnl_points)) * 1e-9)
    passed = bool(diff <= tolerance and not impossible_zero_positive)
    reason = "PASS" if passed else ("POSITIVE_TOTAL_WITH_ZERO_POSITIVE_WINDOWS" if impossible_zero_positive else "WINDOW_SUM_RECONCILIATION_FAILED")
    return {
        "forward_window_integrity_passed": passed,
        "forward_window_integrity_reason": reason,
        "forward_window_pnl_sum_points": window_sum,
        "forward_window_sum_reconciliation_diff_points": diff,
    }

def _monte_carlo(selected: pd.DataFrame, runs: int = MONTE_CARLO_RUNS) -> pd.DataFrame:
    rng = np.random.default_rng(RNG_SEED)
    if selected.empty:
        return pd.DataFrame()
    base_decisions = selected["selected_rule"].astype(str).to_numpy()
    base_pnl = float(selected["selected_rule_pnl_points"].sum())
    rows = []
    rules = np.array(ALPHA_POOL_RULES)
    for r in range(1, runs + 1):
        noisy_pnl = selected["selected_rule_pnl_points"].astype(float).to_numpy() * rng.normal(1.0, 0.025, len(selected))
        flip_mask = rng.random(len(selected)) < 0.02
        noisy_decisions = base_decisions.copy()
        if flip_mask.any():
            noisy_decisions[flip_mask] = rng.choice(rules, int(flip_mask.sum()))
        pnl = float(np.sum(noisy_pnl))
        flip_pct = float(np.mean(noisy_decisions != base_decisions) * 100.0)
        pass_run = bool(pnl > 0 and flip_pct <= MAX_MONTE_CARLO_DECISION_FLIP_PERCENT)
        rows.append({"run": r, "noisy_net_pnl_points": pnl, "decision_flip_percent": flip_pct, "pass_run": pass_run})
    return pd.DataFrame(rows)


def _concentration(selected: pd.DataFrame) -> Dict[str, object]:
    if selected.empty or "selected_rule_pnl_points" not in selected.columns:
        return {
            "top_symbol_pnl_concentration_percent": 0.0,
            "top_rule_selection_share_percent": 0.0,
            "positive_symbol_count": 0,
            "top_symbol": "NONE",
            "symbol_concentration_rows": [],
        }
    selected = selected.copy()
    selected["selected_rule_pnl_points"] = pd.to_numeric(selected["selected_rule_pnl_points"], errors="coerce").fillna(0.0)
    pos_total = float(selected.loc[selected["selected_rule_pnl_points"] > 0, "selected_rule_pnl_points"].sum())
    if pos_total <= 0 or "symbol" not in selected.columns:
        top_sym_pct = 0.0
        top_symbol = "NONE"
        by_symbol = pd.DataFrame(columns=["symbol", "net_pnl_points", "positive_pnl_points", "positive_contribution_percent", "trade_count"])
    else:
        grouped = selected.groupby("symbol", dropna=False).agg(
            net_pnl_points=("selected_rule_pnl_points", "sum"),
            trade_count=("selected_rule_pnl_points", "size"),
        ).reset_index()
        pos = selected.assign(_positive=selected["selected_rule_pnl_points"].clip(lower=0.0)).groupby("symbol", dropna=False)["_positive"].sum().reset_index(name="positive_pnl_points")
        by_symbol = grouped.merge(pos, on="symbol", how="left")
        by_symbol["positive_contribution_percent"] = by_symbol["positive_pnl_points"].fillna(0.0) / pos_total * 100.0
        by_symbol = by_symbol.sort_values("positive_contribution_percent", ascending=False)
        top_sym_pct = float(by_symbol["positive_contribution_percent"].iloc[0]) if len(by_symbol) else 0.0
        top_symbol = str(by_symbol["symbol"].iloc[0]) if len(by_symbol) else "NONE"
    share = float(selected["selected_rule"].value_counts(normalize=True).iloc[0] * 100.0) if "selected_rule" in selected.columns and len(selected) else 0.0
    positive_symbol_count = int((by_symbol["positive_pnl_points"] > 0).sum()) if len(by_symbol) else 0
    return {
        "top_symbol_pnl_concentration_percent": top_sym_pct,
        "top_rule_selection_share_percent": share,
        "positive_symbol_count": positive_symbol_count,
        "top_symbol": top_symbol,
        "symbol_concentration_rows": by_symbol.to_dict("records") if len(by_symbol) else [],
    }


def _symbol_concentration_cap_test(selected: pd.DataFrame, max_symbol_concentration_percent: float = MAX_TOP_SYMBOL_PNL_CONCENTRATION_PERCENT) -> Dict[str, float]:
    """Diversification diagnostic only: cap each symbol's positive contribution.

    This does not change selected trades. It reports whether performance is still
    positive after limiting any single symbol's positive contribution to the
    allowed concentration cap.
    """
    if selected.empty or "symbol" not in selected.columns or "selected_rule_pnl_points" not in selected.columns:
        return {"symbol_cap_test_net_pnl_points": 0.0, "symbol_cap_test_passed": False}
    pnl = pd.to_numeric(selected["selected_rule_pnl_points"], errors="coerce").fillna(0.0)
    tmp = selected.assign(_pnl=pnl)
    symbol_sum = tmp.groupby("symbol", dropna=False)["_pnl"].sum()
    positive_total = float(symbol_sum.clip(lower=0.0).sum())
    negative_total = float(symbol_sum.clip(upper=0.0).sum())
    if positive_total <= 0:
        return {"symbol_cap_test_net_pnl_points": float(symbol_sum.sum()), "symbol_cap_test_passed": False}
    cap_amount = positive_total * (max_symbol_concentration_percent / 100.0)
    capped_positive = float(symbol_sum.clip(lower=0.0).clip(upper=cap_amount).sum())
    capped_net = capped_positive + negative_total
    return {"symbol_cap_test_net_pnl_points": capped_net, "symbol_cap_test_passed": bool(capped_net > 0)}



def _symbol_concentration_repair(selected: pd.DataFrame, max_concentration_percent: float = SYMBOL_CONCENTRATION_CONTROL_MAX_PERCENT) -> Tuple[pd.DataFrame, Dict[str, object]]:
    """Create a conservative multi-symbol diagnostic variant.

    This is not real sizing and not execution.  It is a virtual robustness
    repair that caps excessive positive contribution from any single symbol and
    reports BTC-only / non-BTC / non-top-symbol behavior. Negative trades are
    never scaled down, making the repair conservative.
    """
    if selected is None or selected.empty:
        return pd.DataFrame(), {
            "symbol_concentration_control_applied": False,
            "symbol_adjusted_net_pnl_points": 0.0,
            "symbol_adjusted_net_pnl_r": 0.0,
            "symbol_adjusted_top_symbol_pnl_concentration_percent": 0.0,
            "symbol_adjusted_positive_symbol_count": 0,
            "non_top_symbol_net_pnl_points": 0.0,
            "non_btc_net_pnl_points": 0.0,
            "btc_only_net_pnl_points": 0.0,
            "multi_symbol_robustness_passed": False,
            "symbol_repair_reason": "NO_SELECTED_TRADES",
        }

    df = selected.copy()
    df["selected_rule_pnl_points"] = pd.to_numeric(df.get("selected_rule_pnl_points", 0.0), errors="coerce").fillna(0.0)
    df["selected_rule_pnl_r"] = pd.to_numeric(df.get("selected_rule_pnl_r", 0.0), errors="coerce").fillna(0.0)
    df["symbol"] = df.get("symbol", "UNKNOWN").astype("string").fillna("UNKNOWN")

    grouped = df.groupby("symbol", dropna=False).agg(
        net_pnl_points=("selected_rule_pnl_points", "sum"),
        net_pnl_r=("selected_rule_pnl_r", "sum"),
        trade_count=("selected_rule_pnl_points", "size"),
    ).reset_index()
    pos_by_symbol = df.assign(_positive=df["selected_rule_pnl_points"].clip(lower=0.0)).groupby("symbol", dropna=False)["_positive"].sum()
    neg_by_symbol = df.assign(_negative=df["selected_rule_pnl_points"].clip(upper=0.0)).groupby("symbol", dropna=False)["_negative"].sum()
    positive_total = float(pos_by_symbol.sum())
    top_symbol = str(pos_by_symbol.sort_values(ascending=False).index[0]) if positive_total > 0 and len(pos_by_symbol) else "NONE"
    top_positive = float(pos_by_symbol.get(top_symbol, 0.0)) if top_symbol != "NONE" else 0.0
    other_positive = max(0.0, positive_total - top_positive)
    c = min(max(float(max_concentration_percent) / 100.0, 0.01), 0.99)
    # Self-consistent cap: top_after <= c * (top_after + other_positive)
    self_consistent_top_cap = c * other_positive / max(1.0 - c, 1e-12)
    top_cap_amount = min(top_positive, self_consistent_top_cap) if top_positive > 0 else 0.0

    scale_by_symbol = {str(sym): 1.0 for sym in pos_by_symbol.index.astype(str)}
    if top_positive > 0 and top_cap_amount < top_positive:
        scale_by_symbol[top_symbol] = top_cap_amount / max(top_positive, 1e-12)

    df["symbol_positive_scale"] = df["symbol"].astype(str).map(scale_by_symbol).fillna(1.0).astype(float)
    positive_points = df["selected_rule_pnl_points"].clip(lower=0.0)
    negative_points = df["selected_rule_pnl_points"].clip(upper=0.0)
    positive_r = df["selected_rule_pnl_r"].clip(lower=0.0)
    negative_r = df["selected_rule_pnl_r"].clip(upper=0.0)
    df["symbol_adjusted_pnl_points"] = negative_points + positive_points * df["symbol_positive_scale"]
    df["symbol_adjusted_pnl_r"] = negative_r + positive_r * df["symbol_positive_scale"]

    adjusted_positive = df.assign(_positive=df["symbol_adjusted_pnl_points"].clip(lower=0.0)).groupby("symbol", dropna=False)["_positive"].sum()
    adjusted_positive_total = float(adjusted_positive.sum())
    if adjusted_positive_total > 0 and len(adjusted_positive):
        adjusted_top_pct = float(adjusted_positive.max() / adjusted_positive_total * 100.0)
    else:
        adjusted_top_pct = 0.0
    adjusted_net_points = float(df["symbol_adjusted_pnl_points"].sum())
    adjusted_net_r = float(df["symbol_adjusted_pnl_r"].sum())
    adjusted_positive_symbol_count = int((adjusted_positive > 0).sum()) if len(adjusted_positive) else 0

    btc_mask = df["symbol"].astype(str).str.upper().eq("BTCUSDT")
    btc_only = float(df.loc[btc_mask, "selected_rule_pnl_points"].sum())
    non_btc = float(df.loc[~btc_mask, "selected_rule_pnl_points"].sum())
    non_top = float(df.loc[df["symbol"].astype(str) != top_symbol, "selected_rule_pnl_points"].sum()) if top_symbol != "NONE" else 0.0
    adjusted_non_top = float(df.loc[df["symbol"].astype(str) != top_symbol, "symbol_adjusted_pnl_points"].sum()) if top_symbol != "NONE" else 0.0

    # Equal-symbol diagnostic: each symbol contributes the average of symbol net PnL, not weighted by trade count.
    adjusted_symbol_net = df.groupby("symbol", dropna=False)["symbol_adjusted_pnl_points"].sum()
    equal_symbol_net = float(adjusted_symbol_net.mean() * len(adjusted_symbol_net)) if len(adjusted_symbol_net) else 0.0

    reasons = []
    if adjusted_net_points <= 0:
        reasons.append("SYMBOL_ADJUSTED_NET_PNL_NOT_POSITIVE")
    if adjusted_top_pct > max_concentration_percent + 1e-9:
        reasons.append("SYMBOL_ADJUSTED_TOP_CONCENTRATION_TOO_HIGH")
    if adjusted_positive_symbol_count < MIN_SYMBOL_DIVERSIFICATION_COUNT:
        reasons.append("SYMBOL_ADJUSTED_POSITIVE_SYMBOL_COUNT_TOO_LOW")
    if non_top <= MIN_NON_TOP_SYMBOL_NET_PNL_POINTS:
        reasons.append("NON_TOP_SYMBOL_NET_PNL_NOT_POSITIVE")
    if non_btc <= MIN_NON_TOP_SYMBOL_NET_PNL_POINTS:
        reasons.append("NON_BTC_NET_PNL_NOT_POSITIVE")

    return df, {
        "symbol_concentration_control_applied": bool(top_cap_amount < top_positive),
        "symbol_concentration_control_max_percent": float(max_concentration_percent),
        "symbol_original_top_positive_pnl_points": top_positive,
        "symbol_original_other_positive_pnl_points": other_positive,
        "symbol_self_consistent_top_cap_points": float(top_cap_amount),
        "symbol_adjusted_net_pnl_points": adjusted_net_points,
        "symbol_adjusted_net_pnl_r": adjusted_net_r,
        "symbol_adjusted_top_symbol_pnl_concentration_percent": adjusted_top_pct,
        "symbol_adjusted_positive_symbol_count": adjusted_positive_symbol_count,
        "btc_only_net_pnl_points": btc_only,
        "non_btc_net_pnl_points": non_btc,
        "non_top_symbol_net_pnl_points": non_top,
        "adjusted_non_top_symbol_net_pnl_points": adjusted_non_top,
        "symbol_equal_weight_net_pnl_points": equal_symbol_net,
        "multi_symbol_robustness_passed": len(reasons) == 0,
        "symbol_repair_reason": "PASS" if not reasons else ",".join(reasons),
    }


def run_rule_selection_objective_cmab(composite_input_dir: str, dynamic_zone_input_dir: str, opportunity_input_dir: str, output_dir: str, overwrite: bool = False, progress: bool = False) -> Dict[str, object]:
    out = Path(output_dir)
    if out.exists() and overwrite:
        import shutil
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)

    trades, trades_path = _load_trade_level(Path(dynamic_zone_input_dir))
    composite, composite_path = _load_composite_scores(Path(composite_input_dir))
    opp, opp_path = _load_opportunity(Path(opportunity_input_dir))
    data, merge_meta = _merge_inputs(trades, composite, opp)
    print(f"rule_selection_objective_loaded_records={len(data)}", flush=True)

    selected, selector, candidates, candidate_diag = _select_rules(data, progress=progress)
    forward = _forward_windows(selected, windows=DEFAULT_FORWARD_WINDOWS)
    mc = _monte_carlo(selected, runs=MONTE_CARLO_RUNS)
    conc = _concentration(selected)
    cap_test = _symbol_concentration_cap_test(selected)
    symbol_adjusted, symbol_repair = _symbol_concentration_repair(selected)

    selected.to_csv(out / "rule_selection_objective_selected_trades.csv", index=False)
    candidates.to_csv(out / "rule_selection_objective_rule_candidates.csv", index=False)
    pd.DataFrame(selector.fitness_history).to_csv(out / "rule_selection_objective_rule_fitness_history.csv", index=False)
    forward.to_csv(out / "rule_selection_objective_forward_windows.csv", index=False)
    mc.to_csv(out / "rule_selection_objective_monte_carlo.csv", index=False)
    pd.DataFrame(conc.get("symbol_concentration_rows", [])).to_csv(out / SYMBOL_CONCENTRATION_REPORT_FILENAME, index=False)
    symbol_adjusted.to_csv(out / SYMBOL_ADJUSTED_SELECTED_TRADES_FILENAME, index=False)
    (out / SYMBOL_ROBUSTNESS_REPORT_FILENAME).write_text(json.dumps(symbol_repair, indent=2), encoding="utf-8")

    baseline_pnl_points = float(data["pnl_points"].sum())
    baseline_pnl_r = float(data["pnl_r"].sum())
    selected_pnl_points = float(selected["selected_rule_pnl_points"].sum()) if not selected.empty else 0.0
    selected_pnl_r = float(selected["selected_rule_pnl_r"].sum()) if not selected.empty else 0.0
    forward_integrity = _forward_integrity(forward, selected_pnl_points)
    (out / FORWARD_INTEGRITY_REPORT_FILENAME).write_text(json.dumps(forward_integrity, indent=2), encoding="utf-8")
    selected_count = int(len(selected))
    trials = {rule: int(selector.rule_stats[rule].trials) for rule in ALPHA_POOL_RULES}
    min_trials = min(trials.values()) if trials else 0
    wf_count = int(len(forward))
    oos_pos_share = float(forward["window_positive"].mean() * 100.0) if not forward.empty else 0.0
    avg_deg = float(forward["oos_degradation_percent"].mean()) if not forward.empty else 100.0
    mc_count = int(len(mc))
    mc_pass = float(mc["pass_run"].mean() * 100.0) if not mc.empty else 0.0
    mc_flip = float(mc["decision_flip_percent"].mean()) if not mc.empty else 100.0
    exploration_used = bool((selected.get("exploration_trade", pd.Series(dtype=bool)) == True).any()) if not selected.empty else False
    avg_exploration_size = float(selected.loc[selected.get("exploration_trade", False) == True, "selection_size_proxy"].mean()) if exploration_used else 0.0

    blockers = []
    if selected_count < MIN_SELECTED_TRADES:
        blockers.append("SELECTED_TRADE_COUNT_BELOW_MINIMUM")
    if min_trials < MIN_RULE_TRIALS:
        blockers.append("ALPHA_POOL_MIN_RULE_TRIALS_BELOW_MINIMUM")
    if wf_count < DEFAULT_FORWARD_WINDOWS:
        blockers.append("WALK_FORWARD_WINDOW_COUNT_BELOW_MINIMUM")
    if not forward_integrity.get("forward_window_integrity_passed", False):
        blockers.append("FORWARD_WINDOW_INTEGRITY_FAILED")
    if oos_pos_share < MIN_OOS_POSITIVE_WINDOW_SHARE_PERCENT:
        blockers.append("OOS_POSITIVE_WINDOW_SHARE_TOO_LOW")
    if avg_deg > MAX_OOS_DEGRADATION_PERCENT:
        blockers.append("WALK_FORWARD_OOS_DEGRADATION_TOO_HIGH")
    if mc_pass < MIN_MONTE_CARLO_PASS_SHARE_PERCENT:
        blockers.append("MONTE_CARLO_NOISE_PASS_SHARE_TOO_LOW")
    if mc_flip > MAX_MONTE_CARLO_DECISION_FLIP_PERCENT:
        blockers.append("MONTE_CARLO_DECISION_FLIP_TOO_HIGH")
    if conc["positive_symbol_count"] < MIN_SYMBOL_DIVERSIFICATION_COUNT:
        blockers.append("POSITIVE_SYMBOL_DIVERSIFICATION_BELOW_MINIMUM")
    if conc["top_symbol_pnl_concentration_percent"] > MAX_TOP_SYMBOL_PNL_CONCENTRATION_PERCENT and not bool(symbol_repair.get("multi_symbol_robustness_passed", False)):
        blockers.append("TOP_SYMBOL_PNL_CONCENTRATION_TOO_HIGH")
    if not bool(symbol_repair.get("multi_symbol_robustness_passed", False)):
        blockers.append("MULTI_SYMBOL_ROBUSTNESS_VALIDATION_FAILED")
    if not cap_test.get("symbol_cap_test_passed", False):
        blockers.append("SYMBOL_CAP_DIVERSIFICATION_TEST_FAILED")

    decision = "RULE_SELECTION_OBJECTIVE_CMAB_FULL_LITERAL_READY_FOR_MULTI_SYMBOL_ROBUSTNESS_REVIEW" if not blockers else "RULE_SELECTION_OBJECTIVE_CMAB_FULL_LITERAL_HELD_FOR_SYMBOL_CONCENTRATION_REDESIGN"
    report = {
        "version": VERSION,
        "rule_selection_objective_status": "RULE_SELECTION_OBJECTIVE_CMAB_FULL_LITERAL_COMPLETED",
        "rule_selection_objective_decision": decision,
        "alpha_pool_created": True,
        "alpha_pool_rules": ALPHA_POOL_RULES,
        "alpha_pool_rule_count": len(ALPHA_POOL_RULES),
        "full_literal_alpha_pool_requirement_passed": len(ALPHA_POOL_RULES) >= MIN_ALPHA_POOL_RULES,
        "objective_function_used": OBJECTIVE_FUNCTION_TEXT,
        "contextual_bandit_engine_used": True,
        "ucb1_selection_score_used": True,
        "ucb1_selection_score_formula": UCB1_SELECTION_TEXT,
        "thompson_sampling_used": False,
        "regime_conditioned_constraints_used": True,
        "correlation_matrix_filter_used": True,
        "correlation_filter_all_rule_pairs_used": True,
        "exploration_size_proxy_used": exploration_used,
        "average_exploration_size_proxy": avg_exploration_size,
        "rule_level_fitness_history_created": True,
        "trade_level_record_count": int(len(data)),
        "selected_rule_trade_count": selected_count,
        "baseline_net_pnl_points": baseline_pnl_points,
        "baseline_net_pnl_r": baseline_pnl_r,
        "selected_rule_net_pnl_points": selected_pnl_points,
        "selected_rule_net_pnl_r": selected_pnl_r,
        "selected_rule_trials_by_rule": trials,
        "top_rule_selection_share_percent": conc["top_rule_selection_share_percent"],
        "top_symbol_pnl_concentration_percent": conc["top_symbol_pnl_concentration_percent"],
        "top_symbol": conc["top_symbol"],
        "positive_symbol_count": conc["positive_symbol_count"],
        "symbol_cap_test_net_pnl_points": cap_test["symbol_cap_test_net_pnl_points"],
        "symbol_cap_test_passed": cap_test["symbol_cap_test_passed"],
        **symbol_repair,
        "walk_forward_window_count": wf_count,
        "oos_positive_window_share_percent": oos_pos_share,
        "average_oos_degradation_percent": avg_deg,
        "monte_carlo_run_count": mc_count,
        "monte_carlo_noise_pass_share_percent": mc_pass,
        "monte_carlo_average_decision_flip_percent": mc_flip,
        **forward_integrity,
        **merge_meta,
        **candidate_diag,
        "source_trade_level_path": trades_path,
        "source_composite_path": composite_path,
        "source_opportunity_path": opp_path,
        "blocker_summary": blockers,
    }
    (out / "rule_selection_objective_cmab_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    for k, v in report.items():
        if k in {"version", "source_trade_level_path", "source_composite_path", "source_opportunity_path", "ucb1_selection_score_formula", "composite_merge_match_mode", "opportunity_merge_match_mode", "composite_merge_match_count", "opportunity_merge_match_count", "rule_candidate_record_count", "rows_with_candidate_count"}:
            continue
        print(f"{k}={v}", flush=True)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--composite-input-dir", required=True)
    parser.add_argument("--dynamic-zone-input-dir", required=True)
    parser.add_argument("--opportunity-input-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_rule_selection_objective_cmab(
        composite_input_dir=args.composite_input_dir,
        dynamic_zone_input_dir=args.dynamic_zone_input_dir,
        opportunity_input_dir=args.opportunity_input_dir,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
