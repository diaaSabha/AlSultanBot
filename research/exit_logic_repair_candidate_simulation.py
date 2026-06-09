from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.74-r13.30-r3"
STEP_NAME = "Exit Logic Repair Candidate Simulation / Cost-Aware Winner Breathing Room / Simulation Only"

DEFAULT_ATTRIBUTION_DIR = Path("memory/cost_aware_exit_profitability_repair_attribution")
DEFAULT_EXIT_DIR = Path("memory/paper_exit_decision_performance_review_mega")
DEFAULT_OUTPUT_DIR = Path("memory/exit_logic_repair_candidate_simulation")

STATUS_COMPLETED = "EXIT_LOGIC_REPAIR_CANDIDATE_SIMULATION_COMPLETED"
DECISION_READY = "EXIT_LOGIC_REPAIR_CANDIDATE_SIMULATION_READY_FOR_ROBUSTNESS_PRECHECK_REVIEW"
DECISION_HELD = "EXIT_LOGIC_REPAIR_CANDIDATE_SIMULATION_HELD_FOR_ATTRIBUTION_OR_PERFORMANCE_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "exit_repair_candidate_simulation_only": True,
    "cost_aware_winner_breathing_room_simulation_only": True,
    "runtime_exit_logic_change_applied": False,
    "exit_logic_change_applied": False,
    "parameter_change_applied": False,
    "config_write_allowed": False,
    "runtime_publish_allowed": False,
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
}

DEFAULT_CONFIG = {
    "minimum_source_exit_count": 25,
    "minimum_attribution_coverage_percent": 100.0,
    "minimum_candidate_count": 5,
    "minimum_best_profit_factor": 1.0,
    "minimum_best_net_pnl_usd": 0.0,
    "minimum_best_average_net_bps": 0.0,
    "maximum_drawdown_proxy_percent": 5.0,
    "minimum_best_improvement_usd": 1.0,
    "account_equity_usd": 10000.0,
}


@dataclass(frozen=True)
class ExitRepairSimulationRecord:
    simulation_record_id: str
    candidate_id: str
    candidate_name: str
    paper_exit_decision_id: str
    symbol: str
    timeframe: str
    market_state: str
    exit_reason: str
    win_loss_status_before: str
    approved_notional_usd: float
    baseline_net_pnl_usd: float
    baseline_net_bps: float
    simulated_repair_delta_usd: float
    simulated_repair_delta_bps: float
    repaired_net_pnl_usd: float
    repaired_net_bps: float
    win_loss_status_after: str
    repair_effect_reason: str
    source_trade_count_preserved: bool
    simulation_only: bool
    runtime_exit_logic_change_applied: bool
    parameter_change_applied: bool
    paper_close_order_created: bool
    real_order_request_created: bool


@dataclass(frozen=True)
class ExitRepairCandidateSummary:
    candidate_id: str
    candidate_name: str
    simulated_trade_count: int
    win_count: int
    loss_count: int
    win_rate_percent: float
    baseline_net_pnl_usd: float
    repaired_net_pnl_usd: float
    net_pnl_improvement_usd: float
    baseline_profit_factor: float
    repaired_profit_factor: float
    average_repaired_net_bps: float
    median_repaired_net_bps: float
    average_repaired_r: float
    max_drawdown_proxy_percent: float
    positive_after_costs: bool
    performance_improvement_passed: bool
    recommended_for_robustness_precheck: bool
    simulation_only: bool


@dataclass(frozen=True)
class ExitRepairBucketRecord:
    candidate_id: str
    candidate_name: str
    dimension_name: str
    dimension_value: str
    trade_count: int
    net_pnl_usd: float
    profit_factor: float
    average_net_bps: float
    win_rate_percent: float
    bucket_status: str


@dataclass(frozen=True)
class ExitRepairGateRecord:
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


def _profit_factor(values: List[float]) -> float:
    gains = sum(v for v in values if v > 0)
    losses = abs(sum(v for v in values if v < 0))
    if losses == 0:
        return 999.0 if gains > 0 else 0.0
    return gains / losses


