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


VERSION = "0.45.6.75-r13.30-r4"
STEP_NAME = "Exit Repair Robustness Precheck Review / Combined Balanced Breathing Room / Simulation Only"

DEFAULT_SIM_DIR = Path("memory/exit_logic_repair_candidate_simulation")
DEFAULT_OUTPUT_DIR = Path("memory/exit_repair_robustness_precheck_review")
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

STATUS_COMPLETED = "EXIT_REPAIR_ROBUSTNESS_PRECHECK_REVIEW_COMPLETED"
DECISION_READY = "EXIT_REPAIR_ROBUSTNESS_PRECHECK_READY_FOR_LIMITED_MONTE_CARLO_WALK_FORWARD_REVIEW"
DECISION_HELD = "EXIT_REPAIR_ROBUSTNESS_PRECHECK_HELD_FOR_REPAIR_CANDIDATE_REVIEW"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "robustness_precheck_only": True,
    "target_candidate_id": TARGET_CANDIDATE_ID,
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
    "minimum_source_simulation_record_count": 100,
    "minimum_target_candidate_trade_count": 25,
    "minimum_bucket_count": 6,
    "minimum_positive_bucket_share_percent": 60.0,
    "minimum_positive_window_share_percent": 60.0,
    "minimum_stress_pass_share_percent": 60.0,
    "minimum_profit_factor": 1.0,
    "minimum_net_pnl_usd": 0.0,
    "minimum_average_net_bps": 0.0,
    "maximum_drawdown_proxy_percent": 5.0,
    "maximum_top_symbol_pnl_concentration_percent": 45.0,
    "maximum_top_window_pnl_concentration_percent": 45.0,
    "account_equity_usd": 10000.0,
}


@dataclass(frozen=True)
class RobustnessBucketRecord:
    dimension_name: str
    dimension_value: str
    trade_count: int
    net_pnl_usd: float
    profit_factor: float
    average_net_bps: float
    win_rate_percent: float
    pnl_contribution_percent: float
    bucket_passed: bool
    bucket_status: str


@dataclass(frozen=True)
class RobustnessWindowRecord:
    window_id: str
    start_index: int
    end_index: int
    trade_count: int
    net_pnl_usd: float
    profit_factor: float
    average_net_bps: float
    win_rate_percent: float
    pnl_contribution_percent: float
    window_passed: bool


@dataclass(frozen=True)
class RobustnessStressRecord:
    stress_case_id: str
    stress_case_name: str
    fee_multiplier: float
    pnl_haircut_percent: float
    negative_trade_penalty_percent: float
    trade_count: int
    stressed_net_pnl_usd: float
    stressed_profit_factor: float
    stressed_average_net_bps: float
    stressed_win_rate_percent: float
    stress_passed: bool


@dataclass(frozen=True)
class RobustnessGateRecord:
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


def _pnl_values(rows: List[Dict[str, Any]], field: str = "repaired_net_pnl_usd") -> List[float]:
    return [_safe_float(row.get(field), 0.0) for row in rows]


def load_target_records(sim_dir: Path) -> tuple[Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]]]:
    report = _read_json(sim_dir / "exit_logic_repair_candidate_simulation_report.json")
    records = _read_csv(sim_dir / "exit_logic_repair_candidate_simulation_records.csv")
    summary = _read_csv(sim_dir / "exit_logic_repair_candidate_summary.csv")
    target = [row for row in records if _safe_str(row.get("candidate_id")) == TARGET_CANDIDATE_ID]
    target.sort(key=lambda row: (
        _safe_str(row.get("symbol")),
        _safe_str(row.get("timeframe")),
        _safe_str(row.get("market_state")),
        _safe_str(row.get("paper_exit_decision_id")),
    ))
    return report, target, summary


