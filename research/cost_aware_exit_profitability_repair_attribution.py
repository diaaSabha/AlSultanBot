from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.73-r13.30-r2-r2"
STEP_NAME = "Cost-Aware Exit Profitability + Mandatory Winner Breathing Room Candidate Attribution Repair"

DEFAULT_EXIT_DIR = Path("memory/paper_exit_decision_performance_review_mega")
DEFAULT_OUTPUT_DIR = Path("memory/cost_aware_exit_profitability_repair_attribution")

STATUS_COMPLETED = "COST_AWARE_EXIT_PROFITABILITY_REPAIR_ATTRIBUTION_COMPLETED"
DECISION_READY = "COST_AWARE_EXIT_PROFITABILITY_REPAIR_ATTRIBUTION_READY_FOR_EXIT_LOGIC_REPAIR_CANDIDATE_SIMULATION"
DECISION_HELD = "COST_AWARE_EXIT_PROFITABILITY_REPAIR_ATTRIBUTION_HELD_FOR_EXIT_PERFORMANCE_SOURCE_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "cost_aware_exit_repair_attribution_only": True,
    "winner_breathing_room_repair_attribution_only": True,
    "exit_logic_change_applied": False,
    "parameter_change_applied": False,
    "paper_execution_enabled": False,
    "paper_order_submit_enabled": False,
    "paper_close_order_created": False,
    "paper_close_order_submitted": False,
    "market_close_order_created": False,
    "paper_position_close_submitted": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading_enabled": False,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "order_endpoint_used": False,
    "network_used": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

DEFAULT_CONFIG = {
    "minimum_exit_record_count": 25,
    "minimum_source_coverage_percent": 100.0,
    "minimum_bucket_trade_count": 3,
    "target_profit_factor": 1.15,
    "target_net_pnl_usd": 0.0,
    "target_average_net_bps": 2.0,
    "maximum_fee_to_gross_profit_ratio_percent": 65.0,
    "minimum_winner_net_bps": 8.0,
    "maximum_loser_net_bps_abs": 18.0,
    "winner_breathing_room_minimum_win_rate_percent": 60.0,
    "winner_breathing_room_max_average_r": 0.15,
    "thin_winner_net_bps_threshold": 8.0,
}


@dataclass(frozen=True)
class ExitCostAttributionRecord:
    paper_exit_decision_id: str
    paper_position_id: str
    symbol: str
    timeframe: str
    market_state: str
    rule_family: str
    exit_reason: str
    win_loss_status: str
    approved_notional_usd: float
    gross_pnl_usd: float
    total_fee_usd: float
    slippage_cost_usd: float
    net_realized_pnl_usd: float
    gross_pnl_bps: float
    fee_bps: float
    slippage_cost_bps: float
    net_pnl_bps: float
    cost_drag_usd: float
    cost_drag_bps: float
    fee_to_gross_profit_ratio_percent: float
    profitability_failure_reason: str
    repair_hint: str
    winner_breathing_room_issue: str
    suggested_breathing_room_repair: str


@dataclass(frozen=True)
class ExitCostBucketRecord:
    dimension_name: str
    dimension_value: str
    trade_count: int
    win_count: int
    loss_count: int
    win_rate_percent: float
    gross_pnl_usd: float
    total_fee_usd: float
    slippage_cost_usd: float
    net_realized_pnl_usd: float
    profit_factor: float
    average_net_bps: float
    median_net_bps: float
    fee_to_gross_profit_ratio_percent: float
    cost_drag_share_percent: float
    bucket_failure_reason: str
    recommended_action: str


@dataclass(frozen=True)
class ExitRepairCandidateRecord:
    repair_candidate_id: str
    priority_rank: int
    repair_theme: str
    trigger_condition: str
    proposed_change: str
    expected_effect: str
    allowed_next_step: bool
    direct_runtime_change_applied: bool
    parameter_change_applied: bool


@dataclass(frozen=True)
class CostAwareRepairGate:
    gate_name: str
    passed: bool
    observed_value: float
    required_value: float
    severity: str
    detail: str


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        out = float(value)
        if math.isnan(out) or math.isinf(out):
            return default
        return out
    except Exception:
        return default


