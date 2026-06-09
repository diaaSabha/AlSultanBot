
"""CleanFull v0.45.3.5 Professional Triple Barrier Labeler Smoke.

This module labels uniformly sampled research events using an ATR-adaptive
triple barrier. It is a labeling smoke test, not a strategy runtime.

Boundary: no network, no API key, no private endpoints, no orders, no live
trading, no strategy router, no ML, no EV, no Kelly, no leverage.

Canonical policy markers enforced by config:
- NEXT_BAR_OPEN_AFTER_SIGNAL_CLOSE
- CONSERVATIVE_STOP_FIRST_AND_FLAG_FOR_REVIEW
- UNIFORM_RESEARCH_EVENT_GRID_NOT_STRATEGY_TRIGGER
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import shutil
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_ROOT / "config" / "professional_triple_barrier_labeler_smoke.json"


class ProfessionalTripleBarrierLabelerError(ValueError):
    """Raised when the professional triple barrier labeler cannot run safely."""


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


@dataclass(frozen=True)
class EventLabel:
    event_id: str
    symbol: str
    timeframe: str
    direction: str
    signal_index: int
    entry_index: int
    exit_index: int
    signal_time: int
    signal_time_utc: str
    entry_time: int
    entry_time_utc: str
    exit_time: int
    exit_time_utc: str
    entry_price: float
    exit_price: float
    tp_price: float
    sl_price: float
    atr_at_entry: float
    horizon_bars: int
    exit_reason: str
    label: int
    ambiguous_touch: bool
    gross_return_bps: float
    net_return_bps: float
    gross_pnl_usd: float
    net_pnl_usd: float
    fee_drag_usd: float
    hurdle_bps_required: float
    z_score: float
    event_source: str


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ms_to_utc(ms: int | None) -> str:
    if ms is None:
        return ""
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat()


def _progress(enabled: bool, message: str) -> None:
    if enabled:
        print(f"[CleanFull 45.3.5] {message}", flush=True)


def _load_json(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ProfessionalTripleBarrierLabelerError(f"Missing config: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ProfessionalTripleBarrierLabelerError(f"Invalid JSON config: {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise ProfessionalTripleBarrierLabelerError(f"Config must be a JSON object: {path}")
    return payload


def _safe_path(value: str, field_name: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ProfessionalTripleBarrierLabelerError(f"{field_name} must be a non-empty project-relative path")
    cleaned = value.strip().replace("\\", "/")
    path = Path(cleaned)
    if path.is_absolute() or ".." in path.parts or ":" in cleaned:
        raise ProfessionalTripleBarrierLabelerError(f"{field_name} must stay inside the project")
    return PROJECT_ROOT / path


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True, default=str), encoding="utf-8")


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames: list[str] = []
    for row in rows:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)
    with path.open("w", encoding="utf-8", newline="") as handle:
        if not fieldnames:
            handle.write("")
            return
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _to_float(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return number


def _to_int(value: Any) -> int | None:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _mean(values: list[float], default: float = 0.0) -> float:
    return sum(values) / len(values) if values else default


def _std(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    avg = _mean(values)
    variance = sum((item - avg) ** 2 for item in values) / (len(values) - 1)
    return math.sqrt(max(variance, 0.0))


def _read_candles(path: Path, symbol: str, timeframe: str) -> list[Candle]:
    candles: list[Candle] = []
    if not path.exists():
        return candles
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            open_time = _to_int(row.get("open_time"))
            open_price = _to_float(row.get("open"))
            high = _to_float(row.get("high"))
            low = _to_float(row.get("low"))
            close = _to_float(row.get("close"))
            volume = _to_float(row.get("volume"))
            if None in {open_time, open_price, high, low, close, volume}:
                continue
            if open_price <= 0 or close <= 0 or volume < 0:  # type: ignore[operator]
                continue
            if high < max(open_price, close) or low > min(open_price, close):  # type: ignore[operator]
                continue
            candles.append(
                Candle(
                    symbol=symbol,
                    timeframe=timeframe,
                    open_time=int(open_time),  # type: ignore[arg-type]
                    open_time_utc=row.get("open_time_utc", _ms_to_utc(int(open_time))),  # type: ignore[arg-type]
                    open=float(open_price),  # type: ignore[arg-type]
                    high=float(high),  # type: ignore[arg-type]
                    low=float(low),  # type: ignore[arg-type]
                    close=float(close),  # type: ignore[arg-type]
                    volume=float(volume),  # type: ignore[arg-type]
                )
            )
    candles.sort(key=lambda item: item.open_time)
    return candles


def _filter_latest_days(candles: list[Candle], days: int) -> list[Candle]:
    if not candles:
        return []
    cutoff = candles[-1].open_time - int(days * 86_400_000)
    return [item for item in candles if item.open_time >= cutoff]


def _compute_atr(candles: list[Candle], period: int) -> list[float]:
    true_ranges: list[float] = []
    atrs: list[float] = []
    previous_close: float | None = None
    for candle in candles:
        if previous_close is None:
            true_range = candle.high - candle.low
        else:
            true_range = max(
                candle.high - candle.low,
                abs(candle.high - previous_close),
                abs(candle.low - previous_close),
            )
        true_ranges.append(max(true_range, 0.0))
        previous_close = candle.close
        if len(true_ranges) < period:
            atrs.append(0.0)
        elif len(true_ranges) == period:
            atrs.append(_mean(true_ranges))
        else:
            atrs.append((atrs[-1] * (period - 1) + true_ranges[-1]) / period)
    return atrs


def _build_cross_sectional_z_scores(grouped: dict[tuple[str, str], list[Candle]], lookback: int, minimum_symbols: int) -> dict[tuple[str, str, int], float]:
    by_tf_time: dict[tuple[str, int], list[tuple[str, float]]] = {}
    for (symbol, timeframe), candles in grouped.items():
        for index in range(lookback, len(candles)):
            current = candles[index]
            previous = candles[index - lookback]
            ret = (current.close / max(previous.close, 1e-12)) - 1.0
            by_tf_time.setdefault((timeframe, current.open_time), []).append((symbol, ret))
    z_scores: dict[tuple[str, str, int], float] = {}
    for (timeframe, open_time), entries in by_tf_time.items():
        returns = [ret for _, ret in entries]
        if len(returns) < minimum_symbols:
            for symbol, _ in entries:
                z_scores[(symbol, timeframe, open_time)] = 0.0
            continue
        avg = _mean(returns)
        std = max(_std(returns), 1e-12)
        for symbol, ret in entries:
            z_scores[(symbol, timeframe, open_time)] = (ret - avg) / std
    return z_scores


def _directional_return(direction: str, entry_price: float, exit_price: float) -> float:
    raw = (exit_price / max(entry_price, 1e-12)) - 1.0
    return raw if direction == "LONG" else -raw


def _label_event(
    *,
    candles: list[Candle],
    atrs: list[float],
    signal_index: int,
    direction: str,
    horizon_bars: int,
    tp_atr_multiplier: float,
    sl_atr_multiplier: float,
    round_trip_cost_bps: float,
    required_net_bps: float,
    notional_usd: float,
    z_score: float,
    event_source: str,
) -> EventLabel | None:
    entry_index = signal_index + 1
    if entry_index >= len(candles):
        return None
    max_exit = min(entry_index + horizon_bars, len(candles) - 1)
    if max_exit <= entry_index:
        return None
    entry = candles[entry_index]
    signal = candles[signal_index]
    entry_price = entry.open
    atr_at_entry = atrs[signal_index] if signal_index < len(atrs) else 0.0
    if atr_at_entry <= 0:
        atr_at_entry = entry_price * 0.005
    if direction == "LONG":
        tp_price = entry_price + (tp_atr_multiplier * atr_at_entry)
        sl_price = entry_price - (sl_atr_multiplier * atr_at_entry)
    else:
        tp_price = entry_price - (tp_atr_multiplier * atr_at_entry)
        sl_price = entry_price + (sl_atr_multiplier * atr_at_entry)

    exit_index = max_exit
    exit_price = candles[max_exit].close
    exit_reason = "TIME_LIMIT"
    ambiguous_touch = False

    for index in range(entry_index, max_exit + 1):
        candle = candles[index]
        if direction == "LONG":
            tp_hit = candle.high >= tp_price
            sl_hit = candle.low <= sl_price
        else:
            tp_hit = candle.low <= tp_price
            sl_hit = candle.high >= sl_price
        if tp_hit and sl_hit:
            ambiguous_touch = True
            exit_index = index
            exit_price = sl_price
            exit_reason = "AMBIGUOUS_STOP_FIRST"
            break
        if sl_hit:
            exit_index = index
            exit_price = sl_price
            exit_reason = "SL_HIT"
            break
        if tp_hit:
            exit_index = index
            exit_price = tp_price
            exit_reason = "TP_HIT"
            break

    gross_return = _directional_return(direction, entry_price, exit_price)
    net_return = gross_return - (round_trip_cost_bps / 10_000.0)
    gross_return_bps = gross_return * 10_000.0
    net_return_bps = net_return * 10_000.0

    if net_return_bps >= required_net_bps and exit_reason in {"TP_HIT", "TIME_LIMIT"}:
        label = 1
    elif net_return_bps >= required_net_bps and exit_reason == "AMBIGUOUS_STOP_FIRST":
        label = -1
    else:
        label = -1
        if exit_reason == "TIME_LIMIT" and gross_return_bps > 0:
            exit_reason = "SUB_HURDLE_GROSS_POSITIVE_FAILURE"
        elif exit_reason == "TIME_LIMIT":
            exit_reason = "TIME_LIMIT_NEGATIVE_OR_FLAT"

    event_id = f"{signal.symbol}-{signal.timeframe}-{direction}-{signal.open_time}"
    return EventLabel(
        event_id=event_id,
        symbol=signal.symbol,
        timeframe=signal.timeframe,
        direction=direction,
        signal_index=signal_index,
        entry_index=entry_index,
        exit_index=exit_index,
        signal_time=signal.open_time,
        signal_time_utc=signal.open_time_utc,
        entry_time=entry.open_time,
        entry_time_utc=entry.open_time_utc,
        exit_time=candles[exit_index].open_time,
        exit_time_utc=candles[exit_index].open_time_utc,
        entry_price=round(entry_price, 12),
        exit_price=round(exit_price, 12),
        tp_price=round(tp_price, 12),
        sl_price=round(sl_price, 12),
        atr_at_entry=round(atr_at_entry, 12),
        horizon_bars=horizon_bars,
        exit_reason=exit_reason,
        label=label,
        ambiguous_touch=ambiguous_touch,
        gross_return_bps=round(gross_return_bps, 6),
        net_return_bps=round(net_return_bps, 6),
        gross_pnl_usd=round(gross_return * notional_usd, 8),
        net_pnl_usd=round(net_return * notional_usd, 8),
        fee_drag_usd=round((round_trip_cost_bps / 10_000.0) * notional_usd, 8),
        hurdle_bps_required=round(required_net_bps, 6),
        z_score=round(z_score, 6),
        event_source=event_source,
    )


def _summarize(rows: list[dict[str, Any]], group_fields: list[str]) -> list[dict[str, Any]]:
    buckets: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    for row in rows:
        key = tuple(row.get(field, "") for field in group_fields)
        buckets.setdefault(key, []).append(row)
    output: list[dict[str, Any]] = []
    for key, items in sorted(buckets.items()):
        total = len(items)
        positives = [item for item in items if int(item["label"]) == 1]
        negatives = [item for item in items if int(item["label"]) == -1]
        ambiguous = [item for item in items if str(item["ambiguous_touch"]) == "True" or item["ambiguous_touch"] is True]
        net_returns = [float(item["net_return_bps"]) for item in items]
        item_out = {field: key[idx] for idx, field in enumerate(group_fields)}
        item_out.update({
            "event_label_count": total,
            "positive_label_count": len(positives),
            "negative_label_count": len(negatives),
            "positive_label_share_percent": round(len(positives) / max(total, 1) * 100.0, 6),
            "ambiguous_touch_count": len(ambiguous),
            "median_net_return_bps": round(sorted(net_returns)[len(net_returns)//2], 6) if net_returns else 0.0,
            "average_net_return_bps": round(_mean(net_returns), 6),
        })
        output.append(item_out)
    return output


def run_professional_triple_barrier_labeler_smoke(
    *,
    overwrite: bool = False,
    progress: bool = False,
    smoke: bool = True,
    config_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    config = config_override or _load_json(CONFIG_PATH)
    data_policy = config["data_policy"]
    labeling_policy = config["labeling_policy"]
    hurdle_policy = config["cost_hurdle_policy"]
    xsec_policy = config["cross_sectional_policy"]
    output_policy = config["output_policy"]

    data_dir = _safe_path(data_policy["source_data_directory"], "source_data_directory")
    if not data_dir.exists():
        raise ProfessionalTripleBarrierLabelerError(f"Missing source data directory: {data_dir}")

    run_dir = _safe_path(output_policy["memory_report_directory"], "memory_report_directory") / output_policy["run_id"]
    if run_dir.exists() and overwrite:
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)

    lookback_days = int(data_policy["smoke_lookback_days"] if smoke else data_policy["full_lookback_days"])
    template = data_policy["csv_filename_template"]
    grouped: dict[tuple[str, str], list[Candle]] = {}
    files_loaded = 0
    valid_candle_count = 0

    for symbol in list(data_policy["symbols"]):
        for timeframe in list(data_policy["timeframes"]):
            path = data_dir / template.format(symbol=symbol, timeframe=timeframe)
            candles = _filter_latest_days(_read_candles(path, symbol, timeframe), lookback_days)
            if candles:
                grouped[(symbol, timeframe)] = candles
                files_loaded += 1
                valid_candle_count += len(candles)
                _progress(progress, f"loaded {symbol} {timeframe}: {len(candles)} candles")

    if not grouped:
        raise ProfessionalTripleBarrierLabelerError("No local Binance candle data loaded")

    atr_period = int(labeling_policy["atr_period"])
    atrs_by_pair = {key: _compute_atr(candles, atr_period) for key, candles in grouped.items()}
    z_scores = _build_cross_sectional_z_scores(
        grouped,
        int(xsec_policy["z_score_lookback_bars"]),
        int(xsec_policy["minimum_symbols_per_timestamp"]),
    )

    event_labels: list[dict[str, Any]] = []
    ambiguous_rows: list[dict[str, Any]] = []
    event_source = str(labeling_policy["event_source"])
    round_trip_cost_bps = float(hurdle_policy["round_trip_cost_bps"])
    required_net_bps = float(hurdle_policy["required_net_bps"])
    notional = float(hurdle_policy["notional_usd_per_event"])

    for (symbol, timeframe), candles in sorted(grouped.items()):
        step_bars = int(labeling_policy["event_step_bars_by_timeframe"].get(timeframe, 24))
        horizon_bars = int(labeling_policy["horizon_bars_by_timeframe"].get(timeframe, 12))
        max_events = int(labeling_policy["max_events_per_cell_smoke"] if smoke else labeling_policy["max_events_per_cell_full"])
        atrs = atrs_by_pair[(symbol, timeframe)]
        produced_for_cell = 0
        start_index = max(atr_period + 2, step_bars)
        end_index = len(candles) - horizon_bars - 2
        for signal_index in range(start_index, max(end_index, start_index), step_bars):
            for direction in list(labeling_policy["directions"]):
                z_value = z_scores.get((symbol, timeframe, candles[signal_index].open_time), 0.0)
                label = _label_event(
                    candles=candles,
                    atrs=atrs,
                    signal_index=signal_index,
                    direction=direction,
                    horizon_bars=horizon_bars,
                    tp_atr_multiplier=float(labeling_policy["tp_atr_multiplier"]),
                    sl_atr_multiplier=float(labeling_policy["sl_atr_multiplier"]),
                    round_trip_cost_bps=round_trip_cost_bps,
                    required_net_bps=required_net_bps,
                    notional_usd=notional,
                    z_score=z_value,
                    event_source=event_source,
                )
                if label is None:
                    continue
                row = asdict(label)
                event_labels.append(row)
                if label.ambiguous_touch:
                    ambiguous_rows.append(row)
                produced_for_cell += 1
                if max_events and produced_for_cell >= max_events:
                    break
            if max_events and produced_for_cell >= max_events:
                break
        _progress(progress, f"labeled {symbol} {timeframe}: events={produced_for_cell}")

    summary = _summarize(event_labels, ["direction"])
    symbol_tf_summary = _summarize(event_labels, ["symbol", "timeframe", "direction"])

    event_count = len(event_labels)
    positive_count = sum(1 for row in event_labels if int(row["label"]) == 1)
    negative_count = sum(1 for row in event_labels if int(row["label"]) == -1)
    neutral_count = sum(1 for row in event_labels if int(row["label"]) == 0)
    tp_count = sum(1 for row in event_labels if row["exit_reason"] == "TP_HIT")
    sl_count = sum(1 for row in event_labels if row["exit_reason"] == "SL_HIT")
    ambiguous_count = len(ambiguous_rows)
    hurdle_fail_count = sum(1 for row in event_labels if "HURDLE" in str(row["exit_reason"]))
    time_limit_count = sum(1 for row in event_labels if str(row["exit_reason"]).startswith("TIME_LIMIT") or str(row["exit_reason"]).startswith("SUB_HURDLE"))
    positive_share = positive_count / max(event_count, 1) * 100.0
    ambiguous_share = ambiguous_count / max(event_count, 1) * 100.0

    coverage_passed = files_loaded >= int(data_policy["minimum_files_loaded_smoke"]) and event_count >= int(data_policy["minimum_event_labels_smoke"])
    distribution_usable = coverage_passed and positive_count > 0 and negative_count > 0 and ambiguous_share < 50.0
    decision = "PROFESSIONAL_TRIPLE_BARRIER_LABELER_READY_FOR_CONTEXT_FILTER_SMOKE" if distribution_usable else "PROFESSIONAL_TRIPLE_BARRIER_LABELER_HELD_LABEL_DISTRIBUTION_REVIEW_REQUIRED"

    blockers: list[str] = []
    if not coverage_passed:
        blockers.append("INSUFFICIENT_EVENT_LABEL_COVERAGE")
    if positive_count == 0:
        blockers.append("NO_POSITIVE_LABELS_AFTER_HURDLE")
    if negative_count == 0:
        blockers.append("NO_NEGATIVE_LABELS_AFTER_HURDLE")
    if ambiguous_share >= 50.0:
        blockers.append("AMBIGUOUS_TOUCH_SHARE_TOO_HIGH")

    report = {
        "labeling_status": "PROFESSIONAL_TRIPLE_BARRIER_LABELER_SMOKE_COMPLETED",
        "labeling_decision": decision,
        "version": config["version"],
        "step": config["step"],
        "smoke_mode": smoke,
        "lookback_days_used": lookback_days,
        "files_loaded": files_loaded,
        "valid_candle_count": valid_candle_count,
        "event_label_count": event_count,
        "symbol_count": len({row["symbol"] for row in event_labels}),
        "timeframe_count": len({row["timeframe"] for row in event_labels}),
        "long_event_count": sum(1 for row in event_labels if row["direction"] == "LONG"),
        "short_event_count": sum(1 for row in event_labels if row["direction"] == "SHORT"),
        "positive_label_count": positive_count,
        "negative_label_count": negative_count,
        "neutral_label_count": neutral_count,
        "positive_label_share_percent": round(positive_share, 6),
        "tp_hit_count": tp_count,
        "sl_hit_count": sl_count,
        "time_limit_count": time_limit_count,
        "hurdle_fail_count": hurdle_fail_count,
        "ambiguous_touch_count": ambiguous_count,
        "ambiguous_touch_share_percent": round(ambiguous_share, 6),
        "round_trip_cost_bps": round_trip_cost_bps,
        "required_net_bps": required_net_bps,
        "entry_price_policy": labeling_policy["entry_price_policy"],
        "ambiguous_touch_policy": labeling_policy["ambiguous_touch_policy"],
        "event_source": event_source,
        "coverage_passed": coverage_passed,
        "distribution_usable": distribution_usable,
        "professional_labeler_ready": distribution_usable,
        "next_context_filter_smoke_allowed_for_review": distribution_usable,
        "next_heavy_backtest_required_now": False,
        "network_used": False,
        "public_network_requests_executed": False,
        "strategy_runtime_executed": False,
        "strategy_router_activated": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "blocker_summary": blockers,
        "report_path": str(run_dir / output_policy["report_filename"]),
        "event_labels_path": str(run_dir / output_policy["event_labels_filename"]),
        "summary_path": str(run_dir / output_policy["summary_filename"]),
        "symbol_timeframe_summary_path": str(run_dir / output_policy["symbol_timeframe_summary_filename"]),
        "ambiguous_events_path": str(run_dir / output_policy["ambiguous_events_filename"]),
        "created_at_utc": _utc_now(),
    }

    _write_json(run_dir / output_policy["report_filename"], report)
    _write_csv(run_dir / output_policy["event_labels_filename"], event_labels)
    _write_csv(run_dir / output_policy["summary_filename"], summary)
    _write_csv(run_dir / output_policy["symbol_timeframe_summary_filename"], symbol_tf_summary)
    _write_csv(run_dir / output_policy["ambiguous_events_filename"], ambiguous_rows)
    return report


def _print_report(report: dict[str, Any]) -> None:
    print("CLEANFULL_4534_PROFESSIONAL_TRIPLE_BARRIER_LABELER_SMOKE")
    for key in [
        "labeling_status", "labeling_decision", "smoke_mode", "lookback_days_used",
        "files_loaded", "valid_candle_count", "event_label_count", "symbol_count", "timeframe_count",
        "long_event_count", "short_event_count", "positive_label_count", "negative_label_count",
        "neutral_label_count", "positive_label_share_percent", "tp_hit_count", "sl_hit_count",
        "time_limit_count", "hurdle_fail_count", "ambiguous_touch_count", "ambiguous_touch_share_percent",
        "round_trip_cost_bps", "required_net_bps", "coverage_passed", "distribution_usable",
        "professional_labeler_ready", "next_context_filter_smoke_allowed_for_review",
        "next_heavy_backtest_required_now", "blocker_summary", "report_path", "event_labels_path",
        "summary_path", "symbol_timeframe_summary_path", "ambiguous_events_path",
    ]:
        print(f"{key}={report.get(key)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CleanFull v0.45.3.5 professional triple barrier labeler smoke")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = run_professional_triple_barrier_labeler_smoke(
            overwrite=args.overwrite,
            progress=args.progress,
            smoke=args.smoke,
        )
    except ProfessionalTripleBarrierLabelerError as exc:
        print("CLEANFULL_4534_PROFESSIONAL_TRIPLE_BARRIER_LABELER_SMOKE")
        print("labeling_status=PROFESSIONAL_TRIPLE_BARRIER_LABELER_SMOKE_FAILED")
        print("labeling_decision=PROFESSIONAL_TRIPLE_BARRIER_LABELER_SOURCE_OR_LABELING_ERROR")
        print(f"error={exc}")
        return 1
    _print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