def build_buckets(target_rows: List[Dict[str, Any]], config: Dict[str, float]) -> List[RobustnessBucketRecord]:
    rows_out: List[RobustnessBucketRecord] = []
    total_positive_pnl = sum(max(_safe_float(row.get("repaired_net_pnl_usd"), 0.0), 0.0) for row in target_rows)
    for attr in ["symbol", "timeframe", "market_state", "exit_reason", "repair_effect_reason", "win_loss_status_after"]:
        groups: Dict[str, List[Dict[str, Any]]] = {}
        for row in target_rows:
            groups.setdefault(_safe_str(row.get(attr)), []).append(row)
        for value, rows in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
            pnl = _pnl_values(rows)
            bps = [_safe_float(row.get("repaired_net_bps"), 0.0) for row in rows]
            wins = sum(1 for value2 in pnl if value2 > 0)
            net = sum(pnl)
            pf = _profit_factor(pnl)
            contribution = max(net, 0.0) / total_positive_pnl * 100.0 if total_positive_pnl > 0 else 0.0
            passed = net > config["minimum_net_pnl_usd"] and pf >= config["minimum_profit_factor"] and (mean(bps) if bps else 0.0) > config["minimum_average_net_bps"]
            rows_out.append(RobustnessBucketRecord(
                dimension_name=attr,
                dimension_value=value,
                trade_count=len(rows),
                net_pnl_usd=round(net, 8),
                profit_factor=round(pf, 10),
                average_net_bps=round(mean(bps), 10) if bps else 0.0,
                win_rate_percent=round(wins / max(len(rows), 1) * 100.0, 10),
                pnl_contribution_percent=round(contribution, 10),
                bucket_passed=passed,
                bucket_status="ROBUST_POSITIVE_BUCKET" if passed else "WEAK_OR_NEGATIVE_BUCKET",
            ))
    return rows_out


def build_windows(target_rows: List[Dict[str, Any]], config: Dict[str, float]) -> List[RobustnessWindowRecord]:
    if not target_rows:
        return []
    # deterministic row-order precheck windows, not a full walk-forward.
    window_count = 6
    size = max(1, math.ceil(len(target_rows) / window_count))
    total_positive_pnl = sum(max(_safe_float(row.get("repaired_net_pnl_usd"), 0.0), 0.0) for row in target_rows)
    out: List[RobustnessWindowRecord] = []
    for idx, start in enumerate(range(0, len(target_rows), size), start=1):
        rows = target_rows[start:start + size]
        pnl = _pnl_values(rows)
        bps = [_safe_float(row.get("repaired_net_bps"), 0.0) for row in rows]
        wins = sum(1 for value in pnl if value > 0)
        net = sum(pnl)
        pf = _profit_factor(pnl)
        contribution = max(net, 0.0) / total_positive_pnl * 100.0 if total_positive_pnl > 0 else 0.0
        passed = net > config["minimum_net_pnl_usd"] and pf >= config["minimum_profit_factor"] and (mean(bps) if bps else 0.0) > config["minimum_average_net_bps"]
        out.append(RobustnessWindowRecord(
            window_id=f"PRECHECK-WINDOW-{idx:02d}",
            start_index=start + 1,
            end_index=start + len(rows),
            trade_count=len(rows),
            net_pnl_usd=round(net, 8),
            profit_factor=round(pf, 10),
            average_net_bps=round(mean(bps), 10) if bps else 0.0,
            win_rate_percent=round(wins / max(len(rows), 1) * 100.0, 10),
            pnl_contribution_percent=round(contribution, 10),
            window_passed=passed,
        ))
    return out


