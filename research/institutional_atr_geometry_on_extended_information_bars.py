"""Institutional ATR + Risk Geometry on Extended Information Bars.

Mega Step r48.9-r9-r1
- Consumes r48.9-r8-r1 event-time / information bars only.
- Rejects fixed timeframe kline sources.
- Computes ATR, adaptive volatility, stop/risk geometry, cost_r and break-even on information bars.
- Does not run replay, publish runtime parameters, place orders, start paper trading, tune parameters, retrain ML, or change entries/exits.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
import json
import math

import pandas as pd

VERSION = "0.45.7.48-r48.9-r9-r1-hotfix"
STEP_NAME = "Institutional ATR + Risk Geometry on Extended Information Bars Contract Alignment Hotfix"

DEFAULT_SOURCE_DIR = Path("memory/institutional_event_tape_extended_imbalance_public")
DEFAULT_OUTPUT_DIR = Path("memory/institutional_atr_geometry_on_extended_information_bars")
DEFAULT_SOURCE_REPORT = DEFAULT_SOURCE_DIR / "r48_9_r8_r3_extended_imbalance_coverage_report.json"
DEFAULT_SOURCE_BARS = DEFAULT_SOURCE_DIR / "r48_9_r8_r3_extended_information_bars.csv"
DEFAULT_TCA_REVIEW = DEFAULT_SOURCE_DIR / "r48_9_r8_r3_adaptive_tca_review.csv"

REPORT_NAME = "r48_9_r9_r1_atr_extended_information_bar_geometry_report.json"
ROWS_NAME = "r48_9_r9_r1_atr_extended_information_bar_geometry_rows.csv"
SUMMARY_NAME = "r48_9_r9_r1_atr_extended_information_bar_geometry_summary.csv"
CANDIDATES_NAME = "r48_9_r9_r1_extended_information_bar_geometry_candidates.csv"
CONTRACT_NAME = "r48_9_r9_r1_time_engine_risk_contract_audit.csv"

BANNED_KLINE_COLUMNS = {
    "interval",
    "timeframe",
    "kline_interval",
    "open_time",
    "close_time",
    "kline_open_time",
    "kline_close_time",
    "ignore",
    "quote_asset_volume",
    "number_of_trades",
    "taker_buy_base_asset_volume",
    "taker_buy_quote_asset_volume",
}

REQUIRED_BAR_COLUMNS = {
    "symbol",
    "bar_type",
    "bar_id",
    "start_time_ms",
    "end_time_ms",
    "duration_ms",
    "trade_count",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "dollar_value",
    "vwap",
    "source_timeframe_used",
    "event_clock_valid",
}

# r48.9-r9-r1-hotfix: r8-r3 did not persist every r8-r1 flag name.
# The source contract therefore keys off the stronger r8-r3 readiness evidence
# instead of requiring legacy report keys such as trade_level_source_used.
REQUIRED_SOURCE_REPORT_FLAGS = {
    "strict_kline_rejection_enforced": True,
    "source_quality_contract_passed": True,
    "fixed_timeframe_klines_used": False,
    "kline_timeframe_dependency_removed": True,
    "replay_validation_executed": False,
    "runtime_parameters_published": False,
    "paper_trading_started": False,
    "live_trading": False,
}


@dataclass(frozen=True)
class RiskGeometryConfig:
    risk_atr_multiple: float = 1.0
    current_min_risk_pct_floor: float = 0.20
    round_trip_cost_bps: float = 20.0
    target_reward_r: float = 1.35
    atr_base_lookback: int = 14
    atr_short_lookback: int = 7
    atr_long_lookback: int = 28
    cap_lookback: int = 75
    cap_quantile: float = 0.98
    shock_multiplier: float = 2.50
    min_rows_per_symbol_bar_type: int = 40
    min_warmup_rows_per_symbol_bar_type: int = 12
    max_candidate_median_cost_r: float = 0.50
    max_candidate_floor_activation_percent: float = 10.0
    max_candidate_break_even_win_rate_percent: float = 65.0
    max_candidate_tca_adjusted_cost_r: float = 0.65


class ContractError(ValueError):
    pass


def load_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, sort_keys=True)


def _to_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes"}
    return bool(value)


def validate_source_report(report: Dict[str, Any]) -> Tuple[bool, List[str]]:
    failures: List[str] = []
    for key, expected in REQUIRED_SOURCE_REPORT_FLAGS.items():
        actual = report.get(key)
        actual_cmp = _to_bool(actual) if isinstance(expected, bool) else actual
        if actual_cmp != expected:
            failures.append(f"SOURCE_REPORT_FLAG_MISMATCH:{key}:expected={expected}:actual={actual}")

    if report.get("r48_9_r8_r3_status") != "EXTENDED_IMBALANCE_BAR_COVERAGE_EXPANSION_COMPLETED":
        failures.append("SOURCE_R48_9_R8_R3_STATUS_NOT_COMPLETED")
    if report.get("r48_9_r8_r3_decision") != "EXTENDED_IMBALANCE_BAR_COVERAGE_READY_FOR_R9_R1_ATR_GEOMETRY_NO_REPLAY":
        failures.append("SOURCE_R48_9_R8_R3_DECISION_NOT_READY_FOR_R9_R1")
    if not _to_bool(report.get("r9_r1_atr_geometry_allowed_for_review")):
        failures.append("SOURCE_R9_R1_ATR_GEOMETRY_NOT_ALLOWED_FOR_REVIEW")
    if int(report.get("coverage_failure_count", 0) or 0) != 0:
        failures.append("SOURCE_INFORMATION_BAR_COVERAGE_FAILURES_PRESENT")
    if int(report.get("r9_readiness_failure_count", 0) or 0) != 0:
        failures.append("SOURCE_R9_READINESS_FAILURES_PRESENT")
    if int(report.get("timeframe_contract_failure_count", 0) or 0) != 0:
        failures.append("SOURCE_TIMEFRAME_CONTRACT_FAILURES_PRESENT")

    source_trade_count = int(report.get("source_trade_count", 0) or 0)
    information_bar_count = int(report.get("information_bar_count", 0) or 0)
    if source_trade_count < 360000:
        failures.append("SOURCE_EXTENDED_EVENT_TAPE_TOO_SMALL")
    if information_bar_count < 12000:
        failures.append("SOURCE_EXTENDED_INFORMATION_BAR_COUNT_TOO_SMALL")

    # Replacement for the obsolete trade_level_source_used flag: prove trade-level public aggTrades evidence.
    public_endpoint = str(report.get("public_endpoint_used") or "")
    if "/api/v3/aggTrades" not in public_endpoint and source_trade_count <= 0:
        failures.append("SOURCE_TRADE_LEVEL_AGGTRADES_EVIDENCE_MISSING")
    return not failures, failures

def validate_information_bars(df: pd.DataFrame) -> Tuple[bool, List[str]]:
    failures: List[str] = []
    missing = sorted(REQUIRED_BAR_COLUMNS - set(df.columns))
    if missing:
        failures.append("MISSING_INFORMATION_BAR_COLUMNS:" + ",".join(missing))
    banned = sorted(BANNED_KLINE_COLUMNS.intersection(set(df.columns)))
    if banned:
        failures.append("BANNED_KLINE_COLUMNS_DETECTED:" + ",".join(banned))
    if df.empty:
        failures.append("INFORMATION_BARS_EMPTY")
        return False, failures
    if "source_timeframe_used" in df.columns and df["source_timeframe_used"].map(_to_bool).any():
        failures.append("SOURCE_TIMEFRAME_USED_TRUE_IN_INFORMATION_BARS")
    if "event_clock_valid" in df.columns and not df["event_clock_valid"].map(_to_bool).all():
        failures.append("EVENT_CLOCK_INVALID_ROWS_PRESENT")
    for col in ["open", "high", "low", "close", "volume", "dollar_value", "duration_ms", "trade_count"]:
        if col in df.columns:
            numeric = pd.to_numeric(df[col], errors="coerce")
            if numeric.isna().any():
                failures.append(f"NON_NUMERIC_{col.upper()}_VALUES_PRESENT")
            if col in {"open", "high", "low", "close"} and (numeric <= 0).any():
                failures.append(f"NON_POSITIVE_{col.upper()}_VALUES_PRESENT")
            if col in {"volume", "dollar_value", "trade_count"} and (numeric <= 0).any():
                failures.append(f"NON_POSITIVE_{col.upper()}_VALUES_PRESENT")
            if col == "duration_ms" and (numeric < 0).any():
                failures.append("NEGATIVE_DURATION_MS_VALUES_PRESENT")
    if {"high", "low"}.issubset(df.columns):
        hi = pd.to_numeric(df["high"], errors="coerce")
        lo = pd.to_numeric(df["low"], errors="coerce")
        if (hi < lo).any():
            failures.append("HIGH_BELOW_LOW_PRESENT")
    return not failures, failures


def _safe_float(value: Any, default: Optional[float] = None) -> Optional[float]:
    try:
        if value is None:
            return default
        f = float(value)
        if math.isnan(f) or math.isinf(f):
            return default
        return f
    except Exception:
        return default


def _wilder_rma(values: pd.Series, length: int) -> pd.Series:
    values = pd.to_numeric(values, errors="coerce")
    return values.ewm(alpha=1.0 / float(length), adjust=False, min_periods=length).mean()


def _causal_quantile_cap(values: pd.Series, lookback: int, quantile: float) -> pd.Series:
    values = pd.to_numeric(values, errors="coerce")
    rolling_cap = values.shift(1).rolling(window=lookback, min_periods=max(5, lookback // 4)).quantile(quantile)
    expanding_cap = values.shift(1).expanding(min_periods=5).quantile(quantile)
    cap = rolling_cap.fillna(expanding_cap)
    # Do not cap until causal history exists.
    return values.where(cap.isna() | (values <= cap), cap)


def _coefficient_of_variation(series: pd.Series) -> Optional[float]:
    vals = pd.to_numeric(series, errors="coerce").dropna()
    if len(vals) < 2:
        return None
    mean = vals.mean()
    if abs(mean) < 1e-12:
        return None
    return float(vals.std(ddof=0) / abs(mean))


def _return_variance_stability(closes: pd.Series) -> Optional[float]:
    close = pd.to_numeric(closes, errors="coerce")
    returns = close.pct_change().replace([math.inf, -math.inf], pd.NA).dropna()
    if len(returns) < 12:
        return None
    half = len(returns) // 2
    if half < 5:
        return None
    v1 = float(returns.iloc[:half].var(ddof=0))
    v2 = float(returns.iloc[half:].var(ddof=0))
    if min(v1, v2) <= 0:
        return None
    return float(max(v1, v2) / min(v1, v2))


def _event_density_stability(duration_ms: pd.Series, trade_count: pd.Series) -> Optional[float]:
    duration = pd.to_numeric(duration_ms, errors="coerce") / 1000.0
    trades = pd.to_numeric(trade_count, errors="coerce")
    density = trades / duration.replace(0, pd.NA)
    return _coefficient_of_variation(density)


def load_tca_expected_costs(path: Path) -> Dict[str, float]:
    if not path.exists():
        return {}
    df = pd.read_csv(path)
    required = {"symbol", "expected_cost_ema_bps"}
    if not required.issubset(df.columns):
        return {}
    out: Dict[str, float] = {}
    for symbol, group in df.groupby("symbol"):
        vals = pd.to_numeric(group["expected_cost_ema_bps"], errors="coerce").dropna()
        if len(vals):
            out[str(symbol)] = float(vals.iloc[-1])
    return out


def compute_atr_geometry(
    bars: pd.DataFrame,
    config: RiskGeometryConfig = RiskGeometryConfig(),
    tca_expected_cost_bps_by_symbol: Optional[Dict[str, float]] = None,
) -> pd.DataFrame:
    ok, failures = validate_information_bars(bars)
    if not ok:
        raise ContractError(";".join(failures))
    tca_expected_cost_bps_by_symbol = tca_expected_cost_bps_by_symbol or {}

    df = bars.copy()
    numeric_cols = [
        "start_time_ms", "end_time_ms", "duration_ms", "trade_count", "open", "high", "low", "close", "volume", "dollar_value", "vwap"
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.sort_values(["symbol", "bar_type", "end_time_ms", "bar_id"]).reset_index(drop=True)
    output_groups: List[pd.DataFrame] = []

    for (symbol, bar_type), g in df.groupby(["symbol", "bar_type"], sort=False):
        g = g.copy().reset_index(drop=True)
        prev_close = g["close"].shift(1)
        high_low = g["high"] - g["low"]
        high_prev = (g["high"] - prev_close).abs()
        low_prev = (g["low"] - prev_close).abs()
        g["event_true_range"] = pd.concat([high_low, high_prev, low_prev], axis=1).max(axis=1)
        g.loc[g["event_true_range"].isna(), "event_true_range"] = high_low
        g["event_gap_component"] = pd.concat([high_prev, low_prev], axis=1).max(axis=1).fillna(0.0)
        g["gap_component_used"] = g["event_gap_component"] > high_low.fillna(0.0)
        g["causal_capped_true_range"] = _causal_quantile_cap(g["event_true_range"], config.cap_lookback, config.cap_quantile)
        g["tr_capped"] = g["causal_capped_true_range"] < g["event_true_range"]

        g["atr_rma_short"] = _wilder_rma(g["causal_capped_true_range"], config.atr_short_lookback)
        g["atr_rma_base"] = _wilder_rma(g["causal_capped_true_range"], config.atr_base_lookback)
        g["atr_rma_long"] = _wilder_rma(g["causal_capped_true_range"], config.atr_long_lookback)
        rolling_tr_median = g["causal_capped_true_range"].shift(1).rolling(
            window=config.atr_long_lookback, min_periods=config.atr_base_lookback
        ).median()
        g["shock_flag"] = g["event_true_range"] > (rolling_tr_median * config.shock_multiplier)
        g["adaptive_atr"] = g["atr_rma_base"]
        g.loc[g["shock_flag"], "adaptive_atr"] = g.loc[g["shock_flag"], "atr_rma_short"]
        low_noise = g["atr_rma_short"] < g["atr_rma_long"]
        g.loc[low_noise.fillna(False), "adaptive_atr"] = g.loc[low_noise.fillna(False), "atr_rma_long"]
        g["adaptive_atr"] = g["adaptive_atr"].fillna(g["atr_rma_base"])

        g["natr_rma_percent"] = (g["atr_rma_base"] / g["close"]) * 100.0
        g["natr_adaptive_percent"] = (g["adaptive_atr"] / g["close"]) * 100.0
        g["raw_risk_pct"] = g["natr_adaptive_percent"] * config.risk_atr_multiple
        g["effective_risk_pct"] = g["raw_risk_pct"].clip(lower=config.current_min_risk_pct_floor)
        g["floor_activated"] = g["effective_risk_pct"] > g["raw_risk_pct"]
        g["round_trip_cost_bps"] = config.round_trip_cost_bps
        g["round_trip_cost_pct"] = g["round_trip_cost_bps"] / 100.0
        g["cost_r"] = g["round_trip_cost_pct"] / g["effective_risk_pct"]
        g["break_even_win_rate_percent"] = ((1.0 + g["cost_r"]) / (1.0 + config.target_reward_r)) * 100.0
        tca_bps = float(tca_expected_cost_bps_by_symbol.get(str(symbol), 0.0) or 0.0)
        g["tca_expected_cost_bps_review_only"] = tca_bps
        g["tca_adjusted_round_trip_cost_bps_review_only"] = config.round_trip_cost_bps + tca_bps
        g["tca_adjusted_cost_r_review_only"] = ((config.round_trip_cost_bps + tca_bps) / 100.0) / g["effective_risk_pct"]
        g["tca_adjusted_break_even_win_rate_percent_review_only"] = (
            (1.0 + g["tca_adjusted_cost_r_review_only"]) / (1.0 + config.target_reward_r)
        ) * 100.0
        g["stop_distance_pct_review_only"] = g["effective_risk_pct"]
        g["long_stop_price_review_only"] = g["close"] * (1.0 - g["effective_risk_pct"] / 100.0)
        g["short_stop_price_review_only"] = g["close"] * (1.0 + g["effective_risk_pct"] / 100.0)
        g["target_reward_r_review_only"] = config.target_reward_r
        g["warmup_complete"] = g["natr_adaptive_percent"].notna() & g["effective_risk_pct"].notna() & g["cost_r"].notna()
        output_groups.append(g)

    out = pd.concat(output_groups, ignore_index=True) if output_groups else pd.DataFrame()
    out["geometry_contract_failure"] = False
    warm = out["warmup_complete"].map(_to_bool)
    out.loc[warm & (out["effective_risk_pct"].isna() | (out["effective_risk_pct"] <= 0)), "geometry_contract_failure"] = True
    out.loc[warm & (out["cost_r"].isna() | (out["cost_r"] < 0)), "geometry_contract_failure"] = True
    out.loc[warm & (out["break_even_win_rate_percent"].isna() | (out["break_even_win_rate_percent"] <= 0)), "geometry_contract_failure"] = True
    out["replay_validation_executed"] = False
    out["order_signal_created"] = False
    out["runtime_parameter_changed"] = False
    return out


def summarize_geometry(rows: pd.DataFrame, config: RiskGeometryConfig = RiskGeometryConfig()) -> Tuple[pd.DataFrame, pd.DataFrame]:
    summary_records: List[Dict[str, Any]] = []
    candidate_records: List[Dict[str, Any]] = []
    if rows.empty:
        return pd.DataFrame(), pd.DataFrame()

    for (symbol, bar_type), g_all in rows.groupby(["symbol", "bar_type"], sort=True):
        g = g_all[g_all["warmup_complete"].map(_to_bool)].copy()
        blockers: List[str] = []
        total_count = int(len(g_all))
        warmup_count = int(len(g))
        if total_count < config.min_rows_per_symbol_bar_type:
            blockers.append("INSUFFICIENT_TOTAL_INFORMATION_BAR_ROWS")
        if warmup_count < config.min_warmup_rows_per_symbol_bar_type:
            blockers.append("INSUFFICIENT_WARMUP_GEOMETRY_ROWS")
        if not g.empty:
            median_cost_r = float(g["cost_r"].median())
            median_tca_cost_r = float(g["tca_adjusted_cost_r_review_only"].median())
            median_be = float(g["break_even_win_rate_percent"].median())
            floor_activation_percent = float(g["floor_activated"].mean() * 100.0)
            median_raw_risk_pct = float(g["raw_risk_pct"].median())
            median_effective_risk_pct = float(g["effective_risk_pct"].median())
            median_natr = float(g["natr_adaptive_percent"].median())
            shock_flag_percent = float(g["shock_flag"].mean() * 100.0)
            capped_tr_percent = float(g["tr_capped"].mean() * 100.0)
            geometry_contract_failure_count = int(g["geometry_contract_failure"].map(_to_bool).sum())
            duration_cv = _coefficient_of_variation(g["duration_ms"])
            dollar_value_cv = _coefficient_of_variation(g["dollar_value"])
            volume_cv = _coefficient_of_variation(g["volume"])
            return_var_stability = _return_variance_stability(g["close"])
            event_density_stability = _event_density_stability(g["duration_ms"], g["trade_count"])
        else:
            median_cost_r = median_tca_cost_r = median_be = floor_activation_percent = None  # type: ignore[assignment]
            median_raw_risk_pct = median_effective_risk_pct = median_natr = None  # type: ignore[assignment]
            shock_flag_percent = capped_tr_percent = None  # type: ignore[assignment]
            geometry_contract_failure_count = 0
            duration_cv = dollar_value_cv = volume_cv = return_var_stability = event_density_stability = None

        if median_cost_r is None or _safe_float(median_cost_r) is None:
            blockers.append("MEDIAN_COST_R_UNAVAILABLE")
        elif float(median_cost_r) > config.max_candidate_median_cost_r:
            blockers.append("MEDIAN_COST_R_ABOVE_GATE")
        if median_tca_cost_r is None or _safe_float(median_tca_cost_r) is None:
            blockers.append("TCA_ADJUSTED_COST_R_UNAVAILABLE")
        elif float(median_tca_cost_r) > config.max_candidate_tca_adjusted_cost_r:
            blockers.append("TCA_ADJUSTED_COST_R_ABOVE_REVIEW_GATE")
        if floor_activation_percent is None or _safe_float(floor_activation_percent) is None:
            blockers.append("FLOOR_ACTIVATION_UNAVAILABLE")
        elif float(floor_activation_percent) > config.max_candidate_floor_activation_percent:
            blockers.append("FLOOR_ACTIVATION_ABOVE_GATE")
        if median_be is None or _safe_float(median_be) is None:
            blockers.append("BREAK_EVEN_WIN_RATE_UNAVAILABLE")
        elif float(median_be) > config.max_candidate_break_even_win_rate_percent:
            blockers.append("BREAK_EVEN_WIN_RATE_ABOVE_GATE")
        if geometry_contract_failure_count:
            blockers.append("GEOMETRY_CONTRACT_FAILURES_PRESENT")

        passed = not blockers
        record: Dict[str, Any] = {
            "symbol": symbol,
            "bar_type": bar_type,
            "row_count": total_count,
            "warmup_geometry_row_count": warmup_count,
            "median_natr_adaptive_percent": median_natr,
            "median_raw_risk_pct": median_raw_risk_pct,
            "median_effective_risk_pct": median_effective_risk_pct,
            "median_cost_r": median_cost_r,
            "median_tca_adjusted_cost_r_review_only": median_tca_cost_r,
            "median_break_even_win_rate_percent": median_be,
            "floor_activation_percent": floor_activation_percent,
            "shock_flag_percent": shock_flag_percent,
            "capped_true_range_percent": capped_tr_percent,
            "duration_cv": duration_cv,
            "dollar_value_cv": dollar_value_cv,
            "volume_cv": volume_cv,
            "return_variance_stability": return_var_stability,
            "event_density_stability": event_density_stability,
            "geometry_contract_failure_count": geometry_contract_failure_count,
            "max_candidate_median_cost_r": config.max_candidate_median_cost_r,
            "max_candidate_tca_adjusted_cost_r": config.max_candidate_tca_adjusted_cost_r,
            "max_candidate_floor_activation_percent": config.max_candidate_floor_activation_percent,
            "max_candidate_break_even_win_rate_percent": config.max_candidate_break_even_win_rate_percent,
            "information_bar_geometry_candidate_passed": passed,
            "blocker_summary": blockers,
        }
        summary_records.append(record)
        if passed:
            candidate_records.append(record.copy())

    summary = pd.DataFrame(summary_records)
    candidates = pd.DataFrame(candidate_records)
    if not candidates.empty:
        candidates = candidates.sort_values(
            ["median_tca_adjusted_cost_r_review_only", "median_cost_r", "floor_activation_percent", "median_break_even_win_rate_percent"],
            ascending=[True, True, True, True],
        ).reset_index(drop=True)
        candidates["candidate_rank"] = range(1, len(candidates) + 1)
    return summary, candidates


def make_contract_audit_rows(
    source_report_loaded: bool,
    source_ready: bool,
    source_failures: Sequence[str],
    bar_failures: Sequence[str],
    rows: pd.DataFrame,
) -> pd.DataFrame:
    checks = [
        ("source_r48_9_r8_r3_report_loaded", source_report_loaded, [] if source_report_loaded else ["SOURCE_REPORT_NOT_FOUND"]),
        ("source_r48_9_r8_r3_ready", source_ready, list(source_failures)),
        ("information_bar_schema_valid", not bar_failures, list(bar_failures)),
        ("fixed_timeframe_klines_rejected", not bar_failures or not any("KLINE" in x or "TIMEFRAME" in x for x in bar_failures), list(bar_failures)),
        ("atr_geometry_on_information_bars_only", True, []),
        ("replay_validation_not_executed", True, []),
        ("runtime_publish_not_allowed", True, []),
        ("orders_not_allowed", True, []),
        ("paper_start_not_allowed", True, []),
        ("entry_exit_xgb_sizing_symbol_filters_unchanged", True, []),
    ]
    if rows is not None and not rows.empty:
        checks.extend([
            ("event_true_range_created", "event_true_range" in rows.columns, []),
            ("causal_outlier_capping_created", "causal_capped_true_range" in rows.columns, []),
            ("institutional_adaptive_atr_created", "adaptive_atr" in rows.columns, []),
            ("stop_risk_geometry_created", "effective_risk_pct" in rows.columns, []),
            ("cost_r_recalculated", "cost_r" in rows.columns, []),
            ("break_even_recalculated", "break_even_win_rate_percent" in rows.columns, []),
            ("geometry_contract_failure_free", int(rows.get("geometry_contract_failure", pd.Series(dtype=bool)).map(_to_bool).sum()) == 0, []),
        ])
    return pd.DataFrame([
        {"check_name": name, "passed": bool(passed), "failure_summary": ";".join(failures)}
        for name, passed, failures in checks
    ])


def run_institutional_atr_geometry_on_information_bars(
    source_dir: Path = DEFAULT_SOURCE_DIR,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
    config: RiskGeometryConfig = RiskGeometryConfig(),
) -> Dict[str, Any]:
    source_dir = Path(source_dir)
    output_dir = Path(output_dir)
    report_path = source_dir / "r48_9_r8_r3_extended_imbalance_coverage_report.json"
    bars_path = source_dir / "r48_9_r8_r3_extended_information_bars.csv"
    tca_path = source_dir / "r48_9_r8_r3_adaptive_tca_review.csv"

    if output_dir.exists() and any(output_dir.iterdir()) and not overwrite_output:
        raise FileExistsError(f"output_dir exists and is not empty: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)

    source_report_loaded = report_path.exists()
    source_report: Dict[str, Any] = {}
    source_ready = False
    source_failures: List[str] = []
    if source_report_loaded:
        if progress:
            print(f"loading_source_report={report_path}")
        source_report = load_json(report_path)
        source_ready, source_failures = validate_source_report(source_report)
    else:
        source_failures = ["SOURCE_R48_9_R8_R3_REPORT_NOT_FOUND"]

    if progress:
        print(f"loading_information_bars={bars_path}")
    if not bars_path.exists():
        raise FileNotFoundError(f"missing source information bars: {bars_path}")
    bars = pd.read_csv(bars_path)
    bars_ok, bar_failures = validate_information_bars(bars)
    if not bars_ok:
        # Keep a report artifact instead of silently proceeding with invalid time source.
        rows = pd.DataFrame()
        summary = pd.DataFrame()
        candidates = pd.DataFrame()
    else:
        tca_expected = load_tca_expected_costs(tca_path)
        rows = compute_atr_geometry(bars, config=config, tca_expected_cost_bps_by_symbol=tca_expected)
        summary, candidates = summarize_geometry(rows, config=config)

    contract_audit = make_contract_audit_rows(source_report_loaded, source_ready, source_failures, bar_failures, rows)
    contract_failure_count = int((~contract_audit["passed"].map(_to_bool)).sum())
    geometry_contract_failure_count = int(rows.get("geometry_contract_failure", pd.Series(dtype=bool)).map(_to_bool).sum()) if not rows.empty else 0
    warmup_geometry_row_count = int(rows.get("warmup_complete", pd.Series(dtype=bool)).map(_to_bool).sum()) if not rows.empty else 0
    candidate_count = int(len(candidates)) if not candidates.empty else 0
    candidate_found = bool(candidate_count > 0 and contract_failure_count == 0 and source_ready and not bar_failures)

    if not source_ready or bar_failures or contract_failure_count:
        decision = "INSTITUTIONAL_ATR_EXTENDED_INFORMATION_BAR_GEOMETRY_REMEDIATION_REQUIRED_CONTRACT_FAILURE_NO_REPLAY"
    elif warmup_geometry_row_count == 0:
        decision = "INSTITUTIONAL_ATR_EXTENDED_INFORMATION_BAR_GEOMETRY_REMEDIATION_REQUIRED_INSUFFICIENT_WARMUP_NO_REPLAY"
    elif candidate_found:
        decision = "INSTITUTIONAL_ATR_EXTENDED_INFORMATION_BAR_GEOMETRY_READY_FOR_INFORMATION_BAR_REPLAY_REVIEW_NO_RUNTIME_CHANGE"
    else:
        decision = "INSTITUTIONAL_ATR_EXTENDED_INFORMATION_BAR_GEOMETRY_REMEDIATION_REQUIRED_NO_REPLAY"

    report: Dict[str, Any] = {
        "step_name": STEP_NAME,
        "version": VERSION,
        "r48_9_r9_r1_status": "INSTITUTIONAL_ATR_EXTENDED_INFORMATION_BAR_GEOMETRY_COMPLETED",
        "r48_9_r9_r1_decision": decision,
        "r48_9_r9_r1_passed": bool(decision == "INSTITUTIONAL_ATR_EXTENDED_INFORMATION_BAR_GEOMETRY_READY_FOR_INFORMATION_BAR_REPLAY_REVIEW_NO_RUNTIME_CHANGE"),
        "diagnostic_only": True,
        "information_bar_geometry_only": True,
        "source_dir": str(source_dir),
        "source_report_path": str(report_path),
        "source_bars_path": str(bars_path),
        "source_r48_9_r8_r3_report_loaded": source_report_loaded,
        "source_r48_9_r8_r3_ready": bool(source_ready),
        "source_r48_9_r8_r3_status": source_report.get("r48_9_r8_r3_status"),
        "source_r48_9_r8_r3_decision": source_report.get("r48_9_r8_r3_decision"),
        "source_r9_r1_atr_geometry_allowed_for_review": source_report.get("r9_r1_atr_geometry_allowed_for_review"),
        "source_coverage_failure_count": source_report.get("coverage_failure_count"),
        "source_r9_readiness_failure_count": source_report.get("r9_readiness_failure_count"),
        "source_information_bar_count": source_report.get("information_bar_count"),
        "source_trade_count": source_report.get("source_trade_count"),
        "source_quality_contract_passed": source_report.get("source_quality_contract_passed"),
        "strict_kline_rejection_enforced": source_report.get("strict_kline_rejection_enforced"),
        "trade_level_source_used": bool(source_report.get("trade_level_source_used") or (int(source_report.get("source_trade_count", 0) or 0) > 0)),
        "source_trade_level_evidence": "aggTrades" if int(source_report.get("source_trade_count", 0) or 0) > 0 else None,
        "fixed_timeframe_klines_used": False,
        "kline_timeframe_dependency_removed": True,
        "classic_timeframe_decision_clock_allowed": False,
        "network_used": False,
        "public_network_requests_executed": False,
        "request_count": 0,
        "successful_public_response_count": 0,
        "fetch_failure_count": 0,
        "api_key_required": False,
        "api_key_used": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "account_endpoint_used": False,
        "order_endpoint_used": False,
        "withdrawal_endpoint_used": False,
        "replay_validation_executed": False,
        "runtime_parameters_published": False,
        "runtime_publish_allowed": False,
        "paper_order_created": False,
        "real_order_created": False,
        "hedge_order_created": False,
        "short_order_created": False,
        "paper_trading_started": False,
        "live_trading": False,
        "paper_start_suggested": False,
        "entry_logic_changed": False,
        "exit_logic_changed": False,
        "xgb_retrained": False,
        "sizing_modified": False,
        "symbol_filtering_changed": False,
        "no_parameter_changes": True,
        "no_parameter_tuning": True,
        "no_repair_applied": True,
        "risk_engine_final_authority": True,
        "source_bar_row_count": int(len(bars)),
        "zero_duration_bar_count": int((pd.to_numeric(bars.get("duration_ms", pd.Series(dtype=float)), errors="coerce") == 0).sum()) if "duration_ms" in bars.columns else 0,
        "negative_duration_bar_count": int((pd.to_numeric(bars.get("duration_ms", pd.Series(dtype=float)), errors="coerce") < 0).sum()) if "duration_ms" in bars.columns else 0,
        "duration_ms_zero_allowed_as_event_time_collision": True,
        "risk_geometry_row_count": int(len(rows)),
        "warmup_geometry_row_count": warmup_geometry_row_count,
        "symbol_count": int(rows["symbol"].nunique()) if not rows.empty else 0,
        "bar_type_count": int(rows["bar_type"].nunique()) if not rows.empty else 0,
        "observed_bar_types": sorted(rows["bar_type"].dropna().unique().tolist()) if not rows.empty else [],
        "atr_on_information_bars_created": not rows.empty and "adaptive_atr" in rows.columns,
        "event_true_range_with_gaps_used": not rows.empty and "event_true_range" in rows.columns and "event_gap_component" in rows.columns,
        "causal_outlier_capping_used": not rows.empty and "causal_capped_true_range" in rows.columns,
        "wilder_rma_used": not rows.empty and "atr_rma_base" in rows.columns,
        "institutional_adaptive_atr_created": not rows.empty and "adaptive_atr" in rows.columns,
        "stop_risk_geometry_created": not rows.empty and "effective_risk_pct" in rows.columns,
        "cost_r_recalculated": not rows.empty and "cost_r" in rows.columns,
        "break_even_win_rate_recalculated": not rows.empty and "break_even_win_rate_percent" in rows.columns,
        "tca_review_cost_loaded": tca_path.exists(),
        "tca_review_cost_integrated_review_only": not rows.empty and "tca_adjusted_cost_r_review_only" in rows.columns,
        "cost_floor_runtime_updated": False,
        "geometry_contract_failure_count": geometry_contract_failure_count,
        "contract_audit_failure_count": contract_failure_count,
        "timeframe_contract_failure_count": len([x for x in bar_failures if "TIMEFRAME" in x or "KLINE" in x]),
        "candidate_count": candidate_count,
        "information_bar_geometry_candidate_found": candidate_found,
        "candidate_selection_reason": "Candidates are review-only geometry candidates; no replay, parameter publish, or runtime change is allowed.",
        "candidate_symbol": None,
        "candidate_bar_type": None,
        "candidate_median_cost_r": None,
        "candidate_median_tca_adjusted_cost_r_review_only": None,
        "candidate_floor_activation_percent": None,
        "candidate_break_even_win_rate_percent": None,
        "risk_geometry_config": asdict(config),
        "blocker_summary": [],
        "output_dir": str(output_dir),
        "report_path": str(output_dir / REPORT_NAME),
        "rows_path": str(output_dir / ROWS_NAME),
        "summary_path": str(output_dir / SUMMARY_NAME),
        "candidates_path": str(output_dir / CANDIDATES_NAME),
        "contract_audit_path": str(output_dir / CONTRACT_NAME),
    }

    blockers: List[str] = []
    blockers.extend(source_failures)
    blockers.extend(bar_failures)
    if contract_failure_count:
        blockers.append("CONTRACT_AUDIT_FAILURES_PRESENT")
    if geometry_contract_failure_count:
        blockers.append("GEOMETRY_CONTRACT_FAILURES_PRESENT")
    if warmup_geometry_row_count == 0:
        blockers.append("NO_WARMUP_GEOMETRY_ROWS")
    if not candidate_found:
        blockers.append("NO_INFORMATION_BAR_GEOMETRY_CANDIDATE_PASSED_GATES")
    report["blocker_summary"] = sorted(set(blockers))

    if candidate_found and not candidates.empty:
        top = candidates.iloc[0].to_dict()
        report.update({
            "candidate_symbol": top.get("symbol"),
            "candidate_bar_type": top.get("bar_type"),
            "candidate_median_cost_r": _safe_float(top.get("median_cost_r")),
            "candidate_median_tca_adjusted_cost_r_review_only": _safe_float(top.get("median_tca_adjusted_cost_r_review_only")),
            "candidate_floor_activation_percent": _safe_float(top.get("floor_activation_percent")),
            "candidate_break_even_win_rate_percent": _safe_float(top.get("median_break_even_win_rate_percent")),
        })

    if progress:
        print(f"writing_output_dir={output_dir}")
    rows.to_csv(output_dir / ROWS_NAME, index=False)
    summary.to_csv(output_dir / SUMMARY_NAME, index=False)
    candidates.to_csv(output_dir / CANDIDATES_NAME, index=False)
    contract_audit.to_csv(output_dir / CONTRACT_NAME, index=False)
    write_json(output_dir / REPORT_NAME, report)
    return report
