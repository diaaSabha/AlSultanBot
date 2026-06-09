
"""
AlSultanBot r55.3A - Bybit Derivatives Signal Feature Rebuild / Train-Only Repair / No Activation.

Purpose:
    Repair the r55.3 candidate-construction stage after r55.4 showed a positive but
    too-narrow OOS profile. This step rebuilds broader fixed Bybit-derivatives
    candidates using TRAIN rows only. HOLDOUT rows are counted as reserved but never
    inspected for candidate metrics, candidate selection, parameter tuning, or rule
    modification.

Inputs:
    - memory/bybit_derivatives_feature_attribution_r55_2/r55_2_bybit_derivatives_feature_attribution_report.json
    - memory/bybit_derivatives_feature_attribution_r55_2/r55_2_bybit_derivatives_directional_samples.csv
    - optional read-only diagnostics from r55.3 and r55.4 reports

Outputs:
    - r55_3a_bybit_derivatives_repaired_fixed_signal_candidates.csv
    - r55_3a_repair_candidate_rulebook.json
    - r55_3a_train_repair_candidate_samples.csv
    - r55_3a_train_repair_condition_seeds.csv
    - r55_3a_bybit_derivatives_signal_feature_rebuild_train_only_repair_report.json

Boundaries:
    - Local file analysis only; no network requests.
    - OOS report is read only to confirm the repair reason; it is not used to tune,
      select, score, or modify candidate rules.
    - No paper trading, runtime parameter publish, private endpoints, signed requests,
      order endpoints, real orders, or live trading.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple
import argparse
import csv
import json
import math

VERSION = "0.45.7.55-r55.3A"
STEP_NAME = "Bybit Derivatives Signal Feature Rebuild / Train-Only Repair / No Activation"
SOURCE_STEP_VERSION = "0.45.7.55-r55.2"
DEFAULT_SOURCE_DIR = Path("memory/bybit_derivatives_feature_attribution_r55_2")
DEFAULT_R55_3_DIR = Path("memory/bybit_derivatives_fixed_signal_construction_r55_3")
DEFAULT_R55_4_DIR = Path("memory/bybit_derivatives_walk_forward_oos_validation_r55_4")
DEFAULT_OUTPUT_DIR = Path("memory/bybit_derivatives_signal_feature_rebuild_train_only_repair_r55_3a")
SOURCE_REPORT = "r55_2_bybit_derivatives_feature_attribution_report.json"
SOURCE_SAMPLES = "r55_2_bybit_derivatives_directional_samples.csv"
R55_3_REPORT = "r55_3_bybit_derivatives_fixed_signal_construction_report.json"
R55_4_REPORT = "r55_4_bybit_derivatives_walk_forward_oos_validation_report.json"

MIN_SOURCE_DIRECTIONAL_SAMPLES = 100_000
MIN_TRAIN_SAMPLES = 80_000
MIN_HOLDOUT_SAMPLES_RESERVED = 35_000
MIN_REPAIR_TRAIN_SAMPLES = 650
PREFERRED_REPAIR_TRAIN_SAMPLES = 900
MIN_REPAIR_EXPECTED_HOLDOUT_PROXY = 250
MIN_REPAIR_TRAIN_WIN_RATE = 0.505
MIN_REPAIR_TRAIN_AVG_NET_R = 0.0
MIN_REPAIR_TRAIN_PROFIT_FACTOR = 1.02
MIN_REPAIR_SYMBOL_COUNT = 5
MAX_REPAIR_TOP_SYMBOL_SHARE = 0.45
MAX_REPAIR_RULES = 24
MAX_SAMPLE_AUDIT_ROWS_PER_CANDIDATE = 3000

FORBIDDEN_BOUNDARIES: Dict[str, Any] = {
    "train_only_repair_used": True,
    "oos_diagnostics_read_only": True,
    "candidate_rules_modified_by_oos": False,
    "holdout_used_for_candidate_selection": False,
    "holdout_metrics_calculated": False,
    "parameter_tuning_on_oos": False,
    "walk_forward_validation_used": False,
    "oos_acceptance_gate_used": False,
    "public_network_requests_executed": False,
    "network_used": False,
    "coin_glass_used": False,
    "strategy_selected_for_activation": False,
    "paper_start_allowed": False,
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
class TrainRepairConditionSeed:
    seed_id: str
    condition_family: str
    condition_value: str
    direction: str
    train_sample_count: int
    train_win_rate: float
    train_average_net_r: float
    train_profit_factor_net: float
    train_symbol_count: int
    train_top_symbol: str
    train_top_symbol_share: float
    repair_seed_viable: bool
    generalized_family: str
    notes: str


@dataclass(frozen=True)
class RepairedBybitCandidate:
    candidate_id: str
    candidate_name: str
    candidate_type: str
    rule_description: str
    rule_source: str
    repair_intent: str
    train_sample_count: int
    expected_holdout_sample_proxy: float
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
class TrainRepairCandidateSampleRow:
    candidate_id: str
    symbol: str
    sample_time: str
    open_time_ms: int
    direction: str
    label: int
    net_r: float
    gross_r: float
    regime_label: str
    four_hour_alignment: str
    bybit_oi_price_divergence: str
    bybit_long_short_account_ratio: float
    bybit_account_ratio_zscore_30: float
    bybit_funding_rate_8h: float
    bybit_funding_zscore_30: float
    bybit_oi_change_pct_1h: float
    bybit_oi_change_zscore_30: float
    cost_r_estimate: float


@dataclass(frozen=True)
class R55_3A_Report:
    r55_3a_status: str
    r55_3a_decision: str
    version: str
    step_name: str
    source_r55_2_report_loaded: bool
    source_r55_2_decision: str
    source_r55_2_bybit_derivative_attribution_contract_passed: bool
    source_r55_3_report_loaded: bool
    source_r55_3_candidate_construction_contract_passed: bool
    source_r55_4_report_loaded: bool
    source_r55_4_oos_failure_confirmed: bool
    source_r55_4_failure_reason: str
    source_directional_samples_loaded: bool
    source_directional_sample_count: int
    train_sample_count: int
    holdout_sample_count_ignored: int
    train_only_repair_used: bool
    oos_diagnostics_read_only: bool
    holdout_metrics_calculated: bool
    holdout_used_for_candidate_selection: bool
    candidate_rules_modified_by_oos: bool
    parameter_tuning_on_oos: bool
    train_repair_condition_seed_count: int
    viable_train_repair_condition_seed_count: int
    repair_candidate_rule_count: int
    constructed_repair_candidate_count: int
    oos_review_eligible_repair_candidate_count: int
    best_repair_candidate_id_by_train_net: str
    best_repair_candidate_train_sample_count: int
    best_repair_candidate_expected_holdout_sample_proxy: float
    best_repair_candidate_train_win_rate: float
    best_repair_candidate_train_average_net_r: float
    best_repair_candidate_train_profit_factor_net: float
    minimum_repair_train_samples: int
    preferred_repair_train_samples: int
    minimum_expected_holdout_sample_proxy: int
    minimum_repair_train_win_rate: float
    minimum_repair_train_average_net_r: float
    minimum_repair_train_profit_factor: float
    minimum_repair_symbol_count: int
    max_repair_top_symbol_share: float
    repaired_candidate_construction_contract_passed: bool
    next_step_allowed: str
    public_network_requests_executed: bool
    network_used: bool
    coin_glass_used: bool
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
    train_repair_seed_path: str
    train_repair_candidate_sample_path: str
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
    information_bars_used: bool
    price_extension_signal_used: bool
    r50_r51_signal_used: bool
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
    vals = sorted(float(v) for v in values if not math.isnan(float(v)) and not math.isinf(float(v))) if values else []
    if not vals:
        return 0.0
    mid = len(vals) // 2
    return vals[mid] if len(vals) % 2 else (vals[mid - 1] + vals[mid]) / 2.0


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


def load_source_report(source_dir: str | Path = DEFAULT_SOURCE_DIR) -> Dict[str, Any]:
    return _read_json(Path(source_dir) / SOURCE_REPORT)


def load_r55_3_report(r55_3_dir: str | Path = DEFAULT_R55_3_DIR) -> Dict[str, Any]:
    return _read_json(Path(r55_3_dir) / R55_3_REPORT)


def load_r55_4_report(r55_4_dir: str | Path = DEFAULT_R55_4_DIR) -> Dict[str, Any]:
    return _read_json(Path(r55_4_dir) / R55_4_REPORT)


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
    if report.get("next_step_allowed") not in {
        "R55_3_BYBIT_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_TRAIN_ONLY_NO_ACTIVATION",
        "R55_3A_BYBIT_DERIVATIVES_SIGNAL_FEATURE_REBUILD_TRAIN_ONLY_REPAIR_NO_ACTIVATION",
    }:
        warnings.append("SOURCE_R55_2_NEXT_STEP_NOT_R55_3_OR_R55_3A")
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


def _funding_state(sample: BybitDirectionalSample) -> str:
    if sample.bybit_funding_extreme_positive_flag or sample.bybit_funding_zscore_30 >= 1.0:
        return "FUNDING_POSITIVE_EXTREME"
    if sample.bybit_funding_extreme_negative_flag or sample.bybit_funding_zscore_30 <= -1.0:
        return "FUNDING_NEGATIVE_EXTREME"
    if sample.bybit_funding_zscore_30 > 0 or sample.bybit_funding_rate_8h > 0:
        return "FUNDING_POSITIVE"
    if sample.bybit_funding_zscore_30 < 0 or sample.bybit_funding_rate_8h < 0:
        return "FUNDING_NEGATIVE"
    return "FUNDING_NEUTRAL"


def _contrarian_setup(sample: BybitDirectionalSample) -> str:
    account = _account_state(sample)
    funding = _funding_state(sample)
    if sample.direction == "SHORT" and (account in {"CROWDED_LONG", "LONG_LEAN"} or funding in {"FUNDING_POSITIVE_EXTREME", "FUNDING_POSITIVE"}):
        return "SHORT_AGAINST_LONG_CROWDING"
    if sample.direction == "LONG" and (account in {"CROWDED_SHORT", "SHORT_LEAN"} or funding in {"FUNDING_NEGATIVE_EXTREME", "FUNDING_NEGATIVE"}):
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
    funding = _funding_state(sample)
    account = _account_state(sample)
    contrarian = _contrarian_setup(sample)
    return [
        ("direction", sample.direction),
        ("regime", sample.regime_label),
        ("direction_x_regime", f"{sample.direction}|{sample.regime_label}"),
        ("bybit_funding_state", funding),
        ("bybit_funding_zscore_bucket", _signed_bucket(sample.bybit_funding_zscore_30, -1.0, 1.0)),
        ("bybit_funding_rate_bucket", _signed_bucket(sample.bybit_funding_rate_8h, -0.0005, 0.0005)),
        ("bybit_oi_change_zscore_bucket", _signed_bucket(sample.bybit_oi_change_zscore_30, -1.0, 1.0)),
        ("bybit_oi_price_divergence", sample.bybit_oi_price_divergence),
        ("bybit_account_state", account),
        ("bybit_account_zscore_bucket", _signed_bucket(sample.bybit_account_ratio_zscore_30, -1.0, 1.0)),
        ("bybit_derivative_contrarian_setup", contrarian),
        ("bybit_direction_x_funding", f"{sample.direction}|{funding}"),
        ("bybit_direction_x_account", f"{sample.direction}|{account}"),
        ("bybit_regime_x_funding", f"{sample.regime_label}|{funding}"),
        ("bybit_funding_x_account", f"{funding}|{account}"),
        ("cost_bucket", _bucket(sample.cost_r_estimate, [0.25, 0.50, 0.75], ["COST_LT_0_25R", "COST_0_25_0_50R", "COST_0_50_0_75R", "COST_GE_0_75R"])),
        ("adx_bucket", _bucket(sample.adx_14, [20, 30], ["ADX_LT_20", "ADX_20_30", "ADX_GE_30"])),
        ("mtf_match", _directional_mtf_match(sample)),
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


def discover_train_repair_condition_seeds(train_samples: Sequence[BybitDirectionalSample]) -> List[TrainRepairConditionSeed]:
    groups: Dict[Tuple[str, str, str], List[BybitDirectionalSample]] = {}
    for sample in train_samples:
        if not sample.bybit_all_derivatives_available:
            continue
        for family, value in condition_values(sample):
            groups.setdefault((family, value, sample.direction), []).append(sample)
    rows: List[TrainRepairConditionSeed] = []
    seed_index = 1
    for (family, value, direction), group in groups.items():
        if len(group) < max(120, MIN_REPAIR_TRAIN_SAMPLES // 3):
            continue
        summary = _summarize_samples(group)
        viable = bool(
            summary["sample_count"] >= max(120, MIN_REPAIR_TRAIN_SAMPLES // 3)
            and summary["average_net_r"] > MIN_REPAIR_TRAIN_AVG_NET_R
            and summary["profit_factor_net"] >= 1.005
            and summary["symbol_count"] >= 3
        )
        generalized_family = family
        if family in {"bybit_regime_x_funding", "direction_x_regime"}:
            generalized_family = "REGIME_REMOVED_PARENT"
        elif family in {"cost_bucket", "adx_bucket", "mtf_match"}:
            generalized_family = "CONTEXT_FILTER_PARENT"
        rows.append(TrainRepairConditionSeed(
            seed_id=f"R55_3A_REPAIR_SEED_{seed_index:04d}",
            condition_family=family,
            condition_value=value,
            direction=direction,
            train_sample_count=int(summary["sample_count"]),
            train_win_rate=float(summary["win_rate"]),
            train_average_net_r=float(summary["average_net_r"]),
            train_profit_factor_net=float(summary["profit_factor_net"]),
            train_symbol_count=int(summary["symbol_count"]),
            train_top_symbol=str(summary["top_symbol"]),
            train_top_symbol_share=float(summary["top_symbol_share"]),
            repair_seed_viable=bool(viable),
            generalized_family=generalized_family,
            notes="TRAIN_REPAIR_SEED_VIABLE" if viable else "TRAIN_REPAIR_SEED_DIAGNOSTIC_ONLY",
        ))
        seed_index += 1
    rows.sort(key=lambda r: (r.repair_seed_viable, r.train_average_net_r, r.train_profit_factor_net, r.train_sample_count), reverse=True)
    return rows


def _repair_rulebook_from_train(seeds: Sequence[TrainRepairConditionSeed]) -> List[Dict[str, Any]]:
    rules: List[Dict[str, Any]] = [
        {
            "candidate_name": "BYBIT_BROAD_SHORT_POSITIVE_FUNDING_PRESSURE",
            "candidate_type": "REPAIRED_BROAD_BYBIT_DERIVATIVES_CONCEPT",
            "rule_source": "R55_3A_FIXED_BROAD_FUNDING_POLARITY_CONCEPT",
            "rule_description": "SHORT when Bybit funding pressure is positive; removes regime-specific narrowness from r55.3.",
            "direction": "SHORT",
            "composite": "broad_short_positive_funding",
            "repair_intent": "BROADEN_SAMPLE_COUNT_REMOVE_REGIME_DEPENDENCY",
        },
        {
            "candidate_name": "BYBIT_BROAD_SHORT_POSITIVE_FUNDING_LOW_MEDIUM_COST",
            "candidate_type": "REPAIRED_BROAD_BYBIT_DERIVATIVES_CONCEPT",
            "rule_source": "R55_3A_FIXED_BROAD_FUNDING_COST_CONCEPT",
            "rule_description": "SHORT when Bybit funding pressure is positive and cost_r_estimate is below 0.60R.",
            "direction": "SHORT",
            "composite": "broad_short_positive_funding_low_medium_cost",
            "repair_intent": "BROADEN_WITH_COST_CONTROL",
        },
        {
            "candidate_name": "BYBIT_BROAD_SHORT_LONG_ACCOUNT_OR_FUNDING_PRESSURE",
            "candidate_type": "REPAIRED_BROAD_BYBIT_DERIVATIVES_CONCEPT",
            "rule_source": "R55_3A_FIXED_ACCOUNT_OR_FUNDING_PRESSURE_CONCEPT",
            "rule_description": "SHORT against long account crowding or positive funding pressure.",
            "direction": "SHORT",
            "composite": "broad_short_long_account_or_funding",
            "repair_intent": "BROADEN_BY_ALLOWING_ACCOUNT_OR_FUNDING",
        },
        {
            "candidate_name": "BYBIT_BROAD_POLARITY_CONTRARIAN",
            "candidate_type": "REPAIRED_BROAD_BYBIT_DERIVATIVES_CONCEPT",
            "rule_source": "R55_3A_FIXED_POLARITY_CONTRARIAN_CONCEPT",
            "rule_description": "LONG against negative/short crowding or SHORT against positive/long crowding.",
            "direction": "ANY",
            "composite": "broad_polarity_contrarian",
            "repair_intent": "INCREASE_BREADTH_ACROSS_DIRECTIONS",
        },
        {
            "candidate_name": "BYBIT_BROAD_CROWDING_REVERSAL_COST_LT_0_60R",
            "candidate_type": "REPAIRED_BROAD_BYBIT_DERIVATIVES_CONCEPT",
            "rule_source": "R55_3A_FIXED_CROWDING_COST_CONCEPT",
            "rule_description": "Any Bybit derivative crowding reversal with cost_r_estimate below 0.60R.",
            "direction": "ANY",
            "composite": "broad_crowding_reversal_cost_lt_0_60",
            "repair_intent": "WIDEN_SAMPLE_COUNT_WITH_COST_GUARD",
        },
        {
            "candidate_name": "BYBIT_BROAD_ACCOUNT_RATIO_CONTRARIAN",
            "candidate_type": "REPAIRED_BROAD_BYBIT_DERIVATIVES_CONCEPT",
            "rule_source": "R55_3A_FIXED_ACCOUNT_RATIO_CONTRARIAN_CONCEPT",
            "rule_description": "Counter-direction to Bybit account ratio crowding/leaning, without funding or regime dependency.",
            "direction": "ANY",
            "composite": "broad_account_ratio_contrarian",
            "repair_intent": "REMOVE_FUNDING_AND_REGIME_NARROWNESS",
        },
        {
            "candidate_name": "BYBIT_BROAD_FUNDING_EXTREME_NO_REGIME",
            "candidate_type": "REPAIRED_BROAD_BYBIT_DERIVATIVES_CONCEPT",
            "rule_source": "R55_3A_FIXED_FUNDING_EXTREME_NO_REGIME_CONCEPT",
            "rule_description": "Counter-direction to funding extremes, explicitly removing regime dependency.",
            "direction": "ANY",
            "composite": "broad_funding_extreme_no_regime",
            "repair_intent": "REMOVE_REGIME_DEPENDENCY_FROM_R55_3_WINNER",
        },
        {
            "candidate_name": "BYBIT_BROAD_OI_DIVERGENCE_PLUS_POLARITY",
            "candidate_type": "REPAIRED_BROAD_BYBIT_DERIVATIVES_CONCEPT",
            "rule_source": "R55_3A_FIXED_OI_DIVERGENCE_POLARITY_CONCEPT",
            "rule_description": "Bybit OI/price divergence combined with polarity contrarian pressure.",
            "direction": "ANY",
            "composite": "broad_oi_divergence_plus_polarity",
            "repair_intent": "ADD_OI_CONFIRMATION_WITHOUT_REGIME_NARROWNESS",
        },
    ]
    for seed in [s for s in seeds if s.repair_seed_viable][:12]:
        # Generalize regime_x_funding seeds into no-regime funding polarity rules.
        if seed.condition_family == "bybit_regime_x_funding" and "|" in seed.condition_value:
            funding = seed.condition_value.split("|")[-1]
            rules.append({
                "candidate_name": f"TRAIN_GENERALIZED_NO_REGIME_{funding}_{seed.direction}",
                "candidate_type": "TRAIN_GENERALIZED_REPAIR_PARENT_RULE",
                "rule_source": seed.seed_id,
                "rule_description": f"Train-only generalized parent: remove regime from {seed.condition_value}, keep funding={funding}, direction={seed.direction}.",
                "direction": seed.direction,
                "composite": "train_generalized_funding_parent",
                "funding_state": funding,
                "repair_intent": "REMOVE_REGIME_DEPENDENCY_FROM_TRAIN_SEED",
            })
        elif seed.condition_family == "bybit_direction_x_funding" and "|" in seed.condition_value:
            _, funding = seed.condition_value.split("|", 1)
            rules.append({
                "candidate_name": f"TRAIN_DIRECTION_FUNDING_PARENT_{funding}_{seed.direction}",
                "candidate_type": "TRAIN_GENERALIZED_REPAIR_PARENT_RULE",
                "rule_source": seed.seed_id,
                "rule_description": f"Train-only direction/funding parent: funding={funding}, direction={seed.direction}.",
                "direction": seed.direction,
                "composite": "train_generalized_funding_parent",
                "funding_state": funding,
                "repair_intent": "KEEP_DIRECTION_FUNDING_PARENT_INCREASE_BREADTH",
            })
        elif seed.condition_family in {"bybit_account_state", "bybit_direction_x_account"}:
            account = seed.condition_value.split("|")[-1]
            rules.append({
                "candidate_name": f"TRAIN_ACCOUNT_PARENT_{account}_{seed.direction}",
                "candidate_type": "TRAIN_GENERALIZED_REPAIR_PARENT_RULE",
                "rule_source": seed.seed_id,
                "rule_description": f"Train-only account parent: account={account}, direction={seed.direction}.",
                "direction": seed.direction,
                "composite": "train_generalized_account_parent",
                "account_state": account,
                "repair_intent": "KEEP_ACCOUNT_PARENT_INCREASE_BREADTH",
            })
    return rules[:MAX_REPAIR_RULES]


def _rule_matches(rule: Dict[str, Any], sample: BybitDirectionalSample) -> bool:
    comp = str(rule.get("composite", ""))
    funding = _funding_state(sample)
    account = _account_state(sample)
    contrarian = _contrarian_setup(sample)
    if comp == "broad_short_positive_funding":
        return sample.direction == "SHORT" and funding in {"FUNDING_POSITIVE", "FUNDING_POSITIVE_EXTREME"}
    if comp == "broad_short_positive_funding_low_medium_cost":
        return sample.direction == "SHORT" and funding in {"FUNDING_POSITIVE", "FUNDING_POSITIVE_EXTREME"} and sample.cost_r_estimate < 0.60
    if comp == "broad_short_long_account_or_funding":
        return sample.direction == "SHORT" and (account in {"CROWDED_LONG", "LONG_LEAN"} or funding in {"FUNDING_POSITIVE", "FUNDING_POSITIVE_EXTREME"})
    if comp == "broad_polarity_contrarian":
        return contrarian != "NO_BYBIT_DERIVATIVE_CROWDING_REVERSAL"
    if comp == "broad_crowding_reversal_cost_lt_0_60":
        return contrarian != "NO_BYBIT_DERIVATIVE_CROWDING_REVERSAL" and sample.cost_r_estimate < 0.60
    if comp == "broad_account_ratio_contrarian":
        return (sample.direction == "SHORT" and account in {"CROWDED_LONG", "LONG_LEAN"}) or (sample.direction == "LONG" and account in {"CROWDED_SHORT", "SHORT_LEAN"})
    if comp == "broad_funding_extreme_no_regime":
        return (sample.direction == "SHORT" and funding == "FUNDING_POSITIVE_EXTREME") or (sample.direction == "LONG" and funding == "FUNDING_NEGATIVE_EXTREME")
    if comp == "broad_oi_divergence_plus_polarity":
        return sample.bybit_oi_price_divergence not in {"", "UNKNOWN", "NONE"} and contrarian != "NO_BYBIT_DERIVATIVE_CROWDING_REVERSAL"
    if comp == "train_generalized_funding_parent":
        return sample.direction == str(rule.get("direction")) and funding == str(rule.get("funding_state"))
    if comp == "train_generalized_account_parent":
        return sample.direction == str(rule.get("direction")) and account == str(rule.get("account_state"))
    return False


def _candidate_rejection_reasons(summary: Dict[str, Any], expected_holdout_proxy: float) -> List[str]:
    reasons: List[str] = []
    if summary["sample_count"] < MIN_REPAIR_TRAIN_SAMPLES:
        reasons.append("TRAIN_SAMPLE_COUNT_BELOW_REPAIR_GATE")
    if expected_holdout_proxy < MIN_REPAIR_EXPECTED_HOLDOUT_PROXY:
        reasons.append("EXPECTED_HOLDOUT_SAMPLE_PROXY_BELOW_GATE")
    if summary["win_rate"] < MIN_REPAIR_TRAIN_WIN_RATE:
        reasons.append("TRAIN_WIN_RATE_BELOW_REPAIR_GATE")
    if summary["average_net_r"] <= MIN_REPAIR_TRAIN_AVG_NET_R:
        reasons.append("TRAIN_AVERAGE_NET_R_BELOW_REPAIR_GATE")
    if summary["profit_factor_net"] < MIN_REPAIR_TRAIN_PROFIT_FACTOR:
        reasons.append("TRAIN_PROFIT_FACTOR_BELOW_REPAIR_GATE")
    if summary["symbol_count"] < MIN_REPAIR_SYMBOL_COUNT:
        reasons.append("TRAIN_SYMBOL_COUNT_BELOW_REPAIR_GATE")
    if summary["top_symbol_share"] > MAX_REPAIR_TOP_SYMBOL_SHARE:
        reasons.append("TRAIN_TOP_SYMBOL_CONCENTRATION_ABOVE_REPAIR_GATE")
    return reasons


def construct_repair_candidates(samples: Sequence[BybitDirectionalSample], seeds: Sequence[TrainRepairConditionSeed]) -> Tuple[List[RepairedBybitCandidate], List[Dict[str, Any]], List[TrainRepairCandidateSampleRow]]:
    train_samples = [s for s in samples if s.split == "TRAIN"]
    holdout_count = sum(1 for s in samples if s.split == "HOLDOUT")
    train_count = len(train_samples)
    holdout_to_train_ratio = _safe_div(holdout_count, train_count, 0.0)
    rulebook = _repair_rulebook_from_train(seeds)
    candidates: List[RepairedBybitCandidate] = []
    sample_rows: List[TrainRepairCandidateSampleRow] = []
    for idx, rule in enumerate(rulebook, start=1):
        candidate_id = f"R55_3A_REPAIR_CANDIDATE_{idx:02d}_{str(rule['candidate_name']).upper()}"[:128]
        matched = [sample for sample in train_samples if _rule_matches(rule, sample)]
        summary = _summarize_samples(matched)
        expected_holdout_proxy = _round(float(summary["sample_count"]) * holdout_to_train_ratio, 4)
        reasons = _candidate_rejection_reasons(summary, expected_holdout_proxy)
        eligible = not reasons
        candidates.append(RepairedBybitCandidate(
            candidate_id=candidate_id,
            candidate_name=str(rule["candidate_name"]),
            candidate_type=str(rule["candidate_type"]),
            rule_description=str(rule["rule_description"]),
            rule_source=str(rule["rule_source"]),
            repair_intent=str(rule.get("repair_intent", "TRAIN_ONLY_BREADTH_REPAIR")),
            train_sample_count=int(summary["sample_count"]),
            expected_holdout_sample_proxy=float(expected_holdout_proxy),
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
            sample_rows.append(TrainRepairCandidateSampleRow(
                candidate_id=candidate_id,
                symbol=sample.symbol,
                sample_time=sample.sample_time,
                open_time_ms=sample.open_time_ms,
                direction=sample.direction,
                label=sample.label,
                net_r=sample.net_r,
                gross_r=sample.gross_r,
                regime_label=sample.regime_label,
                four_hour_alignment=sample.four_hour_alignment,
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
        "repair_goal": "broaden r55.3 candidate families after positive-but-too-narrow r55.4 OOS diagnostics",
        "oos_diagnostics_read_only": True,
        "holdout_used_for_candidate_selection": False,
        "candidate_rules_modified_by_oos": False,
        "candidate_rules": list(rulebook),
        "candidate_gates": {
            "min_repair_train_samples": MIN_REPAIR_TRAIN_SAMPLES,
            "preferred_repair_train_samples": PREFERRED_REPAIR_TRAIN_SAMPLES,
            "min_expected_holdout_sample_proxy": MIN_REPAIR_EXPECTED_HOLDOUT_PROXY,
            "min_repair_train_win_rate": MIN_REPAIR_TRAIN_WIN_RATE,
            "min_repair_train_average_net_r": MIN_REPAIR_TRAIN_AVG_NET_R,
            "min_repair_train_profit_factor": MIN_REPAIR_TRAIN_PROFIT_FACTOR,
            "min_repair_symbol_count": MIN_REPAIR_SYMBOL_COUNT,
            "max_repair_top_symbol_share": MAX_REPAIR_TOP_SYMBOL_SHARE,
        },
        "forbidden_boundaries": FORBIDDEN_BOUNDARIES,
    }


def make_report(
    source_report: Dict[str, Any],
    r55_3_report: Dict[str, Any],
    r55_4_report: Dict[str, Any],
    samples: Sequence[BybitDirectionalSample],
    report_loaded: bool,
    samples_loaded: bool,
    source_blockers: Sequence[str],
    source_warnings: Sequence[str],
    seeds: Sequence[TrainRepairConditionSeed],
    candidates: Sequence[RepairedBybitCandidate],
    rulebook: Sequence[Dict[str, Any]],
    output: Path,
    report_path: Path,
    candidate_path: Path,
    rulebook_path: Path,
    seeds_path: Path,
    sample_path: Path,
) -> R55_3A_Report:
    blockers = list(source_blockers)
    warnings = list(source_warnings)
    train_count = sum(1 for s in samples if s.split == "TRAIN")
    holdout_count = sum(1 for s in samples if s.split == "HOLDOUT")
    eligible_count = sum(1 for c in candidates if c.oos_review_eligible)
    viable_seed_count = sum(1 for s in seeds if s.repair_seed_viable)
    r55_4_failure_confirmed = bool(r55_4_report) and str(r55_4_report.get("r55_4_decision", "")).endswith("CANDIDATE_FAILED_OOS_NO_ACTIVATION")
    failure_reason = "|".join(r55_4_report.get("blocker_summary", [])) if isinstance(r55_4_report.get("blocker_summary", []), list) else str(r55_4_report.get("blocker_summary", ""))
    if not r55_4_report:
        warnings.append("SOURCE_R55_4_REPORT_NOT_LOADED_REPAIR_CAN_STILL_RUN_TRAIN_ONLY")
    elif not r55_4_failure_confirmed:
        warnings.append("SOURCE_R55_4_OOS_FAILURE_NOT_CONFIRMED_OR_DIFFERENT_DECISION")
    if not blockers and not candidates:
        blockers.append("NO_BYBIT_DERIVATIVES_REPAIR_CANDIDATES_CONSTRUCTED")
    if not blockers and viable_seed_count <= 0:
        blockers.append("NO_VIABLE_TRAIN_REPAIR_BYBIT_DERIVATIVE_CONDITION_SEEDS")
    if eligible_count <= 0 and "NO_TRAIN_ONLY_BYBIT_DERIVATIVES_REPAIR_CANDIDATE_ELIGIBLE_FOR_OOS_REVIEW" not in blockers:
        blockers.append("NO_TRAIN_ONLY_BYBIT_DERIVATIVES_REPAIR_CANDIDATE_ELIGIBLE_FOR_OOS_REVIEW")
    contract = not blockers and eligible_count > 0
    source_contract_problem = any(b.startswith("SOURCE_") or b.startswith("DIRECTIONAL_SAMPLE_FILE") or b.startswith("TRAIN_SAMPLE_COUNT") or b.startswith("HOLDOUT_RESERVED") for b in blockers)
    if contract:
        decision = "BYBIT_DERIVATIVES_SIGNAL_FEATURE_REBUILD_TRAIN_ONLY_REPAIR_READY_FOR_REPAIRED_OOS_VALIDATION_NO_ACTIVATION"
        next_step = "R55_4A_BYBIT_DERIVATIVES_REPAIRED_WALK_FORWARD_OOS_VALIDATION_NO_ACTIVATION"
    elif source_contract_problem:
        decision = "BYBIT_DERIVATIVES_SIGNAL_FEATURE_REBUILD_TRAIN_ONLY_REPAIR_HELD_SOURCE_REVIEW_NO_ACTIVATION"
        next_step = "R55_3A_SOURCE_CONTRACT_REVIEW_NO_ACTIVATION"
    else:
        decision = "BYBIT_DERIVATIVES_SIGNAL_FEATURE_REBUILD_TRAIN_ONLY_REPAIR_HELD_NO_BROAD_CANDIDATE_NO_ACTIVATION"
        next_step = "R55_5_BYBIT_DERIVATIVES_SIGNAL_SOURCE_OR_FEATURE_FAMILY_REVIEW_NO_ACTIVATION"
    best = candidates[0] if candidates else None
    return R55_3A_Report(
        r55_3a_status="BYBIT_DERIVATIVES_SIGNAL_FEATURE_REBUILD_TRAIN_ONLY_REPAIR_COMPLETED",
        r55_3a_decision=decision,
        version=VERSION,
        step_name=STEP_NAME,
        source_r55_2_report_loaded=report_loaded,
        source_r55_2_decision=str(source_report.get("r55_2_decision", "")),
        source_r55_2_bybit_derivative_attribution_contract_passed=bool(source_report.get("bybit_derivative_attribution_contract_passed", False)),
        source_r55_3_report_loaded=bool(r55_3_report),
        source_r55_3_candidate_construction_contract_passed=bool(r55_3_report.get("candidate_construction_contract_passed", False)),
        source_r55_4_report_loaded=bool(r55_4_report),
        source_r55_4_oos_failure_confirmed=bool(r55_4_failure_confirmed),
        source_r55_4_failure_reason=failure_reason,
        source_directional_samples_loaded=samples_loaded,
        source_directional_sample_count=len(samples),
        train_sample_count=train_count,
        holdout_sample_count_ignored=holdout_count,
        train_only_repair_used=True,
        oos_diagnostics_read_only=True,
        holdout_metrics_calculated=False,
        holdout_used_for_candidate_selection=False,
        candidate_rules_modified_by_oos=False,
        parameter_tuning_on_oos=False,
        train_repair_condition_seed_count=len(seeds),
        viable_train_repair_condition_seed_count=viable_seed_count,
        repair_candidate_rule_count=len(rulebook),
        constructed_repair_candidate_count=len(candidates),
        oos_review_eligible_repair_candidate_count=eligible_count,
        best_repair_candidate_id_by_train_net=best.candidate_id if best else "",
        best_repair_candidate_train_sample_count=best.train_sample_count if best else 0,
        best_repair_candidate_expected_holdout_sample_proxy=best.expected_holdout_sample_proxy if best else 0.0,
        best_repair_candidate_train_win_rate=best.train_win_rate if best else 0.0,
        best_repair_candidate_train_average_net_r=best.train_average_net_r if best else 0.0,
        best_repair_candidate_train_profit_factor_net=best.train_profit_factor_net if best else 0.0,
        minimum_repair_train_samples=MIN_REPAIR_TRAIN_SAMPLES,
        preferred_repair_train_samples=PREFERRED_REPAIR_TRAIN_SAMPLES,
        minimum_expected_holdout_sample_proxy=MIN_REPAIR_EXPECTED_HOLDOUT_PROXY,
        minimum_repair_train_win_rate=MIN_REPAIR_TRAIN_WIN_RATE,
        minimum_repair_train_average_net_r=MIN_REPAIR_TRAIN_AVG_NET_R,
        minimum_repair_train_profit_factor=MIN_REPAIR_TRAIN_PROFIT_FACTOR,
        minimum_repair_symbol_count=MIN_REPAIR_SYMBOL_COUNT,
        max_repair_top_symbol_share=MAX_REPAIR_TOP_SYMBOL_SHARE,
        repaired_candidate_construction_contract_passed=contract,
        next_step_allowed=next_step,
        public_network_requests_executed=False,
        network_used=False,
        coin_glass_used=False,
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
        train_repair_seed_path=str(seeds_path),
        train_repair_candidate_sample_path=str(sample_path),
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
        information_bars_used=False,
        price_extension_signal_used=False,
        r50_r51_signal_used=False,
        sizing_modified=False,
        xgb_retrained=False,
    )


def run_bybit_derivatives_signal_feature_rebuild_train_only_repair(
    source_dir: str | Path = DEFAULT_SOURCE_DIR,
    r55_3_dir: str | Path = DEFAULT_R55_3_DIR,
    r55_4_dir: str | Path = DEFAULT_R55_4_DIR,
    output_dir: str | Path = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
) -> R55_3A_Report:
    output = Path(output_dir)
    if overwrite_output and output.exists():
        for child in output.glob("*"):
            if child.is_file():
                child.unlink()
    output.mkdir(parents=True, exist_ok=True)
    source_report = load_source_report(source_dir)
    r55_3_report = load_r55_3_report(r55_3_dir)
    r55_4_report = load_r55_4_report(r55_4_dir)
    rows = load_directional_sample_rows(source_dir)
    samples = parse_samples(rows)
    report_loaded = bool(source_report)
    samples_loaded = bool(rows)
    blockers: List[str] = []
    warnings: List[str] = []
    if not report_loaded:
        blockers.append("SOURCE_R55_2_REPORT_NOT_LOADED")
    if not samples_loaded:
        blockers.append("SOURCE_DIRECTIONAL_SAMPLES_NOT_LOADED")
    _, src_blockers, src_warnings = validate_source_contract(source_report, samples)
    blockers.extend([b for b in src_blockers if b not in blockers])
    warnings.extend(src_warnings)
    train_samples = [s for s in samples if s.split == "TRAIN"]
    holdout_samples = [s for s in samples if s.split == "HOLDOUT"]
    if progress:
        print(f"r55_3a_progress=source_directional_samples:{len(samples)}")
        print(f"r55_3a_progress=train_samples_used:{len(train_samples)}")
        print(f"r55_3a_progress=holdout_samples_ignored:{len(holdout_samples)}")
        print(f"r55_3a_progress=source_r55_4_oos_failure_confirmed:{bool(r55_4_report) and str(r55_4_report.get('r55_4_decision', '')).endswith('CANDIDATE_FAILED_OOS_NO_ACTIVATION')}")
    seeds: List[TrainRepairConditionSeed] = []
    candidates: List[RepairedBybitCandidate] = []
    rulebook: List[Dict[str, Any]] = []
    candidate_samples: List[TrainRepairCandidateSampleRow] = []
    if not blockers:
        seeds = discover_train_repair_condition_seeds(train_samples)
        candidates, rulebook, candidate_samples = construct_repair_candidates(samples, seeds)
        if progress:
            print(f"r55_3a_progress=train_repair_condition_seeds:{len(seeds)}")
            print(f"r55_3a_progress=viable_train_repair_condition_seeds:{sum(1 for s in seeds if s.repair_seed_viable)}")
            print(f"r55_3a_progress=repair_candidate_rows:{len(candidates)}")
            print(f"r55_3a_progress=oos_review_eligible_repair_candidates:{sum(1 for c in candidates if c.oos_review_eligible)}")
    candidates_path = output / "r55_3a_bybit_derivatives_repaired_fixed_signal_candidates.csv"
    seeds_path = output / "r55_3a_train_repair_condition_seeds.csv"
    sample_path = output / "r55_3a_train_repair_candidate_samples.csv"
    rulebook_path = output / "r55_3a_repair_candidate_rulebook.json"
    report_path = output / "r55_3a_bybit_derivatives_signal_feature_rebuild_train_only_repair_report.json"
    _write_dataclass_csv(candidates_path, candidates)
    _write_dataclass_csv(seeds_path, seeds)
    _write_dataclass_csv(sample_path, candidate_samples)
    _write_json(rulebook_path, _make_rulebook_json(rulebook))
    report = make_report(source_report, r55_3_report, r55_4_report, samples, report_loaded, samples_loaded, blockers, warnings, seeds, candidates, rulebook, output, report_path, candidates_path, rulebook_path, seeds_path, sample_path)
    _write_json(report_path, asdict(report))
    return report


def run_default_bybit_derivatives_signal_feature_rebuild_train_only_repair() -> R55_3A_Report:
    return run_bybit_derivatives_signal_feature_rebuild_train_only_repair(overwrite_output=True, progress=True)


def main(argv: Optional[Sequence[str]] = None) -> R55_3A_Report:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--source-dir", default=str(DEFAULT_SOURCE_DIR))
    parser.add_argument("--r55-3-dir", default=str(DEFAULT_R55_3_DIR))
    parser.add_argument("--r55-4-dir", default=str(DEFAULT_R55_4_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    report = run_bybit_derivatives_signal_feature_rebuild_train_only_repair(
        source_dir=args.source_dir,
        r55_3_dir=args.r55_3_dir,
        r55_4_dir=args.r55_4_dir,
        output_dir=args.output_dir,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )
    print(f"r55_3a_status={report.r55_3a_status}")
    print(f"r55_3a_decision={report.r55_3a_decision}")
    print(f"version={report.version}")
    print(f"source_r55_2_report_loaded={report.source_r55_2_report_loaded}")
    print(f"source_r55_2_bybit_derivative_attribution_contract_passed={report.source_r55_2_bybit_derivative_attribution_contract_passed}")
    print(f"source_r55_3_report_loaded={report.source_r55_3_report_loaded}")
    print(f"source_r55_4_report_loaded={report.source_r55_4_report_loaded}")
    print(f"source_r55_4_oos_failure_confirmed={report.source_r55_4_oos_failure_confirmed}")
    print(f"source_directional_sample_count={report.source_directional_sample_count}")
    print(f"train_sample_count={report.train_sample_count}")
    print(f"holdout_sample_count_ignored={report.holdout_sample_count_ignored}")
    print(f"train_only_repair_used={report.train_only_repair_used}")
    print(f"oos_diagnostics_read_only={report.oos_diagnostics_read_only}")
    print(f"holdout_metrics_calculated={report.holdout_metrics_calculated}")
    print(f"holdout_used_for_candidate_selection={report.holdout_used_for_candidate_selection}")
    print(f"candidate_rules_modified_by_oos={report.candidate_rules_modified_by_oos}")
    print(f"train_repair_condition_seed_count={report.train_repair_condition_seed_count}")
    print(f"viable_train_repair_condition_seed_count={report.viable_train_repair_condition_seed_count}")
    print(f"constructed_repair_candidate_count={report.constructed_repair_candidate_count}")
    print(f"oos_review_eligible_repair_candidate_count={report.oos_review_eligible_repair_candidate_count}")
    print(f"best_repair_candidate_id_by_train_net={report.best_repair_candidate_id_by_train_net}")
    print(f"best_repair_candidate_train_sample_count={report.best_repair_candidate_train_sample_count}")
    print(f"best_repair_candidate_expected_holdout_sample_proxy={report.best_repair_candidate_expected_holdout_sample_proxy}")
    print(f"best_repair_candidate_train_win_rate={report.best_repair_candidate_train_win_rate}")
    print(f"best_repair_candidate_train_average_net_r={report.best_repair_candidate_train_average_net_r}")
    print(f"best_repair_candidate_train_profit_factor_net={report.best_repair_candidate_train_profit_factor_net}")
    print(f"repaired_candidate_construction_contract_passed={report.repaired_candidate_construction_contract_passed}")
    print(f"next_step_allowed={report.next_step_allowed}")
    print(f"paper_start_allowed={report.paper_start_allowed}")
    print(f"real_order_created={report.real_order_created}")
    print(f"runtime_parameters_published={report.runtime_parameters_published}")
    print(f"blocker_summary={report.blocker_summary}")
    return report


if __name__ == "__main__":
    main()
