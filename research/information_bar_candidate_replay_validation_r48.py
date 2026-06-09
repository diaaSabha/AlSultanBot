"""Information-Bar Candidate Replay Validation.

Mega Step r48.9-r10
- Replays only the five r48.9-r9-r1 information-bar geometry candidates.
- Uses causal next-information-bar entry and fixed, non-tuned stop/target geometry from r9.
- Applies post-cost net-R accounting using tca_adjusted_cost_r_review_only when available.
- Does not tune parameters, change entry/exit logic, publish runtime parameters, create orders, start paper trading, or use private endpoints.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
import csv
import json
import math

import pandas as pd

VERSION = "0.45.7.48-r48.9-r10-r1"
STEP_NAME = "Information-Bar Candidate Replay Validation Source Contract Hotfix"

DEFAULT_GEOMETRY_DIR = Path("memory/institutional_atr_geometry_on_extended_information_bars")
DEFAULT_OUTPUT_DIR = Path("memory/information_bar_candidate_replay_validation")
DEFAULT_SOURCE_REPORT = DEFAULT_GEOMETRY_DIR / "r48_9_r9_r1_atr_extended_information_bar_geometry_report.json"
DEFAULT_CANDIDATES = DEFAULT_GEOMETRY_DIR / "r48_9_r9_r1_extended_information_bar_geometry_candidates.csv"
DEFAULT_GEOMETRY_ROWS = DEFAULT_GEOMETRY_DIR / "r48_9_r9_r1_atr_extended_information_bar_geometry_rows.csv"

REPORT_NAME = "r48_9_r10_information_bar_candidate_replay_report.json"
TRADES_NAME = "r48_9_r10_candidate_replay_trades.csv"
SUMMARY_NAME = "r48_9_r10_candidate_replay_summary.csv"
SCOPE_NAME = "r48_9_r10_candidate_scope_contract.csv"
AUDIT_NAME = "r48_9_r10_replay_integrity_audit.csv"

EXPECTED_CANDIDATE_COUNT = 5
FIXED_REPLAY_HORIZON_BARS = 3
MIN_REPLAY_TRADES_PER_CANDIDATE = 30
MIN_PROFIT_FACTOR_GATE = 1.05
MIN_EXPECTANCY_R_GATE = 0.0
MAX_DRAWDOWN_R_GATE = 8.0

REQUIRED_CANDIDATE_COLUMNS = {
    "symbol",
    "bar_type",
    "median_break_even_win_rate_percent",
    "information_bar_geometry_candidate_passed",
    "candidate_rank",
}

REQUIRED_GEOMETRY_COLUMNS = {
    "symbol",
    "bar_type",
    "bar_id",
    "open",
    "high",
    "low",
    "close",
    "warmup_complete",
    "effective_risk_pct",
    "cost_r",
    "tca_adjusted_cost_r_review_only",
    "stop_distance_pct_review_only",
    "target_reward_r_review_only",
    "source_timeframe_used",
    "event_clock_valid",
    "order_signal_created",
    "runtime_parameter_changed",
}

BANNED_KLINE_COLUMNS = {
    "interval",
    "timeframe",
    "kline_interval",
    "open_time",
    "close_time",
    "kline_open_time",
    "kline_close_time",
}

IMBALANCE_COLUMN_BY_BAR_TYPE = {
    "dollar_imbalance": "signed_dollar_imbalance",
    "volume_imbalance": "signed_volume_imbalance",
    "tick_imbalance": "signed_tick_imbalance",
}

SAFETY_FLAGS = {
    "private_endpoint_used": False,
    "signed_request_used": False,
    "account_endpoint_used": False,
    "order_endpoint_used": False,
    "withdrawal_endpoint_used": False,
    "api_key_required": False,
    "api_key_used": False,
    "order_intent_created": False,
    "paper_order_created": False,
    "real_order_created": False,
    "paper_trading_started": False,
    "live_trading": False,
    "runtime_parameters_published": False,
    "entry_logic_changed": False,
    "exit_logic_changed": False,
    "xgb_retrained": False,
    "sizing_modified": False,
    "symbol_filtering_changed": False,
}


def _bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y"}
    return bool(value)


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        f = float(value)
        if math.isnan(f) or math.isinf(f):
            return default
        return f
    except Exception:
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        if value is None:
            return default
        return int(float(value))
    except Exception:
        return default


def load_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, sort_keys=True)


def write_csv(path: Path, rows: Sequence[Dict[str, Any]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(fieldnames), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


@dataclass(frozen=True)
class ReplayConfig:
    expected_candidate_count: int = EXPECTED_CANDIDATE_COUNT
    replay_horizon_bars: int = FIXED_REPLAY_HORIZON_BARS
    min_replay_trades_per_candidate: int = MIN_REPLAY_TRADES_PER_CANDIDATE
    min_profit_factor_gate: float = MIN_PROFIT_FACTOR_GATE
    min_expectancy_r_gate: float = MIN_EXPECTANCY_R_GATE
    max_drawdown_r_gate: float = MAX_DRAWDOWN_R_GATE
    conservative_stop_first_on_ambiguous_bar: bool = True
    allow_candidate_expansion: bool = False
    allow_parameter_tuning: bool = False


@dataclass(frozen=True)
class CandidateKey:
    symbol: str
    bar_type: str


def validate_source_report(report: Dict[str, Any]) -> Tuple[bool, List[str]]:
    failures: List[str] = []
    if report.get("r48_9_r9_r1_status") != "INSTITUTIONAL_ATR_EXTENDED_INFORMATION_BAR_GEOMETRY_COMPLETED":
        failures.append("SOURCE_R9_R1_STATUS_NOT_COMPLETED")
    if report.get("r48_9_r9_r1_decision") != "INSTITUTIONAL_ATR_EXTENDED_INFORMATION_BAR_GEOMETRY_READY_FOR_INFORMATION_BAR_REPLAY_REVIEW_NO_RUNTIME_CHANGE":
        failures.append("SOURCE_R9_R1_DECISION_NOT_READY_FOR_REPLAY")
    if not _bool(report.get("information_bar_geometry_candidate_found")):
        failures.append("SOURCE_INFORMATION_BAR_GEOMETRY_CANDIDATE_NOT_FOUND")
    if int(report.get("candidate_count", 0) or 0) != EXPECTED_CANDIDATE_COUNT:
        failures.append(f"SOURCE_CANDIDATE_COUNT_NOT_{EXPECTED_CANDIDATE_COUNT}")
    for key, expected in {
        "replay_validation_executed": False,
        "runtime_parameters_published": False,
        "paper_order_created": False,
        "real_order_created": False,
        "paper_trading_started": False,
        "live_trading": False,
        "entry_logic_changed": False,
        "exit_logic_changed": False,
        "xgb_retrained": False,
        "sizing_modified": False,
        "symbol_filtering_changed": False,
    }.items():
        if _bool(report.get(key)) != expected:
            failures.append(f"SOURCE_GOVERNANCE_FLAG_MISMATCH:{key}")
    return not failures, failures


def validate_candidates(df: pd.DataFrame, cfg: ReplayConfig) -> Tuple[bool, List[str], List[CandidateKey]]:
    failures: List[str] = []
    missing = sorted(REQUIRED_CANDIDATE_COLUMNS - set(df.columns))
    if missing:
        failures.append("MISSING_CANDIDATE_COLUMNS:" + ",".join(missing))
    if df.empty:
        failures.append("CANDIDATE_FILE_EMPTY")
        return False, failures, []
    if len(df) != cfg.expected_candidate_count:
        failures.append(f"CANDIDATE_COUNT_MUST_EQUAL_{cfg.expected_candidate_count}:actual={len(df)}")
    if "information_bar_geometry_candidate_passed" in df.columns and not df["information_bar_geometry_candidate_passed"].map(_bool).all():
        failures.append("UNPASSED_GEOMETRY_CANDIDATE_PRESENT")
    keys: List[CandidateKey] = []
    seen = set()
    for _, row in df.iterrows():
        symbol = str(row.get("symbol", "")).strip()
        bar_type = str(row.get("bar_type", "")).strip()
        if not symbol or not bar_type:
            failures.append("BLANK_CANDIDATE_SYMBOL_OR_BAR_TYPE")
            continue
        if bar_type not in IMBALANCE_COLUMN_BY_BAR_TYPE:
            failures.append(f"UNSUPPORTED_CANDIDATE_BAR_TYPE:{bar_type}")
        key = (symbol, bar_type)
        if key in seen:
            failures.append(f"DUPLICATE_CANDIDATE:{symbol}:{bar_type}")
        seen.add(key)
        keys.append(CandidateKey(symbol=symbol, bar_type=bar_type))
    return not failures, failures, keys


def validate_geometry_rows(df: pd.DataFrame, candidate_keys: Sequence[CandidateKey]) -> Tuple[bool, List[str]]:
    """Validate replay source rows without making non-replayable warmup gaps fatal.

    r48.9-r10-r1 narrows numeric risk-geometry validation to rows that can
    actually become replay signal rows: the exact candidate symbol/bar_type
    pairs with warmup_complete=True.  Earlier r10 incorrectly failed the whole
    replay when non-candidate or non-warmup rows contained blank/NaN risk fields
    produced by ATR warmup mechanics.  That was an integrity bug, not an edge
    result.
    """
    failures: List[str] = []
    missing = sorted(REQUIRED_GEOMETRY_COLUMNS - set(df.columns))
    if missing:
        failures.append("MISSING_GEOMETRY_COLUMNS:" + ",".join(missing))
    banned = sorted(BANNED_KLINE_COLUMNS.intersection(set(df.columns)))
    if banned:
        failures.append("BANNED_KLINE_COLUMNS_DETECTED:" + ",".join(banned))
    if df.empty:
        failures.append("GEOMETRY_ROWS_EMPTY")
        return False, failures
    if missing:
        return False, failures

    # Governance and event-clock integrity remain global checks.
    if "source_timeframe_used" in df.columns and df["source_timeframe_used"].map(_bool).any():
        failures.append("FIXED_TIMEFRAME_SOURCE_USED_IN_GEOMETRY_ROWS")
    if "event_clock_valid" in df.columns and not df["event_clock_valid"].map(_bool).all():
        failures.append("INVALID_EVENT_CLOCK_ROWS_PRESENT")
    for flag in ["order_signal_created", "runtime_parameter_changed"]:
        if flag in df.columns and df[flag].map(_bool).any():
            failures.append(f"FORBIDDEN_SOURCE_FLAG_TRUE:{flag}")

    candidate_set = {(k.symbol, k.bar_type) for k in candidate_keys}
    symbol_series = df.get("symbol", pd.Series(dtype=str)).astype(str)
    bar_type_series = df.get("bar_type", pd.Series(dtype=str)).astype(str)
    row_set = set(zip(symbol_series, bar_type_series))
    candidate_mask = pd.Series(False, index=df.index)
    for symbol, bar_type in sorted(candidate_set):
        pair_mask = (symbol_series == symbol) & (bar_type_series == bar_type)
        candidate_mask = candidate_mask | pair_mask
        if (symbol, bar_type) not in row_set:
            failures.append(f"NO_GEOMETRY_ROWS_FOR_CANDIDATE:{symbol}:{bar_type}")
        elif not df.loc[pair_mask, "warmup_complete"].map(_bool).any():
            failures.append(f"NO_WARMUP_GEOMETRY_ROWS_FOR_CANDIDATE:{symbol}:{bar_type}")

    candidate_df = df.loc[candidate_mask].copy()
    if candidate_df.empty:
        failures.append("NO_CANDIDATE_GEOMETRY_ROWS_AFTER_SCOPE_FILTER")
        return False, failures

    # Price path must be numeric for candidate rows because future bars define entry/exit.
    for col in ["open", "high", "low", "close"]:
        values = pd.to_numeric(candidate_df[col], errors="coerce")
        if values.isna().any():
            failures.append(f"NON_NUMERIC_CANDIDATE_{col.upper()}_PRESENT")
        if (values <= 0).any():
            failures.append(f"NON_POSITIVE_CANDIDATE_{col.upper()}_PRESENT")

    # Risk/cost/stop fields are only required on warmup-complete candidate signal rows.
    warmup_candidate_df = candidate_df.loc[candidate_df["warmup_complete"].map(_bool)].copy()
    if warmup_candidate_df.empty:
        failures.append("NO_WARMUP_CANDIDATE_ROWS_FOR_REPLAY")
    else:
        for col in ["effective_risk_pct", "stop_distance_pct_review_only", "target_reward_r_review_only"]:
            values = pd.to_numeric(warmup_candidate_df[col], errors="coerce")
            if values.isna().any():
                failures.append(f"NON_NUMERIC_REPLAYABLE_{col.upper()}_PRESENT")
            if (values <= 0).any():
                failures.append(f"NON_POSITIVE_REPLAYABLE_{col.upper()}_PRESENT")
        cost_values = pd.to_numeric(warmup_candidate_df["cost_r"], errors="coerce")
        if cost_values.isna().all():
            failures.append("NO_NUMERIC_REPLAYABLE_COST_R_PRESENT")
        elif (cost_values.dropna() < 0).any():
            failures.append("NEGATIVE_REPLAYABLE_COST_R_PRESENT")
        if "tca_adjusted_cost_r_review_only" in warmup_candidate_df.columns:
            tca_cost_values = pd.to_numeric(warmup_candidate_df["tca_adjusted_cost_r_review_only"], errors="coerce")
            if not tca_cost_values.dropna().empty and (tca_cost_values.dropna() < 0).any():
                failures.append("NEGATIVE_REPLAYABLE_TCA_ADJUSTED_COST_R_PRESENT")

    for bar_type, imbalance_col in IMBALANCE_COLUMN_BY_BAR_TYPE.items():
        if any(k.bar_type == bar_type for k in candidate_keys) and imbalance_col not in df.columns:
            failures.append(f"MISSING_IMBALANCE_DIRECTION_COLUMN:{imbalance_col}")
    return not failures, failures


def _direction_from_row(row: pd.Series, bar_type: str) -> Optional[str]:
    col = IMBALANCE_COLUMN_BY_BAR_TYPE.get(bar_type)
    if not col or col not in row.index:
        return None
    val = _safe_float(row.get(col), 0.0)
    if val > 0:
        return "LONG"
    if val < 0:
        return "SHORT"
    return None


def _max_drawdown_r(net_rs: Sequence[float]) -> float:
    peak = 0.0
    cum = 0.0
    max_dd = 0.0
    for r in net_rs:
        cum += float(r)
        peak = max(peak, cum)
        max_dd = max(max_dd, peak - cum)
    return round(float(max_dd), 10)


def _profit_factor(net_rs: Sequence[float]) -> float:
    gains = sum(r for r in net_rs if r > 0)
    losses = -sum(r for r in net_rs if r < 0)
    if losses <= 0:
        return 999999.0 if gains > 0 else 0.0
    return float(gains / losses)


def _simulate_trade(
    signal_row: pd.Series,
    future_rows: pd.DataFrame,
    direction: str,
    cfg: ReplayConfig,
) -> Dict[str, Any]:
    entry_row = future_rows.iloc[0]
    horizon_rows = future_rows.iloc[: cfg.replay_horizon_bars]
    entry_price = _safe_float(entry_row.get("open"), _safe_float(entry_row.get("close"), 0.0))
    risk_pct = _safe_float(signal_row.get("effective_risk_pct"), 0.0)
    stop_pct = _safe_float(signal_row.get("stop_distance_pct_review_only"), risk_pct)
    target_r = _safe_float(signal_row.get("target_reward_r_review_only"), 1.35)
    cost_r = _safe_float(signal_row.get("tca_adjusted_cost_r_review_only"), _safe_float(signal_row.get("cost_r"), 0.0))
    if entry_price <= 0 or risk_pct <= 0 or stop_pct <= 0 or target_r <= 0:
        return {"trade_valid": False, "invalid_reason": "INVALID_ENTRY_OR_RISK_GEOMETRY"}

    if direction == "LONG":
        stop_price = entry_price * (1.0 - stop_pct / 100.0)
        target_price = entry_price * (1.0 + (stop_pct * target_r) / 100.0)
    else:
        stop_price = entry_price * (1.0 + stop_pct / 100.0)
        target_price = entry_price * (1.0 - (stop_pct * target_r) / 100.0)

    exit_price = _safe_float(horizon_rows.iloc[-1].get("close"), entry_price)
    exit_bar_id = horizon_rows.iloc[-1].get("bar_id")
    exit_reason = "HORIZON_EXIT"
    ambiguous_stop_first = False

    for _, row in horizon_rows.iterrows():
        hi = _safe_float(row.get("high"), 0.0)
        lo = _safe_float(row.get("low"), 0.0)
        if direction == "LONG":
            stop_hit = lo <= stop_price
            target_hit = hi >= target_price
            if stop_hit and target_hit:
                exit_price = stop_price
                exit_reason = "AMBIGUOUS_STOP_FIRST"
                ambiguous_stop_first = True
            elif stop_hit:
                exit_price = stop_price
                exit_reason = "STOP_LOSS"
            elif target_hit:
                exit_price = target_price
                exit_reason = "TAKE_PROFIT"
        else:
            stop_hit = hi >= stop_price
            target_hit = lo <= target_price
            if stop_hit and target_hit:
                exit_price = stop_price
                exit_reason = "AMBIGUOUS_STOP_FIRST"
                ambiguous_stop_first = True
            elif stop_hit:
                exit_price = stop_price
                exit_reason = "STOP_LOSS"
            elif target_hit:
                exit_price = target_price
                exit_reason = "TAKE_PROFIT"
        if exit_reason != "HORIZON_EXIT":
            exit_bar_id = row.get("bar_id")
            break

    if direction == "LONG":
        gross_return_pct = (exit_price / entry_price - 1.0) * 100.0
    else:
        gross_return_pct = (entry_price / exit_price - 1.0) * 100.0
    gross_r = gross_return_pct / risk_pct if risk_pct > 0 else 0.0
    net_r = gross_r - cost_r
    return {
        "trade_valid": True,
        "entry_price": round(entry_price, 12),
        "exit_price": round(exit_price, 12),
        "entry_bar_id": entry_row.get("bar_id"),
        "exit_bar_id": exit_bar_id,
        "exit_reason": exit_reason,
        "direction": direction,
        "risk_pct": round(risk_pct, 12),
        "stop_distance_pct": round(stop_pct, 12),
        "target_reward_r": round(target_r, 12),
        "stop_price": round(stop_price, 12),
        "target_price": round(target_price, 12),
        "gross_return_pct": round(gross_return_pct, 12),
        "gross_r": round(gross_r, 12),
        "post_cost_r": round(cost_r, 12),
        "net_r": round(net_r, 12),
        "win_after_cost": net_r > 0,
        "ambiguous_stop_first": ambiguous_stop_first,
        "invalid_reason": "",
    }


def replay_candidate(
    df: pd.DataFrame,
    candidate: CandidateKey,
    candidate_meta: Dict[str, Any],
    cfg: ReplayConfig,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    cdf = df[(df["symbol"].astype(str) == candidate.symbol) & (df["bar_type"].astype(str) == candidate.bar_type)].copy()
    cdf["bar_id_sort"] = pd.to_numeric(cdf["bar_id"], errors="coerce")
    cdf = cdf.sort_values(["bar_id_sort", "bar_id"]).reset_index(drop=True)
    trades: List[Dict[str, Any]] = []
    for i in range(0, max(0, len(cdf) - cfg.replay_horizon_bars)):
        signal_row = cdf.iloc[i]
        if not _bool(signal_row.get("warmup_complete")):
            continue
        direction = _direction_from_row(signal_row, candidate.bar_type)
        if direction is None:
            continue
        future_rows = cdf.iloc[i + 1 : i + 1 + cfg.replay_horizon_bars]
        if len(future_rows) < cfg.replay_horizon_bars:
            continue
        trade = _simulate_trade(signal_row, future_rows, direction, cfg)
        trade.update(
            {
                "symbol": candidate.symbol,
                "bar_type": candidate.bar_type,
                "signal_bar_id": signal_row.get("bar_id"),
                "signal_event_time_ms": signal_row.get("end_time_ms"),
                "causal_next_bar_entry": True,
                "fixed_replay_horizon_bars": cfg.replay_horizon_bars,
                "parameter_tuning_used": False,
                "entry_logic_changed": False,
                "exit_logic_changed": False,
                "runtime_publish_allowed": False,
                "order_creation_allowed": False,
                "proxy_used": False,
            }
        )
        if trade.get("trade_valid"):
            trades.append(trade)
    summary = summarize_candidate_trades(trades, candidate, candidate_meta, cfg)
    return trades, summary


def summarize_candidate_trades(
    trades: Sequence[Dict[str, Any]],
    candidate: CandidateKey,
    candidate_meta: Dict[str, Any],
    cfg: ReplayConfig,
) -> Dict[str, Any]:
    net_rs = [_safe_float(t.get("net_r"), 0.0) for t in trades if t.get("trade_valid")]
    trade_count = len(net_rs)
    win_count = sum(1 for r in net_rs if r > 0)
    loss_count = sum(1 for r in net_rs if r <= 0)
    win_rate = (win_count / trade_count * 100.0) if trade_count else 0.0
    pf = _profit_factor(net_rs)
    expectancy = sum(net_rs) / trade_count if trade_count else 0.0
    net_total = sum(net_rs)
    max_dd = _max_drawdown_r(net_rs)
    breakeven = _safe_float(candidate_meta.get("median_break_even_win_rate_percent"), 100.0)
    median_cost_r = _safe_float(candidate_meta.get("median_tca_adjusted_cost_r_review_only"), _safe_float(candidate_meta.get("median_cost_r"), 0.0))
    candidate_passed = (
        trade_count >= cfg.min_replay_trades_per_candidate
        and win_rate >= breakeven
        and pf >= cfg.min_profit_factor_gate
        and expectancy > cfg.min_expectancy_r_gate
        and max_dd <= cfg.max_drawdown_r_gate
    )
    blockers: List[str] = []
    if trade_count < cfg.min_replay_trades_per_candidate:
        blockers.append("INSUFFICIENT_REPLAY_TRADES")
    if win_rate < breakeven:
        blockers.append("WIN_RATE_BELOW_POST_COST_BREAK_EVEN")
    if pf < cfg.min_profit_factor_gate:
        blockers.append("PROFIT_FACTOR_BELOW_GATE")
    if expectancy <= cfg.min_expectancy_r_gate:
        blockers.append("EXPECTANCY_R_NOT_POSITIVE")
    if max_dd > cfg.max_drawdown_r_gate:
        blockers.append("MAX_DRAWDOWN_R_ABOVE_GATE")
    return {
        "symbol": candidate.symbol,
        "bar_type": candidate.bar_type,
        "candidate_rank": candidate_meta.get("candidate_rank", ""),
        "replay_trade_count": trade_count,
        "win_count": win_count,
        "loss_count": loss_count,
        "post_cost_win_rate_percent": round(win_rate, 10),
        "candidate_break_even_win_rate_percent": round(breakeven, 10),
        "post_cost_profit_factor": round(pf, 10),
        "post_cost_expectancy_r": round(expectancy, 10),
        "post_cost_net_r": round(net_total, 10),
        "post_cost_max_drawdown_r": round(max_dd, 10),
        "median_tca_adjusted_cost_r_review_only": round(median_cost_r, 12),
        "fixed_replay_horizon_bars": cfg.replay_horizon_bars,
        "min_replay_trades_gate": cfg.min_replay_trades_per_candidate,
        "min_profit_factor_gate": cfg.min_profit_factor_gate,
        "max_drawdown_r_gate": cfg.max_drawdown_r_gate,
        "information_bar_replay_candidate_passed": candidate_passed,
        "blocker_summary": blockers,
    }


def build_scope_contract(
    candidates: Sequence[CandidateKey],
    candidate_df: pd.DataFrame,
    replay_keys: Sequence[CandidateKey],
) -> List[Dict[str, Any]]:
    source_set = {(c.symbol, c.bar_type) for c in candidates}
    replay_set = {(c.symbol, c.bar_type) for c in replay_keys}
    rows: List[Dict[str, Any]] = []
    for _, row in candidate_df.iterrows():
        key = (str(row.get("symbol")), str(row.get("bar_type")))
        rows.append(
            {
                "symbol": key[0],
                "bar_type": key[1],
                "candidate_rank": row.get("candidate_rank", ""),
                "source_candidate_present": key in source_set,
                "replayed_candidate_present": key in replay_set,
                "expanded_candidate": False,
                "candidate_scope_preserved": key in replay_set,
                "parameter_tuning_used": False,
                "entry_logic_changed": False,
                "exit_logic_changed": False,
                "order_creation_allowed": False,
                "runtime_publish_allowed": False,
            }
        )
    for key in sorted(replay_set - source_set):
        rows.append(
            {
                "symbol": key[0],
                "bar_type": key[1],
                "candidate_rank": "",
                "source_candidate_present": False,
                "replayed_candidate_present": True,
                "expanded_candidate": True,
                "candidate_scope_preserved": False,
                "parameter_tuning_used": False,
                "entry_logic_changed": False,
                "exit_logic_changed": False,
                "order_creation_allowed": False,
                "runtime_publish_allowed": False,
            }
        )
    return rows


def build_audit_rows(report: Dict[str, Any]) -> List[Dict[str, Any]]:
    checks = [
        ("source_r9_report_loaded", report.get("source_r9_report_loaded"), ""),
        ("source_r9_ready_for_replay", report.get("source_r9_ready_for_replay"), ";".join(report.get("source_report_failures", []))),
        ("candidate_count_exactly_five", report.get("source_candidate_count") == EXPECTED_CANDIDATE_COUNT, ""),
        ("candidate_scope_preserved", report.get("candidate_scope_preserved"), ""),
        ("candidate_expansion_not_allowed", report.get("expanded_candidate_count") == 0, ""),
        ("fixed_information_bar_replay_horizon_used", report.get("fixed_replay_horizon_bars") == FIXED_REPLAY_HORIZON_BARS, ""),
        ("causal_next_bar_entry_used", report.get("causal_next_bar_entry_used"), ""),
        ("post_cost_net_r_used", report.get("post_cost_net_r_used"), ""),
        ("conservative_stop_first_used", report.get("conservative_stop_first_on_ambiguous_bar"), ""),
        ("parameter_tuning_not_used", not report.get("parameter_tuning_used"), ""),
        ("entry_exit_logic_not_changed", not report.get("entry_logic_changed") and not report.get("exit_logic_changed"), ""),
        ("replay_validation_executed", report.get("replay_validation_executed"), ""),
        ("runtime_publish_not_allowed", not report.get("runtime_parameters_published"), ""),
        ("orders_not_created", not report.get("paper_order_created") and not report.get("real_order_created") and not report.get("order_intent_created"), ""),
        ("paper_start_not_allowed", not report.get("paper_trading_started"), ""),
        ("private_endpoint_not_used", not report.get("private_endpoint_used") and not report.get("signed_request_used"), ""),
    ]
    return [
        {"check_name": name, "passed": bool(passed), "failure_summary": "" if passed else failure}
        for name, passed, failure in checks
    ]


def run_information_bar_candidate_replay(
    source_report_path: Path = DEFAULT_SOURCE_REPORT,
    candidates_path: Path = DEFAULT_CANDIDATES,
    geometry_rows_path: Path = DEFAULT_GEOMETRY_ROWS,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    cfg: ReplayConfig = ReplayConfig(),
    overwrite: bool = False,
) -> Dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / REPORT_NAME
    trades_path = output_dir / TRADES_NAME
    summary_path = output_dir / SUMMARY_NAME
    scope_path = output_dir / SCOPE_NAME
    audit_path = output_dir / AUDIT_NAME
    if report_path.exists() and not overwrite:
        raise FileExistsError(f"output already exists: {report_path}")

    source_report_loaded = source_report_path.exists()
    source_report: Dict[str, Any] = {}
    source_report_ok = False
    source_report_failures: List[str] = []
    if source_report_loaded:
        source_report = load_json(source_report_path)
        source_report_ok, source_report_failures = validate_source_report(source_report)
    else:
        source_report_failures.append(f"SOURCE_REPORT_MISSING:{source_report_path}")

    candidates_present = candidates_path.exists()
    geometry_present = geometry_rows_path.exists()
    candidate_df = pd.read_csv(candidates_path) if candidates_present else pd.DataFrame()
    geometry_df = pd.read_csv(geometry_rows_path) if geometry_present else pd.DataFrame()

    candidate_ok = False
    candidate_failures: List[str] = []
    candidate_keys: List[CandidateKey] = []
    if candidates_present:
        candidate_ok, candidate_failures, candidate_keys = validate_candidates(candidate_df, cfg)
    else:
        candidate_failures.append(f"CANDIDATE_FILE_MISSING:{candidates_path}")

    geometry_ok = False
    geometry_failures: List[str] = []
    if geometry_present and candidate_keys:
        geometry_ok, geometry_failures = validate_geometry_rows(geometry_df, candidate_keys)
    elif not geometry_present:
        geometry_failures.append(f"GEOMETRY_ROWS_FILE_MISSING:{geometry_rows_path}")

    all_source_failures = source_report_failures + candidate_failures + geometry_failures
    source_ready = source_report_ok and candidate_ok and geometry_ok

    trades: List[Dict[str, Any]] = []
    summaries: List[Dict[str, Any]] = []
    replay_keys: List[CandidateKey] = []
    if source_ready:
        candidate_meta = {
            (str(row.get("symbol")), str(row.get("bar_type"))): row.to_dict()
            for _, row in candidate_df.iterrows()
        }
        for key in candidate_keys:
            c_trades, c_summary = replay_candidate(geometry_df, key, candidate_meta[(key.symbol, key.bar_type)], cfg)
            trades.extend(c_trades)
            summaries.append(c_summary)
            replay_keys.append(key)

    scope_rows = build_scope_contract(candidate_keys, candidate_df if candidates_present else pd.DataFrame(), replay_keys)
    expanded_candidate_count = sum(1 for r in scope_rows if _bool(r.get("expanded_candidate")))
    candidate_scope_preserved = source_ready and expanded_candidate_count == 0 and len(replay_keys) == len(candidate_keys) == cfg.expected_candidate_count
    pass_count = sum(1 for s in summaries if _bool(s.get("information_bar_replay_candidate_passed")))
    replay_trade_count = len(trades)
    blockers: List[str] = []
    if not source_ready:
        blockers.append("SOURCE_CONTRACT_FAILURES_PRESENT")
    if expanded_candidate_count:
        blockers.append("CANDIDATE_SCOPE_EXPANSION_DETECTED")
    if source_ready and replay_trade_count <= 0:
        blockers.append("NO_REPLAY_TRADES_CREATED")
    if source_ready and pass_count <= 0:
        blockers.append("NO_INFORMATION_BAR_CANDIDATE_PASSED_POST_COST_REPLAY")

    decision = (
        "INFORMATION_BAR_CANDIDATE_REPLAY_READY_FOR_OOS_WALK_FORWARD_NO_RUNTIME_CHANGE"
        if not blockers and pass_count > 0
        else "INFORMATION_BAR_CANDIDATE_REPLAY_FAILED_EDGE_NOT_PROVEN_NO_RUNTIME_CHANGE"
    )
    status = "INFORMATION_BAR_CANDIDATE_REPLAY_VALIDATION_COMPLETED"
    report: Dict[str, Any] = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "r48_9_r10_status": status,
        "r48_9_r10_decision": decision,
        "r48_9_r10_passed": not blockers and pass_count > 0,
        "source_r9_report_loaded": source_report_loaded,
        "source_r9_ready_for_replay": source_report_ok,
        "source_report_failures": source_report_failures,
        "candidate_contract_passed": candidate_ok,
        "candidate_failures": candidate_failures,
        "geometry_rows_contract_passed": geometry_ok,
        "geometry_failures": geometry_failures,
        "source_ready": source_ready,
        "source_candidate_count": int(len(candidate_df)) if candidates_present else 0,
        "expected_candidate_count": cfg.expected_candidate_count,
        "replay_candidate_count": len(replay_keys),
        "expanded_candidate_count": expanded_candidate_count,
        "candidate_scope_preserved": candidate_scope_preserved,
        "replay_trade_count": replay_trade_count,
        "candidate_pass_count": pass_count,
        "candidate_fail_count": max(0, len(summaries) - pass_count),
        "fixed_replay_horizon_bars": cfg.replay_horizon_bars,
        "causal_next_bar_entry_used": True,
        "post_cost_net_r_used": True,
        "conservative_stop_first_on_ambiguous_bar": cfg.conservative_stop_first_on_ambiguous_bar,
        "parameter_tuning_used": cfg.allow_parameter_tuning,
        "entry_logic_changed": False,
        "exit_logic_changed": False,
        "candidate_thresholds_changed": False,
        "symbol_filtering_changed": False,
        "xgb_retrained": False,
        "sizing_modified": False,
        "replay_validation_executed": source_ready,
        "network_used": False,
        "public_network_requests_executed": False,
        "diagnostic_only": True,
        "review_only": True,
        "blocker_summary": blockers,
        "source_blocker_count": len(all_source_failures),
        "contract_audit_failure_count": 0,  # filled after audit rows created
        "trades_path": str(trades_path),
        "summary_path": str(summary_path),
        "candidate_scope_contract_path": str(scope_path),
        "contract_audit_path": str(audit_path),
        "report_path": str(report_path),
        **SAFETY_FLAGS,
    }
    audit_rows = build_audit_rows(report)
    report["contract_audit_failure_count"] = sum(1 for r in audit_rows if not _bool(r.get("passed")))
    if report["contract_audit_failure_count"]:
        report["blocker_summary"] = list(report["blocker_summary"]) + ["REPLAY_INTEGRITY_AUDIT_FAILURES_PRESENT"]
        report["r48_9_r10_passed"] = False
        report["r48_9_r10_decision"] = "INFORMATION_BAR_CANDIDATE_REPLAY_FAILED_INTEGRITY_AUDIT_NO_RUNTIME_CHANGE"

    trade_fields = [
        "symbol","bar_type","signal_bar_id","signal_event_time_ms","direction","entry_bar_id","exit_bar_id","entry_price","exit_price","exit_reason","risk_pct","stop_distance_pct","target_reward_r","stop_price","target_price","gross_return_pct","gross_r","post_cost_r","net_r","win_after_cost","ambiguous_stop_first","causal_next_bar_entry","fixed_replay_horizon_bars","parameter_tuning_used","entry_logic_changed","exit_logic_changed","runtime_publish_allowed","order_creation_allowed","proxy_used","trade_valid","invalid_reason"
    ]
    summary_fields = [
        "symbol","bar_type","candidate_rank","replay_trade_count","win_count","loss_count","post_cost_win_rate_percent","candidate_break_even_win_rate_percent","post_cost_profit_factor","post_cost_expectancy_r","post_cost_net_r","post_cost_max_drawdown_r","median_tca_adjusted_cost_r_review_only","fixed_replay_horizon_bars","min_replay_trades_gate","min_profit_factor_gate","max_drawdown_r_gate","information_bar_replay_candidate_passed","blocker_summary"
    ]
    scope_fields = [
        "symbol","bar_type","candidate_rank","source_candidate_present","replayed_candidate_present","expanded_candidate","candidate_scope_preserved","parameter_tuning_used","entry_logic_changed","exit_logic_changed","order_creation_allowed","runtime_publish_allowed"
    ]
    audit_fields = ["check_name", "passed", "failure_summary"]
    write_csv(trades_path, trades, trade_fields)
    write_csv(summary_path, summaries, summary_fields)
    write_csv(scope_path, scope_rows, scope_fields)
    write_csv(audit_path, audit_rows, audit_fields)
    write_json(report_path, report)
    return report