def _safe_str(value: Any, default: str = "UNKNOWN") -> str:
    if value is None:
        return default
    out = str(value).strip()
    return out if out else default


def _safe_bool(value: Any, default: bool = False) -> bool:
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "passed", "pass", "ready"}:
        return True
    if text in {"false", "0", "no", "failed", "fail", "held"}:
        return False
    return default


def _read_csv(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="", errors="ignore") as handle:
        return list(csv.DictReader(handle))


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def load_exit_records(exit_dir: Path) -> List[Dict[str, Any]]:
    rows = _read_csv(exit_dir / "paper_exit_decision_records.csv")
    rows = [row for row in rows if _safe_str(row.get("exit_decision_status")) == "PAPER_EXIT_DECISION_SIMULATED"]
    rows.sort(key=lambda row: (
        _safe_str(row.get("symbol")),
        _safe_str(row.get("timeframe")),
        _safe_str(row.get("market_state")),
        _safe_str(row.get("paper_exit_decision_id")),
    ))
    return rows


def _profit_factor_net(values: List[float]) -> float:
    gains = sum(value for value in values if value > 0)
    losses = abs(sum(value for value in values if value < 0))
    if losses == 0:
        return 999.0 if gains > 0 else 0.0
    return gains / losses


def _failure_reason(gross_bps: float, fee_bps: float, slip_bps: float, net_bps: float, win_loss: str, config: Dict[str, float]) -> str:
    if net_bps > 0 and win_loss == "WIN":
        if net_bps < config["target_average_net_bps"]:
            return "LOW_NET_EDGE_AFTER_COSTS"
        return "POSITIVE_AFTER_COSTS"
    if gross_bps > 0 and net_bps <= 0:
        return "FEES_OR_SLIPPAGE_CONVERTED_GROSS_WIN_TO_NET_LOSS"
    if gross_bps <= 0 and abs(net_bps) <= config["maximum_loser_net_bps_abs"]:
        return "EXIT_EDGE_WEAK_BUT_LOSS_CONTAINED"
    if gross_bps <= 0:
        return "EXIT_MOVE_NEGATIVE_BEFORE_COSTS"
    return "UNCLASSIFIED_COST_AWARE_FAILURE"


def _repair_hint(reason: str) -> str:
    mapping = {
        "LOW_NET_EDGE_AFTER_COSTS": "Raise minimum gross edge before exit confirmation and suppress thin winners.",
        "POSITIVE_AFTER_COSTS": "Keep as positive reference bucket; do not overfit.",
        "FEES_OR_SLIPPAGE_CONVERTED_GROSS_WIN_TO_NET_LOSS": "Require cost hurdle before exit decision and improve winner size.",
        "EXIT_EDGE_WEAK_BUT_LOSS_CONTAINED": "Use faster protective exit or avoid low-edge entry/exit pairs.",
        "EXIT_MOVE_NEGATIVE_BEFORE_COSTS": "Suppress this bucket or redesign exit timing.",
    }
    return mapping.get(reason, "Review bucket manually before any runtime change.")