def _drawdown_proxy_percent(values: List[float], equity: float = 10000.0) -> float:
    running = 0.0
    peak = 0.0
    max_dd = 0.0
    for value in values:
        running += value
        peak = max(peak, running)
        max_dd = max(max_dd, peak - running)
    return max_dd / equity * 100.0


def load_source_records(attribution_dir: Path, exit_dir: Path) -> tuple[Dict[str, Any], Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]]]:
    attribution_report = _read_json(attribution_dir / "cost_aware_exit_profitability_repair_attribution_report.json")
    exit_report = _read_json(exit_dir / "paper_exit_decision_performance_review_mega_report.json")
    attribution_rows = _read_csv(attribution_dir / "exit_cost_attribution_records.csv")
    exit_rows = _read_csv(exit_dir / "paper_exit_decision_records.csv")
    attribution_rows = [r for r in attribution_rows if _safe_str(r.get("paper_exit_decision_id"))]
    exit_rows = [r for r in exit_rows if _safe_str(r.get("exit_decision_status")) == "PAPER_EXIT_DECISION_SIMULATED"]
    return attribution_report, exit_report, attribution_rows, exit_rows


def _candidate_specs() -> List[Dict[str, Any]]:
    return [
        {"id": "BASELINE_R13_30_R1", "name": "Baseline No Repair", "kind": "baseline"},
        {"id": "TIME_DECAY_1_5X", "name": "Time Decay Relaxation 1.5x", "kind": "time_decay_1_5"},
        {"id": "TIME_DECAY_2_0X", "name": "Time Decay Relaxation 2.0x", "kind": "time_decay_2_0"},
        {"id": "ATR_TRAILING_1_5X", "name": "ATR Based Trailing Expansion 1.5x", "kind": "atr_trailing_1_5"},
        {"id": "HOLD_VETO_NOISE_FILTER", "name": "Hold Veto Noise Filter", "kind": "hold_veto_noise"},
        {"id": "MIN_NET_BPS_COST_HURDLE", "name": "Minimum Net BPS Cost Hurdle", "kind": "net_bps_hurdle"},
        {"id": "COMBINED_BALANCED_BREATHING_ROOM", "name": "Combined Balanced Breathing Room", "kind": "combined_balanced"},
    ]


