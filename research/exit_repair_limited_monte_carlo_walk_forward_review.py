from __future__ import annotations

import argparse
import csv
import json
import math
import random
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.76-r13.30-r5"
STEP_NAME = "Limited Monte Carlo + Walk-Forward Review / Combined Balanced Breathing Room / Simulation Only"

DEFAULT_PRECHECK_DIR = Path("memory/exit_repair_robustness_precheck_review")
DEFAULT_SIM_DIR = Path("memory/exit_logic_repair_candidate_simulation")
DEFAULT_OUTPUT_DIR = Path("memory/exit_repair_limited_monte_carlo_walk_forward_review")
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

STATUS_COMPLETED = "EXIT_REPAIR_LIMITED_MONTE_CARLO_WALK_FORWARD_REVIEW_COMPLETED"
DECISION_READY = "EXIT_REPAIR_LIMITED_MONTE_CARLO_WALK_FORWARD_READY_FOR_EXIT_REPAIR_CONTRACT_FREEZE_REVIEW"
DECISION_HELD = "EXIT_REPAIR_LIMITED_MONTE_CARLO_WALK_FORWARD_HELD_FOR_ROBUSTNESS_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "limited_monte_carlo_walk_forward_only": True,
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
    "minimum_target_trade_count": 100,
    "monte_carlo_run_count": 64,
    "monte_carlo_seed": 453005,
    "minimum_mc_pass_share_percent": 70.0,
    "minimum_mc_positive_share_percent": 70.0,
    "maximum_mc_decision_flip_percent": 25.0,
    "minimum_walk_forward_window_count": 6,
    "minimum_walk_forward_pass_share_percent": 70.0,
    "minimum_walk_forward_positive_share_percent": 70.0,
    "minimum_profit_factor": 1.0,
    "minimum_net_pnl_usd": 0.0,
    "minimum_average_net_bps": 0.0,
    "maximum_drawdown_proxy_percent": 5.0,
    "maximum_window_pnl_concentration_percent": 45.0,
    "account_equity_usd": 10000.0,
}


@dataclass(frozen=True)
class MonteCarloRunRecord:
    mc_run_id: str
    run_index: int
    perturbation_mode: str
    trade_count: int
    net_pnl_usd: float
    profit_factor: float
    average_net_bps: float
    win_rate_percent: float
    max_drawdown_proxy_percent: float
    decision_positive: bool
    mc_passed: bool


@dataclass(frozen=True)
class WalkForwardWindowRecord:
    wf_window_id: str
    window_index: int
    start_index: int
    end_index: int
    trade_count: int
    net_pnl_usd: float
    profit_factor: float
    average_net_bps: float
    win_rate_percent: float
    max_drawdown_proxy_percent: float
    pnl_contribution_percent: float
    decision_positive: bool
    wf_passed: bool


@dataclass(frozen=True)
class StabilitySummaryRecord:
    review_section: str
    metric_name: str
    observed_value: float
    required_value: float
    passed: bool
    detail: str


@dataclass(frozen=True)
class GateRecord:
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


def _drawdown_proxy_percent(values: List[float], equity: float) -> float:
    running = 0.0
    peak = 0.0
    max_dd = 0.0
    for value in values:
        running += value
        peak = max(peak, running)
        max_dd = max(max_dd, peak - running)
    return max_dd / equity * 100.0


def _metrics(values: List[float], bps: List[float], equity: float) -> Dict[str, float]:
    wins = sum(1 for v in values if v > 0)
    net = sum(values)
    pf = _profit_factor(values)
    avg_bps = mean(bps) if bps else 0.0
    return {
        "net_pnl_usd": net,
        "profit_factor": pf,
        "average_net_bps": avg_bps,
        "win_rate_percent": wins / max(len(values), 1) * 100.0,
        "max_drawdown_proxy_percent": _drawdown_proxy_percent(values, equity),
    }


def _is_positive(metrics: Dict[str, float], config: Dict[str, float]) -> bool:
    return (
        metrics["net_pnl_usd"] > config["minimum_net_pnl_usd"]
        and metrics["profit_factor"] >= config["minimum_profit_factor"]
        and metrics["average_net_bps"] > config["minimum_average_net_bps"]
    )


def _is_passed(metrics: Dict[str, float], config: Dict[str, float]) -> bool:
    return _is_positive(metrics, config) and metrics["max_drawdown_proxy_percent"] <= config["maximum_drawdown_proxy_percent"]


