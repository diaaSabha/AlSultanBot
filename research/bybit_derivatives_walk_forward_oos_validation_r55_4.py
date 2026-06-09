
"""
AlSultanBot r55.4 - Bybit Derivatives Walk-Forward OOS Validation / No Activation.

Purpose:
    Validate r55.3 fixed Bybit-derivatives candidates on the reserved HOLDOUT rows only.
    Candidate rules are loaded from r55.3 and are never modified, expanded, tuned, or
    selected using OOS data.

Inputs:
    - memory/bybit_derivatives_feature_attribution_r55_2/r55_2_bybit_derivatives_directional_samples.csv
    - memory/bybit_derivatives_fixed_signal_construction_r55_3/r55_3_bybit_derivatives_fixed_signal_candidates.csv
    - memory/bybit_derivatives_fixed_signal_construction_r55_3/r55_3_candidate_rulebook.json

Boundaries:
    - Local file validation only; no network requests.
    - Reserved HOLDOUT only for OOS metrics.
    - No candidate rule modification, no OOS tuning, no paper start, no runtime publish,
      no account endpoints, no orders, and no live trading.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple
import argparse
import csv
import json
import math

VERSION = "0.45.7.55-r55.4"
STEP_NAME = "Bybit Derivatives Walk-Forward OOS Validation / No Activation"
SOURCE_R55_2_DIR = Path("memory/bybit_derivatives_feature_attribution_r55_2")
SOURCE_R55_3_DIR = Path("memory/bybit_derivatives_fixed_signal_construction_r55_3")
DEFAULT_OUTPUT_DIR = Path("memory/bybit_derivatives_walk_forward_oos_validation_r55_4")

SOURCE_R55_2_REPORT = "r55_2_bybit_derivatives_feature_attribution_report.json"
SOURCE_R55_2_SAMPLES = "r55_2_bybit_derivatives_directional_samples.csv"
SOURCE_R55_3_REPORT = "r55_3_bybit_derivatives_fixed_signal_construction_report.json"
SOURCE_R55_3_CANDIDATES = "r55_3_bybit_derivatives_fixed_signal_candidates.csv"
SOURCE_R55_3_RULEBOOK = "r55_3_candidate_rulebook.json"

MIN_SOURCE_DIRECTIONAL_SAMPLES = 100_000
MIN_RESERVED_HOLDOUT_SAMPLES = 35_000
MIN_ELIGIBLE_TRAIN_CANDIDATES = 1
MIN_OOS_CANDIDATE_SAMPLES = 250
MIN_OOS_WIN_RATE = 0.505
MIN_OOS_AVG_NET_R = 0.0
MIN_OOS_PROFIT_FACTOR = 1.03
MIN_OOS_SYMBOL_COUNT = 5
MAX_OOS_TOP_SYMBOL_SHARE = 0.50
MIN_HOLDOUT_WINDOW_COUNT = 6
MIN_HOLDOUT_WINDOWS_PASSED = 4
MAX_CANDIDATES_TO_VALIDATE = 8

FORBIDDEN_BOUNDARIES: Dict[str, Any] = {
    "oos_validation_used": True,
    "walk_forward_validation_used": True,
    "reserved_holdout_only": True,
    "candidate_rules_loaded_from_r55_3": True,
    "candidate_rules_modified": False,
    "candidate_selection_on_oos": False,
    "parameter_tuning_on_oos": False,
    "train_rows_used_for_oos_metrics": False,
    "public_network_requests_executed": False,
    "network_used": False,
    "bybit_free_public_derivatives_source": True,
    "coin_glass_used": False,
    "information_bars_used": False,
    "price_extension_signal_used": False,
    "r50_r51_signal_used": False,
    "strategy_selected_for_activation": False,
    "runtime_parameters_published": False,
    "paper_start_allowed": False,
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
class OOSBybitCandidateMetric:
    candidate_id: str
    candidate_name: str
    candidate_type: str
    rule_source: str
    rule_description: str
    train_win_rate_reference: float
    train_average_net_r_reference: float
    train_profit_factor_net_reference: float
    oos_sample_count: int
    oos_positive_count: int
    oos_negative_count: int
    oos_neutral_count: int
    oos_win_rate: float
    oos_average_gross_r: float
    oos_average_net_r: float
    oos_median_net_r: float
    oos_profit_factor_net: float
    oos_average_cost_r: float
    oos_symbol_count: int
    oos_top_symbol: str
    oos_top_symbol_share: float
    holdout_window_count: int
    holdout_windows_passed: int
    holdout_window_pass_rate: float
    oos_validation_passed: bool
    rejection_reasons: str


@dataclass(frozen=True)
class OOSBybitWindowMetric:
    candidate_id: str
    window_index: int
    window_start_ms: int
    window_end_ms: int
    sample_count: int
    win_rate: float
    average_net_r: float
    profit_factor_net: float
    symbol_count: int
    top_symbol_share: float
    window_passed: bool
    rejection_reasons: str


@dataclass(frozen=True)
class OOSBybitCandidateSampleRow:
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
    holdout_window_index: int


@dataclass(frozen=True)
class R55_4_Report:
    r55_4_status: str
    r55_4_decision: str
    version: str
    step_name: str
    source_r55_2_report_loaded: bool
    source_r55_2_bybit_derivative_attribution_contract_passed: bool
    source_r55_3_report_loaded: bool
    source_r55_3_candidate_construction_contract_passed: bool
    source_directional_samples_loaded: bool
    source_directional_sample_count: int
    train_sample_count_ignored: int
    holdout_sample_count_used: int
    source_candidate_count: int
    eligible_candidate_count_from_r55_3: int
    validated_candidate_count: int
    oos_validation_passed_candidate_count: int
    best_oos_candidate_id: str
    best_oos_candidate_win_rate: float
    best_oos_candidate_average_net_r: float
    best_oos_candidate_profit_factor_net: float
    best_oos_candidate_sample_count: int
    holdout_window_count: int
    minimum_oos_candidate_samples: int
    minimum_oos_win_rate: float
    minimum_oos_average_net_r: float
    minimum_oos_profit_factor: float
    minimum_oos_symbol_count: int
    maximum_oos_top_symbol_share: float
    minimum_holdout_windows_passed: int
    oos_validation_contract_passed: bool
    reserved_holdout_only: bool
    candidate_rules_loaded_from_r55_3: bool
    candidate_rules_modified: bool
    candidate_selection_on_oos: bool
    parameter_tuning_on_oos: bool
    train_rows_used_for_oos_metrics: bool
    bybit_free_public_derivatives_source: bool
    public_network_requests_executed: bool
    network_used: bool
    coin_glass_used: bool
    information_bars_used: bool
    price_extension_signal_used: bool
    r50_r51_signal_used: bool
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
    oos_candidate_metrics_path: str
    oos_window_metrics_path: str
    oos_candidate_samples_path: str
    validation_manifest_path: str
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


def load_source_r55_2_report(source_dir: str | Path = SOURCE_R55_2_DIR) -> Dict[str, Any]:
    return _read_json(Path(source_dir) / SOURCE_R55_2_REPORT)


def load_source_r55_3_report(source_dir: str | Path = SOURCE_R55_3_DIR) -> Dict[str, Any]:
    return _read_json(Path(source_dir) / SOURCE_R55_3_REPORT)


def load_directional_sample_rows(source_dir: str | Path = SOURCE_R55_2_DIR) -> List[Dict[str, str]]:
    return _read_csv_dicts(Path(source_dir) / SOURCE_R55_2_SAMPLES)


def load_candidate_rows(source_dir: str | Path = SOURCE_R55_3_DIR) -> List[Dict[str, str]]:
    return _read_csv_dicts(Path(source_dir) / SOURCE_R55_3_CANDIDATES)


def load_rulebook(source_dir: str | Path = SOURCE_R55_3_DIR) -> Dict[str, Any]:
    return _read_json(Path(source_dir) / SOURCE_R55_3_RULEBOOK)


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


def _matches_condition(sample: BybitDirectionalSample, family: str, value: str, direction: str) -> bool:
    if sample.direction != direction:
        return False
    return any(f == family and v == value for f, v in condition_values(sample))


def _rule_matches(rule: Dict[str, Any], sample: BybitDirectionalSample) -> bool:
    comp = str(rule.get("composite", ""))
    contrarian = _derivative_contrarian_setup(sample)
    funding_state = _funding_extreme_state(sample)
    account_state = _account_state(sample)
    if comp == "single_seed":
        return _matches_condition(sample, str(rule.get("condition_family", "")), str(rule.get("condition_value", "")), str(rule.get("direction", "")))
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
        return _directional_mtf_match(sample) in {"MATCH_OR_SUPPORTIVE", "UNKNOWN"}
    if comp == "account_funding_extreme_reversal":
        if sample.direction == "SHORT":
            return account_state in {"CROWDED_LONG", "LONG_LEAN"} and funding_state == "FUNDING_POSITIVE_EXTREME"
        if sample.direction == "LONG":
            return account_state in {"CROWDED_SHORT", "SHORT_LEAN"} and funding_state == "FUNDING_NEGATIVE_EXTREME"
    return False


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


def _metric_rejection_reasons(summary: Dict[str, Any]) -> List[str]:
    reasons: List[str] = []
    if summary["sample_count"] < MIN_OOS_CANDIDATE_SAMPLES:
        reasons.append("OOS_SAMPLE_COUNT_BELOW_GATE")
    if summary["win_rate"] < MIN_OOS_WIN_RATE:
        reasons.append("OOS_WIN_RATE_BELOW_GATE")
    if summary["average_net_r"] <= MIN_OOS_AVG_NET_R:
        reasons.append("OOS_AVERAGE_NET_R_BELOW_GATE")
    if summary["profit_factor_net"] < MIN_OOS_PROFIT_FACTOR:
        reasons.append("OOS_PROFIT_FACTOR_BELOW_GATE")
    if summary["symbol_count"] < MIN_OOS_SYMBOL_COUNT:
        reasons.append("OOS_SYMBOL_COUNT_BELOW_GATE")
    if summary["top_symbol_share"] > MAX_OOS_TOP_SYMBOL_SHARE:
        reasons.append("OOS_TOP_SYMBOL_CONCENTRATION_ABOVE_GATE")
    return reasons


def _split_windows(matched: Sequence[BybitDirectionalSample], window_count: int = MIN_HOLDOUT_WINDOW_COUNT) -> List[List[BybitDirectionalSample]]:
    ordered = sorted(matched, key=lambda s: (s.open_time_ms, s.symbol, s.direction))
    windows: List[List[BybitDirectionalSample]] = [[] for _ in range(window_count)]
    for idx, sample in enumerate(ordered):
        w = min(window_count - 1, int(idx * window_count / max(1, len(ordered))))
        windows[w].append(sample)
    return windows


def _holdout_window_index(sample: BybitDirectionalSample, holdout_sorted: Sequence[BybitDirectionalSample]) -> int:
    if not holdout_sorted:
        return 1
    # Rank lookup by object id; used only for sample-audit rows.
    positions = {id(s): i for i, s in enumerate(holdout_sorted)}
    rank = positions.get(id(sample), 0)
    return min(MIN_HOLDOUT_WINDOW_COUNT, int(rank * MIN_HOLDOUT_WINDOW_COUNT / max(1, len(holdout_sorted))) + 1)


def _window_rejections(summary: Dict[str, Any]) -> List[str]:
    reasons: List[str] = []
    if summary["sample_count"] < max(25, MIN_OOS_CANDIDATE_SAMPLES // (MIN_HOLDOUT_WINDOW_COUNT * 2)):
        reasons.append("WINDOW_SAMPLE_COUNT_LOW")
    if summary["win_rate"] < MIN_OOS_WIN_RATE:
        reasons.append("WINDOW_WIN_RATE_BELOW_GATE")
    if summary["average_net_r"] <= MIN_OOS_AVG_NET_R:
        reasons.append("WINDOW_AVERAGE_NET_R_BELOW_GATE")
    if summary["profit_factor_net"] < 1.0:
        reasons.append("WINDOW_PROFIT_FACTOR_BELOW_1")
    return reasons


def _candidate_rows_by_eligibility(candidate_rows: Sequence[Dict[str, str]]) -> List[Dict[str, str]]:
    eligible = [r for r in candidate_rows if str(r.get("oos_review_eligible", "")).strip().lower() in {"true", "1", "yes"}]
    eligible.sort(key=lambda r: (_safe_float(r, "train_average_net_r"), _safe_float(r, "train_profit_factor_net"), _safe_float(r, "train_win_rate")), reverse=True)
    return eligible[:MAX_CANDIDATES_TO_VALIDATE]


def _rule_lookup(rulebook: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    lookup: Dict[str, Dict[str, Any]] = {}
    for rule in rulebook.get("candidate_rules", []):
        lookup[str(rule.get("candidate_name", ""))] = rule
    return lookup


def validate_source_contract(
    r55_2_report: Dict[str, Any],
    r55_3_report: Dict[str, Any],
    samples: Sequence[BybitDirectionalSample],
    candidate_rows: Sequence[Dict[str, str]],
    rulebook: Dict[str, Any],
) -> Tuple[bool, List[str], List[str]]:
    blockers: List[str] = []
    warnings: List[str] = []
    if not bool(r55_2_report.get("bybit_derivative_attribution_contract_passed", False)):
        blockers.append("SOURCE_R55_2_ATTRIBUTION_CONTRACT_NOT_PASSED")
    if not bool(r55_3_report.get("candidate_construction_contract_passed", False)):
        blockers.append("SOURCE_R55_3_CANDIDATE_CONSTRUCTION_CONTRACT_NOT_PASSED")
    if len(samples) < MIN_SOURCE_DIRECTIONAL_SAMPLES:
        blockers.append("SOURCE_DIRECTIONAL_SAMPLE_COUNT_BELOW_MINIMUM")
    holdout_count = sum(1 for s in samples if s.split == "HOLDOUT")
    if holdout_count < MIN_RESERVED_HOLDOUT_SAMPLES:
        blockers.append("RESERVED_HOLDOUT_SAMPLE_COUNT_BELOW_MINIMUM")
    eligible = _candidate_rows_by_eligibility(candidate_rows)
    if len(eligible) < MIN_ELIGIBLE_TRAIN_CANDIDATES:
        blockers.append("NO_R55_3_ELIGIBLE_TRAIN_CANDIDATES_TO_VALIDATE")
    if not rulebook.get("candidate_rules"):
        blockers.append("R55_3_RULEBOOK_EMPTY")
    if bool(rulebook.get("holdout_used_for_candidate_selection", False)):
        blockers.append("SOURCE_R55_3_RULEBOOK_USED_HOLDOUT_FOR_SELECTION")
    if any(s.interval not in ("1h", "") for s in samples):
        blockers.append("SOURCE_INTERVAL_NOT_1H")
    if any(s.split not in {"TRAIN", "HOLDOUT"} for s in samples):
        warnings.append("UNEXPECTED_SPLIT_VALUES_PRESENT")
    if any(not s.bybit_all_derivatives_available for s in samples[:100]):
        warnings.append("EARLY_SAMPLE_DERIVATIVE_COVERAGE_FALSE")
    return not blockers, blockers, warnings


def evaluate_oos_candidates(
    samples: Sequence[BybitDirectionalSample],
    candidate_rows: Sequence[Dict[str, str]],
    rulebook: Dict[str, Any],
) -> Tuple[List[OOSBybitCandidateMetric], List[OOSBybitWindowMetric], List[OOSBybitCandidateSampleRow]]:
    holdout_samples = [s for s in samples if s.split == "HOLDOUT" and s.bybit_all_derivatives_available]
    holdout_sorted = sorted(holdout_samples, key=lambda s: (s.open_time_ms, s.symbol, s.direction))
    eligible_candidates = _candidate_rows_by_eligibility(candidate_rows)
    rules_by_name = _rule_lookup(rulebook)
    metrics: List[OOSBybitCandidateMetric] = []
    window_rows: List[OOSBybitWindowMetric] = []
    sample_rows: List[OOSBybitCandidateSampleRow] = []

    for row in eligible_candidates:
        candidate_id = str(row.get("candidate_id", ""))
        candidate_name = str(row.get("candidate_name", ""))
        rule = rules_by_name.get(candidate_name)
        if not rule:
            metrics.append(OOSBybitCandidateMetric(
                candidate_id=candidate_id,
                candidate_name=candidate_name,
                candidate_type=str(row.get("candidate_type", "")),
                rule_source=str(row.get("rule_source", "")),
                rule_description=str(row.get("rule_description", "")),
                train_win_rate_reference=_round(_safe_float(row, "train_win_rate"), 8),
                train_average_net_r_reference=_round(_safe_float(row, "train_average_net_r"), 8),
                train_profit_factor_net_reference=_round(_safe_float(row, "train_profit_factor_net"), 8),
                oos_sample_count=0,
                oos_positive_count=0,
                oos_negative_count=0,
                oos_neutral_count=0,
                oos_win_rate=0.0,
                oos_average_gross_r=0.0,
                oos_average_net_r=0.0,
                oos_median_net_r=0.0,
                oos_profit_factor_net=0.0,
                oos_average_cost_r=0.0,
                oos_symbol_count=0,
                oos_top_symbol="",
                oos_top_symbol_share=0.0,
                holdout_window_count=0,
                holdout_windows_passed=0,
                holdout_window_pass_rate=0.0,
                oos_validation_passed=False,
                rejection_reasons="R55_3_RULE_NOT_FOUND_FOR_CANDIDATE",
            ))
            continue
        matched = [s for s in holdout_samples if _rule_matches(rule, s)]
        summary = _summarize_samples(matched)
        windows = _split_windows(matched, MIN_HOLDOUT_WINDOW_COUNT)
        passed_windows = 0
        for w_idx, w_samples in enumerate(windows, start=1):
            w_summary = _summarize_samples(w_samples)
            reasons = _window_rejections(w_summary)
            passed = not reasons
            if passed:
                passed_windows += 1
            window_rows.append(OOSBybitWindowMetric(
                candidate_id=candidate_id,
                window_index=w_idx,
                window_start_ms=min((s.open_time_ms for s in w_samples), default=0),
                window_end_ms=max((s.open_time_ms for s in w_samples), default=0),
                sample_count=int(w_summary["sample_count"]),
                win_rate=float(w_summary["win_rate"]),
                average_net_r=float(w_summary["average_net_r"]),
                profit_factor_net=float(w_summary["profit_factor_net"]),
                symbol_count=int(w_summary["symbol_count"]),
                top_symbol_share=float(w_summary["top_symbol_share"]),
                window_passed=bool(passed),
                rejection_reasons="|".join(reasons),
            ))
        reasons = _metric_rejection_reasons(summary)
        if len(windows) < MIN_HOLDOUT_WINDOW_COUNT:
            reasons.append("HOLDOUT_WINDOW_COUNT_BELOW_GATE")
        if passed_windows < MIN_HOLDOUT_WINDOWS_PASSED:
            reasons.append("HOLDOUT_WINDOWS_PASSED_BELOW_GATE")
        passed = not reasons
        metrics.append(OOSBybitCandidateMetric(
            candidate_id=candidate_id,
            candidate_name=candidate_name,
            candidate_type=str(row.get("candidate_type", "")),
            rule_source=str(row.get("rule_source", "")),
            rule_description=str(row.get("rule_description", "")),
            train_win_rate_reference=_round(_safe_float(row, "train_win_rate"), 8),
            train_average_net_r_reference=_round(_safe_float(row, "train_average_net_r"), 8),
            train_profit_factor_net_reference=_round(_safe_float(row, "train_profit_factor_net"), 8),
            oos_sample_count=int(summary["sample_count"]),
            oos_positive_count=int(summary["positive_count"]),
            oos_negative_count=int(summary["negative_count"]),
            oos_neutral_count=int(summary["neutral_count"]),
            oos_win_rate=float(summary["win_rate"]),
            oos_average_gross_r=float(summary["average_gross_r"]),
            oos_average_net_r=float(summary["average_net_r"]),
            oos_median_net_r=float(summary["median_net_r"]),
            oos_profit_factor_net=float(summary["profit_factor_net"]),
            oos_average_cost_r=float(summary["average_cost_r"]),
            oos_symbol_count=int(summary["symbol_count"]),
            oos_top_symbol=str(summary["top_symbol"]),
            oos_top_symbol_share=float(summary["top_symbol_share"]),
            holdout_window_count=MIN_HOLDOUT_WINDOW_COUNT,
            holdout_windows_passed=passed_windows,
            holdout_window_pass_rate=_round(_safe_div(passed_windows, MIN_HOLDOUT_WINDOW_COUNT), 8),
            oos_validation_passed=bool(passed),
            rejection_reasons="|".join(reasons),
        ))
        for sample in matched[:3000]:
            sample_rows.append(OOSBybitCandidateSampleRow(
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
                holdout_window_index=_holdout_window_index(sample, holdout_sorted),
            ))
    metrics.sort(key=lambda m: (m.oos_validation_passed, m.oos_average_net_r, m.oos_profit_factor_net, m.oos_win_rate, m.oos_sample_count), reverse=True)
    return metrics, window_rows, sample_rows


def run_bybit_derivatives_walk_forward_oos_validation(
    r55_2_source_dir: str | Path = SOURCE_R55_2_DIR,
    r55_3_source_dir: str | Path = SOURCE_R55_3_DIR,
    output_dir: str | Path = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
) -> R55_4_Report:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    report_path = out / "r55_4_bybit_derivatives_walk_forward_oos_validation_report.json"
    if report_path.exists() and not overwrite_output:
        existing = _read_json(report_path)
        return R55_4_Report(**existing)

    warnings: List[str] = []
    blockers: List[str] = []
    r55_2_report = load_source_r55_2_report(r55_2_source_dir)
    r55_3_report = load_source_r55_3_report(r55_3_source_dir)
    sample_rows = load_directional_sample_rows(r55_2_source_dir)
    candidate_rows = load_candidate_rows(r55_3_source_dir)
    rulebook = load_rulebook(r55_3_source_dir)
    samples = parse_samples(sample_rows)

    r55_2_loaded = bool(r55_2_report)
    r55_3_loaded = bool(r55_3_report)
    samples_loaded = bool(samples)
    if not r55_2_loaded:
        blockers.append("SOURCE_R55_2_REPORT_NOT_LOADED")
    if not r55_3_loaded:
        blockers.append("SOURCE_R55_3_REPORT_NOT_LOADED")
    if not samples_loaded:
        blockers.append("SOURCE_R55_2_DIRECTIONAL_SAMPLES_NOT_LOADED")

    if not blockers:
        ok, source_blockers, source_warnings = validate_source_contract(r55_2_report, r55_3_report, samples, candidate_rows, rulebook)
        blockers.extend(source_blockers)
        warnings.extend(source_warnings)

    train_samples = [s for s in samples if s.split == "TRAIN"]
    holdout_samples = [s for s in samples if s.split == "HOLDOUT"]
    eligible_candidates = _candidate_rows_by_eligibility(candidate_rows)
    if progress:
        print(f"r55_4_progress=source_directional_samples:{len(samples)}")
        print(f"r55_4_progress=train_samples_ignored:{len(train_samples)}")
        print(f"r55_4_progress=holdout_samples_used:{len(holdout_samples)}")
        print(f"r55_4_progress=eligible_candidates_from_r55_3:{len(eligible_candidates)}")

    oos_metrics: List[OOSBybitCandidateMetric] = []
    window_metrics: List[OOSBybitWindowMetric] = []
    oos_sample_rows: List[OOSBybitCandidateSampleRow] = []
    if not blockers:
        oos_metrics, window_metrics, oos_sample_rows = evaluate_oos_candidates(samples, candidate_rows, rulebook)
        if progress:
            print(f"r55_4_progress=validated_candidates:{len(oos_metrics)}")
            print(f"r55_4_progress=oos_validation_passed_candidates:{sum(1 for m in oos_metrics if m.oos_validation_passed)}")

    passed_count = sum(1 for m in oos_metrics if m.oos_validation_passed)
    if not blockers and not oos_metrics:
        blockers.append("NO_OOS_CANDIDATE_METRICS_CREATED")
    if not blockers and passed_count <= 0:
        blockers.append("NO_BYBIT_DERIVATIVES_CANDIDATE_PASSED_OOS_VALIDATION")

    contract_passed = not blockers and passed_count > 0
    if contract_passed:
        decision = "BYBIT_DERIVATIVES_WALK_FORWARD_OOS_VALIDATION_READY_FOR_ACCEPTANCE_GATE_NO_ACTIVATION"
        next_step = "R55_5_BYBIT_DERIVATIVES_ACCEPTANCE_GATE_REVIEW_NO_ACTIVATION"
    elif "NO_BYBIT_DERIVATIVES_CANDIDATE_PASSED_OOS_VALIDATION" in blockers:
        decision = "BYBIT_DERIVATIVES_WALK_FORWARD_OOS_VALIDATION_HELD_CANDIDATE_FAILED_OOS_NO_ACTIVATION"
        next_step = "R55_3A_BYBIT_DERIVATIVES_SIGNAL_FEATURE_REBUILD_TRAIN_ONLY_REPAIR_NO_ACTIVATION"
    else:
        decision = "BYBIT_DERIVATIVES_WALK_FORWARD_OOS_VALIDATION_HELD_SOURCE_OR_CONTRACT_REVIEW_REQUIRED_NO_ACTIVATION"
        next_step = "R55_4_SOURCE_CONTRACT_REVIEW_NO_ACTIVATION"

    metrics_path = out / "r55_4_oos_candidate_metrics.csv"
    windows_path = out / "r55_4_oos_window_metrics.csv"
    samples_path = out / "r55_4_oos_candidate_samples.csv"
    manifest_path = out / "r55_4_validation_manifest.json"

    _write_dataclass_csv(metrics_path, oos_metrics)
    _write_dataclass_csv(windows_path, window_metrics)
    _write_dataclass_csv(samples_path, oos_sample_rows)

    manifest = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "reserved_holdout_only": True,
        "candidate_rules_loaded_from_r55_3": True,
        "candidate_rules_modified": False,
        "candidate_selection_on_oos": False,
        "parameter_tuning_on_oos": False,
        "validated_candidate_ids": [m.candidate_id for m in oos_metrics],
        "oos_gates": {
            "min_oos_candidate_samples": MIN_OOS_CANDIDATE_SAMPLES,
            "min_oos_win_rate": MIN_OOS_WIN_RATE,
            "min_oos_avg_net_r": MIN_OOS_AVG_NET_R,
            "min_oos_profit_factor": MIN_OOS_PROFIT_FACTOR,
            "min_oos_symbol_count": MIN_OOS_SYMBOL_COUNT,
            "max_oos_top_symbol_share": MAX_OOS_TOP_SYMBOL_SHARE,
            "min_holdout_window_count": MIN_HOLDOUT_WINDOW_COUNT,
            "min_holdout_windows_passed": MIN_HOLDOUT_WINDOWS_PASSED,
        },
        "forbidden_boundaries": FORBIDDEN_BOUNDARIES,
    }
    _write_json(manifest_path, manifest)

    best = oos_metrics[0] if oos_metrics else None
    report = R55_4_Report(
        r55_4_status="BYBIT_DERIVATIVES_WALK_FORWARD_OOS_VALIDATION_COMPLETED",
        r55_4_decision=decision,
        version=VERSION,
        step_name=STEP_NAME,
        source_r55_2_report_loaded=r55_2_loaded,
        source_r55_2_bybit_derivative_attribution_contract_passed=bool(r55_2_report.get("bybit_derivative_attribution_contract_passed", False)),
        source_r55_3_report_loaded=r55_3_loaded,
        source_r55_3_candidate_construction_contract_passed=bool(r55_3_report.get("candidate_construction_contract_passed", False)),
        source_directional_samples_loaded=samples_loaded,
        source_directional_sample_count=len(samples),
        train_sample_count_ignored=len(train_samples),
        holdout_sample_count_used=len(holdout_samples),
        source_candidate_count=len(candidate_rows),
        eligible_candidate_count_from_r55_3=len(eligible_candidates),
        validated_candidate_count=len(oos_metrics),
        oos_validation_passed_candidate_count=passed_count,
        best_oos_candidate_id=best.candidate_id if best else "",
        best_oos_candidate_win_rate=best.oos_win_rate if best else 0.0,
        best_oos_candidate_average_net_r=best.oos_average_net_r if best else 0.0,
        best_oos_candidate_profit_factor_net=best.oos_profit_factor_net if best else 0.0,
        best_oos_candidate_sample_count=best.oos_sample_count if best else 0,
        holdout_window_count=MIN_HOLDOUT_WINDOW_COUNT,
        minimum_oos_candidate_samples=MIN_OOS_CANDIDATE_SAMPLES,
        minimum_oos_win_rate=MIN_OOS_WIN_RATE,
        minimum_oos_average_net_r=MIN_OOS_AVG_NET_R,
        minimum_oos_profit_factor=MIN_OOS_PROFIT_FACTOR,
        minimum_oos_symbol_count=MIN_OOS_SYMBOL_COUNT,
        maximum_oos_top_symbol_share=MAX_OOS_TOP_SYMBOL_SHARE,
        minimum_holdout_windows_passed=MIN_HOLDOUT_WINDOWS_PASSED,
        oos_validation_contract_passed=contract_passed,
        reserved_holdout_only=True,
        candidate_rules_loaded_from_r55_3=True,
        candidate_rules_modified=False,
        candidate_selection_on_oos=False,
        parameter_tuning_on_oos=False,
        train_rows_used_for_oos_metrics=False,
        bybit_free_public_derivatives_source=True,
        public_network_requests_executed=False,
        network_used=False,
        coin_glass_used=False,
        information_bars_used=False,
        price_extension_signal_used=False,
        r50_r51_signal_used=False,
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
        output_dir=str(out),
        report_path=str(report_path),
        oos_candidate_metrics_path=str(metrics_path),
        oos_window_metrics_path=str(windows_path),
        oos_candidate_samples_path=str(samples_path),
        validation_manifest_path=str(manifest_path),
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
    _write_json(report_path, asdict(report))

    if progress:
        print(f"r55_4_status={report.r55_4_status}")
        print(f"r55_4_decision={report.r55_4_decision}")
        print(f"version={report.version}")
        print(f"source_r55_2_report_loaded={report.source_r55_2_report_loaded}")
        print(f"source_r55_2_bybit_derivative_attribution_contract_passed={report.source_r55_2_bybit_derivative_attribution_contract_passed}")
        print(f"source_r55_3_report_loaded={report.source_r55_3_report_loaded}")
        print(f"source_r55_3_candidate_construction_contract_passed={report.source_r55_3_candidate_construction_contract_passed}")
        print(f"source_directional_sample_count={report.source_directional_sample_count}")
        print(f"train_sample_count_ignored={report.train_sample_count_ignored}")
        print(f"holdout_sample_count_used={report.holdout_sample_count_used}")
        print(f"eligible_candidate_count_from_r55_3={report.eligible_candidate_count_from_r55_3}")
        print(f"validated_candidate_count={report.validated_candidate_count}")
        print(f"oos_validation_passed_candidate_count={report.oos_validation_passed_candidate_count}")
        print(f"best_oos_candidate_id={report.best_oos_candidate_id}")
        print(f"best_oos_candidate_sample_count={report.best_oos_candidate_sample_count}")
        print(f"best_oos_candidate_win_rate={report.best_oos_candidate_win_rate}")
        print(f"best_oos_candidate_average_net_r={report.best_oos_candidate_average_net_r}")
        print(f"best_oos_candidate_profit_factor_net={report.best_oos_candidate_profit_factor_net}")
        print(f"oos_validation_contract_passed={report.oos_validation_contract_passed}")
        print(f"next_step_allowed={report.next_step_allowed}")
        print(f"paper_start_allowed={report.paper_start_allowed}")
        print(f"real_order_created={report.real_order_created}")
        print(f"runtime_parameters_published={report.runtime_parameters_published}")
        print(f"blocker_summary={report.blocker_summary}")
        if oos_metrics:
            print("--- BYBIT OOS CANDIDATE VALIDATION ---")
            for m in oos_metrics:
                print(f"{m.candidate_id}: samples={m.oos_sample_count} win_rate={m.oos_win_rate} avg_net={m.oos_average_net_r} pf={m.oos_profit_factor_net} windows={m.holdout_windows_passed}/{m.holdout_window_count} passed={m.oos_validation_passed} blockers={m.rejection_reasons}")
    return report


def run_default_bybit_derivatives_walk_forward_oos_validation(**kwargs: Any) -> R55_4_Report:
    return run_bybit_derivatives_walk_forward_oos_validation(**kwargs)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--r55-2-source-dir", default=str(SOURCE_R55_2_DIR))
    parser.add_argument("--r55-3-source-dir", default=str(SOURCE_R55_3_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    run_bybit_derivatives_walk_forward_oos_validation(
        r55_2_source_dir=args.r55_2_source_dir,
        r55_3_source_dir=args.r55_3_source_dir,
        output_dir=args.output_dir,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