def build_stress(target_rows: List[Dict[str, Any]], config: Dict[str, float]) -> List[RobustnessStressRecord]:
    specs = [
        ("STRESS-BASE", "No Additional Stress", 1.0, 0.0, 0.0),
        ("STRESS-FEE-125", "Fee Multiplier 1.25x", 1.25, 0.0, 0.0),
        ("STRESS-FEE-150", "Fee Multiplier 1.50x", 1.50, 0.0, 0.0),
        ("STRESS-PNL-10", "Winner PnL Haircut 10%", 1.0, 10.0, 0.0),
        ("STRESS-PNL-20", "Winner PnL Haircut 20%", 1.0, 20.0, 0.0),
        ("STRESS-LOSS-10", "Loser Penalty 10%", 1.0, 0.0, 10.0),
        ("STRESS-COMBINED-LIGHT", "Combined Light Stress", 1.25, 10.0, 5.0),
    ]
    out: List[RobustnessStressRecord] = []
    for stress_id, name, fee_mult, pnl_haircut, loss_penalty in specs:
        stressed_values: List[float] = []
        bps_values: List[float] = []
        for row in target_rows:
            base = _safe_float(row.get("repaired_net_pnl_usd"), 0.0)
            approved = _safe_float(row.get("approved_notional_usd"), 0.0)
            # Estimate extra fee drag from baseline approved notional. Conservative but deterministic.
            extra_fee = approved * 0.00075 * max(fee_mult - 1.0, 0.0)
            value = base
            if value > 0:
                value = value * (1.0 - pnl_haircut / 100.0)
            if value < 0:
                value = value * (1.0 + loss_penalty / 100.0)
            value -= extra_fee
            stressed_values.append(value)
            bps_values.append(value / approved * 10000.0 if approved > 0 else 0.0)
        wins = sum(1 for value in stressed_values if value > 0)
        net = sum(stressed_values)
        pf = _profit_factor(stressed_values)
        avg_bps = mean(bps_values) if bps_values else 0.0
        passed = net > config["minimum_net_pnl_usd"] and pf >= config["minimum_profit_factor"] and avg_bps > config["minimum_average_net_bps"]
        out.append(RobustnessStressRecord(
            stress_case_id=stress_id,
            stress_case_name=name,
            fee_multiplier=fee_mult,
            pnl_haircut_percent=pnl_haircut,
            negative_trade_penalty_percent=loss_penalty,
            trade_count=len(target_rows),
            stressed_net_pnl_usd=round(net, 8),
            stressed_profit_factor=round(pf, 10),
            stressed_average_net_bps=round(avg_bps, 10),
            stressed_win_rate_percent=round(wins / max(len(target_rows), 1) * 100.0, 10),
            stress_passed=passed,
        ))
    return out


def build_gates(source_report: Dict[str, Any], target_rows: List[Dict[str, Any]], buckets: List[RobustnessBucketRecord], windows: List[RobustnessWindowRecord], stresses: List[RobustnessStressRecord], config: Dict[str, float]) -> List[RobustnessGateRecord]:
    values = _pnl_values(target_rows)
    bps = [_safe_float(row.get("repaired_net_bps"), 0.0) for row in target_rows]
    net = sum(values)
    pf = _profit_factor(values)
    avg_bps = mean(bps) if bps else 0.0
    dd = _drawdown_proxy_percent(values, config["account_equity_usd"])
    positive_bucket_share = sum(1 for b in buckets if b.bucket_passed) / max(len(buckets), 1) * 100.0
    positive_window_share = sum(1 for w in windows if w.window_passed) / max(len(windows), 1) * 100.0
    stress_pass_share = sum(1 for s in stresses if s.stress_passed) / max(len(stresses), 1) * 100.0
    top_symbol_concentration = max((b.pnl_contribution_percent for b in buckets if b.dimension_name == "symbol"), default=0.0)
    top_window_concentration = max((w.pnl_contribution_percent for w in windows), default=0.0)
    close_violations = sum(1 for row in target_rows if _safe_bool(row.get("paper_close_order_created"), False))
    real_violations = sum(1 for row in target_rows if _safe_bool(row.get("real_order_request_created"), False))
    return [
        RobustnessGateRecord("SOURCE_SIMULATION_READY", _safe_str(source_report.get("exit_logic_repair_candidate_simulation_decision")) == "EXIT_LOGIC_REPAIR_CANDIDATE_SIMULATION_READY_FOR_ROBUSTNESS_PRECHECK_REVIEW", 1.0 if _safe_str(source_report.get("exit_logic_repair_candidate_simulation_decision")) == "EXIT_LOGIC_REPAIR_CANDIDATE_SIMULATION_READY_FOR_ROBUSTNESS_PRECHECK_REVIEW" else 0.0, 1.0, "CRITICAL", "r13.30-r3 must be ready."),
        RobustnessGateRecord("TARGET_CANDIDATE_TRADE_COUNT", len(target_rows) >= config["minimum_target_candidate_trade_count"], float(len(target_rows)), float(config["minimum_target_candidate_trade_count"]), "CRITICAL", "Target candidate needs enough trades."),
        RobustnessGateRecord("NET_PNL_POSITIVE", net > config["minimum_net_pnl_usd"], round(net, 10), float(config["minimum_net_pnl_usd"]), "HIGH", "Target candidate net PnL must be positive."),
        RobustnessGateRecord("PROFIT_FACTOR_POSITIVE", pf >= config["minimum_profit_factor"], round(pf, 10), float(config["minimum_profit_factor"]), "HIGH", "Target candidate profit factor must be >= 1."),
        RobustnessGateRecord("AVERAGE_NET_BPS_POSITIVE", avg_bps > config["minimum_average_net_bps"], round(avg_bps, 10), float(config["minimum_average_net_bps"]), "HIGH", "Average net bps must be positive."),
        RobustnessGateRecord("DRAWDOWN_PROXY_CAPPED", dd <= config["maximum_drawdown_proxy_percent"], round(dd, 10), float(config["maximum_drawdown_proxy_percent"]), "HIGH", "Drawdown proxy must stay capped."),
        RobustnessGateRecord("BUCKET_COUNT", len(buckets) >= config["minimum_bucket_count"], float(len(buckets)), float(config["minimum_bucket_count"]), "HIGH", "Enough buckets required."),
        RobustnessGateRecord("POSITIVE_BUCKET_SHARE", positive_bucket_share >= config["minimum_positive_bucket_share_percent"], round(positive_bucket_share, 10), float(config["minimum_positive_bucket_share_percent"]), "HIGH", "Most buckets should remain positive."),
        RobustnessGateRecord("POSITIVE_WINDOW_SHARE", positive_window_share >= config["minimum_positive_window_share_percent"], round(positive_window_share, 10), float(config["minimum_positive_window_share_percent"]), "HIGH", "Most precheck windows should remain positive."),
        RobustnessGateRecord("STRESS_PASS_SHARE", stress_pass_share >= config["minimum_stress_pass_share_percent"], round(stress_pass_share, 10), float(config["minimum_stress_pass_share_percent"]), "HIGH", "Most stress cases should remain positive."),
        RobustnessGateRecord("TOP_SYMBOL_CONCENTRATION", top_symbol_concentration <= config["maximum_top_symbol_pnl_concentration_percent"], round(top_symbol_concentration, 10), float(config["maximum_top_symbol_pnl_concentration_percent"]), "HIGH", "PnL should not depend on one symbol."),
        RobustnessGateRecord("TOP_WINDOW_CONCENTRATION", top_window_concentration <= config["maximum_top_window_pnl_concentration_percent"], round(top_window_concentration, 10), float(config["maximum_top_window_pnl_concentration_percent"]), "HIGH", "PnL should not depend on one window."),
        RobustnessGateRecord("NO_CLOSE_ORDER_VIOLATION", close_violations == 0, float(close_violations), 0.0, "CRITICAL", "No close order may be created."),
        RobustnessGateRecord("NO_REAL_ORDER_VIOLATION", real_violations == 0, float(real_violations), 0.0, "CRITICAL", "No real order may be created."),
    ]


