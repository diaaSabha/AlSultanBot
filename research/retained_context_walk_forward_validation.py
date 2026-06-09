"""CleanFull v0.45.4.2 Retained Context Walk-Forward Validation.

RETAINED_CONTEXT_ONLY_EXISTING_LABELS_NO_STRATEGY_RUNTIME.

This module consumes the approved v0.45.3.8 walk-forward prep output and the
v0.45.3.7 retained events. It validates only the retained calibrated context:
BREAKOUT_VOLUME_CONFIRMATION. It uses non-overlapping validation windows and the
all-window denominator. It does not run a strategy router, does not create
orders, does not use network/API access, and does not perform a heavy full
backtest.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import shutil
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_ROOT / "config" / "retained_context_walk_forward_validation.json"


class RetainedContextWalkForwardError(ValueError):
    """Raised when retained-context walk-forward validation cannot run safely."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _progress(enabled: bool, message: str) -> None:
    if enabled:
        print(f"[CleanFull 45.3.9] {message}", flush=True)


def _load_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise RetainedContextWalkForwardError(f"Missing JSON file: {path}") from exc
    except json.JSONDecodeError as exc:
        raise RetainedContextWalkForwardError(f"Invalid JSON file: {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise RetainedContextWalkForwardError(f"JSON file must contain an object: {path}")
    return data


def _safe_path(value: str, field_name: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise RetainedContextWalkForwardError(f"{field_name} must be a non-empty project-relative path")
    cleaned = value.strip().replace("\\", "/")
    path = Path(cleaned)
    if path.is_absolute() or ".." in path.parts or ":" in cleaned:
        raise RetainedContextWalkForwardError(f"{field_name} must stay inside project")
    return PROJECT_ROOT / path


def _read_csv(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise RetainedContextWalkForwardError(f"Missing required CSV: {path}")
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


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


def _median(values: list[float]) -> float:
    return float(statistics.median(values)) if values else 0.0


def _truthy(value: Any) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def _event_time(row: dict[str, Any]) -> int:
    for key in ("entry_time", "signal_time", "open_time", "event_time", "window_end_time"):
        value = row.get(key)
        if value not in (None, ""):
            parsed = _to_int(value, -1)
            if parsed >= 0:
                return parsed
    return -1


def _metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    if n == 0:
        return {
            "event_count": 0,
            "positive_label_count": 0,
            "negative_label_count": 0,
            "positive_label_share_percent": 0.0,
            "expectancy_usd": 0.0,
            "profit_factor": 0.0,
            "net_pnl_usd": 0.0,
            "max_drawdown_usd": 0.0,
            "expectancy_over_drawdown": 0.0,
        }
    positives = [row for row in rows if _to_int(row.get("label"), 0) == 1]
    negatives = [row for row in rows if _to_int(row.get("label"), 0) == -1]
    pnl_values = [_to_float(row.get("net_pnl_usd"), 0.0) for row in rows]
    wins = [value for value in pnl_values if value > 0]
    losses = [value for value in pnl_values if value < 0]
    gross_profit = sum(wins)
    gross_loss = abs(sum(losses))
    profit_factor = gross_profit / gross_loss if gross_loss > 1e-12 else (999.0 if gross_profit > 0 else 0.0)
    expectancy = sum(pnl_values) / max(n, 1)
    equity = 0.0
    peak = 0.0
    max_dd = 0.0
    for value in pnl_values:
        equity += value
        peak = max(peak, equity)
        max_dd = max(max_dd, peak - equity)
    return {
        "event_count": n,
        "positive_label_count": len(positives),
        "negative_label_count": len(negatives),
        "positive_label_share_percent": round(len(positives) / n * 100.0, 6),
        "expectancy_usd": round(expectancy, 6),
        "profit_factor": round(profit_factor, 6),
        "net_pnl_usd": round(sum(pnl_values), 6),
        "max_drawdown_usd": round(max_dd, 6),
        "expectancy_over_drawdown": round(expectancy / max(max_dd, 1e-6), 6),
    }


def _build_non_overlapping_windows(rows: list[dict[str, Any]], window_days: int, step_days: int) -> list[dict[str, int]]:
    times = [_event_time(row) for row in rows if _event_time(row) >= 0]
    if not times:
        return []
    start = min(times)
    end = max(times)
    window_ms = int(window_days * 86_400_000)
    step_ms = int(step_days * 86_400_000)
    windows: list[dict[str, int]] = []
    cursor = start
    index = 1
    while cursor <= end:
        windows.append({
            "window_index": index,
            "window_start_ms": cursor,
            "window_end_ms": cursor + window_ms,
        })
        cursor += step_ms
        index += 1
    return windows


def _ms_to_utc(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat()


def _slice_events(rows: list[dict[str, Any]], start_ms: int, end_ms: int) -> list[dict[str, Any]]:
    return [row for row in rows if start_ms <= _event_time(row) < end_ms]


def _family_from_prep(prep_report: dict[str, Any], candidate_config: dict[str, Any], required_family: str) -> tuple[str, str]:
    """Fixes v0.45.3.8 empty retained_context_family by falling back safely."""
    retained = str(prep_report.get("retained_context_family", "")).strip()
    best = str(prep_report.get("best_context_family", "")).strip()
    config_family = str(candidate_config.get("retained_context_family", "")).strip()
    if retained:
        return retained, "PREP_RETAINED_CONTEXT_FAMILY"
    if best:
        return best, "PREP_BEST_CONTEXT_FAMILY_FALLBACK"
    if config_family:
        return config_family, "CANDIDATE_CONFIG_RETAINED_CONTEXT_FAMILY_FALLBACK"
    return required_family, "CONFIG_REQUIRED_CONTEXT_FAMILY_FALLBACK"


def run_retained_context_walk_forward_validation(
    *,
    overwrite: bool = False,
    progress: bool = False,
    smoke: bool = True,
    config_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    config = config_override or _load_json(CONFIG_PATH)
    source_policy = config["source_policy"]
    wf_policy = config["walk_forward_policy"]
    output_policy = config["output_policy"]

    prep_dir = _safe_path(source_policy["source_prep_directory"], "source_prep_directory")
    prep_report = _load_json(prep_dir / source_policy["source_prep_report_filename"])
    candidate_config = _load_json(prep_dir / source_policy["source_candidate_config_filename"])

    calibration_dir = _safe_path(source_policy["source_calibration_directory"], "source_calibration_directory")
    retained_events = _read_csv(calibration_dir / source_policy["source_retained_events_filename"])

    required_family = str(source_policy["required_best_context_family"])
    retained_family, retained_family_source = _family_from_prep(prep_report, candidate_config, required_family)
    retained_events = [row for row in retained_events if str(row.get("context_family", "")).strip() in {"", retained_family, required_family}]

    run_dir = _safe_path(output_policy["memory_report_directory"], "memory_report_directory") / output_policy["run_id"]
    if run_dir.exists() and overwrite:
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)

    window_days = int(wf_policy["window_days"])
    step_days = int(wf_policy["step_days"])
    windows = _build_non_overlapping_windows(retained_events, window_days, step_days)
    if not windows:
        raise RetainedContextWalkForwardError("No event timestamps available for walk-forward windows")

    window_rows: list[dict[str, Any]] = []
    symbol_timeframe_rows: list[dict[str, Any]] = []
    passing_windows = 0
    active_windows = 0
    zero_event_windows = 0
    window_expectancies: list[float] = []
    window_profit_factors: list[float] = []

    min_events = int(wf_policy["minimum_events_per_active_window"])
    min_pf = float(wf_policy["minimum_median_window_profit_factor"])
    min_pos_share = float(wf_policy["minimum_positive_label_share_percent"])

    for item in windows:
        events = _slice_events(retained_events, item["window_start_ms"], item["window_end_ms"])
        metrics = _metrics(events)
        is_active = int(metrics["event_count"]) >= min_events
        if int(metrics["event_count"]) == 0:
            zero_event_windows += 1
        if is_active:
            active_windows += 1
            window_expectancies.append(float(metrics["expectancy_usd"]))
            window_profit_factors.append(float(metrics["profit_factor"]))
        window_passed = (
            is_active
            and float(metrics["expectancy_usd"]) > 0.0
            and float(metrics["profit_factor"]) >= min_pf
            and float(metrics["positive_label_share_percent"]) >= min_pos_share
        )
        if window_passed:
            passing_windows += 1
        row = {
            "window_id": f"WF-{item['window_index']:03d}",
            "window_start_utc": _ms_to_utc(item["window_start_ms"]),
            "window_end_utc": _ms_to_utc(item["window_end_ms"]),
            **metrics,
            "active_window": is_active,
            "window_passed": window_passed,
        }
        window_rows.append(row)

        grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
        for event in events:
            grouped.setdefault((str(event.get("symbol", "")), str(event.get("timeframe", ""))), []).append(event)
        for (symbol, timeframe), bucket in sorted(grouped.items()):
            symbol_timeframe_rows.append({
                "window_id": row["window_id"],
                "symbol": symbol,
                "timeframe": timeframe,
                **_metrics(bucket),
            })

    total_windows = len(windows)
    passing_window_percent = round(passing_windows / max(total_windows, 1) * 100.0, 6)
    active_window_percent = round(active_windows / max(total_windows, 1) * 100.0, 6)
    zero_event_window_percent = round(zero_event_windows / max(total_windows, 1) * 100.0, 6)
    overall = _metrics(retained_events)
    median_expectancy = round(_median(window_expectancies), 6)
    median_profit_factor = round(_median(window_profit_factors), 6)

    checks = [
        ("SOURCE_PREP_STATUS_COMPLETED", prep_report.get("walk_forward_prep_status") == source_policy["required_prep_status"], prep_report.get("walk_forward_prep_status")),
        ("SOURCE_PREP_DECISION_READY", prep_report.get("walk_forward_prep_decision") == source_policy["required_prep_decision"], prep_report.get("walk_forward_prep_decision")),
        ("SOURCE_PREP_PASSED", prep_report.get("prep_review_passed") is True, prep_report.get("prep_review_passed")),
        ("RETAINED_CONTEXT_FAMILY_RESOLVED", retained_family == required_family, {"resolved": retained_family, "source": retained_family_source}),
        ("RETAINED_EVENT_COUNT_MINIMUM", len(retained_events) >= int(source_policy["minimum_retained_event_count"]), len(retained_events)),
        ("NON_OVERLAPPING_POLICY", int(wf_policy["window_days"]) == int(wf_policy["step_days"]), {"window_days": window_days, "step_days": step_days}),
        ("WINDOW_COUNT_MINIMUM", total_windows >= int(wf_policy["minimum_window_count"]), total_windows),
        ("ZERO_EVENT_WINDOW_LIMIT", zero_event_window_percent <= float(wf_policy["maximum_zero_event_window_percent"]), zero_event_window_percent),
        ("PASSING_WINDOW_PERCENT_GATE", passing_window_percent >= float(wf_policy["minimum_passing_window_percent"]), passing_window_percent),
        ("MEDIAN_WINDOW_EXPECTANCY_GATE", median_expectancy > float(wf_policy["minimum_median_window_expectancy_usd"]), median_expectancy),
        ("MEDIAN_WINDOW_PROFIT_FACTOR_GATE", median_profit_factor >= float(wf_policy["minimum_median_window_profit_factor"]), median_profit_factor),
        ("NO_HEAVY_BACKTEST_EXECUTED", config["governance"].get("heavy_backtest_executed") is False, config["governance"].get("heavy_backtest_executed")),
        ("NO_STRATEGY_RUNTIME_ENABLED", config["governance"].get("strategy_runtime_enabled") is False, config["governance"].get("strategy_runtime_enabled")),
    ]
    blocker_summary = [code for code, passed, _ in checks if not passed]
    validation_passed = not blocker_summary

    if validation_passed:
        decision = "RETAINED_CONTEXT_WALK_FORWARD_VALIDATION_PASSED_READY_FOR_OUT_OF_SAMPLE_REVIEW"
    else:
        decision = "RETAINED_CONTEXT_WALK_FORWARD_VALIDATION_COMPLETED_HELD_NOT_STABLE"

    integrity_rows = [{"check_code": code, "passed": passed, "detail": detail} for code, passed, detail in checks]
    report = {
        "walk_forward_validation_status": "RETAINED_CONTEXT_WALK_FORWARD_VALIDATION_COMPLETED",
        "walk_forward_validation_decision": decision,
        "smoke_mode": smoke,
        "source_prep_status": prep_report.get("walk_forward_prep_status", ""),
        "source_prep_decision": prep_report.get("walk_forward_prep_decision", ""),
        "source_prep_passed": prep_report.get("prep_review_passed", False),
        "source_retained_context_family_raw": prep_report.get("retained_context_family", ""),
        "resolved_retained_context_family": retained_family,
        "resolved_retained_context_family_source": retained_family_source,
        "best_context_family": prep_report.get("best_context_family", retained_family),
        "retained_event_count": len(retained_events),
        "window_days": window_days,
        "step_days": step_days,
        "walk_forward_window_count": total_windows,
        "active_window_count": active_windows,
        "zero_event_window_count": zero_event_windows,
        "passing_window_count": passing_windows,
        "active_window_percent": active_window_percent,
        "zero_event_window_percent": zero_event_window_percent,
        "passing_window_percent_all_windows": passing_window_percent,
        "overall_expectancy_usd": overall["expectancy_usd"],
        "overall_profit_factor": overall["profit_factor"],
        "overall_positive_label_share_percent": overall["positive_label_share_percent"],
        "median_active_window_expectancy_usd": median_expectancy,
        "median_active_window_profit_factor": median_profit_factor,
        "validation_passed": validation_passed,
        "stable_retained_context_edge_found": validation_passed,
        "next_out_of_sample_review_allowed": validation_passed,
        "next_filter_recalibration_required": not validation_passed,
        "next_heavy_backtest_required_now": False,
        "network_used": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "blocker_summary": blocker_summary,
        "report_path": str(run_dir / output_policy["report_filename"]),
        "window_matrix_path": str(run_dir / output_policy["window_matrix_filename"]),
        "symbol_timeframe_window_path": str(run_dir / output_policy["symbol_timeframe_window_filename"]),
        "integrity_checks_path": str(run_dir / "retained_context_walk_forward_integrity_checks.csv"),
        "created_at_utc": _utc_now(),
    }

    _write_json(run_dir / output_policy["report_filename"], report)
    _write_csv(run_dir / output_policy["window_matrix_filename"], window_rows)
    _write_csv(run_dir / output_policy["symbol_timeframe_window_filename"], symbol_timeframe_rows)
    _write_csv(run_dir / "retained_context_walk_forward_integrity_checks.csv", integrity_rows)
    _progress(progress, f"windows={total_windows} passing={passing_windows} decision={decision}")
    return report


def _print_report(report: dict[str, Any]) -> None:
    print("CLEANFULL_4539_RETAINED_CONTEXT_WALK_FORWARD_VALIDATION")
    keys = [
        "walk_forward_validation_status",
        "walk_forward_validation_decision",
        "smoke_mode",
        "source_prep_status",
        "source_prep_decision",
        "source_prep_passed",
        "source_retained_context_family_raw",
        "resolved_retained_context_family",
        "resolved_retained_context_family_source",
        "best_context_family",
        "retained_event_count",
        "window_days",
        "step_days",
        "walk_forward_window_count",
        "active_window_count",
        "zero_event_window_count",
        "passing_window_count",
        "active_window_percent",
        "zero_event_window_percent",
        "passing_window_percent_all_windows",
        "overall_expectancy_usd",
        "overall_profit_factor",
        "overall_positive_label_share_percent",
        "median_active_window_expectancy_usd",
        "median_active_window_profit_factor",
        "validation_passed",
        "stable_retained_context_edge_found",
        "next_out_of_sample_review_allowed",
        "next_filter_recalibration_required",
        "next_heavy_backtest_required_now",
        "blocker_summary",
        "report_path",
        "window_matrix_path",
        "symbol_timeframe_window_path",
        "integrity_checks_path",
    ]
    for key in keys:
        print(f"{key}={report.get(key)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CleanFull 45.3.9 retained-context walk-forward validation")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = run_retained_context_walk_forward_validation(overwrite=args.overwrite, progress=args.progress, smoke=args.smoke)
    except RetainedContextWalkForwardError as exc:
        print("CLEANFULL_4539_RETAINED_CONTEXT_WALK_FORWARD_VALIDATION")
        print("walk_forward_validation_status=RETAINED_CONTEXT_WALK_FORWARD_VALIDATION_FAILED")
        print("walk_forward_validation_decision=RETAINED_CONTEXT_WALK_FORWARD_SOURCE_OR_VALIDATION_ERROR")
        print(f"error={exc}")
        return 1
    _print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