def load_target_records(precheck_dir: Path, sim_dir: Path) -> tuple[Dict[str, Any], Dict[str, Any], List[Dict[str, Any]]]:
    precheck_report = _read_json(precheck_dir / "exit_repair_robustness_precheck_report.json")
    sim_report = _read_json(sim_dir / "exit_logic_repair_candidate_simulation_report.json")
    rows = _read_csv(sim_dir / "exit_logic_repair_candidate_simulation_records.csv")
    target = [row for row in rows if _safe_str(row.get("candidate_id")) == TARGET_CANDIDATE_ID]
    target.sort(key=lambda row: (
        _safe_str(row.get("symbol")),
        _safe_str(row.get("timeframe")),
        _safe_str(row.get("market_state")),
        _safe_str(row.get("paper_exit_decision_id")),
    ))
    return precheck_report, sim_report, target


def _row_values(rows: List[Dict[str, Any]]) -> tuple[List[float], List[float]]:
    values = [_safe_float(row.get("repaired_net_pnl_usd"), 0.0) for row in rows]
    bps = [_safe_float(row.get("repaired_net_bps"), 0.0) for row in rows]
    return values, bps


def build_monte_carlo(rows: List[Dict[str, Any]], config: Dict[str, float]) -> List[MonteCarloRunRecord]:
    rng = random.Random(int(config["monte_carlo_seed"]))
    base_values, base_bps = _row_values(rows)
    run_count = int(config["monte_carlo_run_count"])
    records: List[MonteCarloRunRecord] = []
    for idx in range(1, run_count + 1):
        values = list(base_values)
        bps = list(base_bps)
        mode_selector = idx % 4
        if mode_selector == 0:
            mode = "SHUFFLE_ONLY"
            order = list(range(len(values)))
            rng.shuffle(order)
            values = [values[i] for i in order]
            bps = [bps[i] for i in order]
        elif mode_selector == 1:
            mode = "WINNER_HAIRCUT_10"
            values = [v * 0.90 if v > 0 else v for v in values]
            bps = [b * 0.90 if b > 0 else b for b in bps]
            order = list(range(len(values)))
            rng.shuffle(order)
            values = [values[i] for i in order]
            bps = [bps[i] for i in order]
        elif mode_selector == 2:
            mode = "LOSER_PENALTY_10"
            values = [v * 1.10 if v < 0 else v for v in values]
            bps = [b * 1.10 if b < 0 else b for b in bps]
            order = list(range(len(values)))
            rng.shuffle(order)
            values = [values[i] for i in order]
            bps = [bps[i] for i in order]
        else:
            mode = "COMBINED_LIGHT_STRESS"
            values = [(v * 0.92 if v > 0 else v * 1.08) for v in values]
            bps = [(b * 0.92 if b > 0 else b * 1.08) for b in bps]
            order = list(range(len(values)))
            rng.shuffle(order)
            values = [values[i] for i in order]
            bps = [bps[i] for i in order]
        metrics = _metrics(values, bps, config["account_equity_usd"])
        records.append(MonteCarloRunRecord(
            mc_run_id=f"MC-R13-30-R5-{idx:04d}",
            run_index=idx,
            perturbation_mode=mode,
            trade_count=len(values),
            net_pnl_usd=round(metrics["net_pnl_usd"], 8),
            profit_factor=round(metrics["profit_factor"], 10),
            average_net_bps=round(metrics["average_net_bps"], 10),
            win_rate_percent=round(metrics["win_rate_percent"], 10),
            max_drawdown_proxy_percent=round(metrics["max_drawdown_proxy_percent"], 10),
            decision_positive=_is_positive(metrics, config),
            mc_passed=_is_passed(metrics, config),
        ))
    return records