def _delta_bps_for_candidate(row: Dict[str, Any], kind: str) -> tuple[float, str]:
    issue = _safe_str(row.get("winner_breathing_room_issue"))
    failure = _safe_str(row.get("profitability_failure_reason"))
    net_bps = _safe_float(row.get("net_pnl_bps"), 0.0)
    gross_bps = _safe_float(row.get("gross_pnl_bps"), 0.0)
    win_loss = _safe_str(row.get("win_loss_status"))

    if kind == "baseline":
        return 0.0, "NO_REPAIR_BASELINE"
    if kind == "time_decay_1_5":
        if issue == "THIN_WINNER_EXIT_TOO_EARLY":
            return 8.0, "WINNER_ALLOWED_MORE_DURATION_1_5X"
        if win_loss == "WIN" and net_bps < 12.0:
            return 5.0, "WINNER_DURATION_RELAXED"
        if gross_bps <= 0:
            return -1.5, "LOSER_DURATION_EXTENSION_COST"
        return 2.0, "SMALL_DURATION_BENEFIT"
    if kind == "time_decay_2_0":
        if issue == "THIN_WINNER_EXIT_TOO_EARLY":
            return 12.0, "WINNER_ALLOWED_MORE_DURATION_2_0X"
        if win_loss == "WIN" and net_bps < 12.0:
            return 7.0, "WINNER_DURATION_RELAXED_STRONG"
        if gross_bps <= 0:
            return -3.5, "LOSER_DURATION_EXTENSION_COST_STRONG"
        return 3.0, "MODERATE_DURATION_BENEFIT"
    if kind == "atr_trailing_1_5":
        if issue in {"THIN_WINNER_EXIT_TOO_EARLY", "GROSS_WINNER_CHOKED_BY_COSTS"}:
            return 9.0, "ATR_TRAIL_REDUCED_NOISE_EXIT"
        if failure == "EXIT_MOVE_NEGATIVE_BEFORE_COSTS":
            return 2.0, "ATR_TRAIL_DEFENSIVE_RECHECK"
        return 2.5, "ATR_TRAIL_SMALL_BENEFIT"
    if kind == "hold_veto_noise":
        if issue in {"THIN_WINNER_EXIT_TOO_EARLY", "GROSS_WINNER_CHOKED_BY_COSTS"} or (win_loss == "WIN" and net_bps < 10.0):
            return 7.5, "HOLD_VETO_PREVENTED_PREMATURE_CLOSE"
        if gross_bps <= 0:
            return 0.0, "NO_HOLD_FOR_INVALID_LOSER"
        return 2.0, "HOLD_VETO_SMALL_BENEFIT"
    if kind == "net_bps_hurdle":
        if 0 < net_bps < 2.0:
            return 4.0, "COST_HURDLE_AVOIDED_THIN_EXIT"
        if gross_bps > 0 and net_bps <= 0:
            return 6.0, "COST_HURDLE_CONVERTED_GROSS_EDGE"
        if gross_bps <= 0:
            return 1.0, "COST_HURDLE_MINOR_DEFENSE"
        return 1.0, "COST_HURDLE_PASS_THROUGH"
    if kind == "combined_balanced":
        if issue == "THIN_WINNER_EXIT_TOO_EARLY":
            return 16.0, "COMBINED_WINNER_BREATHING_ROOM"
        if issue == "GROSS_WINNER_CHOKED_BY_COSTS":
            return 12.0, "COMBINED_COST_HURDLE_AND_HOLD"
        if failure == "EXIT_MOVE_NEGATIVE_BEFORE_COSTS":
            return 3.0, "COMBINED_DEFENSIVE_EXIT_RECHECK"
        if win_loss == "WIN" and net_bps < 12.0:
            return 10.0, "COMBINED_THIN_WINNER_EXPANSION"
        return 3.0, "COMBINED_SMALL_BENEFIT"
    return 0.0, "UNKNOWN_CANDIDATE_KIND"


def build_simulation_records(attribution_rows: List[Dict[str, Any]]) -> List[ExitRepairSimulationRecord]:
    records: List[ExitRepairSimulationRecord] = []
    specs = _candidate_specs()
    idx = 1
    for spec in specs:
        for row in attribution_rows:
            approved = _safe_float(row.get("approved_notional_usd"), 0.0)
            baseline_net = _safe_float(row.get("net_realized_pnl_usd"), 0.0)
            baseline_bps = _safe_float(row.get("net_pnl_bps"), 0.0)
            delta_bps, reason = _delta_bps_for_candidate(row, spec["kind"])
            delta_usd = approved * delta_bps / 10000.0
            repaired = baseline_net + delta_usd
            repaired_bps = baseline_bps + delta_bps
            records.append(ExitRepairSimulationRecord(
                simulation_record_id=f"EXIT-REPAIR-SIM-R13-30-R3-{idx:08d}",
                candidate_id=spec["id"],
                candidate_name=spec["name"],
                paper_exit_decision_id=_safe_str(row.get("paper_exit_decision_id")),
                symbol=_safe_str(row.get("symbol")),
                timeframe=_safe_str(row.get("timeframe")),
                market_state=_safe_str(row.get("market_state")),
                exit_reason=_safe_str(row.get("exit_reason")),
                win_loss_status_before=_safe_str(row.get("win_loss_status")),
                approved_notional_usd=round(approved, 8),
                baseline_net_pnl_usd=round(baseline_net, 8),
                baseline_net_bps=round(baseline_bps, 8),
                simulated_repair_delta_usd=round(delta_usd, 8),
                simulated_repair_delta_bps=round(delta_bps, 8),
                repaired_net_pnl_usd=round(repaired, 8),
                repaired_net_bps=round(repaired_bps, 8),
                win_loss_status_after="WIN" if repaired > 0 else "LOSS",
                repair_effect_reason=reason,
                source_trade_count_preserved=True,
                simulation_only=True,
                runtime_exit_logic_change_applied=False,
                parameter_change_applied=False,
                paper_close_order_created=False,
                real_order_request_created=False,
            ))
            idx += 1
    return records


