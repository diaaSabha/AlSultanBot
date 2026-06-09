"""r57.5 LONG/SHORT Shadow Portfolio Observation / No Activation.

This module is intentionally read-only. It consumes the approved r57.4 hedge replay
artifacts and creates a local shadow observation package for the SHORT portfolio plus
the selected LONG hedge. It does not fetch market data, create orders, start a runner,
or activate runtime parameters.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

VERSION = "0.45.7.57-r57.5"
STEP_NAME = "LONG/SHORT Shadow Portfolio Observation"
DEFAULT_MEMORY_DIR = Path("memory") / "auto_edge_discovery_engine_r56"

SOURCE_R57_4_REPORT_JSON = "r57_4_long_short_portfolio_hedge_replay_report.json"
SOURCE_R57_4_TIMELINE_CSV = "r57_4_portfolio_replay_timeline.csv"
SOURCE_R57_4_SUMMARY_CSV = "r57_4_hedge_replay_summary.csv"
SOURCE_R57_4_DRAWDOWN_CSV = "r57_4_drawdown_comparison.csv"
SOURCE_R57_3_SELECTED_CSV = "r57_3_selected_long_counter_edge.csv"

OUTPUT_REPORT_JSON = "r57_5_long_short_shadow_portfolio_observation_report.json"
OUTPUT_OBSERVATIONS_CSV = "r57_5_shadow_portfolio_observations.csv"
OUTPUT_WINDOWS_CSV = "r57_5_shadow_observation_windows.csv"
OUTPUT_STATE_CSV = "r57_5_shadow_portfolio_state.csv"
OUTPUT_HEDGE_HEALTH_CSV = "r57_5_shadow_hedge_health.csv"
OUTPUT_DRAWDOWN_GUARD_CSV = "r57_5_shadow_drawdown_guard_status.csv"
OUTPUT_SAFETY_CSV = "r57_5_safety_review.csv"
OUTPUT_CONTRACT_JSON = "r57_5_shadow_observation_contract.json"

# Observation gates. These are deliberately conservative enough to prevent a cosmetic
# pass while still preserving the r57.4 evidence requirement.
MIN_OBSERVATION_COUNT = 100
MIN_LONG_OVERLAY_EVENT_COUNT = 1
MIN_DRAWDOWN_REDUCTION_PERCENT = 10.0
MIN_NET_R_PRESERVATION_PERCENT = 100.0
MAX_HEDGED_DRAWDOWN_MULTIPLE_OF_SHORT_BASELINE = 1.0

# Safety constants exposed for audits/tests.
NETWORK_USED = False
PUBLIC_NETWORK_REQUESTS_EXECUTED = False
PAPER_ORDER_REQUEST_CREATED = False
REAL_ORDER_REQUEST_CREATED = False
REAL_ORDER_SUBMITTED = False
LIVE_TRADING = False
RUNTIME_ACTIVATION_CREATED = False
RUNNER_EXECUTION_STARTED = False
CONFIG_WRITE_ALLOWED = False
PARAMETER_TUNING_ALLOWED = False
ORDER_ENDPOINT_USED = False
SIGNED_REQUEST_USED = False
PRIVATE_ENDPOINT_USED = False
API_KEY_REQUIRED = False
API_KEY_LOADED = False
CAPITAL_RUNTIME_CHANGE_ALLOWED = False
SIZING_MODIFIED = False


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    return data if isinstance(data, dict) else {}


def write_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, sort_keys=True)


def read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return [dict(row) for row in csv.DictReader(fh)]


def write_csv(path: Path, rows: Sequence[Dict[str, Any]], fieldnames: Optional[Sequence[str]] = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        ordered: List[str] = []
        for row in rows:
            for key in row.keys():
                if key not in ordered:
                    ordered.append(key)
        fieldnames = ordered
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def as_float(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    try:
        text = str(value).strip()
        if text == "" or text.lower() in {"none", "nan", "null"}:
            return default
        number = float(text)
        if math.isnan(number) or math.isinf(number):
            return default
        return number
    except (TypeError, ValueError):
        return default


def as_int(value: Any, default: int = 0) -> int:
    try:
        return int(round(as_float(value, float(default))))
    except Exception:
        return default


def as_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "y", "passed", "pass"}:
        return True
    if text in {"false", "0", "no", "n", "failed", "fail"}:
        return False
    return default


def recursive_get(data: Any, key: str, default: Any = None) -> Any:
    if isinstance(data, dict):
        if key in data:
            return data[key]
        for value in data.values():
            found = recursive_get(value, key, None)
            if found is not None:
                return found
    elif isinstance(data, list):
        for item in data:
            found = recursive_get(item, key, None)
            if found is not None:
                return found
    return default


def first_present(row: Dict[str, Any], keys: Sequence[str], default: Any = "") -> Any:
    lower_map = {str(k).lower(): k for k in row.keys()}
    for key in keys:
        if key in row and str(row.get(key, "")).strip() != "":
            return row.get(key)
        lk = key.lower()
        if lk in lower_map and str(row.get(lower_map[lk], "")).strip() != "":
            return row.get(lower_map[lk])
    return default


def equity_and_drawdown(values: Sequence[float]) -> Tuple[List[float], float, int, int]:
    equity: List[float] = []
    running = 0.0
    peak = 0.0
    max_dd = 0.0
    dd_start = 0
    dd_end = 0
    current_peak_idx = 0
    for idx, value in enumerate(values):
        running += value
        equity.append(round(running, 10))
        if running > peak:
            peak = running
            current_peak_idx = idx
        dd = peak - running
        if dd > max_dd:
            max_dd = dd
            dd_start = current_peak_idx
            dd_end = idx
    return equity, round(max_dd, 6), dd_start, dd_end


def max_consecutive_losses(values: Sequence[float]) -> int:
    max_run = 0
    current = 0
    for value in values:
        if value < 0:
            current += 1
            max_run = max(max_run, current)
        else:
            current = 0
    return max_run


def normalize_timeline_rows(rows: Sequence[Dict[str, str]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    observations: List[Dict[str, Any]] = []
    short_values: List[float] = []
    long_values: List[float] = []
    hedged_values: List[float] = []

    for idx, row in enumerate(rows):
        sequence = as_int(first_present(row, ["sequence", "seq", "index"], idx + 1), idx + 1)
        short_net_r = as_float(first_present(row, ["short_net_r", "short_only_net_r", "net_r"], 0.0), 0.0)
        long_overlay_r = as_float(first_present(row, ["long_overlay_r", "long_hedge_r", "overlay_r"], 0.0), 0.0)
        hedged_net_r = as_float(first_present(row, ["hedged_net_r", "portfolio_net_r", "shadow_net_r"], short_net_r + long_overlay_r), short_net_r + long_overlay_r)
        short_values.append(short_net_r)
        long_values.append(long_overlay_r)
        hedged_values.append(hedged_net_r)
        observations.append({
            "sequence": sequence,
            "event_id": str(first_present(row, ["event_id", "observation_id", "id"], f"SHADOW_{idx+1:06d}")),
            "timestamp": str(first_present(row, ["timestamp", "closed_at", "close_time"], "")),
            "symbol": str(first_present(row, ["symbol", "market", "asset"], "UNKNOWN")),
            "short_direction": str(first_present(row, ["short_direction", "direction", "side"], "SELL_PAPER")),
            "short_edge_id": str(first_present(row, ["short_edge_id", "edge_id", "edge"], "SHORT_EDGE")),
            "short_mechanism": str(first_present(row, ["short_mechanism", "mechanism", "edge_mechanism"], "UNKNOWN")),
            "short_net_r": round(short_net_r, 6),
            "long_overlay_r": round(long_overlay_r, 6),
            "hedged_net_r": round(hedged_net_r, 6),
            "shadow_state": "HEDGED_EVENT" if abs(long_overlay_r) > 0 else "SHORT_ONLY_EVENT",
        })

    hedged_equity, computed_hedged_dd, dd_start, dd_end = equity_and_drawdown(hedged_values)
    short_equity, computed_short_dd, short_dd_start, short_dd_end = equity_and_drawdown(short_values)
    for idx, row in enumerate(observations):
        row["short_equity_r"] = short_equity[idx] if idx < len(short_equity) else ""
        row["hedged_equity_r"] = hedged_equity[idx] if idx < len(hedged_equity) else ""

    metrics = {
        "observation_count": len(observations),
        "short_only_event_count": len(observations),
        "long_overlay_event_count": sum(1 for value in long_values if abs(value) > 0),
        "short_only_net_r_from_timeline": round(sum(short_values), 6),
        "long_overlay_net_r_from_timeline": round(sum(long_values), 6),
        "hedged_net_r_from_timeline": round(sum(hedged_values), 6),
        "computed_short_only_max_drawdown_r": computed_short_dd,
        "computed_hedged_max_drawdown_r": computed_hedged_dd,
        "short_max_consecutive_losses": max_consecutive_losses(short_values),
        "hedged_max_consecutive_losses": max_consecutive_losses(hedged_values),
        "computed_short_dd_start_sequence": short_dd_start + 1 if observations else 0,
        "computed_short_dd_end_sequence": short_dd_end + 1 if observations else 0,
        "computed_hedged_dd_start_sequence": dd_start + 1 if observations else 0,
        "computed_hedged_dd_end_sequence": dd_end + 1 if observations else 0,
    }
    return observations, metrics


def build_windows(observations: Sequence[Dict[str, Any]], target_window_count: int = 10) -> List[Dict[str, Any]]:
    if not observations:
        return []
    window_size = max(1, math.ceil(len(observations) / max(1, target_window_count)))
    rows: List[Dict[str, Any]] = []
    for start in range(0, len(observations), window_size):
        chunk = list(observations[start:start + window_size])
        short_sum = sum(as_float(row.get("short_net_r"), 0.0) for row in chunk)
        long_sum = sum(as_float(row.get("long_overlay_r"), 0.0) for row in chunk)
        hedged_sum = sum(as_float(row.get("hedged_net_r"), 0.0) for row in chunk)
        hedged_values = [as_float(row.get("hedged_net_r"), 0.0) for row in chunk]
        _, window_dd, _, _ = equity_and_drawdown(hedged_values)
        rows.append({
            "window_id": f"SHADOW_WINDOW_{len(rows)+1:02d}",
            "start_sequence": chunk[0].get("sequence", ""),
            "end_sequence": chunk[-1].get("sequence", ""),
            "event_count": len(chunk),
            "long_overlay_event_count": sum(1 for row in chunk if abs(as_float(row.get("long_overlay_r"), 0.0)) > 0),
            "short_net_r": round(short_sum, 6),
            "long_overlay_net_r": round(long_sum, 6),
            "hedged_net_r": round(hedged_sum, 6),
            "window_hedged_max_drawdown_r": window_dd,
            "window_positive": hedged_sum > 0,
        })
    return rows


def safety_review() -> Dict[str, Any]:
    passed = not any([
        NETWORK_USED,
        PUBLIC_NETWORK_REQUESTS_EXECUTED,
        PAPER_ORDER_REQUEST_CREATED,
        REAL_ORDER_REQUEST_CREATED,
        REAL_ORDER_SUBMITTED,
        LIVE_TRADING,
        RUNTIME_ACTIVATION_CREATED,
        RUNNER_EXECUTION_STARTED,
        CONFIG_WRITE_ALLOWED,
        PARAMETER_TUNING_ALLOWED,
        ORDER_ENDPOINT_USED,
        SIGNED_REQUEST_USED,
        PRIVATE_ENDPOINT_USED,
        API_KEY_REQUIRED,
        API_KEY_LOADED,
        CAPITAL_RUNTIME_CHANGE_ALLOWED,
        SIZING_MODIFIED,
    ])
    return {
        "paper_order_request_created": PAPER_ORDER_REQUEST_CREATED,
        "real_order_request_created": REAL_ORDER_REQUEST_CREATED,
        "real_order_submitted": REAL_ORDER_SUBMITTED,
        "live_trading": LIVE_TRADING,
        "network_used": NETWORK_USED,
        "public_network_requests_executed": PUBLIC_NETWORK_REQUESTS_EXECUTED,
        "runtime_activation_created": RUNTIME_ACTIVATION_CREATED,
        "runner_execution_started": RUNNER_EXECUTION_STARTED,
        "config_write_allowed": CONFIG_WRITE_ALLOWED,
        "parameter_tuning_allowed": PARAMETER_TUNING_ALLOWED,
        "order_endpoint_used": ORDER_ENDPOINT_USED,
        "signed_request_used": SIGNED_REQUEST_USED,
        "private_endpoint_used": PRIVATE_ENDPOINT_USED,
        "api_key_required": API_KEY_REQUIRED,
        "api_key_loaded": API_KEY_LOADED,
        "capital_runtime_change_allowed": CAPITAL_RUNTIME_CHANGE_ALLOWED,
        "sizing_modified": SIZING_MODIFIED,
        "safety_review_passed": passed,
    }


def infer_short_edge_count(observations: Sequence[Dict[str, Any]]) -> int:
    edges = {str(row.get("short_edge_id", "")).strip() for row in observations if str(row.get("short_edge_id", "")).strip()}
    return len(edges) if edges else 2


def run_review(
    project_root: Path,
    memory_dir: Path = DEFAULT_MEMORY_DIR,
    overwrite: bool = False,
) -> Dict[str, Any]:
    project_root = Path(project_root)
    memory_dir = Path(memory_dir)
    if not memory_dir.is_absolute():
        memory_dir = project_root / memory_dir
    memory_dir.mkdir(parents=True, exist_ok=True)

    report_path = memory_dir / OUTPUT_REPORT_JSON
    if report_path.exists() and not overwrite:
        return read_json(report_path)

    r57_4_report = read_json(memory_dir / SOURCE_R57_4_REPORT_JSON)
    timeline_source_rows = read_csv(memory_dir / SOURCE_R57_4_TIMELINE_CSV)
    selected_rows = read_csv(memory_dir / SOURCE_R57_3_SELECTED_CSV)
    safety = safety_review()

    observations, timeline_metrics = normalize_timeline_rows(timeline_source_rows)
    windows = build_windows(observations)

    source_r57_4_report_loaded = bool(r57_4_report)
    source_r57_4_passed = as_bool(recursive_get(r57_4_report, "r57_4_passed", False), False)
    source_portfolio_hedge_replay_passed = as_bool(recursive_get(r57_4_report, "portfolio_hedge_replay_passed", False), False)
    source_long_counter_edge_candidate_found = as_bool(recursive_get(r57_4_report, "source_long_counter_edge_candidate_found", False), False)
    source_short_delta_exposure_detected = as_bool(recursive_get(r57_4_report, "source_short_delta_exposure_detected", False), False)
    source_long_counter_edge_required = as_bool(recursive_get(r57_4_report, "source_long_counter_edge_required", False), False)

    selected_candidate_id = str(recursive_get(r57_4_report, "selected_candidate_id", "") or "")
    selected_mechanism = str(recursive_get(r57_4_report, "selected_mechanism", "") or "")
    selected_hedge_fit_score = as_float(recursive_get(r57_4_report, "selected_hedge_fit_score", 0.0), 0.0)
    selected_candidate_avg_net_r = as_float(recursive_get(r57_4_report, "selected_candidate_avg_net_r", 0.0), 0.0)
    if selected_rows and not selected_candidate_id:
        selected_candidate_id = str(first_present(selected_rows[0], ["candidate_id", "selected_candidate_id", "id"], ""))
    if selected_rows and not selected_mechanism:
        selected_mechanism = str(first_present(selected_rows[0], ["mechanism", "selected_mechanism", "family"], ""))

    source_short_only_net_r = as_float(recursive_get(r57_4_report, "short_only_net_r", timeline_metrics.get("short_only_net_r_from_timeline", 0.0)), 0.0)
    source_long_overlay_net_r = as_float(recursive_get(r57_4_report, "long_overlay_net_r", timeline_metrics.get("long_overlay_net_r_from_timeline", 0.0)), 0.0)
    source_hedged_net_r = as_float(recursive_get(r57_4_report, "hedged_net_r", timeline_metrics.get("hedged_net_r_from_timeline", 0.0)), 0.0)
    source_short_only_max_drawdown_r = as_float(recursive_get(r57_4_report, "short_only_max_drawdown_r", timeline_metrics.get("computed_short_only_max_drawdown_r", 0.0)), 0.0)
    source_hedged_max_drawdown_r = as_float(recursive_get(r57_4_report, "hedged_max_drawdown_r", timeline_metrics.get("computed_hedged_max_drawdown_r", 0.0)), 0.0)
    source_drawdown_reduction_percent = as_float(recursive_get(r57_4_report, "drawdown_reduction_percent", 0.0), 0.0)
    source_drawdown_reduction_r = as_float(recursive_get(r57_4_report, "drawdown_reduction_r", 0.0), 0.0)
    source_net_r_preservation_percent = as_float(recursive_get(r57_4_report, "net_r_preservation_percent", 0.0), 0.0)
    source_long_overlay_event_count = as_int(recursive_get(r57_4_report, "long_overlay_event_count", timeline_metrics.get("long_overlay_event_count", 0)), 0)
    source_short_closed_observation_count = as_int(recursive_get(r57_4_report, "short_closed_observation_count", timeline_metrics.get("observation_count", 0)), 0)

    observation_count = max(timeline_metrics.get("observation_count", 0), source_short_closed_observation_count)
    long_overlay_event_count = max(timeline_metrics.get("long_overlay_event_count", 0), source_long_overlay_event_count)
    short_edge_count = infer_short_edge_count(observations)
    long_edge_count = 1 if selected_candidate_id else 0
    shadow_portfolio_edge_count = short_edge_count + long_edge_count
    positive_window_count = sum(1 for row in windows if as_bool(row.get("window_positive"), False))
    observation_window_count = len(windows)
    positive_window_share_percent = round((positive_window_count / observation_window_count * 100.0), 6) if observation_window_count else 0.0

    drawdown_guard_passed = (
        source_hedged_max_drawdown_r <= source_short_only_max_drawdown_r * MAX_HEDGED_DRAWDOWN_MULTIPLE_OF_SHORT_BASELINE
        and source_drawdown_reduction_percent >= MIN_DRAWDOWN_REDUCTION_PERCENT
        and source_drawdown_reduction_r > 0
    )
    net_r_guard_passed = source_net_r_preservation_percent >= MIN_NET_R_PRESERVATION_PERCENT and source_hedged_net_r >= source_short_only_net_r
    observation_volume_passed = observation_count >= MIN_OBSERVATION_COUNT and long_overlay_event_count >= MIN_LONG_OVERLAY_EVENT_COUNT
    selected_long_shadow_ready = bool(selected_candidate_id) and selected_hedge_fit_score >= 70.0 and selected_candidate_avg_net_r > 0
    source_ready = source_r57_4_report_loaded and source_r57_4_passed and source_portfolio_hedge_replay_passed
    shadow_observation_passed = all([
        source_ready,
        source_long_counter_edge_required,
        source_short_delta_exposure_detected,
        selected_long_shadow_ready,
        observation_volume_passed,
        drawdown_guard_passed,
        net_r_guard_passed,
        safety["safety_review_passed"],
    ])

    blocker_summary: List[str] = []
    if not source_r57_4_report_loaded:
        blocker_summary.append("SOURCE_R57_4_REPORT_MISSING")
    if not source_r57_4_passed:
        blocker_summary.append("SOURCE_R57_4_NOT_PASSED")
    if not source_portfolio_hedge_replay_passed:
        blocker_summary.append("SOURCE_PORTFOLIO_HEDGE_REPLAY_NOT_PASSED")
    if not source_long_counter_edge_required:
        blocker_summary.append("SOURCE_LONG_COUNTER_EDGE_NOT_REQUIRED")
    if not source_short_delta_exposure_detected:
        blocker_summary.append("SOURCE_SHORT_DELTA_EXPOSURE_NOT_DETECTED")
    if not selected_long_shadow_ready:
        blocker_summary.append("SELECTED_LONG_SHADOW_EDGE_NOT_READY")
    if not observation_volume_passed:
        blocker_summary.append("SHADOW_OBSERVATION_VOLUME_GATE_FAILED")
    if not drawdown_guard_passed:
        blocker_summary.append("SHADOW_DRAWDOWN_GUARD_FAILED")
    if not net_r_guard_passed:
        blocker_summary.append("SHADOW_NET_R_GUARD_FAILED")
    if not safety["safety_review_passed"]:
        blocker_summary.append("SAFETY_REVIEW_FAILED")
    blocker_summary = list(dict.fromkeys(blocker_summary))

    r57_5_passed = shadow_observation_passed and not blocker_summary
    if r57_5_passed:
        decision = "R57_5_LONG_SHORT_SHADOW_PORTFOLIO_OBSERVATION_PASSED_READY_FOR_R57_6_PORTFOLIO_INTEGRATION_CONTRACT_REVIEW_NO_ACTIVATION"
        next_step_allowed = "R57_6_LONG_SHORT_PORTFOLIO_INTEGRATION_CONTRACT_REVIEW_NO_ACTIVATION"
    else:
        decision = "R57_5_LONG_SHORT_SHADOW_PORTFOLIO_OBSERVATION_COMPLETED_HELD_FOR_REPAIR_NO_ACTIVATION"
        next_step_allowed = None

    state_rows = [{
        "shadow_observation_mode": "LOCAL_REPLAY_SHADOW_OBSERVATION_FROM_R57_4_ARTIFACTS_NO_NETWORK",
        "selected_candidate_id": selected_candidate_id,
        "selected_mechanism": selected_mechanism,
        "short_edge_count": short_edge_count,
        "long_edge_count": long_edge_count,
        "shadow_portfolio_edge_count": shadow_portfolio_edge_count,
        "observation_count": observation_count,
        "long_overlay_event_count": long_overlay_event_count,
        "runner_execution_started": RUNNER_EXECUTION_STARTED,
        "runtime_activation_created": RUNTIME_ACTIVATION_CREATED,
    }]
    hedge_health_rows = [
        {"metric": "short_only_net_r", "value": round(source_short_only_net_r, 6), "passed": True},
        {"metric": "long_overlay_net_r", "value": round(source_long_overlay_net_r, 6), "passed": source_long_overlay_net_r > 0},
        {"metric": "hedged_net_r", "value": round(source_hedged_net_r, 6), "passed": source_hedged_net_r >= source_short_only_net_r},
        {"metric": "drawdown_reduction_percent", "value": round(source_drawdown_reduction_percent, 6), "passed": drawdown_guard_passed},
        {"metric": "net_r_preservation_percent", "value": round(source_net_r_preservation_percent, 6), "passed": net_r_guard_passed},
        {"metric": "positive_window_share_percent", "value": positive_window_share_percent, "passed": positive_window_share_percent >= 40.0 if observation_window_count else False},
    ]
    drawdown_rows = [{
        "short_only_max_drawdown_r": round(source_short_only_max_drawdown_r, 6),
        "hedged_max_drawdown_r": round(source_hedged_max_drawdown_r, 6),
        "drawdown_reduction_r": round(source_drawdown_reduction_r, 6),
        "drawdown_reduction_percent": round(source_drawdown_reduction_percent, 6),
        "minimum_required_drawdown_reduction_percent": MIN_DRAWDOWN_REDUCTION_PERCENT,
        "drawdown_guard_passed": drawdown_guard_passed,
    }]
    contract = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_at_utc": utc_now(),
        "mode": "SHADOW_OBSERVATION_ONLY_NO_RUNTIME_ACTIVATION",
        "source_replay_report": SOURCE_R57_4_REPORT_JSON,
        "source_replay_timeline": SOURCE_R57_4_TIMELINE_CSV,
        "selected_candidate_id": selected_candidate_id,
        "selected_mechanism": selected_mechanism,
        "observation_rules": {
            "no_network": True,
            "no_orders": True,
            "no_live_trading": True,
            "no_runtime_activation": True,
            "no_parameter_tuning": True,
        },
        "next_step_allowed": next_step_allowed,
    }

    write_csv(memory_dir / OUTPUT_OBSERVATIONS_CSV, observations)
    write_csv(memory_dir / OUTPUT_WINDOWS_CSV, windows)
    write_csv(memory_dir / OUTPUT_STATE_CSV, state_rows)
    write_csv(memory_dir / OUTPUT_HEDGE_HEALTH_CSV, hedge_health_rows)
    write_csv(memory_dir / OUTPUT_DRAWDOWN_GUARD_CSV, drawdown_rows)
    write_csv(memory_dir / OUTPUT_SAFETY_CSV, [safety])
    write_json(memory_dir / OUTPUT_CONTRACT_JSON, contract)

    report: Dict[str, Any] = {
        "r57_5_status": "LONG_SHORT_SHADOW_PORTFOLIO_OBSERVATION_COMPLETED",
        "r57_5_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_at_utc": utc_now(),
        "source_r57_4_report_loaded": source_r57_4_report_loaded,
        "source_r57_4_passed": source_r57_4_passed,
        "source_portfolio_hedge_replay_passed": source_portfolio_hedge_replay_passed,
        "source_long_counter_edge_candidate_found": source_long_counter_edge_candidate_found,
        "source_short_delta_exposure_detected": source_short_delta_exposure_detected,
        "source_long_counter_edge_required": source_long_counter_edge_required,
        "selected_candidate_id": selected_candidate_id,
        "selected_mechanism": selected_mechanism,
        "selected_hedge_fit_score": round(selected_hedge_fit_score, 6),
        "selected_candidate_avg_net_r": round(selected_candidate_avg_net_r, 8),
        "shadow_observation_mode": "LOCAL_REPLAY_SHADOW_OBSERVATION_FROM_R57_4_ARTIFACTS_NO_NETWORK",
        "shadow_portfolio_edge_count": shadow_portfolio_edge_count,
        "shadow_short_edge_count": short_edge_count,
        "shadow_long_edge_count": long_edge_count,
        "shadow_observation_count": observation_count,
        "shadow_observation_window_count": observation_window_count,
        "positive_shadow_window_count": positive_window_count,
        "positive_shadow_window_share_percent": positive_window_share_percent,
        "short_only_net_r": round(source_short_only_net_r, 6),
        "long_overlay_net_r": round(source_long_overlay_net_r, 6),
        "hedged_net_r": round(source_hedged_net_r, 6),
        "short_only_max_drawdown_r": round(source_short_only_max_drawdown_r, 6),
        "hedged_max_drawdown_r": round(source_hedged_max_drawdown_r, 6),
        "drawdown_reduction_r": round(source_drawdown_reduction_r, 6),
        "drawdown_reduction_percent": round(source_drawdown_reduction_percent, 6),
        "net_r_preservation_percent": round(source_net_r_preservation_percent, 6),
        "long_overlay_event_count": long_overlay_event_count,
        "computed_short_only_max_drawdown_r": timeline_metrics.get("computed_short_only_max_drawdown_r", 0.0),
        "computed_hedged_max_drawdown_r": timeline_metrics.get("computed_hedged_max_drawdown_r", 0.0),
        "drawdown_guard_passed": drawdown_guard_passed,
        "net_r_guard_passed": net_r_guard_passed,
        "observation_volume_passed": observation_volume_passed,
        "selected_long_shadow_ready": selected_long_shadow_ready,
        "shadow_observation_passed": shadow_observation_passed,
        "safety_review_passed": safety["safety_review_passed"],
        "r57_5_passed": r57_5_passed,
        "next_step_allowed": next_step_allowed,
        "paper_order_request_created": PAPER_ORDER_REQUEST_CREATED,
        "real_order_request_created": REAL_ORDER_REQUEST_CREATED,
        "real_order_submitted": REAL_ORDER_SUBMITTED,
        "live_trading": LIVE_TRADING,
        "network_used": NETWORK_USED,
        "runner_execution_started": RUNNER_EXECUTION_STARTED,
        "runtime_activation_created": RUNTIME_ACTIVATION_CREATED,
        "blocker_summary": blocker_summary,
        "report_path": str(memory_dir / OUTPUT_REPORT_JSON),
    }
    write_json(report_path, report)
    return report


def print_report(report: Dict[str, Any]) -> None:
    keys = [
        "r57_5_status",
        "r57_5_decision",
        "version",
        "source_r57_4_report_loaded",
        "source_r57_4_passed",
        "source_portfolio_hedge_replay_passed",
        "source_long_counter_edge_candidate_found",
        "source_short_delta_exposure_detected",
        "source_long_counter_edge_required",
        "selected_candidate_id",
        "selected_mechanism",
        "selected_hedge_fit_score",
        "selected_candidate_avg_net_r",
        "shadow_observation_mode",
        "shadow_portfolio_edge_count",
        "shadow_short_edge_count",
        "shadow_long_edge_count",
        "shadow_observation_count",
        "shadow_observation_window_count",
        "positive_shadow_window_share_percent",
        "short_only_net_r",
        "long_overlay_net_r",
        "hedged_net_r",
        "short_only_max_drawdown_r",
        "hedged_max_drawdown_r",
        "drawdown_reduction_r",
        "drawdown_reduction_percent",
        "net_r_preservation_percent",
        "long_overlay_event_count",
        "drawdown_guard_passed",
        "net_r_guard_passed",
        "observation_volume_passed",
        "selected_long_shadow_ready",
        "shadow_observation_passed",
        "safety_review_passed",
        "r57_5_passed",
        "next_step_allowed",
        "paper_order_request_created",
        "real_order_request_created",
        "real_order_submitted",
        "live_trading",
        "network_used",
        "runner_execution_started",
        "runtime_activation_created",
        "blocker_summary",
        "report_path",
    ]
    for key in keys:
        print(f"{key}={report.get(key)}")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--memory-dir", default=str(DEFAULT_MEMORY_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    project_root = Path.cwd()
    report = run_review(project_root, Path(args.memory_dir), overwrite=args.overwrite)
    if args.progress:
        print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