def build_walk_forward(rows: List[Dict[str, Any]], config: Dict[str, float]) -> List[WalkForwardWindowRecord]:
    if not rows:
        return []
    # Deterministic limited walk-forward proxy by row-order windows. This is not runtime deployment.
    window_count = int(config["minimum_walk_forward_window_count"])
    size = max(1, math.ceil(len(rows) / window_count))
    total_positive_pnl = sum(max(_safe_float(row.get("repaired_net_pnl_usd"), 0.0), 0.0) for row in rows)
    out: List[WalkForwardWindowRecord] = []
    for idx, start in enumerate(range(0, len(rows), size), start=1):
        chunk = rows[start:start + size]
        values, bps = _row_values(chunk)
        metrics = _metrics(values, bps, config["account_equity_usd"])
        contribution = max(metrics["net_pnl_usd"], 0.0) / total_positive_pnl * 100.0 if total_positive_pnl > 0 else 0.0
        out.append(WalkForwardWindowRecord(
            wf_window_id=f"WF-R13-30-R5-{idx:02d}",
            window_index=idx,
            start_index=start + 1,
            end_index=start + len(chunk),
            trade_count=len(chunk),
            net_pnl_usd=round(metrics["net_pnl_usd"], 8),
            profit_factor=round(metrics["profit_factor"], 10),
            average_net_bps=round(metrics["average_net_bps"], 10),
            win_rate_percent=round(metrics["win_rate_percent"], 10),
            max_drawdown_proxy_percent=round(metrics["max_drawdown_proxy_percent"], 10),
            pnl_contribution_percent=round(contribution, 10),
            decision_positive=_is_positive(metrics, config),
            wf_passed=_is_passed(metrics, config),
        ))
    return out


def build_stability_summary(mc: List[MonteCarloRunRecord], wf: List[WalkForwardWindowRecord], rows: List[Dict[str, Any]], config: Dict[str, float]) -> List[StabilitySummaryRecord]:
    base_values, base_bps = _row_values(rows)
    base_metrics = _metrics(base_values, base_bps, config["account_equity_usd"])
    mc_pass_share = sum(1 for row in mc if row.mc_passed) / max(len(mc), 1) * 100.0
    mc_positive_share = sum(1 for row in mc if row.decision_positive) / max(len(mc), 1) * 100.0
    mc_decision_flip_share = sum(1 for row in mc if not row.decision_positive) / max(len(mc), 1) * 100.0
    wf_pass_share = sum(1 for row in wf if row.wf_passed) / max(len(wf), 1) * 100.0
    wf_positive_share = sum(1 for row in wf if row.decision_positive) / max(len(wf), 1) * 100.0
    top_window_conc = max((row.pnl_contribution_percent for row in wf), default=0.0)
    rows_out = [
        StabilitySummaryRecord("BASELINE", "target_net_pnl_usd", round(base_metrics["net_pnl_usd"], 8), config["minimum_net_pnl_usd"], base_metrics["net_pnl_usd"] > config["minimum_net_pnl_usd"], "Target candidate net PnL."),
        StabilitySummaryRecord("BASELINE", "target_profit_factor", round(base_metrics["profit_factor"], 10), config["minimum_profit_factor"], base_metrics["profit_factor"] >= config["minimum_profit_factor"], "Target candidate profit factor."),
        StabilitySummaryRecord("BASELINE", "target_average_net_bps", round(base_metrics["average_net_bps"], 10), config["minimum_average_net_bps"], base_metrics["average_net_bps"] > config["minimum_average_net_bps"], "Target candidate average net bps."),
        StabilitySummaryRecord("MONTE_CARLO", "mc_pass_share_percent", round(mc_pass_share, 10), config["minimum_mc_pass_share_percent"], mc_pass_share >= config["minimum_mc_pass_share_percent"], "Monte Carlo pass share."),
        StabilitySummaryRecord("MONTE_CARLO", "mc_positive_share_percent", round(mc_positive_share, 10), config["minimum_mc_positive_share_percent"], mc_positive_share >= config["minimum_mc_positive_share_percent"], "Monte Carlo positive share."),
        StabilitySummaryRecord("MONTE_CARLO", "mc_decision_flip_percent", round(mc_decision_flip_share, 10), config["maximum_mc_decision_flip_percent"], mc_decision_flip_share <= config["maximum_mc_decision_flip_percent"], "Monte Carlo decision flip share."),
        StabilitySummaryRecord("WALK_FORWARD", "wf_pass_share_percent", round(wf_pass_share, 10), config["minimum_walk_forward_pass_share_percent"], wf_pass_share >= config["minimum_walk_forward_pass_share_percent"], "Walk-forward pass share."),
        StabilitySummaryRecord("WALK_FORWARD", "wf_positive_share_percent", round(wf_positive_share, 10), config["minimum_walk_forward_positive_share_percent"], wf_positive_share >= config["minimum_walk_forward_positive_share_percent"], "Walk-forward positive share."),
        StabilitySummaryRecord("WALK_FORWARD", "top_window_pnl_concentration_percent", round(top_window_conc, 10), config["maximum_window_pnl_concentration_percent"], top_window_conc <= config["maximum_window_pnl_concentration_percent"], "PnL not concentrated in one window."),
    ]
    return rows_out