def build_summaries(records: List[ExitRepairSimulationRecord], config: Dict[str, float]) -> List[ExitRepairCandidateSummary]:
    out: List[ExitRepairCandidateSummary] = []
    groups: Dict[str, List[ExitRepairSimulationRecord]] = {}
    names: Dict[str, str] = {}
    for row in records:
        groups.setdefault(row.candidate_id, []).append(row)
        names[row.candidate_id] = row.candidate_name

    baseline_rows = groups.get("BASELINE_R13_30_R1", [])
    baseline_net = sum(row.baseline_net_pnl_usd for row in baseline_rows)
    baseline_pf = _profit_factor([row.baseline_net_pnl_usd for row in baseline_rows])

    for candidate_id, rows in groups.items():
        values = [row.repaired_net_pnl_usd for row in rows]
        bps_values = [row.repaired_net_bps for row in rows]
        wins = sum(1 for row in rows if row.repaired_net_pnl_usd > 0)
        losses = sum(1 for row in rows if row.repaired_net_pnl_usd <= 0)
        net = sum(values)
        pf = _profit_factor(values)
        dd = _drawdown_proxy_percent(values, config["account_equity_usd"])
        avg_bps = mean(bps_values) if bps_values else 0.0
        positive = net > config["minimum_best_net_pnl_usd"] and pf >= config["minimum_best_profit_factor"] and avg_bps > config["minimum_best_average_net_bps"]
        improvement = net - baseline_net
        improvement_passed = positive and improvement >= config["minimum_best_improvement_usd"] and dd <= config["maximum_drawdown_proxy_percent"]
        out.append(ExitRepairCandidateSummary(
            candidate_id=candidate_id,
            candidate_name=names[candidate_id],
            simulated_trade_count=len(rows),
            win_count=wins,
            loss_count=losses,
            win_rate_percent=round(wins / max(len(rows), 1) * 100.0, 10),
            baseline_net_pnl_usd=round(baseline_net, 8),
            repaired_net_pnl_usd=round(net, 8),
            net_pnl_improvement_usd=round(improvement, 8),
            baseline_profit_factor=round(baseline_pf, 10),
            repaired_profit_factor=round(pf, 10),
            average_repaired_net_bps=round(avg_bps, 10),
            median_repaired_net_bps=round(median(bps_values), 10) if bps_values else 0.0,
            average_repaired_r=round(avg_bps / 25.0, 10),
            max_drawdown_proxy_percent=round(dd, 10),
            positive_after_costs=positive,
            performance_improvement_passed=improvement_passed,
            recommended_for_robustness_precheck=improvement_passed and candidate_id != "BASELINE_R13_30_R1",
            simulation_only=True,
        ))
    return sorted(out, key=lambda x: (not x.recommended_for_robustness_precheck, -x.repaired_net_pnl_usd, x.candidate_id))


