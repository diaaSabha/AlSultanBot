
"""
AlSultanBot r55.2 - Bybit Derivatives Feature Attribution / No Activation.

Purpose:
    Read the approved r55.1 Bybit-expanded 1h label-first dataset and diagnose
    whether free Bybit public derivatives features separate directional triple-barrier
    labels. This is attribution only. It does not select a strategy, construct a
    tradable candidate, tune parameters, run OOS acceptance, publish runtime
    parameters, start paper trading, or create any order route.

Inputs:
    - memory/bybit_expanded_derivatives_dataset_builder_r55_1/r55_1_bybit_expanded_derivatives_dataset_builder_report.json
    - memory/bybit_expanded_derivatives_dataset_builder_r55_1/r55_1_bybit_expanded_derivatives_feature_dataset.csv

Outputs:
    - r55_2_bybit_derivatives_directional_samples.csv
    - r55_2_bybit_derivative_feature_attribution.csv
    - r55_2_top_bybit_derivative_conditions.csv
    - r55_2_bybit_derivatives_feature_attribution_report.json

Boundaries:
    - Local file analysis only; no network requests.
    - No API key, private endpoints, signed requests, account endpoints, or orders.
    - No candidate construction, OOS validation, paper trading, runtime publish, or live trading.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
import argparse
import csv
import json
import math

VERSION = "0.45.7.55-r55.2"
STEP_NAME = "Bybit Derivatives Feature Attribution / No Activation"
SOURCE_STEP_VERSION = "0.45.7.55-r55.1"
DEFAULT_SOURCE_DIR = Path("memory/bybit_expanded_derivatives_dataset_builder_r55_1")
DEFAULT_OUTPUT_DIR = Path("memory/bybit_derivatives_feature_attribution_r55_2")
SOURCE_REPORT = "r55_1_bybit_expanded_derivatives_dataset_builder_report.json"
SOURCE_DATASET = "r55_1_bybit_expanded_derivatives_feature_dataset.csv"
DEFAULT_TRAIN_FRACTION = 0.70
MIN_SOURCE_FEATURE_ROWS = 50_000
MIN_DIRECTIONAL_SAMPLES = 100_000
MIN_USABLE_SYMBOLS = 9
MIN_ALL_DERIVATIVE_COVERAGE_SHARE = 0.95
MIN_GROUP_SAMPLES_DEFAULT = 120
MIN_HOLDOUT_GROUP_SAMPLES = 60
MIN_TOP_CONDITIONS_FOR_CANDIDATE_CONSTRUCTION = 1
DIAGNOSTIC_MIN_WIN_RATE = 0.505
DIAGNOSTIC_MIN_AVG_NET_R = 0.0
DIAGNOSTIC_MIN_PROFIT_FACTOR = 1.02

FORBIDDEN_BOUNDARIES: Dict[str, Any] = {
    "attribution_only": True,
    "source_r55_1_dataset_required": True,
    "bybit_free_public_derivatives_source": True,
    "public_network_requests_executed": False,
    "network_used": False,
    "strategy_selected": False,
    "signal_candidate_selected": False,
    "fixed_rule_selected": False,
    "walk_forward_validation_used": False,
    "oos_acceptance_gate_used": False,
    "parameter_tuning_on_oos": False,
    "candidate_construction_used": False,
    "candidate_rules_created": False,
    "information_bars_used": False,
    "price_extension_signal_used": False,
    "r50_r51_signal_used": False,
    "coin_glass_used": False,
    "api_key_required": False,
    "api_key_used": False,
    "api_key_loaded": False,
    "api_key_persisted": False,
    "real_credentials_loaded": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "account_endpoint_used": False,
    "order_endpoint_used": False,
    "withdrawal_endpoint_used": False,
    "paper_order_created": False,
    "real_order_created": False,
    "real_order_request_created": False,
    "paper_trading_started": False,
    "live_trading": False,
    "runtime_parameters_published": False,
    "sizing_modified": False,
    "xgb_retrained": False,
}


@dataclass(frozen=True)
class BybitDirectionalSample:
    symbol: str
    interval: str
    sample_time: str
    open_time_ms: int
    row_index: int
    chronological_rank: int
    chronological_count: int
    split: str
    direction: str
    label: int
    gross_r: float
    net_r: float
    exit_reason: str
    close: float
    regime_label: str
    trend_side: str
    range_position: float
    atr_pct: float
    adx_14: float
    rsi_14: float
    volume_ratio_20: float
    four_hour_alignment: str
    cost_r_estimate: float
    bybit_oi: float
    bybit_oi_change_pct_1h: float
    bybit_oi_zscore_30: float
    bybit_oi_change_zscore_30: float
    bybit_oi_price_divergence: str
    bybit_long_short_account_ratio: float
    bybit_account_ratio_zscore_30: float
    bybit_crowded_long_flag: bool
    bybit_crowded_short_flag: bool
    bybit_funding_rate_8h: float
    bybit_funding_zscore_30: float
    bybit_funding_extreme_positive_flag: bool
    bybit_funding_extreme_negative_flag: bool
    bybit_all_derivatives_available: bool
    source_derivatives_exchange: str


@dataclass(frozen=True)
class BybitAttributionRow:
    split: str
    condition_family: str
    condition_value: str
    direction: str
    sample_count: int
    positive_count: int
    negative_count: int
    neutral_count: int
    win_rate: float
    average_gross_r: float
    average_net_r: float
    median_net_r: float
    profit_factor_net: float
    average_cost_r: float
    symbol_count: int
    top_symbol: str
    top_symbol_share: float
    diagnostic_edge_viable: bool
    notes: str


@dataclass(frozen=True)
class TopBybitConditionRow:
    condition_key: str
    condition_family: str
    condition_value: str
    direction: str
    train_sample_count: int
    train_win_rate: float
    train_average_net_r: float
    train_profit_factor_net: float
    holdout_sample_count: int
    holdout_win_rate: float
    holdout_average_net_r: float
    holdout_profit_factor_net: float
    all_sample_count: int
    all_average_net_r: float
    symbol_count_all: int
    stable_positive_train_and_holdout: bool


@dataclass(frozen=True)
class R55_2_Report:
    r55_2_status: str
    r55_2_decision: str
    version: str
    step_name: str
    source_r55_1_report_loaded: bool
    source_r55_1_decision: str
    source_r55_1_dataset_contract_passed: bool
    source_r55_1_bybit_coverage_confirmed: bool
    source_feature_dataset_loaded: bool
    source_feature_row_count: int
    directional_sample_count: int
    train_fraction: float
    train_sample_count: int
    holdout_sample_count: int
    train_holdout_diagnostic_split_used: bool
    attribution_row_count: int
    top_bybit_derivative_condition_count: int
    stable_positive_bybit_derivative_condition_count: int
    minimum_source_feature_rows: int
    minimum_directional_samples: int
    minimum_group_samples: int
    bybit_derivative_attribution_contract_passed: bool
    attribution_only: bool
    strategy_selected: bool
    signal_candidate_selected: bool
    fixed_rule_selected: bool
    candidate_construction_used: bool
    walk_forward_validation_used: bool
    oos_acceptance_gate_used: bool
    parameter_tuning_on_oos: bool
    coin_glass_used: bool
    information_bars_used: bool
    price_extension_signal_used: bool
    r50_r51_signal_used: bool
    next_step_allowed: str
    paper_start_allowed: bool
    edge_evidence_approved_for_activation: bool
    runtime_parameters_published: bool
    real_order_created: bool
    blocker_summary: List[str]
    warning_summary: List[str]
    output_dir: str
    report_path: str
    attribution_path: str
    top_conditions_path: str
    directional_samples_path: str
    attribution_dictionary_path: str
    public_network_requests_executed: bool
    network_used: bool
    real_credentials_loaded: bool
    api_key_required: bool
    api_key_used: bool
    api_key_loaded: bool
    api_key_persisted: bool
    private_endpoint_used: bool
    signed_request_used: bool
    account_endpoint_used: bool
    order_endpoint_used: bool
    withdrawal_endpoint_used: bool
    paper_order_created: bool
    paper_trading_started: bool
    live_trading: bool
    sizing_modified: bool
    xgb_retrained: bool


def _round(value: Any, digits: int = 8) -> float:
    try:
        v = float(value)
        if math.isnan(v) or math.isinf(v):
            return 0.0
        return round(v, digits)
    except Exception:
        return 0.0


def _safe_float(row: Dict[str, Any], key: str, default: float = 0.0) -> float:
    try:
        val = row.get(key, default)
        if val in (None, ""):
            return default
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return default
        return f
    except Exception:
        return default


def _safe_int(row: Dict[str, Any], key: str, default: int = 0) -> int:
    try:
        val = row.get(key, default)
        if val in (None, ""):
            return default
        return int(float(val))
    except Exception:
        return default


def _safe_bool(row: Dict[str, Any], key: str, default: bool = False) -> bool:
    value = row.get(key, default)
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "y"}
    return bool(default)


def _safe_div(n: float, d: float, default: float = 0.0) -> float:
    return n / d if d not in (0, 0.0) else default


def _median(values: Sequence[float]) -> float:
    clean: List[float] = []
    for value in values:
        try:
            v = float(value)
            if not math.isnan(v) and not math.isinf(v):
                clean.append(v)
        except Exception:
            continue
    clean.sort()
    if not clean:
        return 0.0
    mid = len(clean) // 2
    if len(clean) % 2:
        return clean[mid]
    return (clean[mid - 1] + clean[mid]) / 2.0


def _write_dataclass_csv(path: Path, rows: Sequence[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    first = asdict(rows[0])
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(first.keys()))
        writer.writeheader()
        for row in rows:
            writer.writerow(asdict(row))


def _write_json(path: Path, obj: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True), encoding="utf-8")


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _read_csv_dicts(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def load_source_report(source_dir: str | Path = DEFAULT_SOURCE_DIR) -> Dict[str, Any]:
    return _read_json(Path(source_dir) / SOURCE_REPORT)


def load_source_dataset(source_dir: str | Path = DEFAULT_SOURCE_DIR) -> List[Dict[str, str]]:
    return _read_csv_dicts(Path(source_dir) / SOURCE_DATASET)


def validate_source_contract(report: Dict[str, Any], rows: Sequence[Dict[str, str]]) -> Tuple[bool, List[str], List[str]]:
    blockers: List[str] = []
    warnings: List[str] = []
    if not report:
        blockers.append("SOURCE_R55_1_REPORT_NOT_LOADED")
    if not bool(report.get("dataset_contract_passed", False)):
        blockers.append("SOURCE_R55_1_DATASET_CONTRACT_NOT_PASSED")
    if report.get("next_step_allowed") != "R55_2_BYBIT_DERIVATIVES_FEATURE_ATTRIBUTION_NO_ACTIVATION":
        warnings.append("SOURCE_R55_1_NEXT_STEP_NOT_R55_2")
    if _round(report.get("all_derivative_coverage_share", 0.0), 8) < MIN_ALL_DERIVATIVE_COVERAGE_SHARE:
        blockers.append("SOURCE_R55_1_DERIVATIVE_COVERAGE_BELOW_MINIMUM")
    if len(rows) < MIN_SOURCE_FEATURE_ROWS:
        blockers.append("SOURCE_BYBIT_FEATURE_ROW_COUNT_BELOW_MINIMUM")
    symbols = {r.get("symbol") for r in rows if r.get("symbol")}
    if len(symbols) < MIN_USABLE_SYMBOLS:
        blockers.append("USABLE_SYMBOL_COUNT_BELOW_MINIMUM")
    if any(r.get("interval") not in ("1h", "") for r in rows):
        blockers.append("SOURCE_INTERVAL_NOT_1H")
    required_columns = [
        "symbol", "open_time_ms", "long_label", "short_label", "long_net_r", "short_net_r",
        "bybit_oi", "bybit_oi_change_pct_1h", "bybit_oi_zscore_30", "bybit_oi_change_zscore_30",
        "bybit_oi_price_divergence", "bybit_long_short_account_ratio", "bybit_account_ratio_zscore_30",
        "bybit_crowded_long_flag", "bybit_crowded_short_flag", "bybit_funding_rate_8h",
        "bybit_funding_zscore_30", "bybit_all_derivatives_available",
    ]
    missing = [c for c in required_columns if rows and c not in rows[0]]
    if missing:
        blockers.append("SOURCE_DATASET_MISSING_REQUIRED_BYBIT_DERIVATIVE_COLUMNS")
        warnings.append("missing_columns=" + ",".join(missing))
    return (not blockers), blockers, warnings


def _split_for_rank(rank: int, count: int, train_fraction: float) -> str:
    cutoff = max(1, int(math.floor(count * train_fraction)))
    return "TRAIN" if rank < cutoff else "HOLDOUT"


def build_directional_samples(rows: Sequence[Dict[str, str]], train_fraction: float = DEFAULT_TRAIN_FRACTION) -> List[BybitDirectionalSample]:
    grouped: Dict[str, List[Dict[str, str]]] = {}
    for row in rows:
        grouped.setdefault(str(row.get("symbol", "")), []).append(row)
    samples: List[BybitDirectionalSample] = []
    for symbol, symbol_rows in grouped.items():
        ordered = sorted(symbol_rows, key=lambda r: _safe_int(r, "open_time_ms", 0))
        count = len(ordered)
        for rank, row in enumerate(ordered):
            split = _split_for_rank(rank, count, train_fraction)
            base_kwargs = {
                "symbol": symbol,
                "interval": str(row.get("interval", "1h")),
                "sample_time": str(row.get("label_time", row.get("entry_time", row.get("open_time_ms", "")))),
                "open_time_ms": _safe_int(row, "open_time_ms", 0),
                "row_index": _safe_int(row, "row_index", rank),
                "chronological_rank": rank,
                "chronological_count": count,
                "split": split,
                "close": _round(_safe_float(row, "close", 0.0), 10),
                "regime_label": str(row.get("regime_label", "UNKNOWN")),
                "trend_side": str(row.get("trend_side", "UNKNOWN")),
                "range_position": _round(_safe_float(row, "range_position", 0.0), 8),
                "atr_pct": _round(_safe_float(row, "atr_pct", 0.0), 8),
                "adx_14": _round(_safe_float(row, "adx_14", 0.0), 8),
                "rsi_14": _round(_safe_float(row, "rsi_14", 0.0), 8),
                "volume_ratio_20": _round(_safe_float(row, "volume_ratio_20", 0.0), 8),
                "four_hour_alignment": str(row.get("four_hour_alignment", "UNKNOWN")),
                "cost_r_estimate": _round(_safe_float(row, "cost_r_estimate", 0.0), 8),
                "bybit_oi": _round(_safe_float(row, "bybit_oi", 0.0), 4),
                "bybit_oi_change_pct_1h": _round(_safe_float(row, "bybit_oi_change_pct_1h", 0.0), 8),
                "bybit_oi_zscore_30": _round(_safe_float(row, "bybit_oi_zscore_30", 0.0), 8),
                "bybit_oi_change_zscore_30": _round(_safe_float(row, "bybit_oi_change_zscore_30", 0.0), 8),
                "bybit_oi_price_divergence": str(row.get("bybit_oi_price_divergence", "UNKNOWN")),
                "bybit_long_short_account_ratio": _round(_safe_float(row, "bybit_long_short_account_ratio", 0.0), 8),
                "bybit_account_ratio_zscore_30": _round(_safe_float(row, "bybit_account_ratio_zscore_30", 0.0), 8),
                "bybit_crowded_long_flag": _safe_bool(row, "bybit_crowded_long_flag", False),
                "bybit_crowded_short_flag": _safe_bool(row, "bybit_crowded_short_flag", False),
                "bybit_funding_rate_8h": _round(_safe_float(row, "bybit_funding_rate_8h", 0.0), 10),
                "bybit_funding_zscore_30": _round(_safe_float(row, "bybit_funding_zscore_30", 0.0), 8),
                "bybit_funding_extreme_positive_flag": _safe_bool(row, "bybit_funding_extreme_positive_flag", False),
                "bybit_funding_extreme_negative_flag": _safe_bool(row, "bybit_funding_extreme_negative_flag", False),
                "bybit_all_derivatives_available": _safe_bool(row, "bybit_all_derivatives_available", False),
                "source_derivatives_exchange": str(row.get("source_derivatives_exchange", "BYBIT_PUBLIC_LINEAR")),
            }
            samples.append(BybitDirectionalSample(
                **base_kwargs,
                direction="LONG",
                label=_safe_int(row, "long_label", 0),
                gross_r=_round(_safe_float(row, "long_gross_r", 0.0), 8),
                net_r=_round(_safe_float(row, "long_net_r", 0.0), 8),
                exit_reason=str(row.get("long_exit_reason", "UNKNOWN")),
            ))
            samples.append(BybitDirectionalSample(
                **base_kwargs,
                direction="SHORT",
                label=_safe_int(row, "short_label", 0),
                gross_r=_round(_safe_float(row, "short_gross_r", 0.0), 8),
                net_r=_round(_safe_float(row, "short_net_r", 0.0), 8),
                exit_reason=str(row.get("short_exit_reason", "UNKNOWN")),
            ))
    return sorted(samples, key=lambda s: (s.symbol, s.open_time_ms, s.direction))


def _bucket(value: float, cuts: Sequence[float], labels: Sequence[str]) -> str:
    for cut, label in zip(cuts, labels):
        if value < cut:
            return label
    return labels[-1]


def _signed_bucket(value: float, low: float, high: float) -> str:
    if value <= low:
        return "NEGATIVE_EXTREME"
    if value < 0:
        return "NEGATIVE"
    if value == 0:
        return "ZERO"
    if value < high:
        return "POSITIVE"
    return "POSITIVE_EXTREME"


def _account_state(sample: BybitDirectionalSample) -> str:
    if sample.bybit_crowded_long_flag:
        return "CROWDED_LONG"
    if sample.bybit_crowded_short_flag:
        return "CROWDED_SHORT"
    if sample.bybit_long_short_account_ratio > 1.15:
        return "LONG_LEAN"
    if 0 < sample.bybit_long_short_account_ratio < 0.85:
        return "SHORT_LEAN"
    return "BALANCED"


def _funding_extreme_state(sample: BybitDirectionalSample) -> str:
    if sample.bybit_funding_extreme_positive_flag or sample.bybit_funding_zscore_30 >= 1.0:
        return "FUNDING_POSITIVE_EXTREME"
    if sample.bybit_funding_extreme_negative_flag or sample.bybit_funding_zscore_30 <= -1.0:
        return "FUNDING_NEGATIVE_EXTREME"
    return "FUNDING_NEUTRAL"


def _derivative_contrarian_setup(sample: BybitDirectionalSample) -> str:
    account = _account_state(sample)
    funding = _funding_extreme_state(sample)
    if sample.direction == "SHORT" and (account in {"CROWDED_LONG", "LONG_LEAN"} or funding == "FUNDING_POSITIVE_EXTREME"):
        return "SHORT_AGAINST_LONG_CROWDING"
    if sample.direction == "LONG" and (account in {"CROWDED_SHORT", "SHORT_LEAN"} or funding == "FUNDING_NEGATIVE_EXTREME"):
        return "LONG_AGAINST_SHORT_CROWDING"
    return "NO_BYBIT_DERIVATIVE_CROWDING_REVERSAL"


def condition_values(sample: BybitDirectionalSample) -> List[Tuple[str, str]]:
    funding_bucket = _signed_bucket(sample.bybit_funding_zscore_30, -1.0, 1.0)
    funding_rate_bucket = _signed_bucket(sample.bybit_funding_rate_8h, -0.0005, 0.0005)
    oi_bucket = _signed_bucket(sample.bybit_oi_zscore_30, -1.0, 1.0)
    oi_change_z_bucket = _signed_bucket(sample.bybit_oi_change_zscore_30, -1.0, 1.0)
    oi_change_pct_bucket = _signed_bucket(sample.bybit_oi_change_pct_1h, -0.05, 0.05)
    account_state = _account_state(sample)
    account_z_bucket = _signed_bucket(sample.bybit_account_ratio_zscore_30, -1.0, 1.0)
    funding_state = _funding_extreme_state(sample)
    adx_bucket = _bucket(sample.adx_14, [20, 30], ["ADX_LT_20", "ADX_20_30", "ADX_GE_30"])
    cost_bucket = _bucket(sample.cost_r_estimate, [0.25, 0.50], ["COST_LT_0_25R", "COST_0_25_0_50R", "COST_GE_0_50R"])
    rsi_bucket = _bucket(sample.rsi_14, [35, 50, 65], ["RSI_LT_35", "RSI_35_50", "RSI_50_65", "RSI_GE_65"])
    return [
        ("symbol", sample.symbol),
        ("direction", sample.direction),
        ("regime", sample.regime_label),
        ("direction_x_regime", f"{sample.direction}|{sample.regime_label}"),
        ("bybit_funding_extreme_state", funding_state),
        ("bybit_funding_zscore_bucket", funding_bucket),
        ("bybit_funding_rate_bucket", funding_rate_bucket),
        ("bybit_oi_zscore_bucket", oi_bucket),
        ("bybit_oi_change_zscore_bucket", oi_change_z_bucket),
        ("bybit_oi_change_pct_bucket", oi_change_pct_bucket),
        ("bybit_oi_price_divergence", sample.bybit_oi_price_divergence),
        ("bybit_account_state", account_state),
        ("bybit_account_ratio_bucket", _bucket(sample.bybit_long_short_account_ratio, [0.7, 1.0, 1.8], ["LS_LT_0_7", "LS_0_7_1_0", "LS_1_0_1_8", "LS_GT_1_8"])),
        ("bybit_account_zscore_bucket", account_z_bucket),
        ("bybit_derivative_contrarian_setup", _derivative_contrarian_setup(sample)),
        ("bybit_funding_x_account", f"{funding_state}|{account_state}"),
        ("bybit_oi_divergence_x_account", f"{sample.bybit_oi_price_divergence}|{account_state}"),
        ("bybit_oi_change_x_funding", f"{oi_change_z_bucket}|{funding_state}"),
        ("bybit_oi_change_x_account", f"{oi_change_z_bucket}|{account_state}"),
        ("bybit_direction_x_funding", f"{sample.direction}|{funding_state}"),
        ("bybit_direction_x_account", f"{sample.direction}|{account_state}"),
        ("bybit_direction_x_oi_divergence", f"{sample.direction}|{sample.bybit_oi_price_divergence}"),
        ("bybit_regime_x_funding", f"{sample.regime_label}|{funding_state}"),
        ("bybit_regime_x_account", f"{sample.regime_label}|{account_state}"),
        ("bybit_regime_x_oi_divergence", f"{sample.regime_label}|{sample.bybit_oi_price_divergence}"),
        ("adx_x_bybit_crowding", f"{adx_bucket}|{_derivative_contrarian_setup(sample)}"),
        ("rsi_x_bybit_crowding", f"{rsi_bucket}|{_derivative_contrarian_setup(sample)}"),
        ("cost_x_bybit_crowding", f"{cost_bucket}|{_derivative_contrarian_setup(sample)}"),
        ("four_hour_alignment_x_bybit_contrarian", f"{sample.four_hour_alignment}|{_derivative_contrarian_setup(sample)}"),
        ("bybit_all_derivatives_available", str(bool(sample.bybit_all_derivatives_available))),
    ]


def _summarize_group(split: str, family: str, value: str, direction: str, group: Sequence[BybitDirectionalSample], min_group_samples: int) -> BybitAttributionRow:
    count = len(group)
    positives = sum(1 for s in group if s.label > 0)
    negatives = sum(1 for s in group if s.label < 0)
    neutrals = count - positives - negatives
    net_vals = [s.net_r for s in group]
    gross_vals = [s.gross_r for s in group]
    pos_sum = sum(max(0.0, s.net_r) for s in group)
    neg_sum = abs(sum(min(0.0, s.net_r) for s in group))
    symbols: Dict[str, int] = {}
    for s in group:
        symbols[s.symbol] = symbols.get(s.symbol, 0) + 1
    top_symbol = max(symbols.items(), key=lambda kv: kv[1])[0] if symbols else ""
    top_share = _safe_div(max(symbols.values()) if symbols else 0, count)
    avg_net = _safe_div(sum(net_vals), count)
    win_rate = _safe_div(positives, count)
    pf = 999.0 if pos_sum > 0 and neg_sum == 0 else _safe_div(pos_sum, neg_sum, 0.0)
    viable = (
        count >= min_group_samples
        and win_rate >= DIAGNOSTIC_MIN_WIN_RATE
        and avg_net > DIAGNOSTIC_MIN_AVG_NET_R
        and pf >= DIAGNOSTIC_MIN_PROFIT_FACTOR
        and len(symbols) >= 3
    )
    return BybitAttributionRow(
        split=split,
        condition_family=family,
        condition_value=value,
        direction=direction,
        sample_count=count,
        positive_count=positives,
        negative_count=negatives,
        neutral_count=neutrals,
        win_rate=_round(win_rate, 8),
        average_gross_r=_round(_safe_div(sum(gross_vals), count), 8),
        average_net_r=_round(avg_net, 8),
        median_net_r=_round(_median(net_vals), 8),
        profit_factor_net=_round(pf, 8),
        average_cost_r=_round(_safe_div(sum(s.cost_r_estimate for s in group), count), 8),
        symbol_count=len(symbols),
        top_symbol=top_symbol,
        top_symbol_share=_round(top_share, 8),
        diagnostic_edge_viable=bool(viable),
        notes="BYBIT_720D_ATTRIBUTION_ONLY_NOT_SIGNAL_SELECTION",
    )


def build_attribution_rows(samples: Sequence[BybitDirectionalSample], min_group_samples: int = MIN_GROUP_SAMPLES_DEFAULT) -> List[BybitAttributionRow]:
    buckets: Dict[Tuple[str, str, str, str], List[BybitDirectionalSample]] = {}
    for sample in samples:
        for split in [sample.split, "ALL"]:
            for family, value in condition_values(sample):
                key = (split, family, value, sample.direction)
                buckets.setdefault(key, []).append(sample)
                key_any = (split, family, value, "ANY")
                buckets.setdefault(key_any, []).append(sample)
    rows: List[BybitAttributionRow] = []
    for (split, family, value, direction), group in sorted(buckets.items()):
        threshold = MIN_HOLDOUT_GROUP_SAMPLES if split == "HOLDOUT" else min_group_samples
        if len(group) >= threshold:
            rows.append(_summarize_group(split, family, value, direction, group, threshold))
    return rows


def build_top_conditions(rows: Sequence[BybitAttributionRow]) -> List[TopBybitConditionRow]:
    by_key: Dict[Tuple[str, str, str], Dict[str, BybitAttributionRow]] = {}
    for row in rows:
        key = (row.condition_family, row.condition_value, row.direction)
        by_key.setdefault(key, {})[row.split] = row
    top: List[TopBybitConditionRow] = []
    for (family, value, direction), splits in by_key.items():
        train = splits.get("TRAIN")
        holdout = splits.get("HOLDOUT")
        all_row = splits.get("ALL")
        if not train or not holdout or not all_row:
            continue
        stable = bool(
            train.diagnostic_edge_viable
            and holdout.sample_count >= MIN_HOLDOUT_GROUP_SAMPLES
            and holdout.win_rate >= DIAGNOSTIC_MIN_WIN_RATE
            and holdout.average_net_r > DIAGNOSTIC_MIN_AVG_NET_R
            and holdout.profit_factor_net >= DIAGNOSTIC_MIN_PROFIT_FACTOR
            and all_row.symbol_count >= 3
        )
        if stable or train.diagnostic_edge_viable:
            top.append(TopBybitConditionRow(
                condition_key=f"{family}|{value}|{direction}",
                condition_family=family,
                condition_value=value,
                direction=direction,
                train_sample_count=train.sample_count,
                train_win_rate=train.win_rate,
                train_average_net_r=train.average_net_r,
                train_profit_factor_net=train.profit_factor_net,
                holdout_sample_count=holdout.sample_count,
                holdout_win_rate=holdout.win_rate,
                holdout_average_net_r=holdout.average_net_r,
                holdout_profit_factor_net=holdout.profit_factor_net,
                all_sample_count=all_row.sample_count,
                all_average_net_r=all_row.average_net_r,
                symbol_count_all=all_row.symbol_count,
                stable_positive_train_and_holdout=stable,
            ))
    top.sort(key=lambda r: (not r.stable_positive_train_and_holdout, -r.train_average_net_r, -r.train_profit_factor_net, -r.train_win_rate, -r.train_sample_count, r.condition_key))
    return top[:80]


def attribution_dictionary() -> Dict[str, Any]:
    return {
        "version": VERSION,
        "step_name": STEP_NAME,
        "source": "r55.1 Bybit 720-day public derivatives feature dataset joined to r53.0 labels",
        "purpose": "Diagnose whether free Bybit open-interest/account-ratio/funding features separate directional triple-barrier labels.",
        "derivative_condition_families": [
            "bybit_funding_extreme_state", "bybit_funding_zscore_bucket", "bybit_funding_rate_bucket",
            "bybit_oi_zscore_bucket", "bybit_oi_change_zscore_bucket", "bybit_oi_change_pct_bucket",
            "bybit_oi_price_divergence", "bybit_account_state", "bybit_account_ratio_bucket",
            "bybit_derivative_contrarian_setup", "bybit_funding_x_account", "bybit_oi_divergence_x_account",
            "bybit_direction_x_funding", "bybit_direction_x_account", "bybit_regime_x_funding",
            "adx_x_bybit_crowding", "cost_x_bybit_crowding",
        ],
        "splits": {"TRAIN": DEFAULT_TRAIN_FRACTION, "HOLDOUT": 1.0 - DEFAULT_TRAIN_FRACTION, "ALL": "diagnostic aggregation only"},
        "no_activation": FORBIDDEN_BOUNDARIES,
    }


def make_report(
    source_report: Dict[str, Any],
    source_rows: Sequence[Dict[str, str]],
    samples: Sequence[BybitDirectionalSample],
    attribution_rows: Sequence[BybitAttributionRow],
    top_conditions: Sequence[TopBybitConditionRow],
    source_ok: bool,
    source_blockers: Sequence[str],
    source_warnings: Sequence[str],
    output_dir: Path,
    report_path: Path,
    attribution_path: Path,
    top_conditions_path: Path,
    samples_path: Path,
    dictionary_path: Path,
    train_fraction: float,
    min_group_samples: int,
) -> R55_2_Report:
    train_count = sum(1 for s in samples if s.split == "TRAIN")
    holdout_count = sum(1 for s in samples if s.split == "HOLDOUT")
    stable_count = sum(1 for row in top_conditions if row.stable_positive_train_and_holdout)
    blockers = list(source_blockers)
    warnings = list(source_warnings)
    if len(samples) < MIN_DIRECTIONAL_SAMPLES:
        blockers.append("DIRECTIONAL_SAMPLE_COUNT_BELOW_MINIMUM")
    if not attribution_rows:
        blockers.append("NO_BYBIT_DERIVATIVE_ATTRIBUTION_ROWS_CREATED")
    if not top_conditions:
        blockers.append("NO_TOP_BYBIT_DERIVATIVE_CONDITIONS_CREATED")
    if stable_count < MIN_TOP_CONDITIONS_FOR_CANDIDATE_CONSTRUCTION:
        blockers.append("NO_STABLE_POSITIVE_BYBIT_DERIVATIVE_CONDITIONS")
    if not source_ok:
        blockers.append("SOURCE_R55_1_CONTRACT_NOT_READY_FOR_ATTRIBUTION")
    contract = not blockers
    decision = (
        "BYBIT_DERIVATIVES_FEATURE_ATTRIBUTION_READY_FOR_CANDIDATE_CONSTRUCTION_NO_ACTIVATION"
        if contract else
        "BYBIT_DERIVATIVES_FEATURE_ATTRIBUTION_HELD_SOURCE_OR_EDGE_CONTRACT_NO_ACTIVATION"
    )
    next_step = (
        "R55_3_BYBIT_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_TRAIN_ONLY_NO_ACTIVATION"
        if contract else
        "R55_2A_BYBIT_DERIVATIVES_ATTRIBUTION_REBUILD_OR_SOURCE_REVIEW_NO_ACTIVATION"
    )
    return R55_2_Report(
        r55_2_status="BYBIT_DERIVATIVES_FEATURE_ATTRIBUTION_COMPLETED",
        r55_2_decision=decision,
        version=VERSION,
        step_name=STEP_NAME,
        source_r55_1_report_loaded=bool(source_report),
        source_r55_1_decision=str(source_report.get("r55_1_decision", "")),
        source_r55_1_dataset_contract_passed=bool(source_report.get("dataset_contract_passed", False)),
        source_r55_1_bybit_coverage_confirmed=_round(source_report.get("all_derivative_coverage_share", 0.0), 8) >= MIN_ALL_DERIVATIVE_COVERAGE_SHARE,
        source_feature_dataset_loaded=bool(source_rows),
        source_feature_row_count=len(source_rows),
        directional_sample_count=len(samples),
        train_fraction=_round(train_fraction, 4),
        train_sample_count=train_count,
        holdout_sample_count=holdout_count,
        train_holdout_diagnostic_split_used=True,
        attribution_row_count=len(attribution_rows),
        top_bybit_derivative_condition_count=len(top_conditions),
        stable_positive_bybit_derivative_condition_count=stable_count,
        minimum_source_feature_rows=MIN_SOURCE_FEATURE_ROWS,
        minimum_directional_samples=MIN_DIRECTIONAL_SAMPLES,
        minimum_group_samples=min_group_samples,
        bybit_derivative_attribution_contract_passed=contract,
        attribution_only=True,
        strategy_selected=False,
        signal_candidate_selected=False,
        fixed_rule_selected=False,
        candidate_construction_used=False,
        walk_forward_validation_used=False,
        oos_acceptance_gate_used=False,
        parameter_tuning_on_oos=False,
        coin_glass_used=False,
        information_bars_used=False,
        price_extension_signal_used=False,
        r50_r51_signal_used=False,
        next_step_allowed=next_step,
        paper_start_allowed=False,
        edge_evidence_approved_for_activation=False,
        runtime_parameters_published=False,
        real_order_created=False,
        blocker_summary=blockers,
        warning_summary=warnings,
        output_dir=str(output_dir),
        report_path=str(report_path),
        attribution_path=str(attribution_path),
        top_conditions_path=str(top_conditions_path),
        directional_samples_path=str(samples_path),
        attribution_dictionary_path=str(dictionary_path),
        public_network_requests_executed=False,
        network_used=False,
        real_credentials_loaded=False,
        api_key_required=False,
        api_key_used=False,
        api_key_loaded=False,
        api_key_persisted=False,
        private_endpoint_used=False,
        signed_request_used=False,
        account_endpoint_used=False,
        order_endpoint_used=False,
        withdrawal_endpoint_used=False,
        paper_order_created=False,
        paper_trading_started=False,
        live_trading=False,
        sizing_modified=False,
        xgb_retrained=False,
    )


def run_bybit_derivatives_feature_attribution(
    source_dir: str | Path = DEFAULT_SOURCE_DIR,
    output_dir: str | Path = DEFAULT_OUTPUT_DIR,
    train_fraction: float = DEFAULT_TRAIN_FRACTION,
    min_group_samples: int = MIN_GROUP_SAMPLES_DEFAULT,
    overwrite_output: bool = False,
    progress: bool = False,
) -> R55_2_Report:
    output = Path(output_dir)
    if overwrite_output and output.exists():
        for child in output.glob("*"):
            if child.is_file():
                child.unlink()
    output.mkdir(parents=True, exist_ok=True)
    source_report = load_source_report(source_dir)
    source_rows = load_source_dataset(source_dir)
    source_ok, blockers, warnings = validate_source_contract(source_report, source_rows)
    samples = build_directional_samples(source_rows, train_fraction=train_fraction)
    attribution_rows = build_attribution_rows(samples, min_group_samples=min_group_samples)
    top_conditions = build_top_conditions(attribution_rows)
    if progress:
        print(f"r55_2_progress=source_feature_rows:{len(source_rows)}")
        print(f"r55_2_progress=directional_samples:{len(samples)}")
        print(f"r55_2_progress=attribution_rows:{len(attribution_rows)}")
        print(f"r55_2_progress=top_bybit_derivative_conditions:{len(top_conditions)}")
    samples_path = output / "r55_2_bybit_derivatives_directional_samples.csv"
    attribution_path = output / "r55_2_bybit_derivative_feature_attribution.csv"
    top_conditions_path = output / "r55_2_top_bybit_derivative_conditions.csv"
    dictionary_path = output / "r55_2_attribution_dictionary.json"
    report_path = output / "r55_2_bybit_derivatives_feature_attribution_report.json"
    _write_dataclass_csv(samples_path, samples)
    _write_dataclass_csv(attribution_path, attribution_rows)
    _write_dataclass_csv(top_conditions_path, top_conditions)
    _write_json(dictionary_path, attribution_dictionary())
    report = make_report(source_report, source_rows, samples, attribution_rows, top_conditions, source_ok, blockers, warnings, output, report_path, attribution_path, top_conditions_path, samples_path, dictionary_path, train_fraction, min_group_samples)
    _write_json(report_path, asdict(report))
    return report


def run_default_bybit_derivatives_feature_attribution() -> R55_2_Report:
    return run_bybit_derivatives_feature_attribution(overwrite_output=True, progress=True)


def main(argv: Optional[Sequence[str]] = None) -> R55_2_Report:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--source-dir", default=str(DEFAULT_SOURCE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--train-fraction", type=float, default=DEFAULT_TRAIN_FRACTION)
    parser.add_argument("--min-group-samples", type=int, default=MIN_GROUP_SAMPLES_DEFAULT)
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    report = run_bybit_derivatives_feature_attribution(
        source_dir=args.source_dir,
        output_dir=args.output_dir,
        train_fraction=args.train_fraction,
        min_group_samples=max(10, int(args.min_group_samples)),
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )
    print(f"r55_2_status={report.r55_2_status}")
    print(f"r55_2_decision={report.r55_2_decision}")
    print(f"version={report.version}")
    print(f"source_r55_1_report_loaded={report.source_r55_1_report_loaded}")
    print(f"source_r55_1_dataset_contract_passed={report.source_r55_1_dataset_contract_passed}")
    print(f"source_r55_1_bybit_coverage_confirmed={report.source_r55_1_bybit_coverage_confirmed}")
    print(f"source_feature_row_count={report.source_feature_row_count}")
    print(f"directional_sample_count={report.directional_sample_count}")
    print(f"train_sample_count={report.train_sample_count}")
    print(f"holdout_sample_count={report.holdout_sample_count}")
    print(f"attribution_row_count={report.attribution_row_count}")
    print(f"top_bybit_derivative_condition_count={report.top_bybit_derivative_condition_count}")
    print(f"stable_positive_bybit_derivative_condition_count={report.stable_positive_bybit_derivative_condition_count}")
    print(f"bybit_derivative_attribution_contract_passed={report.bybit_derivative_attribution_contract_passed}")
    print(f"next_step_allowed={report.next_step_allowed}")
    print(f"paper_start_allowed={report.paper_start_allowed}")
    print(f"real_order_created={report.real_order_created}")
    print(f"runtime_parameters_published={report.runtime_parameters_published}")
    print(f"blocker_summary={report.blocker_summary}")
    if report.warning_summary:
        print(f"warning_summary={report.warning_summary}")
    return report


if __name__ == "__main__":
    main()