def build_gates(precheck_report: Dict[str, Any], rows: List[Dict[str, Any]], mc: List[MonteCarloRunRecord], wf: List[WalkForwardWindowRecord], summary: List[StabilitySummaryRecord], config: Dict[str, float]) -> List[GateRecord]:
    base_values, base_bps = _row_values(rows)
    base_metrics = _metrics(base_values, base_bps, config["account_equity_usd"]) if rows else {"net_pnl_usd": 0, "profit_factor": 0, "average_net_bps": 0, "max_drawdown_proxy_percent": 999}
    mc_pass_share = sum(1 for row in mc if row.mc_passed) / max(len(mc), 1) * 100.0
    mc_positive_share = sum(1 for row in mc if row.decision_positive) / max(len(mc), 1) * 100.0
    mc_flip_share = sum(1 for row in mc if not row.decision_positive) / max(len(mc), 1) * 100.0
    wf_pass_share = sum(1 for row in wf if row.wf_passed) / max(len(wf), 1) * 100.0
    wf_positive_share = sum(1 for row in wf if row.decision_positive) / max(len(wf), 1) * 100.0
    top_window_conc = max((row.pnl_contribution_percent for row in wf), default=0.0)
    close_violations = sum(1 for row in rows if _safe_bool(row.get("paper_close_order_created"), False))
    real_violations = sum(1 for row in rows if _safe_bool(row.get("real_order_request_created"), False))

    return [
        GateRecord("SOURCE_PRECHECK_READY", _safe_str(precheck_report.get("exit_repair_robustness_precheck_decision")) == "EXIT_REPAIR_ROBUSTNESS_PRECHECK_READY_FOR_LIMITED_MONTE_CARLO_WALK_FORWARD_REVIEW", 1.0 if _safe_str(precheck_report.get("exit_repair_robustness_precheck_decision")) == "EXIT_REPAIR_ROBUSTNESS_PRECHECK_READY_FOR_LIMITED_MONTE_CARLO_WALK_FORWARD_REVIEW" else 0.0, 1.0, "CRITICAL", "r13.30-r4 precheck must be ready."),
        GateRecord("TARGET_TRADE_COUNT", len(rows) >= config["minimum_target_trade_count"], float(len(rows)), float(config["minimum_target_trade_count"]), "CRITICAL", "Enough target trades required."),
        GateRecord("TARGET_NET_PNL_POSITIVE", base_metrics["net_pnl_usd"] > config["minimum_net_pnl_usd"], round(base_metrics["net_pnl_usd"], 10), float(config["minimum_net_pnl_usd"]), "HIGH", "Target net PnL must be positive."),
        GateRecord("TARGET_PROFIT_FACTOR", base_metrics["profit_factor"] >= config["minimum_profit_factor"], round(base_metrics["profit_factor"], 10), float(config["minimum_profit_factor"]), "HIGH", "Target profit factor must pass."),
        GateRecord("TARGET_AVERAGE_NET_BPS", base_metrics["average_net_bps"] > config["minimum_average_net_bps"], round(base_metrics["average_net_bps"], 10), float(config["minimum_average_net_bps"]), "HIGH", "Average net bps must be positive."),
        GateRecord("MC_RUN_COUNT", len(mc) >= config["monte_carlo_run_count"], float(len(mc)), float(config["monte_carlo_run_count"]), "HIGH", "Monte Carlo run count."),
        GateRecord("MC_PASS_SHARE", mc_pass_share >= config["minimum_mc_pass_share_percent"], round(mc_pass_share, 10), float(config["minimum_mc_pass_share_percent"]), "HIGH", "Monte Carlo pass share."),
        GateRecord("MC_POSITIVE_SHARE", mc_positive_share >= config["minimum_mc_positive_share_percent"], round(mc_positive_share, 10), float(config["minimum_mc_positive_share_percent"]), "HIGH", "Monte Carlo positive share."),
        GateRecord("MC_DECISION_FLIP", mc_flip_share <= config["maximum_mc_decision_flip_percent"], round(mc_flip_share, 10), float(config["maximum_mc_decision_flip_percent"]), "HIGH", "Monte Carlo decision flip cap."),
        GateRecord("WF_WINDOW_COUNT", len(wf) >= config["minimum_walk_forward_window_count"], float(len(wf)), float(config["minimum_walk_forward_window_count"]), "HIGH", "Walk-forward window count."),
        GateRecord("WF_PASS_SHARE", wf_pass_share >= config["minimum_walk_forward_pass_share_percent"], round(wf_pass_share, 10), float(config["minimum_walk_forward_pass_share_percent"]), "HIGH", "Walk-forward pass share."),
        GateRecord("WF_POSITIVE_SHARE", wf_positive_share >= config["minimum_walk_forward_positive_share_percent"], round(wf_positive_share, 10), float(config["minimum_walk_forward_positive_share_percent"]), "HIGH", "Walk-forward positive share."),
        GateRecord("WF_TOP_WINDOW_CONCENTRATION", top_window_conc <= config["maximum_window_pnl_concentration_percent"], round(top_window_conc, 10), float(config["maximum_window_pnl_concentration_percent"]), "HIGH", "Window concentration cap."),
        GateRecord("NO_CLOSE_ORDER_VIOLATION", close_violations == 0, float(close_violations), 0.0, "CRITICAL", "No close order may be created."),
        GateRecord("NO_REAL_ORDER_VIOLATION", real_violations == 0, float(real_violations), 0.0, "CRITICAL", "No real order may be created."),
    ]


