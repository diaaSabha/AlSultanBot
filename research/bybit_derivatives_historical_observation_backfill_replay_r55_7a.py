
"""
AlSultanBot r55.7A-r1 - r55.4 Rare Edge Historical Observation Backfill Replay Rule Resolver Hotfix / No Real Orders.

Purpose:
    Avoid waiting months for a rare live-only signal by replaying the already approved
    r55.4 rare-edge rule over the existing 720-day Bybit derivatives directional dataset.

    This step does NOT create a new signal, does NOT modify r55.4/r55.3 rules, does NOT
    tune on HOLDOUT, and does NOT submit any paper/real orders. It creates a separate
    historical backfill observation ledger so historical evidence and live observations
    remain clearly separated.

Inputs:
    - memory/bybit_derivatives_feature_attribution_r55_2/r55_2_bybit_derivatives_directional_samples.csv
    - memory/bybit_derivatives_fixed_signal_construction_r55_3/r55_3_candidate_rulebook.json
    - memory/bybit_derivatives_fixed_signal_construction_r55_3/r55_3_bybit_derivatives_fixed_signal_candidates.csv
    - memory/bybit_derivatives_operator_signoff_controlled_paper_observation_r55_6/r55_6_bybit_derivatives_operator_signoff_controlled_paper_observation_report.json

Boundaries:
    - Local historical replay only; no network requests.
    - Uses r55.4 approved source signal only.
    - No rule modification, no candidate search, no parameter tuning, no paper broker,
      no private endpoints, no orders, and no live trading.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple
import argparse
import csv
import json
import math

VERSION = "0.45.7.55-r55.7A-r1"
STEP_NAME = "r55.4 Rare Edge Historical Observation Backfill Replay / No Real Orders"

SOURCE_R55_2_DIR = Path("memory/bybit_derivatives_feature_attribution_r55_2")
SOURCE_R55_3_DIR = Path("memory/bybit_derivatives_fixed_signal_construction_r55_3")
SOURCE_R55_4_DIR = Path("memory/bybit_derivatives_walk_forward_oos_validation_r55_4")
SOURCE_R55_6_DIR = Path("memory/bybit_derivatives_operator_signoff_controlled_paper_observation_r55_6")
DEFAULT_OUTPUT_DIR = Path("memory/bybit_derivatives_historical_observation_backfill_replay_r55_7a")

SOURCE_R55_2_SAMPLES = "r55_2_bybit_derivatives_directional_samples.csv"
SOURCE_R55_3_RULEBOOK = "r55_3_candidate_rulebook.json"
SOURCE_R55_3_CANDIDATES = "r55_3_bybit_derivatives_fixed_signal_candidates.csv"
SOURCE_R55_4_REPORT = "r55_4_bybit_derivatives_walk_forward_oos_validation_report.json"
SOURCE_R55_6_REPORT = "r55_6_bybit_derivatives_operator_signoff_controlled_paper_observation_report.json"

MIN_SOURCE_DIRECTIONAL_SAMPLES = 100_000
MIN_BACKFILL_OBSERVATIONS_FOR_FIRST_REVIEW = 500
MIN_BACKFILL_SYMBOL_COUNT = 5
MAX_BACKFILL_TOP_SYMBOL_SHARE = 0.60
MIN_TOTAL_AVG_NET_R = 0.0
MIN_TOTAL_PROFIT_FACTOR = 1.0
MIN_HOLDOUT_AVG_NET_R = 0.0
MIN_HOLDOUT_PROFIT_FACTOR = 1.0
DEFAULT_WINDOW_COUNT = 12

FORBIDDEN_BOUNDARIES: Dict[str, Any] = {
    "historical_backfill_replay_used": True,
    "live_observation_replaced": False,
    "live_ledger_modified": False,
    "r55_4_signal_only": True,
    "candidate_rules_loaded_from_r55_3": True,
    "candidate_rule_resolver_r1_used": True,
    "approved_signal_fallback_used": False,
    "candidate_rules_modified": False,
    "new_signal_search_started": False,
    "fixed_rule_broadening_started": False,
    "candidate_selection_on_oos": False,
    "parameter_tuning_on_oos": False,
    "historical_replay_approved_for_activation": False,
    "public_network_requests_executed": False,
    "network_used": False,
    "api_key_required": False,
    "api_key_used": False,
    "api_key_loaded": False,
    "api_key_persisted": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "account_endpoint_used": False,
    "order_endpoint_used": False,
    "withdrawal_endpoint_used": False,
    "paper_broker_endpoint_used": False,
    "paper_order_created": False,
    "paper_order_submitted": False,
    "real_order_created": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading": False,
    "runtime_parameters_published": False,
    "sizing_modified": False,
    "xgb_retrained": False,
}


@dataclass(frozen=True)
class DirectionalSample:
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
class HistoricalBackfillObservation:
    observation_id: str
    observation_source: str
    signal_id: str
    signal_family: str
    symbol: str
    interval: str
    sample_time: str
    open_time_ms: int
    split: str
    direction: str
    label: int
    gross_r: float
    net_r: float
    exit_reason: str
    regime_label: str
    bybit_funding_zscore_30: float
    bybit_funding_rate_8h: float
    bybit_long_short_account_ratio: float
    bybit_account_ratio_zscore_30: float
    bybit_oi_change_pct_1h: float
    bybit_oi_change_zscore_30: float
    bybit_oi_price_divergence: str
    cost_r_estimate: float


@dataclass(frozen=True)
class HistoricalBackfillWindowMetric:
    window_index: int
    window_start_ms: int
    window_end_ms: int
    observation_count: int
    train_observation_count: int
    holdout_observation_count: int
    win_rate: float
    average_net_r: float
    profit_factor_net: float
    symbol_count: int
    top_symbol_share: float
    window_positive: bool


@dataclass(frozen=True)
class R55_7A_Report:
    r55_7a_status: str
    r55_7a_decision: str
    version: str
    step_name: str
    source_r55_2_samples_loaded: bool
    source_r55_3_rulebook_loaded: bool
    source_r55_3_candidates_loaded: bool
    source_r55_4_report_loaded: bool
    source_r55_6_report_loaded: bool
    source_r55_6_operator_signed_off: bool
    source_r55_6_controlled_paper_observation_allowed: bool
    approved_source_signal_id: str
    approved_source_signal_family: str
    approved_source_signal_direction: str
    resolved_rule_source: str
    resolved_rule_candidate_name: str
    candidate_rule_resolver_r1_used: bool
    approved_signal_fallback_used: bool
    source_directional_sample_count: int
    historical_backfill_observation_count: int
    train_backfill_observation_count: int
    holdout_backfill_observation_count: int
    target_backfill_observation_count: int
    backfill_target_reached: bool
    backfill_symbol_count: int
    backfill_top_symbol: str
    backfill_top_symbol_share: float
    backfill_win_rate: float
    backfill_average_gross_r: float
    backfill_average_net_r: float
    backfill_profit_factor_net: float
    train_win_rate: float
    train_average_net_r: float
    train_profit_factor_net: float
    holdout_win_rate: float
    holdout_average_net_r: float
    holdout_profit_factor_net: float
    replay_window_count: int
    positive_replay_window_count: int
    historical_backfill_contract_passed: bool
    historical_backfill_replay_used: bool
    live_observation_replaced: bool
    live_ledger_modified: bool
    r55_4_signal_only: bool
    candidate_rules_loaded_from_r55_3: bool
    candidate_rules_modified: bool
    new_signal_search_started: bool
    fixed_rule_broadening_started: bool
    candidate_selection_on_oos: bool
    parameter_tuning_on_oos: bool
    public_network_requests_executed: bool
    network_used: bool
    next_step_allowed: str
    secondary_next_step_allowed: str
    paper_start_allowed: bool
    historical_replay_approved_for_activation: bool
    runtime_parameters_published: bool
    paper_order_created: bool
    real_order_created: bool
    live_trading: bool
    blocker_summary: List[str]
    warning_summary: List[str]
    output_dir: str
    report_path: str
    historical_backfill_ledger_path: str
    window_metrics_path: str
    backfill_manifest_path: str
    api_key_required: bool
    api_key_used: bool
    api_key_loaded: bool
    api_key_persisted: bool
    private_endpoint_used: bool
    signed_request_used: bool
    account_endpoint_used: bool
    order_endpoint_used: bool
    withdrawal_endpoint_used: bool
    paper_broker_endpoint_used: bool
    paper_order_submitted: bool
    real_order_request_created: bool
    real_order_submitted: bool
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
        return f if not math.isnan(f) and not math.isinf(f) else default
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


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _write_json(path: Path, obj: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True), encoding="utf-8")


def _read_csv_dicts(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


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


def parse_samples(rows: Sequence[Dict[str, str]]) -> List[DirectionalSample]:
    samples: List[DirectionalSample] = []
    for idx, row in enumerate(rows):
        samples.append(DirectionalSample(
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


def _account_state(sample: DirectionalSample) -> str:
    if sample.bybit_crowded_long_flag:
        return "CROWDED_LONG"
    if sample.bybit_crowded_short_flag:
        return "CROWDED_SHORT"
    if sample.bybit_long_short_account_ratio > 1.15:
        return "LONG_LEAN"
    if 0 < sample.bybit_long_short_account_ratio < 0.85:
        return "SHORT_LEAN"
    return "BALANCED"


def _funding_extreme_state(sample: DirectionalSample) -> str:
    if sample.bybit_funding_extreme_positive_flag or sample.bybit_funding_zscore_30 >= 1.0:
        return "FUNDING_POSITIVE_EXTREME"
    if sample.bybit_funding_extreme_negative_flag or sample.bybit_funding_zscore_30 <= -1.0:
        return "FUNDING_NEGATIVE_EXTREME"
    return "FUNDING_NEUTRAL"


def _derivative_contrarian_setup(sample: DirectionalSample) -> str:
    account = _account_state(sample)
    funding = _funding_extreme_state(sample)
    if sample.direction == "SHORT" and (account in {"CROWDED_LONG", "LONG_LEAN"} or funding == "FUNDING_POSITIVE_EXTREME"):
        return "SHORT_AGAINST_LONG_CROWDING"
    if sample.direction == "LONG" and (account in {"CROWDED_SHORT", "SHORT_LEAN"} or funding == "FUNDING_NEGATIVE_EXTREME"):
        return "LONG_AGAINST_SHORT_CROWDING"
    return "NO_BYBIT_DERIVATIVE_CROWDING_REVERSAL"


def _directional_mtf_match(sample: DirectionalSample) -> str:
    align = str(sample.four_hour_alignment).upper()
    if sample.direction == "LONG" and ("BULL" in align or "UP" in align or "WITH" in align):
        return "MATCH_OR_SUPPORTIVE"
    if sample.direction == "SHORT" and ("BEAR" in align or "DOWN" in align or "WITH" in align):
        return "MATCH_OR_SUPPORTIVE"
    if "UNKNOWN" in align:
        return "UNKNOWN"
    return "NO_MATCH"


def condition_values(sample: DirectionalSample) -> List[Tuple[str, str]]:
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


def _matches_condition(sample: DirectionalSample, family: str, value: str, direction: str) -> bool:
    if sample.direction != direction:
        return False
    return any(f == family and v == value for f, v in condition_values(sample))


def _rule_matches(rule: Dict[str, Any], sample: DirectionalSample) -> bool:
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


def _derived_r55_3_candidate_id(index: int, rule: Dict[str, Any]) -> str:
    """Replicate r55.3 candidate_id construction without modifying any rule.

    r55.3 stores rulebook entries by candidate_name, while reports/signoff store
    candidate_id. r55.7A originally looked up the signoff ID as a candidate_name,
    which makes historical replay impossible even when the approved rule exists.
    """
    return f"R55_3_CANDIDATE_{index:02d}_{str(rule.get('candidate_name', '')).upper()}"[:128]


def _candidate_rows_lookup(rows: Sequence[Dict[str, str]]) -> Dict[str, Dict[str, str]]:
    lookup: Dict[str, Dict[str, str]] = {}
    for row in rows:
        cid = str(row.get("candidate_id", ""))
        cname = str(row.get("candidate_name", ""))
        if cid:
            lookup[cid] = row
            lookup[cid.upper()] = row
        if cname:
            lookup[cname] = row
            lookup[cname.upper()] = row
    return lookup


def _rule_lookup(rulebook: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    lookup: Dict[str, Dict[str, Any]] = {}
    for idx, rule in enumerate(rulebook.get("candidate_rules", []), start=1):
        candidate_name = str(rule.get("candidate_name", ""))
        derived_id = _derived_r55_3_candidate_id(idx, rule)
        for key in {candidate_name, candidate_name.upper(), derived_id, derived_id.upper()}:
            if key:
                lookup[key] = dict(rule, _resolved_candidate_id=derived_id)
    return lookup


def _resolve_approved_rule(
    signal_id: str,
    signal_family: str,
    signal_direction: str,
    rulebook: Dict[str, Any],
    candidate_rows: Sequence[Dict[str, str]],
) -> Tuple[Dict[str, Any], str, str, bool]:
    """Resolve the approved r55.4 signal rule safely.

    Resolution order:
    1. Exact r55.3 derived candidate_id / candidate_name lookup.
    2. Candidate CSV candidate_id -> candidate_name -> rulebook lookup.
    3. Strict approved-family fallback for r55.4 only:
       VOLATILE_TRANSITION + FUNDING_POSITIVE_EXTREME -> SHORT.

    The fallback is not a new signal and does not change the rule; it reconstructs
    the signed-off family from r55.6 when r55.3's rulebook omitted candidate_id.
    """
    lookup = _rule_lookup(rulebook)
    for key in (signal_id, signal_id.upper()):
        if key in lookup:
            rule = lookup[key]
            return rule, str(rule.get("_resolved_candidate_id", signal_id)), str(rule.get("candidate_name", "")), False

    candidate_lookup = _candidate_rows_lookup(candidate_rows)
    candidate_row = candidate_lookup.get(signal_id) or candidate_lookup.get(signal_id.upper())
    if candidate_row:
        candidate_name = str(candidate_row.get("candidate_name", ""))
        for key in (candidate_name, candidate_name.upper()):
            if key in lookup:
                rule = lookup[key]
                return rule, str(rule.get("_resolved_candidate_id", signal_id)), candidate_name, False

    if signal_family == "VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT" and signal_direction == "SHORT":
        return {
            "candidate_name": "R55_4_APPROVED_FAMILY_FALLBACK_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT",
            "candidate_type": "APPROVED_R55_4_SIGNAL_FAMILY_FALLBACK_R1",
            "rule_source": "R55_6_APPROVED_SOURCE_SIGNAL_FAMILY",
            "rule_description": "Strict reconstruction of signed-off r55.4 rare edge: SHORT when regime is VOLATILE_TRANSITION and funding is positive extreme.",
            "condition_family": "bybit_regime_x_funding",
            "condition_value": "VOLATILE_TRANSITION|FUNDING_POSITIVE_EXTREME",
            "direction": "SHORT",
            "composite": "single_seed",
            "_resolved_candidate_id": signal_id,
        }, signal_id, "R55_4_APPROVED_FAMILY_FALLBACK_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT", True

    return {}, "", "", False


def _summarize(samples: Sequence[DirectionalSample]) -> Dict[str, Any]:
    count = len(samples)
    positives = sum(1 for s in samples if s.label > 0)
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
        "count": count,
        "win_rate": _round(_safe_div(positives, count), 8),
        "average_gross_r": _round(_safe_div(sum(gross_vals), count), 8),
        "average_net_r": _round(_safe_div(sum(net_vals), count), 8),
        "profit_factor_net": _round(pf, 8),
        "symbol_count": len(symbols),
        "top_symbol": top_symbol,
        "top_symbol_share": _round(_safe_div(max(symbols.values()) if symbols else 0, count), 8),
    }


def _split_windows(samples: Sequence[DirectionalSample], window_count: int) -> List[List[DirectionalSample]]:
    ordered = sorted(samples, key=lambda s: (s.open_time_ms, s.symbol, s.direction))
    windows: List[List[DirectionalSample]] = [[] for _ in range(window_count)]
    for idx, sample in enumerate(ordered):
        w = min(window_count - 1, int(idx * window_count / max(1, len(ordered))))
        windows[w].append(sample)
    return windows


def _approved_signal_id(r55_6_report: Dict[str, Any], r55_4_report: Dict[str, Any]) -> str:
    return str(r55_6_report.get("approved_source_signal_id") or r55_4_report.get("best_oos_candidate_id") or "")


def _build_observation_rows(samples: Sequence[DirectionalSample], signal_id: str, signal_family: str) -> List[HistoricalBackfillObservation]:
    rows: List[HistoricalBackfillObservation] = []
    for idx, sample in enumerate(sorted(samples, key=lambda s: (s.open_time_ms, s.symbol, s.direction)), 1):
        rows.append(HistoricalBackfillObservation(
            observation_id=f"R55_7A_HIST_BACKFILL_{idx:06d}",
            observation_source="HISTORICAL_BACKFILL_REPLAY_R55_7A_NOT_LIVE",
            signal_id=signal_id,
            signal_family=signal_family,
            symbol=sample.symbol,
            interval=sample.interval,
            sample_time=sample.sample_time,
            open_time_ms=sample.open_time_ms,
            split=sample.split,
            direction=sample.direction,
            label=sample.label,
            gross_r=sample.gross_r,
            net_r=sample.net_r,
            exit_reason=sample.exit_reason,
            regime_label=sample.regime_label,
            bybit_funding_zscore_30=sample.bybit_funding_zscore_30,
            bybit_funding_rate_8h=sample.bybit_funding_rate_8h,
            bybit_long_short_account_ratio=sample.bybit_long_short_account_ratio,
            bybit_account_ratio_zscore_30=sample.bybit_account_ratio_zscore_30,
            bybit_oi_change_pct_1h=sample.bybit_oi_change_pct_1h,
            bybit_oi_change_zscore_30=sample.bybit_oi_change_zscore_30,
            bybit_oi_price_divergence=sample.bybit_oi_price_divergence,
            cost_r_estimate=sample.cost_r_estimate,
        ))
    return rows


def _build_window_metrics(samples: Sequence[DirectionalSample], window_count: int) -> List[HistoricalBackfillWindowMetric]:
    metrics: List[HistoricalBackfillWindowMetric] = []
    for idx, window_samples in enumerate(_split_windows(samples, window_count), 1):
        summary = _summarize(window_samples)
        metrics.append(HistoricalBackfillWindowMetric(
            window_index=idx,
            window_start_ms=min((s.open_time_ms for s in window_samples), default=0),
            window_end_ms=max((s.open_time_ms for s in window_samples), default=0),
            observation_count=summary["count"],
            train_observation_count=sum(1 for s in window_samples if s.split == "TRAIN"),
            holdout_observation_count=sum(1 for s in window_samples if s.split == "HOLDOUT"),
            win_rate=summary["win_rate"],
            average_net_r=summary["average_net_r"],
            profit_factor_net=summary["profit_factor_net"],
            symbol_count=summary["symbol_count"],
            top_symbol_share=summary["top_symbol_share"],
            window_positive=bool(summary["average_net_r"] > 0 and summary["profit_factor_net"] >= 1.0),
        ))
    return metrics


def run_bybit_derivatives_historical_observation_backfill_replay(
    r55_2_source_dir: str | Path = SOURCE_R55_2_DIR,
    r55_3_source_dir: str | Path = SOURCE_R55_3_DIR,
    r55_4_source_dir: str | Path = SOURCE_R55_4_DIR,
    r55_6_source_dir: str | Path = SOURCE_R55_6_DIR,
    output_dir: str | Path = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
    target_observations: int = MIN_BACKFILL_OBSERVATIONS_FOR_FIRST_REVIEW,
    window_count: int = DEFAULT_WINDOW_COUNT,
) -> R55_7A_Report:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    report_path = out / "r55_7a_bybit_derivatives_historical_observation_backfill_replay_report.json"
    if report_path.exists() and not overwrite_output:
        return R55_7A_Report(**_read_json(report_path))

    blockers: List[str] = []
    warnings: List[str] = []
    r55_6_report = _read_json(Path(r55_6_source_dir) / SOURCE_R55_6_REPORT)
    r55_4_report = _read_json(Path(r55_4_source_dir) / SOURCE_R55_4_REPORT)
    rulebook = _read_json(Path(r55_3_source_dir) / SOURCE_R55_3_RULEBOOK)
    candidate_rows = _read_csv_dicts(Path(r55_3_source_dir) / SOURCE_R55_3_CANDIDATES)
    sample_rows = _read_csv_dicts(Path(r55_2_source_dir) / SOURCE_R55_2_SAMPLES)
    samples = parse_samples(sample_rows)

    signal_id = _approved_signal_id(r55_6_report, r55_4_report)
    signal_family = str(r55_6_report.get("approved_source_signal_family") or "VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT")
    signal_direction = str(r55_6_report.get("approved_source_signal_direction") or "SHORT")

    if not samples:
        blockers.append("SOURCE_R55_2_DIRECTIONAL_SAMPLES_NOT_LOADED")
    if len(samples) < MIN_SOURCE_DIRECTIONAL_SAMPLES:
        blockers.append("SOURCE_DIRECTIONAL_SAMPLE_COUNT_BELOW_MINIMUM")
    if not rulebook.get("candidate_rules"):
        blockers.append("SOURCE_R55_3_RULEBOOK_NOT_LOADED")
    if not candidate_rows:
        warnings.append("SOURCE_R55_3_CANDIDATE_ROWS_NOT_LOADED_USING_RULEBOOK_ONLY")
    if not r55_6_report:
        blockers.append("SOURCE_R55_6_OPERATOR_SIGNOFF_REPORT_NOT_LOADED")
    if not bool(r55_6_report.get("operator_signed_off", False)):
        blockers.append("SOURCE_R55_6_OPERATOR_NOT_SIGNED_OFF")
    if not bool(r55_6_report.get("controlled_paper_observation_allowed_now", False)):
        blockers.append("SOURCE_R55_6_CONTROLLED_OBSERVATION_NOT_ALLOWED")
    if not signal_id:
        blockers.append("APPROVED_SIGNAL_ID_NOT_FOUND")

    rule, resolved_rule_id, resolved_rule_name, fallback_used = _resolve_approved_rule(signal_id, signal_family, signal_direction, rulebook, candidate_rows)
    if not rule:
        blockers.append("APPROVED_SIGNAL_RULE_NOT_RESOLVED_BY_R55_7A_R1")

    matched: List[DirectionalSample] = []
    if not blockers:
        matched = [s for s in samples if _rule_matches(rule, s)]

    train_matched = [s for s in matched if s.split == "TRAIN"]
    holdout_matched = [s for s in matched if s.split == "HOLDOUT"]
    total_summary = _summarize(matched)
    train_summary = _summarize(train_matched)
    holdout_summary = _summarize(holdout_matched)
    windows = _build_window_metrics(matched, window_count)
    positive_windows = sum(1 for w in windows if w.window_positive)

    if progress:
        print(f"r55_7a_progress=source_directional_samples:{len(samples)}")
        print(f"r55_7a_progress=approved_signal_id:{signal_id}")
        print(f"r55_7a_progress=resolved_rule_source:{str(rule.get('rule_source', ''))}")
        print(f"r55_7a_progress=resolved_rule_candidate_name:{resolved_rule_name}")
        print(f"r55_7a_progress=approved_signal_fallback_used:{fallback_used}")
        print(f"r55_7a_progress=historical_backfill_matches:{len(matched)}")
        print(f"r55_7a_progress=train_matches:{len(train_matched)}")
        print(f"r55_7a_progress=holdout_matches:{len(holdout_matched)}")

    if not blockers:
        if len(matched) < target_observations:
            blockers.append("HISTORICAL_BACKFILL_OBSERVATION_COUNT_BELOW_TARGET")
        if total_summary["symbol_count"] < MIN_BACKFILL_SYMBOL_COUNT:
            blockers.append("HISTORICAL_BACKFILL_SYMBOL_COUNT_BELOW_GATE")
        if total_summary["top_symbol_share"] > MAX_BACKFILL_TOP_SYMBOL_SHARE:
            blockers.append("HISTORICAL_BACKFILL_TOP_SYMBOL_CONCENTRATION_ABOVE_GATE")
        if total_summary["average_net_r"] <= MIN_TOTAL_AVG_NET_R:
            blockers.append("HISTORICAL_BACKFILL_TOTAL_AVG_NET_R_BELOW_GATE")
        if total_summary["profit_factor_net"] < MIN_TOTAL_PROFIT_FACTOR:
            blockers.append("HISTORICAL_BACKFILL_TOTAL_PROFIT_FACTOR_BELOW_GATE")
        if holdout_summary["count"] > 0 and holdout_summary["average_net_r"] <= MIN_HOLDOUT_AVG_NET_R:
            blockers.append("HISTORICAL_BACKFILL_HOLDOUT_AVG_NET_R_BELOW_GATE")
        if holdout_summary["count"] > 0 and holdout_summary["profit_factor_net"] < MIN_HOLDOUT_PROFIT_FACTOR:
            blockers.append("HISTORICAL_BACKFILL_HOLDOUT_PROFIT_FACTOR_BELOW_GATE")
        if positive_windows < max(1, window_count // 2):
            warnings.append("LESS_THAN_HALF_REPLAY_WINDOWS_POSITIVE")

    contract_passed = not blockers
    target_reached = len(matched) >= target_observations
    if contract_passed:
        decision = "R55_4_RARE_EDGE_HISTORICAL_BACKFILL_REPLAY_READY_FOR_500_OBSERVATION_REVIEW_NO_REAL_ORDERS"
        next_step = "R55_8A_HISTORICAL_BACKFILL_500_OBSERVATION_STATISTICAL_REVIEW_NO_REAL_ORDERS"
    elif "HISTORICAL_BACKFILL_OBSERVATION_COUNT_BELOW_TARGET" in blockers:
        decision = "R55_4_RARE_EDGE_HISTORICAL_BACKFILL_REPLAY_HELD_TARGET_NOT_REACHED_NO_REAL_ORDERS"
        next_step = "R55_7_CONTINUE_LIVE_OBSERVATION_AND_SOURCE_EXTENSION_NO_REAL_ORDERS"
    else:
        decision = "R55_4_RARE_EDGE_HISTORICAL_BACKFILL_REPLAY_HELD_REVIEW_REQUIRED_NO_REAL_ORDERS"
        next_step = "R55_7A_BACKFILL_REPLAY_SOURCE_REVIEW_NO_REAL_ORDERS"

    ledger_rows = _build_observation_rows(matched, signal_id, signal_family)
    ledger_path = out / "r55_7a_historical_observation_backfill_ledger.csv"
    windows_path = out / "r55_7a_historical_observation_window_metrics.csv"
    manifest_path = out / "r55_7a_backfill_manifest.json"

    _write_dataclass_csv(ledger_path, ledger_rows)
    _write_dataclass_csv(windows_path, windows)
    _write_json(manifest_path, {
        "version": VERSION,
        "step_name": STEP_NAME,
        "approved_signal_id": signal_id,
        "approved_signal_family": signal_family,
        "approved_signal_direction": signal_direction,
        "resolved_rule_id": resolved_rule_id,
        "resolved_rule_candidate_name": resolved_rule_name,
        "candidate_rule_resolver_r1_used": True,
        "approved_signal_fallback_used": fallback_used,
        "target_observations": target_observations,
        "historical_backfill_replay_used": True,
        "live_observation_replaced": False,
        "live_ledger_modified": False,
        "r55_4_signal_only": True,
        "candidate_rules_modified": False,
        "forbidden_boundaries": FORBIDDEN_BOUNDARIES,
    })

    report = R55_7A_Report(
        r55_7a_status="R55_4_RARE_EDGE_HISTORICAL_OBSERVATION_BACKFILL_REPLAY_COMPLETED",
        r55_7a_decision=decision,
        version=VERSION,
        step_name=STEP_NAME,
        source_r55_2_samples_loaded=bool(samples),
        source_r55_3_rulebook_loaded=bool(rulebook.get("candidate_rules")),
        source_r55_3_candidates_loaded=bool(candidate_rows),
        source_r55_4_report_loaded=bool(r55_4_report),
        source_r55_6_report_loaded=bool(r55_6_report),
        source_r55_6_operator_signed_off=bool(r55_6_report.get("operator_signed_off", False)),
        source_r55_6_controlled_paper_observation_allowed=bool(r55_6_report.get("controlled_paper_observation_allowed_now", False)),
        approved_source_signal_id=signal_id,
        approved_source_signal_family=signal_family,
        approved_source_signal_direction=signal_direction,
        resolved_rule_source=str(rule.get("rule_source", "")),
        resolved_rule_candidate_name=resolved_rule_name,
        candidate_rule_resolver_r1_used=True,
        approved_signal_fallback_used=fallback_used,
        source_directional_sample_count=len(samples),
        historical_backfill_observation_count=len(matched),
        train_backfill_observation_count=len(train_matched),
        holdout_backfill_observation_count=len(holdout_matched),
        target_backfill_observation_count=target_observations,
        backfill_target_reached=target_reached,
        backfill_symbol_count=total_summary["symbol_count"],
        backfill_top_symbol=total_summary["top_symbol"],
        backfill_top_symbol_share=total_summary["top_symbol_share"],
        backfill_win_rate=total_summary["win_rate"],
        backfill_average_gross_r=total_summary["average_gross_r"],
        backfill_average_net_r=total_summary["average_net_r"],
        backfill_profit_factor_net=total_summary["profit_factor_net"],
        train_win_rate=train_summary["win_rate"],
        train_average_net_r=train_summary["average_net_r"],
        train_profit_factor_net=train_summary["profit_factor_net"],
        holdout_win_rate=holdout_summary["win_rate"],
        holdout_average_net_r=holdout_summary["average_net_r"],
        holdout_profit_factor_net=holdout_summary["profit_factor_net"],
        replay_window_count=window_count,
        positive_replay_window_count=positive_windows,
        historical_backfill_contract_passed=contract_passed,
        historical_backfill_replay_used=True,
        live_observation_replaced=False,
        live_ledger_modified=False,
        r55_4_signal_only=True,
        candidate_rules_loaded_from_r55_3=True,
        candidate_rules_modified=False,
        new_signal_search_started=False,
        fixed_rule_broadening_started=False,
        candidate_selection_on_oos=False,
        parameter_tuning_on_oos=False,
        public_network_requests_executed=False,
        network_used=False,
        next_step_allowed=next_step,
        secondary_next_step_allowed="R55_7_CONTINUE_R55_4_SIGNAL_CONTROLLED_PUBLIC_PAPER_OBSERVATION_NO_REAL_ORDERS",
        paper_start_allowed=False,
        historical_replay_approved_for_activation=False,
        runtime_parameters_published=False,
        paper_order_created=False,
        real_order_created=False,
        live_trading=False,
        blocker_summary=blockers,
        warning_summary=warnings,
        output_dir=str(out),
        report_path=str(report_path),
        historical_backfill_ledger_path=str(ledger_path),
        window_metrics_path=str(windows_path),
        backfill_manifest_path=str(manifest_path),
        api_key_required=False,
        api_key_used=False,
        api_key_loaded=False,
        api_key_persisted=False,
        private_endpoint_used=False,
        signed_request_used=False,
        account_endpoint_used=False,
        order_endpoint_used=False,
        withdrawal_endpoint_used=False,
        paper_broker_endpoint_used=False,
        paper_order_submitted=False,
        real_order_request_created=False,
        real_order_submitted=False,
        sizing_modified=False,
        xgb_retrained=False,
    )
    _write_json(report_path, asdict(report))

    if progress:
        print(f"r55_7a_status={report.r55_7a_status}")
        print(f"r55_7a_decision={report.r55_7a_decision}")
        print(f"version={report.version}")
        print(f"source_r55_6_report_loaded={report.source_r55_6_report_loaded}")
        print(f"source_r55_6_operator_signed_off={report.source_r55_6_operator_signed_off}")
        print(f"approved_source_signal_id={report.approved_source_signal_id}")
        print(f"resolved_rule_source={report.resolved_rule_source}")
        print(f"resolved_rule_candidate_name={report.resolved_rule_candidate_name}")
        print(f"approved_signal_fallback_used={report.approved_signal_fallback_used}")
        print(f"source_directional_sample_count={report.source_directional_sample_count}")
        print(f"historical_backfill_observation_count={report.historical_backfill_observation_count}")
        print(f"train_backfill_observation_count={report.train_backfill_observation_count}")
        print(f"holdout_backfill_observation_count={report.holdout_backfill_observation_count}")
        print(f"backfill_target_reached={report.backfill_target_reached}")
        print(f"backfill_win_rate={report.backfill_win_rate}")
        print(f"backfill_average_net_r={report.backfill_average_net_r}")
        print(f"backfill_profit_factor_net={report.backfill_profit_factor_net}")
        print(f"holdout_win_rate={report.holdout_win_rate}")
        print(f"holdout_average_net_r={report.holdout_average_net_r}")
        print(f"holdout_profit_factor_net={report.holdout_profit_factor_net}")
        print(f"positive_replay_window_count={report.positive_replay_window_count}")
        print(f"replay_window_count={report.replay_window_count}")
        print(f"historical_backfill_contract_passed={report.historical_backfill_contract_passed}")
        print(f"next_step_allowed={report.next_step_allowed}")
        print(f"paper_order_created={report.paper_order_created}")
        print(f"real_order_created={report.real_order_created}")
        print(f"runtime_parameters_published={report.runtime_parameters_published}")
        print(f"blocker_summary={report.blocker_summary}")
    return report


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=STEP_NAME)
    p.add_argument("--r55-2-source-dir", default=str(SOURCE_R55_2_DIR))
    p.add_argument("--r55-3-source-dir", default=str(SOURCE_R55_3_DIR))
    p.add_argument("--r55-4-source-dir", default=str(SOURCE_R55_4_DIR))
    p.add_argument("--r55-6-source-dir", default=str(SOURCE_R55_6_DIR))
    p.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    p.add_argument("--overwrite-output", action="store_true")
    p.add_argument("--progress", action="store_true")
    p.add_argument("--target-observations", type=int, default=MIN_BACKFILL_OBSERVATIONS_FOR_FIRST_REVIEW)
    p.add_argument("--window-count", type=int, default=DEFAULT_WINDOW_COUNT)
    return p


def main(argv: Sequence[str] | None = None) -> R55_7A_Report:
    args = build_arg_parser().parse_args(argv)
    return run_bybit_derivatives_historical_observation_backfill_replay(
        r55_2_source_dir=args.r55_2_source_dir,
        r55_3_source_dir=args.r55_3_source_dir,
        r55_4_source_dir=args.r55_4_source_dir,
        r55_6_source_dir=args.r55_6_source_dir,
        output_dir=args.output_dir,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
        target_observations=args.target_observations,
        window_count=args.window_count,
    )


if __name__ == "__main__":
    main()