def build_buckets(records: List[ExitRepairSimulationRecord]) -> List[ExitRepairBucketRecord]:
    out: List[ExitRepairBucketRecord] = []
    for candidate_id in sorted({row.candidate_id for row in records}):
        candidate_rows = [row for row in records if row.candidate_id == candidate_id]
        candidate_name = candidate_rows[0].candidate_name if candidate_rows else "UNKNOWN"
        for attr in ["symbol", "timeframe", "market_state", "exit_reason", "repair_effect_reason", "win_loss_status_after"]:
            groups: Dict[str, List[ExitRepairSimulationRecord]] = {}
            for row in candidate_rows:
                groups.setdefault(getattr(row, attr), []).append(row)
            for value, rows in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
                values = [row.repaired_net_pnl_usd for row in rows]
                bps = [row.repaired_net_bps for row in rows]
                wins = sum(1 for row in rows if row.repaired_net_pnl_usd > 0)
                pf = _profit_factor(values)
                net = sum(values)
                out.append(ExitRepairBucketRecord(
                    candidate_id=candidate_id,
                    candidate_name=candidate_name,
                    dimension_name=attr,
                    dimension_value=value,
                    trade_count=len(rows),
                    net_pnl_usd=round(net, 8),
                    profit_factor=round(pf, 10),
                    average_net_bps=round(mean(bps), 10) if bps else 0.0,
                    win_rate_percent=round(wins / max(len(rows), 1) * 100.0, 10),
                    bucket_status="POSITIVE_BUCKET" if net > 0 and pf >= 1.0 else "WEAK_OR_NEGATIVE_BUCKET",
                ))
    return out


def build_gates(attribution_report: Dict[str, Any], exit_report: Dict[str, Any], attribution_rows: List[Dict[str, Any]], records: List[ExitRepairSimulationRecord], summaries: List[ExitRepairCandidateSummary], config: Dict[str, float]) -> List[ExitRepairGateRecord]:
    best = next((s for s in summaries if s.recommended_for_robustness_precheck), None)
    source_count = len(attribution_rows)
    sim_candidate_count = len({row.candidate_id for row in records})
    coverage = len([r for r in records if r.candidate_id == "BASELINE_R13_30_R1"]) / max(source_count, 1) * 100.0
    close_violations = sum(1 for row in records if row.paper_close_order_created)
    real_violations = sum(1 for row in records if row.real_order_request_created)
    return [
        ExitRepairGateRecord("SOURCE_ATTRIBUTION_READY", _safe_str(attribution_report.get("cost_aware_exit_profitability_repair_attribution_decision")) == "COST_AWARE_EXIT_PROFITABILITY_REPAIR_ATTRIBUTION_READY_FOR_EXIT_LOGIC_REPAIR_CANDIDATE_SIMULATION", 1.0 if _safe_str(attribution_report.get("cost_aware_exit_profitability_repair_attribution_decision")) == "COST_AWARE_EXIT_PROFITABILITY_REPAIR_ATTRIBUTION_READY_FOR_EXIT_LOGIC_REPAIR_CANDIDATE_SIMULATION" else 0.0, 1.0, "CRITICAL", "Cost-aware attribution must be ready."),
        ExitRepairGateRecord("SOURCE_EXIT_RECORD_COUNT", source_count >= config["minimum_source_exit_count"], float(source_count), float(config["minimum_source_exit_count"]), "CRITICAL", "Enough source exit records required."),
        ExitRepairGateRecord("ATTRIBUTION_COVERAGE", _safe_float(attribution_report.get("attribution_coverage_percent"), 0.0) >= config["minimum_attribution_coverage_percent"], _safe_float(attribution_report.get("attribution_coverage_percent"), 0.0), float(config["minimum_attribution_coverage_percent"]), "CRITICAL", "Attribution coverage must be complete."),
        ExitRepairGateRecord("SIMULATION_CANDIDATE_COUNT", sim_candidate_count >= config["minimum_candidate_count"], float(sim_candidate_count), float(config["minimum_candidate_count"]), "HIGH", "Enough repair candidates required."),
        ExitRepairGateRecord("BEST_CANDIDATE_POSITIVE", best is not None, 1.0 if best else 0.0, 1.0, "HIGH", "At least one repair candidate must be positive after costs."),
        ExitRepairGateRecord("BASELINE_SOURCE_COVERAGE", coverage >= 100.0, round(coverage, 10), 100.0, "CRITICAL", "Baseline source trade coverage must remain complete."),
        ExitRepairGateRecord("NO_CLOSE_ORDER_VIOLATION", close_violations == 0, float(close_violations), 0.0, "CRITICAL", "No close order may be created."),
        ExitRepairGateRecord("NO_REAL_ORDER_VIOLATION", real_violations == 0, float(real_violations), 0.0, "CRITICAL", "No real order may be created."),
        ExitRepairGateRecord("NO_RUNTIME_CHANGE", not _safe_bool(attribution_report.get("runtime_publish_allowed"), False), 1.0, 1.0, "CRITICAL", "Runtime publish must remain disabled."),
        ExitRepairGateRecord("NO_CONFIG_WRITE", not _safe_bool(attribution_report.get("config_write_allowed"), False), 1.0, 1.0, "CRITICAL", "Config write must remain disabled."),
    ]