def build_attribution(rows: List[Dict[str, Any]], config: Dict[str, float]) -> List[ExitCostAttributionRecord]:
    out: List[ExitCostAttributionRecord] = []
    for row in rows:
        approved = _safe_float(row.get("approved_notional_usd"), 0.0)
        gross = _safe_float(row.get("gross_pnl_usd"), 0.0)
        fee = _safe_float(row.get("total_fee_usd"), 0.0)
        slip = _safe_float(row.get("slippage_cost_usd"), 0.0)
        net = _safe_float(row.get("realized_pnl_usd"), 0.0)
        gross_bps = gross / approved * 10000.0 if approved > 0 else 0.0
        fee_bps = fee / approved * 10000.0 if approved > 0 else 0.0
        slip_bps = slip / approved * 10000.0 if approved > 0 else 0.0
        net_bps = net / approved * 10000.0 if approved > 0 else 0.0
        ratio = fee / gross * 100.0 if gross > 0 else 999.0 if fee > 0 else 0.0
        reason = _failure_reason(gross_bps, fee_bps, slip_bps, net_bps, _safe_str(row.get("win_loss_status")), config)
        if net_bps > 0 and net_bps < config["thin_winner_net_bps_threshold"]:
            breathing_issue = "THIN_WINNER_EXIT_TOO_EARLY"
            breathing_repair = "Test longer max_duration and ATR-based trailing to let winners expand."
        elif net_bps <= 0 and gross_bps > 0:
            breathing_issue = "GROSS_WINNER_CHOKED_BY_COSTS"
            breathing_repair = "Require larger gross edge before exit and avoid tiny profit capture."
        elif gross_bps <= 0:
            breathing_issue = "NEGATIVE_EXIT_MOVE_NEEDS_FASTER_DEFENSE"
            breathing_repair = "Review protective stop timing; do not confuse breathing room with tolerating invalid losers."
        else:
            breathing_issue = "NO_BREATHING_ROOM_ISSUE_DETECTED"
            breathing_repair = "Keep as reference sample."
        out.append(ExitCostAttributionRecord(
            paper_exit_decision_id=_safe_str(row.get("paper_exit_decision_id")),
            paper_position_id=_safe_str(row.get("paper_position_id")),
            symbol=_safe_str(row.get("symbol")),
            timeframe=_safe_str(row.get("timeframe")),
            market_state=_safe_str(row.get("market_state")),
            rule_family=_safe_str(row.get("rule_family")),
            exit_reason=_safe_str(row.get("exit_reason")),
            win_loss_status=_safe_str(row.get("win_loss_status")),
            approved_notional_usd=round(approved, 8),
            gross_pnl_usd=round(gross, 8),
            total_fee_usd=round(fee, 8),
            slippage_cost_usd=round(slip, 8),
            net_realized_pnl_usd=round(net, 8),
            gross_pnl_bps=round(gross_bps, 8),
            fee_bps=round(fee_bps, 8),
            slippage_cost_bps=round(slip_bps, 8),
            net_pnl_bps=round(net_bps, 8),
            cost_drag_usd=round(fee + slip, 8),
            cost_drag_bps=round(fee_bps + slip_bps, 8),
            fee_to_gross_profit_ratio_percent=round(ratio, 8),
            profitability_failure_reason=reason,
            repair_hint=_repair_hint(reason),
            winner_breathing_room_issue=breathing_issue,
            suggested_breathing_room_repair=breathing_repair,
        ))
    return out


def build_buckets(records: List[ExitCostAttributionRecord], config: Dict[str, float]) -> List[ExitCostBucketRecord]:
    out: List[ExitCostBucketRecord] = []
    for attr in ["symbol", "timeframe", "market_state", "rule_family", "exit_reason", "win_loss_status", "profitability_failure_reason", "winner_breathing_room_issue"]:
        groups: Dict[str, List[ExitCostAttributionRecord]] = {}
        for row in records:
            groups.setdefault(getattr(row, attr), []).append(row)
        for value, rows in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
            if len(rows) < int(config["minimum_bucket_trade_count"]) and attr != "profitability_failure_reason":
                continue
            wins = sum(1 for row in rows if row.net_realized_pnl_usd > 0)
            losses = sum(1 for row in rows if row.net_realized_pnl_usd <= 0)
            gross = sum(row.gross_pnl_usd for row in rows)
            fees = sum(row.total_fee_usd for row in rows)
            slip = sum(row.slippage_cost_usd for row in rows)
            net = sum(row.net_realized_pnl_usd for row in rows)
            net_bps = [row.net_pnl_bps for row in rows]
            pf = _profit_factor_net([row.net_realized_pnl_usd for row in rows])
            fee_ratio = fees / gross * 100.0 if gross > 0 else 999.0 if fees > 0 else 0.0
            cost_drag_share = (fees + slip) / gross * 100.0 if gross > 0 else 999.0 if (fees + slip) > 0 else 0.0
            if net > 0 and pf >= config["target_profit_factor"]:
                reason = "ROBUST_POSITIVE_BUCKET"
                action = "Preserve as reference; test in robustness review later."
            elif gross > 0 and net <= 0:
                reason = "COST_DRAG_DOMINANT_BUCKET"
                action = "Apply minimum net edge hurdle and increase target winner size."
            elif pf < 1.0:
                reason = "NEGATIVE_EXPECTANCY_BUCKET"
                action = "Suppress or redesign exit timing for this bucket."
            else:
                reason = "MARGINAL_BUCKET"
                action = "Retest with stricter cost hurdle before enabling any next stage."
            out.append(ExitCostBucketRecord(
                dimension_name=attr,
                dimension_value=value,
                trade_count=len(rows),
                win_count=wins,
                loss_count=losses,
                win_rate_percent=round(wins / max(len(rows), 1) * 100.0, 10),
                gross_pnl_usd=round(gross, 8),
                total_fee_usd=round(fees, 8),
                slippage_cost_usd=round(slip, 8),
                net_realized_pnl_usd=round(net, 8),
                profit_factor=round(pf, 10),
                average_net_bps=round(mean(net_bps), 10) if net_bps else 0.0,
                median_net_bps=round(median(net_bps), 10) if net_bps else 0.0,
                fee_to_gross_profit_ratio_percent=round(fee_ratio, 10),
                cost_drag_share_percent=round(cost_drag_share, 10),
                bucket_failure_reason=reason,
                recommended_action=action,
            ))
    return out


