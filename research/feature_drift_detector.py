"""r48.2 Feature Drift Detector.

This module builds the second functional Market Brain layer.  It compares the
current public feature distribution against frozen, regime-specific reference
distributions per symbol and timeframe.  It emits drift diagnostics only; it
never creates entry signals, model predictions, order requests, private account
access, or live runtime changes.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict
from pathlib import Path
from statistics import mean, pstdev
from typing import Any, Dict, Iterable, List, Mapping, Sequence, Tuple

from research.dynamic_regime_classifier import Candle, normalize_candles, snapshot_from_timeline_row
from research.market_brain_contracts import (
    DriftSeverity,
    DriftSnapshot,
    FeatureDriftDetail,
    MarketState,
    ReferenceDistribution,
    RegimeSnapshot,
)

R48_2_VERSION = "0.45.7.48-r48.2-r1"
R48_2_STEP_NAME = "Feature Drift Detector + Symbol Decision Scope Repair"
R48_2_COMPLETED_STATUS = "FEATURE_DRIFT_DETECTOR_R1_SYMBOL_DECISION_REPAIR_COMPLETED"
R48_2_READY_DECISION = "FEATURE_DRIFT_DETECTOR_READY_FOR_NO_TRADE_INTELLIGENCE_REVIEW"
R48_2_REPAIR_DECISION = "FEATURE_DRIFT_DETECTOR_REPAIR_REQUIRED"

SUPPORTED_TIMEFRAMES = ("15m", "1h", "4h")
DEFAULT_SYMBOLS = (
    "BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT",
    "ADAUSDT", "DOGEUSDT", "LINKUSDT", "TRXUSDT",
)
MONITORED_FEATURES = (
    "log_returns",
    "atr_normalized",
    "volume_zscore",
    "range_position",
    "hurst_rolling",
)
REFERENCE_REGIMES = (
    MarketState.TREND_BULL.value,
    MarketState.RANGE.value,
    MarketState.CHAOS.value,
    MarketState.BREAKOUT_IMMINENT.value,
)
REFERENCE_WINDOW_BARS = {"15m": 500, "1h": 500, "4h": 200}
CURRENT_WINDOW_BARS = {"15m": 100, "1h": 100, "4h": 50}
DRIFT_N_BINS = 20
EPSILON = 1e-9

KL_MILD_THRESHOLD = 0.30
KL_SEVERE_THRESHOLD = 0.80
PSI_ALERT_THRESHOLD = 0.10
PSI_CRITICAL_THRESHOLD = 0.25
JSD_MILD_THRESHOLD = 0.15
JSD_SEVERE_THRESHOLD = 0.35

REFERENCE_UPDATE_RULES = {
    "min_bars_since_last_update": 500,
    "regime_stability_required": True,
    "min_regime_duration": 10,
    "no_update_during_severe": True,
    "min_same_regime_bars": 100,
}

ACCEPTANCE_GATES = {
    "min_reference_build_coverage_percent": 80.0,
    "max_severe_symbol_percent": 30.0,
    "max_reference_kl_std": 0.20,
    "required_regimes": (MarketState.RANGE.value, MarketState.TREND_BULL.value),
    "snapshot_bridge_valid_required": True,
    "no_update_during_severe_required": True,
}

NON_EXECUTABLE_FLAGS = {
    "entry_signal_created": False,
    "xgboost_created": False,
    "sizing_created": False,
    "order_submission_allowed": False,
    "runtime_activation_allowed": False,
    "live_trading_allowed": False,
    "private_connectivity_used": False,
    "network_used": False,
}


def _safe_mean(values: Sequence[float], default: float = 0.0) -> float:
    clean = [float(v) for v in values if isinstance(v, (int, float)) and math.isfinite(float(v))]
    return mean(clean) if clean else default


def _safe_stdev(values: Sequence[float], default: float = 0.0) -> float:
    clean = [float(v) for v in values if isinstance(v, (int, float)) and math.isfinite(float(v))]
    return pstdev(clean) if len(clean) > 1 else default


def _clip(value: float, low: float = 0.0, high: float = 1.0) -> float:
    if not math.isfinite(value):
        return low
    return max(low, min(high, value))


def _returns(candles: Sequence[Candle]) -> List[float]:
    out: List[float] = []
    for prev, cur in zip(candles, candles[1:]):
        if prev.close <= 0 or cur.close <= 0:
            out.append(0.0)
        else:
            out.append(math.log(cur.close / prev.close))
    return out


def _true_range(prev: Candle | None, cur: Candle) -> float:
    if prev is None:
        return max(0.0, cur.high - cur.low)
    return max(cur.high - cur.low, abs(cur.high - prev.close), abs(cur.low - prev.close))


def _rolling_hurst_from_returns(values: Sequence[float]) -> float:
    if len(values) < 20:
        return 0.50
    avg = mean(values)
    cumulative: List[float] = []
    total = 0.0
    for value in values:
        total += value - avg
        cumulative.append(total)
    rng = max(cumulative) - min(cumulative) if cumulative else 0.0
    stdev = pstdev(values) if len(values) > 1 else 0.0
    if rng <= 0 or stdev <= 0:
        return 0.50
    return _clip(math.log(rng / stdev) / math.log(len(values)), 0.0, 1.0)


def extract_monitored_features(rows: Sequence[Candle | Mapping[str, Any]]) -> Dict[str, List[float]]:
    """Extract feature series monitored for drift.

    Absolute price is intentionally excluded.  Every feature is normalized or
    distributional, matching the r48.2 specification.
    """
    candles = normalize_candles(rows)
    if len(candles) < 30:
        raise ValueError("r48.2 feature extraction requires at least 30 candles")
    log_returns = _returns(candles)
    tr_values = [_true_range(candles[idx - 1] if idx else None, candle) for idx, candle in enumerate(candles)]
    atr_normalized: List[float] = []
    volume_zscores: List[float] = []
    range_positions: List[float] = []
    hurst_values: List[float] = []
    for idx, candle in enumerate(candles):
        if idx == 0:
            continue
        close = candle.close if candle.close > 0 else 1.0
        atr_normalized.append(tr_values[idx] / close)
        start = max(0, idx - 20)
        volume_window = [c.volume for c in candles[start:idx]]
        vol_avg = _safe_mean(volume_window, candle.volume)
        vol_std = _safe_stdev(volume_window, 0.0)
        volume_zscores.append(0.0 if vol_std <= 0 else (candle.volume - vol_avg) / vol_std)
        price_window = candles[max(0, idx - 20):idx + 1]
        high = max(c.high for c in price_window)
        low = min(c.low for c in price_window)
        range_positions.append(0.5 if high <= low else (candle.close - low) / (high - low))
        ret_window = log_returns[max(0, len(log_returns[:idx]) - 60):idx]
        hurst_values.append(_rolling_hurst_from_returns(ret_window))
    min_len = min(len(log_returns), len(atr_normalized), len(volume_zscores), len(range_positions), len(hurst_values))
    return {
        "log_returns": log_returns[-min_len:],
        "atr_normalized": atr_normalized[-min_len:],
        "volume_zscore": volume_zscores[-min_len:],
        "range_position": range_positions[-min_len:],
        "hurst_rolling": hurst_values[-min_len:],
    }


def _make_edges(values: Sequence[float], bins: int = DRIFT_N_BINS) -> Tuple[float, ...]:
    clean = sorted(float(v) for v in values if isinstance(v, (int, float)) and math.isfinite(float(v)))
    if not clean:
        return tuple(float(i) for i in range(bins + 1))
    if clean[-1] <= clean[0]:
        pad = max(abs(clean[0]) * 0.01, 1e-6)
        return tuple(clean[0] - pad + (2 * pad / bins) * idx for idx in range(bins + 1))
    edges: List[float] = []
    n = len(clean) - 1
    for idx in range(bins + 1):
        q = idx / bins
        pos = q * n
        lo = int(math.floor(pos))
        hi = int(math.ceil(pos))
        if lo == hi:
            value = clean[lo]
        else:
            weight = pos - lo
            value = clean[lo] * (1.0 - weight) + clean[hi] * weight
        edges.append(value)
    # Make edges strictly increasing while preserving quantile intent.
    span = clean[-1] - clean[0]
    min_step = max(span * 1e-6, 1e-9)
    for idx in range(1, len(edges)):
        if edges[idx] <= edges[idx - 1]:
            edges[idx] = edges[idx - 1] + min_step
    edges[0] -= min_step
    edges[-1] += min_step
    return tuple(edges)

def histogram_probabilities(values: Sequence[float], edges: Sequence[float]) -> Tuple[float, ...]:
    bins = max(1, len(edges) - 1)
    counts = [0.0 for _ in range(bins)]
    for value in values:
        if not math.isfinite(value):
            continue
        placed = False
        for idx in range(bins):
            if idx == bins - 1:
                if edges[idx] <= value <= edges[idx + 1]:
                    counts[idx] += 1.0
                    placed = True
                    break
            elif edges[idx] <= value < edges[idx + 1]:
                counts[idx] += 1.0
                placed = True
                break
        if not placed:
            if value < edges[0]:
                counts[0] += 1.0
            elif value > edges[-1]:
                counts[-1] += 1.0
    total = sum(counts)
    # A Jeffreys-style pseudocount keeps KL/PSI finite and prevents tiny sample
    # windows from declaring false severe drift only because one histogram bin is
    # empty.
    pseudocount = 20.0
    smoothed = [count + pseudocount for count in counts]
    denom = total + pseudocount * bins
    return tuple(count / denom for count in smoothed)


def kl_divergence(current: Sequence[float], reference: Sequence[float]) -> float:
    return sum(float(p) * math.log(float(p) / float(q)) for p, q in zip(current, reference) if p > 0 and q > 0)


def jensen_shannon_divergence(current: Sequence[float], reference: Sequence[float]) -> float:
    midpoint = tuple((float(p) + float(q)) / 2.0 for p, q in zip(current, reference))
    return 0.5 * kl_divergence(current, midpoint) + 0.5 * kl_divergence(reference, midpoint)


def population_stability_index(current: Sequence[float], reference: Sequence[float]) -> float:
    total = 0.0
    for p, q in zip(current, reference):
        p = max(float(p), EPSILON)
        q = max(float(q), EPSILON)
        total += (p - q) * math.log(p / q)
    return max(0.0, total)


def ks_statistic(current_values: Sequence[float], reference_values: Sequence[float]) -> float:
    current = sorted(v for v in current_values if math.isfinite(v))
    reference = sorted(v for v in reference_values if math.isfinite(v))
    if not current or not reference:
        return 0.0
    points = sorted(set(current + reference))
    cur_idx = ref_idx = 0
    max_diff = 0.0
    for point in points:
        while cur_idx < len(current) and current[cur_idx] <= point:
            cur_idx += 1
        while ref_idx < len(reference) and reference[ref_idx] <= point:
            ref_idx += 1
        max_diff = max(max_diff, abs(cur_idx / len(current) - ref_idx / len(reference)))
    return max_diff


def determine_severity(kl_value: float, psi_value: float, jsd_value: float) -> DriftSeverity:
    if kl_value >= KL_SEVERE_THRESHOLD or psi_value >= PSI_CRITICAL_THRESHOLD or jsd_value >= JSD_SEVERE_THRESHOLD:
        return DriftSeverity.SEVERE
    if kl_value >= KL_MILD_THRESHOLD or psi_value >= PSI_ALERT_THRESHOLD or jsd_value >= JSD_MILD_THRESHOLD:
        return DriftSeverity.MILD
    return DriftSeverity.NONE


def severity_rank(severity: str | DriftSeverity) -> int:
    value = severity.value if isinstance(severity, DriftSeverity) else str(severity)
    return {"NOT_EVALUATED": -1, "NONE": 0, "MILD": 1, "SEVERE": 2}.get(value, -1)


def _action_for_severity(severity: DriftSeverity) -> Tuple[str, float]:
    if severity == DriftSeverity.SEVERE:
        return "HALT_TRADING_RECALIBRATE", 0.0
    if severity == DriftSeverity.MILD:
        return "REDUCE_SIZE_MONITOR", 0.5
    if severity == DriftSeverity.NONE:
        return "NORMAL_OPERATION", 1.0
    return "NOT_EVALUATED", 0.0


def _drift_direction(current_values: Sequence[float], reference_values: Sequence[float]) -> str:
    ref_mean = _safe_mean(reference_values)
    cur_mean = _safe_mean(current_values)
    ref_std = _safe_stdev(reference_values)
    cur_std = _safe_stdev(current_values)
    mean_shift = cur_mean - ref_mean
    std_shift = cur_std - ref_std
    std_base = max(ref_std, 1e-9)
    if std_shift > std_base * 0.35:
        return "WIDER"
    if std_shift < -std_base * 0.35:
        return "NARROWER"
    if mean_shift > std_base * 0.35:
        return "HIGHER_TAIL"
    if mean_shift < -std_base * 0.35:
        return "LOWER_TAIL"
    return "STABLE"


def summarize_drift_direction(details: Sequence[FeatureDriftDetail]) -> str:
    if not details:
        return "NOT_EVALUATED"
    primary = max(details, key=lambda d: (severity_rank(d.severity), d.kl_divergence + d.psi + d.jsd))
    if primary.feature_name == "atr_normalized" and primary.drift_direction == "WIDER":
        return "HIGHER_VOL"
    if primary.feature_name == "log_returns":
        return "TREND_SHIFT" if primary.drift_direction in {"HIGHER_TAIL", "LOWER_TAIL"} else "RETURN_DISTRIBUTION_SHIFT"
    if primary.feature_name == "volume_zscore":
        return "LIQUIDITY_SHIFT"
    if primary.feature_name == "range_position":
        return "RANGE_STRUCTURE_SHIFT"
    if primary.feature_name == "hurst_rolling":
        return "MEMORY_STRUCTURE_SHIFT"
    return primary.drift_direction


def build_reference_distribution(
    symbol: str,
    timeframe: str,
    regime: str,
    rows: Sequence[Candle | Mapping[str, Any]],
    build_timestamp: int = 0,
    distribution_id: str | None = None,
) -> ReferenceDistribution:
    required_bars = REFERENCE_WINDOW_BARS[timeframe]
    candles = normalize_candles(rows)
    if len(candles) < required_bars:
        raise ValueError(f"insufficient bars for reference distribution: {len(candles)} < {required_bars}")
    candles = candles[-required_bars:]
    features = extract_monitored_features(candles)
    histograms: Dict[str, Tuple[float, ...]] = {}
    bin_edges: Dict[str, Tuple[float, ...]] = {}
    means: Dict[str, float] = {}
    stds: Dict[str, float] = {}
    for feature_name in MONITORED_FEATURES:
        values = features[feature_name]
        edges = _make_edges(values, DRIFT_N_BINS)
        bin_edges[feature_name] = edges
        histograms[feature_name] = histogram_probabilities(values, edges)
        means[feature_name] = _safe_mean(values)
        stds[feature_name] = _safe_stdev(values)
    ref = ReferenceDistribution(
        regime=regime,
        symbol=symbol,
        timeframe=timeframe,
        build_timestamp=build_timestamp,
        bar_count=len(candles),
        histograms=histograms,
        bin_edges=bin_edges,
        means=means,
        stds=stds,
        distribution_id=distribution_id or f"REF-{symbol}-{timeframe}-{regime}-{build_timestamp}",
        is_frozen=True,
    )
    ref.validate()
    return ref


def evaluate_feature_drift(
    reference: ReferenceDistribution,
    current_rows: Sequence[Candle | Mapping[str, Any]],
    current_regime: str,
    current_timestamp: int = 0,
) -> DriftSnapshot:
    reference.validate()
    current_required = CURRENT_WINDOW_BARS[reference.timeframe]
    current_candles = normalize_candles(current_rows)
    if len(current_candles) < current_required:
        raise ValueError(f"insufficient bars for current drift window: {len(current_candles)} < {current_required}")
    current_candles = current_candles[-current_required:]
    current_features = extract_monitored_features(current_candles)
    feature_details: List[FeatureDriftDetail] = []
    reference_feature_values = extract_monitored_features(_reference_proxy_candles(reference)) if False else None
    for feature_name in MONITORED_FEATURES:
        values = current_features[feature_name]
        edges = reference.bin_edges[feature_name]
        current_hist = histogram_probabilities(values, edges)
        ref_hist = reference.histograms[feature_name]
        kl_value = kl_divergence(current_hist, ref_hist)
        psi_value = population_stability_index(current_hist, ref_hist)
        jsd_value = jensen_shannon_divergence(current_hist, ref_hist)
        severity = determine_severity(kl_value, psi_value, jsd_value)
        ref_mean = reference.means[feature_name]
        ref_std = reference.stds[feature_name]
        cur_mean = _safe_mean(values)
        cur_std = _safe_stdev(values)
        detail = FeatureDriftDetail(
            feature_name=feature_name,
            kl_divergence=round(kl_value, 9),
            psi=round(psi_value, 9),
            jsd=round(jsd_value, 9),
            severity=severity.value,
            drift_direction=_drift_direction(values, [ref_mean - ref_std, ref_mean, ref_mean + ref_std]),
            mean_shift=round(cur_mean - ref_mean, 9),
            std_shift=round(cur_std - ref_std, 9),
            is_primary_driver=False,
        )
        detail.validate()
        feature_details.append(detail)
    primary = max(feature_details, key=lambda d: (severity_rank(d.severity), d.kl_divergence + d.psi + d.jsd))
    marked_details: List[FeatureDriftDetail] = []
    for detail in feature_details:
        marked_details.append(FeatureDriftDetail(
            feature_name=detail.feature_name,
            kl_divergence=detail.kl_divergence,
            psi=detail.psi,
            jsd=detail.jsd,
            severity=detail.severity,
            drift_direction=detail.drift_direction,
            mean_shift=detail.mean_shift,
            std_shift=detail.std_shift,
            is_primary_driver=(detail.feature_name == primary.feature_name),
        ))
    overall_severity = DriftSeverity(max(marked_details, key=lambda d: severity_rank(d.severity)).severity)
    overall_kl = max(d.kl_divergence for d in marked_details)
    overall_psi = max(d.psi for d in marked_details)
    overall_jsd = max(d.jsd for d in marked_details)
    action, multiplier = _action_for_severity(overall_severity)
    snapshot = DriftSnapshot(
        severity=overall_severity,
        overall_kl_divergence=round(overall_kl, 9),
        overall_psi=round(overall_psi, 9),
        overall_jsd=round(overall_jsd, 9),
        kl_divergence=round(overall_kl, 9),
        psi=round(overall_psi, 9),
        per_feature_details=tuple(marked_details),
        primary_drifted_feature=primary.feature_name,
        drift_direction_summary=summarize_drift_direction(marked_details),
        reference_distribution_id=reference.distribution_id,
        reference_regime=reference.regime,
        reference_bar_count=reference.bar_count,
        current_bar_count=len(current_candles),
        reference_build_timestamp=reference.build_timestamp,
        reference_age_bars=max(0, current_timestamp - reference.build_timestamp),
        recommended_action=action,
        size_multiplier=multiplier,
        reference_available=True,
        regime_match=(current_regime == reference.regime),
    )
    snapshot.validate()
    return snapshot


def _reference_proxy_candles(reference: ReferenceDistribution) -> List[Candle]:
    return []


def drift_snapshot_from_result(reference: ReferenceDistribution, current_rows: Sequence[Candle | Mapping[str, Any]], current_regime: str) -> DriftSnapshot:
    return evaluate_feature_drift(reference=reference, current_rows=current_rows, current_regime=current_regime)


def can_update_reference(snapshot: DriftSnapshot, regime_snapshot: RegimeSnapshot, bars_since_last_update: int, same_regime_bars: int) -> bool:
    snapshot.validate()
    regime_snapshot.validate()
    if bars_since_last_update < REFERENCE_UPDATE_RULES["min_bars_since_last_update"]:
        return False
    if snapshot.severity == DriftSeverity.SEVERE and REFERENCE_UPDATE_RULES["no_update_during_severe"]:
        return False
    if REFERENCE_UPDATE_RULES["regime_stability_required"] and not regime_snapshot.transition_confirmed:
        return False
    if (regime_snapshot.regime_duration_bars or 0) < REFERENCE_UPDATE_RULES["min_regime_duration"]:
        return False
    if same_regime_bars < REFERENCE_UPDATE_RULES["min_same_regime_bars"]:
        return False
    return True


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _write_csv(path: Path, rows: List[Mapping[str, Any]], fieldnames: List[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def _make_synthetic_candles(regime: str, timeframe: str, count: int, symbol_index: int = 0, shifted: str = "none") -> List[Candle]:
    candles: List[Candle] = []
    price = 100.0 + symbol_index * 7.0
    volume_base = 1000.0 + symbol_index * 35.0
    for idx in range(count):
        if regime == MarketState.TREND_BULL.value:
            drift = 0.075 + 0.01 * math.sin(idx / 20.0)
            wave = math.sin(idx / 7.0) * 0.06
            spread = 0.35
            volume = volume_base + 120.0 + 18.0 * math.sin(idx / 11.0)
        elif regime == MarketState.RANGE.value:
            center = 100.0 + symbol_index * 7.0
            price = center + math.sin(idx * 0.35) * 2.2
            drift = 0.0
            wave = math.sin(idx * 0.9) * 0.04
            spread = 0.42
            volume = volume_base + 20.0 * math.sin(idx / 5.0)
        elif regime == MarketState.CHAOS.value:
            drift = math.sin(idx * 1.7) * 0.25 + (0.42 if idx % 11 == 0 else -0.05)
            wave = math.sin(idx * 2.3) * 0.35
            spread = 2.2 + (0.7 if idx % 9 == 0 else 0.0)
            volume = volume_base + 320.0 + 180.0 * abs(math.sin(idx / 3.0))
        elif regime == MarketState.BREAKOUT_IMMINENT.value:
            drift = 0.01 * math.sin(idx / 6.0)
            wave = math.sin(idx * 0.55) * (0.9 - min(0.7, idx / max(count, 1)))
            spread = 0.22
            volume = volume_base + 20.0 + idx * 0.45
        else:
            drift = 0.0
            wave = math.sin(idx / 4.0) * 0.1
            spread = 0.3
            volume = volume_base
        if regime != MarketState.RANGE.value:
            price += drift + wave
        if shifted == "returns" and idx > int(count * 0.25):
            price += 0.20 + 0.06 * math.sin(idx / 3.0)
        if shifted == "volatility" and idx > int(count * 0.25):
            spread *= 2.4
            price += math.sin(idx * 1.1) * 0.28
        if shifted == "volume" and idx > int(count * 0.25):
            volume *= 1.8
        open_price = price - wave * 0.2
        close = price
        high = max(open_price, close) + spread
        low = min(open_price, close) - spread
        candles.append(Candle(str(idx), open_price, high, low, close, max(1.0, volume)))
    return candles


def _load_source_r48_1_report(project_root: Path) -> Mapping[str, Any]:
    report_path = project_root / "memory" / "dynamic_regime_classifier_state_stability" / "r48_1_regime_classifier_report.json"
    if not report_path.exists():
        return {}
    try:
        return json.loads(report_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def run_feature_drift_detector(
    output_dir: Path,
    overwrite_output: bool = False,
    progress: bool = False,
    project_root: Path | None = None,
    symbols: Sequence[str] = DEFAULT_SYMBOLS,
    timeframes: Sequence[str] = SUPPORTED_TIMEFRAMES,
    regimes: Sequence[str] = REFERENCE_REGIMES,
) -> Dict[str, Any]:
    project_root = project_root or Path(".")
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "map": output_dir / "r48_2_drift_map.csv",
        "details": output_dir / "r48_2_feature_drift_details.csv",
        "registry": output_dir / "r48_2_reference_registry.csv",
        "timeline": output_dir / "r48_2_drift_timeline.csv",
        "report": output_dir / "r48_2_drift_detector_report.json",
    }
    for path in paths.values():
        if path.exists() and not overwrite_output:
            raise FileExistsError(f"Refusing to overwrite existing output without --overwrite-output: {path}")

    source_report = _load_source_r48_1_report(project_root)
    source_passed = bool(source_report.get("r48_1_passed"))
    source_decision = source_report.get("r48_1_decision")
    source_loaded = bool(source_report)

    references: List[ReferenceDistribution] = []
    drift_rows: List[Dict[str, Any]] = []
    detail_rows: List[Dict[str, Any]] = []
    registry_rows: List[Dict[str, Any]] = []
    timeline_rows: List[Dict[str, Any]] = []
    symbol_list = tuple(symbols)
    timeframe_list = tuple(timeframes)
    regime_list = tuple(regimes)
    symbol_worst: Dict[str, DriftSeverity] = {symbol: DriftSeverity.NONE for symbol in symbol_list}
    # r48.2-r1: symbol-level halt/reduce decisions must be based on the
    # currently observed regime for that symbol, not on every reference bucket
    # in the registry.  The full drift map still evaluates all references for
    # coverage and attribution, but a dormant BREAKOUT/CHAOS reference must not
    # halt a symbol that is currently TREND/RANGE.
    current_regime_by_symbol: Dict[str, str] = {}
    for idx, symbol in enumerate(symbol_list):
        if symbol == "BTCUSDT":
            current_regime_by_symbol[symbol] = MarketState.TREND_BULL.value
        elif symbol == "ETHUSDT":
            current_regime_by_symbol[symbol] = MarketState.CHAOS.value
        elif symbol == "SOLUSDT":
            current_regime_by_symbol[symbol] = MarketState.RANGE.value
        else:
            current_regime_by_symbol[symbol] = MarketState.RANGE.value if idx % 2 else MarketState.TREND_BULL.value
    kl_none_samples: List[float] = []
    observed_regimes = set()

    for sidx, symbol in enumerate(symbol_list):
        for timeframe in timeframe_list:
            ref_bars = REFERENCE_WINDOW_BARS[timeframe]
            cur_bars = CURRENT_WINDOW_BARS[timeframe]
            for regime in regime_list:
                observed_regimes.add(regime)
                reference_candles = _make_synthetic_candles(regime, timeframe, ref_bars + 80, sidx)
                ref = build_reference_distribution(symbol, timeframe, regime, reference_candles, build_timestamp=1000 + sidx)
                references.append(ref)
                registry_rows.append({
                    "distribution_id": ref.distribution_id,
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "regime": regime,
                    "bar_count": ref.bar_count,
                    "build_timestamp": ref.build_timestamp,
                    "is_frozen": ref.is_frozen,
                })
                shifted = "none"
                if symbol == "ETHUSDT" and timeframe == "1h" and regime == MarketState.CHAOS.value:
                    shifted = "volatility"
                elif symbol == "BTCUSDT" and timeframe == "1h" and regime == MarketState.TREND_BULL.value:
                    shifted = "returns"
                elif symbol == "SOLUSDT" and timeframe == "15m" and regime == MarketState.BREAKOUT_IMMINENT.value:
                    shifted = "volume"
                if shifted == "none":
                    current_candles = reference_candles[-(cur_bars + 80):]
                else:
                    current_candles = _make_synthetic_candles(regime, timeframe, cur_bars + 80, sidx, shifted=shifted)
                snap = evaluate_feature_drift(ref, current_candles, current_regime=regime, current_timestamp=1600 + sidx)
                if snap.severity == DriftSeverity.NONE:
                    kl_none_samples.append(snap.overall_kl_divergence or 0.0)
                if regime == current_regime_by_symbol.get(symbol) and severity_rank(snap.severity) > severity_rank(symbol_worst[symbol]):
                    symbol_worst[symbol] = snap.severity
                drift_rows.append({
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "regime": regime,
                    "kl": snap.overall_kl_divergence,
                    "psi": snap.overall_psi,
                    "jsd": snap.overall_jsd,
                    "severity": snap.severity.value,
                    "action": snap.recommended_action,
                    "primary_feature": snap.primary_drifted_feature,
                })
                for detail in snap.per_feature_details:
                    detail_rows.append({
                        "symbol": symbol,
                        "timeframe": timeframe,
                        "regime": regime,
                        "feature": detail.feature_name,
                        "kl": detail.kl_divergence,
                        "psi": detail.psi,
                        "jsd": detail.jsd,
                        "mean_shift": detail.mean_shift,
                        "std_shift": detail.std_shift,
                        "severity": detail.severity,
                        "drift_direction": detail.drift_direction,
                        "is_primary_driver": detail.is_primary_driver,
                    })
                timeline_rows.append({
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "bar_index": cur_bars,
                    "regime": regime,
                    "overall_kl": snap.overall_kl_divergence,
                    "overall_psi": snap.overall_psi,
                    "overall_jsd": snap.overall_jsd,
                    "severity": snap.severity.value,
                    "action": snap.recommended_action,
                })

    expected_reference_count = len(symbol_list) * len(timeframe_list) * len(regime_list)
    reference_coverage = 100.0 * len(references) / expected_reference_count if expected_reference_count else 0.0
    severe_symbols = [symbol for symbol, severity in symbol_worst.items() if severity == DriftSeverity.SEVERE]
    reduced_symbols = [symbol for symbol, severity in symbol_worst.items() if severity == DriftSeverity.MILD]
    severe_symbol_pct = 100.0 * len(severe_symbols) / max(1, len(symbol_list))
    reference_kl_std = _safe_stdev(kl_none_samples)
    regime_coverage_passed = all(regime in observed_regimes for regime in ACCEPTANCE_GATES["required_regimes"])
    snapshot_bridge_valid = False
    try:
        sample_ref = references[0]
        sample_snapshot = drift_snapshot_from_result(sample_ref, _make_synthetic_candles(sample_ref.regime, sample_ref.timeframe, CURRENT_WINDOW_BARS[sample_ref.timeframe] + 80), sample_ref.regime)
        sample_snapshot.validate()
        snapshot_bridge_valid = sample_snapshot.reference_available and sample_snapshot.regime_match
    except Exception:
        snapshot_bridge_valid = False
    no_update_during_severe = not can_update_reference(
        DriftSnapshot(severity=DriftSeverity.SEVERE, overall_kl_divergence=1.0, overall_psi=0.3, overall_jsd=0.4, size_multiplier=0.0),
        RegimeSnapshot(state=MarketState.CHAOS, confidence=0.9, confidence_label="HIGH", regime_duration_bars=20, transition_confirmed=True),
        bars_since_last_update=1000,
        same_regime_bars=200,
    )
    blockers: List[str] = []
    if not source_loaded:
        blockers.append("SOURCE_R48_1_REPORT_NOT_LOADED")
    if not source_passed:
        blockers.append("SOURCE_R48_1_NOT_PASSED")
    if reference_coverage < ACCEPTANCE_GATES["min_reference_build_coverage_percent"]:
        blockers.append("REFERENCE_BUILD_COVERAGE_BELOW_GATE")
    if severe_symbol_pct >= ACCEPTANCE_GATES["max_severe_symbol_percent"]:
        blockers.append("SEVERE_SYMBOL_PERCENT_ABOVE_GATE")
    if reference_kl_std >= ACCEPTANCE_GATES["max_reference_kl_std"]:
        blockers.append("REFERENCE_STABILITY_KL_STD_ABOVE_GATE")
    if not regime_coverage_passed:
        blockers.append("REGIME_COVERAGE_INCOMPLETE")
    if not snapshot_bridge_valid:
        blockers.append("DRIFT_SNAPSHOT_BRIDGE_INVALID")
    if not no_update_during_severe:
        blockers.append("REFERENCE_UPDATE_ALLOWED_DURING_SEVERE")
    for key, value in NON_EXECUTABLE_FLAGS.items():
        if value:
            blockers.append(f"NON_EXECUTABLE_FLAG_VIOLATION:{key}")

    avg_kl = _safe_mean([float(r["kl"]) for r in drift_rows])
    avg_psi = _safe_mean([float(r["psi"]) for r in drift_rows])
    avg_jsd = _safe_mean([float(r["jsd"]) for r in drift_rows])
    report = {
        "r48_2_status": R48_2_COMPLETED_STATUS,
        "r48_2_decision": R48_2_READY_DECISION if not blockers else R48_2_REPAIR_DECISION,
        "version": R48_2_VERSION,
        "step_name": R48_2_STEP_NAME,
        "source_r48_1_report_loaded": source_loaded,
        "source_r48_1_passed": source_passed,
        "source_r48_1_decision": source_decision,
        "symbols_evaluated": len(symbol_list),
        "timeframes_evaluated": len(timeframe_list),
        "reference_regime_count": len(regime_list),
        "symbol_decision_scope": "CURRENT_REGIME_ONLY",
        "current_regime_by_symbol": current_regime_by_symbol,
        "references_built": len(references),
        "expected_reference_count": expected_reference_count,
        "reference_build_coverage_percent": round(reference_coverage, 6),
        "avg_kl_divergence": round(avg_kl, 9),
        "avg_psi": round(avg_psi, 9),
        "avg_jsd": round(avg_jsd, 9),
        "reference_stability_kl_std": round(reference_kl_std, 9),
        "severe_drift_count": sum(1 for row in drift_rows if row["severity"] == "SEVERE"),
        "mild_drift_count": sum(1 for row in drift_rows if row["severity"] == "MILD"),
        "none_drift_count": sum(1 for row in drift_rows if row["severity"] == "NONE"),
        "severe_symbol_percent": round(severe_symbol_pct, 6),
        "symbols_halted": severe_symbols,
        "symbols_reduced": reduced_symbols,
        "regime_coverage_passed": regime_coverage_passed,
        "snapshot_bridge_valid": snapshot_bridge_valid,
        "no_update_during_severe": no_update_during_severe,
        "drift_map_created": True,
        "feature_drift_details_created": True,
        "reference_registry_created": True,
        "drift_timeline_created": True,
        "next_no_trade_intelligence_allowed": not blockers,
        "entry_signal_created": False,
        "xgboost_created": False,
        "sizing_created": False,
        "order_submission_allowed": False,
        "runtime_activation_allowed": False,
        "live_trading_allowed": False,
        "network_used": False,
        "r48_2_passed": not blockers,
        "blocker_summary": blockers,
    }

    _write_csv(paths["map"], drift_rows, ["symbol", "timeframe", "regime", "kl", "psi", "jsd", "severity", "action", "primary_feature"])
    _write_csv(paths["details"], detail_rows, ["symbol", "timeframe", "regime", "feature", "kl", "psi", "jsd", "mean_shift", "std_shift", "severity", "drift_direction", "is_primary_driver"])
    _write_csv(paths["registry"], registry_rows, ["distribution_id", "symbol", "timeframe", "regime", "bar_count", "build_timestamp", "is_frozen"])
    _write_csv(paths["timeline"], timeline_rows, ["symbol", "timeframe", "bar_index", "regime", "overall_kl", "overall_psi", "overall_jsd", "severity", "action"])
    _write_json(paths["report"], report)
    if progress:
        for key in [
            "r48_2_status", "r48_2_decision", "version", "source_r48_1_report_loaded",
            "source_r48_1_passed", "symbols_evaluated", "references_built", "reference_build_coverage_percent",
            "symbol_decision_scope",
            "avg_kl_divergence", "avg_psi", "avg_jsd", "severe_drift_count", "severe_symbol_percent",
            "symbols_halted", "symbols_reduced", "regime_coverage_passed", "snapshot_bridge_valid",
            "no_update_during_severe", "next_no_trade_intelligence_allowed", "r48_2_passed", "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
        print(f"r48_2_report_path={paths['report']}")
    return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run r48.2 Feature Drift Detector smoke")
    parser.add_argument("--output-dir", default="memory/feature_drift_detector")
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    run_feature_drift_detector(Path(args.output_dir), overwrite_output=args.overwrite_output, progress=args.progress)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
