"""
AlSultanBot r54.1 - Public Derivatives Feature Attribution / Recent Window / No Activation.

Purpose:
    Read the r54.0A recent-window derivatives-covered label-first dataset and
    diagnose whether public derivatives features help separate winning labels
    from losing labels. This is attribution only. It does not select a strategy,
    construct tradable candidates, tune parameters, run OOS acceptance, publish
    runtime parameters, start paper trading, or create any order route.

Scope:
    - Input: r54.0A recent-window 1h label-first dataset with public derivatives.
    - No public network calls.
    - No information bars or r50/r51 signal path.
    - Train/holdout split is diagnostic only; holdout is used to test stability
      of feature conditions, not to select runtime parameters.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
import argparse
import csv
import json
import math

VERSION = "0.45.7.54-r54.1"
STEP_NAME = "Public Derivatives Feature Attribution / Recent Window / No Activation"
SOURCE_STEP_VERSION = "0.45.7.54-r54.0A"
DEFAULT_SOURCE_DIR = Path("memory/public_derivatives_history_coverage_remediation_r54_0a")
DEFAULT_OUTPUT_DIR = Path("memory/public_derivatives_feature_attribution_r54_1")
DEFAULT_TRAIN_FRACTION = 0.70
MIN_SOURCE_FEATURE_ROWS = 6_000
MIN_DIRECTIONAL_SAMPLES = 12_000
MIN_USABLE_SYMBOLS = 9
MIN_ALL_DERIVATIVE_COVERAGE_SHARE = 0.95
MIN_GROUP_SAMPLES_DEFAULT = 40
MIN_HOLDOUT_GROUP_SAMPLES = 20
DIAGNOSTIC_MIN_WIN_RATE = 0.50
DIAGNOSTIC_MIN_AVG_NET_R = 0.0
DIAGNOSTIC_MIN_PROFIT_FACTOR = 1.05

FORBIDDEN_BOUNDARIES: Dict[str, Any] = {
    "attribution_only": True,
    "source_r54_0a_dataset_required": True,
    "recent_derivatives_window_mode": True,
    "public_network_requests_executed": False,
    "network_used": False,
    "binance_public_derivatives_source": True,
    "requested_interval": "1h",
    "strategy_selected": False,
    "signal_candidate_selected": False,
    "fixed_rule_selected": False,
    "walk_forward_validation_used": False,
    "oos_acceptance_gate_used": False,
    "parameter_tuning_on_oos": False,
    "information_bars_used": False,
    "price_extension_signal_used": False,
    "r50_r51_signal_used": False,
    "real_credentials_loaded": False,
    "api_key_required": False,
    "api_key_used": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "account_endpoint_used": False,
    "order_endpoint_used": False,
    "withdrawal_endpoint_used": False,
    "paper_order_created": False,
    "real_order_created": False,
    "paper_trading_started": False,
    "live_trading": False,
    "runtime_parameters_published": False,
    "sizing_modified": False,
    "xgb_retrained": False,
}


@dataclass(frozen=True)
class DerivativeDirectionalSample:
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
    funding_rate_8h: float
    funding_zscore_30: float
    funding_extreme_flag: str
    oi_usd: float
    oi_change_pct_1h: float
    oi_zscore_30: float
    oi_price_divergence: str
    ls_ratio: float
    ls_crowded_long: bool
    ls_crowded_short: bool
    taker_buy_ratio: float
    aggressive_buy_flag: bool
    aggressive_sell_flag: bool
    all_derivatives_available: bool


@dataclass(frozen=True)
class DerivativeAttributionRow:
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
class TopDerivativeConditionRow:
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
    stable_positive_train_and_holdout: bool


@dataclass(frozen=True)
class R54_1_Report:
    r54_1_status: str
    r54_1_decision: str
    version: str
    step_name: str
    source_r54_0a_report_loaded: bool
    source_r54_0a_decision: str
    source_r54_0a_dataset_contract_passed: bool
    source_r54_0a_derivative_coverage_contract_passed: bool
    source_recent_window_mode: bool
    source_feature_dataset_loaded: bool
    source_feature_row_count: int
    directional_sample_count: int
    train_fraction: float
    train_sample_count: int
    holdout_sample_count: int
    train_holdout_diagnostic_split_used: bool
    attribution_row_count: int
    top_derivative_condition_count: int
    stable_positive_derivative_condition_count: int
    minimum_source_feature_rows: int
    minimum_directional_samples: int
    minimum_group_samples: int
    derivative_attribution_contract_passed: bool
    attribution_only: bool
    strategy_selected: bool
    signal_candidate_selected: bool
    fixed_rule_selected: bool
    walk_forward_validation_used: bool
    oos_acceptance_gate_used: bool
    parameter_tuning_on_oos: bool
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
        return float(val)
    except Exception:
        return default


def _safe_int(row: Dict[str, Any], key: str, default: int = 0) -> int:
    try:
        return int(float(row.get(key, default)))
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
    clean = sorted(float(v) for v in values if not math.isnan(float(v)) and not math.isinf(float(v)))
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


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Missing JSON file: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _read_csv_dicts(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(f"Missing CSV file: {path}")
    with path.open("r", newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def load_source_report(source_dir: str | Path = DEFAULT_SOURCE_DIR) -> Dict[str, Any]:
    return _read_json(Path(source_dir) / "r54_0a_public_derivatives_history_coverage_remediation_report.json")


def load_source_dataset(source_dir: str | Path = DEFAULT_SOURCE_DIR) -> List[Dict[str, str]]:
    return _read_csv_dicts(Path(source_dir) / "r54_0a_derivatives_recent_window_feature_dataset.csv")


def validate_source_contract(report: Dict[str, Any], rows: Sequence[Dict[str, str]]) -> Tuple[bool, List[str], List[str]]:
    blockers: List[str] = []
    warnings: List[str] = []
    if not report:
        blockers.append("SOURCE_R54_0A_REPORT_NOT_LOADED")
    if not bool(report.get("dataset_contract_passed", False)):
        blockers.append("SOURCE_R54_0A_DATASET_CONTRACT_NOT_PASSED")
    if not bool(report.get("derivative_coverage_contract_passed", False)):
        blockers.append("SOURCE_R54_0A_DERIVATIVE_COVERAGE_CONTRACT_NOT_PASSED")
    if report.get("next_step_allowed") != "R54_1_PUBLIC_DERIVATIVES_FEATURE_ATTRIBUTION_RECENT_WINDOW_NO_ACTIVATION":
        warnings.append("SOURCE_R54_0A_NEXT_STEP_NOT_R54_1")
    if not bool(report.get("recent_derivatives_window_mode", True)):
        blockers.append("SOURCE_R54_0A_RECENT_WINDOW_MODE_NOT_CONFIRMED")
    if len(rows) < MIN_SOURCE_FEATURE_ROWS:
        blockers.append("SOURCE_RECENT_FEATURE_ROW_COUNT_BELOW_MINIMUM")
    symbols = {r.get("symbol") for r in rows if r.get("symbol")}
    if len(symbols) < MIN_USABLE_SYMBOLS:
        blockers.append("USABLE_SYMBOL_COUNT_BELOW_MINIMUM")
    if _round(report.get("all_derivative_coverage_share", 0.0), 8) < MIN_ALL_DERIVATIVE_COVERAGE_SHARE:
        blockers.append("SOURCE_ALL_DERIVATIVE_COVERAGE_BELOW_MINIMUM")
    if any(r.get("interval") not in ("1h", "") for r in rows):
        blockers.append("SOURCE_INTERVAL_NOT_1H")
    required_columns = [
        "symbol", "open_time_ms", "long_label", "short_label", "long_net_r", "short_net_r",
        "funding_rate_8h", "funding_zscore_30", "oi_usd", "oi_change_pct_1h", "oi_zscore_30",
        "ls_ratio", "taker_buy_ratio", "all_derivatives_available",
    ]
    missing = [c for c in required_columns if rows and c not in rows[0]]
    if missing:
        blockers.append("SOURCE_DATASET_MISSING_REQUIRED_DERIVATIVE_COLUMNS")
        warnings.append("missing_columns=" + ",".join(missing))
    return (not blockers), blockers, warnings


def _split_for_rank(rank: int, count: int, train_fraction: float) -> str:
    cutoff = max(1, int(math.floor(count * train_fraction)))
    return "TRAIN" if rank < cutoff else "HOLDOUT"


def build_directional_samples(rows: Sequence[Dict[str, str]], train_fraction: float = DEFAULT_TRAIN_FRACTION) -> List[DerivativeDirectionalSample]:
    grouped: Dict[str, List[Dict[str, str]]] = {}
    for row in rows:
        grouped.setdefault(str(row.get("symbol", "")), []).append(row)
    samples: List[DerivativeDirectionalSample] = []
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
                "funding_rate_8h": _round(_safe_float(row, "funding_rate_8h", 0.0), 10),
                "funding_zscore_30": _round(_safe_float(row, "funding_zscore_30", 0.0), 8),
                "funding_extreme_flag": str(row.get("funding_extreme_flag", "NEUTRAL")),
                "oi_usd": _round(_safe_float(row, "oi_usd", 0.0), 4),
                "oi_change_pct_1h": _round(_safe_float(row, "oi_change_pct_1h", 0.0), 8),
                "oi_zscore_30": _round(_safe_float(row, "oi_zscore_30", 0.0), 8),
                "oi_price_divergence": str(row.get("oi_price_divergence", "UNKNOWN")),
                "ls_ratio": _round(_safe_float(row, "ls_ratio", 0.0), 8),
                "ls_crowded_long": _safe_bool(row, "ls_crowded_long", False),
                "ls_crowded_short": _safe_bool(row, "ls_crowded_short", False),
                "taker_buy_ratio": _round(_safe_float(row, "taker_buy_ratio", 0.0), 8),
                "aggressive_buy_flag": _safe_bool(row, "aggressive_buy_flag", False),
                "aggressive_sell_flag": _safe_bool(row, "aggressive_sell_flag", False),
                "all_derivatives_available": _safe_bool(row, "all_derivatives_available", False),
            }
            samples.append(DerivativeDirectionalSample(
                **base_kwargs,
                direction="LONG",
                label=_safe_int(row, "long_label", 0),
                gross_r=_round(_safe_float(row, "long_gross_r", 0.0), 8),
                net_r=_round(_safe_float(row, "long_net_r", 0.0), 8),
                exit_reason=str(row.get("long_exit_reason", "UNKNOWN")),
            ))
            samples.append(DerivativeDirectionalSample(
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


def _ls_state(sample: DerivativeDirectionalSample) -> str:
    if sample.ls_crowded_long:
        return "CROWDED_LONG"
    if sample.ls_crowded_short:
        return "CROWDED_SHORT"
    return "BALANCED"


def _taker_state(sample: DerivativeDirectionalSample) -> str:
    if sample.aggressive_buy_flag:
        return "AGGRESSIVE_BUY"
    if sample.aggressive_sell_flag:
        return "AGGRESSIVE_SELL"
    return "BALANCED"


def _contrarian_setup(sample: DerivativeDirectionalSample) -> str:
    if sample.direction == "SHORT" and (sample.funding_extreme_flag == "CROWDED_LONG" or sample.ls_crowded_long or sample.aggressive_buy_flag):
        return "SHORT_CROWDED_LONG_REVERSAL"
    if sample.direction == "LONG" and (sample.funding_extreme_flag == "CROWDED_SHORT" or sample.ls_crowded_short or sample.aggressive_sell_flag):
        return "LONG_CROWDED_SHORT_REVERSAL"
    return "NO_DERIVATIVE_CROWDING_REVERSAL"


def condition_values(sample: DerivativeDirectionalSample) -> List[Tuple[str, str]]:
    funding_bucket = _signed_bucket(sample.funding_zscore_30, -1.0, 1.0)
    oi_bucket = _signed_bucket(sample.oi_zscore_30, -1.0, 1.0)
    oi_change_bucket = _signed_bucket(sample.oi_change_pct_1h, -0.005, 0.005)
    taker_state = _taker_state(sample)
    ls_state = _ls_state(sample)
    adx_bucket = _bucket(sample.adx_14, [20, 30], ["ADX_LT_20", "ADX_20_30", "ADX_GE_30"])
    cost_bucket = _bucket(sample.cost_r_estimate, [0.25, 0.50], ["COST_LT_0_25R", "COST_0_25_0_50R", "COST_GE_0_50R"])
    return [
        ("symbol", sample.symbol),
        ("direction", sample.direction),
        ("regime", sample.regime_label),
        ("direction_x_regime", f"{sample.direction}|{sample.regime_label}"),
        ("funding_extreme_flag", sample.funding_extreme_flag),
        ("funding_zscore_bucket", funding_bucket),
        ("oi_zscore_bucket", oi_bucket),
        ("oi_change_bucket", oi_change_bucket),
        ("oi_price_divergence", sample.oi_price_divergence),
        ("ls_crowding_state", ls_state),
        ("ls_ratio_bucket", _bucket(sample.ls_ratio, [0.7, 1.0, 1.8], ["LS_LT_0_7", "LS_0_7_1_0", "LS_1_0_1_8", "LS_GT_1_8"])),
        ("taker_pressure_state", taker_state),
        ("taker_buy_ratio_bucket", _bucket(sample.taker_buy_ratio, [0.4, 0.5, 0.6], ["TAKER_LT_0_4", "TAKER_0_4_0_5", "TAKER_0_5_0_6", "TAKER_GT_0_6"])),
        ("derivative_contrarian_setup", _contrarian_setup(sample)),
        ("funding_x_oi_divergence", f"{sample.funding_extreme_flag}|{sample.oi_price_divergence}"),
        ("ls_x_taker_pressure", f"{ls_state}|{taker_state}"),
        ("regime_x_funding", f"{sample.regime_label}|{sample.funding_extreme_flag}"),
        ("regime_x_oi_divergence", f"{sample.regime_label}|{sample.oi_price_divergence}"),
        ("direction_x_funding", f"{sample.direction}|{sample.funding_extreme_flag}"),
        ("direction_x_ls", f"{sample.direction}|{ls_state}"),
        ("direction_x_taker", f"{sample.direction}|{taker_state}"),
        ("adx_x_derivative_crowding", f"{adx_bucket}|{_contrarian_setup(sample)}"),
        ("cost_x_derivative_crowding", f"{cost_bucket}|{_contrarian_setup(sample)}"),
        ("all_derivatives_available", str(bool(sample.all_derivatives_available))),
    ]


def _summarize_group(split: str, family: str, value: str, direction: str, group: Sequence[DerivativeDirectionalSample]) -> DerivativeAttributionRow:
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
    pf = _safe_div(pos_sum, neg_sum, 0.0)
    viable = count >= MIN_GROUP_SAMPLES_DEFAULT and _safe_div(positives, count) >= DIAGNOSTIC_MIN_WIN_RATE and avg_net > DIAGNOSTIC_MIN_AVG_NET_R and pf >= DIAGNOSTIC_MIN_PROFIT_FACTOR
    return DerivativeAttributionRow(
        split=split,
        condition_family=family,
        condition_value=value,
        direction=direction,
        sample_count=count,
        positive_count=positives,
        negative_count=negatives,
        neutral_count=neutrals,
        win_rate=_round(_safe_div(positives, count), 8),
        average_gross_r=_round(_safe_div(sum(gross_vals), count), 8),
        average_net_r=_round(avg_net, 8),
        median_net_r=_round(_median(net_vals), 8),
        profit_factor_net=_round(pf, 8),
        average_cost_r=_round(_safe_div(sum(s.cost_r_estimate for s in group), count), 8),
        symbol_count=len(symbols),
        top_symbol=top_symbol,
        top_symbol_share=_round(top_share, 8),
        diagnostic_edge_viable=bool(viable),
        notes="RECENT_WINDOW_DIAGNOSTIC_ONLY_NOT_A_SIGNAL_SELECTION",
    )


def build_attribution_rows(samples: Sequence[DerivativeDirectionalSample], min_group_samples: int = MIN_GROUP_SAMPLES_DEFAULT) -> List[DerivativeAttributionRow]:
    buckets: Dict[Tuple[str, str, str, str], List[DerivativeDirectionalSample]] = {}
    for sample in samples:
        split_values = [sample.split, "ALL"]
        for split in split_values:
            for family, value in condition_values(sample):
                key = (split, family, value, sample.direction)
                buckets.setdefault(key, []).append(sample)
                if sample.direction in {"LONG", "SHORT"}:
                    key_any = (split, family, value, "ANY")
                    buckets.setdefault(key_any, []).append(sample)
    rows: List[DerivativeAttributionRow] = []
    for (split, family, value, direction), group in sorted(buckets.items()):
        threshold = MIN_HOLDOUT_GROUP_SAMPLES if split == "HOLDOUT" else min_group_samples
        if len(group) >= threshold:
            rows.append(_summarize_group(split, family, value, direction, group))
    return rows


def build_top_conditions(rows: Sequence[DerivativeAttributionRow]) -> List[TopDerivativeConditionRow]:
    by_key: Dict[Tuple[str, str, str], Dict[str, DerivativeAttributionRow]] = {}
    for row in rows:
        key = (row.condition_family, row.condition_value, row.direction)
        by_key.setdefault(key, {})[row.split] = row
    top: List[TopDerivativeConditionRow] = []
    for (family, value, direction), splits in by_key.items():
        train = splits.get("TRAIN")
        holdout = splits.get("HOLDOUT")
        all_row = splits.get("ALL")
        if not train or not holdout or not all_row:
            continue
        stable = bool(train.diagnostic_edge_viable and holdout.sample_count >= MIN_HOLDOUT_GROUP_SAMPLES and holdout.win_rate >= DIAGNOSTIC_MIN_WIN_RATE and holdout.average_net_r > DIAGNOSTIC_MIN_AVG_NET_R and holdout.profit_factor_net >= DIAGNOSTIC_MIN_PROFIT_FACTOR)
        if stable or train.diagnostic_edge_viable:
            top.append(TopDerivativeConditionRow(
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
                stable_positive_train_and_holdout=stable,
            ))
    top.sort(key=lambda r: (not r.stable_positive_train_and_holdout, -r.train_average_net_r, -r.train_win_rate, -r.train_sample_count, r.condition_key))
    return top[:50]


def attribution_dictionary() -> Dict[str, Any]:
    return {
        "version": VERSION,
        "step_name": STEP_NAME,
        "source": "r54.0A recent-window public derivatives feature dataset",
        "purpose": "Diagnose whether public funding/open-interest/long-short/taker features separate directional triple-barrier labels.",
        "derivative_condition_families": [
            "funding_extreme_flag", "funding_zscore_bucket", "oi_zscore_bucket", "oi_change_bucket",
            "oi_price_divergence", "ls_crowding_state", "taker_pressure_state", "derivative_contrarian_setup",
            "funding_x_oi_divergence", "ls_x_taker_pressure", "regime_x_funding", "direction_x_funding",
        ],
        "splits": {"TRAIN": DEFAULT_TRAIN_FRACTION, "HOLDOUT": 1.0 - DEFAULT_TRAIN_FRACTION, "ALL": "diagnostic aggregation only"},
        "no_activation": FORBIDDEN_BOUNDARIES,
    }


def make_report(
    source_report: Dict[str, Any],
    source_rows: Sequence[Dict[str, str]],
    samples: Sequence[DerivativeDirectionalSample],
    attribution_rows: Sequence[DerivativeAttributionRow],
    top_conditions: Sequence[TopDerivativeConditionRow],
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
) -> R54_1_Report:
    train_count = sum(1 for s in samples if s.split == "TRAIN")
    holdout_count = sum(1 for s in samples if s.split == "HOLDOUT")
    stable_count = sum(1 for row in top_conditions if row.stable_positive_train_and_holdout)
    blockers = list(source_blockers)
    warnings = list(source_warnings)
    if len(samples) < MIN_DIRECTIONAL_SAMPLES:
        blockers.append("DIRECTIONAL_SAMPLE_COUNT_BELOW_MINIMUM")
    if not attribution_rows:
        blockers.append("NO_DERIVATIVE_ATTRIBUTION_ROWS_CREATED")
    if not source_ok:
        blockers.append("SOURCE_R54_0A_CONTRACT_NOT_READY_FOR_ATTRIBUTION")
    contract = not blockers
    decision = "PUBLIC_DERIVATIVES_FEATURE_ATTRIBUTION_READY_FOR_CANDIDATE_CONSTRUCTION_NO_ACTIVATION" if contract else "PUBLIC_DERIVATIVES_FEATURE_ATTRIBUTION_HELD_SOURCE_OR_SAMPLE_CONTRACT_NO_ACTIVATION"
    next_step = "R54_2_PUBLIC_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_TRAIN_ONLY_NO_ACTIVATION" if contract else "R54_0B_PUBLIC_DERIVATIVES_SOURCE_WINDOW_REVIEW_NO_ACTIVATION"
    return R54_1_Report(
        r54_1_status="PUBLIC_DERIVATIVES_FEATURE_ATTRIBUTION_COMPLETED",
        r54_1_decision=decision,
        version=VERSION,
        step_name=STEP_NAME,
        source_r54_0a_report_loaded=bool(source_report),
        source_r54_0a_decision=str(source_report.get("r54_0a_decision", "")),
        source_r54_0a_dataset_contract_passed=bool(source_report.get("dataset_contract_passed", False)),
        source_r54_0a_derivative_coverage_contract_passed=bool(source_report.get("derivative_coverage_contract_passed", False)),
        source_recent_window_mode=bool(source_report.get("recent_derivatives_window_mode", True)),
        source_feature_dataset_loaded=bool(source_rows),
        source_feature_row_count=len(source_rows),
        directional_sample_count=len(samples),
        train_fraction=_round(train_fraction, 4),
        train_sample_count=train_count,
        holdout_sample_count=holdout_count,
        train_holdout_diagnostic_split_used=True,
        attribution_row_count=len(attribution_rows),
        top_derivative_condition_count=len(top_conditions),
        stable_positive_derivative_condition_count=stable_count,
        minimum_source_feature_rows=MIN_SOURCE_FEATURE_ROWS,
        minimum_directional_samples=MIN_DIRECTIONAL_SAMPLES,
        minimum_group_samples=min_group_samples,
        derivative_attribution_contract_passed=contract,
        attribution_only=True,
        strategy_selected=False,
        signal_candidate_selected=False,
        fixed_rule_selected=False,
        walk_forward_validation_used=False,
        oos_acceptance_gate_used=False,
        parameter_tuning_on_oos=False,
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


def run_public_derivatives_feature_attribution(
    source_dir: str | Path = DEFAULT_SOURCE_DIR,
    output_dir: str | Path = DEFAULT_OUTPUT_DIR,
    train_fraction: float = DEFAULT_TRAIN_FRACTION,
    min_group_samples: int = MIN_GROUP_SAMPLES_DEFAULT,
    progress: bool = False,
) -> R54_1_Report:
    source_report = load_source_report(source_dir)
    source_rows = load_source_dataset(source_dir)
    source_ok, blockers, warnings = validate_source_contract(source_report, source_rows)
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    samples = build_directional_samples(source_rows, train_fraction=train_fraction)
    attribution_rows = build_attribution_rows(samples, min_group_samples=min_group_samples)
    top_conditions = build_top_conditions(attribution_rows)
    if progress:
        print(f"r54_1_progress=source_feature_rows:{len(source_rows)}")
        print(f"r54_1_progress=directional_samples:{len(samples)}")
        print(f"r54_1_progress=attribution_rows:{len(attribution_rows)}")
        print(f"r54_1_progress=top_derivative_conditions:{len(top_conditions)}")
    samples_path = output / "r54_1_derivatives_directional_samples.csv"
    attribution_path = output / "r54_1_derivative_feature_attribution.csv"
    top_conditions_path = output / "r54_1_top_derivative_conditions.csv"
    dictionary_path = output / "r54_1_attribution_dictionary.json"
    report_path = output / "r54_1_public_derivatives_feature_attribution_report.json"
    _write_dataclass_csv(samples_path, samples)
    _write_dataclass_csv(attribution_path, attribution_rows)
    _write_dataclass_csv(top_conditions_path, top_conditions)
    dictionary_path.write_text(json.dumps(attribution_dictionary(), indent=2, sort_keys=True), encoding="utf-8")
    report = make_report(source_report, source_rows, samples, attribution_rows, top_conditions, source_ok, blockers, warnings, output, report_path, attribution_path, top_conditions_path, samples_path, dictionary_path, train_fraction, min_group_samples)
    report_path.write_text(json.dumps(asdict(report), indent=2, sort_keys=True), encoding="utf-8")
    return report


def main(argv: Optional[Sequence[str]] = None) -> R54_1_Report:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--source-dir", default=str(DEFAULT_SOURCE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--train-fraction", type=float, default=DEFAULT_TRAIN_FRACTION)
    parser.add_argument("--min-group-samples", type=int, default=MIN_GROUP_SAMPLES_DEFAULT)
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    output = Path(args.output_dir)
    if args.overwrite_output and output.exists():
        for child in output.glob("*"):
            if child.is_file():
                child.unlink()
    report = run_public_derivatives_feature_attribution(
        source_dir=args.source_dir,
        output_dir=output,
        train_fraction=args.train_fraction,
        min_group_samples=max(5, int(args.min_group_samples)),
        progress=args.progress,
    )
    print(f"r54_1_status={report.r54_1_status}")
    print(f"r54_1_decision={report.r54_1_decision}")
    print(f"version={report.version}")
    print(f"source_r54_0a_report_loaded={report.source_r54_0a_report_loaded}")
    print(f"source_r54_0a_dataset_contract_passed={report.source_r54_0a_dataset_contract_passed}")
    print(f"source_r54_0a_derivative_coverage_contract_passed={report.source_r54_0a_derivative_coverage_contract_passed}")
    print(f"source_feature_row_count={report.source_feature_row_count}")
    print(f"directional_sample_count={report.directional_sample_count}")
    print(f"train_sample_count={report.train_sample_count}")
    print(f"holdout_sample_count={report.holdout_sample_count}")
    print(f"attribution_row_count={report.attribution_row_count}")
    print(f"top_derivative_condition_count={report.top_derivative_condition_count}")
    print(f"stable_positive_derivative_condition_count={report.stable_positive_derivative_condition_count}")
    print(f"derivative_attribution_contract_passed={report.derivative_attribution_contract_passed}")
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
