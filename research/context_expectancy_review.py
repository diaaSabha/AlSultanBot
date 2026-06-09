"""CleanFull v0.45.4.2 Context Expectancy Review.

Consumes v0.45.3.5 contextual-filtered events and measures whether accepted
context events are actually higher quality than rejected events. This module is
not a strategy runtime, not a backtest engine, and not an execution module.

Boundary: no network, no API key, no private endpoints, no orders, no live
trading, no strategy router, no ML, no Kelly, no leverage.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_ROOT / "config" / "context_expectancy_review.json"

# Audit-visible output filename markers.
CONTEXT_FAMILY_QUALITY_FILENAME = "context_family_quality_attribution.csv"
CONTEXT_SYMBOL_TIMEFRAME_FAMILY_QUALITY_FILENAME = "context_symbol_timeframe_family_quality.csv"


class ContextExpectancyReviewError(ValueError):
    """Raised when context expectancy review cannot run safely."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _progress(enabled: bool, message: str) -> None:
    if enabled:
        print(f"[CleanFull 45.3.9] {message}", flush=True)


def _load_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ContextExpectancyReviewError(f"Missing JSON config: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ContextExpectancyReviewError(f"Invalid JSON config: {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ContextExpectancyReviewError(f"JSON config must contain an object: {path}")
    return data


def _safe_path(value: str, field_name: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ContextExpectancyReviewError(f"{field_name} must be a non-empty project-relative path")
    cleaned = value.strip().replace("\\", "/")
    path = Path(cleaned)
    if path.is_absolute() or ".." in path.parts or ":" in cleaned:
        raise ContextExpectancyReviewError(f"{field_name} must stay inside project")
    return PROJECT_ROOT / path


def _read_csv(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise ContextExpectancyReviewError(f"Missing filtered context events: {path}")
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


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


def _mean(values: list[float], default: float = 0.0) -> float:
    if not values:
        return default
    return sum(values) / len(values)


def _split_tags(value: Any) -> list[str]:
    return [item.strip() for item in str(value or "").split(",") if item.strip()]


def _max_drawdown(values: list[float]) -> float:
    equity = 0.0
    peak = 0.0
    max_dd = 0.0
    for value in values:
        equity += value
        peak = max(peak, equity)
        max_dd = max(max_dd, peak - equity)
    return max_dd


def _quality_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    count = len(rows)
    positives = [row for row in rows if _to_int(row.get("label"), 0) == 1]
    negatives = [row for row in rows if _to_int(row.get("label"), 0) == -1]
    neutrals = [row for row in rows if _to_int(row.get("label"), 0) == 0]
    net_pnls = [_to_float(row.get("net_pnl_usd"), 0.0) for row in rows]
    net_bps = [_to_float(row.get("net_return_bps"), 0.0) for row in rows]
    win_pnls = [_to_float(row.get("net_pnl_usd"), 0.0) for row in positives]
    loss_pnls = [abs(_to_float(row.get("net_pnl_usd"), 0.0)) for row in negatives]
    win_rate = len(positives) / max(count, 1)
    loss_rate = len(negatives) / max(count, 1)
    avg_win = _mean(win_pnls)
    avg_loss = _mean(loss_pnls)
    expectancy = (win_rate * avg_win) - (loss_rate * avg_loss)
    max_dd = _max_drawdown(net_pnls)
    expectancy_over_drawdown = expectancy / max(max_dd, 1e-6)
    gross_profit = sum(value for value in net_pnls if value > 0)
    gross_loss = abs(sum(value for value in net_pnls if value < 0))
    profit_factor = gross_profit / max(gross_loss, 1e-12)
    tp_hits = sum(1 for row in rows if str(row.get("exit_reason")) == "TP_HIT")
    sl_hits = sum(1 for row in rows if str(row.get("exit_reason")) == "SL_HIT")
    time_limits = sum(1 for row in rows if str(row.get("exit_reason")) == "TIME_LIMIT")
    hurdle_fails = sum(1 for row in rows if str(row.get("exit_reason")) == "HURDLE_FAIL")
    return {
        "event_count": count,
        "positive_label_count": len(positives),
        "negative_label_count": len(negatives),
        "neutral_label_count": len(neutrals),
        "positive_label_share_percent": round(len(positives) / max(count, 1) * 100.0, 6),
        "negative_label_share_percent": round(len(negatives) / max(count, 1) * 100.0, 6),
        "avg_net_return_bps": round(_mean(net_bps), 6),
        "total_net_pnl_usd": round(sum(net_pnls), 6),
        "avg_win_usd": round(avg_win, 6),
        "avg_loss_usd": round(avg_loss, 6),
        "expectancy_usd": round(expectancy, 6),
        "max_drawdown_usd": round(max_dd, 6),
        "expectancy_over_drawdown": round(expectancy_over_drawdown, 6),
        "profit_factor": round(profit_factor, 6),
        "tp_hit_count": tp_hits,
        "sl_hit_count": sl_hits,
        "time_limit_count": time_limits,
        "hurdle_fail_count": hurdle_fails,
    }


def _accepted_vs_rejected(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    accepted = [row for row in rows if _truthy(row.get("context_accepted"))]
    rejected = [row for row in rows if not _truthy(row.get("context_accepted"))]
    total = max(len(rows), 1)
    output = []
    for group, bucket in [("ACCEPTED_CONTEXT", accepted), ("REJECTED_CONTEXT", rejected)]:
        metrics = _quality_metrics(bucket)
        metrics.update({"quality_bucket": group, "share_percent": round(len(bucket) / total * 100.0, 6)})
        output.append(metrics)
    return output


def _context_family_rows(rows: list[dict[str, Any]], minimum_family_events: int) -> list[dict[str, Any]]:
    buckets: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        if not _truthy(row.get("context_accepted")):
            continue
        for tag in _split_tags(row.get("context_tags")):
            buckets.setdefault(tag, []).append(row)
    output: list[dict[str, Any]] = []
    for tag, bucket in sorted(buckets.items()):
        metrics = _quality_metrics(bucket)
        metrics["context_family"] = tag
        metrics["minimum_family_events_passed"] = len(bucket) >= minimum_family_events
        output.append(metrics)
    return sorted(output, key=lambda item: (item["expectancy_usd"], item["positive_label_share_percent"], item["event_count"]), reverse=True)


def _symbol_timeframe_family_rows(rows: list[dict[str, Any]], minimum_events: int) -> list[dict[str, Any]]:
    buckets: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for row in rows:
        if not _truthy(row.get("context_accepted")):
            continue
        symbol = str(row.get("symbol", ""))
        timeframe = str(row.get("timeframe", ""))
        for tag in _split_tags(row.get("context_tags")):
            buckets.setdefault((symbol, timeframe, tag), []).append(row)
    output: list[dict[str, Any]] = []
    for (symbol, timeframe, tag), bucket in sorted(buckets.items()):
        metrics = _quality_metrics(bucket)
        metrics.update({
            "symbol": symbol,
            "timeframe": timeframe,
            "context_family": tag,
            "minimum_symbol_timeframe_family_events_passed": len(bucket) >= minimum_events,
        })
        output.append(metrics)
    return sorted(output, key=lambda item: (item["expectancy_usd"], item["positive_label_share_percent"], item["event_count"]), reverse=True)


def _decision_map(family_rows: list[dict[str, Any]], minimum_family_events: int) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    for row in family_rows:
        event_count = int(row.get("event_count", 0))
        expectancy = _to_float(row.get("expectancy_usd"), 0.0)
        pf = _to_float(row.get("profit_factor"), 0.0)
        positive_share = _to_float(row.get("positive_label_share_percent"), 0.0)
        if event_count < minimum_family_events:
            decision = "HOLD_INSUFFICIENT_SAMPLE"
        elif expectancy > 0 and pf >= 1.0:
            decision = "KEEP_FOR_NEXT_FILTER_REVIEW"
        elif positive_share > 0 and expectancy <= 0:
            decision = "RECALIBRATE_CONTEXT_RULE"
        else:
            decision = "REJECT_CONTEXT_RULE_FOR_NOW"
        output.append({
            "context_family": row.get("context_family", ""),
            "event_count": event_count,
            "positive_label_share_percent": positive_share,
            "expectancy_usd": expectancy,
            "profit_factor": pf,
            "decision": decision,
        })
    return output


def run_context_expectancy_review(
    *,
    overwrite: bool = False,
    progress: bool = False,
    smoke: bool = True,
    config_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    config = config_override or _load_json(CONFIG_PATH)
    source_policy = config["source_policy"]
    review_policy = config["review_policy"]
    output_policy = config["output_policy"]

    source_path = _safe_path(source_policy["source_filtered_events_path"], "source_filtered_events_path")
    rows = _read_csv(source_path)
    if len(rows) < int(source_policy["minimum_source_filtered_events"]):
        raise ContextExpectancyReviewError(f"Insufficient filtered events: {len(rows)}")

    max_events = int(review_policy.get("max_events_smoke", 0)) if smoke else 0
    if max_events:
        rows = rows[:max_events]

    run_dir = _safe_path(output_policy["memory_report_directory"], "memory_report_directory") / output_policy["run_id"]
    if run_dir.exists() and overwrite:
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)

    accepted_rows = [row for row in rows if _truthy(row.get("context_accepted"))]
    rejected_rows = [row for row in rows if not _truthy(row.get("context_accepted"))]
    accepted_rejected = _accepted_vs_rejected(rows)
    accepted_metrics = accepted_rejected[0]
    rejected_metrics = accepted_rejected[1]
    minimum_family_events = int(review_policy["minimum_family_events"])
    minimum_stf_events = int(review_policy["minimum_symbol_timeframe_family_events"])
    family_quality = _context_family_rows(rows, minimum_family_events)
    stf_quality = _symbol_timeframe_family_rows(rows, minimum_stf_events)
    decision_rows = _decision_map(family_quality, minimum_family_events)

    retained_family_count = sum(1 for row in decision_rows if row.get("decision") == "KEEP_FOR_NEXT_FILTER_REVIEW")
    recalibrate_family_count = sum(1 for row in decision_rows if row.get("decision") == "RECALIBRATE_CONTEXT_RULE")
    rejected_family_count = sum(1 for row in decision_rows if row.get("decision") == "REJECT_CONTEXT_RULE_FOR_NOW")
    hold_family_count = sum(1 for row in decision_rows if row.get("decision") == "HOLD_INSUFFICIENT_SAMPLE")

    accepted_positive_share = _to_float(accepted_metrics.get("positive_label_share_percent"), 0.0)
    rejected_positive_share = _to_float(rejected_metrics.get("positive_label_share_percent"), 0.0)
    positive_share_lift = accepted_positive_share - rejected_positive_share
    accepted_expectancy = _to_float(accepted_metrics.get("expectancy_usd"), 0.0)
    rejected_expectancy = _to_float(rejected_metrics.get("expectancy_usd"), 0.0)
    expectancy_lift = accepted_expectancy - rejected_expectancy
    accepted_better_than_rejected = expectancy_lift > float(review_policy["minimum_expectancy_improvement_bps"]) / 10000.0
    positive_share_lift_passed = positive_share_lift > float(review_policy["minimum_positive_share_lift_percent"])
    family_positive_expectancy_found = retained_family_count > 0
    coverage_passed = (
        len(rows) >= int(source_policy["minimum_source_filtered_events"])
        and len(accepted_rows) >= int(source_policy["minimum_accepted_events"])
        and len(family_quality) >= int(source_policy["minimum_context_family_count"])
    )
    quality_passed = (
        coverage_passed
        and accepted_better_than_rejected
        and positive_share_lift_passed
        and family_positive_expectancy_found
    )

    blockers: list[str] = []
    if not coverage_passed:
        blockers.append("INSUFFICIENT_CONTEXT_EXPECTANCY_COVERAGE")
    if not accepted_better_than_rejected:
        blockers.append("ACCEPTED_CONTEXT_EXPECTANCY_NOT_BETTER_THAN_REJECTED")
    if not positive_share_lift_passed:
        blockers.append("ACCEPTED_CONTEXT_POSITIVE_SHARE_NOT_BETTER_THAN_REJECTED")
    if not family_positive_expectancy_found:
        blockers.append("NO_CONTEXT_FAMILY_WITH_POSITIVE_EXPECTANCY")

    if quality_passed:
        decision = "CONTEXT_EXPECTANCY_REVIEW_READY_FOR_FILTER_REFINEMENT_OR_WALK_FORWARD_PREP"
    else:
        decision = "CONTEXT_EXPECTANCY_REVIEW_COMPLETED_FILTER_QUALITY_RECALIBRATION_REQUIRED"

    best_family = family_quality[0] if family_quality else {}
    worst_family = family_quality[-1] if family_quality else {}
    _progress(progress, f"evaluated_events={len(rows)} accepted={len(accepted_rows)} rejected={len(rejected_rows)}")
    _progress(progress, f"retained_families={retained_family_count} recalibrate={recalibrate_family_count}")

    report: dict[str, Any] = {
        "context_expectancy_status": "CONTEXT_EXPECTANCY_REVIEW_COMPLETED",
        "context_expectancy_decision": decision,
        "smoke_mode": smoke,
        "source_filtered_event_count": len(rows),
        "accepted_context_event_count": len(accepted_rows),
        "rejected_context_event_count": len(rejected_rows),
        "accepted_context_share_percent": round(len(accepted_rows) / max(len(rows), 1) * 100.0, 6),
        "rejected_context_share_percent": round(len(rejected_rows) / max(len(rows), 1) * 100.0, 6),
        "accepted_positive_label_share_percent": round(accepted_positive_share, 6),
        "rejected_positive_label_share_percent": round(rejected_positive_share, 6),
        "positive_label_share_lift_percent": round(positive_share_lift, 6),
        "accepted_expectancy_usd": round(accepted_expectancy, 6),
        "rejected_expectancy_usd": round(rejected_expectancy, 6),
        "expectancy_lift_usd": round(expectancy_lift, 6),
        "accepted_profit_factor": accepted_metrics.get("profit_factor", 0.0),
        "rejected_profit_factor": rejected_metrics.get("profit_factor", 0.0),
        "context_family_count": len(family_quality),
        "retained_context_family_count": retained_family_count,
        "recalibrate_context_family_count": recalibrate_family_count,
        "rejected_context_family_count": rejected_family_count,
        "hold_context_family_count": hold_family_count,
        "best_context_family": best_family.get("context_family", ""),
        "best_context_family_expectancy_usd": best_family.get("expectancy_usd", 0.0),
        "best_context_family_positive_share_percent": best_family.get("positive_label_share_percent", 0.0),
        "worst_context_family": worst_family.get("context_family", ""),
        "worst_context_family_expectancy_usd": worst_family.get("expectancy_usd", 0.0),
        "coverage_passed": coverage_passed,
        "quality_passed": quality_passed,
        "accepted_better_than_rejected": accepted_better_than_rejected,
        "positive_share_lift_passed": positive_share_lift_passed,
        "family_positive_expectancy_found": family_positive_expectancy_found,
        "context_expectancy_review_ready": quality_passed,
        "next_filter_calibration_required": not quality_passed,
        "next_walk_forward_allowed_for_review": quality_passed,
        "next_heavy_backtest_required_now": False,
        "strategy_runtime_enabled": False,
        "backtest_engine_enabled": False,
        "network_used": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "ml_introduced": False,
        "kelly_introduced": False,
        "leverage_execution_introduced": False,
        "blocker_summary": blockers,
        "report_path": str(run_dir / output_policy["report_filename"]),
        "accepted_vs_rejected_path": str(run_dir / output_policy["accepted_vs_rejected_filename"]),
        "context_family_quality_path": str(run_dir / output_policy["context_family_quality_filename"]),
        "symbol_timeframe_family_quality_path": str(run_dir / output_policy["symbol_timeframe_family_quality_filename"]),
        "filter_decision_path": str(run_dir / output_policy["filter_decision_filename"]),
        "created_at_utc": _utc_now(),
    }

    _write_json(run_dir / output_policy["report_filename"], report)
    _write_csv(run_dir / output_policy["accepted_vs_rejected_filename"], accepted_rejected)
    _write_csv(run_dir / output_policy["context_family_quality_filename"], family_quality)
    _write_csv(run_dir / output_policy["symbol_timeframe_family_quality_filename"], stf_quality)
    _write_csv(run_dir / output_policy["filter_decision_filename"], decision_rows)
    return report


def _print_report(report: dict[str, Any]) -> None:
    print("CLEANFULL_4539_CONTEXT_EXPECTANCY_REVIEW")
    keys = [
        "context_expectancy_status",
        "context_expectancy_decision",
        "smoke_mode",
        "source_filtered_event_count",
        "accepted_context_event_count",
        "rejected_context_event_count",
        "accepted_context_share_percent",
        "rejected_context_share_percent",
        "accepted_positive_label_share_percent",
        "rejected_positive_label_share_percent",
        "positive_label_share_lift_percent",
        "accepted_expectancy_usd",
        "rejected_expectancy_usd",
        "expectancy_lift_usd",
        "accepted_profit_factor",
        "rejected_profit_factor",
        "context_family_count",
        "retained_context_family_count",
        "recalibrate_context_family_count",
        "rejected_context_family_count",
        "hold_context_family_count",
        "best_context_family",
        "best_context_family_expectancy_usd",
        "best_context_family_positive_share_percent",
        "worst_context_family",
        "worst_context_family_expectancy_usd",
        "coverage_passed",
        "quality_passed",
        "accepted_better_than_rejected",
        "positive_share_lift_passed",
        "family_positive_expectancy_found",
        "context_expectancy_review_ready",
        "next_filter_calibration_required",
        "next_walk_forward_allowed_for_review",
        "next_heavy_backtest_required_now",
        "blocker_summary",
        "report_path",
        "accepted_vs_rejected_path",
        "context_family_quality_path",
        "symbol_timeframe_family_quality_path",
        "filter_decision_path",
    ]
    for key in keys:
        print(f"{key}={report.get(key)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CleanFull v0.45.4.2 context expectancy review")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = run_context_expectancy_review(overwrite=args.overwrite, progress=args.progress, smoke=args.smoke)
    except ContextExpectancyReviewError as exc:
        print("CLEANFULL_4539_CONTEXT_EXPECTANCY_REVIEW")
        print("context_expectancy_status=CONTEXT_EXPECTANCY_REVIEW_FAILED")
        print("context_expectancy_decision=CONTEXT_EXPECTANCY_SOURCE_OR_REVIEW_ERROR")
        print(f"error={exc}")
        return 1
    _print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