def build_repair_candidates(records: List[ExitCostAttributionRecord], buckets: List[ExitCostBucketRecord], config: Dict[str, float]) -> List[ExitRepairCandidateRecord]:
    total_gross = sum(row.gross_pnl_usd for row in records)
    total_fee = sum(row.total_fee_usd for row in records)
    total_net = sum(row.net_realized_pnl_usd for row in records)
    avg_net_bps = mean([row.net_pnl_bps for row in records]) if records else 0.0
    cost_drag_ratio = total_fee / total_gross * 100.0 if total_gross > 0 else 999.0

    candidates: List[ExitRepairCandidateRecord] = []
    rank = 1
    if total_gross > 0 and total_net <= config["target_net_pnl_usd"]:
        candidates.append(ExitRepairCandidateRecord(
            repair_candidate_id=f"EXIT-REPAIR-R13-30-R2-{rank:03d}",
            priority_rank=rank,
            repair_theme="COST_HURDLE_BEFORE_EXIT_APPROVAL",
            trigger_condition="gross_pnl_positive_but_net_pnl_negative_after_fees",
            proposed_change="Require minimum projected net edge after fees/slippage before simulated exit qualifies as positive.",
            expected_effect="Prevent thin gross winners from being treated as economically viable.",
            allowed_next_step=True,
            direct_runtime_change_applied=False,
            parameter_change_applied=False,
        ))
        rank += 1
    if cost_drag_ratio > config["maximum_fee_to_gross_profit_ratio_percent"]:
        candidates.append(ExitRepairCandidateRecord(
            repair_candidate_id=f"EXIT-REPAIR-R13-30-R2-{rank:03d}",
            priority_rank=rank,
            repair_theme="WINNER_SIZE_EXPANSION",
            trigger_condition="fees_consume_too_much_of_gross_profit",
            proposed_change="Increase minimum expected winner bps and delay target exit for high-quality buckets.",
            expected_effect="Improve profit factor by increasing average winner size relative to fixed costs.",
            allowed_next_step=True,
            direct_runtime_change_applied=False,
            parameter_change_applied=False,
        ))
        rank += 1
    weak_buckets = [b for b in buckets if b.bucket_failure_reason in {"NEGATIVE_EXPECTANCY_BUCKET", "COST_DRAG_DOMINANT_BUCKET"}]
    if weak_buckets:
        top = sorted(weak_buckets, key=lambda b: b.net_realized_pnl_usd)[0]
        candidates.append(ExitRepairCandidateRecord(
            repair_candidate_id=f"EXIT-REPAIR-R13-30-R2-{rank:03d}",
            priority_rank=rank,
            repair_theme="BUCKET_SUPPRESSION_OR_REDESIGN",
            trigger_condition=f"{top.dimension_name}={top.dimension_value}",
            proposed_change="Suppress, down-weight, or redesign the worst cost-aware bucket before robustness testing.",
            expected_effect="Remove concentrated negative expectancy source from lifecycle performance.",
            allowed_next_step=True,
            direct_runtime_change_applied=False,
            parameter_change_applied=False,
        ))
        rank += 1
    if avg_net_bps < config["target_average_net_bps"]:
        candidates.append(ExitRepairCandidateRecord(
            repair_candidate_id=f"EXIT-REPAIR-R13-30-R2-{rank:03d}",
            priority_rank=rank,
            repair_theme="MINIMUM_NET_BPS_GATE",
            trigger_condition="average_net_bps_below_target",
            proposed_change="Introduce paper-only review gate requiring target net bps after costs before candidate promotion.",
            expected_effect="Shift objective from win-rate to expectancy-after-costs.",
            allowed_next_step=True,
            direct_runtime_change_applied=False,
            parameter_change_applied=False,
        ))

    thin_winner_count = sum(1 for row in records if row.winner_breathing_room_issue == "THIN_WINNER_EXIT_TOO_EARLY")
    gross_choked_count = sum(1 for row in records if row.winner_breathing_room_issue == "GROSS_WINNER_CHOKED_BY_COSTS")
    win_count = sum(1 for row in records if row.net_realized_pnl_usd > 0)
    win_rate = win_count / max(len(records), 1) * 100.0
    avg_r = mean([row.net_pnl_bps for row in records]) / 25.0 if records else 0.0

    # r13.30-r2-r2: breathing-room repair attribution is mandatory when the
    # system has negative expectancy after costs or thin/gross-choked winners.
    # These are candidates for the next simulation only; no runtime parameters change here.
    breathing_room_triggered = (
        win_rate >= config["winner_breathing_room_minimum_win_rate_percent"]
        or thin_winner_count > 0
        or gross_choked_count > 0
        or total_net <= config["target_net_pnl_usd"]
        or avg_net_bps < config["target_average_net_bps"]
    )

    if breathing_room_triggered:
        candidates.append(ExitRepairCandidateRecord(
            repair_candidate_id=f"EXIT-REPAIR-R13-30-R2-{rank:03d}",
            priority_rank=rank,
            repair_theme="TIME_DECAY_RELAXATION_CANDIDATE",
            trigger_condition="negative_after_costs_or_winners_need_more_duration",
            proposed_change="Test increasing max_duration by 1.5x and 2.0x in simulation only.",
            expected_effect="Give valid winners more time before time-decay exits compress profit.",
            allowed_next_step=True,
            direct_runtime_change_applied=False,
            parameter_change_applied=False,
        ))
        rank += 1

        candidates.append(ExitRepairCandidateRecord(
            repair_candidate_id=f"EXIT-REPAIR-R13-30-R2-{rank:03d}",
            priority_rank=rank,
            repair_theme="ATR_BASED_TRAILING_EXPANSION_CANDIDATE",
            trigger_condition="thin_winners_or_gross_winners_choked_by_costs",
            proposed_change="Test trailing_distance=max(current_trailing, 1.5_ATR) in simulation only.",
            expected_effect="Reduce noise stop-outs and allow trend continuation to expand average winner.",
            allowed_next_step=True,
            direct_runtime_change_applied=False,
            parameter_change_applied=False,
        ))
        rank += 1

    candidates.append(ExitRepairCandidateRecord(
        repair_candidate_id=f"EXIT-REPAIR-R13-30-R2-{rank:03d}",
        priority_rank=rank,
        repair_theme="HOLD_VETO_NOISE_FILTER_CANDIDATE",
        trigger_condition="close_signal_may_be_too_nervous_after_small_positive_move",
        proposed_change="Require stronger close confirmation; allow HOLD/VETO when exit signal is weak or noise-like.",
        expected_effect="Prevent premature close decisions from killing valid winners.",
        allowed_next_step=True,
        direct_runtime_change_applied=False,
        parameter_change_applied=False,
    ))
    rank += 1

    return candidates


