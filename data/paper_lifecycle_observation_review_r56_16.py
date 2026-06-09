"""
r56.16 — 24h Paper Lifecycle Observation Review
+ Realized Ledger Evaluation
+ Drawdown Attribution
+ Short Delta Exposure Review
+ Long Counter-Edge Readiness Decision

Read-only diagnostic module.
No network. No credentials. No private endpoints. No signed requests. No order endpoints.
No paper order creation. No real order creation. No live trading. No runtime publish.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median
from typing import Any, Dict, Iterable, List, Optional, Tuple

VERSION = "0.45.7.56-r56.16"
STEP_NAME = "24h Paper Lifecycle Observation Review + Realized Ledger Evaluation"
DEFAULT_INPUT_DIR = Path("memory") / "auto_edge_discovery_engine_r56"
DEFAULT_OUTPUT_DIR = Path("memory") / "auto_edge_discovery_engine_r56"

STATUS_FILE = "r56_15_r3_dashboard_status.json"
CLOSED_FILE = "r56_15_r3_closed_observations.csv"
OPEN_FILE = "r56_15_r3_open_observations.csv"
REJECTIONS_FILE = "r56_15_r3_price_integrity_rejections.csv"

REPORT_FILE = "r56_16_24h_paper_lifecycle_observation_review_report.json"
EDGE_SUMMARY_FILE = "r56_16_edge_summary.csv"
SYMBOL_SUMMARY_FILE = "r56_16_symbol_summary.csv"
HOURLY_SUMMARY_FILE = "r56_16_hourly_summary.csv"
DRAWDOWN_FILE = "r56_16_drawdown_events.csv"
REJECTION_SUMMARY_FILE = "r56_16_rejection_summary.csv"
LONG_COUNTER_READINESS_FILE = "r56_16_long_counter_edge_readiness.csv"
OPEN_EXPOSURE_FILE = "r56_16_open_exposure_snapshot.csv"

FALSE_FIELDS_REQUIRED = [
    "api_key_required",
    "private_endpoint_used",
    "signed_request_used",
    "order_endpoint_used",
    "paper_order_request_created",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading",
    "runtime_publish_allowed",
    "config_write_allowed",
]

@dataclass(frozen=True)
class Observation:
    observation_id: str
    opened_at: Optional[datetime]
    closed_at: Optional[datetime]
    open_cycle: Optional[int]
    close_cycle: Optional[int]
    edge: str
    edge_id: str
    mechanism: str
    symbol: str
    direction: str
    entry_price: Optional[float]
    exit_price: Optional[float]
    score: Optional[float]
    close_reason: str
    outcome: str
    net_r: float
    pnl_usd: float
    age_cycles: Optional[int]
    entry_source_field: str
    latest_source_field: str
    source_file: str
    market_source: str


def _parse_float(value: Any, default: Optional[float] = None) -> Optional[float]:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _parse_int(value: Any, default: Optional[int] = None) -> Optional[int]:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _parse_dt(value: Any) -> Optional[datetime]:
    if not value:
        return None
    text = str(value).strip()
    try:
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        obj = json.load(f)
    return obj if isinstance(obj, dict) else {}


def _read_csv_dicts(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _obs_from_row(row: Dict[str, str]) -> Observation:
    return Observation(
        observation_id=row.get("observation_id", ""),
        opened_at=_parse_dt(row.get("opened_at")),
        closed_at=_parse_dt(row.get("closed_at")),
        open_cycle=_parse_int(row.get("open_cycle")),
        close_cycle=_parse_int(row.get("close_cycle") or row.get("last_cycle")),
        edge=row.get("edge", ""),
        edge_id=row.get("edge_id", ""),
        mechanism=row.get("mechanism", ""),
        symbol=row.get("symbol", ""),
        direction=row.get("direction", ""),
        entry_price=_parse_float(row.get("entry_price")),
        exit_price=_parse_float(row.get("exit_price") or row.get("latest_price")),
        score=_parse_float(row.get("score")),
        close_reason=row.get("close_reason", ""),
        outcome=row.get("outcome", ""),
        net_r=float(_parse_float(row.get("net_r"), 0.0) or 0.0),
        pnl_usd=float(_parse_float(row.get("pnl_usd"), 0.0) or 0.0),
        age_cycles=_parse_int(row.get("age_cycles")),
        entry_source_field=row.get("entry_source_field", ""),
        latest_source_field=row.get("latest_source_field", ""),
        source_file=row.get("source_file", ""),
        market_source=row.get("market_source", ""),
    )


def _write_csv(path: Path, rows: List[Dict[str, Any]], fieldnames: List[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({name: row.get(name, "") for name in fieldnames})


def _round(value: Optional[float], places: int = 6) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    return round(float(value), places)


def _pct(part: int, whole: int) -> float:
    return 0.0 if whole <= 0 else (part / whole) * 100.0


def _outcome_counts(observations: List[Observation]) -> Counter:
    counts: Counter = Counter()
    for obs in observations:
        if "WIN" in obs.outcome:
            counts["win"] += 1
        elif "LOSS" in obs.outcome:
            counts["loss"] += 1
        elif "FLAT" in obs.outcome:
            counts["flat"] += 1
        else:
            counts["unknown"] += 1
    return counts


def _summary_rows(observations: List[Observation], key: str) -> List[Dict[str, Any]]:
    grouped: Dict[str, List[Observation]] = defaultdict(list)
    for obs in observations:
        grouped[getattr(obs, key)].append(obs)
    rows: List[Dict[str, Any]] = []
    for group_key, items in sorted(grouped.items()):
        counts = _outcome_counts(items)
        net_values = [o.net_r for o in items]
        rows.append({
            key: group_key,
            "observation_count": len(items),
            "win_count": counts["win"],
            "loss_count": counts["loss"],
            "flat_count": counts["flat"],
            "win_rate_percent": _round(_pct(counts["win"], len(items))),
            "net_r_total": _round(sum(net_values)),
            "avg_net_r": _round(mean(net_values) if net_values else 0.0),
            "median_net_r": _round(median(net_values) if net_values else 0.0),
            "pnl_usd_total": _round(sum(o.pnl_usd for o in items), 4),
            "take_profit_count": sum(1 for o in items if "TAKE_PROFIT" in o.close_reason),
            "stop_loss_count": sum(1 for o in items if "STOP_LOSS" in o.close_reason),
            "ttl_expired_count": sum(1 for o in items if "TTL_EXPIRED" in o.close_reason),
            "sell_paper_count": sum(1 for o in items if o.direction == "SELL_PAPER"),
            "long_paper_count": sum(1 for o in items if o.direction == "LONG_PAPER"),
        })
    rows.sort(key=lambda r: float(r.get("net_r_total") or 0.0), reverse=True)
    return rows


def _hourly_summary(observations: List[Observation]) -> List[Dict[str, Any]]:
    grouped: Dict[str, List[Observation]] = defaultdict(list)
    for obs in observations:
        if obs.closed_at:
            hour_key = obs.closed_at.strftime("%Y-%m-%dT%H:00:00+00:00")
        else:
            hour_key = "UNKNOWN"
        grouped[hour_key].append(obs)
    rows: List[Dict[str, Any]] = []
    for hour, items in sorted(grouped.items()):
        counts = _outcome_counts(items)
        rows.append({
            "hour_utc": hour,
            "observation_count": len(items),
            "win_count": counts["win"],
            "loss_count": counts["loss"],
            "flat_count": counts["flat"],
            "win_rate_percent": _round(_pct(counts["win"], len(items))),
            "net_r_total": _round(sum(o.net_r for o in items)),
            "pnl_usd_total": _round(sum(o.pnl_usd for o in items), 4),
            "stop_loss_count": sum(1 for o in items if "STOP_LOSS" in o.close_reason),
            "short_loss_count": sum(1 for o in items if o.direction == "SELL_PAPER" and o.net_r < 0),
            "worst_observation_net_r": _round(min((o.net_r for o in items), default=0.0)),
        })
    return rows


def _drawdown_analysis(observations: List[Observation]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    ordered = sorted(observations, key=lambda o: (o.closed_at or datetime.min.replace(tzinfo=timezone.utc), o.observation_id))
    cumulative = 0.0
    peak = 0.0
    max_dd = 0.0
    max_dd_start_time: Optional[str] = None
    max_dd_trough_time: Optional[str] = None
    current_peak_time: Optional[str] = None
    rows: List[Dict[str, Any]] = []
    consecutive_losses = 0
    max_consecutive_losses = 0
    current_loss_r = 0.0
    worst_loss_streak_r = 0.0
    for index, obs in enumerate(ordered, start=1):
        cumulative += obs.net_r
        if cumulative > peak:
            peak = cumulative
            current_peak_time = obs.closed_at.isoformat() if obs.closed_at else ""
        drawdown = peak - cumulative
        if drawdown > max_dd:
            max_dd = drawdown
            max_dd_start_time = current_peak_time
            max_dd_trough_time = obs.closed_at.isoformat() if obs.closed_at else ""
        if obs.net_r < 0:
            consecutive_losses += 1
            current_loss_r += obs.net_r
            max_consecutive_losses = max(max_consecutive_losses, consecutive_losses)
            worst_loss_streak_r = min(worst_loss_streak_r, current_loss_r)
        else:
            consecutive_losses = 0
            current_loss_r = 0.0
        rows.append({
            "sequence": index,
            "closed_at": obs.closed_at.isoformat() if obs.closed_at else "",
            "observation_id": obs.observation_id,
            "edge": obs.edge,
            "edge_id": obs.edge_id,
            "symbol": obs.symbol,
            "direction": obs.direction,
            "outcome": obs.outcome,
            "close_reason": obs.close_reason,
            "net_r": _round(obs.net_r),
            "cumulative_net_r": _round(cumulative),
            "peak_net_r": _round(peak),
            "drawdown_from_peak_r": _round(drawdown),
        })
    worst_obs = min(ordered, key=lambda o: o.net_r, default=None)
    analysis = {
        "max_drawdown_r": _round(max_dd),
        "max_drawdown_start_utc": max_dd_start_time,
        "max_drawdown_trough_utc": max_dd_trough_time,
        "max_consecutive_loss_count": max_consecutive_losses,
        "worst_loss_streak_r": _round(worst_loss_streak_r),
        "worst_single_observation_id": worst_obs.observation_id if worst_obs else None,
        "worst_single_observation_net_r": _round(worst_obs.net_r) if worst_obs else None,
        "worst_single_symbol": worst_obs.symbol if worst_obs else None,
        "worst_single_edge_id": worst_obs.edge_id if worst_obs else None,
        "final_cumulative_net_r": _round(cumulative),
        "peak_cumulative_net_r": _round(peak),
    }
    return analysis, rows


def _short_delta_review(observations: List[Observation], hourly_rows: List[Dict[str, Any]], drawdown: Dict[str, Any]) -> Dict[str, Any]:
    total = len(observations)
    sell_count = sum(1 for o in observations if o.direction == "SELL_PAPER")
    long_count = sum(1 for o in observations if o.direction == "LONG_PAPER")
    short_loss_count = sum(1 for o in observations if o.direction == "SELL_PAPER" and o.net_r < 0)
    sell_adverse_up_losses = 0
    for obs in observations:
        if obs.direction == "SELL_PAPER" and obs.net_r < 0 and obs.entry_price is not None and obs.exit_price is not None:
            if obs.exit_price > obs.entry_price:
                sell_adverse_up_losses += 1
    losing_hours = [r for r in hourly_rows if float(r.get("net_r_total") or 0.0) < 0]
    worst_hours = sorted(losing_hours, key=lambda r: float(r.get("net_r_total") or 0.0))[:5]
    short_exposure_percent = _pct(sell_count, total)
    short_delta_exposure_detected = short_exposure_percent >= 80.0 and sell_count > long_count
    material_short_drawdown_detected = bool((drawdown.get("max_drawdown_r") or 0.0) >= 5.0 or len(worst_hours) >= 1)
    long_counter_edge_required = short_delta_exposure_detected and material_short_drawdown_detected
    return {
        "sell_paper_count": sell_count,
        "long_paper_count": long_count,
        "short_exposure_percent": _round(short_exposure_percent),
        "short_loss_count": short_loss_count,
        "sell_adverse_up_loss_count": sell_adverse_up_losses,
        "sell_adverse_up_loss_share_of_short_losses_percent": _round(_pct(sell_adverse_up_losses, short_loss_count)),
        "short_delta_exposure_detected": short_delta_exposure_detected,
        "material_short_drawdown_detected": material_short_drawdown_detected,
        "long_counter_edge_required": long_counter_edge_required,
        "worst_losing_hours": worst_hours,
        "recommended_next_research_step": "r57_AUTOEDGE_LONG_COUNTER_EDGE_DISCOVERY_NO_ORDERS" if long_counter_edge_required else "CONTINUE_OBSERVATION_REVIEW_ONLY",
        "allowed_long_search_families": [
            "LONG_FUNDING_EXTREME_SHORT",
            "LONG_OVERSOLD_RSI_REVERSAL",
            "LONG_LIQUIDATION_CASCADE_LONG",
            "LONG_BULL_SPIKE_CONFIRMATION",
        ] if long_counter_edge_required else [],
    }


def _rejection_summary(rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    # File schema is headerless in many runs: timestamp,cycle,reason,observation_id,symbol,edge_id,details.
    # csv.DictReader can misread it if no header, so handle both shapes.
    if not rows:
        return []
    counter: Counter = Counter()
    for row in rows:
        keys = list(row.keys())
        if "reason" in row:
            reason = row.get("reason") or "UNKNOWN"
        elif len(keys) >= 3:
            reason = row.get(keys[2]) or "UNKNOWN"
        else:
            reason = "UNKNOWN"
        counter[reason] += 1
    return [{"reason": reason, "count": count} for reason, count in counter.most_common()]


def _read_rejections_raw(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    rows: List[Dict[str, str]] = []
    with path.open("r", encoding="utf-8", newline="") as f:
        sample = f.read(4096)
        f.seek(0)
        has_header = sample.startswith("rejected_at") or sample.startswith("timestamp") or "reason" in sample.splitlines()[0].lower()
        if has_header:
            rows = list(csv.DictReader(f))
        else:
            reader = csv.reader(f)
            for r in reader:
                if not r:
                    continue
                padded = r + [""] * max(0, 7 - len(r))
                rows.append({
                    "timestamp_utc": padded[0],
                    "cycle": padded[1],
                    "reason": padded[2],
                    "observation_id": padded[3],
                    "symbol": padded[4],
                    "edge_id": padded[5],
                    "details": padded[6],
                })
    return rows


def _safety_review(status: Dict[str, Any]) -> Tuple[bool, List[str], Dict[str, Any]]:
    blockers: List[str] = []
    details: Dict[str, Any] = {}
    for field in FALSE_FIELDS_REQUIRED:
        value = status.get(field)
        details[field] = value
        if value is not False:
            blockers.append(f"SAFETY_FIELD_NOT_FALSE:{field}")
    if status.get("market_source") != "BINANCE_PUBLIC_24HR_TICKER":
        blockers.append("MARKET_SOURCE_NOT_BINANCE_PUBLIC_24HR_TICKER")
    if status.get("normalized_price_source_field") != "lastPrice":
        blockers.append("NORMALIZED_PRICE_SOURCE_FIELD_NOT_LASTPRICE")
    if status.get("entry_exit_same_source_required") is not True:
        blockers.append("ENTRY_EXIT_SAME_SOURCE_NOT_REQUIRED")
    if status.get("price_integrity_passed") is not True:
        blockers.append("PRICE_INTEGRITY_NOT_PASSED")
    if int(status.get("rejected_abnormal_jump_count") or 0) != 0:
        blockers.append("ABNORMAL_JUMP_REJECTION_PRESENT")
    if int(status.get("rejected_price_source_mismatch_count") or 0) != 0:
        blockers.append("PRICE_SOURCE_MISMATCH_REJECTION_PRESENT")
    return len(blockers) == 0, blockers, details


def run_review(
    input_dir: Path = DEFAULT_INPUT_DIR,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    minimum_closed_observations: int = 1000,
    paper_capital_usd: float = 10000.0,
    risk_per_r_usd: float = 200.0,
) -> Dict[str, Any]:
    input_dir = Path(input_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / REPORT_FILE
    if report_path.exists() and not overwrite:
        raise FileExistsError(f"Output already exists: {report_path}. Use --overwrite to replace it.")

    status = _read_json(input_dir / STATUS_FILE)
    closed_rows = _read_csv_dicts(input_dir / CLOSED_FILE)
    open_rows = _read_csv_dicts(input_dir / OPEN_FILE)
    rejection_rows = _read_rejections_raw(input_dir / REJECTIONS_FILE)
    observations = [_obs_from_row(row) for row in closed_rows]

    counts = _outcome_counts(observations)
    closed_count = len(observations)
    net_r_total_from_csv = sum(obs.net_r for obs in observations)
    pnl_usd_total_from_csv = sum(obs.pnl_usd for obs in observations)
    dashboard_net_r = _parse_float(status.get("portfolio_net_r_total"), 0.0) or 0.0
    dashboard_pnl_usd = _parse_float(status.get("portfolio_paper_pnl_usd"), 0.0) or 0.0
    calculated_pnl_usd = net_r_total_from_csv * risk_per_r_usd
    dashboard_calculated_pnl_usd = dashboard_net_r * risk_per_r_usd
    paper_return_percent = (dashboard_pnl_usd / paper_capital_usd) * 100.0 if paper_capital_usd else 0.0

    safety_passed, safety_blockers, safety_details = _safety_review(status)
    count_gate_passed = closed_count >= minimum_closed_observations
    positive_realized_gate_passed = dashboard_net_r > 0
    pnl_consistency_passed = abs(dashboard_pnl_usd - dashboard_calculated_pnl_usd) <= 0.05
    csv_dashboard_net_r_delta = abs(dashboard_net_r - net_r_total_from_csv)
    csv_dashboard_net_r_consistent = csv_dashboard_net_r_delta <= max(0.1, abs(dashboard_net_r) * 0.002)

    edge_rows = _summary_rows(observations, "edge_id")
    symbol_rows = _summary_rows(observations, "symbol")
    hourly_rows = _hourly_summary(observations)
    drawdown, drawdown_rows = _drawdown_analysis(observations)
    short_delta = _short_delta_review(observations, hourly_rows, drawdown)
    rejection_summary = _rejection_summary(rejection_rows)

    open_exposure_rows: List[Dict[str, Any]] = []
    for row in open_rows:
        open_exposure_rows.append({
            "observation_id": row.get("observation_id", ""),
            "opened_at": row.get("opened_at", ""),
            "edge": row.get("edge", ""),
            "edge_id": row.get("edge_id", ""),
            "mechanism": row.get("mechanism", ""),
            "symbol": row.get("symbol", ""),
            "direction": row.get("direction", ""),
            "entry_price": row.get("entry_price", ""),
            "latest_price": row.get("latest_price", ""),
            "score": row.get("score", ""),
            "status": row.get("status", ""),
            "age_cycles": row.get("age_cycles", ""),
            "ttl_cycles_remaining": row.get("ttl_cycles_remaining", ""),
            "entry_source_field": row.get("entry_source_field", ""),
            "latest_source_field": row.get("latest_source_field", ""),
            "market_source": row.get("market_source", ""),
        })

    blockers = []
    blockers.extend(safety_blockers)
    if not count_gate_passed:
        blockers.append("MINIMUM_CLOSED_OBSERVATION_GATE_FAILED")
    if not positive_realized_gate_passed:
        blockers.append("POSITIVE_REALIZED_NET_R_GATE_FAILED")
    if not pnl_consistency_passed:
        blockers.append("DASHBOARD_PNL_R_MULTIPLE_CONSISTENCY_FAILED")
    if not csv_dashboard_net_r_consistent:
        blockers.append("CSV_DASHBOARD_NET_R_CONSISTENCY_WARNING")

    review_passed = len([b for b in blockers if not b.endswith("WARNING")]) == 0
    if review_passed and short_delta.get("long_counter_edge_required"):
        decision = "R56_16_24H_PAPER_LIFECYCLE_REVIEW_PASSED_WITH_SHORT_DELTA_WARNINGS_READY_FOR_R57_LONG_COUNTER_EDGE_RESEARCH_NO_ORDERS"
    elif review_passed:
        decision = "R56_16_24H_PAPER_LIFECYCLE_REVIEW_PASSED_READY_FOR_EXTENDED_OBSERVATION_REVIEW_NO_ORDERS"
    else:
        decision = "R56_16_24H_PAPER_LIFECYCLE_REVIEW_FAILED_REMEDIATION_REQUIRED_NO_ORDERS"

    report: Dict[str, Any] = {
        "r56_16_status": "R56_16_24H_PAPER_LIFECYCLE_OBSERVATION_REVIEW_COMPLETED",
        "r56_16_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "source_status_file": str(input_dir / STATUS_FILE),
        "source_closed_file": str(input_dir / CLOSED_FILE),
        "source_open_file": str(input_dir / OPEN_FILE),
        "source_rejections_file": str(input_dir / REJECTIONS_FILE),
        "source_r56_15_r3_loaded": bool(status),
        "source_r56_15_r3_version": status.get("version"),
        "dashboard_status_created_utc": status.get("dashboard_status_created_utc"),
        "market_source": status.get("market_source"),
        "normalized_price_source_field": status.get("normalized_price_source_field"),
        "entry_exit_same_source_required": status.get("entry_exit_same_source_required"),
        "price_integrity_passed": status.get("price_integrity_passed"),
        "network_used_by_source_pump": status.get("network_used"),
        "public_market_data_read": status.get("public_market_data_read"),
        "closed_observation_count": closed_count,
        "open_observation_count": len(open_rows),
        "realized_win_count": counts["win"],
        "realized_loss_count": counts["loss"],
        "realized_flat_count": counts["flat"],
        "portfolio_win_rate_percent": _round(_pct(counts["win"], closed_count)),
        "portfolio_net_r_total_dashboard": _round(dashboard_net_r),
        "portfolio_net_r_total_from_closed_csv": _round(net_r_total_from_csv),
        "portfolio_net_r_dashboard_csv_delta_abs": _round(csv_dashboard_net_r_delta),
        "portfolio_paper_pnl_usd_dashboard": _round(dashboard_pnl_usd, 4),
        "portfolio_paper_pnl_usd_from_closed_csv": _round(pnl_usd_total_from_csv, 4),
        "portfolio_paper_pnl_usd_calculated_from_dashboard_r": _round(dashboard_calculated_pnl_usd, 4),
        "paper_capital_usd": paper_capital_usd,
        "risk_per_r_usd": risk_per_r_usd,
        "paper_return_percent_dashboard": _round(paper_return_percent),
        "paper_equity_after_realized_pnl_usd": _round(paper_capital_usd + dashboard_pnl_usd, 4),
        "minimum_closed_observations_required": minimum_closed_observations,
        "minimum_closed_observation_gate_passed": count_gate_passed,
        "positive_realized_gate_passed": positive_realized_gate_passed,
        "dashboard_pnl_r_multiple_consistency_passed": pnl_consistency_passed,
        "csv_dashboard_net_r_consistency_passed": csv_dashboard_net_r_consistent,
        "drawdown_review": drawdown,
        "short_delta_exposure_review": short_delta,
        "open_exposure_not_in_realized_pnl": True,
        "open_exposure_snapshot_count": len(open_rows),
        "edge_summary_created": True,
        "symbol_summary_created": True,
        "hourly_summary_created": True,
        "drawdown_events_created": True,
        "rejection_summary_created": True,
        "long_counter_edge_readiness_created": True,
        "safety_review_passed": safety_passed,
        "safety_details": safety_details,
        "api_key_required": status.get("api_key_required"),
        "private_endpoint_used": status.get("private_endpoint_used"),
        "signed_request_used": status.get("signed_request_used"),
        "order_endpoint_used": status.get("order_endpoint_used"),
        "paper_order_request_created": status.get("paper_order_request_created"),
        "real_order_request_created": status.get("real_order_request_created"),
        "real_order_submitted": status.get("real_order_submitted"),
        "live_trading": status.get("live_trading"),
        "runtime_publish_allowed": status.get("runtime_publish_allowed"),
        "config_write_allowed": status.get("config_write_allowed"),
        "r56_16_passed": review_passed,
        "blocker_summary": blockers,
        "next_step_allowed": short_delta.get("recommended_next_research_step") if review_passed else "R56_16_REMEDIATION_REQUIRED_NO_ORDERS",
    }

    with report_path.open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, sort_keys=True)

    _write_csv(output_dir / EDGE_SUMMARY_FILE, edge_rows, [
        "edge_id", "observation_count", "win_count", "loss_count", "flat_count", "win_rate_percent",
        "net_r_total", "avg_net_r", "median_net_r", "pnl_usd_total", "take_profit_count",
        "stop_loss_count", "ttl_expired_count", "sell_paper_count", "long_paper_count",
    ])
    _write_csv(output_dir / SYMBOL_SUMMARY_FILE, symbol_rows, [
        "symbol", "observation_count", "win_count", "loss_count", "flat_count", "win_rate_percent",
        "net_r_total", "avg_net_r", "median_net_r", "pnl_usd_total", "take_profit_count",
        "stop_loss_count", "ttl_expired_count", "sell_paper_count", "long_paper_count",
    ])
    _write_csv(output_dir / HOURLY_SUMMARY_FILE, hourly_rows, [
        "hour_utc", "observation_count", "win_count", "loss_count", "flat_count", "win_rate_percent",
        "net_r_total", "pnl_usd_total", "stop_loss_count", "short_loss_count", "worst_observation_net_r",
    ])
    _write_csv(output_dir / DRAWDOWN_FILE, drawdown_rows, [
        "sequence", "closed_at", "observation_id", "edge", "edge_id", "symbol", "direction", "outcome",
        "close_reason", "net_r", "cumulative_net_r", "peak_net_r", "drawdown_from_peak_r",
    ])
    _write_csv(output_dir / REJECTION_SUMMARY_FILE, rejection_summary, ["reason", "count"])
    readiness_rows = [{
        "short_delta_exposure_detected": short_delta.get("short_delta_exposure_detected"),
        "short_exposure_percent": short_delta.get("short_exposure_percent"),
        "sell_paper_count": short_delta.get("sell_paper_count"),
        "long_paper_count": short_delta.get("long_paper_count"),
        "sell_adverse_up_loss_count": short_delta.get("sell_adverse_up_loss_count"),
        "max_drawdown_r": drawdown.get("max_drawdown_r"),
        "long_counter_edge_required": short_delta.get("long_counter_edge_required"),
        "recommended_next_research_step": short_delta.get("recommended_next_research_step"),
        "allowed_long_search_families": "|".join(short_delta.get("allowed_long_search_families") or []),
    }]
    _write_csv(output_dir / LONG_COUNTER_READINESS_FILE, readiness_rows, [
        "short_delta_exposure_detected", "short_exposure_percent", "sell_paper_count", "long_paper_count",
        "sell_adverse_up_loss_count", "max_drawdown_r", "long_counter_edge_required",
        "recommended_next_research_step", "allowed_long_search_families",
    ])
    _write_csv(output_dir / OPEN_EXPOSURE_FILE, open_exposure_rows, [
        "observation_id", "opened_at", "edge", "edge_id", "mechanism", "symbol", "direction", "entry_price",
        "latest_price", "score", "status", "age_cycles", "ttl_cycles_remaining", "entry_source_field",
        "latest_source_field", "market_source",
    ])

    if progress:
        print(f"r56_16_status={report['r56_16_status']}")
        print(f"r56_16_decision={report['r56_16_decision']}")
        print(f"version={VERSION}")
        print(f"closed_observation_count={closed_count}")
        print(f"open_observation_count={len(open_rows)}")
        print(f"portfolio_win_rate_percent={report['portfolio_win_rate_percent']}")
        print(f"portfolio_net_r_total_dashboard={report['portfolio_net_r_total_dashboard']}")
        print(f"portfolio_paper_pnl_usd_dashboard={report['portfolio_paper_pnl_usd_dashboard']}")
        print(f"paper_return_percent_dashboard={report['paper_return_percent_dashboard']}")
        print(f"max_drawdown_r={drawdown.get('max_drawdown_r')}")
        print(f"short_delta_exposure_detected={short_delta.get('short_delta_exposure_detected')}")
        print(f"long_counter_edge_required={short_delta.get('long_counter_edge_required')}")
        print(f"price_integrity_passed={report['price_integrity_passed']}")
        print(f"safety_review_passed={safety_passed}")
        print(f"r56_16_passed={review_passed}")
        print(f"blocker_summary={blockers}")
        print(f"report_path={report_path}")
    return report


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="r56.16 24h paper lifecycle observation review")
    parser.add_argument("--input-dir", default=str(DEFAULT_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--minimum-closed-observations", type=int, default=1000)
    parser.add_argument("--paper-capital-usd", type=float, default=10000.0)
    parser.add_argument("--risk-per-r-usd", type=float, default=200.0)
    return parser


def main(argv: Optional[List[str]] = None) -> Dict[str, Any]:
    args = build_arg_parser().parse_args(argv)
    return run_review(
        input_dir=Path(args.input_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
        minimum_closed_observations=args.minimum_closed_observations,
        paper_capital_usd=args.paper_capital_usd,
        risk_per_r_usd=args.risk_per_r_usd,
    )


if __name__ == "__main__":
    main()