def run_exit_repair_limited_monte_carlo_walk_forward_review(
    precheck_dir: Path | str = DEFAULT_PRECHECK_DIR,
    simulation_dir: Path | str = DEFAULT_SIM_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    precheck_dir = Path(precheck_dir)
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

    precheck_report, sim_report, target_rows = load_target_records(precheck_dir, simulation_dir)
    mc = build_monte_carlo(target_rows, cfg)
    wf = build_walk_forward(target_rows, cfg)
    stability = build_stability_summary(mc, wf, target_rows, cfg)
    gates = build_gates(precheck_report, target_rows, mc, wf, stability, cfg)

    _write_csv(output_dir / "exit_repair_limited_monte_carlo_runs.csv", [asdict(row) for row in mc])
    _write_csv(output_dir / "exit_repair_limited_walk_forward_windows.csv", [asdict(row) for row in wf])
    _write_csv(output_dir / "exit_repair_limited_stability_summary.csv", [asdict(row) for row in stability])
    _write_csv(output_dir / "exit_repair_limited_mc_wf_gates.csv", [asdict(row) for row in gates])

    values, bps = _row_values(target_rows)
    base_metrics = _metrics(values, bps, cfg["account_equity_usd"]) if target_rows else {"net_pnl_usd": 0, "profit_factor": 0, "average_net_bps": 0, "win_rate_percent": 0, "max_drawdown_proxy_percent": 999}
    mc_pass_share = sum(1 for row in mc if row.mc_passed) / max(len(mc), 1) * 100.0
    mc_positive_share = sum(1 for row in mc if row.decision_positive) / max(len(mc), 1) * 100.0
    mc_flip_share = sum(1 for row in mc if not row.decision_positive) / max(len(mc), 1) * 100.0
    wf_pass_share = sum(1 for row in wf if row.wf_passed) / max(len(wf), 1) * 100.0
    wf_positive_share = sum(1 for row in wf if row.decision_positive) / max(len(wf), 1) * 100.0
    top_window_conc = max((row.pnl_contribution_percent for row in wf), default=0.0)
    mc_net_values = [row.net_pnl_usd for row in mc]
    wf_net_values = [row.net_pnl_usd for row in wf]

    critical_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    blockers: List[str] = []
    if critical_fail_count:
        blockers.append("CRITICAL_EXIT_REPAIR_LIMITED_MC_WF_GATE_FAILURES_PRESENT")
    if high_fail_count:
        blockers.append("HIGH_EXIT_REPAIR_LIMITED_MC_WF_GATE_FAILURES_PRESENT")
    if not precheck_report:
        blockers.append("SOURCE_ROBUSTNESS_PRECHECK_REPORT_MISSING")
    if not target_rows:
        blockers.append("TARGET_CANDIDATE_RECORDS_MISSING")
    passed = not blockers

    report = {
        "exit_repair_limited_monte_carlo_walk_forward_status": STATUS_COMPLETED,
        "exit_repair_limited_monte_carlo_walk_forward_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_precheck_report_loaded": bool(precheck_report),
        "source_precheck_decision": precheck_report.get("exit_repair_robustness_precheck_decision"),
        "source_simulation_report_loaded": bool(sim_report),
        "source_simulation_decision": sim_report.get("exit_logic_repair_candidate_simulation_decision"),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "target_candidate_trade_count": len(target_rows),
        "target_net_pnl_usd": round(base_metrics["net_pnl_usd"], 8),
        "target_profit_factor": round(base_metrics["profit_factor"], 10),
        "target_average_net_bps": round(base_metrics["average_net_bps"], 10),
        "target_average_r": round(base_metrics["average_net_bps"] / 25.0, 10),
        "target_win_rate_percent": round(base_metrics["win_rate_percent"], 10),
        "target_max_drawdown_proxy_percent": round(base_metrics["max_drawdown_proxy_percent"], 10),
        "monte_carlo_run_count": len(mc),
        "mc_pass_share_percent": round(mc_pass_share, 10),
        "mc_positive_share_percent": round(mc_positive_share, 10),
        "mc_decision_flip_percent": round(mc_flip_share, 10),
        "mc_net_pnl_min_usd": round(min(mc_net_values), 8) if mc_net_values else 0.0,
        "mc_net_pnl_median_usd": round(median(mc_net_values), 8) if mc_net_values else 0.0,
        "mc_net_pnl_average_usd": round(mean(mc_net_values), 8) if mc_net_values else 0.0,
        "walk_forward_window_count": len(wf),
        "wf_pass_share_percent": round(wf_pass_share, 10),
        "wf_positive_share_percent": round(wf_positive_share, 10),
        "wf_top_window_pnl_concentration_percent": round(top_window_conc, 10),
        "wf_net_pnl_min_usd": round(min(wf_net_values), 8) if wf_net_values else 0.0,
        "wf_net_pnl_median_usd": round(median(wf_net_values), 8) if wf_net_values else 0.0,
        "wf_net_pnl_average_usd": round(mean(wf_net_values), 8) if wf_net_values else 0.0,
        "limited_monte_carlo_runs_created": True,
        "limited_walk_forward_windows_created": True,
        "limited_stability_summary_created": True,
        "limited_mc_wf_gates_created": True,
        "exit_repair_limited_monte_carlo_walk_forward_passed": passed,
        "critical_gate_fail_count": critical_fail_count,
        "high_gate_fail_count": high_fail_count,
        **NO_EXECUTION_FLAGS,
        "no_close_preserved": True,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        "next_exit_repair_contract_freeze_review_allowed": passed,
        "next_runtime_exit_logic_change_allowed": False,
        "next_paper_close_order_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "exit_repair_limited_monte_carlo_walk_forward_report.json", report)

    if progress:
        for key in [
            "exit_repair_limited_monte_carlo_walk_forward_status",
            "exit_repair_limited_monte_carlo_walk_forward_decision",
            "version",
            "source_precheck_decision",
            "target_candidate_id",
            "target_candidate_trade_count",
            "target_net_pnl_usd",
            "target_profit_factor",
            "target_average_net_bps",
            "target_average_r",
            "target_win_rate_percent",
            "target_max_drawdown_proxy_percent",
            "monte_carlo_run_count",
            "mc_pass_share_percent",
            "mc_positive_share_percent",
            "mc_decision_flip_percent",
            "mc_net_pnl_min_usd",
            "mc_net_pnl_median_usd",
            "mc_net_pnl_average_usd",
            "walk_forward_window_count",
            "wf_pass_share_percent",
            "wf_positive_share_percent",
            "wf_top_window_pnl_concentration_percent",
            "wf_net_pnl_min_usd",
            "wf_net_pnl_median_usd",
            "wf_net_pnl_average_usd",
            "paper_close_order_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "runtime_publish_allowed",
            "config_write_allowed",
            "exit_repair_limited_monte_carlo_walk_forward_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_exit_repair_contract_freeze_review_allowed",
            "next_runtime_exit_logic_change_allowed",
            "next_paper_close_order_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_exit_repair_limited_monte_carlo_walk_forward_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_exit_repair_limited_monte_carlo_walk_forward_review(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--precheck-dir", default=str(DEFAULT_PRECHECK_DIR))
    parser.add_argument("--simulation-dir", default=str(DEFAULT_SIM_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_exit_repair_limited_monte_carlo_walk_forward_review(
        precheck_dir=Path(args.precheck_dir),
        simulation_dir=Path(args.simulation_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
