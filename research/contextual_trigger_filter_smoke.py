"""CleanFull v0.45.3.5 Contextual Trigger Filter Smoke.

Consumes approved professional triple-barrier event labels from v0.45.3.4 and
adds contextual filtering only. This is not a strategy runtime, not a backtest,
and not an execution module.

Boundary: no network, no API key, no private endpoints, no orders, no live
trading, no strategy router, no ML, no EV, no Kelly, no leverage.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_ROOT / "config" / "contextual_trigger_filter_smoke.json"


class ContextualTriggerFilterError(ValueError):
    """Raised when contextual trigger filter smoke cannot run safely."""


@dataclass(frozen=True)
class Candle:
    symbol: str
    timeframe: str
    open_time: int
    open_time_utc: str
    open: float
    high: float
    low: float
    close: float
    volume: float


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _progress(enabled: bool, message: str) -> None:
    if enabled:
        print(f"[CleanFull 45.3.5] {message}", flush=True)


def _load_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ContextualTriggerFilterError(f"Missing JSON config: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ContextualTriggerFilterError(f"Invalid JSON config: {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ContextualTriggerFilterError(f"JSON config must contain an object: {path}")
    return data


def _safe_path(value: str, field_name: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ContextualTriggerFilterError(f"{field_name} must be a non-empty project-relative path")
    cleaned = value.strip().replace("\\", "/")
    path = Path(cleaned)
    if path.is_absolute() or ".." in path.parts or ":" in cleaned:
        raise ContextualTriggerFilterError(f"{field_name} must stay inside project")
    return PROJECT_ROOT / path


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True, default=str), encoding="utf-8")


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames: list[str] = []
    for row in rows:
        for key in row.keys():
            if key not in fieldnames:
                fieldnames.append(key)
    with path.open("w", encoding="utf-8", newline="") as handle:
        if not fieldnames:
            handle.write("")
            return
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _read_csv(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise ContextualTriggerFilterError(f"Missing source event labels: {path}")
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if math.isnan(number) or math.isinf(number):
        return default
    return number


def _to_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _mean(values: Iterable[float], default: float = 0.0) -> float:
    values_list = list(values)
    if not values_list:
        return default
    return sum(values_list) / len(values_list)


def _std(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    avg = _mean(values)
    return math.sqrt(max(sum((v - avg) ** 2 for v in values) / (len(values) - 1), 0.0))


def _read_candles(path: Path, symbol: str, timeframe: str) -> list[Candle]:
    candles: list[Candle] = []
    if not path.exists():
        return candles
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            open_time = _to_int(row.get("open_time"), -1)
            open_price = _to_float(row.get("open"), -1.0)
            high = _to_float(row.get("high"), -1.0)
            low = _to_float(row.get("low"), -1.0)
            close = _to_float(row.get("close"), -1.0)
            volume = _to_float(row.get("volume"), -1.0)
            if open_time < 0 or open_price <= 0 or close <= 0 or volume < 0:
                continue
            if high < max(open_price, close) or low > min(open_price, close):
                continue
            candles.append(Candle(symbol, timeframe, open_time, row.get("open_time_utc", ""), open_price, high, low, close, volume))
    candles.sort(key=lambda item: item.open_time)
    return candles


def _discover_candle_file(data_dir: Path, symbol: str, timeframe: str, template: str, recursive: bool) -> Path | None:
    direct = data_dir / template.format(symbol=symbol, timeframe=timeframe)
    if direct.exists():
        return direct
    direct_alt = data_dir / f"{symbol}_{timeframe}.csv"
    if direct_alt.exists():
        return direct_alt
    if not recursive:
        return None
    patterns = [f"{symbol}_{timeframe}.csv", f"*{symbol}*{timeframe}*.csv"]
    for pattern in patterns:
        matches = sorted(data_dir.rglob(pattern))
        if matches:
            return matches[0]
    return None


def _load_candles_for_events(events: list[dict[str, Any]], config: dict[str, Any], progress: bool) -> dict[tuple[str, str], list[Candle]]:
    source_policy = config["source_policy"]
    data_dir = _safe_path(source_policy["source_data_directory"], "source_data_directory")
    template = str(source_policy.get("csv_filename_glob", "{symbol}_{timeframe}.csv"))
    recursive = bool(source_policy.get("fallback_recursive_csv_discovery", True))
    if not data_dir.exists():
        raise ContextualTriggerFilterError(f"Missing candle data directory: {data_dir}")
    pairs = sorted({(str(row.get("symbol", "")), str(row.get("timeframe", ""))) for row in events})
    grouped: dict[tuple[str, str], list[Candle]] = {}
    for symbol, timeframe in pairs:
        if not symbol or not timeframe:
            continue
        path = _discover_candle_file(data_dir, symbol, timeframe, template, recursive)
        if path is None:
            continue
        candles = _read_candles(path, symbol, timeframe)
        if candles:
            grouped[(symbol, timeframe)] = candles
            _progress(progress, f"loaded context candles {symbol} {timeframe}: {len(candles)}")
    return grouped


def _index_by_open_time(candles: list[Candle]) -> dict[int, int]:
    return {candle.open_time: idx for idx, candle in enumerate(candles)}


def _true_ranges(candles: list[Candle]) -> list[float]:
    ranges: list[float] = []
    prev_close: float | None = None
    for candle in candles:
        if prev_close is None:
            tr = candle.high - candle.low
        else:
            tr = max(candle.high - candle.low, abs(candle.high - prev_close), abs(candle.low - prev_close))
        ranges.append(max(tr, 0.0))
        prev_close = candle.close
    return ranges


def _directional_efficiency(closes: list[float]) -> float:
    if len(closes) < 2:
        return 0.0
    net = abs(closes[-1] - closes[0])
    path = sum(abs(b - a) for a, b in zip(closes, closes[1:]))
    return net / max(path, 1e-12)


def _context_features(row: dict[str, Any], candles: list[Candle], index: int, policy: dict[str, Any]) -> dict[str, float]:
    candle = candles[index]
    direction = str(row.get("direction", "LONG"))
    volume_window = int(policy.get("recent_volume_window", 20))
    range_window = int(policy.get("range_window", 36))
    compression_window = int(policy.get("compression_window", 48))

    start_range = max(0, index - range_window)
    start_compression = max(0, index - compression_window)
    prior = candles[start_range:index] if index > start_range else candles[max(0, index - 1):index]
    prior_compression = candles[start_compression:index] if index > start_compression else prior
    recent_volumes = [c.volume for c in candles[max(0, index - volume_window):index]]
    baseline_volume = max(_mean(recent_volumes, candle.volume), 1e-12)
    volume_ratio = candle.volume / baseline_volume

    rng_high = max([c.high for c in prior], default=candle.high)
    rng_low = min([c.low for c in prior], default=candle.low)
    rng_width = max(rng_high - rng_low, 1e-12)
    avg_close = max(_mean([c.close for c in prior], candle.close), 1e-12)
    range_width_percent = rng_width / avg_close * 100.0
    range_position = (candle.close - rng_low) / rng_width
    closes = [c.close for c in prior] + [candle.close]
    directional_eff = _directional_efficiency(closes)

    c_range = max(candle.high - candle.low, 1e-12)
    upper_wick_ratio = max(candle.high - max(candle.open, candle.close), 0.0) / c_range
    lower_wick_ratio = max(min(candle.open, candle.close) - candle.low, 0.0) / c_range

    if prior:
        sweep_low = 1.0 if candle.low <= min(c.low for c in prior) else 0.0
        sweep_high = 1.0 if candle.high >= max(c.high for c in prior) else 0.0
    else:
        sweep_low = sweep_high = 0.0

    close_location = (candle.close - candle.low) / c_range
    if direction == "LONG":
        sweep_recovery = 1.0 if sweep_low and close_location >= float(policy.get("sweep_close_recovery_ratio", 0.35)) else 0.0
        breakout = 1.0 if candle.close > rng_high else 0.0
        near_range_edge = 1.0 if range_position <= float(policy.get("range_edge_zone", 0.22)) else 0.0
    else:
        sweep_recovery = 1.0 if sweep_high and close_location <= 1.0 - float(policy.get("sweep_close_recovery_ratio", 0.35)) else 0.0
        breakout = 1.0 if candle.close < rng_low else 0.0
        near_range_edge = 1.0 if range_position >= 1.0 - float(policy.get("range_edge_zone", 0.22)) else 0.0

    compression_high = max([c.high for c in prior_compression], default=candle.high)
    compression_low = min([c.low for c in prior_compression], default=candle.low)
    compression_width_percent = (compression_high - compression_low) / max(candle.close, 1e-12) * 100.0
    trs = _true_ranges(prior_compression + [candle])
    if len(trs) >= 8:
        recent_atr = _mean(trs[-6:])
        baseline_atr = max(_mean(trs[:-6]), 1e-12)
        atr_ratio = recent_atr / baseline_atr
    else:
        atr_ratio = 1.0

    return {
        "volume_ratio": round(volume_ratio, 6),
        "upper_wick_ratio": round(upper_wick_ratio, 6),
        "lower_wick_ratio": round(lower_wick_ratio, 6),
        "sweep_low": sweep_low,
        "sweep_high": sweep_high,
        "sweep_recovery": sweep_recovery,
        "breakout": breakout,
        "compression_width_percent": round(compression_width_percent, 6),
        "atr_ratio": round(atr_ratio, 6),
        "range_width_percent": round(range_width_percent, 6),
        "range_position": round(range_position, 6),
        "directional_efficiency": round(directional_eff, 6),
        "near_range_edge": near_range_edge,
        "z_score_abs": abs(_to_float(row.get("z_score"), 0.0)),
        "label": float(_to_int(row.get("label"), 0)),
        "net_return_bps": _to_float(row.get("net_return_bps"), 0.0),
    }


def _evaluate_context(row: dict[str, Any], candles: list[Candle], index: int, policy: dict[str, Any]) -> dict[str, Any]:
    features = _context_features(row, candles, index, policy)
    direction = str(row.get("direction", "LONG"))
    wick_ratio = features["lower_wick_ratio"] if direction == "LONG" else features["upper_wick_ratio"]

    contexts: list[str] = []
    reasons: list[str] = []

    if wick_ratio >= float(policy["wick_min_ratio"]) and features["sweep_recovery"] >= 1.0:
        contexts.append("WICK_LIQUIDITY_SWEEP")
    else:
        reasons.append("NO_WICK_SWEEP_CONTEXT")

    if features["breakout"] >= 1.0 and features["volume_ratio"] >= float(policy["breakout_min_volume_ratio"]):
        contexts.append("BREAKOUT_VOLUME_CONFIRMATION")
    else:
        reasons.append("NO_BREAKOUT_VOLUME_CONFIRMATION")

    if (
        features["compression_width_percent"] <= float(policy["compression_max_range_percent"])
        and features["atr_ratio"] <= float(policy["compression_max_atr_ratio"])
    ):
        contexts.append("COMPRESSION_BREAKOUT_SETUP")
    else:
        reasons.append("NO_COMPRESSION_SETUP")

    z = _to_float(row.get("z_score"), 0.0)
    z_threshold = float(policy["cross_sectional_z_threshold"])
    if (direction == "LONG" and z >= z_threshold) or (direction == "SHORT" and z <= -z_threshold):
        contexts.append("CROSS_SECTIONAL_TOP_GAINER")
    else:
        reasons.append("NO_CROSS_SECTIONAL_STRENGTH")

    range_ok = (
        float(policy["range_min_width_percent"]) <= features["range_width_percent"] <= float(policy["range_max_width_percent"])
        and features["directional_efficiency"] <= float(policy["range_max_directional_efficiency"])
        and features["near_range_edge"] >= 1.0
        and features["breakout"] < 1.0
    )
    if range_ok:
        contexts.append("RANGE_MEAN_REVERSION_CONTEXT")
    else:
        reasons.append("NO_INTACT_RANGE_EDGE_CONTEXT")

    accepted = len(contexts) > 0
    return {
        **features,
        "context_accepted": accepted,
        "context_family_count": len(contexts),
        "context_tags": ",".join(contexts),
        "context_rejection_reasons": "" if accepted else ",".join(reasons),
    }


def _summarize(rows: list[dict[str, Any]], fields: list[str]) -> list[dict[str, Any]]:
    buckets: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    for row in rows:
        key = tuple(row.get(field, "") for field in fields)
        buckets.setdefault(key, []).append(row)
    output: list[dict[str, Any]] = []
    total = max(len(rows), 1)
    for key, bucket in sorted(buckets.items()):
        item = {fields[i]: key[i] for i in range(len(fields))}
        positives = [r for r in bucket if int(r.get("label", 0)) == 1]
        negatives = [r for r in bucket if int(r.get("label", 0)) == -1]
        accepted = [r for r in bucket if str(r.get("context_accepted")) == "True"]
        item.update({
            "event_count": len(bucket),
            "share_percent": round(len(bucket) / total * 100.0, 6),
            "accepted_count": len(accepted),
            "positive_label_count": len(positives),
            "negative_label_count": len(negatives),
            "positive_label_share_percent": round(len(positives) / max(len(bucket), 1) * 100.0, 6),
            "avg_net_return_bps": round(_mean([_to_float(r.get("net_return_bps"), 0.0) for r in bucket]), 6),
        })
        output.append(item)
    return output


def _rejection_summary(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    counts: dict[str, int] = {}
    rejected = [row for row in rows if not bool(row.get("context_accepted"))]
    for row in rejected:
        for reason in str(row.get("context_rejection_reasons", "")).split(","):
            if reason:
                counts[reason] = counts.get(reason, 0) + 1
    total = max(len(rejected), 1)
    return [
        {"rejection_reason": reason, "event_count": count, "share_percent": round(count / total * 100.0, 6)}
        for reason, count in sorted(counts.items(), key=lambda item: item[1], reverse=True)
    ]


def run_contextual_trigger_filter_smoke(
    *,
    overwrite: bool = False,
    progress: bool = False,
    smoke: bool = True,
    config_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    config = config_override or _load_json(CONFIG_PATH)
    source_policy = config["source_policy"]
    output_policy = config["output_policy"]
    filter_policy = config["filter_policy"]

    source_labels_path = _safe_path(source_policy["source_event_labels_path"], "source_event_labels_path")
    source_events = _read_csv(source_labels_path)
    if len(source_events) < int(source_policy["minimum_source_event_labels"]):
        raise ContextualTriggerFilterError(f"Insufficient source event labels: {len(source_events)}")

    max_events = int(filter_policy.get("max_events_smoke", 0)) if smoke else 0
    if max_events:
        source_events = source_events[:max_events]

    grouped = _load_candles_for_events(source_events, config, progress)
    if not grouped:
        raise ContextualTriggerFilterError("No local candle data loaded for contextual filtering")
    index_maps = {pair: _index_by_open_time(candles) for pair, candles in grouped.items()}

    run_dir = _safe_path(output_policy["memory_report_directory"], "memory_report_directory") / output_policy["run_id"]
    if run_dir.exists() and overwrite:
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)

    filtered_rows: list[dict[str, Any]] = []
    missing_context_candle_count = 0
    for row in source_events:
        symbol = str(row.get("symbol", ""))
        timeframe = str(row.get("timeframe", ""))
        pair = (symbol, timeframe)
        candles = grouped.get(pair)
        if not candles:
            missing_context_candle_count += 1
            continue
        signal_time = _to_int(row.get("signal_time"), -1)
        idx = index_maps[pair].get(signal_time)
        if idx is None:
            signal_index = _to_int(row.get("signal_index"), -1)
            idx = signal_index if 0 <= signal_index < len(candles) else None
        if idx is None:
            missing_context_candle_count += 1
            continue
        ctx = _evaluate_context(row, candles, idx, filter_policy)
        out = dict(row)
        out.update(ctx)
        filtered_rows.append(out)

    evaluated_count = len(filtered_rows)
    if evaluated_count < int(source_policy["minimum_evaluated_events_smoke"]):
        raise ContextualTriggerFilterError(f"Insufficient evaluated contextual events: {evaluated_count}")

    accepted = [r for r in filtered_rows if bool(r.get("context_accepted"))]
    rejected = [r for r in filtered_rows if not bool(r.get("context_accepted"))]
    accepted_positive = [r for r in accepted if int(r.get("label", 0)) == 1]
    accepted_negative = [r for r in accepted if int(r.get("label", 0)) == -1]
    rejected_positive = [r for r in rejected if int(r.get("label", 0)) == 1]
    context_tags = sorted({tag for r in accepted for tag in str(r.get("context_tags", "")).split(",") if tag})

    accepted_share = round(len(accepted) / max(evaluated_count, 1) * 100.0, 6)
    rejection_share = round(len(rejected) / max(evaluated_count, 1) * 100.0, 6)
    accepted_positive_share = round(len(accepted_positive) / max(len(accepted), 1) * 100.0, 6)
    rejected_positive_share = round(len(rejected_positive) / max(len(rejected), 1) * 100.0, 6)

    coverage_passed = evaluated_count >= int(source_policy["minimum_evaluated_events_smoke"])
    distribution_usable = (
        coverage_passed
        and len(accepted) >= int(filter_policy["minimum_context_accepted_events"])
        and len(context_tags) >= int(filter_policy["minimum_context_family_count"])
        and float(filter_policy["minimum_rejection_share_percent"]) <= rejection_share <= float(filter_policy["maximum_rejection_share_percent"])
        and len(accepted_positive) > 0
        and len(accepted_negative) > 0
    )

    decision = (
        "CONTEXTUAL_TRIGGER_FILTER_READY_FOR_CONTEXT_EXPECTANCY_REVIEW"
        if distribution_usable
        else "CONTEXTUAL_TRIGGER_FILTER_COMPLETED_HELD_CALIBRATION_REQUIRED"
    )

    blockers: list[str] = []
    if not coverage_passed:
        blockers.append("INSUFFICIENT_CONTEXT_EVALUATION_COVERAGE")
    if len(accepted) < int(filter_policy["minimum_context_accepted_events"]):
        blockers.append("INSUFFICIENT_CONTEXT_ACCEPTED_EVENTS")
    if len(context_tags) < int(filter_policy["minimum_context_family_count"]):
        blockers.append("INSUFFICIENT_CONTEXT_FAMILY_DIVERSITY")
    if not (float(filter_policy["minimum_rejection_share_percent"]) <= rejection_share <= float(filter_policy["maximum_rejection_share_percent"])):
        blockers.append("REJECTION_SHARE_OUTSIDE_REVIEW_RANGE")
    if not accepted_positive or not accepted_negative:
        blockers.append("ACCEPTED_LABEL_DISTRIBUTION_NOT_USABLE")

    summary = _summarize(filtered_rows, ["context_accepted"])
    context_summary = _summarize(filtered_rows, ["context_tags"])
    symbol_timeframe_summary = _summarize(filtered_rows, ["symbol", "timeframe", "context_accepted"])
    rejection_summary = _rejection_summary(filtered_rows)

    report: dict[str, Any] = {
        "context_filter_status": "CONTEXTUAL_TRIGGER_FILTER_SMOKE_COMPLETED",
        "context_filter_decision": decision,
        "version": config["version"],
        "step": config["step"],
        "smoke_mode": smoke,
        "source_event_label_count": len(source_events),
        "evaluated_event_count": evaluated_count,
        "missing_context_candle_count": missing_context_candle_count,
        "accepted_context_event_count": len(accepted),
        "rejected_context_event_count": len(rejected),
        "accepted_context_share_percent": accepted_share,
        "rejected_context_share_percent": rejection_share,
        "accepted_positive_label_count": len(accepted_positive),
        "accepted_negative_label_count": len(accepted_negative),
        "accepted_positive_label_share_percent": accepted_positive_share,
        "rejected_positive_label_share_percent": rejected_positive_share,
        "context_family_count": len(context_tags),
        "context_families_detected": context_tags,
        "coverage_passed": coverage_passed,
        "distribution_usable": distribution_usable,
        "contextual_trigger_filter_ready": distribution_usable,
        "next_context_expectancy_review_allowed": distribution_usable,
        "next_heavy_backtest_required_now": False,
        "strategy_runtime_enabled": False,
        "backtest_engine_enabled": False,
        "network_used": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "ml_introduced": False,
        "ev_introduced": False,
        "kelly_introduced": False,
        "leverage_execution_introduced": False,
        "blocker_summary": blockers,
        "report_path": str(run_dir / output_policy["report_filename"]),
        "filtered_events_path": str(run_dir / output_policy["filtered_events_filename"]),
        "summary_path": str(run_dir / output_policy["summary_filename"]),
        "symbol_timeframe_summary_path": str(run_dir / output_policy["symbol_timeframe_summary_filename"]),
        "rejection_reasons_path": str(run_dir / output_policy["rejection_reasons_filename"]),
        "created_at_utc": _utc_now(),
    }

    _write_json(run_dir / output_policy["report_filename"], report)
    _write_csv(run_dir / output_policy["filtered_events_filename"], filtered_rows)
    _write_csv(run_dir / output_policy["summary_filename"], summary + context_summary)
    _write_csv(run_dir / output_policy["symbol_timeframe_summary_filename"], symbol_timeframe_summary)
    _write_csv(run_dir / output_policy["rejection_reasons_filename"], rejection_summary)
    return report


def _print_report(report: dict[str, Any]) -> None:
    print("CLEANFULL_4535_CONTEXTUAL_TRIGGER_FILTER_SMOKE")
    keys = [
        "context_filter_status",
        "context_filter_decision",
        "smoke_mode",
        "source_event_label_count",
        "evaluated_event_count",
        "missing_context_candle_count",
        "accepted_context_event_count",
        "rejected_context_event_count",
        "accepted_context_share_percent",
        "rejected_context_share_percent",
        "accepted_positive_label_count",
        "accepted_negative_label_count",
        "accepted_positive_label_share_percent",
        "rejected_positive_label_share_percent",
        "context_family_count",
        "context_families_detected",
        "coverage_passed",
        "distribution_usable",
        "contextual_trigger_filter_ready",
        "next_context_expectancy_review_allowed",
        "next_heavy_backtest_required_now",
        "blocker_summary",
        "report_path",
        "filtered_events_path",
        "summary_path",
        "symbol_timeframe_summary_path",
        "rejection_reasons_path",
    ]
    for key in keys:
        print(f"{key}={report.get(key)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CleanFull v0.45.3.5 contextual trigger filter smoke")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = run_contextual_trigger_filter_smoke(overwrite=args.overwrite, progress=args.progress, smoke=args.smoke)
    except ContextualTriggerFilterError as exc:
        print("CLEANFULL_4535_CONTEXTUAL_TRIGGER_FILTER_SMOKE")
        print("context_filter_status=CONTEXTUAL_TRIGGER_FILTER_SMOKE_FAILED")
        print("context_filter_decision=CONTEXTUAL_TRIGGER_FILTER_SOURCE_OR_FILTER_ERROR")
        print(f"error={exc}")
        return 1
    _print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
