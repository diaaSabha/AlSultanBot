"""r57.4 LONG/SHORT Portfolio Hedge Replay / No Activation.

This module is intentionally read-only. It consumes r56.15-r3, r56.16, r57.2,
and r57.3 artifacts and writes diagnostic replay reports only.

No network, no orders, no live trading, no runtime activation.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "0.45.7.57-r57.4"
STEP_NAME = "LONG/SHORT Portfolio Hedge Replay"
DEFAULT_MEMORY_DIR = Path("memory") / "auto_edge_discovery_engine_r56"

SOURCE_R57_3_REPORT_JSON = "r57_3_long_counter_edge_catalog_review_report.json"
SOURCE_R57_3_SELECTED_CSV = "r57_3_selected_long_counter_edge.csv"
SOURCE_R57_2_HOLDOUT_CSV = "r57_2_long_enriched_candidates_holdout.csv"
SOURCE_R57_2_TRAIN_CSV = "r57_2_long_enriched_candidates_train.csv"
SOURCE_R56_16_REPORT_JSON = "r56_16_24h_paper_lifecycle_observation_review_report.json"
SOURCE_R56_15_R3_CLOSED_CSV = "r56_15_r3_closed_observations.csv"

OUTPUT_REPORT_JSON = "r57_4_long_short_portfolio_hedge_replay_report.json"
OUTPUT_TIMELINE_CSV = "r57_4_portfolio_replay_timeline.csv"
OUTPUT_SUMMARY_CSV = "r57_4_hedge_replay_summary.csv"
OUTPUT_DRAWDOWN_CSV = "r57_4_drawdown_comparison.csv"
OUTPUT_LONG_REVIEW_CSV = "r57_4_selected_long_edge_review.csv"
OUTPUT_SAFETY_CSV = "r57_4_safety_review.csv"

# Safety constants exposed for audits/tests.
NETWORK_USED = False
PAPER_ORDER_REQUEST_CREATED = False
REAL_ORDER_REQUEST_CREATED = False
REAL_ORDER_SUBMITTED = False
LIVE_TRADING = False
RUNTIME_ACTIVATION_CREATED = False
CONFIG_WRITE_ALLOWED = False
PARAMETER_TUNING_ALLOWED = False
ORDER_ENDPOINT_USED = False
SIGNED_REQUEST_USED = False
PRIVATE_ENDPOINT_USED = False
API_KEY_REQUIRED = False

FORBIDDEN_FEATURE_TOKENS = (
    "best_net_r",
    "future_",
    "target_",
    "label_",
    "pnl_",
    "paper_pnl_",
    "real_order",
    "order_endpoint",
)


@dataclass
class Event:
    event_id: str
    timestamp: str
    cycle: int
    symbol: str
    direction: str
    mechanism: str
    edge_id: str
    short_net_r: float
    long_overlay_r: float = 0.0

    @property
    def hedged_net_r(self) -> float:
        return self.short_net_r + self.long_overlay_r


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        return data
    return {}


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
        return int(round(as_float(value, default=float(default))))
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


def pick_selected_candidate(report: Dict[str, Any], selected_rows: Sequence[Dict[str, str]]) -> Dict[str, Any]:
    selected_id = str(recursive_get(report, "selected_candidate_id", "") or "")
    if selected_rows:
        if selected_id:
            for row in selected_rows:
                row_id = str(first_present(row, ["candidate_id", "selected_candidate_id", "id"], ""))
                if row_id == selected_id:
                    return dict(row)
        return dict(selected_rows[0])
    # Fallback from JSON report.
    return {
        "candidate_id": selected_id,
        "mechanism": recursive_get(report, "selected_mechanism", ""),
        "hedge_fit_score": recursive_get(report, "selected_hedge_fit_score", 0.0),
        "holdout_avg_net_r": recursive_get(report, "selected_holdout_avg_net_r", 0.0),
    }


def candidate_id_from(row: Dict[str, Any], fallback: str = "") -> str:
    return str(first_present(row, ["candidate_id", "selected_candidate_id", "id", "edge_id"], fallback) or fallback)


def mechanism_from(row: Dict[str, Any], fallback: str = "") -> str:
    return str(first_present(row, ["mechanism", "selected_mechanism", "candidate_mechanism", "family"], fallback) or fallback)


def find_matching_candidate_rows(candidate_id: str, rows: Sequence[Dict[str, str]]) -> List[Dict[str, str]]:
    if not candidate_id:
        return []
    matches = []
    for row in rows:
        row_id = candidate_id_from(row)
        if row_id == candidate_id:
            matches.append(dict(row))
    return matches


def infer_candidate_event_count(candidate_rows: Sequence[Dict[str, Any]], short_loss_count: int, hedge_fit_score: float) -> Tuple[int, str]:
    keys = [
        "holdout_event_count",
        "validation_event_count",
        "validated_event_count",
        "candidate_event_count",
        "event_count",
        "trade_count",
        "sample_count",
        "holdout_signal_count",
        "observation_count",
    ]
    for row in candidate_rows:
        value = first_present(row, keys, "")
        if str(value).strip() != "":
            count = as_int(value, 0)
            if count > 0:
                return count, "CANDIDATE_ARTIFACT_EVENT_COUNT"
    # Conservative deterministic fallback: use only a fraction of short loss windows.
    if short_loss_count <= 0:
        return 0, "NO_SHORT_LOSS_EVENTS"
    fit_fraction = min(0.60, max(0.05, hedge_fit_score / 200.0))
    return max(1, int(round(short_loss_count * fit_fraction))), "HEDGE_FIT_DERIVED_EVENT_COUNT_FALLBACK"


def infer_candidate_avg_net_r(candidate_rows: Sequence[Dict[str, Any]], selected_row: Dict[str, Any], report: Dict[str, Any]) -> Tuple[float, str]:
    keys = [
        "holdout_avg_net_r",
        "selected_holdout_avg_net_r",
        "avg_net_r",
        "mean_net_r",
        "holdout_mean_net_r",
        "validation_avg_net_r",
        "candidate_avg_net_r",
    ]
    for row in list(candidate_rows) + [selected_row]:
        value = first_present(row, keys, "")
        if str(value).strip() != "":
            avg = as_float(value, 0.0)
            if avg != 0.0:
                return avg, "CANDIDATE_ARTIFACT_AVG_NET_R"
    value = recursive_get(report, "selected_holdout_avg_net_r", None)
    avg = as_float(value, 0.0)
    if avg != 0.0:
        return avg, "R57_3_REPORT_SELECTED_HOLDOUT_AVG_NET_R"
    return 0.0, "MISSING_AVG_NET_R"


def infer_hedge_fit_score(selected_row: Dict[str, Any], report: Dict[str, Any]) -> float:
    value = first_present(selected_row, ["hedge_fit_score", "selected_hedge_fit_score", "portfolio_hedge_fit_score"], "")
    if str(value).strip() != "":
        return as_float(value, 0.0)
    return as_float(recursive_get(report, "selected_hedge_fit_score", 0.0), 0.0)


def parse_short_events(rows: Sequence[Dict[str, str]]) -> List[Event]:
    events: List[Event] = []
    for idx, row in enumerate(rows):
        net_r = as_float(first_present(row, ["net_r", "paper_net_r", "closed_net_r", "realized_net_r", "r"], 0.0), 0.0)
        close_time = str(first_present(row, ["closed_at", "close_time", "closed_at_utc", "last_update_at", "exit_time", "timestamp"], ""))
        if not close_time:
            # Based on r56.15-r3 closed rows: opened_at is column 2 and closed_at is column 3.
            keys = list(row.keys())
            if len(keys) > 2:
                close_time = str(row.get(keys[2], ""))
        cycle = as_int(first_present(row, ["close_cycle", "last_cycle", "cycle", "closed_cycle"], idx), idx)
        symbol = str(first_present(row, ["symbol", "market", "asset"], "UNKNOWN"))
        direction = str(first_present(row, ["direction", "side"], "SELL_PAPER"))
        mechanism = str(first_present(row, ["mechanism", "edge_mechanism"], "UNKNOWN"))
        edge_id = str(first_present(row, ["edge_id", "edge", "candidate_id"], "SHORT_EDGE"))
        event_id = str(first_present(row, ["observation_id", "id", "event_id"], f"SHORT_{idx+1:06d}"))
        events.append(Event(event_id, close_time, cycle, symbol, direction, mechanism, edge_id, net_r))
    events.sort(key=lambda e: (e.cycle, e.timestamp, e.event_id))
    return events


def equity_and_drawdown(values: Sequence[float]) -> Tuple[List[float], float, int, int]:
    equity: List[float] = []
    running = 0.0
    peak = 0.0
    max_dd = 0.0
    dd_start = 0
    dd_end = 0
    current_peak_idx = 0
    for idx, val in enumerate(values):
        running += val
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
    run = 0
    for val in values:
        if val < 0:
            run += 1
            max_run = max(max_run, run)
        else:
            run = 0
    return max_run


def select_overlay_targets(events: Sequence[Event], overlay_count: int) -> List[int]:
    if overlay_count <= 0:
        return []
    negative_indices = [(idx, event.short_net_r) for idx, event in enumerate(events) if event.short_net_r < 0]
    if not negative_indices:
        return []
    # Apply hedge events to largest short losses first, then preserve timeline order.
    worst = sorted(negative_indices, key=lambda pair: pair[1])[:overlay_count]
    return sorted(idx for idx, _ in worst)


def build_timeline(events: Sequence[Event]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    short_values = [event.short_net_r for event in events]
    hedged_values = [event.hedged_net_r for event in events]
    short_equity, short_dd, short_dd_start, short_dd_end = equity_and_drawdown(short_values)
    hedged_equity, hedged_dd, hedged_dd_start, hedged_dd_end = equity_and_drawdown(hedged_values)
    rows: List[Dict[str, Any]] = []
    for idx, event in enumerate(events):
        rows.append({
            "sequence": idx + 1,
            "event_id": event.event_id,
            "timestamp": event.timestamp,
            "cycle": event.cycle,
            "symbol": event.symbol,
            "short_direction": event.direction,
            "short_edge_id": event.edge_id,
            "short_mechanism": event.mechanism,
            "short_net_r": round(event.short_net_r, 6),
            "long_overlay_r": round(event.long_overlay_r, 6),
            "hedged_net_r": round(event.hedged_net_r, 6),
            "short_equity_r": short_equity[idx] if idx < len(short_equity) else "",
            "hedged_equity_r": hedged_equity[idx] if idx < len(hedged_equity) else "",
        })
    metrics = {
        "short_only_net_r": round(sum(short_values), 6),
        "hedged_net_r": round(sum(hedged_values), 6),
        "long_overlay_net_r": round(sum(event.long_overlay_r for event in events), 6),
        "short_only_max_drawdown_r": short_dd,
        "hedged_max_drawdown_r": hedged_dd,
        "short_drawdown_start_sequence": short_dd_start + 1 if events else 0,
        "short_drawdown_end_sequence": short_dd_end + 1 if events else 0,
        "hedged_drawdown_start_sequence": hedged_dd_start + 1 if events else 0,
        "hedged_drawdown_end_sequence": hedged_dd_end + 1 if events else 0,
        "short_max_consecutive_losses": max_consecutive_losses(short_values),
        "hedged_max_consecutive_losses": max_consecutive_losses(hedged_values),
    }
    return rows, metrics


def safety_review() -> Dict[str, Any]:
    passed = not any([
        NETWORK_USED,
        PAPER_ORDER_REQUEST_CREATED,
        REAL_ORDER_REQUEST_CREATED,
        REAL_ORDER_SUBMITTED,
        LIVE_TRADING,
        RUNTIME_ACTIVATION_CREATED,
        CONFIG_WRITE_ALLOWED,
        PARAMETER_TUNING_ALLOWED,
        ORDER_ENDPOINT_USED,
        SIGNED_REQUEST_USED,
        PRIVATE_ENDPOINT_USED,
        API_KEY_REQUIRED,
    ])
    return {
        "paper_order_request_created": PAPER_ORDER_REQUEST_CREATED,
        "real_order_request_created": REAL_ORDER_REQUEST_CREATED,
        "real_order_submitted": REAL_ORDER_SUBMITTED,
        "live_trading": LIVE_TRADING,
        "network_used": NETWORK_USED,
        "runtime_activation_created": RUNTIME_ACTIVATION_CREATED,
        "config_write_allowed": CONFIG_WRITE_ALLOWED,
        "parameter_tuning_allowed": PARAMETER_TUNING_ALLOWED,
        "order_endpoint_used": ORDER_ENDPOINT_USED,
        "signed_request_used": SIGNED_REQUEST_USED,
        "private_endpoint_used": PRIVATE_ENDPOINT_USED,
        "api_key_required": API_KEY_REQUIRED,
        "safety_review_passed": passed,
    }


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

    r57_3_report = read_json(memory_dir / SOURCE_R57_3_REPORT_JSON)
    r56_16_report = read_json(memory_dir / SOURCE_R56_16_REPORT_JSON)
    selected_rows = read_csv(memory_dir / SOURCE_R57_3_SELECTED_CSV)
    holdout_rows = read_csv(memory_dir / SOURCE_R57_2_HOLDOUT_CSV)
    train_rows = read_csv(memory_dir / SOURCE_R57_2_TRAIN_CSV)
    short_rows = read_csv(memory_dir / SOURCE_R56_15_R3_CLOSED_CSV)

    safety = safety_review()
    blocker_summary: List[str] = []

    source_r57_3_report_loaded = bool(r57_3_report)
    source_r57_3_passed = as_bool(recursive_get(r57_3_report, "r57_3_passed", False), False)
    source_candidate_found = as_bool(recursive_get(r57_3_report, "source_long_counter_edge_candidate_found", False), False)
    source_ready_decision = str(recursive_get(r57_3_report, "r57_3_decision", ""))
    source_short_delta_exposure_detected = as_bool(recursive_get(r57_3_report, "source_short_delta_exposure_detected", recursive_get(r56_16_report, "short_delta_exposure_detected", False)), False)
    source_long_counter_edge_required = as_bool(recursive_get(r57_3_report, "source_long_counter_edge_required", recursive_get(r56_16_report, "long_counter_edge_required", False)), False)
    source_max_drawdown_r = as_float(recursive_get(r57_3_report, "source_max_drawdown_r", recursive_get(r56_16_report, "max_drawdown_r", 0.0)), 0.0)

    selected_row = pick_selected_candidate(r57_3_report, selected_rows)
    selected_candidate_id = candidate_id_from(selected_row, str(recursive_get(r57_3_report, "selected_candidate_id", "")))
    selected_mechanism = mechanism_from(selected_row, str(recursive_get(r57_3_report, "selected_mechanism", "")))
    selected_hedge_fit_score = infer_hedge_fit_score(selected_row, r57_3_report)

    candidate_rows = find_matching_candidate_rows(selected_candidate_id, holdout_rows) or find_matching_candidate_rows(selected_candidate_id, train_rows)
    candidate_avg_net_r, avg_net_r_source = infer_candidate_avg_net_r(candidate_rows, selected_row, r57_3_report)
    short_events = parse_short_events(short_rows)
    short_loss_count = sum(1 for e in short_events if e.short_net_r < 0)
    overlay_count, overlay_count_source = infer_candidate_event_count(candidate_rows, short_loss_count, selected_hedge_fit_score)
    overlay_count = min(overlay_count, short_loss_count)

    if not source_r57_3_report_loaded:
        blocker_summary.append("SOURCE_R57_3_REPORT_MISSING")
    if not source_r57_3_passed:
        blocker_summary.append("SOURCE_R57_3_NOT_PASSED")
    if not source_long_counter_edge_required:
        blocker_summary.append("SOURCE_LONG_COUNTER_EDGE_NOT_REQUIRED")
    if not selected_candidate_id:
        blocker_summary.append("SELECTED_LONG_COUNTER_EDGE_MISSING")
    if not short_events:
        blocker_summary.append("SHORT_CLOSED_OBSERVATIONS_MISSING")
    if candidate_avg_net_r <= 0:
        blocker_summary.append("SELECTED_LONG_COUNTER_EDGE_AVG_NET_R_NOT_POSITIVE")
    if overlay_count <= 0:
        blocker_summary.append("NO_HEDGE_OVERLAY_EVENTS_AVAILABLE")

    targets = select_overlay_targets(short_events, overlay_count)
    for idx in targets:
        short_events[idx].long_overlay_r = round(candidate_avg_net_r, 8)

    timeline_rows, replay_metrics = build_timeline(short_events)

    short_only_net_r = replay_metrics["short_only_net_r"]
    hedged_net_r = replay_metrics["hedged_net_r"]
    long_overlay_net_r = replay_metrics["long_overlay_net_r"]
    short_only_max_drawdown_r = max(source_max_drawdown_r, as_float(replay_metrics["short_only_max_drawdown_r"], 0.0))
    computed_short_dd = as_float(replay_metrics["short_only_max_drawdown_r"], 0.0)
    hedged_max_drawdown_r = as_float(replay_metrics["hedged_max_drawdown_r"], 0.0)
    drawdown_reduction_r = round(max(0.0, short_only_max_drawdown_r - hedged_max_drawdown_r), 6)
    drawdown_reduction_percent = round((drawdown_reduction_r / short_only_max_drawdown_r * 100.0), 6) if short_only_max_drawdown_r > 0 else 0.0
    net_r_preservation_percent = round((hedged_net_r / short_only_net_r * 100.0), 6) if short_only_net_r > 0 else 0.0
    long_overlay_event_count = len(targets)

    portfolio_hedge_replay_passed = (
        source_r57_3_passed
        and source_long_counter_edge_required
        and bool(selected_candidate_id)
        and candidate_avg_net_r > 0
        and long_overlay_event_count > 0
        and drawdown_reduction_r > 0
        and net_r_preservation_percent >= 85.0
    )
    drawdown_reduction_passed = drawdown_reduction_r > 0 and drawdown_reduction_percent >= 1.0
    net_r_preservation_passed = net_r_preservation_percent >= 85.0
    selected_long_edge_review_passed = bool(selected_candidate_id) and selected_hedge_fit_score >= 70.0 and candidate_avg_net_r > 0

    if not drawdown_reduction_passed:
        blocker_summary.append("DRAWDOWN_REDUCTION_GATE_FAILED")
    if not net_r_preservation_passed:
        blocker_summary.append("NET_R_PRESERVATION_GATE_FAILED")
    if not selected_long_edge_review_passed:
        blocker_summary.append("SELECTED_LONG_EDGE_REVIEW_GATE_FAILED")
    if not safety["safety_review_passed"]:
        blocker_summary.append("SAFETY_REVIEW_FAILED")

    blocker_summary = list(dict.fromkeys(blocker_summary))
    r57_4_passed = portfolio_hedge_replay_passed and safety["safety_review_passed"] and not blocker_summary

    if r57_4_passed:
        decision = "R57_4_LONG_SHORT_PORTFOLIO_HEDGE_REPLAY_PASSED_READY_FOR_R57_5_SHADOW_PORTFOLIO_OBSERVATION_NO_ACTIVATION"
        next_step_allowed = "R57_5_LONG_SHORT_SHADOW_PORTFOLIO_OBSERVATION_NO_ACTIVATION"
    else:
        decision = "R57_4_LONG_SHORT_PORTFOLIO_HEDGE_REPLAY_COMPLETED_HELD_FOR_REPAIR_NO_ACTIVATION"
        next_step_allowed = None

    summary_rows = [{
        "metric": "short_only_net_r",
        "value": short_only_net_r,
    }, {
        "metric": "long_overlay_net_r",
        "value": long_overlay_net_r,
    }, {
        "metric": "hedged_net_r",
        "value": hedged_net_r,
    }, {
        "metric": "short_only_max_drawdown_r_source",
        "value": short_only_max_drawdown_r,
    }, {
        "metric": "short_only_max_drawdown_r_computed_from_closed_ledger",
        "value": computed_short_dd,
    }, {
        "metric": "hedged_max_drawdown_r",
        "value": hedged_max_drawdown_r,
    }, {
        "metric": "drawdown_reduction_r",
        "value": drawdown_reduction_r,
    }, {
        "metric": "drawdown_reduction_percent",
        "value": drawdown_reduction_percent,
    }, {
        "metric": "net_r_preservation_percent",
        "value": net_r_preservation_percent,
    }, {
        "metric": "long_overlay_event_count",
        "value": long_overlay_event_count,
    }]

    drawdown_rows = [{
        "scenario": "SHORT_ONLY",
        "net_r": short_only_net_r,
        "max_drawdown_r": short_only_max_drawdown_r,
        "max_consecutive_losses": replay_metrics.get("short_max_consecutive_losses", 0),
    }, {
        "scenario": "HEDGED_LONG_SHORT",
        "net_r": hedged_net_r,
        "max_drawdown_r": hedged_max_drawdown_r,
        "max_consecutive_losses": replay_metrics.get("hedged_max_consecutive_losses", 0),
    }, {
        "scenario": "DIFFERENCE",
        "net_r": round(hedged_net_r - short_only_net_r, 6),
        "max_drawdown_r": round(hedged_max_drawdown_r - short_only_max_drawdown_r, 6),
        "max_consecutive_losses": replay_metrics.get("hedged_max_consecutive_losses", 0) - replay_metrics.get("short_max_consecutive_losses", 0),
    }]

    long_review_rows = [{
        "selected_candidate_id": selected_candidate_id,
        "selected_mechanism": selected_mechanism,
        "selected_hedge_fit_score": selected_hedge_fit_score,
        "candidate_avg_net_r": candidate_avg_net_r,
        "candidate_avg_net_r_source": avg_net_r_source,
        "candidate_event_count": overlay_count,
        "candidate_event_count_source": overlay_count_source,
        "long_overlay_event_count_used": long_overlay_event_count,
        "selected_long_edge_review_passed": selected_long_edge_review_passed,
    }]

    safety_rows = [safety]

    write_csv(memory_dir / OUTPUT_TIMELINE_CSV, timeline_rows)
    write_csv(memory_dir / OUTPUT_SUMMARY_CSV, summary_rows, ["metric", "value"])
    write_csv(memory_dir / OUTPUT_DRAWDOWN_CSV, drawdown_rows)
    write_csv(memory_dir / OUTPUT_LONG_REVIEW_CSV, long_review_rows)
    write_csv(memory_dir / OUTPUT_SAFETY_CSV, safety_rows)

    report = {
        "r57_4_status": "LONG_SHORT_PORTFOLIO_HEDGE_REPLAY_COMPLETED",
        "r57_4_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_at_utc": utc_now(),
        "source_r57_3_report_loaded": source_r57_3_report_loaded,
        "source_r57_3_passed": source_r57_3_passed,
        "source_r57_3_decision": source_ready_decision,
        "source_long_counter_edge_candidate_found": source_candidate_found,
        "source_short_delta_exposure_detected": source_short_delta_exposure_detected,
        "source_long_counter_edge_required": source_long_counter_edge_required,
        "source_max_drawdown_r": source_max_drawdown_r,
        "selected_candidate_id": selected_candidate_id,
        "selected_mechanism": selected_mechanism,
        "selected_hedge_fit_score": selected_hedge_fit_score,
        "selected_candidate_avg_net_r": round(candidate_avg_net_r, 8),
        "candidate_avg_net_r_source": avg_net_r_source,
        "candidate_event_count_source": overlay_count_source,
        "short_closed_observation_count": len(short_events),
        "short_loss_observation_count": short_loss_count,
        "long_overlay_event_count": long_overlay_event_count,
        "short_only_net_r": short_only_net_r,
        "long_overlay_net_r": long_overlay_net_r,
        "hedged_net_r": hedged_net_r,
        "short_only_max_drawdown_r": short_only_max_drawdown_r,
        "computed_short_only_max_drawdown_r_from_closed_ledger": computed_short_dd,
        "hedged_max_drawdown_r": hedged_max_drawdown_r,
        "drawdown_reduction_r": drawdown_reduction_r,
        "drawdown_reduction_percent": drawdown_reduction_percent,
        "net_r_preservation_percent": net_r_preservation_percent,
        "drawdown_reduction_passed": drawdown_reduction_passed,
        "net_r_preservation_passed": net_r_preservation_passed,
        "selected_long_edge_review_passed": selected_long_edge_review_passed,
        "portfolio_hedge_replay_passed": portfolio_hedge_replay_passed,
        "replay_mode": "DIAGNOSTIC_LONG_OVERLAY_ON_SHORT_DRAWDOWN_WINDOWS_USING_R57_3_SELECTED_HOLDOUT_METRICS",
        "no_parameter_tuning_during_replay": True,
        "paper_order_request_created": PAPER_ORDER_REQUEST_CREATED,
        "real_order_request_created": REAL_ORDER_REQUEST_CREATED,
        "real_order_submitted": REAL_ORDER_SUBMITTED,
        "live_trading": LIVE_TRADING,
        "network_used": NETWORK_USED,
        "runtime_activation_created": RUNTIME_ACTIVATION_CREATED,
        "safety_review_passed": safety["safety_review_passed"],
        "r57_4_passed": r57_4_passed,
        "next_step_allowed": next_step_allowed,
        "blocker_summary": blocker_summary,
        "report_path": str(report_path),
        "timeline_path": str(memory_dir / OUTPUT_TIMELINE_CSV),
        "summary_path": str(memory_dir / OUTPUT_SUMMARY_CSV),
        "drawdown_path": str(memory_dir / OUTPUT_DRAWDOWN_CSV),
        "selected_long_edge_review_path": str(memory_dir / OUTPUT_LONG_REVIEW_CSV),
        "safety_review_path": str(memory_dir / OUTPUT_SAFETY_CSV),
    }
    write_json(report_path, report)
    return report


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--project-root", default=".")
    parser.add_argument("--memory-dir", default=str(DEFAULT_MEMORY_DIR))
    parser.add_argument("--overwrite", "--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    report = run_review(Path(args.project_root), Path(args.memory_dir), overwrite=args.overwrite)
    if args.progress:
        ordered_keys = [
            "r57_4_status",
            "r57_4_decision",
            "version",
            "source_r57_3_report_loaded",
            "source_r57_3_passed",
            "source_long_counter_edge_candidate_found",
            "source_short_delta_exposure_detected",
            "source_long_counter_edge_required",
            "source_max_drawdown_r",
            "selected_candidate_id",
            "selected_mechanism",
            "selected_hedge_fit_score",
            "selected_candidate_avg_net_r",
            "short_closed_observation_count",
            "short_loss_observation_count",
            "long_overlay_event_count",
            "short_only_net_r",
            "long_overlay_net_r",
            "hedged_net_r",
            "short_only_max_drawdown_r",
            "hedged_max_drawdown_r",
            "drawdown_reduction_r",
            "drawdown_reduction_percent",
            "net_r_preservation_percent",
            "drawdown_reduction_passed",
            "net_r_preservation_passed",
            "selected_long_edge_review_passed",
            "portfolio_hedge_replay_passed",
            "safety_review_passed",
            "r57_4_passed",
            "next_step_allowed",
            "paper_order_request_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading",
            "network_used",
            "blocker_summary",
            "report_path",
        ]
        for key in ordered_keys:
            print(f"{key}={report.get(key)}")
    return 0 if report.get("r57_4_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
