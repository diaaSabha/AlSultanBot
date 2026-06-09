"""Condition labeler diagnostic.

This module labels market windows. It is not a strategy test, not a PnL test,
and not a runtime trading component.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Sequence

from core.canonical_contracts import ConditionTag
from data.candle import Candle
from data.csv_loader import group_by_symbol_timeframe, load_local_matrix

MS_PER_DAY = 86_400_000


@dataclass(frozen=True)
class ConditionFeatures:
    symbol: str
    timeframe: str
    window_start_time: int
    window_end_time: int
    condition_tag: str
    reason: str
    btc_condition_tag: str
    range_width_percent: float
    directional_efficiency: float
    trend_slope_percent: float
    atr_ratio: float
    volume_ratio: float
    boundary_pressure: float
    boundary_touch_count: int
    realized_volatility_per_candle_percent: float
    window_realized_volatility_percent: float
    wick_noise_ratio: float
    direction_flip_count: int


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _std(values: Sequence[float]) -> float:
    if len(values) < 2:
        return 0.0
    avg = _mean(values)
    return math.sqrt(sum((item - avg) ** 2 for item in values) / (len(values) - 1))


def _true_ranges(candles: Sequence[Candle]) -> list[float]:
    ranges: list[float] = []
    previous_close: Optional[float] = None
    for candle in candles:
        if previous_close is None:
            ranges.append(candle.high - candle.low)
        else:
            ranges.append(max(candle.high - candle.low, abs(candle.high - previous_close), abs(candle.low - previous_close)))
        previous_close = candle.close
    return ranges


def _direction_flip_count(closes: Sequence[float]) -> int:
    signs: list[int] = []
    for before, after in zip(closes, closes[1:]):
        diff = after - before
        if abs(diff) < 1e-12:
            continue
        signs.append(1 if diff > 0 else -1)
    return sum(1 for before, after in zip(signs, signs[1:]) if before != after)


def _nearest_btc_tag(end_time: int, btc_tags: dict[int, str], tolerance_ms: int) -> str:
    if not btc_tags:
        return "BTC_TAG_NOT_AVAILABLE"
    best_key = min(btc_tags, key=lambda item: abs(item - end_time))
    if abs(best_key - end_time) <= tolerance_ms:
        return btc_tags[best_key]
    return "BTC_TAG_NOT_ALIGNED"


def _label_window(candles: Sequence[Candle], config: dict) -> ConditionFeatures:
    if not candles:
        raise ValueError("cannot label empty window")
    symbol = candles[-1].symbol
    timeframe = candles[-1].timeframe
    closes = [candle.close for candle in candles]
    highs = [candle.high for candle in candles]
    lows = [candle.low for candle in candles]
    volumes = [candle.volume for candle in candles]
    high = max(highs)
    low = min(lows)
    avg_close = max(_mean(closes), 1e-12)
    width = max(high - low, 1e-12)
    range_width_percent = width / avg_close * 100.0
    total_move = abs(closes[-1] - closes[0])
    path_move = sum(abs(after - before) for before, after in zip(closes, closes[1:]))
    directional_efficiency = total_move / max(path_move, 1e-12)
    trend_slope_percent = (closes[-1] - closes[0]) / max(closes[0], 1e-12) * 100.0
    tr_values = _true_ranges(candles)
    current_atr = _mean(tr_values[-14:]) if tr_values else 0.0
    average_atr = _mean(tr_values) if tr_values else 0.0
    atr_ratio = current_atr / max(average_atr, 1e-12)
    recent_volume = _mean(volumes[-20:]) if volumes else 0.0
    baseline_volume = _mean(volumes[:-20]) if len(volumes) > 20 else _mean(volumes)
    volume_ratio = recent_volume / max(baseline_volume, 1e-12)
    distance_to_upper = (high - closes[-1]) / width
    distance_to_lower = (closes[-1] - low) / width
    boundary_pressure = 1.0 - min(distance_to_upper, distance_to_lower)
    boundary_band = min(max(width * 0.08, avg_close * 0.001), avg_close * 0.005)
    lower_touches = sum(1 for candle in candles if candle.low <= low + boundary_band)
    upper_touches = sum(1 for candle in candles if candle.high >= high - boundary_band)
    boundary_touch_count = min(lower_touches, upper_touches)
    returns = [(after / max(before, 1e-12)) - 1.0 for before, after in zip(closes, closes[1:])]
    realized_per_candle = _std(returns) * 100.0
    window_realized = _std(returns) * math.sqrt(max(len(returns), 1)) * 100.0
    candle_ranges = [max(candle.high - candle.low, 1e-12) for candle in candles]
    wick_scores = []
    for candle, candle_range in zip(candles, candle_ranges):
        body = abs(candle.close - candle.open)
        wick_scores.append(max(candle_range - body, 0.0) / candle_range)
    wick_noise_ratio = _mean(wick_scores)
    direction_flip_count = _direction_flip_count(closes)

    breakout_cfg = config["breakout"]
    range_cfg = config["range"]
    trend_cfg = config["trend"]
    chaos_cfg = config["chaos"]

    chaos_reasons: list[str] = []
    if atr_ratio >= chaos_cfg["min_atr_ratio"]:
        chaos_reasons.append("ATR_SHOCK")
    if wick_noise_ratio >= chaos_cfg["min_wick_noise_ratio"]:
        chaos_reasons.append("WICK_NOISE")
    if direction_flip_count >= chaos_cfg["min_flip_count"]:
        chaos_reasons.append("DIRECTION_FLIPS")

    is_breakout = (
        boundary_pressure >= breakout_cfg["min_boundary_pressure"]
        and volume_ratio >= breakout_cfg["min_volume_ratio"]
        and range_width_percent <= breakout_cfg["max_range_width_percent"]
    )
    is_trend = (
        directional_efficiency >= trend_cfg["min_directional_efficiency"]
        and abs(trend_slope_percent) >= trend_cfg["min_trend_slope_abs_percent"]
    )
    is_range = (
        directional_efficiency <= range_cfg["max_directional_efficiency"]
        and boundary_touch_count >= range_cfg["min_boundary_touch_count"]
        and range_width_percent <= range_cfg["max_range_width_percent"]
        and abs(trend_slope_percent) <= range_cfg["max_trend_slope_abs_percent"]
    )

    if chaos_reasons:
        tag = ConditionTag.CHAOS_OR_UNCLEAR.value
        reason = "+".join(chaos_reasons)
    elif is_breakout:
        tag = ConditionTag.BREAKOUT_BUILDUP.value
        reason = "BOUNDARY_PRESSURE_WITH_VOLUME"
    elif is_trend:
        tag = ConditionTag.TREND_CONTINUATION.value
        reason = "DIRECTIONAL_EFFICIENCY_AND_SLOPE"
    elif is_range:
        tag = ConditionTag.CONFIRMED_RANGE.value
        reason = "RANGE_WIDTH_TOUCHES_AND_LOW_EFFICIENCY"
    else:
        tag = ConditionTag.CHAOS_OR_UNCLEAR.value
        reason = "UNCLASSIFIED_LOW_CONFIDENCE"

    return ConditionFeatures(
        symbol=symbol,
        timeframe=timeframe,
        window_start_time=candles[0].open_time_ms,
        window_end_time=candles[-1].open_time_ms,
        condition_tag=tag,
        reason=reason,
        btc_condition_tag="BTC_SELF" if symbol == "BTCUSDT" else "BTC_TAG_PENDING",
        range_width_percent=range_width_percent,
        directional_efficiency=directional_efficiency,
        trend_slope_percent=trend_slope_percent,
        atr_ratio=atr_ratio,
        volume_ratio=volume_ratio,
        boundary_pressure=boundary_pressure,
        boundary_touch_count=boundary_touch_count,
        realized_volatility_per_candle_percent=realized_per_candle,
        window_realized_volatility_percent=window_realized,
        wick_noise_ratio=wick_noise_ratio,
        direction_flip_count=direction_flip_count,
    )


def build_condition_features(candles: Sequence[Candle], config: dict, smoke: bool = True, progress: bool = False) -> list[ConditionFeatures]:
    grouped = group_by_symbol_timeframe(candles)
    now = max((item.open_time_ms for item in candles), default=0)
    if smoke and now:
        cutoff = now - (int(config.get("lookback_days_smoke", 360)) * MS_PER_DAY)
        grouped = {key: [item for item in values if item.open_time_ms >= cutoff] for key, values in grouped.items()}
    features: list[ConditionFeatures] = []
    label_cfg = config["condition_labeler"] if "condition_labeler" in config else config
    btc_tags_by_timeframe: dict[str, dict[int, str]] = {}
    for (symbol, timeframe), values in grouped.items():
        if symbol != "BTCUSDT":
            continue
        window_size = int(label_cfg["window_bars"].get(timeframe, 168))
        step = int(label_cfg["step_bars"].get(timeframe, 24))
        if len(values) < window_size:
            continue
        btc_tags_by_timeframe.setdefault(timeframe, {})
        for start in range(0, len(values) - window_size + 1, step):
            feature = _label_window(values[start:start + window_size], label_cfg)
            btc_tags_by_timeframe[timeframe][feature.window_end_time] = feature.condition_tag
    counter = 0
    for (symbol, timeframe), values in sorted(grouped.items()):
        window_size = int(label_cfg["window_bars"].get(timeframe, 168))
        step = int(label_cfg["step_bars"].get(timeframe, 24))
        if len(values) < window_size:
            continue
        tolerance_ms = {"1h": 3_600_000, "15m": 3_600_000, "5m": 3_600_000}.get(timeframe, 3_600_000)
        for start in range(0, len(values) - window_size + 1, step):
            feature = _label_window(values[start:start + window_size], label_cfg)
            btc_tag = "BTC_SELF" if symbol == "BTCUSDT" else _nearest_btc_tag(feature.window_end_time, btc_tags_by_timeframe.get(timeframe, {}), tolerance_ms)
            features.append(ConditionFeatures(**{**asdict(feature), "btc_condition_tag": btc_tag}))
            counter += 1
            if progress and counter in {1, 100, 500, 1000}:
                print(f"[condition_labeler] labeled_windows={counter}")
    return features


def write_outputs(features: Sequence[ConditionFeatures], output_dir: Path) -> dict[str, object]:
    output_dir.mkdir(parents=True, exist_ok=True)
    matrix_path = output_dir / "condition_labeler_matrix.csv"
    summary_path = output_dir / "condition_labeler_summary.json"
    rows = [asdict(item) for item in features]
    if rows:
        with matrix_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
    counts = {tag.value: 0 for tag in ConditionTag}
    for item in features:
        counts[item.condition_tag] = counts.get(item.condition_tag, 0) + 1
    total = len(features)
    actionable = counts.get(ConditionTag.CONFIRMED_RANGE.value, 0) + counts.get(ConditionTag.TREND_CONTINUATION.value, 0) + counts.get(ConditionTag.BREAKOUT_BUILDUP.value, 0)
    summary = {
        "condition_labeling_status": "CONDITION_LABELER_SMOKE_COMPLETED" if total else "CONDITION_LABELER_SMOKE_FAILED",
        "condition_labeling_decision": "CONDITION_LABELER_READY_FOR_CONDITION_GATED_TRIGGER_SMOKE" if total else "CONDITION_LABELER_FAILED_NO_WINDOWS",
        "condition_window_count": total,
        "confirmed_range_count": counts.get(ConditionTag.CONFIRMED_RANGE.value, 0),
        "trend_continuation_count": counts.get(ConditionTag.TREND_CONTINUATION.value, 0),
        "breakout_buildup_count": counts.get(ConditionTag.BREAKOUT_BUILDUP.value, 0),
        "chaos_or_unclear_count": counts.get(ConditionTag.CHAOS_OR_UNCLEAR.value, 0),
        "actionable_condition_count": actionable,
        "actionable_window_share_percent": (actionable / total * 100.0) if total else 0.0,
        "chaos_or_unclear_share_percent": (counts.get(ConditionTag.CHAOS_OR_UNCLEAR.value, 0) / total * 100.0) if total else 0.0,
        "coverage_passed": total > 0,
        "distribution_usable": total > 0 and actionable > 0,
        "condition_labeler_ready": total > 0 and actionable > 0,
        "next_condition_gated_trigger_smoke_allowed_for_review": total > 0 and actionable > 0,
        "next_heavy_backtest_required_now": False,
        "matrix_path": str(matrix_path),
    }
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def load_settings() -> dict:
    with Path("config/settings.json").open("r", encoding="utf-8") as handle:
        return json.load(handle)


def run_condition_labeler(overwrite: bool = False, progress: bool = False, smoke: bool = True) -> dict[str, object]:
    settings = load_settings()
    input_dir = Path(settings["data"]["historical_matrix_directory"])
    output_dir = Path("memory/condition_labeler_smoke") / "LOCAL-CLEAN-FULL-CONDITION-LABELER"
    if overwrite and output_dir.exists():
        shutil.rmtree(output_dir)
    candles = load_local_matrix(input_dir)
    if progress:
        print(f"[condition_labeler] files_dir={input_dir} candles_loaded={len(candles)}")
    if not candles:
        summary = {
            "condition_labeling_status": "CONDITION_LABELER_SMOKE_FAILED",
            "condition_labeling_decision": "CONDITION_LABELER_FAILED_SOURCE_NOT_FOUND",
            "error": "No local historical CSV candles found. Copy Step45.1 r2 data first.",
            "next_heavy_backtest_required_now": False,
        }
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "condition_labeler_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        return summary
    features = build_condition_features(candles, settings, smoke=smoke, progress=progress)
    return write_outputs(features, output_dir)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    summary = run_condition_labeler(overwrite=args.overwrite, progress=args.progress, smoke=args.smoke or True)
    print("CLEAN_FULL_CONDITION_LABELER_SMOKE")
    for key, value in summary.items():
        print(f"{key}={value}")


if __name__ == "__main__":
    main()
