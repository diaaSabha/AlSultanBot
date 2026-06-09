"""CleanFull v0.45.4.2 Walk-Forward Prep Review / Calibration Output Integrity.

Consumes v0.45.3.7 context-filter calibration outputs and validates that the
retained calibrated filter is internally consistent before any walk-forward
validation is allowed. This module does not execute strategies, does not run a
heavy backtest, does not perform walk-forward, does not create orders, and does
not use network/API access.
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
CONFIG_PATH = PROJECT_ROOT / "config" / "walk_forward_prep_review.json"
WALK_FORWARD_CANDIDATE_CONFIG_FILENAME = "walk_forward_candidate_config.json"


class WalkForwardPrepReviewError(ValueError):
    """Raised when walk-forward prep review cannot run safely."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _progress(enabled: bool, message: str) -> None:
    if enabled:
        print(f"[CleanFull 45.3.9] {message}", flush=True)


def _load_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise WalkForwardPrepReviewError(f"Missing JSON config: {path}") from exc
    except json.JSONDecodeError as exc:
        raise WalkForwardPrepReviewError(f"Invalid JSON config: {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise WalkForwardPrepReviewError(f"JSON config must contain an object: {path}")
    return data


def _safe_path(value: str, field_name: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise WalkForwardPrepReviewError(f"{field_name} must be a non-empty project-relative path")
    cleaned = value.strip().replace("\\", "/")
    path = Path(cleaned)
    if path.is_absolute() or ".." in path.parts or ":" in cleaned:
        raise WalkForwardPrepReviewError(f"{field_name} must stay inside project")
    return PROJECT_ROOT / path


def _read_csv(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise WalkForwardPrepReviewError(f"Missing required calibration CSV: {path}")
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


def _check(code: str, passed: bool, detail: Any) -> dict[str, Any]:
    return {"check_code": code, "passed": bool(passed), "detail": detail}


def _distribution(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    total = max(len(rows), 1)
    buckets: dict[tuple[str, str, str], int] = {}
    symbol_counts: dict[str, int] = {}
    timeframe_counts: dict[str, int] = {}
    family_counts: dict[str, int] = {}
    for row in rows:
        symbol = str(row.get("symbol", ""))
        timeframe = str(row.get("timeframe", ""))
        family = str(row.get("context_family", ""))
        buckets[(symbol, timeframe, family)] = buckets.get((symbol, timeframe, family), 0) + 1
        symbol_counts[symbol] = symbol_counts.get(symbol, 0) + 1
        timeframe_counts[timeframe] = timeframe_counts.get(timeframe, 0) + 1
        family_counts[family] = family_counts.get(family, 0) + 1
    rows_out = []
    for (symbol, timeframe, family), count in sorted(buckets.items()):
        rows_out.append({
            "symbol": symbol,
            "timeframe": timeframe,
            "context_family": family,
            "retained_event_count": count,
            "share_percent": round(count / total * 100.0, 6),
        })
    summary = {
        "symbol_count": len([k for k in symbol_counts if k]),
        "timeframe_count": len([k for k in timeframe_counts if k]),
        "context_family_count": len([k for k in family_counts if k]),
        "max_single_symbol_share_percent": round(max(symbol_counts.values(), default=0) / total * 100.0, 6),
        "max_single_timeframe_share_percent": round(max(timeframe_counts.values(), default=0) / total * 100.0, 6),
        "max_single_symbol_timeframe_share_percent": round(max(buckets.values(), default=0) / total * 100.0, 6),
        "retained_context_families": sorted(k for k in family_counts if k),
        "retained_symbols": sorted(k for k in symbol_counts if k),
        "retained_timeframes": sorted(k for k in timeframe_counts if k),
    }
    return rows_out, summary


def _select_top_passed_candidate(best_candidates: list[dict[str, Any]]) -> dict[str, Any]:
    passed = [row for row in best_candidates if _truthy(row.get("candidate_passed"))]
    if not passed:
        return {}
    return sorted(
        passed,
        key=lambda row: (
            _to_float(row.get("expectancy_usd"), 0.0),
            _to_float(row.get("profit_factor"), 0.0),
            _to_int(row.get("event_count"), 0),
        ),
        reverse=True,
    )[0]


def run_walk_forward_prep_review(
    *,
    overwrite: bool = False,
    progress: bool = False,
    smoke: bool = True,
    config_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    config = config_override or _load_json(CONFIG_PATH)
    source_policy = config["source_policy"]
    prep_policy = config["prep_policy"]
    output_policy = config["output_policy"]

    source_dir = _safe_path(source_policy["source_calibration_directory"], "source_calibration_directory")
    report_path = source_dir / source_policy["source_report_filename"]
    if not report_path.exists():
        raise WalkForwardPrepReviewError(f"Missing calibration report: {report_path}")
    source_report = _load_json(report_path)
    candidate_sweep = _read_csv(source_dir / source_policy["source_candidate_sweep_filename"])
    best_candidates = _read_csv(source_dir / source_policy["source_best_candidates_filename"])
    family_decision = _read_csv(source_dir / source_policy["source_family_decision_filename"])
    retained_events = _read_csv(source_dir / source_policy["source_retained_events_filename"])

    run_dir = _safe_path(output_policy["memory_report_directory"], "memory_report_directory") / output_policy["run_id"]
    if run_dir.exists() and overwrite:
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)

    top_candidate = _select_top_passed_candidate(best_candidates)
    distribution_rows, dist = _distribution(retained_events)
    retained_event_count = len(retained_events)
    retained_family_decisions = [row for row in family_decision if str(row.get("decision")) == "KEEP_BEST_CALIBRATED_THRESHOLD"]

    checks = [
        _check("SOURCE_CALIBRATION_STATUS_COMPLETED", source_report.get("context_filter_calibration_status") == source_policy["required_calibration_status"], source_report.get("context_filter_calibration_status")),
        _check("SOURCE_CALIBRATION_PASSED", source_report.get("calibration_passed") is source_policy["required_calibration_passed"], source_report.get("calibration_passed")),
        _check("SOURCE_NEXT_WALK_FORWARD_ALLOWED", source_report.get("next_walk_forward_allowed_for_review") is True, source_report.get("next_walk_forward_allowed_for_review")),
        _check("PASSED_CANDIDATE_COUNT_REQUIRED", _to_int(source_report.get("passed_candidate_count"), 0) >= int(prep_policy["required_passed_candidate_count"]), source_report.get("passed_candidate_count")),
        _check("RETAINED_FAMILY_COUNT_REQUIRED", len(retained_family_decisions) == int(prep_policy["required_retained_family_count"]), len(retained_family_decisions)),
        _check("TOP_CANDIDATE_PRESENT", bool(top_candidate), top_candidate.get("context_family", "")),
        _check("BEST_CONTEXT_FAMILY_EXPECTED", source_report.get("best_context_family") == source_policy["required_best_context_family"], source_report.get("best_context_family")),
        _check("BEST_CANDIDATE_EXPECTANCY_POSITIVE", _to_float(source_report.get("best_candidate_expectancy_usd"), 0.0) > float(prep_policy["minimum_best_candidate_expectancy_usd"]), source_report.get("best_candidate_expectancy_usd")),
        _check("BEST_CANDIDATE_PROFIT_FACTOR_GATE", _to_float(source_report.get("best_candidate_profit_factor"), 0.0) >= float(prep_policy["minimum_best_candidate_profit_factor"]), source_report.get("best_candidate_profit_factor")),
        _check("BEST_CANDIDATE_POSITIVE_SHARE_GATE", _to_float(source_report.get("best_candidate_positive_share_percent"), 0.0) >= float(prep_policy["minimum_best_candidate_positive_share_percent"]), source_report.get("best_candidate_positive_share_percent")),
        _check("RETAINED_EVENTS_MINIMUM", retained_event_count >= int(source_policy["minimum_retained_event_count"]), retained_event_count),
        _check("RETAINED_EVENTS_MATCH_BEST_CANDIDATE", retained_event_count == _to_int(source_report.get("best_candidate_event_count"), -1), {"retained_event_count": retained_event_count, "best_candidate_event_count": source_report.get("best_candidate_event_count")}),
        _check("RETAINED_EVENTS_MATCH_TOP_PASSED_CANDIDATE", retained_event_count == _to_int(top_candidate.get("event_count"), -1), {"retained_event_count": retained_event_count, "top_candidate_event_count": top_candidate.get("event_count")}),
        _check("SYMBOL_COVERAGE_MINIMUM", int(dist["symbol_count"]) >= int(prep_policy["minimum_symbol_count"]), dist["symbol_count"]),
        _check("TIMEFRAME_COVERAGE_MINIMUM", int(dist["timeframe_count"]) >= int(prep_policy["minimum_timeframe_count"]), dist["timeframe_count"]),
        _check("SINGLE_SYMBOL_CONCENTRATION_OK", float(dist["max_single_symbol_share_percent"]) <= float(prep_policy["maximum_single_symbol_share_percent"]), dist["max_single_symbol_share_percent"]),
        _check("SINGLE_TIMEFRAME_CONCENTRATION_OK", float(dist["max_single_timeframe_share_percent"]) <= float(prep_policy["maximum_single_timeframe_share_percent"]), dist["max_single_timeframe_share_percent"]),
        _check("SINGLE_SYMBOL_TIMEFRAME_CONCENTRATION_OK", float(dist["max_single_symbol_timeframe_share_percent"]) <= float(prep_policy["maximum_single_symbol_timeframe_share_percent"]), dist["max_single_symbol_timeframe_share_percent"]),
        _check("NO_HEAVY_BACKTEST_EXECUTED", config["governance"].get("heavy_backtest_executed") is False, config["governance"].get("heavy_backtest_executed")),
        _check("NO_WALK_FORWARD_EXECUTED", config["governance"].get("walk_forward_executed") is False, config["governance"].get("walk_forward_executed")),
    ]
    blockers = [row["check_code"] for row in checks if not row["passed"]]
    prep_passed = not blockers

    candidate_config = {
        "version": config["version"],
        "source_step": "CleanFull v0.45.3.7 Context Filter Calibration / Threshold Sweep",
        "next_allowed_step": "CleanFull v0.45.4.2 Non-Overlapping Walk-Forward Validation / Retained Context Only" if prep_passed else "HELD_FOR_CALIBRATION_OUTPUT_REVIEW",
        "walk_forward_scope": "RETAINED_CONTEXT_ONLY_NO_STRATEGY_ROUTER",
        "retained_context_family": source_report.get("best_context_family", ""),
        "best_candidate_params_json": source_report.get("best_candidate_params_json", top_candidate.get("candidate_params_json", "")),
        "retained_event_count": retained_event_count,
        "symbol_count": dist["symbol_count"],
        "timeframe_count": dist["timeframe_count"],
        "round_trip_cost_bps": 20.0,
        "required_net_bps": 25.0,
        "non_overlapping_walk_forward_required": True,
        "all_window_denominator_required": True,
        "zero_trade_variants_disqualified": True,
        "no_heavy_backtest_in_this_step": True,
        "no_orders": True,
        "no_live_trading": True,
    }

    if prep_passed:
        decision = "WALK_FORWARD_PREP_REVIEW_READY_FOR_RETAINED_CONTEXT_WALK_FORWARD"
    else:
        decision = "WALK_FORWARD_PREP_REVIEW_COMPLETED_HELD_INTEGRITY_ISSUES"

    report = {
        "walk_forward_prep_status": "WALK_FORWARD_PREP_REVIEW_COMPLETED",
        "walk_forward_prep_decision": decision,
        "smoke_mode": smoke,
        "source_calibration_status": source_report.get("context_filter_calibration_status", ""),
        "source_calibration_decision": source_report.get("context_filter_calibration_decision", ""),
        "source_calibration_passed": source_report.get("calibration_passed", False),
        "source_candidate_threshold_set_count": source_report.get("candidate_threshold_set_count", 0),
        "source_passed_candidate_count": source_report.get("passed_candidate_count", 0),
        "candidate_sweep_row_count": len(candidate_sweep),
        "best_candidates_row_count": len(best_candidates),
        "family_decision_row_count": len(family_decision),
        "retained_event_count": retained_event_count,
        "retained_context_family_count": dist["context_family_count"],
        "retained_context_family": ",".join(dist["retained_context_families"]),
        "retained_symbol_count": dist["symbol_count"],
        "retained_timeframe_count": dist["timeframe_count"],
        "max_single_symbol_share_percent": dist["max_single_symbol_share_percent"],
        "max_single_timeframe_share_percent": dist["max_single_timeframe_share_percent"],
        "max_single_symbol_timeframe_share_percent": dist["max_single_symbol_timeframe_share_percent"],
        "best_context_family": source_report.get("best_context_family", ""),
        "best_candidate_event_count": source_report.get("best_candidate_event_count", 0),
        "best_candidate_expectancy_usd": source_report.get("best_candidate_expectancy_usd", 0.0),
        "best_candidate_profit_factor": source_report.get("best_candidate_profit_factor", 0.0),
        "best_candidate_positive_share_percent": source_report.get("best_candidate_positive_share_percent", 0.0),
        "integrity_check_count": len(checks),
        "integrity_pass_count": sum(1 for row in checks if row["passed"]),
        "integrity_failure_count": len(blockers),
        "coverage_passed": retained_event_count >= int(source_policy["minimum_retained_event_count"]),
        "concentration_review_passed": all(row["passed"] for row in checks if "CONCENTRATION" in row["check_code"]),
        "prep_review_passed": prep_passed,
        "next_retained_context_walk_forward_allowed": prep_passed,
        "next_heavy_backtest_required_now": False,
        "network_used": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "blocker_summary": blockers,
        "report_path": str(run_dir / output_policy["report_filename"]),
        "integrity_checks_path": str(run_dir / output_policy["integrity_checks_filename"]),
        "distribution_path": str(run_dir / output_policy["distribution_filename"]),
        "walk_forward_candidate_config_path": str(run_dir / output_policy["candidate_config_filename"]),
        "created_at_utc": _utc_now(),
    }

    _write_json(run_dir / output_policy["report_filename"], report)
    _write_csv(run_dir / output_policy["integrity_checks_filename"], checks)
    _write_csv(run_dir / output_policy["distribution_filename"], distribution_rows)
    _write_json(run_dir / output_policy["candidate_config_filename"], candidate_config)
    _progress(progress, f"retained_events={retained_event_count} checks={len(checks)} failures={len(blockers)}")
    return report


def _print_report(report: dict[str, Any]) -> None:
    print("CLEANFULL_4539_WALK_FORWARD_PREP_REVIEW")
    keys = [
        "walk_forward_prep_status",
        "walk_forward_prep_decision",
        "smoke_mode",
        "source_calibration_status",
        "source_calibration_decision",
        "source_calibration_passed",
        "source_candidate_threshold_set_count",
        "source_passed_candidate_count",
        "candidate_sweep_row_count",
        "best_candidates_row_count",
        "family_decision_row_count",
        "retained_event_count",
        "retained_context_family_count",
        "retained_context_family",
        "retained_symbol_count",
        "retained_timeframe_count",
        "max_single_symbol_share_percent",
        "max_single_timeframe_share_percent",
        "max_single_symbol_timeframe_share_percent",
        "best_context_family",
        "best_candidate_event_count",
        "best_candidate_expectancy_usd",
        "best_candidate_profit_factor",
        "best_candidate_positive_share_percent",
        "integrity_check_count",
        "integrity_pass_count",
        "integrity_failure_count",
        "coverage_passed",
        "concentration_review_passed",
        "prep_review_passed",
        "next_retained_context_walk_forward_allowed",
        "next_heavy_backtest_required_now",
        "blocker_summary",
        "report_path",
        "integrity_checks_path",
        "distribution_path",
        "walk_forward_candidate_config_path",
    ]
    for key in keys:
        print(f"{key}={report.get(key)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CleanFull 45.3.9 walk-forward prep review")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = run_walk_forward_prep_review(overwrite=args.overwrite, progress=args.progress, smoke=args.smoke)
    except WalkForwardPrepReviewError as exc:
        print("CLEANFULL_4539_WALK_FORWARD_PREP_REVIEW")
        print("walk_forward_prep_status=WALK_FORWARD_PREP_REVIEW_FAILED")
        print("walk_forward_prep_decision=WALK_FORWARD_PREP_SOURCE_OR_INTEGRITY_ERROR")
        print(f"error={exc}")
        return 1
    _print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
