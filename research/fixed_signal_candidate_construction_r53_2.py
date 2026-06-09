"""
AlSultanBot r53.2 - Fixed Signal Candidate Construction / Train Only / No Activation.

Purpose:
    Construct fixed, auditable signal candidates from the r53.1 label-first
    directional sample dataset using TRAIN samples only. This step is not OOS
    validation, not paper activation, and not runtime publication.

Scope:
    - Input: r53.1 directional samples and report only.
    - Uses only split == TRAIN for candidate construction and metrics.
    - HOLDOUT rows are counted and ignored; no holdout metrics are calculated.
    - No public network calls.
    - No information bars.
    - No r50/r51 price-extension signal.
    - No orders, credentials, runtime publish, or paper trading.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple
import argparse
import csv
import json
import math

VERSION = "0.45.7.53-r53.2"
STEP_NAME = "Fixed Signal Candidate Construction / Train Only / No Activation"
SOURCE_STEP_VERSION = "0.45.7.53-r53.1"
DEFAULT_SOURCE_DIR = "memory/label_first_feature_attribution_r53_1"
DEFAULT_OUTPUT_DIR = "memory/fixed_signal_candidate_construction_r53_2"

MIN_SOURCE_DIRECTIONAL_SAMPLES = 50_000
MIN_TRAIN_SAMPLES = 25_000
MIN_CANDIDATE_TRAIN_SAMPLES = 500
MIN_CANDIDATE_TRAIN_WIN_RATE = 0.506
MIN_CANDIDATE_TRAIN_AVG_NET_R = 0.0
MIN_CANDIDATE_TRAIN_PF = 1.05
MIN_CANDIDATE_SYMBOL_COUNT = 4
MAX_CANDIDATE_TOP_SYMBOL_SHARE = 0.35
MIN_OOS_ELIGIBLE_CANDIDATES = 1

FORBIDDEN_BOUNDARIES: Dict[str, Any] = {
    "candidate_construction_only": True,
    "train_only_candidate_construction": True,
    "holdout_rows_loaded_but_ignored": True,
    "holdout_metrics_calculated": False,
    "oos_validation_used": False,
    "walk_forward_validation_used": False,
    "parameter_tuning_on_oos": False,
    "public_network_requests_executed": False,
    "network_used": False,
    "binance_public_klines_only_source": True,
    "requested_interval": "1h",
    "information_bars_used": False,
    "price_extension_signal_used": False,
    "r50_r51_signal_used": False,
    "runtime_candidate_activated": False,
    "paper_start_allowed": False,
    "edge_evidence_approved_for_activation": False,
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
class CandidateSpec:
    candidate_id: str
    candidate_family: str
    description: str
    rule_expression: str
    predicate_name: str


@dataclass(frozen=True)
class CandidateRow:
    candidate_id: str
    candidate_family: str
    description: str
    rule_expression: str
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
    train_long_share: float
    train_short_share: float
    oos_review_eligible: bool
    candidate_quality_tier: str
    blocker_summary: str
    notes: str


@dataclass(frozen=True)
class TrainConditionSeedRow:
    condition_family: str
    condition_value: str
    direction: str
    train_sample_count: int
    train_win_rate: float
    train_average_net_r: float
    train_profit_factor_net: float
    train_symbol_count: int
    train_top_symbol_share: float
    seed_review_allowed: bool
    notes: str


@dataclass(frozen=True)
class R53_2_Report:
    r53_2_status: str
    r53_2_decision: str
    version: str
    step_name: str
    source_r53_1_report_loaded: bool
    source_r53_1_decision: str
    source_r53_1_attribution_contract_passed: bool
    source_directional_samples_loaded: bool
    source_directional_sample_count: int
    train_sample_count: int
    holdout_sample_count_ignored: int
    train_only_candidate_construction_used: bool
    holdout_metrics_calculated: bool
    oos_validation_used: bool
    walk_forward_validation_used: bool
    candidate_rule_count: int
    constructed_candidate_count: int
    oos_review_eligible_candidate_count: int
    train_condition_seed_count: int
    minimum_train_samples: int
    minimum_candidate_train_samples: int
    candidate_construction_contract_passed: bool
    candidate_construction_only: bool
    strategy_activated: bool
    edge_evidence_approved_for_activation: bool
    paper_start_allowed: bool
    runtime_parameters_published: bool
    real_order_created: bool
    next_step_allowed: str
    blocker_summary: List[str]
    warning_summary: List[str]
    output_dir: str
    report_path: str
    candidate_path: str
    rulebook_path: str
    train_condition_seed_path: str
    train_candidate_samples_path: str
    public_network_requests_executed: bool
    network_used: bool
    requested_interval: str
    information_bars_used: bool
    price_extension_signal_used: bool
    r50_r51_signal_used: bool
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


def _write_dict_csv(path: Path, rows: Sequence[Dict[str, Any]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def load_source_report(source_dir: str | Path = DEFAULT_SOURCE_DIR) -> Dict[str, Any]:
    path = Path(source_dir) / "r53_1_label_first_feature_attribution_report.json"
    if not path.exists():
        raise FileNotFoundError(f"Missing r53.1 source report: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def load_directional_samples(source_dir: str | Path = DEFAULT_SOURCE_DIR) -> List[DirectionalSample]:
    path = Path(source_dir) / "r53_1_directional_label_samples.csv"
    if not path.exists():
        raise FileNotFoundError(f"Missing r53.1 directional samples: {path}")
    with path.open("r", newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    samples: List[DirectionalSample] = []
    for row in rows:
        samples.append(DirectionalSample(
            symbol=row.get("symbol", "UNKNOWN"),
            interval=row.get("interval", "1h"),
            sample_time=row.get("sample_time", ""),
            open_time_ms=_safe_int(row, "open_time_ms"),
            row_index=_safe_int(row, "row_index"),
            chronological_rank=_safe_int(row, "chronological_rank"),
            chronological_count=_safe_int(row, "chronological_count"),
            split=row.get("split", "UNKNOWN"),
            direction=row.get("direction", "UNKNOWN"),
            label=_safe_int(row, "label"),
            gross_r=_safe_float(row, "gross_r"),
            net_r=_safe_float(row, "net_r"),
            exit_reason=row.get("exit_reason", "UNKNOWN"),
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
        ))
    return samples


def load_train_attribution_rows(source_dir: str | Path = DEFAULT_SOURCE_DIR) -> List[TrainConditionSeedRow]:
    path = Path(source_dir) / "r53_1_feature_attribution.csv"
    if not path.exists():
        return []
    allowed_families = {
        "FIXED_ADX_GATE", "FIXED_VOLUME_GATE", "FIXED_MTF_DIRECTION_ALIGNMENT",
        "FIXED_ADX_VOLUME_GATE", "FIXED_ADX_VOLUME_MTF_GATE", "FIXED_LOW_COST_ADX_GATE",
        "FIXED_TREND_DIRECTIONAL_GATE", "FIXED_RANGE_EXTREME_RSI_GATE",
        "FIXED_TREND_PULLBACK_RSI_GATE", "ADX_BUCKET", "ATR_PCT_BUCKET", "RSI_BUCKET",
        "RANGE_POSITION_BUCKET", "VOLUME_RATIO_BUCKET", "COST_R_BUCKET", "FOUR_HOUR_ALIGNMENT",
        "DIRECTION_X_4H_ALIGNMENT", "R48_REFERENCE_DIRECTION_MATCH",
    }
    out: List[TrainConditionSeedRow] = []
    with path.open("r", newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row.get("split") != "TRAIN":
                continue
            family = row.get("condition_family", "")
            if family not in allowed_families:
                continue
            n = _safe_int(row, "sample_count")
            win_rate = _safe_float(row, "win_rate")
            avg_net = _safe_float(row, "average_net_r")
            pf = _safe_float(row, "profit_factor_net")
            symbol_count = _safe_int(row, "symbol_count")
            top_share = _safe_float(row, "top_symbol_share")
            seed_ok = (
                n >= MIN_CANDIDATE_TRAIN_SAMPLES and
                win_rate >= MIN_CANDIDATE_TRAIN_WIN_RATE and
                avg_net > MIN_CANDIDATE_TRAIN_AVG_NET_R and
                pf >= MIN_CANDIDATE_TRAIN_PF and
                symbol_count >= MIN_CANDIDATE_SYMBOL_COUNT and
                top_share <= MAX_CANDIDATE_TOP_SYMBOL_SHARE
            )
            if seed_ok or (n >= MIN_CANDIDATE_TRAIN_SAMPLES and avg_net > -0.01 and pf >= 0.98):
                out.append(TrainConditionSeedRow(
                    condition_family=family,
                    condition_value=row.get("condition_value", ""),
                    direction=row.get("direction", ""),
                    train_sample_count=n,
                    train_win_rate=_round(win_rate, 8),
                    train_average_net_r=_round(avg_net, 8),
                    train_profit_factor_net=_round(pf, 8),
                    train_symbol_count=symbol_count,
                    train_top_symbol_share=_round(top_share, 8),
                    seed_review_allowed=bool(seed_ok),
                    notes="TRAIN_ONLY_SEED_REVIEW_NOT_FINAL_RULE",
                ))
    return sorted(out, key=lambda r: (not r.seed_review_allowed, -r.train_average_net_r, -r.train_sample_count))[:200]


def validate_source_contract(report: Dict[str, Any], samples: Sequence[DirectionalSample]) -> Tuple[bool, List[str], List[str]]:
    blockers: List[str] = []
    warnings: List[str] = []
    if not report:
        blockers.append("SOURCE_R53_1_REPORT_NOT_LOADED")
    if report.get("version") != SOURCE_STEP_VERSION:
        blockers.append("SOURCE_R53_1_VERSION_MISMATCH")
    if report.get("attribution_contract_passed") is not True:
        blockers.append("SOURCE_R53_1_ATTRIBUTION_CONTRACT_NOT_PASSED")
    if report.get("next_step_allowed") != "R53_2_FIXED_SIGNAL_CANDIDATE_CONSTRUCTION_TRAIN_ONLY_NO_ACTIVATION":
        blockers.append("SOURCE_R53_1_NEXT_STEP_NOT_R53_2")
    if report.get("information_bars_used") is not False:
        blockers.append("SOURCE_INFORMATION_BARS_BOUNDARY_BROKEN")
    if report.get("price_extension_signal_used") is not False:
        blockers.append("SOURCE_PRICE_EXTENSION_BOUNDARY_BROKEN")
    if report.get("paper_start_allowed") is not False:
        blockers.append("SOURCE_PAPER_START_BOUNDARY_BROKEN")
    if report.get("real_order_created") is not False:
        blockers.append("SOURCE_REAL_ORDER_BOUNDARY_BROKEN")
    if not samples:
        blockers.append("SOURCE_DIRECTIONAL_SAMPLES_EMPTY")
    if len(samples) < MIN_SOURCE_DIRECTIONAL_SAMPLES:
        blockers.append("SOURCE_DIRECTIONAL_SAMPLES_BELOW_MINIMUM")
    train_n = sum(1 for s in samples if s.split == "TRAIN")
    holdout_n = sum(1 for s in samples if s.split == "HOLDOUT")
    if train_n < MIN_TRAIN_SAMPLES:
        blockers.append("TRAIN_SAMPLE_COUNT_BELOW_MINIMUM")
    if holdout_n <= 0:
        warnings.append("NO_HOLDOUT_ROWS_PRESENT_TO_RESERVE_FOR_R53_3")
    intervals = {s.interval for s in samples}
    if intervals and intervals != {"1h"}:
        blockers.append("DIRECTIONAL_SAMPLE_INTERVAL_NOT_1H")
    return not blockers, blockers, warnings


def _base_regime(regime: str) -> str:
    cleaned = regime.replace("VOLATILE_", "").replace("QUIET_", "")
    return cleaned or "UNKNOWN"


def _is_volatile(sample: DirectionalSample) -> bool:
    return "VOLATILE" in sample.regime_label


def _directional_alignment(sample: DirectionalSample) -> bool:
    return (
        (sample.direction == "LONG" and sample.four_hour_alignment == "BULL_ALIGNED") or
        (sample.direction == "SHORT" and sample.four_hour_alignment == "BEAR_ALIGNED")
    )


def _trend_direction_matches(sample: DirectionalSample) -> bool:
    base = _base_regime(sample.regime_label)
    return (
        (sample.direction == "LONG" and base == "TREND_BULL") or
        (sample.direction == "SHORT" and base == "TREND_BEAR")
    )


def _range_direction_matches(sample: DirectionalSample) -> bool:
    base = _base_regime(sample.regime_label)
    if base != "RANGE":
        return False
    return (
        (sample.direction == "LONG" and sample.range_position <= 0.25 and 35 <= sample.rsi_14 <= 55) or
        (sample.direction == "SHORT" and sample.range_position >= 0.75 and 45 <= sample.rsi_14 <= 65)
    )


def candidate_specs() -> List[CandidateSpec]:
    return [
        CandidateSpec(
            candidate_id="R53_2_CANDIDATE_01_ADX_VOLUME_MTF_ALIGNMENT",
            candidate_family="TREND_QUALITY_FILTER",
            description="Directional 4h alignment with ADX and volume confirmation.",
            rule_expression="adx_14>=25 AND volume_ratio_20>=1.10 AND direction_aligned_with_4h AND cost_r_estimate<=0.60",
            predicate_name="adx_volume_mtf_alignment",
        ),
        CandidateSpec(
            candidate_id="R53_2_CANDIDATE_02_TREND_DIRECTION_ADX_VOLUME",
            candidate_family="TREND_DIRECTIONAL_FILTER",
            description="1h regime direction must match trade direction with ADX and volume confirmation.",
            rule_expression="trend_direction_matches AND adx_14>=25 AND volume_ratio_20>=1.10 AND cost_r_estimate<=0.60",
            predicate_name="trend_direction_adx_volume",
        ),
        CandidateSpec(
            candidate_id="R53_2_CANDIDATE_03_TREND_PULLBACK_RSI_MTF",
            candidate_family="TREND_PULLBACK_FILTER",
            description="Trend pullback continuation candidate with RSI and 4h alignment.",
            rule_expression="trend_direction_matches AND 0.25<=range_position<=0.75 AND RSI confirms direction AND ADX>=20 AND volume_ratio_20>=1.0 AND direction_aligned_with_4h",
            predicate_name="trend_pullback_rsi_mtf",
        ),
        CandidateSpec(
            candidate_id="R53_2_CANDIDATE_04_RANGE_EXTREME_RSI_LOW_COST",
            candidate_family="RANGE_REVERSAL_FILTER",
            description="Range edge candidate at range extremes with RSI and low cost.",
            rule_expression="base_regime==RANGE AND range extreme matches direction AND RSI bounded AND cost_r_estimate<=0.50",
            predicate_name="range_extreme_rsi_low_cost",
        ),
        CandidateSpec(
            candidate_id="R53_2_CANDIDATE_05_LOW_COST_ADX_R48_SCORE",
            candidate_family="LEGACY_SIGNAL_QUALITY_FILTER",
            description="Legacy r48 direction retained only when score, ADX, and cost are acceptable.",
            rule_expression="original_r48_reference_direction==direction AND original_r48_reference_score>=0.58 AND adx_14>=25 AND cost_r_estimate<=0.40",
            predicate_name="low_cost_adx_r48_score",
        ),
        CandidateSpec(
            candidate_id="R53_2_CANDIDATE_06_COMPOSITE_INSTITUTIONAL_FILTER",
            candidate_family="COMPOSITE_QUALITY_FILTER",
            description="Strict composite quality filter: ADX, volume, 4h alignment, low cost, non-volatile regime, neutral RSI.",
            rule_expression="adx_14>=25 AND volume_ratio_20>=1.10 AND direction_aligned_with_4h AND cost_r_estimate<=0.40 AND NOT volatile_regime AND 40<=rsi_14<=60",
            predicate_name="composite_institutional_filter",
        ),
    ]


def _predicate(spec: CandidateSpec, s: DirectionalSample) -> bool:
    if spec.predicate_name == "adx_volume_mtf_alignment":
        return s.adx_14 >= 25 and s.volume_ratio_20 >= 1.10 and _directional_alignment(s) and s.cost_r_estimate <= 0.60
    if spec.predicate_name == "trend_direction_adx_volume":
        return _trend_direction_matches(s) and s.adx_14 >= 25 and s.volume_ratio_20 >= 1.10 and s.cost_r_estimate <= 0.60
    if spec.predicate_name == "trend_pullback_rsi_mtf":
        if not (_trend_direction_matches(s) and 0.25 <= s.range_position <= 0.75 and s.adx_14 >= 20 and s.volume_ratio_20 >= 1.0 and _directional_alignment(s)):
            return False
        return (s.direction == "LONG" and s.rsi_14 >= 45) or (s.direction == "SHORT" and s.rsi_14 <= 55)
    if spec.predicate_name == "range_extreme_rsi_low_cost":
        return _range_direction_matches(s) and s.cost_r_estimate <= 0.50
    if spec.predicate_name == "low_cost_adx_r48_score":
        return s.original_r48_reference_direction == s.direction and s.original_r48_reference_score >= 0.58 and s.adx_14 >= 25 and s.cost_r_estimate <= 0.40
    if spec.predicate_name == "composite_institutional_filter":
        return s.adx_14 >= 25 and s.volume_ratio_20 >= 1.10 and _directional_alignment(s) and s.cost_r_estimate <= 0.40 and not _is_volatile(s) and 40 <= s.rsi_14 <= 60
    return False


def _make_candidate_row(spec: CandidateSpec, samples: Sequence[DirectionalSample]) -> CandidateRow:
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
    directions: Dict[str, int] = {"LONG": 0, "SHORT": 0}
    for s in samples:
        symbols[s.symbol] = symbols.get(s.symbol, 0) + 1
        directions[s.direction] = directions.get(s.direction, 0) + 1
    top_symbol = max(symbols.items(), key=lambda kv: kv[1])[0] if symbols else ""
    top_count = symbols.get(top_symbol, 0)
    win_rate = positives / n if n else 0.0
    avg_net = sum(net_values) / n if n else 0.0
    avg_gross = sum(gross_values) / n if n else 0.0
    top_share = _safe_div(top_count, n)
    blockers: List[str] = []
    if n < MIN_CANDIDATE_TRAIN_SAMPLES:
        blockers.append("TRAIN_SAMPLE_COUNT_BELOW_CANDIDATE_MINIMUM")
    if win_rate < MIN_CANDIDATE_TRAIN_WIN_RATE:
        blockers.append("TRAIN_WIN_RATE_BELOW_CANDIDATE_GATE")
    if avg_net <= MIN_CANDIDATE_TRAIN_AVG_NET_R:
        blockers.append("TRAIN_AVERAGE_NET_R_NOT_POSITIVE")
    if pf < MIN_CANDIDATE_TRAIN_PF:
        blockers.append("TRAIN_PROFIT_FACTOR_BELOW_CANDIDATE_GATE")
    if len(symbols) < MIN_CANDIDATE_SYMBOL_COUNT:
        blockers.append("TRAIN_SYMBOL_COVERAGE_BELOW_CANDIDATE_GATE")
    if top_share > MAX_CANDIDATE_TOP_SYMBOL_SHARE:
        blockers.append("TRAIN_TOP_SYMBOL_CONCENTRATION_ABOVE_GATE")
    eligible = not blockers
    if eligible and avg_net >= 0.05 and pf >= 1.15:
        tier = "TRAIN_STRONG_REVIEW_CANDIDATE"
    elif eligible:
        tier = "TRAIN_MODERATE_REVIEW_CANDIDATE"
    elif n >= MIN_CANDIDATE_TRAIN_SAMPLES:
        tier = "TRAIN_DIAGNOSTIC_ONLY"
    else:
        tier = "INSUFFICIENT_TRAIN_SAMPLE"
    return CandidateRow(
        candidate_id=spec.candidate_id,
        candidate_family=spec.candidate_family,
        description=spec.description,
        rule_expression=spec.rule_expression,
        train_sample_count=n,
        train_positive_count=positives,
        train_negative_count=negatives,
        train_neutral_count=neutrals,
        train_win_rate=_round(win_rate, 8),
        train_average_gross_r=_round(avg_gross, 8),
        train_average_net_r=_round(avg_net, 8),
        train_median_net_r=_round(_median(net_values), 8),
        train_profit_factor_net=_round(pf, 8),
        train_average_cost_r=_round(sum(s.cost_r_estimate for s in samples) / n if n else 0.0, 8),
        train_symbol_count=len(symbols),
        train_top_symbol=top_symbol,
        train_top_symbol_share=_round(top_share, 8),
        train_long_share=_round(_safe_div(directions.get("LONG", 0), n), 8),
        train_short_share=_round(_safe_div(directions.get("SHORT", 0), n), 8),
        oos_review_eligible=bool(eligible),
        candidate_quality_tier=tier,
        blocker_summary="|".join(blockers),
        notes="TRAIN_ONLY_CONSTRUCTION_NOT_OOS_VALIDATION_NOT_ACTIVATION",
    )


def construct_candidate_rows(train_samples: Sequence[DirectionalSample]) -> Tuple[List[CandidateRow], List[Dict[str, Any]]]:
    candidate_rows: List[CandidateRow] = []
    audit_sample_rows: List[Dict[str, Any]] = []
    for spec in candidate_specs():
        matched = [s for s in train_samples if _predicate(spec, s)]
        candidate_rows.append(_make_candidate_row(spec, matched))
        for s in matched[:10_000]:  # deterministic audit sample cap to keep files reasonable.
            audit_sample_rows.append({
                "candidate_id": spec.candidate_id,
                "symbol": s.symbol,
                "sample_time": s.sample_time,
                "open_time_ms": s.open_time_ms,
                "direction": s.direction,
                "label": s.label,
                "net_r": s.net_r,
                "gross_r": s.gross_r,
                "adx_14": s.adx_14,
                "rsi_14": s.rsi_14,
                "volume_ratio_20": s.volume_ratio_20,
                "four_hour_alignment": s.four_hour_alignment,
                "regime_label": s.regime_label,
                "cost_r_estimate": s.cost_r_estimate,
                "split": s.split,
            })
    return candidate_rows, audit_sample_rows


def rulebook(candidate_rows: Sequence[CandidateRow]) -> Dict[str, Any]:
    return {
        "version": VERSION,
        "step_name": STEP_NAME,
        "purpose": "Fixed train-only signal candidate construction for later r53.3 OOS walk-forward validation.",
        "source": {
            "required_step": SOURCE_STEP_VERSION,
            "required_file": "r53_1_directional_label_samples.csv",
            "used_split": "TRAIN",
            "ignored_split": "HOLDOUT",
        },
        "candidate_rules": [asdict(spec) for spec in candidate_specs()],
        "candidate_gates_train_only": {
            "min_train_samples": MIN_CANDIDATE_TRAIN_SAMPLES,
            "min_train_win_rate": MIN_CANDIDATE_TRAIN_WIN_RATE,
            "min_train_average_net_r": MIN_CANDIDATE_TRAIN_AVG_NET_R,
            "min_train_profit_factor_net": MIN_CANDIDATE_TRAIN_PF,
            "min_train_symbol_count": MIN_CANDIDATE_SYMBOL_COUNT,
            "max_train_top_symbol_share": MAX_CANDIDATE_TOP_SYMBOL_SHARE,
        },
        "constructed_candidates": [asdict(row) for row in candidate_rows],
        "forbidden": FORBIDDEN_BOUNDARIES,
    }


def write_outputs(
    output_dir: Path,
    source_report: Dict[str, Any],
    samples: Sequence[DirectionalSample],
    candidate_rows: Sequence[CandidateRow],
    train_condition_seeds: Sequence[TrainConditionSeedRow],
    audit_sample_rows: Sequence[Dict[str, Any]],
    source_blockers: Sequence[str],
    source_warnings: Sequence[str],
) -> R53_2_Report:
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / "r53_2_fixed_signal_candidate_construction_report.json"
    candidate_path = output_dir / "r53_2_fixed_signal_candidates.csv"
    rulebook_path = output_dir / "r53_2_candidate_rulebook.json"
    seed_path = output_dir / "r53_2_train_condition_seed_review.csv"
    sample_path = output_dir / "r53_2_train_candidate_samples.csv"

    _write_dataclass_csv(candidate_path, candidate_rows)
    _write_dataclass_csv(seed_path, train_condition_seeds)
    _write_dict_csv(sample_path, audit_sample_rows, [
        "candidate_id", "symbol", "sample_time", "open_time_ms", "direction", "label", "net_r", "gross_r",
        "adx_14", "rsi_14", "volume_ratio_20", "four_hour_alignment", "regime_label", "cost_r_estimate", "split",
    ])
    rulebook_path.write_text(json.dumps(rulebook(candidate_rows), indent=2, sort_keys=True), encoding="utf-8")

    train_n = sum(1 for s in samples if s.split == "TRAIN")
    holdout_n = sum(1 for s in samples if s.split == "HOLDOUT")
    eligible_n = sum(1 for row in candidate_rows if row.oos_review_eligible)
    blockers = list(source_blockers)
    warnings = list(source_warnings)
    if not candidate_rows:
        blockers.append("NO_FIXED_CANDIDATE_ROWS_CREATED")
    if eligible_n < MIN_OOS_ELIGIBLE_CANDIDATES:
        blockers.append("NO_TRAIN_ONLY_CANDIDATE_ELIGIBLE_FOR_OOS_REVIEW")
    if not train_condition_seeds:
        warnings.append("NO_TRAIN_CONDITION_SEEDS_FOR_REVIEW")
    contract_passed = not blockers and bool(candidate_rows)
    decision = (
        "FIXED_SIGNAL_CANDIDATE_CONSTRUCTION_READY_FOR_WALK_FORWARD_OOS_NO_ACTIVATION"
        if contract_passed else
        "FIXED_SIGNAL_CANDIDATE_CONSTRUCTION_HELD_TRAIN_CANDIDATE_NOT_READY_NO_ACTIVATION"
    )
    next_step = (
        "R53_3_WALK_FORWARD_OOS_VALIDATION_NO_ACTIVATION"
        if contract_passed else
        "R53_2A_SIGNAL_FEATURE_REBUILD_TRAIN_ONLY_REPAIR_NO_ACTIVATION"
    )
    report = R53_2_Report(
        r53_2_status="FIXED_SIGNAL_CANDIDATE_CONSTRUCTION_COMPLETED",
        r53_2_decision=decision,
        version=VERSION,
        step_name=STEP_NAME,
        source_r53_1_report_loaded=bool(source_report),
        source_r53_1_decision=str(source_report.get("r53_1_decision", "")),
        source_r53_1_attribution_contract_passed=bool(source_report.get("attribution_contract_passed", False)),
        source_directional_samples_loaded=bool(samples),
        source_directional_sample_count=len(samples),
        train_sample_count=train_n,
        holdout_sample_count_ignored=holdout_n,
        train_only_candidate_construction_used=True,
        holdout_metrics_calculated=False,
        oos_validation_used=False,
        walk_forward_validation_used=False,
        candidate_rule_count=len(candidate_specs()),
        constructed_candidate_count=len(candidate_rows),
        oos_review_eligible_candidate_count=eligible_n,
        train_condition_seed_count=len(train_condition_seeds),
        minimum_train_samples=MIN_TRAIN_SAMPLES,
        minimum_candidate_train_samples=MIN_CANDIDATE_TRAIN_SAMPLES,
        candidate_construction_contract_passed=contract_passed,
        candidate_construction_only=True,
        strategy_activated=False,
        edge_evidence_approved_for_activation=False,
        paper_start_allowed=False,
        runtime_parameters_published=False,
        real_order_created=False,
        next_step_allowed=next_step,
        blocker_summary=blockers,
        warning_summary=warnings,
        output_dir=str(output_dir),
        report_path=str(report_path),
        candidate_path=str(candidate_path),
        rulebook_path=str(rulebook_path),
        train_condition_seed_path=str(seed_path),
        train_candidate_samples_path=str(sample_path),
        public_network_requests_executed=False,
        network_used=False,
        requested_interval="1h",
        information_bars_used=False,
        price_extension_signal_used=False,
        r50_r51_signal_used=False,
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


def run_fixed_signal_candidate_construction(
    source_dir: str | Path = DEFAULT_SOURCE_DIR,
    output_dir: str | Path = DEFAULT_OUTPUT_DIR,
    progress: bool = False,
) -> R53_2_Report:
    source_report = load_source_report(source_dir)
    samples = load_directional_samples(source_dir)
    _ok, blockers, warnings = validate_source_contract(source_report, samples)
    train_samples = [s for s in samples if s.split == "TRAIN"] if not blockers else []
    holdout_n = sum(1 for s in samples if s.split == "HOLDOUT")
    if progress:
        print(f"r53_2_progress=source_directional_samples:{len(samples)}")
        print(f"r53_2_progress=train_samples_used:{len(train_samples)}")
        print(f"r53_2_progress=holdout_samples_ignored:{holdout_n}")
    candidate_rows, audit_sample_rows = construct_candidate_rows(train_samples) if train_samples else ([], [])
    seeds = load_train_attribution_rows(source_dir) if not blockers else []
    if progress:
        print(f"r53_2_progress=candidate_rows:{len(candidate_rows)}")
        print(f"r53_2_progress=oos_review_eligible_candidates:{sum(1 for r in candidate_rows if r.oos_review_eligible)}")
        print(f"r53_2_progress=train_condition_seeds:{len(seeds)}")
    return write_outputs(
        output_dir=Path(output_dir),
        source_report=source_report,
        samples=samples,
        candidate_rows=candidate_rows,
        train_condition_seeds=seeds,
        audit_sample_rows=audit_sample_rows,
        source_blockers=blockers,
        source_warnings=warnings,
    )


def main(argv: Optional[Sequence[str]] = None) -> R53_2_Report:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--source-dir", default=DEFAULT_SOURCE_DIR)
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    output_dir = Path(args.output_dir)
    if output_dir.exists() and args.overwrite_output:
        for child in sorted(output_dir.glob("*")):
            if child.is_file():
                child.unlink()
    report = run_fixed_signal_candidate_construction(
        source_dir=args.source_dir,
        output_dir=output_dir,
        progress=args.progress,
    )
    print(f"r53_2_status={report.r53_2_status}")
    print(f"r53_2_decision={report.r53_2_decision}")
    print(f"version={report.version}")
    print(f"source_r53_1_report_loaded={report.source_r53_1_report_loaded}")
    print(f"source_r53_1_attribution_contract_passed={report.source_r53_1_attribution_contract_passed}")
    print(f"source_directional_sample_count={report.source_directional_sample_count}")
    print(f"train_sample_count={report.train_sample_count}")
    print(f"holdout_sample_count_ignored={report.holdout_sample_count_ignored}")
    print(f"train_only_candidate_construction_used={report.train_only_candidate_construction_used}")
    print(f"holdout_metrics_calculated={report.holdout_metrics_calculated}")
    print(f"candidate_rule_count={report.candidate_rule_count}")
    print(f"constructed_candidate_count={report.constructed_candidate_count}")
    print(f"oos_review_eligible_candidate_count={report.oos_review_eligible_candidate_count}")
    print(f"train_condition_seed_count={report.train_condition_seed_count}")
    print(f"candidate_construction_contract_passed={report.candidate_construction_contract_passed}")
    print(f"next_step_allowed={report.next_step_allowed}")
    print(f"paper_start_allowed={report.paper_start_allowed}")
    print(f"real_order_created={report.real_order_created}")
    print(f"runtime_parameters_published={report.runtime_parameters_published}")
    print(f"blocker_summary={report.blocker_summary}")
    print(f"warning_summary={report.warning_summary}")
    return report


if __name__ == "__main__":
    main()
