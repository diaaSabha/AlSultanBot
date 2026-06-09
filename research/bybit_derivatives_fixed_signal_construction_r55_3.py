
"""
AlSultanBot r55.3 - Bybit Derivatives Fixed Signal Construction / Train Only / No Activation.

Purpose:
    Construct fixed Bybit-derivatives signal candidates from the approved r55.2
    directional samples using TRAIN rows only. HOLDOUT rows are counted as reserved
    but never inspected for candidate metrics, candidate selection, parameter tuning,
    or rule modification. The next step must validate any eligible candidate OOS.

Inputs:
    - memory/bybit_derivatives_feature_attribution_r55_2/r55_2_bybit_derivatives_feature_attribution_report.json
    - memory/bybit_derivatives_feature_attribution_r55_2/r55_2_bybit_derivatives_directional_samples.csv

Outputs:
    - r55_3_bybit_derivatives_fixed_signal_candidates.csv
    - r55_3_candidate_rulebook.json
    - r55_3_train_bybit_condition_seeds.csv
    - r55_3_train_candidate_samples.csv
    - r55_3_bybit_derivatives_fixed_signal_construction_report.json

Boundaries:
    - Local file analysis only; no network requests.
    - No API key, private endpoints, signed requests, account endpoints, or orders.
    - No OOS validation, paper trading, runtime parameter publish, or live trading.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple
import argparse
import csv
import json
import math

VERSION = "0.45.7.55-r55.3"
STEP_NAME = "Bybit Derivatives Fixed Signal Construction / Train Only / No Activation"
SOURCE_STEP_VERSION = "0.45.7.55-r55.2"
DEFAULT_SOURCE_DIR = Path("memory/bybit_derivatives_feature_attribution_r55_2")
DEFAULT_OUTPUT_DIR = Path("memory/bybit_derivatives_fixed_signal_construction_r55_3")
SOURCE_REPORT = "r55_2_bybit_derivatives_feature_attribution_report.json"
SOURCE_SAMPLES = "r55_2_bybit_derivatives_directional_samples.csv"

MIN_SOURCE_DIRECTIONAL_SAMPLES = 100_000
MIN_TRAIN_SAMPLES = 80_000
MIN_HOLDOUT_SAMPLES_RESERVED = 35_000
MIN_SEED_TRAIN_SAMPLES = 220
MIN_CANDIDATE_TRAIN_SAMPLES = 360
MIN_CANDIDATE_TRAIN_WIN_RATE = 0.505
MIN_CANDIDATE_TRAIN_AVG_NET_R = 0.0
MIN_CANDIDATE_TRAIN_PROFIT_FACTOR = 1.03
MIN_CANDIDATE_SYMBOL_COUNT = 5
MAX_CANDIDATE_TOP_SYMBOL_SHARE = 0.45
MAX_RULEBOOK_CANDIDATES = 18
MAX_SAMPLE_AUDIT_ROWS_PER_CANDIDATE = 2500

FORBIDDEN_BOUNDARIES: Dict[str, Any] = {
    "train_only_candidate_construction_used": True,
    "source_r55_2_attribution_required": True,
    "bybit_free_public_derivatives_source": True,
    "public_network_requests_executed": False,
    "network_used": False,
    "strategy_selected_for_activation": False,
    "paper_start_allowed": False,
    "holdout_metrics_calculated": False,
    "holdout_used_for_candidate_selection": False,
    "walk_forward_validation_used": False,
    "oos_acceptance_gate_used": False,
    "parameter_tuning_on_oos": False,
    "candidate_rules_modified_by_oos": False,
    "runtime_parameters_published": False,
    "paper_trading_started": False,
    "paper_order_created": False,
    "real_order_created": False,
    "real_order_request_created": False,
    "live_trading": False,
    "real_credentials_loaded": False,
    "api_key_required": False,
    "api_key_used": False,
    "api_key_loaded": False,
    "api_key_persisted": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "account_endpoint_used": False,
    "order_endpoint_used": False,
    "withdrawal_endpoint_used": False,
    "coin_glass_used": False,
    "information_bars_used": False,
    "price_extension_signal_used": False,
    "r50_r51_signal_used": False,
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
class TrainBybitConditionSeed:
    seed_id: str
    condition_family: str
    condition_value: str
    direction: str
    train_sample_count: int
    train_win_rate: float
    train_average_net_r: float
    train_profit_factor_net: float
    train_average_cost_r: float
    train_symbol_count: int
    train_top_symbol: str
    train_top_symbol_share: float
    train_seed_viable: bool
    notes: str


@dataclass(frozen=True)
class FixedBybitCandidate:
    candidate_id: str
    candidate_name: str
    candidate_type: str
    rule_description: str
    rule_source: str
    train_sample_count: int
    train_positive_count: int
    train_negative_count: int
    train_neutral_count: int
    train_win_rate: float
    train_average_gross_r: float
    train_average_net_r: float
    train_median_net_r: float
    train_profit_factor_net: float
    train_average_cost_r: float
    train_symbol_count: int
    train_top_symbol: str
    train_top_symbol_share: float
    oos_review_eligible: bool
    rejection_reasons: str


@dataclass(frozen=True)
class TrainCandidateSampleRow:
    candidate_id: str
    symbol: str
    sample_time: str
    open_time_ms: int
    direction: str
    label: int
    net_r: float
    gross_r: float
    regime_label: str
    bybit_oi_price_divergence: str
    bybit_long_short_account_ratio: float
    bybit_account_ratio_zscore_30: float
    bybit_funding_rate_8h: float
    bybit_funding_zscore_30: float
    bybit_oi_change_pct_1h: float
    bybit_oi_change_zscore_30: float
    cost_r_estimate: float


@dataclass(frozen=True)
class R55_3_Report:
    r55_3_status: str
    r55_3_decision: str
    version: str
    step_name: str
    source_r55_2_report_loaded: bool
    source_r55_2_decision: str
    source_r55_2_bybit_derivative_attribution_contract_passed: bool
    source_directional_samples_loaded: bool
    source_directional_sample_count: int
    train_sample_count: int
    holdout_sample_count_ignored: int
    train_only_candidate_construction_used: bool
    holdout_metrics_calculated: bool
    holdout_used_for_candidate_selection: bool
    train_condition_seed_count: int
    viable_train_condition_seed_count: int
    candidate_rule_count: int
    constructed_candidate_count: int
    oos_review_eligible_candidate_count: int
    best_candidate_id_by_train_net: str
    best_candidate_train_win_rate: float
    best_candidate_train_average_net_r: float
    best_candidate_train_profit_factor_net: float
    minimum_candidate_train_samples: int
    minimum_candidate_train_win_rate: float
    minimum_candidate_train_average_net_r: float
    minimum_candidate_train_profit_factor: float
    minimum_candidate_symbol_count: int
    max_candidate_top_symbol_share: float
    candidate_construction_contract_passed: bool
    bybit_free_public_derivatives_source: bool
    public_network_requests_executed: bool
    network_used: bool
    coin_glass_used: bool
    information_bars_used: bool
    price_extension_signal_used: bool
    r50_r51_signal_used: bool
    walk_forward_validation_used: bool
    oos_acceptance_gate_used: bool
    parameter_tuning_on_oos: bool
    next_step_allowed: str
    paper_start_allowed: bool
    edge_evidence_approved_for_activation: bool
    runtime_parameters_published: bool
    real_order_created: bool
    paper_order_created: bool
    paper_trading_started: bool
    live_trading: bool
    blocker_summary: List[str]
    warning_summary: List[str]
    output_dir: str
    report_path: str
    candidate_path: str
    rulebook_path: str
    train_condition_seed_path: str
    train_candidate_sample_path: str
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


def load_directional_sample_rows(source_dir: str | Path = DEFAULT_SOURCE_DIR) -> List[Dict[str, str]]:
    return _read_csv_dicts(Path(source_dir) / SOURCE_SAMPLES)


def parse_samples(rows: Sequence[Dict[str, str]]) -> List[BybitDirectionalSample]:
    samples: List[BybitDirectionalSample] = []
    for idx, row in enumerate(rows):
        samples.append(BybitDirectionalSample(
            symbol=str(row.get("symbol", "")),
            interval=str(row.get("interval", "1h")),
            sample_time=str(row.get("sample_time", row.get("open_time_ms", ""))),
            open_time_ms=_safe_int(row, "open_time_ms", idx),
            row_index=_safe_int(row, "row_index", idx),
            chronological_rank=_safe_int(row, "chronological_rank", idx),
            chronological_count=_safe_int(row, "chronological_count", 0),
            split=str(row.get("split", "")),
            direction=str(row.get("direction", "")),
            label=_safe_int(row, "label", 0),
            gross_r=_round(_safe_float(row, "gross_r", 0.0), 8),
            net_r=_round(_safe_float(row, "net_r", 0.0), 8),
            exit_reason=str(row.get("exit_reason", "UNKNOWN")),
            close=_round(_safe_float(row, "close", 0.0), 10),
            regime_label=str(row.get("regime_label", "UNKNOWN")),
            trend_side=str(row.get("trend_side", "UNKNOWN")),
            range_position=_round(_safe_float(row, "range_position", 0.0), 8),
            atr_pct=_round(_safe_float(row, "atr_pct", 0.0), 8),
            adx_14=_round(_safe_float(row, "adx_14", 0.0), 8),
            rsi_14=_round(_safe_float(row, "rsi_14", 0.0), 8),
            volume_ratio_20=_round(_safe_float(row, "volume_ratio_20", 0.0), 8),
            four_hour_alignment=str(row.get("four_hour_alignment", "UNKNOWN")),
            cost_r_estimate=_round(_safe_float(row, "cost_r_estimate", 0.0), 8),
            bybit_oi=_round(_safe_float(row, "bybit_oi", 0.0), 4),
            bybit_oi_change_pct_1h=_round(_safe_float(row, "bybit_oi_change_pct_1h", 0.0), 8),
            bybit_oi_zscore_30=_round(_safe_float(row, "bybit_oi_zscore_30", 0.0), 8),
            bybit_oi_change_zscore_30=_round(_safe_float(row, "bybit_oi_change_zscore_30", 0.0), 8),
            bybit_oi_price_divergence=str(row.get("bybit_oi_price_divergence", "UNKNOWN")),
            bybit_long_short_account_ratio=_round(_safe_float(row, "bybit_long_short_account_ratio", 0.0), 8),
            bybit_account_ratio_zscore_30=_round(_safe_float(row, "bybit_account_ratio_zscore_30", 0.0), 8),
            bybit_crowded_long_flag=_safe_bool(row, "bybit_crowded_long_flag", False),
            bybit_crowded_short_flag=_safe_bool(row, "bybit_crowded_short_flag", False),
            bybit_funding_rate_8h=_round(_safe_float(row, "bybit_funding_rate_8h", 0.0), 10),
            bybit_funding_zscore_30=_round(_safe_float(row, "bybit_funding_zscore_30", 0.0), 8),
            bybit_funding_extreme_positive_flag=_safe_bool(row, "bybit_funding_extreme_positive_flag", False),
            bybit_funding_extreme_negative_flag=_safe_bool(row, "bybit_funding_extreme_negative_flag", False),
            bybit_all_derivatives_available=_safe_bool(row, "bybit_all_derivatives_available", False),
            source_derivatives_exchange=str(row.get("source_derivatives_exchange", "BYBIT_PUBLIC_LINEAR")),
        ))
    return samples


def validate_source_contract(report: Dict[str, Any], samples: Sequence[BybitDirectionalSample]) -> Tuple[bool, List[str], List[str]]:
    blockers: List[str] = []
    warnings: List[str] = []
    if not report:
        blockers.append("SOURCE_R55_2_REPORT_NOT_LOADED")
    if not bool(report.get("bybit_derivative_attribution_contract_passed", False)):
        blockers.append("SOURCE_R55_2_ATTRIBUTION_CONTRACT_NOT_PASSED")
    if report.get("next_step_allowed") != "R55_3_BYBIT_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_TRAIN_ONLY_NO_ACTIVATION":
        warnings.append("SOURCE_R55_2_NEXT_STEP_NOT_R55_3")
    if int(report.get("directional_sample_count", len(samples))) < MIN_SOURCE_DIRECTIONAL_SAMPLES:
        blockers.append("SOURCE_DIRECTIONAL_SAMPLE_COUNT_BELOW_MINIMUM")
    if len(samples) < MIN_SOURCE_DIRECTIONAL_SAMPLES:
        blockers.append("DIRECTIONAL_SAMPLE_FILE_COUNT_BELOW_MINIMUM")
    train_count = sum(1 for s in samples if s.split == "TRAIN")
    holdout_count = sum(1 for s in samples if s.split == "HOLDOUT")
    if train_count < MIN_TRAIN_SAMPLES:
        blockers.append("TRAIN_SAMPLE_COUNT_BELOW_MINIMUM")
    if holdout_count < MIN_HOLDOUT_SAMPLES_RESERVED:
        blockers.append("HOLDOUT_RESERVED_SAMPLE_COUNT_BELOW_MINIMUM")
    if any(s.interval not in ("1h", "") for s in samples):
        blockers.append("SOURCE_INTERVAL_NOT_1H")
    if not all(s.split in {"TRAIN", "HOLDOUT"} for s in samples):
        warnings.append("UNEXPECTED_SPLIT_VALUES_PRESENT")
    if not all(s.source_derivatives_exchange in {"BYBIT_PUBLIC_LINEAR", ""} for s in samples[:100]):
        warnings.append("SOURCE_DERIVATIVES_EXCHANGE_NOT_BYBIT_PUBLIC_LINEAR")
    return (not blockers), blockers, warnings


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


def _directional_mtf_match(sample: BybitDirectionalSample) -> str:
    align = str(sample.four_hour_alignment).upper()
    if sample.direction == "LONG" and ("BULL" in align or "UP" in align or "WITH" in align):
        return "MATCH_OR_SUPPORTIVE"
    if sample.direction == "SHORT" and ("BEAR" in align or "DOWN" in align or "WITH" in align):
        return "MATCH_OR_SUPPORTIVE"
    if "UNKNOWN" in align:
        return "UNKNOWN"
    return "NO_MATCH"


def condition_values(sample: BybitDirectionalSample) -> List[Tuple[str, str]]:
    funding_state = _funding_extreme_state(sample)
    funding_bucket = _signed_bucket(sample.bybit_funding_zscore_30, -1.0, 1.0)
    funding_rate_bucket = _signed_bucket(sample.bybit_funding_rate_8h, -0.0005, 0.0005)
    oi_bucket = _signed_bucket(sample.bybit_oi_zscore_30, -1.0, 1.0)
    oi_change_z_bucket = _signed_bucket(sample.bybit_oi_change_zscore_30, -1.0, 1.0)
    oi_change_pct_bucket = _signed_bucket(sample.bybit_oi_change_pct_1h, -0.05, 0.05)
    account_state = _account_state(sample)
    account_z_bucket = _signed_bucket(sample.bybit_account_ratio_zscore_30, -1.0, 1.0)
    contrarian = _derivative_contrarian_setup(sample)
    adx_bucket = _bucket(sample.adx_14, [20, 30], ["ADX_LT_20", "ADX_20_30", "ADX_GE_30"])
    cost_bucket = _bucket(sample.cost_r_estimate, [0.25, 0.50], ["COST_LT_0_25R", "COST_0_25_0_50R", "COST_GE_0_50R"])
    rsi_bucket = _bucket(sample.rsi_14, [35, 50, 65], ["RSI_LT_35", "RSI_35_50", "RSI_50_65", "RSI_GE_65"])
    volume_bucket = _bucket(sample.volume_ratio_20, [0.8, 1.0, 1.2, 1.5], ["VOL_LT_0_8", "VOL_0_8_1_0", "VOL_1_0_1_2", "VOL_1_2_1_5", "VOL_GE_1_5"])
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
        ("bybit_derivative_contrarian_setup", contrarian),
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
        ("adx_x_bybit_crowding", f"{adx_bucket}|{contrarian}"),
        ("rsi_x_bybit_crowding", f"{rsi_bucket}|{contrarian}"),
        ("cost_x_bybit_crowding", f"{cost_bucket}|{contrarian}"),
        ("volume_x_bybit_crowding", f"{volume_bucket}|{contrarian}"),
        ("four_hour_alignment_x_bybit_contrarian", f"{sample.four_hour_alignment}|{contrarian}"),
        ("directional_mtf_match_x_bybit_contrarian", f"{_directional_mtf_match(sample)}|{contrarian}"),
        ("bybit_all_derivatives_available", str(bool(sample.bybit_all_derivatives_available))),
    ]


def _summarize_samples(samples: Sequence[BybitDirectionalSample]) -> Dict[str, Any]:
    count = len(samples)
    positives = sum(1 for s in samples if s.label > 0)
    negatives = sum(1 for s in samples if s.label < 0)
    neutrals = count - positives - negatives
    net_vals = [s.net_r for s in samples]
    gross_vals = [s.gross_r for s in samples]
    pos_sum = sum(max(0.0, s.net_r) for s in samples)
    neg_sum = abs(sum(min(0.0, s.net_r) for s in samples))
    symbols: Dict[str, int] = {}
    for s in samples:
        symbols[s.symbol] = symbols.get(s.symbol, 0) + 1
    top_symbol = max(symbols.items(), key=lambda kv: kv[1])[0] if symbols else ""
    pf = 999.0 if pos_sum > 0 and neg_sum == 0 else _safe_div(pos_sum, neg_sum, 0.0)
    return {
        "sample_count": count,
        "positive_count": positives,
        "negative_count": negatives,
        "neutral_count": neutrals,
        "win_rate": _round(_safe_div(positives, count), 8),
        "average_gross_r": _round(_safe_div(sum(gross_vals), count), 8),
        "average_net_r": _round(_safe_div(sum(net_vals), count), 8),
        "median_net_r": _round(_median(net_vals), 8),
        "profit_factor_net": _round(pf, 8),
        "average_cost_r": _round(_safe_div(sum(s.cost_r_estimate for s in samples), count), 8),
        "symbol_count": len(symbols),
        "top_symbol": top_symbol,
        "top_symbol_share": _round(_safe_div(max(symbols.values()) if symbols else 0, count), 8),
    }


def _seed_viability(summary: Dict[str, Any], min_samples: int = MIN_SEED_TRAIN_SAMPLES) -> bool:
    return bool(
        summary["sample_count"] >= min_samples
        and summary["win_rate"] >= MIN_CANDIDATE_TRAIN_WIN_RATE
        and summary["average_net_r"] > MIN_CANDIDATE_TRAIN_AVG_NET_R
        and summary["profit_factor_net"] >= MIN_CANDIDATE_TRAIN_PROFIT_FACTOR
        and summary["symbol_count"] >= 3
    )


def discover_train_condition_seeds(train_samples: Sequence[BybitDirectionalSample]) -> List[TrainBybitConditionSeed]:
    groups: Dict[Tuple[str, str, str], List[BybitDirectionalSample]] = {}
    for sample in train_samples:
        if not sample.bybit_all_derivatives_available:
            continue
        for family, value in condition_values(sample):
            groups.setdefault((family, value, sample.direction), []).append(sample)
    rows: List[TrainBybitConditionSeed] = []
    seed_index = 1
    for (family, value, direction), group in groups.items():
        if len(group) < MIN_SEED_TRAIN_SAMPLES:
            continue
        summary = _summarize_samples(group)
        viable = _seed_viability(summary)
        rows.append(TrainBybitConditionSeed(
            seed_id=f"R55_3_SEED_{seed_index:04d}",
            condition_family=family,
            condition_value=value,
            direction=direction,
            train_sample_count=int(summary["sample_count"]),
            train_win_rate=float(summary["win_rate"]),
            train_average_net_r=float(summary["average_net_r"]),
            train_profit_factor_net=float(summary["profit_factor_net"]),
            train_average_cost_r=float(summary["average_cost_r"]),
            train_symbol_count=int(summary["symbol_count"]),
            train_top_symbol=str(summary["top_symbol"]),
            train_top_symbol_share=float(summary["top_symbol_share"]),
            train_seed_viable=bool(viable),
            notes="TRAIN_SEED_VIABLE" if viable else "TRAIN_SEED_DIAGNOSTIC_ONLY",
        ))
        seed_index += 1
    rows.sort(key=lambda r: (r.train_seed_viable, r.train_average_net_r, r.train_profit_factor_net, r.train_win_rate, r.train_sample_count), reverse=True)
    return rows


def _matches_condition(sample: BybitDirectionalSample, family: str, value: str, direction: str) -> bool:
    if sample.direction != direction:
        return False
    return any(f == family and v == value for f, v in condition_values(sample))


def _fixed_rulebook_from_seeds(seeds: Sequence[TrainBybitConditionSeed]) -> List[Dict[str, Any]]:
    viable = [s for s in seeds if s.train_seed_viable]
    rules: List[Dict[str, Any]] = []
    for seed in viable[:10]:
        rules.append({
            "candidate_name": f"SEED_{seed.condition_family}_{seed.condition_value}_{seed.direction}",
            "candidate_type": "TRAIN_DISCOVERED_BYBIT_SINGLE_SEED",
            "rule_source": seed.seed_id,
            "rule_description": f"TRAIN-only Bybit seed: {seed.condition_family}={seed.condition_value}, direction={seed.direction}",
            "condition_family": seed.condition_family,
            "condition_value": seed.condition_value,
            "direction": seed.direction,
            "composite": "single_seed",
        })

    # Fixed concepts are pre-defined and evaluated on TRAIN only. They do not look at HOLDOUT.
    concept_rules = [
        {
            "candidate_name": "BYBIT_LONG_AGAINST_SHORT_CROWDING",
            "candidate_type": "FIXED_BYBIT_DERIVATIVES_CONCEPT",
            "rule_source": "R55_3_FIXED_BYBIT_CONTRARIAN_CROWDING_CONCEPT",
            "rule_description": "LONG only when Bybit account/funding state shows short crowding or negative funding extreme.",
            "direction": "LONG",
            "composite": "long_against_short_crowding",
        },
        {
            "candidate_name": "BYBIT_SHORT_AGAINST_LONG_CROWDING",
            "candidate_type": "FIXED_BYBIT_DERIVATIVES_CONCEPT",
            "rule_source": "R55_3_FIXED_BYBIT_CONTRARIAN_CROWDING_CONCEPT",
            "rule_description": "SHORT only when Bybit account/funding state shows long crowding or positive funding extreme.",
            "direction": "SHORT",
            "composite": "short_against_long_crowding",
        },
        {
            "candidate_name": "BYBIT_LOW_COST_CROWDING_REVERSAL",
            "candidate_type": "FIXED_BYBIT_DERIVATIVES_CONCEPT",
            "rule_source": "R55_3_FIXED_LOW_COST_BYBIT_CROWDING_CONCEPT",
            "rule_description": "Any contrarian Bybit derivative crowding setup with cost_r_estimate < 0.35R.",
            "direction": "ANY",
            "composite": "low_cost_bybit_crowding",
        },
        {
            "candidate_name": "BYBIT_OI_DIVERGENCE_REVERSAL",
            "candidate_type": "FIXED_BYBIT_DERIVATIVES_CONCEPT",
            "rule_source": "R55_3_FIXED_BYBIT_OI_DIVERGENCE_CONCEPT",
            "rule_description": "Contrarian crowding setup with non-neutral Bybit OI/price divergence and ADX >= 20.",
            "direction": "ANY",
            "composite": "oi_divergence_crowding_reversal",
        },
        {
            "candidate_name": "BYBIT_MTF_ALIGNED_CROWDING_REVERSAL",
            "candidate_type": "FIXED_BYBIT_DERIVATIVES_CONCEPT",
            "rule_source": "R55_3_FIXED_MTF_BYBIT_CROWDING_CONCEPT",
            "rule_description": "Contrarian Bybit derivative setup with supportive or unknown 4h alignment and ADX >= 20.",
            "direction": "ANY",
            "composite": "mtf_aligned_bybit_crowding",
        },
        {
            "candidate_name": "BYBIT_ACCOUNT_FUNDING_EXTREME_REVERSAL",
            "candidate_type": "FIXED_BYBIT_DERIVATIVES_CONCEPT",
            "rule_source": "R55_3_FIXED_ACCOUNT_FUNDING_EXTREME_CONCEPT",
            "rule_description": "Counter-crowding direction when both account state and funding state are extreme.",
            "direction": "ANY",
            "composite": "account_funding_extreme_reversal",
        },
    ]
    rules.extend(concept_rules)
    return rules[:MAX_RULEBOOK_CANDIDATES]


def _rule_matches(rule: Dict[str, Any], sample: BybitDirectionalSample) -> bool:
    comp = str(rule.get("composite", ""))
    contrarian = _derivative_contrarian_setup(sample)
    funding_state = _funding_extreme_state(sample)
    account_state = _account_state(sample)
    if comp == "single_seed":
        return _matches_condition(sample, str(rule["condition_family"]), str(rule["condition_value"]), str(rule["direction"]))
    if comp == "long_against_short_crowding":
        return sample.direction == "LONG" and contrarian == "LONG_AGAINST_SHORT_CROWDING"
    if comp == "short_against_long_crowding":
        return sample.direction == "SHORT" and contrarian == "SHORT_AGAINST_LONG_CROWDING"
    if comp == "low_cost_bybit_crowding":
        return contrarian != "NO_BYBIT_DERIVATIVE_CROWDING_REVERSAL" and sample.cost_r_estimate < 0.35
    if comp == "oi_divergence_crowding_reversal":
        return contrarian != "NO_BYBIT_DERIVATIVE_CROWDING_REVERSAL" and sample.bybit_oi_price_divergence not in {"", "UNKNOWN", "NONE"} and sample.adx_14 >= 20
    if comp == "mtf_aligned_bybit_crowding":
        if contrarian == "NO_BYBIT_DERIVATIVE_CROWDING_REVERSAL" or sample.adx_14 < 20:
            return False
        mtf = _directional_mtf_match(sample)
        return mtf in {"MATCH_OR_SUPPORTIVE", "UNKNOWN"}
    if comp == "account_funding_extreme_reversal":
        if sample.direction == "SHORT":
            return account_state in {"CROWDED_LONG", "LONG_LEAN"} and funding_state == "FUNDING_POSITIVE_EXTREME"
        if sample.direction == "LONG":
            return account_state in {"CROWDED_SHORT", "SHORT_LEAN"} and funding_state == "FUNDING_NEGATIVE_EXTREME"
    return False


def _candidate_rejection_reasons(summary: Dict[str, Any]) -> List[str]:
    reasons: List[str] = []
    if summary["sample_count"] < MIN_CANDIDATE_TRAIN_SAMPLES:
        reasons.append("TRAIN_SAMPLE_COUNT_BELOW_GATE")
    if summary["win_rate"] < MIN_CANDIDATE_TRAIN_WIN_RATE:
        reasons.append("TRAIN_WIN_RATE_BELOW_GATE")
    if summary["average_net_r"] <= MIN_CANDIDATE_TRAIN_AVG_NET_R:
        reasons.append("TRAIN_AVERAGE_NET_R_BELOW_GATE")
    if summary["profit_factor_net"] < MIN_CANDIDATE_TRAIN_PROFIT_FACTOR:
        reasons.append("TRAIN_PROFIT_FACTOR_BELOW_GATE")
    if summary["symbol_count"] < MIN_CANDIDATE_SYMBOL_COUNT:
        reasons.append("TRAIN_SYMBOL_COUNT_BELOW_GATE")
    if summary["top_symbol_share"] > MAX_CANDIDATE_TOP_SYMBOL_SHARE:
        reasons.append("TRAIN_TOP_SYMBOL_CONCENTRATION_ABOVE_GATE")
    return reasons


def construct_candidates(train_samples: Sequence[BybitDirectionalSample], seeds: Sequence[TrainBybitConditionSeed]) -> Tuple[List[FixedBybitCandidate], List[Dict[str, Any]], List[TrainCandidateSampleRow]]:
    rulebook = _fixed_rulebook_from_seeds(seeds)
    candidates: List[FixedBybitCandidate] = []
    sample_rows: List[TrainCandidateSampleRow] = []
    for idx, rule in enumerate(rulebook, start=1):
        candidate_id = f"R55_3_CANDIDATE_{idx:02d}_{str(rule['candidate_name']).upper()}"[:128]
        matched = [sample for sample in train_samples if _rule_matches(rule, sample)]
        summary = _summarize_samples(matched)
        reasons = _candidate_rejection_reasons(summary)
        eligible = not reasons
        candidates.append(FixedBybitCandidate(
            candidate_id=candidate_id,
            candidate_name=str(rule["candidate_name"]),
            candidate_type=str(rule["candidate_type"]),
            rule_description=str(rule["rule_description"]),
            rule_source=str(rule["rule_source"]),
            train_sample_count=int(summary["sample_count"]),
            train_positive_count=int(summary["positive_count"]),
            train_negative_count=int(summary["negative_count"]),
            train_neutral_count=int(summary["neutral_count"]),
            train_win_rate=float(summary["win_rate"]),
            train_average_gross_r=float(summary["average_gross_r"]),
            train_average_net_r=float(summary["average_net_r"]),
            train_median_net_r=float(summary["median_net_r"]),
            train_profit_factor_net=float(summary["profit_factor_net"]),
            train_average_cost_r=float(summary["average_cost_r"]),
            train_symbol_count=int(summary["symbol_count"]),
            train_top_symbol=str(summary["top_symbol"]),
            train_top_symbol_share=float(summary["top_symbol_share"]),
            oos_review_eligible=bool(eligible),
            rejection_reasons="|".join(reasons),
        ))
        for sample in matched[:MAX_SAMPLE_AUDIT_ROWS_PER_CANDIDATE]:
            sample_rows.append(TrainCandidateSampleRow(
                candidate_id=candidate_id,
                symbol=sample.symbol,
                sample_time=sample.sample_time,
                open_time_ms=sample.open_time_ms,
                direction=sample.direction,
                label=sample.label,
                net_r=sample.net_r,
                gross_r=sample.gross_r,
                regime_label=sample.regime_label,
                bybit_oi_price_divergence=sample.bybit_oi_price_divergence,
                bybit_long_short_account_ratio=sample.bybit_long_short_account_ratio,
                bybit_account_ratio_zscore_30=sample.bybit_account_ratio_zscore_30,
                bybit_funding_rate_8h=sample.bybit_funding_rate_8h,
                bybit_funding_zscore_30=sample.bybit_funding_zscore_30,
                bybit_oi_change_pct_1h=sample.bybit_oi_change_pct_1h,
                bybit_oi_change_zscore_30=sample.bybit_oi_change_zscore_30,
                cost_r_estimate=sample.cost_r_estimate,
            ))
    candidates.sort(key=lambda c: (c.oos_review_eligible, c.train_average_net_r, c.train_profit_factor_net, c.train_win_rate, c.train_sample_count), reverse=True)
    return candidates, rulebook, sample_rows


def _make_rulebook_json(rulebook: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "version": VERSION,
        "step_name": STEP_NAME,
        "rulebook_is_train_only": True,
        "source": "r55.2 Bybit directional samples",
        "holdout_used_for_candidate_selection": False,
        "candidate_rules_modified_by_oos": False,
        "candidate_rules": list(rulebook),
        "candidate_gates": {
            "min_candidate_train_samples": MIN_CANDIDATE_TRAIN_SAMPLES,
            "min_candidate_train_win_rate": MIN_CANDIDATE_TRAIN_WIN_RATE,
            "min_candidate_train_average_net_r": MIN_CANDIDATE_TRAIN_AVG_NET_R,
            "min_candidate_train_profit_factor": MIN_CANDIDATE_TRAIN_PROFIT_FACTOR,
            "min_candidate_symbol_count": MIN_CANDIDATE_SYMBOL_COUNT,
            "max_candidate_top_symbol_share": MAX_CANDIDATE_TOP_SYMBOL_SHARE,
        },
        "forbidden_boundaries": FORBIDDEN_BOUNDARIES,
    }


def make_report(
    source_report: Dict[str, Any],
    samples: Sequence[BybitDirectionalSample],
    report_loaded: bool,
    samples_loaded: bool,
    source_blockers: Sequence[str],
    source_warnings: Sequence[str],
    seeds: Sequence[TrainBybitConditionSeed],
    candidates: Sequence[FixedBybitCandidate],
    rulebook: Sequence[Dict[str, Any]],
    output: Path,
    report_path: Path,
    candidate_path: Path,
    rulebook_path: Path,
    seeds_path: Path,
    sample_path: Path,
) -> R55_3_Report:
    blockers = list(source_blockers)
    warnings = list(source_warnings)
    train_count = sum(1 for s in samples if s.split == "TRAIN")
    holdout_count = sum(1 for s in samples if s.split == "HOLDOUT")
    eligible_count = sum(1 for c in candidates if c.oos_review_eligible)
    viable_seed_count = sum(1 for s in seeds if s.train_seed_viable)
    if not blockers and not candidates:
        blockers.append("NO_BYBIT_DERIVATIVES_CANDIDATES_CONSTRUCTED")
    if not blockers and viable_seed_count <= 0:
        blockers.append("NO_VIABLE_TRAIN_BYBIT_DERIVATIVE_CONDITION_SEEDS")
    if eligible_count <= 0 and "NO_TRAIN_ONLY_BYBIT_DERIVATIVES_CANDIDATE_ELIGIBLE_FOR_OOS_REVIEW" not in blockers:
        blockers.append("NO_TRAIN_ONLY_BYBIT_DERIVATIVES_CANDIDATE_ELIGIBLE_FOR_OOS_REVIEW")
    contract = not blockers and eligible_count > 0
    source_contract_problem = any(b.startswith("SOURCE_") or b.startswith("DIRECTIONAL_SAMPLE_FILE") or b.startswith("TRAIN_SAMPLE_COUNT") or b.startswith("HOLDOUT_RESERVED") for b in blockers)
    if contract:
        decision = "BYBIT_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_READY_FOR_OOS_VALIDATION_NO_ACTIVATION"
        next_step = "R55_4_BYBIT_DERIVATIVES_WALK_FORWARD_OOS_VALIDATION_NO_ACTIVATION"
    elif source_contract_problem:
        decision = "BYBIT_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_HELD_SOURCE_OR_CONTRACT_REVIEW_REQUIRED_NO_ACTIVATION"
        next_step = "R55_3_SOURCE_CONTRACT_REVIEW_NO_ACTIVATION"
    elif "NO_TRAIN_ONLY_BYBIT_DERIVATIVES_CANDIDATE_ELIGIBLE_FOR_OOS_REVIEW" in blockers or "NO_VIABLE_TRAIN_BYBIT_DERIVATIVE_CONDITION_SEEDS" in blockers:
        decision = "BYBIT_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_HELD_TRAIN_CANDIDATE_NOT_READY_NO_ACTIVATION"
        next_step = "R55_3A_BYBIT_DERIVATIVES_SIGNAL_FEATURE_REBUILD_TRAIN_ONLY_REPAIR_NO_ACTIVATION"
    else:
        decision = "BYBIT_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_HELD_SOURCE_OR_CONTRACT_REVIEW_REQUIRED_NO_ACTIVATION"
        next_step = "R55_3_SOURCE_CONTRACT_REVIEW_NO_ACTIVATION"
    best = candidates[0] if candidates else None
    return R55_3_Report(
        r55_3_status="BYBIT_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_COMPLETED",
        r55_3_decision=decision,
        version=VERSION,
        step_name=STEP_NAME,
        source_r55_2_report_loaded=report_loaded,
        source_r55_2_decision=str(source_report.get("r55_2_decision", "")),
        source_r55_2_bybit_derivative_attribution_contract_passed=bool(source_report.get("bybit_derivative_attribution_contract_passed", False)),
        source_directional_samples_loaded=samples_loaded,
        source_directional_sample_count=len(samples),
        train_sample_count=train_count,
        holdout_sample_count_ignored=holdout_count,
        train_only_candidate_construction_used=True,
        holdout_metrics_calculated=False,
        holdout_used_for_candidate_selection=False,
        train_condition_seed_count=len(seeds),
        viable_train_condition_seed_count=viable_seed_count,
        candidate_rule_count=len(rulebook),
        constructed_candidate_count=len(candidates),
        oos_review_eligible_candidate_count=eligible_count,
        best_candidate_id_by_train_net=best.candidate_id if best else "",
        best_candidate_train_win_rate=best.train_win_rate if best else 0.0,
        best_candidate_train_average_net_r=best.train_average_net_r if best else 0.0,
        best_candidate_train_profit_factor_net=best.train_profit_factor_net if best else 0.0,
        minimum_candidate_train_samples=MIN_CANDIDATE_TRAIN_SAMPLES,
        minimum_candidate_train_win_rate=MIN_CANDIDATE_TRAIN_WIN_RATE,
        minimum_candidate_train_average_net_r=MIN_CANDIDATE_TRAIN_AVG_NET_R,
        minimum_candidate_train_profit_factor=MIN_CANDIDATE_TRAIN_PROFIT_FACTOR,
        minimum_candidate_symbol_count=MIN_CANDIDATE_SYMBOL_COUNT,
        max_candidate_top_symbol_share=MAX_CANDIDATE_TOP_SYMBOL_SHARE,
        candidate_construction_contract_passed=contract,
        bybit_free_public_derivatives_source=True,
        public_network_requests_executed=False,
        network_used=False,
        coin_glass_used=False,
        information_bars_used=False,
        price_extension_signal_used=False,
        r50_r51_signal_used=False,
        walk_forward_validation_used=False,
        oos_acceptance_gate_used=False,
        parameter_tuning_on_oos=False,
        next_step_allowed=next_step,
        paper_start_allowed=False,
        edge_evidence_approved_for_activation=False,
        runtime_parameters_published=False,
        real_order_created=False,
        paper_order_created=False,
        paper_trading_started=False,
        live_trading=False,
        blocker_summary=blockers,
        warning_summary=warnings,
        output_dir=str(output),
        report_path=str(report_path),
        candidate_path=str(candidate_path),
        rulebook_path=str(rulebook_path),
        train_condition_seed_path=str(seeds_path),
        train_candidate_sample_path=str(sample_path),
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
        sizing_modified=False,
        xgb_retrained=False,
    )


def run_bybit_derivatives_fixed_signal_construction(
    source_dir: str | Path = DEFAULT_SOURCE_DIR,
    output_dir: str | Path = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
) -> R55_3_Report:
    output = Path(output_dir)
    if overwrite_output and output.exists():
        for child in output.glob("*"):
            if child.is_file():
                child.unlink()
    output.mkdir(parents=True, exist_ok=True)
    report_loaded = False
    samples_loaded = False
    source_report: Dict[str, Any] = {}
    rows: List[Dict[str, str]] = []
    samples: List[BybitDirectionalSample] = []
    blockers: List[str] = []
    warnings: List[str] = []
    source_report = load_source_report(source_dir)
    report_loaded = bool(source_report)
    if not report_loaded:
        blockers.append("SOURCE_R55_2_REPORT_NOT_LOADED")
    rows = load_directional_sample_rows(source_dir)
    samples_loaded = bool(rows)
    if not samples_loaded:
        blockers.append("SOURCE_DIRECTIONAL_SAMPLES_NOT_LOADED")
    samples = parse_samples(rows)
    source_ok, src_blockers, src_warnings = validate_source_contract(source_report, samples)
    blockers.extend([b for b in src_blockers if b not in blockers])
    warnings.extend(src_warnings)
    train_samples = [s for s in samples if s.split == "TRAIN"]
    holdout_samples = [s for s in samples if s.split == "HOLDOUT"]
    if progress:
        print(f"r55_3_progress=source_directional_samples:{len(samples)}")
        print(f"r55_3_progress=train_samples_used:{len(train_samples)}")
        print(f"r55_3_progress=holdout_samples_ignored:{len(holdout_samples)}")
    seeds: List[TrainBybitConditionSeed] = []
    candidates: List[FixedBybitCandidate] = []
    rulebook: List[Dict[str, Any]] = []
    candidate_samples: List[TrainCandidateSampleRow] = []
    if not blockers:
        seeds = discover_train_condition_seeds(train_samples)
        candidates, rulebook, candidate_samples = construct_candidates(train_samples, seeds)
        if progress:
            print(f"r55_3_progress=train_bybit_condition_seeds:{len(seeds)}")
            print(f"r55_3_progress=viable_train_bybit_condition_seeds:{sum(1 for s in seeds if s.train_seed_viable)}")
            print(f"r55_3_progress=candidate_rows:{len(candidates)}")
            print(f"r55_3_progress=oos_review_eligible_candidates:{sum(1 for c in candidates if c.oos_review_eligible)}")
    candidates_path = output / "r55_3_bybit_derivatives_fixed_signal_candidates.csv"
    seeds_path = output / "r55_3_train_bybit_condition_seeds.csv"
    sample_path = output / "r55_3_train_candidate_samples.csv"
    rulebook_path = output / "r55_3_candidate_rulebook.json"
    report_path = output / "r55_3_bybit_derivatives_fixed_signal_construction_report.json"
    _write_dataclass_csv(candidates_path, candidates)
    _write_dataclass_csv(seeds_path, seeds)
    _write_dataclass_csv(sample_path, candidate_samples)
    _write_json(rulebook_path, _make_rulebook_json(rulebook))
    report = make_report(source_report, samples, report_loaded, samples_loaded, blockers, warnings, seeds, candidates, rulebook, output, report_path, candidates_path, rulebook_path, seeds_path, sample_path)
    _write_json(report_path, asdict(report))
    return report


def run_default_bybit_derivatives_fixed_signal_construction() -> R55_3_Report:
    return run_bybit_derivatives_fixed_signal_construction(overwrite_output=True, progress=True)


def main(argv: Optional[Sequence[str]] = None) -> R55_3_Report:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--source-dir", default=str(DEFAULT_SOURCE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    report = run_bybit_derivatives_fixed_signal_construction(
        source_dir=args.source_dir,
        output_dir=args.output_dir,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )
    print(f"r55_3_status={report.r55_3_status}")
    print(f"r55_3_decision={report.r55_3_decision}")
    print(f"version={report.version}")
    print(f"source_r55_2_report_loaded={report.source_r55_2_report_loaded}")
    print(f"source_r55_2_bybit_derivative_attribution_contract_passed={report.source_r55_2_bybit_derivative_attribution_contract_passed}")
    print(f"source_directional_sample_count={report.source_directional_sample_count}")
    print(f"train_sample_count={report.train_sample_count}")
    print(f"holdout_sample_count_ignored={report.holdout_sample_count_ignored}")
    print(f"train_only_candidate_construction_used={report.train_only_candidate_construction_used}")
    print(f"holdout_metrics_calculated={report.holdout_metrics_calculated}")
    print(f"holdout_used_for_candidate_selection={report.holdout_used_for_candidate_selection}")
    print(f"train_condition_seed_count={report.train_condition_seed_count}")
    print(f"viable_train_condition_seed_count={report.viable_train_condition_seed_count}")
    print(f"constructed_candidate_count={report.constructed_candidate_count}")
    print(f"oos_review_eligible_candidate_count={report.oos_review_eligible_candidate_count}")
    print(f"best_candidate_id_by_train_net={report.best_candidate_id_by_train_net}")
    print(f"best_candidate_train_win_rate={report.best_candidate_train_win_rate}")
    print(f"best_candidate_train_average_net_r={report.best_candidate_train_average_net_r}")
    print(f"best_candidate_train_profit_factor_net={report.best_candidate_train_profit_factor_net}")
    print(f"candidate_construction_contract_passed={report.candidate_construction_contract_passed}")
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