def run_exit_repair_robustness_precheck_review(
    simulation_dir: Path | str = DEFAULT_SIM_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    simulation_dir = Path(simulation_dir)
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

    source_report, target_rows, summary_rows = load_target_records(simulation_dir)
    buckets = build_buckets(target_rows, cfg)
    windows = build_windows(target_rows, cfg)
    stresses = build_stress(target_rows, cfg)
    gates = build_gates(source_report, target_rows, buckets, windows, stresses, cfg)

    _write_csv(output_dir / "exit_repair_robustness_precheck_buckets.csv", [asdict(row) for row in buckets])
    _write_csv(output_dir / "exit_repair_robustness_precheck_windows.csv", [asdict(row) for row in windows])
    _write_csv(output_dir / "exit_repair_robustness_precheck_stress.csv", [asdict(row) for row in stresses])
    _write_csv(output_dir / "exit_repair_robustness_precheck_gates.csv", [asdict(row) for row in gates])

    values = _pnl_values(target_rows)
    bps = [_safe_float(row.get("repaired_net_bps"), 0.0) for row in target_rows]
    net = sum(values)
    pf = _profit_factor(values)
    wins = sum(1 for value in values if value > 0)
    avg_bps = mean(bps) if bps else 0.0
    dd = _drawdown_proxy_percent(values, cfg["account_equity_usd"])
    positive_bucket_share = sum(1 for b in buckets if b.bucket_passed) / max(len(buckets), 1) * 100.0
    positive_window_share = sum(1 for w in windows if w.window_passed) / max(len(windows), 1) * 100.0
    stress_pass_share = sum(1 for s in stresses if s.stress_passed) / max(len(stresses), 1) * 100.0
    top_symbol_concentration = max((b.pnl_contribution_percent for b in buckets if b.dimension_name == "symbol"), default=0.0)
    top_window_concentration = max((w.pnl_contribution_percent for w in windows), default=0.0)

    critical_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    blockers: List[str] = []
    if critical_fail_count:
        blockers.append("CRITICAL_EXIT_REPAIR_ROBUSTNESS_PRECHECK_GATE_FAILURES_PRESENT")
    if high_fail_count:
        blockers.append("HIGH_EXIT_REPAIR_ROBUSTNESS_PRECHECK_GATE_FAILURES_PRESENT")
    if not source_report:
        blockers.append("SOURCE_EXIT_REPAIR_SIMULATION_REPORT_MISSING")
    if not target_rows:
        blockers.append("TARGET_CANDIDATE_RECORDS_MISSING")

    passed = not blockers
    report = {
        "exit_repair_robustness_precheck_status": STATUS_COMPLETED,
        "exit_repair_robustness_precheck_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_simulation_report_loaded": bool(source_report),
        "source_simulation_decision": source_report.get("exit_logic_repair_candidate_simulation_decision"),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "target_candidate_trade_count": len(target_rows),
        "target_candidate_net_pnl_usd": round(net, 8),
        "target_candidate_profit_factor": round(pf, 10),
        "target_candidate_average_net_bps": round(avg_bps, 10),
        "target_candidate_median_net_bps": round(median(bps), 10) if bps else 0.0,
        "target_candidate_net_bps_std": round(pstdev(bps), 10) if len(bps) > 1 else 0.0,
        "target_candidate_average_r": round(avg_bps / 25.0, 10),
        "target_candidate_win_rate_percent": round(wins / max(len(values), 1) * 100.0, 10),
        "target_candidate_max_drawdown_proxy_percent": round(dd, 10),
        "robustness_bucket_count": len(buckets),
        "positive_bucket_share_percent": round(positive_bucket_share, 10),
        "precheck_window_count": len(windows),
        "positive_window_share_percent": round(positive_window_share, 10),
        "stress_case_count": len(stresses),
        "stress_pass_share_percent": round(stress_pass_share, 10),
        "top_symbol_pnl_concentration_percent": round(top_symbol_concentration, 10),
        "top_window_pnl_concentration_percent": round(top_window_concentration, 10),
        "robustness_precheck_buckets_created": True,
        "robustness_precheck_windows_created": True,
        "robustness_precheck_stress_created": True,
        "robustness_precheck_gates_created": True,
        "exit_repair_robustness_precheck_passed": passed,
        "critical_gate_fail_count": critical_fail_count,
        "high_gate_fail_count": high_fail_count,
        **NO_EXECUTION_FLAGS,
        "no_close_preserved": True,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        "next_limited_monte_carlo_walk_forward_review_allowed": passed,
        "next_runtime_exit_logic_change_allowed": False,
        "next_paper_close_order_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "exit_repair_robustness_precheck_report.json", report)

    if progress:
        for key in [
            "exit_repair_robustness_precheck_status",
            "exit_repair_robustness_precheck_decision",
            "version",
            "source_simulation_decision",
            "target_candidate_id",
            "target_candidate_trade_count",
            "target_candidate_net_pnl_usd",
            "target_candidate_profit_factor",
            "target_candidate_average_net_bps",
            "target_candidate_average_r",
            "target_candidate_win_rate_percent",
            "target_candidate_max_drawdown_proxy_percent",
            "robustness_bucket_count",
            "positive_bucket_share_percent",
            "precheck_window_count",
            "positive_window_share_percent",
            "stress_case_count",
            "stress_pass_share_percent",
            "top_symbol_pnl_concentration_percent",
            "top_window_pnl_concentration_percent",
            "paper_close_order_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "runtime_publish_allowed",
            "config_write_allowed",
            "exit_repair_robustness_precheck_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_limited_monte_carlo_walk_forward_review_allowed",
            "next_runtime_exit_logic_change_allowed",
            "next_paper_close_order_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_exit_repair_robustness_precheck_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_exit_repair_robustness_precheck_review(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--simulation-dir", default=str(DEFAULT_SIM_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_exit_repair_robustness_precheck_review(
        simulation_dir=Path(args.simulation_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