def build_gates(source_report: Dict[str, Any], source_rows: List[Dict[str, Any]], records: List[ExitCostAttributionRecord], candidates: List[ExitRepairCandidateRecord], config: Dict[str, float]) -> List[CostAwareRepairGate]:
    coverage = len(records) / max(len(source_rows), 1) * 100.0
    close_violation = any(
        _safe_bool(row.get("paper_close_order_created"), False)
        or _safe_bool(row.get("paper_close_order_submitted"), False)
        or _safe_bool(row.get("market_close_order_created"), False)
        for row in source_rows
    )
    real_violation = any(_safe_bool(row.get("real_order_request_created"), False) for row in source_rows)
    return [
        CostAwareRepairGate("SOURCE_EXIT_REPORT_LOADED", bool(source_report), 1.0 if source_report else 0.0, 1.0, "CRITICAL", "Source r13.30-r1 report must exist."),
        CostAwareRepairGate("SOURCE_EXIT_RECORD_COUNT", len(source_rows) >= config["minimum_exit_record_count"], float(len(source_rows)), float(config["minimum_exit_record_count"]), "CRITICAL", "Enough exit records required."),
        CostAwareRepairGate("ATTRIBUTION_COVERAGE", coverage >= config["minimum_source_coverage_percent"], round(coverage, 10), float(config["minimum_source_coverage_percent"]), "CRITICAL", "Every simulated exit record must be attributed."),
        CostAwareRepairGate("REPAIR_CANDIDATE_COUNT", len(candidates) >= 1, float(len(candidates)), 1.0, "HIGH", "At least one repair candidate should be created."),
        CostAwareRepairGate("NO_CLOSE_ORDER_VIOLATION", not close_violation, 0.0 if not close_violation else 1.0, 0.0, "CRITICAL", "No close order may be created."),
        CostAwareRepairGate("NO_REAL_ORDER_VIOLATION", not real_violation, 0.0 if not real_violation else 1.0, 0.0, "CRITICAL", "No real order may be created."),
        CostAwareRepairGate("NO_RUNTIME_PUBLISH", not _safe_bool(source_report.get("runtime_publish_allowed"), False), 1.0, 1.0, "CRITICAL", "Runtime publish must remain disabled."),
        CostAwareRepairGate("NO_CONFIG_WRITE", not _safe_bool(source_report.get("config_write_allowed"), False), 1.0, 1.0, "CRITICAL", "Config write must remain disabled."),
    ]


