"""CleanFull v0.45.4.2 Market State Labeler Validation + State Transition Diagnostics.

Reads the v0.45.4.0 adaptive market intelligence outputs and validates whether the
market-state labeler is usable for adaptive research. This module does not activate
strategy runtime, paper trading, live trading, network access, or order paths.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

CONFIG_PATH = Path("config/market_state_labeler_validation_diagnostics.json")
OUTPUT_ROOT = Path("memory/market_state_labeler_validation_diagnostics")
RUN_ID = "LOCAL-CLEANFULL-4542-MARKET-STATE-LABELER-VALIDATION"


def _load_config() -> dict[str, Any]:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def _ensure_output(overwrite: bool) -> Path:
    out = OUTPUT_ROOT / RUN_ID
    if overwrite and out.exists():
        for path in sorted(out.rglob("*"), reverse=True):
            if path.is_file():
                path.unlink()
            elif path.is_dir():
                path.rmdir()
    out.mkdir(parents=True, exist_ok=True)
    return out


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        keys: list[str] = []
        for row in rows:
            for key in row:
                if key not in keys:
                    keys.append(key)
        fieldnames = keys
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _source_paths(source_dir: Path, required: list[str]) -> dict[str, Path]:
    return {name: source_dir / name for name in required}


def _state_distribution(states: list[dict[str, str]]) -> tuple[list[dict[str, Any]], Counter[str]]:
    counts: Counter[str] = Counter(str(row.get("market_state", "UNKNOWN")) for row in states)
    total = sum(counts.values())
    rows: list[dict[str, Any]] = []
    for state, count in sorted(counts.items()):
        share = count / total * 100.0 if total else 0.0
        rows.append({"market_state": state, "observation_count": count, "share_percent": round(share, 6)})
    return rows, counts


def _transition_matrix(states: list[dict[str, str]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    ordered = sorted(states, key=lambda row: _safe_int(row.get("open_time")))
    transitions: Counter[tuple[str, str]] = Counter()
    run_lengths: list[dict[str, Any]] = []
    enriched: list[dict[str, Any]] = []
    previous_state = ""
    current_state = ""
    current_start = None
    current_len = 0
    transition_count = 0

    for index, row in enumerate(ordered):
        state = str(row.get("market_state", "UNKNOWN"))
        changed = bool(index > 0 and state != previous_state)
        enriched_row = dict(row)
        enriched_row["sequence_index"] = index
        enriched_row["previous_market_state"] = previous_state if previous_state else "NONE"
        enriched_row["state_transition_flag"] = 1 if changed else 0
        enriched.append(enriched_row)
        if index == 0:
            current_state = state
            current_start = row.get("open_time", "")
            current_len = 1
        elif state == current_state:
            current_len += 1
        else:
            transition_count += 1
            transitions[(current_state, state)] += 1
            run_lengths.append({
                "market_state": current_state,
                "run_start_open_time": current_start,
                "run_length_observations": current_len,
            })
            current_state = state
            current_start = row.get("open_time", "")
            current_len = 1
        previous_state = state
    if ordered:
        run_lengths.append({
            "market_state": current_state,
            "run_start_open_time": current_start,
            "run_length_observations": current_len,
        })

    matrix_rows: list[dict[str, Any]] = []
    total_transitions = sum(transitions.values())
    for (from_state, to_state), count in sorted(transitions.items()):
        matrix_rows.append({
            "from_market_state": from_state,
            "to_market_state": to_state,
            "transition_count": count,
            "transition_share_percent": round(count / total_transitions * 100.0, 6) if total_transitions else 0.0,
        })
    return matrix_rows, run_lengths, enriched


def _run_length_summary(run_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[int]] = defaultdict(list)
    for row in run_rows:
        grouped[str(row.get("market_state", "UNKNOWN"))].append(_safe_int(row.get("run_length_observations")))
    summary: list[dict[str, Any]] = []
    for state, values in sorted(grouped.items()):
        values_sorted = sorted(values)
        midpoint = len(values_sorted) // 2
        if not values_sorted:
            median = 0.0
        elif len(values_sorted) % 2 == 1:
            median = float(values_sorted[midpoint])
        else:
            median = (values_sorted[midpoint - 1] + values_sorted[midpoint]) / 2.0
        summary.append({
            "market_state": state,
            "run_count": len(values_sorted),
            "min_run_length": min(values_sorted) if values_sorted else 0,
            "median_run_length": round(median, 6),
            "max_run_length": max(values_sorted) if values_sorted else 0,
            "avg_run_length": round(sum(values_sorted) / len(values_sorted), 6) if values_sorted else 0.0,
        })
    return summary


def _allowed_cell_alignment(selector_rows: list[dict[str, str]], policy: dict[str, Any]) -> list[dict[str, Any]]:
    defensive = set(policy.get("defensive_states", []))
    constructive = set(policy.get("constructive_states", []))
    rows: list[dict[str, Any]] = []
    for row in selector_rows:
        state = str(row.get("market_state", ""))
        decision = str(row.get("selector_decision", row.get("decision", "")))
        allowed_text = str(row.get("allowed", "")).lower()
        allowed = allowed_text in {"true", "1", "yes"} or decision.upper().startswith("ALLOW")
        alignment = "PASS"
        reason = "ALIGNED"
        if allowed and state in defensive:
            alignment = "FAIL"
            reason = "ALLOWED_IN_DEFENSIVE_STATE"
        elif allowed and state not in constructive:
            alignment = "WARN"
            reason = "ALLOWED_IN_NON_CONSTRUCTIVE_STATE"
        elif not allowed and state in defensive:
            reason = "DEFENSIVE_STATE_DISABLED"
        rows.append({
            "strategy_family": row.get("strategy_family", ""),
            "market_state": state,
            "event_count": row.get("event_count", ""),
            "expectancy_bps": row.get("expectancy_bps", ""),
            "profit_factor": row.get("profit_factor", ""),
            "allowed": allowed,
            "alignment_status": alignment,
            "alignment_reason": reason,
        })
    return rows


def _diagnostic_checks(report: dict[str, Any], states: list[dict[str, str]], distribution_rows: list[dict[str, Any]], transition_rows: list[dict[str, Any]], run_summary: list[dict[str, Any]], alignment_rows: list[dict[str, Any]], source_files_present: bool, policy: dict[str, Any]) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    obs_count = len(states)
    state_count = len(distribution_rows)
    max_share = max((_safe_float(row.get("share_percent")) for row in distribution_rows), default=0.0)
    low_edge_share = next((_safe_float(row.get("share_percent")) for row in distribution_rows if row.get("market_state") == "LOW_EDGE_NO_TRADE"), 0.0)
    transition_count = sum(_safe_int(row.get("transition_count")) for row in transition_rows)
    transition_flip_rate = transition_count / max(obs_count - 1, 1) * 100.0 if obs_count else 0.0
    medians = [_safe_float(row.get("median_run_length")) for row in run_summary]
    median_run_length_overall = sorted(medians)[len(medians)//2] if medians else 0.0
    required_states = set(policy.get("required_states", []))
    observed_states = {str(row.get("market_state")) for row in distribution_rows}
    missing_states = sorted(required_states - observed_states)
    alignment_failures = [row for row in alignment_rows if row.get("alignment_status") == "FAIL"]

    def add(name: str, passed: bool, detail: Any) -> None:
        checks.append({"check_name": name, "status": "PASS" if passed else "FAIL", "detail": detail})

    add("SOURCE_FILES_PRESENT", source_files_present, source_files_present)
    add("SOURCE_CANONICAL_DATASET_PASSED", bool(report.get("canonical_dataset_passed", False)), report.get("canonical_dataset_passed"))
    add("OBSERVATION_COUNT_GATE", obs_count >= int(policy["minimum_market_state_observations"]), obs_count)
    add("STATE_COUNT_GATE", state_count >= int(policy["minimum_state_count"]), state_count)
    add("REQUIRED_STATES_PRESENT", not missing_states, missing_states)
    add("MAX_SINGLE_STATE_SHARE_GATE", max_share <= float(policy["maximum_single_state_share_percent"]), round(max_share, 6))
    add("LOW_EDGE_SHARE_REVIEW_GATE", low_edge_share <= float(policy["maximum_low_edge_share_percent_review"]), round(low_edge_share, 6))
    add("TRANSITION_COUNT_GATE", transition_count >= int(policy["minimum_transition_count"]), transition_count)
    add("TRANSITION_FLIP_RATE_GATE", transition_flip_rate <= float(policy["maximum_transition_flip_rate_percent"]), round(transition_flip_rate, 6))
    add("MEDIAN_RUN_LENGTH_GATE", median_run_length_overall >= float(policy["minimum_median_state_run_length"]), round(median_run_length_overall, 6))
    add("ALLOWED_CELL_ALIGNMENT_GATE", not alignment_failures, len(alignment_failures))
    return checks


def run_default_market_state_labeler_validation_diagnostics(overwrite: bool = False, progress: bool = False, smoke: bool = True) -> dict[str, Any]:
    config = _load_config()
    out = _ensure_output(overwrite)
    source_dir = Path(config["source_adaptive_market_intelligence_directory"])
    required = list(config["required_source_files"])
    source_paths = _source_paths(source_dir, required)
    source_files_present = all(path.exists() for path in source_paths.values())

    source_report = _read_json(source_paths["adaptive_market_intelligence_report.json"])
    market_states = _read_csv(source_paths["market_state_timeseries.csv"])
    selector_rows = _read_csv(source_paths["adaptive_selector_decisions.csv"])
    performance_rows = _read_csv(source_paths["strategy_regime_performance_matrix.csv"])

    distribution_rows, counts = _state_distribution(market_states)
    transition_rows, run_rows, enriched_rows = _transition_matrix(market_states)
    run_summary = _run_length_summary(run_rows)
    alignment_rows = _allowed_cell_alignment(selector_rows, config["validation_policy"])
    checks = _diagnostic_checks(source_report, market_states, distribution_rows, transition_rows, run_summary, alignment_rows, source_files_present, config["validation_policy"])

    fail_count = sum(1 for row in checks if row["status"] != "PASS")
    transition_count = sum(_safe_int(row.get("transition_count")) for row in transition_rows)
    obs_count = len(market_states)
    max_state = max(distribution_rows, key=lambda row: _safe_float(row.get("share_percent")), default={"market_state": "", "share_percent": 0.0})
    low_edge_share = next((_safe_float(row.get("share_percent")) for row in distribution_rows if row.get("market_state") == "LOW_EDGE_NO_TRADE"), 0.0)
    allowed_alignment_failures = sum(1 for row in alignment_rows if row.get("alignment_status") == "FAIL")
    constructive_allowed_count = sum(1 for row in alignment_rows if row.get("allowed") is True and row.get("alignment_status") == "PASS")
    transition_flip_rate = transition_count / max(obs_count - 1, 1) * 100.0 if obs_count else 0.0

    validation_passed = fail_count == 0
    decision = "MARKET_STATE_LABELER_VALIDATION_READY_FOR_STATE_AWARE_SELECTOR_REVIEW" if validation_passed else "MARKET_STATE_LABELER_VALIDATION_HELD_FOR_LABELER_RECALIBRATION"
    blockers = [row["check_name"] for row in checks if row["status"] != "PASS"]

    report: dict[str, Any] = {
        "report_created_at_utc": datetime.now(timezone.utc).isoformat(),
        "step_id": "45.4.2",
        "version": "0.45.4.2",
        "market_state_labeler_validation_status": "MARKET_STATE_LABELER_VALIDATION_COMPLETED",
        "market_state_labeler_validation_decision": decision,
        "smoke_mode": bool(smoke),
        "source_adaptive_market_intelligence_status": source_report.get("adaptive_market_intelligence_status", ""),
        "source_adaptive_market_intelligence_decision": source_report.get("adaptive_market_intelligence_decision", ""),
        "source_canonical_dataset_passed": bool(source_report.get("canonical_dataset_passed", False)),
        "source_dataset_file_count": _safe_int(source_report.get("dataset_file_count")),
        "source_files_present": source_files_present,
        "market_state_observation_count": obs_count,
        "market_state_count": len(distribution_rows),
        "market_state_distribution": dict(sorted(counts.items())),
        "dominant_market_state": max_state.get("market_state", ""),
        "dominant_market_state_share_percent": _safe_float(max_state.get("share_percent")),
        "low_edge_no_trade_share_percent": round(low_edge_share, 6),
        "transition_count": transition_count,
        "transition_pair_count": len(transition_rows),
        "transition_flip_rate_percent": round(transition_flip_rate, 6),
        "run_length_state_count": len(run_summary),
        "allowed_cell_count": sum(1 for row in alignment_rows if row.get("allowed") is True),
        "constructive_allowed_cell_count": constructive_allowed_count,
        "allowed_cell_alignment_failure_count": allowed_alignment_failures,
        "performance_matrix_row_count": len(performance_rows),
        "integrity_check_count": len(checks),
        "integrity_pass_count": len(checks) - fail_count,
        "integrity_failure_count": fail_count,
        "labeler_validation_passed": validation_passed,
        "transition_diagnostics_passed": validation_passed,
        "next_state_aware_selector_review_allowed": validation_passed,
        "next_strategy_runtime_allowed": False,
        "next_paper_trading_allowed": False,
        "next_heavy_backtest_required_now": False,
        "strategy_runtime_enabled": False,
        "paper_trading_enabled": False,
        "real_order_request_created": False,
        "live_trading_enabled": False,
        "network_used": False,
        "blocker_summary": blockers,
    }

    _write_csv(out / "market_state_distribution_validation.csv", distribution_rows)
    _write_csv(out / "market_state_transition_matrix.csv", transition_rows)
    _write_csv(out / "market_state_run_length_raw.csv", run_rows)
    _write_csv(out / "market_state_run_length_summary.csv", run_summary)
    _write_csv(out / "market_state_allowed_cell_alignment.csv", alignment_rows)
    _write_csv(out / "market_state_transition_diagnostics.csv", checks, ["check_name", "status", "detail"])
    _write_csv(out / "market_state_timeseries_enriched.csv", enriched_rows)
    (out / "market_state_labeler_validation_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    if progress:
        print(
            "[CleanFull 45.4.2] "
            f"states={obs_count} transitions={transition_count} failures={fail_count} "
            f"decision={decision}"
        )
    return report | {
        "report_path": str(out / "market_state_labeler_validation_report.json"),
        "distribution_path": str(out / "market_state_distribution_validation.csv"),
        "transition_matrix_path": str(out / "market_state_transition_matrix.csv"),
        "run_length_summary_path": str(out / "market_state_run_length_summary.csv"),
        "allowed_cell_alignment_path": str(out / "market_state_allowed_cell_alignment.csv"),
        "transition_diagnostics_path": str(out / "market_state_transition_diagnostics.csv"),
        "enriched_timeseries_path": str(out / "market_state_timeseries_enriched.csv"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="CleanFull v0.45.4.2 market-state labeler validation diagnostics")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    result = run_default_market_state_labeler_validation_diagnostics(
        overwrite=args.overwrite,
        progress=args.progress,
        smoke=args.smoke,
    )
    ordered = [
        "market_state_labeler_validation_status",
        "market_state_labeler_validation_decision",
        "smoke_mode",
        "source_adaptive_market_intelligence_status",
        "source_adaptive_market_intelligence_decision",
        "source_canonical_dataset_passed",
        "source_dataset_file_count",
        "source_files_present",
        "market_state_observation_count",
        "market_state_count",
        "market_state_distribution",
        "dominant_market_state",
        "dominant_market_state_share_percent",
        "low_edge_no_trade_share_percent",
        "transition_count",
        "transition_pair_count",
        "transition_flip_rate_percent",
        "run_length_state_count",
        "allowed_cell_count",
        "constructive_allowed_cell_count",
        "allowed_cell_alignment_failure_count",
        "performance_matrix_row_count",
        "integrity_check_count",
        "integrity_pass_count",
        "integrity_failure_count",
        "labeler_validation_passed",
        "transition_diagnostics_passed",
        "next_state_aware_selector_review_allowed",
        "next_strategy_runtime_allowed",
        "next_paper_trading_allowed",
        "next_heavy_backtest_required_now",
        "strategy_runtime_enabled",
        "paper_trading_enabled",
        "real_order_request_created",
        "live_trading_enabled",
        "network_used",
        "blocker_summary",
        "report_path",
        "distribution_path",
        "transition_matrix_path",
        "run_length_summary_path",
        "allowed_cell_alignment_path",
        "transition_diagnostics_path",
        "enriched_timeseries_path",
    ]
    print("CLEANFULL_4542_MARKET_STATE_LABELER_VALIDATION_DIAGNOSTICS")
    for key in ordered:
        print(f"{key}={result.get(key)}")


if __name__ == "__main__":
    main()
