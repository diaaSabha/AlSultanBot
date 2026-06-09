
"""
AlSultanBot r53.1 - Label-First Feature Attribution / No Activation.

Purpose:
    Read the r53.0 1h public-kline label-first dataset and diagnose which
    feature conditions separate winning labels from losing labels. This step is
    attribution only. It does not select a strategy, tune final parameters,
    run a replay, start paper trading, publish runtime parameters, or create
    any order path.

Scope:
    - Input: r53.0 feature-label dataset only.
    - No public network calls.
    - No information bars.
    - No r50/r51 price-extension signal.
    - No paper/runtime activation.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple
import argparse
import csv
import json
import math

VERSION = "0.45.7.53-r53.1"
STEP_NAME = "Label-First Feature Attribution / 1h Public Klines / No Activation"
SOURCE_STEP_VERSION = "0.45.7.53-r53.0"
DEFAULT_SOURCE_DIR = "memory/label_first_signal_quality_rebuild_r53_0"
DEFAULT_OUTPUT_DIR = "memory/label_first_feature_attribution_r53_1"
DEFAULT_TRAIN_FRACTION = 0.70
MIN_TOTAL_DIRECTIONAL_SAMPLES = 50_000
MIN_GROUP_SAMPLES_DEFAULT = 250
MIN_HOLDOUT_GROUP_SAMPLES = 150
DIAGNOSTIC_MIN_PROFIT_FACTOR = 1.05
DIAGNOSTIC_MIN_AVG_NET_R = 0.0
DIAGNOSTIC_MIN_WIN_RATE = 0.50

FORBIDDEN_BOUNDARIES: Dict[str, Any] = {
    "attribution_only": True,
    "source_r53_0_dataset_required": True,
    "public_network_requests_executed": False,
    "network_used": False,
    "binance_public_klines_only_source": True,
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
    ema_gap_pct: float
    trend_side: str
    range_position: float
    range_width_pct: float
    momentum_3_pct: float
    momentum_12_pct: float
    atr_pct: float
    adx_14: float
    plus_di_14: float
    minus_di_14: float
    rsi_14: float
    volume_ratio_20: float
    quote_volume_ratio_20: float
    four_hour_alignment: str
    regime_label: str
    cost_r_estimate: float
    original_r48_reference_direction: str
    original_r48_reference_score: float


@dataclass(frozen=True)
class AttributionRow:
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
class TopDiagnosticConditionRow:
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
class R53_1_Report:
    r53_1_status: str
    r53_1_decision: str
    version: str
    step_name: str
    source_r53_0_report_loaded: bool
    source_r53_0_decision: str
    source_r53_0_dataset_contract_passed: bool
    source_r53_0_interval: str
    source_feature_dataset_loaded: bool
    source_feature_row_count: int
    directional_sample_count: int
    train_fraction: float
    train_sample_count: int
    holdout_sample_count: int
    train_holdout_diagnostic_split_used: bool
    attribution_row_count: int
    top_diagnostic_condition_count: int
    stable_positive_condition_count: int
    minimum_total_directional_samples: int
    minimum_group_samples: int
    attribution_contract_passed: bool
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


def _safe_float(row: Dict[str, str], key: str, default: float = 0.0) -> float:
    return _round(row.get(key, default), 12)


def _safe_int(row: Dict[str, str], key: str, default: int = 0) -> int:
    try:
        return int(float(row.get(key, default)))
    except Exception:
        return default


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


def load_source_report(source_dir: str | Path = DEFAULT_SOURCE_DIR) -> Dict[str, Any]:
    path = Path(source_dir) / "r53_0_label_first_signal_quality_rebuild_report.json"
    if not path.exists():
        raise FileNotFoundError(f"Missing r53.0 source report: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def load_feature_dataset(source_dir: str | Path = DEFAULT_SOURCE_DIR) -> List[Dict[str, str]]:
    path = Path(source_dir) / "r53_0_label_first_feature_dataset.csv"
    if not path.exists():
        raise FileNotFoundError(f"Missing r53.0 feature dataset: {path}")
    with path.open("r", newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def validate_source_contract(report: Dict[str, Any], rows: Sequence[Dict[str, str]]) -> Tuple[bool, List[str], List[str]]:
    blockers: List[str] = []
    warnings: List[str] = []
    if not report:
        blockers.append("SOURCE_R53_0_REPORT_NOT_LOADED")
    if report.get("version") != SOURCE_STEP_VERSION:
        blockers.append("SOURCE_R53_0_VERSION_MISMATCH")
    if report.get("requested_interval") != "1h":
        blockers.append("SOURCE_INTERVAL_NOT_1H")
    if report.get("dataset_contract_passed") is not True:
        blockers.append("SOURCE_DATASET_CONTRACT_NOT_PASSED")
    if report.get("information_bars_used") is not False:
        blockers.append("SOURCE_INFORMATION_BARS_BOUNDARY_BROKEN")
    if report.get("price_extension_signal_used") is not False:
        blockers.append("SOURCE_PRICE_EXTENSION_BOUNDARY_BROKEN")
    if report.get("paper_start_allowed") is not False:
        blockers.append("SOURCE_PAPER_START_BOUNDARY_BROKEN")
    if report.get("real_order_created") is not False:
        blockers.append("SOURCE_REAL_ORDER_BOUNDARY_BROKEN")
    if not rows:
        blockers.append("SOURCE_FEATURE_DATASET_EMPTY")
    required_cols = {
        "symbol", "interval", "row_index", "label_time", "open_time_ms", "close", "ema_gap_pct",
        "trend_side", "range_position", "range_width_pct", "momentum_3_pct", "momentum_12_pct",
        "atr_pct", "adx_14", "plus_di_14", "minus_di_14", "rsi_14", "volume_ratio_20",
        "quote_volume_ratio_20", "four_hour_alignment", "regime_label", "cost_r_estimate",
        "long_gross_r", "long_net_r", "long_label", "long_exit_reason",
        "short_gross_r", "short_net_r", "short_label", "short_exit_reason",
        "original_r48_reference_direction", "original_r48_reference_score",
    }
    if rows:
        missing = sorted(required_cols - set(rows[0].keys()))
        if missing:
            blockers.append("SOURCE_FEATURE_COLUMNS_MISSING:" + ",".join(missing))
    if len(rows) < 4_500:
        warnings.append("SOURCE_FEATURE_ROWS_BELOW_FULL_RUN_EXPECTATION")
    return not blockers, blockers, warnings


def create_directional_samples(rows: Sequence[Dict[str, str]], train_fraction: float = DEFAULT_TRAIN_FRACTION) -> List[DirectionalSample]:
    train_fraction = max(0.50, min(0.90, float(train_fraction)))
    by_symbol: Dict[str, List[Dict[str, str]]] = {}
    for row in rows:
        by_symbol.setdefault(row.get("symbol", "UNKNOWN"), []).append(row)
    samples: List[DirectionalSample] = []
    for symbol, symbol_rows in by_symbol.items():
        ordered = sorted(symbol_rows, key=lambda r: _safe_int(r, "open_time_ms"))
        count = len(ordered)
        split_cutoff = max(1, int(count * train_fraction))
        for rank, row in enumerate(ordered):
            split = "TRAIN" if rank < split_cutoff else "HOLDOUT"
            base_kwargs = dict(
                symbol=symbol,
                interval=row.get("interval", "1h"),
                sample_time=row.get("label_time", ""),
                open_time_ms=_safe_int(row, "open_time_ms"),
                row_index=_safe_int(row, "row_index"),
                chronological_rank=rank,
                chronological_count=count,
                split=split,
                close=_safe_float(row, "close"),
                ema_gap_pct=_safe_float(row, "ema_gap_pct"),
                trend_side=row.get("trend_side", "UNKNOWN"),
                range_position=_safe_float(row, "range_position"),
                range_width_pct=_safe_float(row, "range_width_pct"),
                momentum_3_pct=_safe_float(row, "momentum_3_pct"),
                momentum_12_pct=_safe_float(row, "momentum_12_pct"),
                atr_pct=_safe_float(row, "atr_pct"),
                adx_14=_safe_float(row, "adx_14"),
                plus_di_14=_safe_float(row, "plus_di_14"),
                minus_di_14=_safe_float(row, "minus_di_14"),
                rsi_14=_safe_float(row, "rsi_14"),
                volume_ratio_20=_safe_float(row, "volume_ratio_20"),
                quote_volume_ratio_20=_safe_float(row, "quote_volume_ratio_20"),
                four_hour_alignment=row.get("four_hour_alignment", "UNKNOWN"),
                regime_label=row.get("regime_label", "UNKNOWN"),
                cost_r_estimate=_safe_float(row, "cost_r_estimate"),
                original_r48_reference_direction=row.get("original_r48_reference_direction", "NONE"),
                original_r48_reference_score=_safe_float(row, "original_r48_reference_score"),
            )
            samples.append(DirectionalSample(
                **base_kwargs,
                direction="LONG",
                label=_safe_int(row, "long_label"),
                gross_r=_safe_float(row, "long_gross_r"),
                net_r=_safe_float(row, "long_net_r"),
                exit_reason=row.get("long_exit_reason", "UNKNOWN"),
            ))
            samples.append(DirectionalSample(
                **base_kwargs,
                direction="SHORT",
                label=_safe_int(row, "short_label"),
                gross_r=_safe_float(row, "short_gross_r"),
                net_r=_safe_float(row, "short_net_r"),
                exit_reason=row.get("short_exit_reason", "UNKNOWN"),
            ))
    return sorted(samples, key=lambda s: (s.symbol, s.open_time_ms, s.direction))


def _base_regime(regime: str) -> str:
    cleaned = regime.replace("VOLATILE_", "").replace("QUIET_", "")
    return cleaned or "UNKNOWN"


def _bucket(value: float, edges: Sequence[Tuple[float, str]], top: str) -> str:
    for edge, label in edges:
        if value < edge:
            return label
    return top


def _range_bucket(v: float) -> str:
    if v <= 0.25:
        return "RANGE_POS_LE_0_25"
    if v <= 0.45:
        return "RANGE_POS_0_25_0_45"
    if v <= 0.55:
        return "RANGE_POS_0_45_0_55"
    if v < 0.75:
        return "RANGE_POS_0_55_0_75"
    return "RANGE_POS_GE_0_75"


def _directional_alignment(sample: DirectionalSample) -> bool:
    return (sample.direction == "LONG" and sample.four_hour_alignment == "BULL_ALIGNED") or (sample.direction == "SHORT" and sample.four_hour_alignment == "BEAR_ALIGNED")


def _trend_direction_matches(sample: DirectionalSample) -> bool:
    base = _base_regime(sample.regime_label)
    return (sample.direction == "LONG" and base == "TREND_BULL") or (sample.direction == "SHORT" and base == "TREND_BEAR")


def condition_pairs(sample: DirectionalSample) -> List[Tuple[str, str]]:
    pairs: List[Tuple[str, str]] = []
    pairs.append(("ALL", "ALL"))
    pairs.append(("DIRECTION", sample.direction))
    pairs.append(("SYMBOL", sample.symbol))
    pairs.append(("SYMBOL_X_DIRECTION", f"{sample.symbol}_{sample.direction}"))
    pairs.append(("REGIME_BASE", _base_regime(sample.regime_label)))
    pairs.append(("REGIME_EXACT", sample.regime_label))
    pairs.append(("TREND_SIDE", sample.trend_side))
    pairs.append(("FOUR_HOUR_ALIGNMENT", sample.four_hour_alignment))
    pairs.append(("DIRECTION_X_4H_ALIGNMENT", f"{sample.direction}_{sample.four_hour_alignment}"))
    pairs.append(("ADX_BUCKET", _bucket(sample.adx_14, [(18, "ADX_LT_18"), (25, "ADX_18_25"), (35, "ADX_25_35")], "ADX_GE_35")))
    pairs.append(("ATR_PCT_BUCKET", _bucket(sample.atr_pct, [(0.0035, "ATR_LT_0_35PCT"), (0.007, "ATR_0_35_0_70PCT"), (0.012, "ATR_0_70_1_20PCT")], "ATR_GE_1_20PCT")))
    pairs.append(("RSI_BUCKET", _bucket(sample.rsi_14, [(35, "RSI_LT_35"), (45, "RSI_35_45"), (55, "RSI_45_55"), (65, "RSI_55_65")], "RSI_GE_65")))
    pairs.append(("RANGE_POSITION_BUCKET", _range_bucket(sample.range_position)))
    pairs.append(("RANGE_WIDTH_BUCKET", _bucket(sample.range_width_pct, [(0.025, "RANGE_WIDTH_LT_2_5PCT"), (0.05, "RANGE_WIDTH_2_5_5PCT"), (0.08, "RANGE_WIDTH_5_8PCT")], "RANGE_WIDTH_GE_8PCT")))
    pairs.append(("VOLUME_RATIO_BUCKET", _bucket(sample.volume_ratio_20, [(0.8, "VOL_LT_0_8X"), (1.1, "VOL_0_8_1_1X"), (1.5, "VOL_1_1_1_5X")], "VOL_GE_1_5X")))
    pairs.append(("QUOTE_VOLUME_RATIO_BUCKET", _bucket(sample.quote_volume_ratio_20, [(0.8, "QVOL_LT_0_8X"), (1.1, "QVOL_0_8_1_1X"), (1.5, "QVOL_1_1_1_5X")], "QVOL_GE_1_5X")))
    pairs.append(("COST_R_BUCKET", _bucket(sample.cost_r_estimate, [(0.25, "COST_R_LT_0_25"), (0.40, "COST_R_0_25_0_40"), (0.60, "COST_R_0_40_0_60")], "COST_R_GE_0_60")))
    pairs.append(("EMA_GAP_SIGN", "EMA_FAST_ABOVE_SLOW" if sample.ema_gap_pct > 0 else "EMA_FAST_BELOW_SLOW" if sample.ema_gap_pct < 0 else "EMA_FLAT"))
    pairs.append(("MOMENTUM_3_SIGN", "MOM3_POS" if sample.momentum_3_pct > 0 else "MOM3_NEG" if sample.momentum_3_pct < 0 else "MOM3_FLAT"))
    pairs.append(("MOMENTUM_12_SIGN", "MOM12_POS" if sample.momentum_12_pct > 0 else "MOM12_NEG" if sample.momentum_12_pct < 0 else "MOM12_FLAT"))
    pairs.append(("EXIT_REASON", sample.exit_reason))
    pairs.append(("R48_REFERENCE_SCORE_BUCKET", _bucket(sample.original_r48_reference_score, [(0.54, "R48_SCORE_LT_0_54"), (0.60, "R48_SCORE_0_54_0_60"), (0.70, "R48_SCORE_0_60_0_70")], "R48_SCORE_GE_0_70")))
    if sample.original_r48_reference_direction == sample.direction:
        pairs.append(("R48_REFERENCE_DIRECTION_MATCH", "MATCHED_DIRECTION"))
        if sample.original_r48_reference_score >= 0.58:
            pairs.append(("R48_REFERENCE_DIRECTION_SCORE", "MATCHED_DIRECTION_SCORE_GE_0_58"))
    else:
        pairs.append(("R48_REFERENCE_DIRECTION_MATCH", "NOT_MATCHED_DIRECTION"))

    if sample.adx_14 >= 25:
        pairs.append(("FIXED_ADX_GATE", "ADX_GE_25"))
    if sample.volume_ratio_20 >= 1.10:
        pairs.append(("FIXED_VOLUME_GATE", "VOL_GE_1_10X"))
    if _directional_alignment(sample):
        pairs.append(("FIXED_MTF_DIRECTION_ALIGNMENT", "DIRECTION_ALIGNED_WITH_4H_PROXY"))
    if sample.adx_14 >= 25 and sample.volume_ratio_20 >= 1.10:
        pairs.append(("FIXED_ADX_VOLUME_GATE", "ADX_GE_25_AND_VOL_GE_1_10X"))
    if sample.adx_14 >= 25 and sample.volume_ratio_20 >= 1.10 and _directional_alignment(sample):
        pairs.append(("FIXED_ADX_VOLUME_MTF_GATE", "ADX_GE_25_VOL_GE_1_10X_4H_ALIGNED"))
    if sample.cost_r_estimate <= 0.40 and sample.adx_14 >= 25:
        pairs.append(("FIXED_LOW_COST_ADX_GATE", "COST_R_LE_0_40_AND_ADX_GE_25"))
    if _trend_direction_matches(sample) and sample.adx_14 >= 25 and sample.volume_ratio_20 >= 1.10:
        pairs.append(("FIXED_TREND_DIRECTIONAL_GATE", "REGIME_DIRECTION_ADX_GE_25_VOL_GE_1_10X"))
    if sample.direction == "LONG" and sample.range_position <= 0.25 and 35 <= sample.rsi_14 <= 55:
        pairs.append(("FIXED_RANGE_EXTREME_RSI_GATE", "LONG_RANGE_LOW_RSI_35_55"))
    if sample.direction == "SHORT" and sample.range_position >= 0.75 and 45 <= sample.rsi_14 <= 65:
        pairs.append(("FIXED_RANGE_EXTREME_RSI_GATE", "SHORT_RANGE_HIGH_RSI_45_65"))
    if sample.direction == "LONG" and _base_regime(sample.regime_label) == "TREND_BULL" and 0.25 <= sample.range_position <= 0.75 and sample.rsi_14 >= 45:
        pairs.append(("FIXED_TREND_PULLBACK_RSI_GATE", "LONG_TREND_BULL_RANGE_MID_RSI_GE_45"))
    if sample.direction == "SHORT" and _base_regime(sample.regime_label) == "TREND_BEAR" and 0.25 <= sample.range_position <= 0.75 and sample.rsi_14 <= 55:
        pairs.append(("FIXED_TREND_PULLBACK_RSI_GATE", "SHORT_TREND_BEAR_RANGE_MID_RSI_LE_55"))
    return pairs


def _make_attribution(split: str, family: str, value: str, direction: str, samples: Sequence[DirectionalSample], min_group_samples: int) -> AttributionRow:
    n = len(samples)
    positives = sum(1 for s in samples if s.label > 0)
    negatives = sum(1 for s in samples if s.label < 0)
    neutrals = n - positives - negatives
    net_values = [s.net_r for s in samples]
    gross_values = [s.gross_r for s in samples]
    wins = sum(max(0.0, s.net_r) for s in samples)
    losses = abs(sum(min(0.0, s.net_r) for s in samples))
    pf = wins / losses if losses > 0 else (999.0 if wins > 0 else 0.0)
    symbols: Dict[str, int] = {}
    for s in samples:
        symbols[s.symbol] = symbols.get(s.symbol, 0) + 1
    top_symbol = max(symbols.items(), key=lambda kv: kv[1])[0] if symbols else ""
    top_count = symbols.get(top_symbol, 0)
    avg_net = sum(net_values) / n if n else 0.0
    win_rate = positives / n if n else 0.0
    split_min = MIN_HOLDOUT_GROUP_SAMPLES if split == "HOLDOUT" else min_group_samples
    viable = n >= split_min and win_rate >= DIAGNOSTIC_MIN_WIN_RATE and avg_net > DIAGNOSTIC_MIN_AVG_NET_R and pf >= DIAGNOSTIC_MIN_PROFIT_FACTOR
    notes = "ATTRIBUTION_ONLY_NOT_STRATEGY_SELECTION"
    if n < split_min:
        notes += ";LOW_SAMPLE_CONDITION"
    return AttributionRow(
        split=split,
        condition_family=family,
        condition_value=value,
        direction=direction,
        sample_count=n,
        positive_count=positives,
        negative_count=negatives,
        neutral_count=neutrals,
        win_rate=_round(win_rate, 8),
        average_gross_r=_round(sum(gross_values) / n if n else 0.0, 8),
        average_net_r=_round(avg_net, 8),
        median_net_r=_round(_median(net_values), 8),
        profit_factor_net=_round(pf, 8),
        average_cost_r=_round(sum(s.cost_r_estimate for s in samples) / n if n else 0.0, 8),
        symbol_count=len(symbols),
        top_symbol=top_symbol,
        top_symbol_share=_round(_safe_div(top_count, n), 8),
        diagnostic_edge_viable=bool(viable),
        notes=notes,
    )


def build_attribution(samples: Sequence[DirectionalSample], min_group_samples: int = MIN_GROUP_SAMPLES_DEFAULT) -> List[AttributionRow]:
    groups: Dict[Tuple[str, str, str, str], List[DirectionalSample]] = {}
    # split-specific rows and ALL rows.
    for s in samples:
        for family, value in condition_pairs(s):
            directions = [s.direction]
            if family in {"ALL", "SYMBOL", "REGIME_BASE", "REGIME_EXACT", "ADX_BUCKET", "ATR_PCT_BUCKET", "RSI_BUCKET", "RANGE_POSITION_BUCKET", "VOLUME_RATIO_BUCKET", "COST_R_BUCKET", "FOUR_HOUR_ALIGNMENT", "EXIT_REASON"}:
                directions.append("BOTH")
            for direction_key in directions:
                groups.setdefault((s.split, family, value, direction_key), []).append(s)
                groups.setdefault(("ALL", family, value, direction_key), []).append(s)
    rows: List[AttributionRow] = []
    for (split, family, value, direction), group_samples in groups.items():
        if len(group_samples) < max(25, min_group_samples // 5):
            continue
        rows.append(_make_attribution(split, family, value, direction, group_samples, min_group_samples=min_group_samples))
    return sorted(rows, key=lambda r: (r.split, r.condition_family, r.condition_value, r.direction))


def build_top_diagnostic_conditions(attribution_rows: Sequence[AttributionRow], limit: int = 100) -> List[TopDiagnosticConditionRow]:
    by_key: Dict[Tuple[str, str, str], Dict[str, AttributionRow]] = {}
    for row in attribution_rows:
        key = (row.condition_family, row.condition_value, row.direction)
        by_key.setdefault(key, {})[row.split] = row
    out: List[TopDiagnosticConditionRow] = []
    for (family, value, direction), splits in by_key.items():
        train = splits.get("TRAIN")
        holdout = splits.get("HOLDOUT")
        all_row = splits.get("ALL")
        if not train or not holdout or not all_row:
            continue
        stable = (
            train.sample_count >= MIN_GROUP_SAMPLES_DEFAULT and
            holdout.sample_count >= MIN_HOLDOUT_GROUP_SAMPLES and
            train.average_net_r > 0 and holdout.average_net_r > 0 and
            train.profit_factor_net >= DIAGNOSTIC_MIN_PROFIT_FACTOR and
            holdout.profit_factor_net >= DIAGNOSTIC_MIN_PROFIT_FACTOR
        )
        # Include both stable positives and near-positive diagnostic rows for review.
        if stable or (holdout.sample_count >= MIN_HOLDOUT_GROUP_SAMPLES and holdout.average_net_r > -0.02 and holdout.profit_factor_net >= 0.95):
            out.append(TopDiagnosticConditionRow(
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
    return sorted(out, key=lambda r: (not r.stable_positive_train_and_holdout, -r.holdout_average_net_r, -r.holdout_sample_count))[:limit]


def attribution_dictionary() -> Dict[str, Any]:
    return {
        "version": VERSION,
        "purpose": "Label-first feature attribution only. Not strategy selection and not paper activation.",
        "source": {
            "required_step": SOURCE_STEP_VERSION,
            "dataset": "r53_0_label_first_feature_dataset.csv",
            "interval": "1h",
        },
        "directional_sample_expansion": "Each 1h feature row is expanded into LONG and SHORT labeled samples.",
        "condition_families": [
            "ALL", "DIRECTION", "SYMBOL", "SYMBOL_X_DIRECTION", "REGIME_BASE", "REGIME_EXACT",
            "TREND_SIDE", "FOUR_HOUR_ALIGNMENT", "ADX_BUCKET", "ATR_PCT_BUCKET", "RSI_BUCKET",
            "RANGE_POSITION_BUCKET", "RANGE_WIDTH_BUCKET", "VOLUME_RATIO_BUCKET", "QUOTE_VOLUME_RATIO_BUCKET",
            "COST_R_BUCKET", "EMA_GAP_SIGN", "MOMENTUM_3_SIGN", "MOMENTUM_12_SIGN",
            "R48_REFERENCE_DIRECTION_MATCH", "FIXED_ADX_VOLUME_MTF_GATE", "FIXED_RANGE_EXTREME_RSI_GATE",
            "FIXED_TREND_PULLBACK_RSI_GATE",
        ],
        "diagnostic_viability": {
            "min_group_samples": MIN_GROUP_SAMPLES_DEFAULT,
            "min_holdout_group_samples": MIN_HOLDOUT_GROUP_SAMPLES,
            "min_win_rate": DIAGNOSTIC_MIN_WIN_RATE,
            "min_average_net_r": DIAGNOSTIC_MIN_AVG_NET_R,
            "min_profit_factor_net": DIAGNOSTIC_MIN_PROFIT_FACTOR,
            "meaning": "Diagnostic review candidate only. It is not a selected trading rule.",
        },
        "forbidden": FORBIDDEN_BOUNDARIES,
    }


def write_outputs(
    output_dir: Path,
    source_report: Dict[str, Any],
    source_rows: Sequence[Dict[str, str]],
    samples: Sequence[DirectionalSample],
    attribution_rows: Sequence[AttributionRow],
    top_rows: Sequence[TopDiagnosticConditionRow],
    min_group_samples: int,
    train_fraction: float,
    source_blockers: Sequence[str],
    source_warnings: Sequence[str],
) -> R53_1_Report:
    output_dir.mkdir(parents=True, exist_ok=True)
    attribution_path = output_dir / "r53_1_feature_attribution.csv"
    top_path = output_dir / "r53_1_top_diagnostic_conditions.csv"
    samples_path = output_dir / "r53_1_directional_label_samples.csv"
    dictionary_path = output_dir / "r53_1_feature_attribution_dictionary.json"
    report_path = output_dir / "r53_1_label_first_feature_attribution_report.json"
    _write_dataclass_csv(attribution_path, attribution_rows)
    _write_dataclass_csv(top_path, top_rows)
    # Keep the expanded sample file for auditability. It is deterministic and contains no credentials.
    _write_dataclass_csv(samples_path, samples)
    dictionary_path.write_text(json.dumps(attribution_dictionary(), indent=2, sort_keys=True), encoding="utf-8")

    train_n = sum(1 for s in samples if s.split == "TRAIN")
    holdout_n = sum(1 for s in samples if s.split == "HOLDOUT")
    stable_n = sum(1 for r in top_rows if r.stable_positive_train_and_holdout)
    blockers = list(source_blockers)
    warnings = list(source_warnings)
    if len(samples) < MIN_TOTAL_DIRECTIONAL_SAMPLES:
        blockers.append("DIRECTIONAL_SAMPLE_COUNT_BELOW_MINIMUM_FOR_FULL_ATTRIBUTION")
    if not attribution_rows:
        blockers.append("ATTRIBUTION_ROWS_NOT_CREATED")
    if not top_rows:
        warnings.append("NO_TOP_DIAGNOSTIC_CONDITIONS_FOUND")
    attribution_passed = not blockers and bool(attribution_rows)
    decision = (
        "LABEL_FIRST_FEATURE_ATTRIBUTION_READY_FOR_FIXED_SIGNAL_CONSTRUCTION_NO_ACTIVATION"
        if attribution_passed else
        "LABEL_FIRST_FEATURE_ATTRIBUTION_HELD_SOURCE_OR_ATTRIBUTION_CONTRACT_FAILED_NO_ACTIVATION"
    )
    next_step = (
        "R53_2_FIXED_SIGNAL_CANDIDATE_CONSTRUCTION_TRAIN_ONLY_NO_ACTIVATION"
        if attribution_passed else
        "R53_0_OR_R53_1_DATASET_ATTRIBUTION_REPAIR_NO_ACTIVATION"
    )
    report = R53_1_Report(
        r53_1_status="LABEL_FIRST_FEATURE_ATTRIBUTION_COMPLETED",
        r53_1_decision=decision,
        version=VERSION,
        step_name=STEP_NAME,
        source_r53_0_report_loaded=bool(source_report),
        source_r53_0_decision=str(source_report.get("r53_0_decision", "")),
        source_r53_0_dataset_contract_passed=bool(source_report.get("dataset_contract_passed", False)),
        source_r53_0_interval=str(source_report.get("requested_interval", "")),
        source_feature_dataset_loaded=bool(source_rows),
        source_feature_row_count=len(source_rows),
        directional_sample_count=len(samples),
        train_fraction=_round(train_fraction, 4),
        train_sample_count=train_n,
        holdout_sample_count=holdout_n,
        train_holdout_diagnostic_split_used=True,
        attribution_row_count=len(attribution_rows),
        top_diagnostic_condition_count=len(top_rows),
        stable_positive_condition_count=stable_n,
        minimum_total_directional_samples=MIN_TOTAL_DIRECTIONAL_SAMPLES,
        minimum_group_samples=min_group_samples,
        attribution_contract_passed=attribution_passed,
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
        top_conditions_path=str(top_path),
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
    report_path.write_text(json.dumps(asdict(report), indent=2, sort_keys=True), encoding="utf-8")
    return report


def run_label_first_feature_attribution(
    source_dir: str | Path = DEFAULT_SOURCE_DIR,
    output_dir: str | Path = DEFAULT_OUTPUT_DIR,
    train_fraction: float = DEFAULT_TRAIN_FRACTION,
    min_group_samples: int = MIN_GROUP_SAMPLES_DEFAULT,
    progress: bool = False,
) -> R53_1_Report:
    source_report = load_source_report(source_dir)
    source_rows = load_feature_dataset(source_dir)
    _ok, blockers, warnings = validate_source_contract(source_report, source_rows)
    samples = create_directional_samples(source_rows, train_fraction=train_fraction) if not blockers else []
    if progress:
        print(f"r53_1_progress=source_feature_rows:{len(source_rows)}")
        print(f"r53_1_progress=directional_samples:{len(samples)}")
    attribution_rows = build_attribution(samples, min_group_samples=max(25, int(min_group_samples))) if samples else []
    top_rows = build_top_diagnostic_conditions(attribution_rows) if attribution_rows else []
    if progress:
        print(f"r53_1_progress=attribution_rows:{len(attribution_rows)}")
        print(f"r53_1_progress=top_diagnostic_conditions:{len(top_rows)}")
    return write_outputs(
        output_dir=Path(output_dir),
        source_report=source_report,
        source_rows=source_rows,
        samples=samples,
        attribution_rows=attribution_rows,
        top_rows=top_rows,
        min_group_samples=max(25, int(min_group_samples)),
        train_fraction=train_fraction,
        source_blockers=blockers,
        source_warnings=warnings,
    )


def main(argv: Optional[Sequence[str]] = None) -> R53_1_Report:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--source-dir", default=DEFAULT_SOURCE_DIR)
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--train-fraction", type=float, default=DEFAULT_TRAIN_FRACTION)
    parser.add_argument("--min-group-samples", type=int, default=MIN_GROUP_SAMPLES_DEFAULT)
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    output_dir = Path(args.output_dir)
    if output_dir.exists() and args.overwrite_output:
        for child in sorted(output_dir.glob("*")):
            if child.is_file():
                child.unlink()
    report = run_label_first_feature_attribution(
        source_dir=args.source_dir,
        output_dir=output_dir,
        train_fraction=args.train_fraction,
        min_group_samples=args.min_group_samples,
        progress=args.progress,
    )
    print(f"r53_1_status={report.r53_1_status}")
    print(f"r53_1_decision={report.r53_1_decision}")
    print(f"version={report.version}")
    print(f"source_r53_0_report_loaded={report.source_r53_0_report_loaded}")
    print(f"source_r53_0_dataset_contract_passed={report.source_r53_0_dataset_contract_passed}")
    print(f"source_feature_row_count={report.source_feature_row_count}")
    print(f"directional_sample_count={report.directional_sample_count}")
    print(f"train_sample_count={report.train_sample_count}")
    print(f"holdout_sample_count={report.holdout_sample_count}")
    print(f"attribution_row_count={report.attribution_row_count}")
    print(f"top_diagnostic_condition_count={report.top_diagnostic_condition_count}")
    print(f"stable_positive_condition_count={report.stable_positive_condition_count}")
    print(f"attribution_contract_passed={report.attribution_contract_passed}")
    print(f"next_step_allowed={report.next_step_allowed}")
    print(f"paper_start_allowed={report.paper_start_allowed}")
    print(f"real_order_created={report.real_order_created}")
    print(f"runtime_parameters_published={report.runtime_parameters_published}")
    print(f"blocker_summary={report.blocker_summary}")
    print(f"warning_summary={report.warning_summary}")
    return report


if __name__ == "__main__":
    main()
