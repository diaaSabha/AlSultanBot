"""CleanFull v0.45.4.2 Context Filter Calibration / Threshold Sweep.

Consumes v0.45.3.5 contextual-filtered event rows and searches stricter or
alternative thresholds for each context family. It does not execute strategies,
walk-forward validation, paper trading, orders, network calls, ML, EV, Kelly, or
leverage. It is a diagnostic calibration layer only.
"""
from __future__ import annotations

import argparse
import csv
import itertools
import json
import math
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_ROOT / "config" / "context_filter_calibration_threshold_sweep.json"

CANDIDATE_SWEEP_FILENAME = "context_filter_calibration_candidate_sweep.csv"
BEST_CANDIDATES_FILENAME = "context_filter_calibration_best_candidates.csv"
FAMILY_DECISION_FILENAME = "context_filter_calibration_family_decision_map.csv"
RETAINED_EVENTS_FILENAME = "context_filter_calibration_retained_events.csv"


class ContextFilterCalibrationError(ValueError):
    """Raised when context filter calibration cannot run safely."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _progress(enabled: bool, message: str) -> None:
    if enabled:
        print(f"[CleanFull 45.3.9] {message}", flush=True)


def _load_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ContextFilterCalibrationError(f"Missing JSON config: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ContextFilterCalibrationError(f"Invalid JSON config: {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ContextFilterCalibrationError(f"JSON config must contain an object: {path}")
    return data


def _safe_path(value: str, field_name: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ContextFilterCalibrationError(f"{field_name} must be a non-empty project-relative path")
    cleaned = value.strip().replace("\\", "/")
    path = Path(cleaned)
    if path.is_absolute() or ".." in path.parts or ":" in cleaned:
        raise ContextFilterCalibrationError(f"{field_name} must stay inside project")
    return PROJECT_ROOT / path


def _read_csv(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise ContextFilterCalibrationError(f"Missing contextual filtered events: {path}")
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
    return sum(values) / len(values) if values else default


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
    return {
        "event_count": count,
        "positive_label_count": len(positives),
        "negative_label_count": len(negatives),
        "neutral_label_count": len(neutrals),
        "positive_label_share_percent": round(len(positives) / max(count, 1) * 100.0, 6),
        "avg_net_return_bps": round(_mean(net_bps), 6),
        "total_net_pnl_usd": round(sum(net_pnls), 6),
        "avg_win_usd": round(avg_win, 6),
        "avg_loss_usd": round(avg_loss, 6),
        "expectancy_usd": round(expectancy, 6),
        "max_drawdown_usd": round(max_dd, 6),
        "expectancy_over_drawdown": round(expectancy_over_drawdown, 6),
        "profit_factor": round(profit_factor, 6),
        "tp_hit_count": sum(1 for row in rows if str(row.get("exit_reason")) == "TP_HIT"),
        "sl_hit_count": sum(1 for row in rows if str(row.get("exit_reason")) == "SL_HIT"),
        "hurdle_fail_count": sum(1 for row in rows if str(row.get("exit_reason")) == "HURDLE_FAIL"),
    }


def _baseline_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    accepted = [row for row in rows if _truthy(row.get("context_accepted"))]
    rejected = [row for row in rows if not _truthy(row.get("context_accepted"))]
    all_metrics = _quality_metrics(rows)
    accepted_metrics = _quality_metrics(accepted)
    rejected_metrics = _quality_metrics(rejected)
    return {
        "all_event_count": len(rows),
        "accepted_event_count": len(accepted),
        "rejected_event_count": len(rejected),
        "all_expectancy_usd": all_metrics["expectancy_usd"],
        "accepted_expectancy_usd": accepted_metrics["expectancy_usd"],
        "rejected_expectancy_usd": rejected_metrics["expectancy_usd"],
        "all_positive_share_percent": all_metrics["positive_label_share_percent"],
        "accepted_positive_share_percent": accepted_metrics["positive_label_share_percent"],
        "rejected_positive_share_percent": rejected_metrics["positive_label_share_percent"],
    }


def _candidate_grid(family: str, grid: dict[str, Any]) -> list[dict[str, Any]]:
    family_grid = grid.get(family, {})
    keys = list(family_grid.keys())
    values = [family_grid[key] for key in keys]
    candidates: list[dict[str, Any]] = []
    for combo in itertools.product(*values):
        candidates.append({keys[i]: combo[i] for i in range(len(keys))})
    return candidates


def _row_matches_family(row: dict[str, Any], family: str, params: dict[str, Any]) -> bool:
    direction = str(row.get("direction", "LONG")).upper()
    if family == "WICK_LIQUIDITY_SWEEP":
        wick = _to_float(row.get("lower_wick_ratio" if direction == "LONG" else "upper_wick_ratio"), 0.0)
        recovery_ok = _to_float(row.get("sweep_recovery"), 0.0) >= 1.0 if params.get("require_sweep_recovery", True) else True
        return wick >= float(params.get("wick_min_ratio", 0.45)) and recovery_ok
    if family == "BREAKOUT_VOLUME_CONFIRMATION":
        breakout_ok = _to_float(row.get("breakout"), 0.0) >= 1.0 if params.get("require_breakout", True) else True
        return breakout_ok and _to_float(row.get("volume_ratio"), 0.0) >= float(params.get("breakout_min_volume_ratio", 1.25))
    if family == "COMPRESSION_BREAKOUT_SETUP":
        return (
            _to_float(row.get("compression_width_percent"), 999.0) <= float(params.get("compression_max_range_percent", 1.8))
            and _to_float(row.get("atr_ratio"), 999.0) <= float(params.get("compression_max_atr_ratio", 0.82))
        )
    if family == "CROSS_SECTIONAL_TOP_GAINER":
        threshold = float(params.get("cross_sectional_z_threshold", 1.5))
        z = _to_float(row.get("z_score"), 0.0)
        return z >= threshold if direction == "LONG" else z <= -threshold
    if family == "RANGE_MEAN_REVERSION_CONTEXT":
        edge = float(params.get("range_edge_zone", 0.22))
        position = _to_float(row.get("range_position"), 0.5)
        near_edge = position <= edge if direction == "LONG" else position >= 1.0 - edge
        return (
            float(row.get("range_width_percent", 0.0) or 0.0) <= float(params.get("range_max_width_percent", 4.5))
            and _to_float(row.get("directional_efficiency"), 1.0) <= float(params.get("range_max_directional_efficiency", 0.42))
            and near_edge
            and _to_float(row.get("breakout"), 0.0) < 1.0
        )
    return False


def _evaluate_candidate(
    rows: list[dict[str, Any]],
    family: str,
    params: dict[str, Any],
    baseline: dict[str, Any],
    policy: dict[str, Any],
) -> dict[str, Any]:
    bucket = [row for row in rows if _row_matches_family(row, family, params)]
    metrics = _quality_metrics(bucket)
    accepted_expectancy = _to_float(baseline.get("accepted_expectancy_usd"), 0.0)
    accepted_share = _to_float(baseline.get("accepted_positive_share_percent"), 0.0)
    expectancy_lift = _to_float(metrics.get("expectancy_usd"), 0.0) - accepted_expectancy
    positive_share_lift = _to_float(metrics.get("positive_label_share_percent"), 0.0) - accepted_share
    min_events = int(policy.get("minimum_events_per_candidate", 50))
    passed = (
        int(metrics.get("event_count", 0)) >= min_events
        and _to_float(metrics.get("expectancy_usd"), 0.0) > float(policy.get("minimum_positive_expectancy_usd", 0.0))
        and _to_float(metrics.get("profit_factor"), 0.0) >= float(policy.get("minimum_profit_factor", 1.0))
        and expectancy_lift > float(policy.get("minimum_expectancy_lift_usd", 0.0))
        and positive_share_lift > float(policy.get("minimum_positive_share_lift_percent", 0.0))
    )
    return {
        "context_family": family,
        "candidate_params_json": json.dumps(params, sort_keys=True),
        **metrics,
        "expectancy_lift_vs_previous_accepted_usd": round(expectancy_lift, 6),
        "positive_share_lift_vs_previous_accepted_percent": round(positive_share_lift, 6),
        "candidate_passed": passed,
        "candidate_decision": "KEEP_CALIBRATED_FILTER" if passed else "REJECT_OR_RECALIBRATE_CANDIDATE",
    }


def _family_decisions(candidate_rows: list[dict[str, Any]], top_per_family: int) -> list[dict[str, Any]]:
    families = sorted({row["context_family"] for row in candidate_rows})
    output: list[dict[str, Any]] = []
    for family in families:
        rows = [row for row in candidate_rows if row["context_family"] == family]
        rows = sorted(rows, key=lambda row: (
            bool(row.get("candidate_passed")),
            _to_float(row.get("expectancy_usd"), 0.0),
            _to_float(row.get("profit_factor"), 0.0),
            _to_int(row.get("event_count"), 0),
        ), reverse=True)
        best = rows[0] if rows else {}
        passed_rows = [row for row in rows if _truthy(row.get("candidate_passed"))]
        if passed_rows:
            decision = "KEEP_BEST_CALIBRATED_THRESHOLD"
        elif rows and _to_int(best.get("event_count"), 0) > 0:
            decision = "RECALIBRATE_OR_REJECT_AFTER_REVIEW"
        else:
            decision = "REJECT_NO_USABLE_CANDIDATES"
        output.append({
            "context_family": family,
            "candidate_count": len(rows),
            "passed_candidate_count": len(passed_rows),
            "best_candidate_params_json": best.get("candidate_params_json", ""),
            "best_event_count": best.get("event_count", 0),
            "best_expectancy_usd": best.get("expectancy_usd", 0.0),
            "best_profit_factor": best.get("profit_factor", 0.0),
            "best_positive_label_share_percent": best.get("positive_label_share_percent", 0.0),
            "decision": decision,
        })
    return output


def run_context_filter_calibration_threshold_sweep(
    *,
    overwrite: bool = False,
    progress: bool = False,
    smoke: bool = True,
    config_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    config = config_override or _load_json(CONFIG_PATH)
    source_policy = config["source_policy"]
    policy = config["calibration_policy"]
    output_policy = config["output_policy"]

    source_path = _safe_path(source_policy["source_filtered_events_path"], "source_filtered_events_path")
    rows = _read_csv(source_path)
    if len(rows) < int(source_policy["minimum_source_filtered_events"]):
        raise ContextFilterCalibrationError(f"Insufficient source filtered events: {len(rows)}")
    max_events = int(policy.get("max_events_smoke", 0)) if smoke else 0
    if max_events:
        rows = rows[:max_events]

    run_dir = _safe_path(output_policy["memory_report_directory"], "memory_report_directory") / output_policy["run_id"]
    if run_dir.exists() and overwrite:
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)

    baseline = _baseline_metrics(rows)
    grid = policy.get("candidate_grid", {})
    candidate_rows: list[dict[str, Any]] = []
    for family in sorted(grid.keys()):
        for params in _candidate_grid(family, grid):
            candidate_rows.append(_evaluate_candidate(rows, family, params, baseline, policy))
        _progress(progress, f"swept {family}: candidates={len([r for r in candidate_rows if r['context_family'] == family])}")

    candidate_rows = sorted(candidate_rows, key=lambda row: (
        bool(row.get("candidate_passed")),
        _to_float(row.get("expectancy_usd"), 0.0),
        _to_float(row.get("profit_factor"), 0.0),
        _to_int(row.get("event_count"), 0),
    ), reverse=True)
    family_decisions = _family_decisions(candidate_rows, int(policy.get("top_candidates_per_family", 10)))
    passed_candidates = [row for row in candidate_rows if _truthy(row.get("candidate_passed"))]
    retained_families = [row for row in family_decisions if row.get("decision") == "KEEP_BEST_CALIBRATED_THRESHOLD"]
    recalibrate_families = [row for row in family_decisions if row.get("decision") == "RECALIBRATE_OR_REJECT_AFTER_REVIEW"]
    rejected_families = [row for row in family_decisions if row.get("decision") == "REJECT_NO_USABLE_CANDIDATES"]
    best_candidate = candidate_rows[0] if candidate_rows else {}
    retained_events: list[dict[str, Any]] = []
    if passed_candidates:
        top = passed_candidates[0]
        params = json.loads(str(top.get("candidate_params_json", "{}")))
        family = str(top.get("context_family", ""))
        retained_events = [row for row in rows if _row_matches_family(row, family, params)]

    coverage_passed = (
        len(rows) >= int(source_policy["minimum_source_filtered_events"])
        and len(grid.keys()) >= int(source_policy["minimum_context_family_count"])
        and len(candidate_rows) > 0
    )
    calibration_passed = coverage_passed and bool(passed_candidates) and bool(retained_families)
    blockers: list[str] = []
    if not coverage_passed:
        blockers.append("INSUFFICIENT_CALIBRATION_COVERAGE")
    if not passed_candidates:
        blockers.append("NO_THRESHOLD_CANDIDATE_WITH_POSITIVE_EXPECTANCY")
    if not retained_families:
        blockers.append("NO_CONTEXT_FAMILY_RETAINED_AFTER_CALIBRATION")

    if calibration_passed:
        decision = "CONTEXT_FILTER_CALIBRATION_READY_FOR_WALK_FORWARD_PREP_REVIEW"
    else:
        decision = "CONTEXT_FILTER_CALIBRATION_COMPLETED_HELD_NO_USABLE_THRESHOLD_SET"

    report = {
        "context_filter_calibration_status": "CONTEXT_FILTER_CALIBRATION_THRESHOLD_SWEEP_COMPLETED",
        "context_filter_calibration_decision": decision,
        "smoke_mode": smoke,
        "source_filtered_event_count": len(rows),
        "candidate_threshold_set_count": len(candidate_rows),
        "context_family_count": len(grid.keys()),
        "passed_candidate_count": len(passed_candidates),
        "retained_context_family_count": len(retained_families),
        "recalibrate_context_family_count": len(recalibrate_families),
        "rejected_context_family_count": len(rejected_families),
        "baseline_accepted_expectancy_usd": baseline["accepted_expectancy_usd"],
        "baseline_rejected_expectancy_usd": baseline["rejected_expectancy_usd"],
        "baseline_accepted_positive_share_percent": baseline["accepted_positive_share_percent"],
        "best_context_family": best_candidate.get("context_family", ""),
        "best_candidate_params_json": best_candidate.get("candidate_params_json", ""),
        "best_candidate_event_count": best_candidate.get("event_count", 0),
        "best_candidate_expectancy_usd": best_candidate.get("expectancy_usd", 0.0),
        "best_candidate_profit_factor": best_candidate.get("profit_factor", 0.0),
        "best_candidate_positive_share_percent": best_candidate.get("positive_label_share_percent", 0.0),
        "coverage_passed": coverage_passed,
        "calibration_passed": calibration_passed,
        "next_walk_forward_allowed_for_review": calibration_passed,
        "next_filter_redesign_required": not calibration_passed,
        "next_heavy_backtest_required_now": False,
        "network_used": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "blocker_summary": blockers,
        "report_path": str(run_dir / output_policy["report_filename"]),
        "candidate_sweep_path": str(run_dir / output_policy["candidate_sweep_filename"]),
        "best_candidates_path": str(run_dir / output_policy["best_candidates_filename"]),
        "family_decision_path": str(run_dir / output_policy["family_decision_filename"]),
        "retained_events_path": str(run_dir / output_policy["retained_events_filename"]),
        "created_at_utc": _utc_now(),
    }

    top_n = int(policy.get("top_candidates_per_family", 10))
    best_candidates = []
    for family in sorted(grid.keys()):
        family_rows = [row for row in candidate_rows if row.get("context_family") == family]
        best_candidates.extend(family_rows[:top_n])

    _write_json(run_dir / output_policy["report_filename"], report)
    _write_csv(run_dir / output_policy["candidate_sweep_filename"], candidate_rows)
    _write_csv(run_dir / output_policy["best_candidates_filename"], best_candidates)
    _write_csv(run_dir / output_policy["family_decision_filename"], family_decisions)
    _write_csv(run_dir / output_policy["retained_events_filename"], retained_events)
    _progress(progress, f"candidate_sets={len(candidate_rows)} passed={len(passed_candidates)} retained_families={len(retained_families)}")
    return report


def _print_report(report: dict[str, Any]) -> None:
    print("CLEANFULL_4539_CONTEXT_FILTER_CALIBRATION_THRESHOLD_SWEEP")
    keys = [
        "context_filter_calibration_status",
        "context_filter_calibration_decision",
        "smoke_mode",
        "source_filtered_event_count",
        "candidate_threshold_set_count",
        "context_family_count",
        "passed_candidate_count",
        "retained_context_family_count",
        "recalibrate_context_family_count",
        "rejected_context_family_count",
        "baseline_accepted_expectancy_usd",
        "baseline_rejected_expectancy_usd",
        "best_context_family",
        "best_candidate_event_count",
        "best_candidate_expectancy_usd",
        "best_candidate_profit_factor",
        "best_candidate_positive_share_percent",
        "coverage_passed",
        "calibration_passed",
        "next_walk_forward_allowed_for_review",
        "next_filter_redesign_required",
        "next_heavy_backtest_required_now",
        "blocker_summary",
        "report_path",
        "candidate_sweep_path",
        "best_candidates_path",
        "family_decision_path",
        "retained_events_path",
    ]
    for key in keys:
        print(f"{key}={report.get(key)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CleanFull 45.3.9 context filter calibration threshold sweep")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = run_context_filter_calibration_threshold_sweep(overwrite=args.overwrite, progress=args.progress, smoke=args.smoke)
    except ContextFilterCalibrationError as exc:
        print("CLEANFULL_4539_CONTEXT_FILTER_CALIBRATION_THRESHOLD_SWEEP")
        print("context_filter_calibration_status=CONTEXT_FILTER_CALIBRATION_FAILED")
        print("context_filter_calibration_decision=CONTEXT_FILTER_CALIBRATION_SOURCE_OR_REVIEW_ERROR")
        print(f"error={exc}")
        return 1
    _print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
