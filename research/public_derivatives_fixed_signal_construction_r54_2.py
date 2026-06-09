"""
AlSultanBot r54.2 - Public Derivatives Fixed Signal Construction / Train Only / No Activation.

Purpose:
    Construct fixed public-derivatives signal candidates from r54.1 recent-window
    directional samples using TRAIN rows only. The HOLDOUT split is not inspected
    for candidate selection or candidate metrics; it is reserved for the next
    out-of-sample validation step.

Scope:
    - Input: r54.1 public derivatives directional label samples.
    - No public network calls.
    - No OOS metrics, walk-forward acceptance, paper start, runtime publish, or orders.
    - No information bars, no r50/r51 price-extension signal path.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple
import argparse
import csv
import json
import math

VERSION = "0.45.7.54-r54.2"
STEP_NAME = "Public Derivatives Fixed Signal Construction / Train Only / No Activation"
SOURCE_STEP_VERSION = "0.45.7.54-r54.1"
DEFAULT_SOURCE_DIR = Path("memory/public_derivatives_feature_attribution_r54_1")
DEFAULT_OUTPUT_DIR = Path("memory/public_derivatives_fixed_signal_construction_r54_2")

MIN_SOURCE_DIRECTIONAL_SAMPLES = 12_000
MIN_TRAIN_SAMPLES = 8_000
MIN_HOLDOUT_SAMPLES_RESERVED = 3_000
MIN_SEED_TRAIN_SAMPLES = 40
MIN_CANDIDATE_TRAIN_SAMPLES = 80
MIN_CANDIDATE_TRAIN_WIN_RATE = 0.50
MIN_CANDIDATE_TRAIN_AVG_NET_R = 0.0
MIN_CANDIDATE_TRAIN_PROFIT_FACTOR = 1.05
MIN_CANDIDATE_SYMBOL_COUNT = 3
MAX_CANDIDATE_TOP_SYMBOL_SHARE = 0.45
MAX_RULEBOOK_CANDIDATES = 12

FORBIDDEN_BOUNDARIES: Dict[str, Any] = {
    "train_only_candidate_construction_used": True,
    "source_r54_1_attribution_required": True,
    "recent_derivatives_window_mode": True,
    "public_network_requests_executed": False,
    "network_used": False,
    "binance_public_derivatives_source": True,
    "requested_interval": "1h",
    "holdout_metrics_calculated": False,
    "holdout_used_for_candidate_selection": False,
    "walk_forward_validation_used": False,
    "oos_acceptance_gate_used": False,
    "parameter_tuning_on_oos": False,
    "runtime_parameters_published": False,
    "paper_trading_started": False,
    "paper_order_created": False,
    "real_order_created": False,
    "live_trading": False,
    "real_credentials_loaded": False,
    "api_key_required": False,
    "api_key_used": False,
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
class DirectionalSample:
    symbol: str
    interval: str
    sample_time: str
    open_time_ms: int
    row_index: int
    split: str
    direction: str
    label: int
    gross_r: float
    net_r: float
    exit_reason: str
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
class TrainDerivativeConditionSeed:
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
class FixedDerivativeCandidate:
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
    funding_extreme_flag: str
    oi_price_divergence: str
    ls_ratio: float
    taker_buy_ratio: float
    cost_r_estimate: float


@dataclass(frozen=True)
class R54_2_Report:
    r54_2_status: str
    r54_2_decision: str
    version: str
    step_name: str
    source_r54_1_report_loaded: bool
    source_r54_1_decision: str
    source_r54_1_derivative_attribution_contract_passed: bool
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
    candidate_construction_contract_passed: bool
    recent_derivatives_window_mode: bool
    public_network_requests_executed: bool
    network_used: bool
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
    return _read_json(Path(source_dir) / "r54_1_public_derivatives_feature_attribution_report.json")


def load_directional_sample_rows(source_dir: str | Path = DEFAULT_SOURCE_DIR) -> List[Dict[str, str]]:
    return _read_csv_dicts(Path(source_dir) / "r54_1_derivatives_directional_samples.csv")


def parse_samples(rows: Sequence[Dict[str, str]]) -> List[DirectionalSample]:
    samples: List[DirectionalSample] = []
    for idx, row in enumerate(rows):
        samples.append(DirectionalSample(
            symbol=str(row.get("symbol", "")),
            interval=str(row.get("interval", "1h")),
            sample_time=str(row.get("sample_time", row.get("open_time_ms", ""))),
            open_time_ms=_safe_int(row, "open_time_ms", idx),
            row_index=_safe_int(row, "row_index", idx),
            split=str(row.get("split", "")),
            direction=str(row.get("direction", "")),
            label=_safe_int(row, "label", 0),
            gross_r=_round(_safe_float(row, "gross_r", 0.0), 8),
            net_r=_round(_safe_float(row, "net_r", 0.0), 8),
            exit_reason=str(row.get("exit_reason", "UNKNOWN")),
            regime_label=str(row.get("regime_label", "UNKNOWN")),
            trend_side=str(row.get("trend_side", "UNKNOWN")),
            range_position=_round(_safe_float(row, "range_position", 0.0), 8),
            atr_pct=_round(_safe_float(row, "atr_pct", 0.0), 8),
            adx_14=_round(_safe_float(row, "adx_14", 0.0), 8),
            rsi_14=_round(_safe_float(row, "rsi_14", 0.0), 8),
            volume_ratio_20=_round(_safe_float(row, "volume_ratio_20", 0.0), 8),
            four_hour_alignment=str(row.get("four_hour_alignment", "UNKNOWN")),
            cost_r_estimate=_round(_safe_float(row, "cost_r_estimate", 0.0), 8),
            funding_rate_8h=_round(_safe_float(row, "funding_rate_8h", 0.0), 10),
            funding_zscore_30=_round(_safe_float(row, "funding_zscore_30", 0.0), 8),
            funding_extreme_flag=str(row.get("funding_extreme_flag", "NEUTRAL")),
            oi_change_pct_1h=_round(_safe_float(row, "oi_change_pct_1h", 0.0), 8),
            oi_zscore_30=_round(_safe_float(row, "oi_zscore_30", 0.0), 8),
            oi_price_divergence=str(row.get("oi_price_divergence", "UNKNOWN")),
            ls_ratio=_round(_safe_float(row, "ls_ratio", 0.0), 8),
            ls_crowded_long=_safe_bool(row, "ls_crowded_long", False),
            ls_crowded_short=_safe_bool(row, "ls_crowded_short", False),
            taker_buy_ratio=_round(_safe_float(row, "taker_buy_ratio", 0.0), 8),
            aggressive_buy_flag=_safe_bool(row, "aggressive_buy_flag", False),
            aggressive_sell_flag=_safe_bool(row, "aggressive_sell_flag", False),
            all_derivatives_available=_safe_bool(row, "all_derivatives_available", False),
        ))
    return samples


def validate_source_contract(report: Dict[str, Any], samples: Sequence[DirectionalSample]) -> Tuple[bool, List[str], List[str]]:
    blockers: List[str] = []
    warnings: List[str] = []
    if not report:
        blockers.append("SOURCE_R54_1_REPORT_NOT_LOADED")
    if not bool(report.get("derivative_attribution_contract_passed", False)):
        blockers.append("SOURCE_R54_1_ATTRIBUTION_CONTRACT_NOT_PASSED")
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


def _ls_state(s: DirectionalSample) -> str:
    if s.ls_crowded_long:
        return "CROWDED_LONG"
    if s.ls_crowded_short:
        return "CROWDED_SHORT"
    return "BALANCED"


def _taker_state(s: DirectionalSample) -> str:
    if s.aggressive_buy_flag:
        return "AGGRESSIVE_BUY"
    if s.aggressive_sell_flag:
        return "AGGRESSIVE_SELL"
    return "BALANCED"


def _contrarian_setup(s: DirectionalSample) -> str:
    if s.direction == "SHORT" and (s.funding_extreme_flag == "CROWDED_LONG" or s.ls_crowded_long or s.aggressive_buy_flag):
        return "SHORT_CROWDED_LONG_REVERSAL"
    if s.direction == "LONG" and (s.funding_extreme_flag == "CROWDED_SHORT" or s.ls_crowded_short or s.aggressive_sell_flag):
        return "LONG_CROWDED_SHORT_REVERSAL"
    return "NO_DERIVATIVE_CROWDING_REVERSAL"


def _trend_direction_match(s: DirectionalSample) -> str:
    if s.direction == "LONG" and str(s.regime_label).upper().find("BULL") >= 0:
        return "MATCH"
    if s.direction == "SHORT" and str(s.regime_label).upper().find("BEAR") >= 0:
        return "MATCH"
    return "NO_MATCH"


def condition_values(s: DirectionalSample) -> List[Tuple[str, str]]:
    funding_bucket = _signed_bucket(s.funding_zscore_30, -1.0, 1.0)
    oi_bucket = _signed_bucket(s.oi_zscore_30, -1.0, 1.0)
    oi_change_bucket = _signed_bucket(s.oi_change_pct_1h, -0.005, 0.005)
    adx_bucket = _bucket(s.adx_14, [20, 30], ["ADX_LT_20", "ADX_20_30", "ADX_GE_30"])
    cost_bucket = _bucket(s.cost_r_estimate, [0.25, 0.50], ["COST_LT_0_25R", "COST_0_25_0_50R", "COST_GE_0_50R"])
    rsi_bucket = _bucket(s.rsi_14, [35, 45, 55, 65], ["RSI_LT_35", "RSI_35_45", "RSI_45_55", "RSI_55_65", "RSI_GE_65"])
    volume_bucket = _bucket(s.volume_ratio_20, [0.8, 1.0, 1.2, 1.5], ["VOL_LT_0_8", "VOL_0_8_1_0", "VOL_1_0_1_2", "VOL_1_2_1_5", "VOL_GE_1_5"])
    contrarian = _contrarian_setup(s)
    ls_state = _ls_state(s)
    taker_state = _taker_state(s)
    return [
        ("direction", s.direction),
        ("symbol", s.symbol),
        ("regime", s.regime_label),
        ("direction_x_regime", f"{s.direction}|{s.regime_label}"),
        ("trend_direction_match", _trend_direction_match(s)),
        ("funding_extreme_flag", s.funding_extreme_flag),
        ("funding_zscore_bucket", funding_bucket),
        ("oi_zscore_bucket", oi_bucket),
        ("oi_change_bucket", oi_change_bucket),
        ("oi_price_divergence", s.oi_price_divergence),
        ("ls_crowding_state", ls_state),
        ("taker_pressure_state", taker_state),
        ("derivative_contrarian_setup", contrarian),
        ("funding_x_oi_divergence", f"{s.funding_extreme_flag}|{s.oi_price_divergence}"),
        ("ls_x_taker_pressure", f"{ls_state}|{taker_state}"),
        ("direction_x_funding", f"{s.direction}|{s.funding_extreme_flag}"),
        ("direction_x_ls", f"{s.direction}|{ls_state}"),
        ("direction_x_taker", f"{s.direction}|{taker_state}"),
        ("direction_x_contrarian", f"{s.direction}|{contrarian}"),
        ("adx_x_derivative_crowding", f"{adx_bucket}|{contrarian}"),
        ("cost_x_derivative_crowding", f"{cost_bucket}|{contrarian}"),
        ("adx_bucket", adx_bucket),
        ("cost_r_bucket", cost_bucket),
        ("rsi_bucket", rsi_bucket),
        ("volume_ratio_bucket", volume_bucket),
        ("mtf_alignment", s.four_hour_alignment),
        ("adx_x_volume", f"{adx_bucket}|{volume_bucket}"),
        ("rsi_x_derivative_crowding", f"{rsi_bucket}|{contrarian}"),
        ("mtf_x_derivative_crowding", f"{s.four_hour_alignment}|{contrarian}"),
        ("all_derivatives_available", str(bool(s.all_derivatives_available))),
    ]


def _summarize_samples(samples: Sequence[DirectionalSample]) -> Dict[str, Any]:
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
    return {
        "sample_count": count,
        "positive_count": positives,
        "negative_count": negatives,
        "neutral_count": neutrals,
        "win_rate": _round(_safe_div(positives, count), 8),
        "average_gross_r": _round(_safe_div(sum(gross_vals), count), 8),
        "average_net_r": _round(_safe_div(sum(net_vals), count), 8),
        "median_net_r": _round(_median(net_vals), 8),
        "profit_factor_net": _round(_safe_div(pos_sum, neg_sum, 0.0), 8),
        "average_cost_r": _round(_safe_div(sum(s.cost_r_estimate for s in samples), count), 8),
        "symbol_count": len(symbols),
        "top_symbol": top_symbol,
        "top_symbol_share": _round(_safe_div(max(symbols.values()) if symbols else 0, count), 8),
    }


def discover_train_condition_seeds(train_samples: Sequence[DirectionalSample]) -> List[TrainDerivativeConditionSeed]:
    groups: Dict[Tuple[str, str, str], List[DirectionalSample]] = {}
    for s in train_samples:
        if not s.all_derivatives_available:
            continue
        for family, value in condition_values(s):
            # Direction is always explicit in the key, even for direction-neutral features.
            groups.setdefault((family, value, s.direction), []).append(s)

    rows: List[TrainDerivativeConditionSeed] = []
    seed_index = 1
    for (family, value, direction), group in groups.items():
        if len(group) < MIN_SEED_TRAIN_SAMPLES:
            continue
        summary = _summarize_samples(group)
        viable = (
            summary["sample_count"] >= MIN_SEED_TRAIN_SAMPLES
            and summary["win_rate"] >= MIN_CANDIDATE_TRAIN_WIN_RATE
            and summary["average_net_r"] > MIN_CANDIDATE_TRAIN_AVG_NET_R
            and summary["profit_factor_net"] >= MIN_CANDIDATE_TRAIN_PROFIT_FACTOR
        )
        notes = "TRAIN_SEED_VIABLE" if viable else "TRAIN_SEED_DIAGNOSTIC_ONLY"
        rows.append(TrainDerivativeConditionSeed(
            seed_id=f"R54_2_SEED_{seed_index:04d}",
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
            notes=notes,
        ))
        seed_index += 1
    rows.sort(key=lambda r: (r.train_seed_viable, r.train_average_net_r, r.train_profit_factor_net, r.train_sample_count), reverse=True)
    return rows


RulePredicate = Callable[[DirectionalSample], bool]


def _matches_condition(s: DirectionalSample, family: str, value: str, direction: str) -> bool:
    if s.direction != direction:
        return False
    return any(f == family and v == value for f, v in condition_values(s))


def _fixed_rulebook_from_seeds(seeds: Sequence[TrainDerivativeConditionSeed]) -> List[Dict[str, Any]]:
    viable = [s for s in seeds if s.train_seed_viable]
    rules: List[Dict[str, Any]] = []

    # Data-discovered single-seed rules.
    for seed in viable[:8]:
        rules.append({
            "candidate_name": f"SEED_{seed.condition_family}_{seed.condition_value}_{seed.direction}",
            "candidate_type": "TRAIN_DISCOVERED_SINGLE_SEED",
            "rule_source": seed.seed_id,
            "rule_description": f"TRAIN-only seed: {seed.condition_family}={seed.condition_value}, direction={seed.direction}",
            "condition_family": seed.condition_family,
            "condition_value": seed.condition_value,
            "direction": seed.direction,
            "composite": "single_seed",
        })

    # Conservative pre-defined derivatives concepts. They are fixed and evaluated on TRAIN only.
    concept_rules = [
        {
            "candidate_name": "DERIVATIVE_CROWDING_REVERSAL_LONG",
            "candidate_type": "FIXED_DERIVATIVES_CONCEPT",
            "rule_source": "R54_2_FIXED_CONTRARIAN_CROWDING_CONCEPT",
            "rule_description": "LONG only when public derivatives show crowded-short/aggressive-sell reversal pressure.",
            "direction": "LONG",
            "composite": "long_crowded_short_reversal",
        },
        {
            "candidate_name": "DERIVATIVE_CROWDING_REVERSAL_SHORT",
            "candidate_type": "FIXED_DERIVATIVES_CONCEPT",
            "rule_source": "R54_2_FIXED_CONTRARIAN_CROWDING_CONCEPT",
            "rule_description": "SHORT only when public derivatives show crowded-long/aggressive-buy reversal pressure.",
            "direction": "SHORT",
            "composite": "short_crowded_long_reversal",
        },
        {
            "candidate_name": "LOW_COST_DERIVATIVE_CROWDING_REVERSAL",
            "candidate_type": "FIXED_DERIVATIVES_CONCEPT",
            "rule_source": "R54_2_FIXED_LOW_COST_CROWDING_CONCEPT",
            "rule_description": "Contrarian derivative crowding setup with cost_r_estimate < 0.35R.",
            "direction": "ANY",
            "composite": "low_cost_derivative_crowding",
        },
        {
            "candidate_name": "MTF_ALIGNED_DERIVATIVE_EXHAUSTION",
            "candidate_type": "FIXED_DERIVATIVES_CONCEPT",
            "rule_source": "R54_2_FIXED_MTF_DERIVATIVE_EXHAUSTION_CONCEPT",
            "rule_description": "Derivative crowding reversal with supportive or non-conflicting 4h alignment and ADX >= 20.",
            "direction": "ANY",
            "composite": "mtf_aligned_derivative_exhaustion",
        },
    ]
    rules.extend(concept_rules)
    return rules[:MAX_RULEBOOK_CANDIDATES]


def _rule_matches(rule: Dict[str, Any], s: DirectionalSample) -> bool:
    comp = str(rule.get("composite", ""))
    if comp == "single_seed":
        return _matches_condition(s, str(rule["condition_family"]), str(rule["condition_value"]), str(rule["direction"]))
    if comp == "long_crowded_short_reversal":
        return s.direction == "LONG" and _contrarian_setup(s) == "LONG_CROWDED_SHORT_REVERSAL"
    if comp == "short_crowded_long_reversal":
        return s.direction == "SHORT" and _contrarian_setup(s) == "SHORT_CROWDED_LONG_REVERSAL"
    if comp == "low_cost_derivative_crowding":
        return _contrarian_setup(s) != "NO_DERIVATIVE_CROWDING_REVERSAL" and s.cost_r_estimate < 0.35
    if comp == "mtf_aligned_derivative_exhaustion":
        if _contrarian_setup(s) == "NO_DERIVATIVE_CROWDING_REVERSAL" or s.adx_14 < 20:
            return False
        align = str(s.four_hour_alignment).upper()
        if s.direction == "LONG":
            return "BEAR" not in align
        if s.direction == "SHORT":
            return "BULL" not in align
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


def construct_candidates(train_samples: Sequence[DirectionalSample], seeds: Sequence[TrainDerivativeConditionSeed]) -> Tuple[List[FixedDerivativeCandidate], List[Dict[str, Any]], List[TrainCandidateSampleRow]]:
    rulebook = _fixed_rulebook_from_seeds(seeds)
    candidates: List[FixedDerivativeCandidate] = []
    sample_rows: List[TrainCandidateSampleRow] = []
    for idx, rule in enumerate(rulebook, start=1):
        candidate_id = f"R54_2_CANDIDATE_{idx:02d}_{str(rule['candidate_name']).upper()}"[:96]
        matched = [s for s in train_samples if _rule_matches(rule, s)]
        summary = _summarize_samples(matched)
        reasons = _candidate_rejection_reasons(summary)
        eligible = not reasons
        candidates.append(FixedDerivativeCandidate(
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
        # Keep a bounded sample audit trail per candidate to avoid huge output.
        for s in matched[:2_000]:
            sample_rows.append(TrainCandidateSampleRow(
                candidate_id=candidate_id,
                symbol=s.symbol,
                sample_time=s.sample_time,
                open_time_ms=s.open_time_ms,
                direction=s.direction,
                label=s.label,
                net_r=s.net_r,
                gross_r=s.gross_r,
                regime_label=s.regime_label,
                funding_extreme_flag=s.funding_extreme_flag,
                oi_price_divergence=s.oi_price_divergence,
                ls_ratio=s.ls_ratio,
                taker_buy_ratio=s.taker_buy_ratio,
                cost_r_estimate=s.cost_r_estimate,
            ))
    candidates.sort(key=lambda c: (c.oos_review_eligible, c.train_average_net_r, c.train_profit_factor_net, c.train_win_rate, c.train_sample_count), reverse=True)
    return candidates, rulebook, sample_rows


def run_public_derivatives_fixed_signal_construction(
    source_dir: str | Path = DEFAULT_SOURCE_DIR,
    output_dir: str | Path = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
) -> R54_2_Report:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    report_loaded = False
    source_report: Dict[str, Any] = {}
    samples_loaded = False
    raw_rows: List[Dict[str, str]] = []
    samples: List[DirectionalSample] = []
    blockers: List[str] = []
    warnings: List[str] = []

    try:
        source_report = load_source_report(source_dir)
        report_loaded = True
    except Exception as exc:
        blockers.append("SOURCE_R54_1_REPORT_NOT_LOADED")
        warnings.append(str(exc))

    try:
        raw_rows = load_directional_sample_rows(source_dir)
        samples = parse_samples(raw_rows)
        samples_loaded = True
    except Exception as exc:
        blockers.append("SOURCE_DIRECTIONAL_SAMPLES_NOT_LOADED")
        warnings.append(str(exc))

    ok, src_blockers, src_warnings = validate_source_contract(source_report, samples)
    blockers.extend(src_blockers)
    warnings.extend(src_warnings)

    train_samples = [s for s in samples if s.split == "TRAIN"]
    holdout_samples = [s for s in samples if s.split == "HOLDOUT"]
    if progress:
        print(f"r54_2_progress=source_directional_samples:{len(samples)}")
        print(f"r54_2_progress=train_samples_used:{len(train_samples)}")
        print(f"r54_2_progress=holdout_samples_ignored:{len(holdout_samples)}")

    seeds: List[TrainDerivativeConditionSeed] = []
    candidates: List[FixedDerivativeCandidate] = []
    rulebook: List[Dict[str, Any]] = []
    candidate_samples: List[TrainCandidateSampleRow] = []
    if not blockers:
        seeds = discover_train_condition_seeds(train_samples)
        candidates, rulebook, candidate_samples = construct_candidates(train_samples, seeds)
        if progress:
            print(f"r54_2_progress=train_condition_seeds:{len(seeds)}")
            print(f"r54_2_progress=viable_train_condition_seeds:{sum(1 for s in seeds if s.train_seed_viable)}")
            print(f"r54_2_progress=candidate_rows:{len(candidates)}")
            print(f"r54_2_progress=oos_review_eligible_candidates:{sum(1 for c in candidates if c.oos_review_eligible)}")

    eligible_count = sum(1 for c in candidates if c.oos_review_eligible)
    viable_seed_count = sum(1 for s in seeds if s.train_seed_viable)
    if not blockers and not candidates:
        blockers.append("NO_PUBLIC_DERIVATIVES_CANDIDATES_CONSTRUCTED")
    if not blockers and eligible_count <= 0:
        blockers.append("NO_TRAIN_ONLY_PUBLIC_DERIVATIVES_CANDIDATE_ELIGIBLE_FOR_OOS_REVIEW")
    if not blockers and viable_seed_count <= 0:
        blockers.append("NO_VIABLE_TRAIN_DERIVATIVE_CONDITION_SEEDS")

    candidate_contract_passed = not blockers and eligible_count > 0
    if candidate_contract_passed:
        decision = "PUBLIC_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_READY_FOR_OOS_VALIDATION_NO_ACTIVATION"
        next_step = "R54_3_PUBLIC_DERIVATIVES_WALK_FORWARD_OOS_VALIDATION_NO_ACTIVATION"
    elif "NO_TRAIN_ONLY_PUBLIC_DERIVATIVES_CANDIDATE_ELIGIBLE_FOR_OOS_REVIEW" in blockers or "NO_VIABLE_TRAIN_DERIVATIVE_CONDITION_SEEDS" in blockers:
        decision = "PUBLIC_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_HELD_TRAIN_CANDIDATE_NOT_READY_NO_ACTIVATION"
        next_step = "R54_2A_PUBLIC_DERIVATIVES_SIGNAL_FEATURE_REBUILD_TRAIN_ONLY_REPAIR_NO_ACTIVATION"
    else:
        decision = "PUBLIC_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_HELD_SOURCE_OR_CONTRACT_REVIEW_REQUIRED_NO_ACTIVATION"
        next_step = "R54_2_SOURCE_CONTRACT_REVIEW_NO_ACTIVATION"

    candidates_path = out / "r54_2_public_derivatives_fixed_signal_candidates.csv"
    seeds_path = out / "r54_2_train_derivative_condition_seeds.csv"
    sample_path = out / "r54_2_train_candidate_samples.csv"
    rulebook_path = out / "r54_2_candidate_rulebook.json"
    report_path = out / "r54_2_public_derivatives_fixed_signal_construction_report.json"

    _write_dataclass_csv(candidates_path, candidates)
    _write_dataclass_csv(seeds_path, seeds)
    _write_dataclass_csv(sample_path, candidate_samples)
    rulebook_path.write_text(json.dumps({
        "version": VERSION,
        "step_name": STEP_NAME,
        "rulebook_is_train_only": True,
        "holdout_used_for_candidate_selection": False,
        "candidate_rules": rulebook,
        "candidate_gates": {
            "min_candidate_train_samples": MIN_CANDIDATE_TRAIN_SAMPLES,
            "min_candidate_train_win_rate": MIN_CANDIDATE_TRAIN_WIN_RATE,
            "min_candidate_train_average_net_r": MIN_CANDIDATE_TRAIN_AVG_NET_R,
            "min_candidate_train_profit_factor": MIN_CANDIDATE_TRAIN_PROFIT_FACTOR,
            "min_candidate_symbol_count": MIN_CANDIDATE_SYMBOL_COUNT,
            "max_candidate_top_symbol_share": MAX_CANDIDATE_TOP_SYMBOL_SHARE,
        },
        "forbidden_boundaries": FORBIDDEN_BOUNDARIES,
    }, indent=2, sort_keys=True), encoding="utf-8")

    best = candidates[0] if candidates else None
    report = R54_2_Report(
        r54_2_status="PUBLIC_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_COMPLETED",
        r54_2_decision=decision,
        version=VERSION,
        step_name=STEP_NAME,
        source_r54_1_report_loaded=report_loaded,
        source_r54_1_decision=str(source_report.get("r54_1_decision", "")),
        source_r54_1_derivative_attribution_contract_passed=bool(source_report.get("derivative_attribution_contract_passed", False)),
        source_directional_samples_loaded=samples_loaded,
        source_directional_sample_count=len(samples),
        train_sample_count=len(train_samples),
        holdout_sample_count_ignored=len(holdout_samples),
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
        candidate_construction_contract_passed=candidate_contract_passed,
        recent_derivatives_window_mode=True,
        public_network_requests_executed=False,
        network_used=False,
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
        output_dir=str(out),
        report_path=str(report_path),
        candidate_path=str(candidates_path),
        rulebook_path=str(rulebook_path),
        train_condition_seed_path=str(seeds_path),
        train_candidate_sample_path=str(sample_path),
        real_credentials_loaded=False,
        api_key_required=False,
        api_key_used=False,
        private_endpoint_used=False,
        signed_request_used=False,
        account_endpoint_used=False,
        order_endpoint_used=False,
        withdrawal_endpoint_used=False,
        sizing_modified=False,
        xgb_retrained=False,
    )
    report_path.write_text(json.dumps(asdict(report), indent=2, sort_keys=True), encoding="utf-8")
    if progress:
        print(f"r54_2_status={report.r54_2_status}")
        print(f"r54_2_decision={report.r54_2_decision}")
        print(f"version={report.version}")
        print(f"source_r54_1_report_loaded={report.source_r54_1_report_loaded}")
        print(f"source_r54_1_derivative_attribution_contract_passed={report.source_r54_1_derivative_attribution_contract_passed}")
        print(f"source_directional_sample_count={report.source_directional_sample_count}")
        print(f"train_sample_count={report.train_sample_count}")
        print(f"holdout_sample_count_ignored={report.holdout_sample_count_ignored}")
        print(f"train_only_candidate_construction_used={report.train_only_candidate_construction_used}")
        print(f"holdout_metrics_calculated={report.holdout_metrics_calculated}")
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
    return report


def run_default_public_derivatives_fixed_signal_construction(**kwargs: Any) -> R54_2_Report:
    return run_public_derivatives_fixed_signal_construction(**kwargs)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--source-dir", default=str(DEFAULT_SOURCE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    run_public_derivatives_fixed_signal_construction(
        source_dir=args.source_dir,
        output_dir=args.output_dir,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
