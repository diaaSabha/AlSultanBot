
"""
AlSultanBot r54.3 - Public Derivatives Walk-Forward OOS Validation / No Activation.

Purpose:
    Validate the fixed public-derivatives signal candidates produced by r54.2 on
    the reserved HOLDOUT rows only. Candidate rules are loaded from the r54.2
    rulebook and are not modified, expanded, tuned, or selected using OOS data.

Scope:
    - Input: r54.1 directional samples + r54.2 fixed candidate rulebook/candidates.
    - Uses only r54.2 oos_review_eligible candidates by default.
    - No public network calls.
    - No paper start, runtime publish, real orders, sizing changes, or live trading.
    - No information bars and no r50/r51 price-extension path.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple
import argparse
import csv
import json
import math

VERSION = "0.45.7.54-r54.3"
STEP_NAME = "Public Derivatives Walk-Forward OOS Validation / No Activation"
SOURCE_R54_1_DIR = Path("memory/public_derivatives_feature_attribution_r54_1")
SOURCE_R54_2_DIR = Path("memory/public_derivatives_fixed_signal_construction_r54_2")
DEFAULT_OUTPUT_DIR = Path("memory/public_derivatives_walk_forward_oos_validation_r54_3")

MIN_SOURCE_DIRECTIONAL_SAMPLES = 12_000
MIN_RESERVED_HOLDOUT_SAMPLES = 3_000
MIN_ELIGIBLE_TRAIN_CANDIDATES = 1
MIN_OOS_CANDIDATE_SAMPLES = 120
MIN_OOS_WIN_RATE = 0.50
MIN_OOS_AVG_NET_R = 0.0
MIN_OOS_PROFIT_FACTOR = 1.05
MIN_OOS_SYMBOL_COUNT = 3
MAX_OOS_TOP_SYMBOL_SHARE = 0.45
MIN_HOLDOUT_WINDOW_COUNT = 3
MIN_HOLDOUT_WINDOWS_PASSED = 2
MAX_CANDIDATES_TO_VALIDATE = 5

FORBIDDEN_BOUNDARIES: Dict[str, Any] = {
    "oos_validation_used": True,
    "walk_forward_validation_used": True,
    "reserved_holdout_only": True,
    "candidate_rules_loaded_from_r54_2": True,
    "candidate_rules_modified": False,
    "candidate_selection_on_oos": False,
    "parameter_tuning_on_oos": False,
    "train_rows_used_for_oos_metrics": False,
    "public_network_requests_executed": False,
    "network_used": False,
    "requested_interval": "1h",
    "recent_derivatives_window_mode": True,
    "information_bars_used": False,
    "price_extension_signal_used": False,
    "r50_r51_signal_used": False,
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
class OOSCandidateMetric:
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
class OOSWindowMetric:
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
class OOSCandidateSampleRow:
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
    holdout_window_index: int


@dataclass(frozen=True)
class R54_3_Report:
    r54_3_status: str
    r54_3_decision: str
    version: str
    step_name: str
    source_r54_1_report_loaded: bool
    source_r54_1_derivative_attribution_contract_passed: bool
    source_r54_2_report_loaded: bool
    source_r54_2_candidate_construction_contract_passed: bool
    source_directional_samples_loaded: bool
    source_directional_sample_count: int
    train_sample_count_ignored: int
    holdout_sample_count_used: int
    source_candidate_count: int
    eligible_candidate_count_from_r54_2: int
    validated_candidate_count: int
    oos_validation_passed_candidate_count: int
    best_oos_candidate_id: str
    best_oos_candidate_win_rate: float
    best_oos_candidate_average_net_r: float
    best_oos_candidate_profit_factor_net: float
    holdout_window_count: int
    minimum_oos_candidate_samples: int
    minimum_oos_win_rate: float
    minimum_oos_average_net_r: float
    minimum_oos_profit_factor: float
    minimum_holdout_windows_passed: int
    oos_validation_contract_passed: bool
    reserved_holdout_only: bool
    candidate_rules_loaded_from_r54_2: bool
    candidate_rules_modified: bool
    candidate_selection_on_oos: bool
    parameter_tuning_on_oos: bool
    train_rows_used_for_oos_metrics: bool
    public_network_requests_executed: bool
    network_used: bool
    recent_derivatives_window_mode: bool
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


def load_source_r54_1_report(source_dir: str | Path = SOURCE_R54_1_DIR) -> Dict[str, Any]:
    return _read_json(Path(source_dir) / "r54_1_public_derivatives_feature_attribution_report.json")


def load_source_r54_2_report(source_dir: str | Path = SOURCE_R54_2_DIR) -> Dict[str, Any]:
    return _read_json(Path(source_dir) / "r54_2_public_derivatives_fixed_signal_construction_report.json")


def load_directional_sample_rows(source_dir: str | Path = SOURCE_R54_1_DIR) -> List[Dict[str, str]]:
    return _read_csv_dicts(Path(source_dir) / "r54_1_derivatives_directional_samples.csv")


def load_candidate_rows(source_dir: str | Path = SOURCE_R54_2_DIR) -> List[Dict[str, str]]:
    return _read_csv_dicts(Path(source_dir) / "r54_2_public_derivatives_fixed_signal_candidates.csv")


def load_rulebook(source_dir: str | Path = SOURCE_R54_2_DIR) -> Dict[str, Any]:
    return _read_json(Path(source_dir) / "r54_2_candidate_rulebook.json")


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


def _matches_condition(s: DirectionalSample, family: str, value: str, direction: str) -> bool:
    if s.direction != direction:
        return False
    return any(f == family and v == value for f, v in condition_values(s))


def _rule_matches(rule: Dict[str, Any], s: DirectionalSample) -> bool:
    comp = str(rule.get("composite", ""))
    if comp == "single_seed":
        return _matches_condition(s, str(rule.get("condition_family", "")), str(rule.get("condition_value", "")), str(rule.get("direction", "")))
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


def _holdout_window_index(sample: DirectionalSample, holdout_sorted: Sequence[DirectionalSample], window_count: int = MIN_HOLDOUT_WINDOW_COUNT) -> int:
    if not holdout_sorted:
        return 1
    # Use rank-based windows to avoid assuming perfectly equal timestamps across symbols.
    positions = {id(s): i for i, s in enumerate(holdout_sorted)}
    rank = positions.get(id(sample), 0)
    n = len(holdout_sorted)
    return min(window_count, int(rank * window_count / max(1, n)) + 1)


def _split_windows(matched: Sequence[DirectionalSample], window_count: int = MIN_HOLDOUT_WINDOW_COUNT) -> List[List[DirectionalSample]]:
    ordered = sorted(matched, key=lambda s: (s.open_time_ms, s.symbol, s.direction))
    windows: List[List[DirectionalSample]] = [[] for _ in range(window_count)]
    for idx, s in enumerate(ordered):
        w = min(window_count - 1, int(idx * window_count / max(1, len(ordered))))
        windows[w].append(s)
    return windows


def _window_rejections(summary: Dict[str, Any]) -> List[str]:
    reasons: List[str] = []
    # Window sample threshold is softer because the candidate already passed total OOS sample gate.
    if summary["sample_count"] < max(20, MIN_OOS_CANDIDATE_SAMPLES // (MIN_HOLDOUT_WINDOW_COUNT * 2)):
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
    r54_1_report: Dict[str, Any],
    r54_2_report: Dict[str, Any],
    samples: Sequence[DirectionalSample],
    candidate_rows: Sequence[Dict[str, str]],
    rulebook: Dict[str, Any],
) -> Tuple[bool, List[str], List[str]]:
    blockers: List[str] = []
    warnings: List[str] = []
    if not bool(r54_1_report.get("derivative_attribution_contract_passed", False)):
        blockers.append("SOURCE_R54_1_ATTRIBUTION_CONTRACT_NOT_PASSED")
    if not bool(r54_2_report.get("candidate_construction_contract_passed", False)):
        blockers.append("SOURCE_R54_2_CANDIDATE_CONSTRUCTION_CONTRACT_NOT_PASSED")
    if len(samples) < MIN_SOURCE_DIRECTIONAL_SAMPLES:
        blockers.append("SOURCE_DIRECTIONAL_SAMPLE_COUNT_BELOW_MINIMUM")
    holdout_count = sum(1 for s in samples if s.split == "HOLDOUT")
    if holdout_count < MIN_RESERVED_HOLDOUT_SAMPLES:
        blockers.append("RESERVED_HOLDOUT_SAMPLE_COUNT_BELOW_MINIMUM")
    eligible = _candidate_rows_by_eligibility(candidate_rows)
    if len(eligible) < MIN_ELIGIBLE_TRAIN_CANDIDATES:
        blockers.append("NO_R54_2_ELIGIBLE_TRAIN_CANDIDATES_TO_VALIDATE")
    if not rulebook.get("candidate_rules"):
        blockers.append("R54_2_RULEBOOK_EMPTY")
    if bool(rulebook.get("holdout_used_for_candidate_selection", False)):
        blockers.append("SOURCE_R54_2_RULEBOOK_USED_HOLDOUT_FOR_SELECTION")
    if any(s.interval not in ("1h", "") for s in samples):
        blockers.append("SOURCE_INTERVAL_NOT_1H")
    if any(s.split not in {"TRAIN", "HOLDOUT"} for s in samples):
        warnings.append("UNEXPECTED_SPLIT_VALUES_PRESENT")
    return not blockers, blockers, warnings


def evaluate_oos_candidates(
    samples: Sequence[DirectionalSample],
    candidate_rows: Sequence[Dict[str, str]],
    rulebook: Dict[str, Any],
) -> Tuple[List[OOSCandidateMetric], List[OOSWindowMetric], List[OOSCandidateSampleRow]]:
    holdout_samples = [s for s in samples if s.split == "HOLDOUT" and s.all_derivatives_available]
    eligible_candidates = _candidate_rows_by_eligibility(candidate_rows)
    rules_by_name = _rule_lookup(rulebook)
    metrics: List[OOSCandidateMetric] = []
    window_rows: List[OOSWindowMetric] = []
    sample_rows: List[OOSCandidateSampleRow] = []

    for row in eligible_candidates:
        candidate_id = str(row.get("candidate_id", ""))
        candidate_name = str(row.get("candidate_name", ""))
        rule = rules_by_name.get(candidate_name)
        if not rule:
            summary = _summarize_samples([])
            reasons = ["R54_2_RULE_NOT_FOUND_FOR_CANDIDATE"]
            metrics.append(OOSCandidateMetric(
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
                rejection_reasons="|".join(reasons),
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
            window_rows.append(OOSWindowMetric(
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
        metrics.append(OOSCandidateMetric(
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
            holdout_window_count=len(windows),
            holdout_windows_passed=passed_windows,
            holdout_window_pass_rate=_round(_safe_div(passed_windows, len(windows)), 8),
            oos_validation_passed=bool(passed),
            rejection_reasons="|".join(reasons),
        ))
        for s in matched[:3_000]:
            # derive rank-based window index from the matched windows for audit readability
            w_index = 1
            for idx, ws in enumerate(windows, start=1):
                if any(id(s) == id(x) for x in ws):
                    w_index = idx
                    break
            sample_rows.append(OOSCandidateSampleRow(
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
                holdout_window_index=w_index,
            ))
    metrics.sort(key=lambda c: (c.oos_validation_passed, c.oos_average_net_r, c.oos_profit_factor_net, c.oos_win_rate, c.oos_sample_count), reverse=True)
    return metrics, window_rows, sample_rows


def run_public_derivatives_walk_forward_oos_validation(
    r54_1_source_dir: str | Path = SOURCE_R54_1_DIR,
    r54_2_source_dir: str | Path = SOURCE_R54_2_DIR,
    output_dir: str | Path = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
) -> R54_3_Report:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    blockers: List[str] = []
    warnings: List[str] = []
    r54_1_report: Dict[str, Any] = {}
    r54_2_report: Dict[str, Any] = {}
    samples: List[DirectionalSample] = []
    candidate_rows: List[Dict[str, str]] = []
    rulebook: Dict[str, Any] = {}
    r54_1_loaded = False
    r54_2_loaded = False
    samples_loaded = False

    try:
        r54_1_report = load_source_r54_1_report(r54_1_source_dir)
        r54_1_loaded = True
    except Exception as exc:
        blockers.append("SOURCE_R54_1_REPORT_NOT_LOADED")
        warnings.append(str(exc))
    try:
        r54_2_report = load_source_r54_2_report(r54_2_source_dir)
        r54_2_loaded = True
    except Exception as exc:
        blockers.append("SOURCE_R54_2_REPORT_NOT_LOADED")
        warnings.append(str(exc))
    try:
        samples = parse_samples(load_directional_sample_rows(r54_1_source_dir))
        samples_loaded = True
    except Exception as exc:
        blockers.append("SOURCE_DIRECTIONAL_SAMPLES_NOT_LOADED")
        warnings.append(str(exc))
    try:
        candidate_rows = load_candidate_rows(r54_2_source_dir)
    except Exception as exc:
        blockers.append("SOURCE_R54_2_CANDIDATES_NOT_LOADED")
        warnings.append(str(exc))
    try:
        rulebook = load_rulebook(r54_2_source_dir)
    except Exception as exc:
        blockers.append("SOURCE_R54_2_RULEBOOK_NOT_LOADED")
        warnings.append(str(exc))

    ok, src_blockers, src_warnings = validate_source_contract(r54_1_report, r54_2_report, samples, candidate_rows, rulebook)
    blockers.extend(src_blockers)
    warnings.extend(src_warnings)

    train_samples = [s for s in samples if s.split == "TRAIN"]
    holdout_samples = [s for s in samples if s.split == "HOLDOUT"]
    eligible_candidates = _candidate_rows_by_eligibility(candidate_rows)
    if progress:
        print(f"r54_3_progress=source_directional_samples:{len(samples)}")
        print(f"r54_3_progress=train_samples_ignored:{len(train_samples)}")
        print(f"r54_3_progress=holdout_samples_used:{len(holdout_samples)}")
        print(f"r54_3_progress=eligible_candidates_from_r54_2:{len(eligible_candidates)}")

    oos_metrics: List[OOSCandidateMetric] = []
    window_metrics: List[OOSWindowMetric] = []
    sample_rows: List[OOSCandidateSampleRow] = []
    if not blockers:
        oos_metrics, window_metrics, sample_rows = evaluate_oos_candidates(samples, candidate_rows, rulebook)
        if progress:
            print(f"r54_3_progress=validated_candidates:{len(oos_metrics)}")
            print(f"r54_3_progress=oos_validation_passed_candidates:{sum(1 for m in oos_metrics if m.oos_validation_passed)}")

    passed_count = sum(1 for m in oos_metrics if m.oos_validation_passed)
    if not blockers and not oos_metrics:
        blockers.append("NO_OOS_CANDIDATE_METRICS_CREATED")
    if not blockers and passed_count <= 0:
        blockers.append("NO_PUBLIC_DERIVATIVES_CANDIDATE_PASSED_OOS_VALIDATION")

    contract_passed = not blockers and passed_count > 0
    if contract_passed:
        decision = "PUBLIC_DERIVATIVES_WALK_FORWARD_OOS_VALIDATION_READY_FOR_ACCEPTANCE_REVIEW_NO_ACTIVATION"
        next_step = "R54_4_PUBLIC_DERIVATIVES_ACCEPTANCE_GATE_REVIEW_NO_ACTIVATION"
    elif "NO_PUBLIC_DERIVATIVES_CANDIDATE_PASSED_OOS_VALIDATION" in blockers:
        decision = "PUBLIC_DERIVATIVES_WALK_FORWARD_OOS_VALIDATION_HELD_CANDIDATE_FAILED_OOS_NO_ACTIVATION"
        next_step = "R54_2A_PUBLIC_DERIVATIVES_SIGNAL_FEATURE_REBUILD_TRAIN_ONLY_REPAIR_NO_ACTIVATION"
    else:
        decision = "PUBLIC_DERIVATIVES_WALK_FORWARD_OOS_VALIDATION_HELD_SOURCE_OR_CONTRACT_REVIEW_REQUIRED_NO_ACTIVATION"
        next_step = "R54_3_SOURCE_CONTRACT_REVIEW_NO_ACTIVATION"

    metrics_path = out / "r54_3_oos_candidate_metrics.csv"
    windows_path = out / "r54_3_oos_window_metrics.csv"
    samples_path = out / "r54_3_oos_candidate_samples.csv"
    manifest_path = out / "r54_3_validation_manifest.json"
    report_path = out / "r54_3_public_derivatives_walk_forward_oos_validation_report.json"

    _write_dataclass_csv(metrics_path, oos_metrics)
    _write_dataclass_csv(windows_path, window_metrics)
    _write_dataclass_csv(samples_path, sample_rows)

    best = oos_metrics[0] if oos_metrics else None
    manifest = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "reserved_holdout_only": True,
        "candidate_rules_loaded_from_r54_2": True,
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
            "min_holdout_windows_passed": MIN_HOLDOUT_WINDOWS_PASSED,
        },
        "forbidden_boundaries": FORBIDDEN_BOUNDARIES,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")

    report = R54_3_Report(
        r54_3_status="PUBLIC_DERIVATIVES_WALK_FORWARD_OOS_VALIDATION_COMPLETED",
        r54_3_decision=decision,
        version=VERSION,
        step_name=STEP_NAME,
        source_r54_1_report_loaded=r54_1_loaded,
        source_r54_1_derivative_attribution_contract_passed=bool(r54_1_report.get("derivative_attribution_contract_passed", False)),
        source_r54_2_report_loaded=r54_2_loaded,
        source_r54_2_candidate_construction_contract_passed=bool(r54_2_report.get("candidate_construction_contract_passed", False)),
        source_directional_samples_loaded=samples_loaded,
        source_directional_sample_count=len(samples),
        train_sample_count_ignored=len(train_samples),
        holdout_sample_count_used=len(holdout_samples),
        source_candidate_count=len(candidate_rows),
        eligible_candidate_count_from_r54_2=len(eligible_candidates),
        validated_candidate_count=len(oos_metrics),
        oos_validation_passed_candidate_count=passed_count,
        best_oos_candidate_id=best.candidate_id if best else "",
        best_oos_candidate_win_rate=best.oos_win_rate if best else 0.0,
        best_oos_candidate_average_net_r=best.oos_average_net_r if best else 0.0,
        best_oos_candidate_profit_factor_net=best.oos_profit_factor_net if best else 0.0,
        holdout_window_count=MIN_HOLDOUT_WINDOW_COUNT,
        minimum_oos_candidate_samples=MIN_OOS_CANDIDATE_SAMPLES,
        minimum_oos_win_rate=MIN_OOS_WIN_RATE,
        minimum_oos_average_net_r=MIN_OOS_AVG_NET_R,
        minimum_oos_profit_factor=MIN_OOS_PROFIT_FACTOR,
        minimum_holdout_windows_passed=MIN_HOLDOUT_WINDOWS_PASSED,
        oos_validation_contract_passed=contract_passed,
        reserved_holdout_only=True,
        candidate_rules_loaded_from_r54_2=True,
        candidate_rules_modified=False,
        candidate_selection_on_oos=False,
        parameter_tuning_on_oos=False,
        train_rows_used_for_oos_metrics=False,
        public_network_requests_executed=False,
        network_used=False,
        recent_derivatives_window_mode=True,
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
        print(f"r54_3_status={report.r54_3_status}")
        print(f"r54_3_decision={report.r54_3_decision}")
        print(f"version={report.version}")
        print(f"source_r54_1_report_loaded={report.source_r54_1_report_loaded}")
        print(f"source_r54_1_derivative_attribution_contract_passed={report.source_r54_1_derivative_attribution_contract_passed}")
        print(f"source_r54_2_report_loaded={report.source_r54_2_report_loaded}")
        print(f"source_r54_2_candidate_construction_contract_passed={report.source_r54_2_candidate_construction_contract_passed}")
        print(f"source_directional_sample_count={report.source_directional_sample_count}")
        print(f"train_sample_count_ignored={report.train_sample_count_ignored}")
        print(f"holdout_sample_count_used={report.holdout_sample_count_used}")
        print(f"eligible_candidate_count_from_r54_2={report.eligible_candidate_count_from_r54_2}")
        print(f"validated_candidate_count={report.validated_candidate_count}")
        print(f"oos_validation_passed_candidate_count={report.oos_validation_passed_candidate_count}")
        print(f"best_oos_candidate_id={report.best_oos_candidate_id}")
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
            print("--- OOS CANDIDATE VALIDATION ---")
            for m in oos_metrics:
                print(f"{m.candidate_id}: samples={m.oos_sample_count} win_rate={m.oos_win_rate} avg_net={m.oos_average_net_r} pf={m.oos_profit_factor_net} windows={m.holdout_windows_passed}/{m.holdout_window_count} passed={m.oos_validation_passed} blockers={m.rejection_reasons}")
    return report


def run_default_public_derivatives_walk_forward_oos_validation(**kwargs: Any) -> R54_3_Report:
    return run_public_derivatives_walk_forward_oos_validation(**kwargs)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--r54-1-source-dir", default=str(SOURCE_R54_1_DIR))
    parser.add_argument("--r54-2-source-dir", default=str(SOURCE_R54_2_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    run_public_derivatives_walk_forward_oos_validation(
        r54_1_source_dir=args.r54_1_source_dir,
        r54_2_source_dir=args.r54_2_source_dir,
        output_dir=args.output_dir,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