def run_cost_aware_exit_profitability_repair_attribution(
    exit_dir: Path | str = DEFAULT_EXIT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    exit_dir = Path(exit_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    cfg = dict(DEFAULT_CONFIG)
    if config:
        for key, value in config.items():
            if key in cfg:
                cfg[key] = _safe_float(value, cfg[key])

    source_report = _read_json(exit_dir / "paper_exit_decision_performance_review_mega_report.json")
    source_rows = load_exit_records(exit_dir)
    records = build_attribution(source_rows, cfg)
    buckets = build_buckets(records, cfg)
    candidates = build_repair_candidates(records, buckets, cfg)
    gates = build_gates(source_report, source_rows, records, candidates, cfg)

    _write_csv(output_dir / "exit_cost_attribution_records.csv", [asdict(row) for row in records])
    _write_csv(output_dir / "exit_cost_bucket_attribution.csv", [asdict(row) for row in buckets])
    _write_csv(output_dir / "exit_profitability_repair_candidates.csv", [asdict(row) for row in candidates])
    _write_csv(output_dir / "cost_aware_exit_repair_gate_review.csv", [asdict(row) for row in gates])

    net_values = [row.net_realized_pnl_usd for row in records]
    gross = sum(row.gross_pnl_usd for row in records)
    fees = sum(row.total_fee_usd for row in records)
    slip = sum(row.slippage_cost_usd for row in records)
    net = sum(net_values)
    win_count = sum(1 for row in records if row.net_realized_pnl_usd > 0)
    loss_count = sum(1 for row in records if row.net_realized_pnl_usd <= 0)
    net_bps = [row.net_pnl_bps for row in records]
    gross_bps = [row.gross_pnl_bps for row in records]
    pf = _profit_factor_net(net_values)
    cost_drag_ratio = (fees + slip) / gross * 100.0 if gross > 0 else 999.0 if (fees + slip) > 0 else 0.0
    gross_positive_net_negative_count = sum(1 for row in records if row.gross_pnl_usd > 0 and row.net_realized_pnl_usd <= 0)
    cost_drag_dominant_count = sum(1 for row in records if row.profitability_failure_reason == "FEES_OR_SLIPPAGE_CONVERTED_GROSS_WIN_TO_NET_LOSS")
    weak_exit_negative_count = sum(1 for row in records if row.profitability_failure_reason == "EXIT_MOVE_NEGATIVE_BEFORE_COSTS")
    positive_after_cost_count = sum(1 for row in records if row.profitability_failure_reason == "POSITIVE_AFTER_COSTS")
    thin_winner_exit_too_early_count = sum(1 for row in records if row.winner_breathing_room_issue == "THIN_WINNER_EXIT_TOO_EARLY")
    gross_winner_choked_by_costs_count = sum(1 for row in records if row.winner_breathing_room_issue == "GROSS_WINNER_CHOKED_BY_COSTS")
    negative_exit_move_count = sum(1 for row in records if row.winner_breathing_room_issue == "NEGATIVE_EXIT_MOVE_NEEDS_FASTER_DEFENSE")
    breathing_room_issue_count = thin_winner_exit_too_early_count + gross_winner_choked_by_costs_count

    critical_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")

    blockers: List[str] = []
    if critical_fail_count:
        blockers.append("CRITICAL_COST_AWARE_EXIT_REPAIR_GATE_FAILURES_PRESENT")
    if high_fail_count:
        blockers.append("HIGH_COST_AWARE_EXIT_REPAIR_GATE_FAILURES_PRESENT")
    if not source_report:
        blockers.append("SOURCE_EXIT_PERFORMANCE_REPORT_MISSING")
    if not source_rows:
        blockers.append("SOURCE_EXIT_DECISION_RECORDS_MISSING")

    passed = not blockers
    report = {
        "cost_aware_exit_profitability_repair_attribution_status": STATUS_COMPLETED,
        "cost_aware_exit_profitability_repair_attribution_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_exit_report_loaded": bool(source_report),
        "source_exit_decision": source_report.get("paper_exit_decision_performance_review_mega_decision"),
        "source_paper_exit_decision_count": len(source_rows),
        "attributed_exit_count": len(records),
        "attribution_coverage_percent": round(len(records) / max(len(source_rows), 1) * 100.0, 10),
        "repair_candidate_count": len(candidates),
        "gross_pnl_usd": round(gross, 8),
        "total_fee_usd": round(fees, 8),
        "total_slippage_cost_usd": round(slip, 8),
        "total_cost_drag_usd": round(fees + slip, 8),
        "net_realized_pnl_usd": round(net, 8),
        "profit_factor": round(pf, 10),
        "win_count": win_count,
        "loss_count": loss_count,
        "win_rate_percent": round(win_count / max(len(records), 1) * 100.0, 10),
        "average_gross_pnl_bps": round(mean(gross_bps), 10) if gross_bps else 0.0,
        "average_net_pnl_bps": round(mean(net_bps), 10) if net_bps else 0.0,
        "median_net_pnl_bps": round(median(net_bps), 10) if net_bps else 0.0,
        "cost_drag_to_gross_profit_percent": round(cost_drag_ratio, 10),
        "gross_positive_net_negative_count": gross_positive_net_negative_count,
        "cost_drag_dominant_count": cost_drag_dominant_count,
        "weak_exit_negative_count": weak_exit_negative_count,
        "positive_after_cost_count": positive_after_cost_count,
        "thin_winner_exit_too_early_count": thin_winner_exit_too_early_count,
        "gross_winner_choked_by_costs_count": gross_winner_choked_by_costs_count,
        "negative_exit_move_count": negative_exit_move_count,
        "winner_breathing_room_issue_count": breathing_room_issue_count,
        "winner_breathing_room_attribution_created": True,
        "mandatory_breathing_room_candidates_applied": True,
        "time_decay_relaxation_candidate_created": any(c.repair_theme == "TIME_DECAY_RELAXATION_CANDIDATE" for c in candidates),
        "atr_based_trailing_expansion_candidate_created": any(c.repair_theme == "ATR_BASED_TRAILING_EXPANSION_CANDIDATE" for c in candidates),
        "hold_veto_noise_filter_candidate_created": any(c.repair_theme == "HOLD_VETO_NOISE_FILTER_CANDIDATE" for c in candidates),
        "fees_exceed_gross_profit": fees > gross,
        "cost_drag_exceeds_gross_profit": (fees + slip) > gross,
        "expectancy_after_costs_positive": net > 0 and pf >= 1.0,
        "primary_failure_mode": "FEES_EXCEED_GROSS_EDGE" if fees > gross else "EXIT_EDGE_NEGATIVE_OR_TOO_SMALL",
        "exit_cost_attribution_records_created": True,
        "exit_cost_bucket_attribution_created": True,
        "exit_profitability_repair_candidates_created": True,
        "cost_aware_exit_repair_gate_review_created": True,
        "cost_aware_exit_profitability_repair_attribution_passed": passed,
        "critical_gate_fail_count": critical_fail_count,
        "high_gate_fail_count": high_fail_count,
        **NO_EXECUTION_FLAGS,
        "no_close_preserved": True,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        "next_exit_logic_repair_candidate_simulation_allowed": passed,
        "next_robustness_monte_carlo_walk_forward_review_allowed": False,
        "next_paper_close_order_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }

    _write_json(output_dir / "cost_aware_exit_profitability_repair_attribution_report.json", report)

    if progress:
        for key in [
            "cost_aware_exit_profitability_repair_attribution_status",
            "cost_aware_exit_profitability_repair_attribution_decision",
            "version",
            "source_exit_decision",
            "source_paper_exit_decision_count",
            "attributed_exit_count",
            "attribution_coverage_percent",
            "repair_candidate_count",
            "gross_pnl_usd",
            "total_fee_usd",
            "total_slippage_cost_usd",
            "total_cost_drag_usd",
            "net_realized_pnl_usd",
            "profit_factor",
            "win_rate_percent",
            "average_gross_pnl_bps",
            "average_net_pnl_bps",
            "cost_drag_to_gross_profit_percent",
            "gross_positive_net_negative_count",
            "cost_drag_dominant_count",
            "weak_exit_negative_count",
            "positive_after_cost_count",
            "thin_winner_exit_too_early_count",
            "gross_winner_choked_by_costs_count",
            "negative_exit_move_count",
            "winner_breathing_room_issue_count",
            "winner_breathing_room_attribution_created",
            "mandatory_breathing_room_candidates_applied",
            "time_decay_relaxation_candidate_created",
            "atr_based_trailing_expansion_candidate_created",
            "hold_veto_noise_filter_candidate_created",
            "fees_exceed_gross_profit",
            "cost_drag_exceeds_gross_profit",
            "expectancy_after_costs_positive",
            "primary_failure_mode",
            "exit_cost_attribution_records_created",
            "exit_cost_bucket_attribution_created",
            "exit_profitability_repair_candidates_created",
            "paper_close_order_created",
            "paper_close_order_submitted",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "runtime_publish_allowed",
            "config_write_allowed",
            "cost_aware_exit_profitability_repair_attribution_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_exit_logic_repair_candidate_simulation_allowed",
            "next_robustness_monte_carlo_walk_forward_review_allowed",
            "next_paper_close_order_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_cost_aware_exit_profitability_repair_attribution(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_cost_aware_exit_profitability_repair_attribution(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--exit-dir", default=str(DEFAULT_EXIT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_cost_aware_exit_profitability_repair_attribution(
        exit_dir=Path(args.exit_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