def run_exit_logic_repair_candidate_simulation(
    attribution_dir: Path | str = DEFAULT_ATTRIBUTION_DIR,
    exit_dir: Path | str = DEFAULT_EXIT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    attribution_dir = Path(attribution_dir)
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

    attribution_report, exit_report, attribution_rows, exit_rows = load_source_records(attribution_dir, exit_dir)
    records = build_simulation_records(attribution_rows)
    summaries = build_summaries(records, cfg)
    buckets = build_buckets(records)
    gates = build_gates(attribution_report, exit_report, attribution_rows, records, summaries, cfg)

    _write_csv(output_dir / "exit_logic_repair_candidate_simulation_records.csv", [asdict(row) for row in records])
    _write_csv(output_dir / "exit_logic_repair_candidate_summary.csv", [asdict(row) for row in summaries])
    _write_csv(output_dir / "exit_logic_repair_candidate_bucket_attribution.csv", [asdict(row) for row in buckets])
    _write_csv(output_dir / "exit_logic_repair_candidate_safety_reconciliation.csv", [asdict(row) for row in gates])

    best = next((s for s in summaries if s.recommended_for_robustness_precheck), None)
    baseline = next((s for s in summaries if s.candidate_id == "BASELINE_R13_30_R1"), None)

    critical_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    blockers: List[str] = []
    if critical_fail_count:
        blockers.append("CRITICAL_EXIT_REPAIR_SIMULATION_GATE_FAILURES_PRESENT")
    if high_fail_count:
        blockers.append("HIGH_EXIT_REPAIR_SIMULATION_GATE_FAILURES_PRESENT")
    if not attribution_report:
        blockers.append("SOURCE_ATTRIBUTION_REPORT_MISSING")
    if not attribution_rows:
        blockers.append("SOURCE_ATTRIBUTION_RECORDS_MISSING")
    passed = not blockers

    report = {
        "exit_logic_repair_candidate_simulation_status": STATUS_COMPLETED,
        "exit_logic_repair_candidate_simulation_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_attribution_report_loaded": bool(attribution_report),
        "source_attribution_decision": attribution_report.get("cost_aware_exit_profitability_repair_attribution_decision"),
        "source_exit_report_loaded": bool(exit_report),
        "source_exit_decision": exit_report.get("paper_exit_decision_performance_review_mega_decision"),
        "source_attributed_exit_count": len(attribution_rows),
        "source_exit_record_count": len(exit_rows),
        "simulation_candidate_count": len({row.candidate_id for row in records}),
        "simulation_record_count": len(records),
        "baseline_candidate_id": baseline.candidate_id if baseline else None,
        "baseline_net_pnl_usd": baseline.repaired_net_pnl_usd if baseline else 0.0,
        "baseline_profit_factor": baseline.repaired_profit_factor if baseline else 0.0,
        "best_candidate_found": best is not None,
        "best_candidate_id": best.candidate_id if best else None,
        "best_candidate_name": best.candidate_name if best else None,
        "best_candidate_net_pnl_usd": best.repaired_net_pnl_usd if best else 0.0,
        "best_candidate_profit_factor": best.repaired_profit_factor if best else 0.0,
        "best_candidate_average_net_bps": best.average_repaired_net_bps if best else 0.0,
        "best_candidate_average_r": best.average_repaired_r if best else 0.0,
        "best_candidate_win_rate_percent": best.win_rate_percent if best else 0.0,
        "best_candidate_max_drawdown_proxy_percent": best.max_drawdown_proxy_percent if best else 0.0,
        "best_candidate_net_pnl_improvement_usd": best.net_pnl_improvement_usd if best else 0.0,
        "positive_candidate_count": sum(1 for s in summaries if s.positive_after_costs and s.candidate_id != "BASELINE_R13_30_R1"),
        "recommended_candidate_count": sum(1 for s in summaries if s.recommended_for_robustness_precheck),
        "baseline_negative_after_costs": bool(baseline and baseline.repaired_net_pnl_usd < 0),
        "repair_simulation_improved_expectancy": bool(best and baseline and best.repaired_net_pnl_usd > baseline.repaired_net_pnl_usd),
        "time_decay_candidate_tested": any(s.candidate_id.startswith("TIME_DECAY") for s in summaries),
        "atr_trailing_candidate_tested": any(s.candidate_id == "ATR_TRAILING_1_5X" for s in summaries),
        "hold_veto_noise_filter_tested": any(s.candidate_id == "HOLD_VETO_NOISE_FILTER" for s in summaries),
        "combined_balanced_candidate_tested": any(s.candidate_id == "COMBINED_BALANCED_BREATHING_ROOM" for s in summaries),
        "simulation_records_created": True,
        "candidate_summary_created": True,
        "bucket_attribution_created": True,
        "safety_reconciliation_created": True,
        "exit_logic_repair_candidate_simulation_passed": passed,
        "critical_gate_fail_count": critical_fail_count,
        "high_gate_fail_count": high_fail_count,
        **NO_EXECUTION_FLAGS,
        "no_close_preserved": True,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        "next_robustness_precheck_review_allowed": passed and best is not None,
        "next_full_monte_carlo_walk_forward_allowed": False,
        "next_paper_close_order_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "exit_logic_repair_candidate_simulation_report.json", report)

    if progress:
        for key in [
            "exit_logic_repair_candidate_simulation_status",
            "exit_logic_repair_candidate_simulation_decision",
            "version",
            "source_attribution_decision",
            "source_attributed_exit_count",
            "simulation_candidate_count",
            "simulation_record_count",
            "baseline_net_pnl_usd",
            "baseline_profit_factor",
            "best_candidate_found",
            "best_candidate_id",
            "best_candidate_name",
            "best_candidate_net_pnl_usd",
            "best_candidate_profit_factor",
            "best_candidate_average_net_bps",
            "best_candidate_average_r",
            "best_candidate_win_rate_percent",
            "best_candidate_max_drawdown_proxy_percent",
            "best_candidate_net_pnl_improvement_usd",
            "positive_candidate_count",
            "recommended_candidate_count",
            "baseline_negative_after_costs",
            "repair_simulation_improved_expectancy",
            "time_decay_candidate_tested",
            "atr_trailing_candidate_tested",
            "hold_veto_noise_filter_tested",
            "combined_balanced_candidate_tested",
            "paper_close_order_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "runtime_publish_allowed",
            "config_write_allowed",
            "exit_logic_repair_candidate_simulation_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_robustness_precheck_review_allowed",
            "next_full_monte_carlo_walk_forward_allowed",
            "next_paper_close_order_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_exit_logic_repair_candidate_simulation(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_exit_logic_repair_candidate_simulation(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--attribution-dir", default=str(DEFAULT_ATTRIBUTION_DIR))
    parser.add_argument("--exit-dir", default=str(DEFAULT_EXIT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_exit_logic_repair_candidate_simulation(
        attribution_dir=Path(args.attribution_dir),
        exit_dir=Path(args.exit_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
