"""CleanFull v0.45.4.2 Walk-Forward Failure Attribution + Regime/Window Diagnostics.

WALK_FORWARD_FAILURE_ATTRIBUTION_DIAGNOSTIC_ONLY_EXISTING_LABELS.

This module consumes the completed v0.45.3.9 retained-context walk-forward
outputs and attributes why the retained BREAKOUT_VOLUME_CONFIRMATION candidate
was held as not stable. It does not run a new walk-forward, does not run a
heavy backtest, does not create signals for execution, and does not use network
or order paths.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import shutil
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_ROOT / "config" / "walk_forward_failure_attribution_diagnostics.json"


class WalkForwardFailureAttributionError(ValueError):
    """Raised when failure attribution cannot run safely."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _progress(enabled: bool, message: str) -> None:
    if enabled:
        print(f"[CleanFull 45.3.10] {message}", flush=True)


def _load_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise WalkForwardFailureAttributionError(f"Missing JSON file: {path}") from exc
    except json.JSONDecodeError as exc:
        raise WalkForwardFailureAttributionError(f"Invalid JSON file: {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise WalkForwardFailureAttributionError(f"JSON file must contain an object: {path}")
    return data


def _safe_path(value: str, field_name: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise WalkForwardFailureAttributionError(f"{field_name} must be a non-empty project-relative path")
    cleaned = value.strip().replace("\\", "/")
    path = Path(cleaned)
    if path.is_absolute() or ".." in path.parts or ":" in cleaned:
        raise WalkForwardFailureAttributionError(f"{field_name} must stay inside project")
    return PROJECT_ROOT / path


def _read_csv(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise WalkForwardFailureAttributionError(f"Missing required CSV: {path}")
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


def _truthy(value: Any) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def _parse_utc_to_ms(value: Any) -> int:
    text = str(value or "").strip()
    if not text:
        return -1
    try:
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        return int(datetime.fromisoformat(text).timestamp() * 1000)
    except ValueError:
        return -1


def _event_time(row: dict[str, Any]) -> int:
    for key in ("entry_time", "signal_time", "open_time", "event_time", "window_end_time"):
        value = row.get(key)
        if value not in (None, ""):
            parsed = _to_int(value, -1)
            if parsed >= 0:
                return parsed
    return -1


def _slice_events(rows: list[dict[str, Any]], start_ms: int, end_ms: int) -> list[dict[str, Any]]:
    return [row for row in rows if start_ms <= _event_time(row) < end_ms]


def _pnl(row: dict[str, Any]) -> float:
    return _to_float(row.get("net_pnl_usd"), 0.0)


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
            "tp_hit_count": 0,
            "sl_hit_count": 0,
            "time_limit_count": 0,
            "hurdle_fail_count": 0,
        }
    pnl_values = [_pnl(row) for row in rows]
    wins = [value for value in pnl_values if value > 0]
    losses = [value for value in pnl_values if value < 0]
    gross_profit = sum(wins)
    gross_loss = abs(sum(losses))
    exit_reasons = Counter(str(row.get("exit_reason", "UNKNOWN")) for row in rows)
    positives = sum(1 for row in rows if _to_int(row.get("label"), 0) == 1)
    negatives = sum(1 for row in rows if _to_int(row.get("label"), 0) == -1)
    return {
        "event_count": n,
        "positive_label_count": positives,
        "negative_label_count": negatives,
        "positive_label_share_percent": round(positives / n * 100.0, 6),
        "expectancy_usd": round(sum(pnl_values) / n, 6),
        "profit_factor": round(gross_profit / gross_loss, 6) if gross_loss > 1e-12 else (999.0 if gross_profit > 0 else 0.0),
        "net_pnl_usd": round(sum(pnl_values), 6),
        "tp_hit_count": exit_reasons.get("TP_HIT", 0),
        "sl_hit_count": exit_reasons.get("SL_HIT", 0),
        "time_limit_count": exit_reasons.get("TIME_LIMIT", 0),
        "hurdle_fail_count": exit_reasons.get("HURDLE_FAIL", 0),
    }


def _failure_reasons(window_row: dict[str, Any], policy: dict[str, Any]) -> list[str]:
    reasons: list[str] = []
    if not _truthy(window_row.get("active_window")):
        reasons.append("LOW_EVENT_COUNT_WINDOW")
    if _to_float(window_row.get("expectancy_usd"), 0.0) <= float(policy["negative_expectancy_usd"]):
        reasons.append("NEGATIVE_OR_ZERO_EXPECTANCY")
    if _to_float(window_row.get("profit_factor"), 0.0) < float(policy["low_profit_factor"]):
        reasons.append("LOW_PROFIT_FACTOR")
    if _to_float(window_row.get("positive_label_share_percent"), 0.0) < float(policy["low_positive_share_percent"]):
        reasons.append("LOW_POSITIVE_LABEL_SHARE")
    return reasons or ["PASSED_OR_NOT_PRIMARY_FAILURE"]


def _diagnostic_tags(metrics: dict[str, Any], policy: dict[str, Any]) -> list[str]:
    n = max(int(metrics.get("event_count", 0)), 1)
    tags: list[str] = []
    sl_ratio = int(metrics.get("sl_hit_count", 0)) / n
    hurdle_ratio = int(metrics.get("hurdle_fail_count", 0)) / n
    time_ratio = int(metrics.get("time_limit_count", 0)) / n
    if sl_ratio >= float(policy["sl_dominance_ratio"]):
        tags.append("SL_DOMINANT_FAILURE")
    if hurdle_ratio >= float(policy["hurdle_dominance_ratio"]):
        tags.append("HURDLE_DRAG_FAILURE")
    if time_ratio >= float(policy["time_limit_dominance_ratio"]):
        tags.append("TIME_LIMIT_DRAG_FAILURE")
    if float(metrics.get("profit_factor", 0.0)) < float(policy["low_profit_factor"]):
        tags.append("PROFIT_FACTOR_BREAKDOWN")
    if float(metrics.get("positive_label_share_percent", 0.0)) < float(policy["low_positive_share_percent"]):
        tags.append("LOW_WIN_SHARE_CONTEXT")
    return tags or ["MIXED_WEAK_EDGE_FAILURE"]


def _attribution_by_symbol_timeframe(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in events:
        groups[(str(row.get("symbol", "")), str(row.get("timeframe", "")))].append(row)
    rows: list[dict[str, Any]] = []
    total_negative_pnl = abs(sum(min(_pnl(row), 0.0) for row in events))
    for (symbol, timeframe), bucket in sorted(groups.items()):
        m = _metrics(bucket)
        negative_pnl = abs(sum(min(_pnl(row), 0.0) for row in bucket))
        rows.append({
            "symbol": symbol,
            "timeframe": timeframe,
            **m,
            "negative_pnl_share_percent": round(negative_pnl / max(total_negative_pnl, 1e-12) * 100.0, 6),
        })
    return sorted(rows, key=lambda item: (float(item["net_pnl_usd"]), -float(item["negative_pnl_share_percent"])))


def _attribution_by_exit_reason(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in events:
        groups[str(row.get("exit_reason", "UNKNOWN"))].append(row)
    rows: list[dict[str, Any]] = []
    for reason, bucket in sorted(groups.items()):
        rows.append({"exit_reason": reason, **_metrics(bucket)})
    return sorted(rows, key=lambda item: float(item["net_pnl_usd"]))


def _suggestions(report: dict[str, Any], failed_window_rows: list[dict[str, Any]], symbol_rows: list[dict[str, Any]], exit_rows: list[dict[str, Any]], policy: dict[str, Any]) -> list[dict[str, Any]]:
    suggestions: list[dict[str, Any]] = []
    if failed_window_rows:
        suggestions.append({
            "diagnostic_area": "WINDOW_STABILITY",
            "finding": "Retained context failed stability gates across non-overlapping windows.",
            "suggested_next_action": "Run threshold recalibration segmented by failing windows before any out-of-sample or paper review.",
            "runtime_allowed": False,
        })
    worst_exit = exit_rows[0] if exit_rows else {}
    if worst_exit:
        suggestions.append({
            "diagnostic_area": "EXIT_REASON_ATTRIBUTION",
            "finding": f"Worst exit bucket is {worst_exit.get('exit_reason')} with net_pnl_usd={worst_exit.get('net_pnl_usd')}.",
            "suggested_next_action": "Test diagnostic-only barrier sensitivity for TP/SL/horizon on retained events; do not route trades.",
            "runtime_allowed": False,
        })
    worst_symbol = symbol_rows[0] if symbol_rows else {}
    if worst_symbol and float(worst_symbol.get("negative_pnl_share_percent", 0.0)) >= float(policy["dominant_symbol_timeframe_loss_share_percent"]):
        suggestions.append({
            "diagnostic_area": "SYMBOL_TIMEFRAME_CONCENTRATION",
            "finding": f"Loss concentration detected in {worst_symbol.get('symbol')} {worst_symbol.get('timeframe')}.",
            "suggested_next_action": "Recalibrate or exclude that symbol/timeframe cell in a diagnostics-only sweep.",
            "runtime_allowed": False,
        })
    if not suggestions:
        suggestions.append({
            "diagnostic_area": "GENERAL_RECALIBRATION",
            "finding": "No single dominant failure source found; weak edge appears distributed.",
            "suggested_next_action": "Use regime/window diagnostics and stricter context thresholds before repeating retained-context validation.",
            "runtime_allowed": False,
        })
    suggestions.append({
        "diagnostic_area": "GOVERNANCE",
        "finding": "Out-of-sample, paper trading, strategy routing, orders, and live trading remain blocked.",
        "suggested_next_action": "Next allowed step is recalibration or diagnostic sensitivity review only.",
        "runtime_allowed": False,
    })
    return suggestions


def run_walk_forward_failure_attribution_diagnostics(
    *,
    overwrite: bool = False,
    progress: bool = False,
    smoke: bool = True,
    config_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    config = config_override or _load_json(CONFIG_PATH)
    source_policy = config["source_policy"]
    diagnostic_policy = config["diagnostic_policy"]
    output_policy = config["output_policy"]

    wf_dir = _safe_path(source_policy["source_walk_forward_directory"], "source_walk_forward_directory")
    wf_report = _load_json(wf_dir / source_policy["source_walk_forward_report_filename"])
    window_matrix = _read_csv(wf_dir / source_policy["source_window_matrix_filename"])
    symbol_timeframe_matrix = _read_csv(wf_dir / source_policy["source_symbol_timeframe_window_filename"])

    calibration_dir = _safe_path(source_policy["source_calibration_directory"], "source_calibration_directory")
    retained_events = _read_csv(calibration_dir / source_policy["source_retained_events_filename"])

    if wf_report.get("walk_forward_validation_status") != source_policy["required_walk_forward_status"]:
        raise WalkForwardFailureAttributionError("Source walk-forward status is not completed")
    if wf_report.get("walk_forward_validation_decision") != source_policy["required_walk_forward_decision"]:
        raise WalkForwardFailureAttributionError("Source walk-forward decision is not HELD_NOT_STABLE")

    run_dir = _safe_path(output_policy["memory_report_directory"], "memory_report_directory") / output_policy["run_id"]
    if run_dir.exists() and overwrite:
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)

    failed_windows = [row for row in window_matrix if not _truthy(row.get("window_passed"))]
    passed_windows = [row for row in window_matrix if _truthy(row.get("window_passed"))]
    active_failed_windows = [row for row in failed_windows if _truthy(row.get("active_window"))]

    window_failure_rows: list[dict[str, Any]] = []
    failed_events: list[dict[str, Any]] = []
    for row in failed_windows:
        start_ms = _parse_utc_to_ms(row.get("window_start_utc"))
        end_ms = _parse_utc_to_ms(row.get("window_end_utc"))
        events = _slice_events(retained_events, start_ms, end_ms) if start_ms >= 0 and end_ms > start_ms else []
        metrics = _metrics(events)
        failed_events.extend(events)
        reasons = _failure_reasons(row, diagnostic_policy)
        tags = _diagnostic_tags(metrics, diagnostic_policy)
        window_failure_rows.append({
            "window_id": row.get("window_id", ""),
            "window_start_utc": row.get("window_start_utc", ""),
            "window_end_utc": row.get("window_end_utc", ""),
            "source_event_count": row.get("event_count", ""),
            "source_expectancy_usd": row.get("expectancy_usd", ""),
            "source_profit_factor": row.get("profit_factor", ""),
            "source_positive_label_share_percent": row.get("positive_label_share_percent", ""),
            "failure_reasons": ";".join(reasons),
            "diagnostic_tags": ";".join(tags),
            **metrics,
        })

    symbol_failure_rows = _attribution_by_symbol_timeframe(failed_events)
    exit_reason_rows = _attribution_by_exit_reason(failed_events)

    reason_counter: Counter[str] = Counter()
    tag_counter: Counter[str] = Counter()
    for row in window_failure_rows:
        reason_counter.update(str(row.get("failure_reasons", "")).split(";"))
        tag_counter.update(str(row.get("diagnostic_tags", "")).split(";"))

    dominant_failure_reason = reason_counter.most_common(1)[0][0] if reason_counter else "NONE"
    dominant_diagnostic_tag = tag_counter.most_common(1)[0][0] if tag_counter else "NONE"
    worst_symbol_timeframe = symbol_failure_rows[0] if symbol_failure_rows else {}
    worst_exit_reason = exit_reason_rows[0] if exit_reason_rows else {}

    attribution_ready = len(failed_windows) >= int(diagnostic_policy["minimum_failed_window_count_for_attribution"])
    recalibration_required = bool(wf_report.get("next_filter_recalibration_required", True))
    validation_was_blocked = wf_report.get("validation_passed") is False
    diagnostic_passed = attribution_ready and validation_was_blocked and recalibration_required

    blocker_summary: list[str] = []
    if not attribution_ready:
        blocker_summary.append("NO_FAILED_WINDOWS_TO_ATTRIBUTE")
    if not validation_was_blocked:
        blocker_summary.append("SOURCE_WALK_FORWARD_NOT_BLOCKED")
    if not recalibration_required:
        blocker_summary.append("SOURCE_DID_NOT_REQUIRE_RECALIBRATION")

    if diagnostic_passed:
        decision = "WALK_FORWARD_FAILURE_ATTRIBUTION_COMPLETED_RECALIBRATION_DIAGNOSTICS_READY"
    else:
        decision = "WALK_FORWARD_FAILURE_ATTRIBUTION_COMPLETED_HELD_SOURCE_INSUFFICIENT"

    suggestions = _suggestions(wf_report, window_failure_rows, symbol_failure_rows, exit_reason_rows, diagnostic_policy)

    report = {
        "failure_attribution_status": "WALK_FORWARD_FAILURE_ATTRIBUTION_DIAGNOSTICS_COMPLETED",
        "failure_attribution_decision": decision,
        "smoke_mode": smoke,
        "source_walk_forward_status": wf_report.get("walk_forward_validation_status", ""),
        "source_walk_forward_decision": wf_report.get("walk_forward_validation_decision", ""),
        "source_validation_passed": wf_report.get("validation_passed", None),
        "source_resolved_context_family": wf_report.get("resolved_retained_context_family", ""),
        "source_retained_event_count": wf_report.get("retained_event_count", 0),
        "walk_forward_window_count": len(window_matrix),
        "passed_window_count": len(passed_windows),
        "failed_window_count": len(failed_windows),
        "active_failed_window_count": len(active_failed_windows),
        "failed_window_percent": round(len(failed_windows) / max(len(window_matrix), 1) * 100.0, 6),
        "dominant_failure_reason": dominant_failure_reason,
        "dominant_diagnostic_tag": dominant_diagnostic_tag,
        "worst_symbol": worst_symbol_timeframe.get("symbol", ""),
        "worst_timeframe": worst_symbol_timeframe.get("timeframe", ""),
        "worst_symbol_timeframe_net_pnl_usd": worst_symbol_timeframe.get("net_pnl_usd", 0.0),
        "worst_symbol_timeframe_negative_pnl_share_percent": worst_symbol_timeframe.get("negative_pnl_share_percent", 0.0),
        "worst_exit_reason": worst_exit_reason.get("exit_reason", ""),
        "worst_exit_reason_net_pnl_usd": worst_exit_reason.get("net_pnl_usd", 0.0),
        "failed_events_count": len(failed_events),
        "failed_events_expectancy_usd": _metrics(failed_events)["expectancy_usd"],
        "failed_events_profit_factor": _metrics(failed_events)["profit_factor"],
        "diagnostic_passed": diagnostic_passed,
        "next_filter_recalibration_required": True,
        "next_threshold_sensitivity_review_allowed": diagnostic_passed,
        "next_out_of_sample_review_allowed": False,
        "next_strategy_router_allowed": False,
        "next_paper_trading_allowed": False,
        "next_heavy_backtest_required_now": False,
        "network_used": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "blocker_summary": blocker_summary,
        "report_path": str(run_dir / output_policy["report_filename"]),
        "window_failure_path": str(run_dir / output_policy["window_failure_filename"]),
        "symbol_timeframe_failure_path": str(run_dir / output_policy["symbol_timeframe_failure_filename"]),
        "exit_reason_failure_path": str(run_dir / output_policy["exit_reason_failure_filename"]),
        "diagnostic_suggestions_path": str(run_dir / output_policy["diagnostic_suggestions_filename"]),
        "created_at_utc": _utc_now(),
    }

    _write_json(run_dir / output_policy["report_filename"], report)
    _write_csv(run_dir / output_policy["window_failure_filename"], window_failure_rows)
    _write_csv(run_dir / output_policy["symbol_timeframe_failure_filename"], symbol_failure_rows)
    _write_csv(run_dir / output_policy["exit_reason_failure_filename"], exit_reason_rows)
    _write_csv(run_dir / output_policy["diagnostic_suggestions_filename"], suggestions)

    _progress(progress, f"failed_windows={len(failed_windows)} dominant={dominant_failure_reason} tag={dominant_diagnostic_tag}")
    return report


def _print_report(report: dict[str, Any]) -> None:
    print("CLEANFULL_45310_WALK_FORWARD_FAILURE_ATTRIBUTION_DIAGNOSTICS")
    keys = [
        "failure_attribution_status",
        "failure_attribution_decision",
        "smoke_mode",
        "source_walk_forward_status",
        "source_walk_forward_decision",
        "source_validation_passed",
        "source_resolved_context_family",
        "source_retained_event_count",
        "walk_forward_window_count",
        "passed_window_count",
        "failed_window_count",
        "active_failed_window_count",
        "failed_window_percent",
        "dominant_failure_reason",
        "dominant_diagnostic_tag",
        "worst_symbol",
        "worst_timeframe",
        "worst_symbol_timeframe_net_pnl_usd",
        "worst_symbol_timeframe_negative_pnl_share_percent",
        "worst_exit_reason",
        "worst_exit_reason_net_pnl_usd",
        "failed_events_count",
        "failed_events_expectancy_usd",
        "failed_events_profit_factor",
        "diagnostic_passed",
        "next_filter_recalibration_required",
        "next_threshold_sensitivity_review_allowed",
        "next_out_of_sample_review_allowed",
        "next_strategy_router_allowed",
        "next_paper_trading_allowed",
        "next_heavy_backtest_required_now",
        "blocker_summary",
        "report_path",
        "window_failure_path",
        "symbol_timeframe_failure_path",
        "exit_reason_failure_path",
        "diagnostic_suggestions_path",
    ]
    for key in keys:
        print(f"{key}={report.get(key)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CleanFull 45.3.10 walk-forward failure attribution diagnostics")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = run_walk_forward_failure_attribution_diagnostics(overwrite=args.overwrite, progress=args.progress, smoke=args.smoke)
    except WalkForwardFailureAttributionError as exc:
        print("CLEANFULL_45310_WALK_FORWARD_FAILURE_ATTRIBUTION_DIAGNOSTICS")
        print("failure_attribution_status=WALK_FORWARD_FAILURE_ATTRIBUTION_DIAGNOSTICS_FAILED")
        print("failure_attribution_decision=WALK_FORWARD_FAILURE_ATTRIBUTION_SOURCE_OR_DIAGNOSTIC_ERROR")
        print(f"error={exc}")
        return 1
    _print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
