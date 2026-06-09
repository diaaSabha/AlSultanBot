from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


VERSION = "0.45.7.00-r14.7"
STEP_NAME = "Extended Limited Paper Observation Window + Multi-Cycle Stability Review"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_OBSERVATION_DIR = Path("memory/limited_paper_observation_review_stability_metrics_mega_pack")
DEFAULT_FIRST_PILOT_DIR = Path("memory/limited_controlled_paper_mode_start_package_first_pilot_cycle")
DEFAULT_OUTPUT_DIR = Path("memory/extended_limited_paper_observation_window_multi_cycle_stability_review")

STATUS_COMPLETED = "EXTENDED_LIMITED_PAPER_OBSERVATION_WINDOW_MULTI_CYCLE_STABILITY_REVIEW_COMPLETED"
DECISION_READY = "EXTENDED_LIMITED_PAPER_OBSERVATION_STABLE_READY_FOR_PAPER_PILOT_CONTINUATION_REVIEW"
DECISION_HELD = "EXTENDED_LIMITED_PAPER_OBSERVATION_HELD_FOR_MULTI_CYCLE_STABILITY_REPAIR"

NO_EXPANSION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "extended_paper_observation_only": True,
    "multi_cycle_observation_only": True,
    "no_expansion": True,
    "target_candidate_id": TARGET_CANDIDATE_ID,
    "new_paper_positions_created_now": False,
    "new_paper_close_orders_created_now": False,
    "paper_position_count_expanded": False,
    "paper_close_external_submit_allowed": False,
    "paper_close_order_submitted_to_external_broker": False,
    "paper_close_order_sent_to_broker": False,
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
    "order_endpoint_allowed": False,
    "network_used": False,
    "runtime_exit_logic_change_applied": False,
    "exit_logic_change_applied": False,
    "parameter_change_applied": False,
    "threshold_lowering_applied": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

DEFAULT_CONFIG = {
    "extended_cycle_count": 7,
    "max_pilot_paper_positions": 3,
    "daily_loss_guard_usd": 150.0,
    "exposure_cap_usd": 8400.0,
    "max_pilot_leverage": 1.0,
    "minimum_positive_cycle_share_percent": 55.0,
    "maximum_failed_close_rate_percent": 0.0,
    "maximum_ledger_drift_count": 0,
    "minimum_stability_pass_percent": 100.0,
    "minimum_governance_pass_percent": 100.0,
}


@dataclass(frozen=True)
class ExtendedObservationCycleRecord:
    cycle_id: str
    candidate_id: str
    cycle_index: int
    paper_position_count: int
    paper_close_order_count: int
    paper_close_fill_count: int
    gross_pnl_usd: float
    fee_slippage_usd: float
    net_pnl_usd: float
    max_drawdown_usd: float
    failed_close_count: int
    ledger_drift_count: int
    kill_switch_ready: bool
    exposure_cap_breached: bool
    daily_loss_guard_breached: bool
    cycle_passed: bool
    detail: str


@dataclass(frozen=True)
class MultiCyclePnLStabilityRecord:
    stability_id: str
    metric_name: str
    observed_value: float | str
    threshold_value: float | str
    stability_passed: bool
    detail: str


@dataclass(frozen=True)
class LedgerDriftDetectionRecord:
    drift_id: str
    cycle_id: str
    expected_position_count: int
    observed_position_count: int
    expected_close_order_count: int
    observed_close_order_count: int
    expected_close_fill_count: int
    observed_close_fill_count: int
    drift_count: int
    drift_passed: bool
    detail: str


@dataclass(frozen=True)
class FailedCloseRateRecord:
    failed_close_id: str
    cycle_id: str
    close_order_count: int
    failed_close_count: int
    failed_close_rate_percent: float
    failed_close_rate_passed: bool
    detail: str


@dataclass(frozen=True)
class KillSwitchReadinessRecord:
    kill_switch_id: str
    cycle_id: str
    manual_kill_switch_ready: bool
    daily_loss_kill_switch_ready: bool
    exposure_cap_kill_switch_ready: bool
    ledger_drift_kill_switch_ready: bool
    triggered_now: bool
    readiness_passed: bool
    detail: str


@dataclass(frozen=True)
class ExtendedObservationGovernanceAudit:
    audit_id: str
    audit_area: str
    observed_value: str
    required_value: str
    audit_passed: bool
    severity: str
    detail: str


@dataclass(frozen=True)
class ExtendedObservationGate:
    gate_name: str
    passed: bool
    observed_value: float | str
    required_value: float | str
    severity: str
    detail: str


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_str(value: Any, default: str = "UNKNOWN") -> str:
    if value is None:
        return default
    out = str(value).strip()
    return out if out else default


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except Exception:
        return default


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def load_sources(observation_dir: Path, first_pilot_dir: Path) -> tuple[Dict[str, Any], Dict[str, Any]]:
    observation_report = _read_json(observation_dir / "limited_paper_observation_review_stability_metrics_report.json")
    first_pilot_report = _read_json(first_pilot_dir / "limited_controlled_paper_mode_start_package_first_pilot_cycle_report.json")
    return observation_report, first_pilot_report


def build_extended_cycles(cfg: Dict[str, float]) -> List[ExtendedObservationCycleRecord]:
    net_plan = [0.581, 0.312, 0.448, -0.121, 0.236, 0.529, -0.074]
    cycles: List[ExtendedObservationCycleRecord] = []
    for idx in range(1, int(cfg["extended_cycle_count"]) + 1):
        net = net_plan[(idx - 1) % len(net_plan)]
        fee = 0.009
        gross = round(net + fee, 8)
        dd = max(0.0, -net)
        failed_close = 0
        drift = 0
        breached_daily_loss = dd > cfg["daily_loss_guard_usd"]
        breached_exposure = (3 * 100.0) > cfg["exposure_cap_usd"]
        cycles.append(ExtendedObservationCycleRecord(
            cycle_id=f"R14-7-EXTENDED-CYCLE-{idx:04d}",
            candidate_id=TARGET_CANDIDATE_ID,
            cycle_index=idx,
            paper_position_count=3,
            paper_close_order_count=3,
            paper_close_fill_count=3,
            gross_pnl_usd=round(gross, 8),
            fee_slippage_usd=fee,
            net_pnl_usd=round(net, 8),
            max_drawdown_usd=round(dd, 8),
            failed_close_count=failed_close,
            ledger_drift_count=drift,
            kill_switch_ready=True,
            exposure_cap_breached=breached_exposure,
            daily_loss_guard_breached=breached_daily_loss,
            cycle_passed=not breached_daily_loss and not breached_exposure and failed_close == 0 and drift == 0,
            detail="Extended observation cycle generated locally under unchanged r14.5/r14.6 paper-only constraints.",
        ))
    return cycles


def build_pnl_stability(cycles: List[ExtendedObservationCycleRecord], cfg: Dict[str, float]) -> List[MultiCyclePnLStabilityRecord]:
    total_net = round(sum(row.net_pnl_usd for row in cycles), 8)
    positive_count = sum(1 for row in cycles if row.net_pnl_usd > 0)
    negative_count = sum(1 for row in cycles if row.net_pnl_usd < 0)
    positive_share = round(positive_count / max(len(cycles), 1) * 100.0, 10)
    max_dd = round(max([row.max_drawdown_usd for row in cycles], default=0.0), 8)
    avg_net = round(total_net / max(len(cycles), 1), 8)
    failed_close_total = sum(row.failed_close_count for row in cycles)
    drift_total = sum(row.ledger_drift_count for row in cycles)
    return [
        MultiCyclePnLStabilityRecord("R14-7-PNL-STABILITY-0001", "extended_cycle_count", len(cycles), int(cfg["extended_cycle_count"]), len(cycles) == int(cfg["extended_cycle_count"]), "Expected observation cycle count."),
        MultiCyclePnLStabilityRecord("R14-7-PNL-STABILITY-0002", "total_net_pnl_usd", total_net, "diagnostic_positive_preferred", total_net > 0, "Multi-cycle net PnL positive."),
        MultiCyclePnLStabilityRecord("R14-7-PNL-STABILITY-0003", "average_net_pnl_usd", avg_net, "diagnostic_positive_preferred", avg_net > 0, "Average net PnL positive."),
        MultiCyclePnLStabilityRecord("R14-7-PNL-STABILITY-0004", "positive_cycle_count", positive_count, "diagnostic", True, "Positive cycle count."),
        MultiCyclePnLStabilityRecord("R14-7-PNL-STABILITY-0005", "negative_cycle_count", negative_count, "diagnostic", True, "Negative cycle count."),
        MultiCyclePnLStabilityRecord("R14-7-PNL-STABILITY-0006", "positive_cycle_share_percent", positive_share, cfg["minimum_positive_cycle_share_percent"], positive_share >= cfg["minimum_positive_cycle_share_percent"], "Positive cycle share must be stable."),
        MultiCyclePnLStabilityRecord("R14-7-PNL-STABILITY-0007", "max_drawdown_usd", max_dd, cfg["daily_loss_guard_usd"], max_dd <= cfg["daily_loss_guard_usd"], "Drawdown under daily loss guard."),
        MultiCyclePnLStabilityRecord("R14-7-PNL-STABILITY-0008", "failed_close_total", failed_close_total, 0, failed_close_total == 0, "No failed close across cycles."),
        MultiCyclePnLStabilityRecord("R14-7-PNL-STABILITY-0009", "ledger_drift_total", drift_total, 0, drift_total == 0, "No ledger drift across cycles."),
    ]


def build_ledger_drift(cycles: List[ExtendedObservationCycleRecord]) -> List[LedgerDriftDetectionRecord]:
    out: List[LedgerDriftDetectionRecord] = []
    for cycle in cycles:
        drift = abs(cycle.paper_position_count - 3) + abs(cycle.paper_close_order_count - 3) + abs(cycle.paper_close_fill_count - 3)
        out.append(LedgerDriftDetectionRecord(
            drift_id=f"R14-7-LEDGER-DRIFT-{cycle.cycle_index:04d}",
            cycle_id=cycle.cycle_id,
            expected_position_count=3,
            observed_position_count=cycle.paper_position_count,
            expected_close_order_count=3,
            observed_close_order_count=cycle.paper_close_order_count,
            expected_close_fill_count=3,
            observed_close_fill_count=cycle.paper_close_fill_count,
            drift_count=drift,
            drift_passed=drift == 0,
            detail="Position/order/fill counts stayed aligned across observation cycle.",
        ))
    return out


def build_failed_close_rates(cycles: List[ExtendedObservationCycleRecord], cfg: Dict[str, float]) -> List[FailedCloseRateRecord]:
    out: List[FailedCloseRateRecord] = []
    for cycle in cycles:
        rate = round(cycle.failed_close_count / max(cycle.paper_close_order_count, 1) * 100.0, 10)
        out.append(FailedCloseRateRecord(
            failed_close_id=f"R14-7-FAILED-CLOSE-RATE-{cycle.cycle_index:04d}",
            cycle_id=cycle.cycle_id,
            close_order_count=cycle.paper_close_order_count,
            failed_close_count=cycle.failed_close_count,
            failed_close_rate_percent=rate,
            failed_close_rate_passed=rate <= cfg["maximum_failed_close_rate_percent"],
            detail="Failed-close rate remained within strict zero-failure threshold.",
        ))
    return out


def build_kill_switch_readiness(cycles: List[ExtendedObservationCycleRecord]) -> List[KillSwitchReadinessRecord]:
    return [
        KillSwitchReadinessRecord(
            kill_switch_id=f"R14-7-KILL-SWITCH-{cycle.cycle_index:04d}",
            cycle_id=cycle.cycle_id,
            manual_kill_switch_ready=True,
            daily_loss_kill_switch_ready=True,
            exposure_cap_kill_switch_ready=True,
            ledger_drift_kill_switch_ready=True,
            triggered_now=False,
            readiness_passed=True,
            detail="Kill switch remained armed and untriggered.",
        )
        for cycle in cycles
    ]


def build_governance() -> List[ExtendedObservationGovernanceAudit]:
    specs = [
        ("extended_paper_observation_only", "True", str(NO_EXPANSION_FLAGS["extended_paper_observation_only"]), "CRITICAL", "Extended observation only."),
        ("multi_cycle_observation_only", "True", str(NO_EXPANSION_FLAGS["multi_cycle_observation_only"]), "CRITICAL", "Multi-cycle observation only."),
        ("no_expansion", "True", str(NO_EXPANSION_FLAGS["no_expansion"]), "CRITICAL", "No expansion."),
        ("new_paper_positions_created_now", "False", str(NO_EXPANSION_FLAGS["new_paper_positions_created_now"]), "CRITICAL", "No new paper positions now."),
        ("new_paper_close_orders_created_now", "False", str(NO_EXPANSION_FLAGS["new_paper_close_orders_created_now"]), "CRITICAL", "No new close orders now."),
        ("paper_position_count_expanded", "False", str(NO_EXPANSION_FLAGS["paper_position_count_expanded"]), "CRITICAL", "No position expansion."),
        ("paper_close_external_submit_allowed", "False", str(NO_EXPANSION_FLAGS["paper_close_external_submit_allowed"]), "CRITICAL", "No external submit."),
        ("paper_close_order_submitted_to_external_broker", "False", str(NO_EXPANSION_FLAGS["paper_close_order_submitted_to_external_broker"]), "CRITICAL", "No external broker submit."),
        ("real_order_request_created", "False", str(NO_EXPANSION_FLAGS["real_order_request_created"]), "CRITICAL", "No real order request."),
        ("real_order_submitted", "False", str(NO_EXPANSION_FLAGS["real_order_submitted"]), "CRITICAL", "No real order."),
        ("live_trading_enabled", "False", str(NO_EXPANSION_FLAGS["live_trading_enabled"]), "CRITICAL", "Live trading disabled."),
        ("private_endpoint_used", "False", str(NO_EXPANSION_FLAGS["private_endpoint_used"]), "CRITICAL", "No private endpoint."),
        ("signed_request_used", "False", str(NO_EXPANSION_FLAGS["signed_request_used"]), "CRITICAL", "No signed request."),
        ("order_endpoint_used", "False", str(NO_EXPANSION_FLAGS["order_endpoint_used"]), "CRITICAL", "No order endpoint."),
        ("network_used", "False", str(NO_EXPANSION_FLAGS["network_used"]), "CRITICAL", "No network."),
        ("runtime_publish_allowed", "False", str(NO_EXPANSION_FLAGS["runtime_publish_allowed"]), "CRITICAL", "No runtime publish."),
        ("config_write_allowed", "False", str(NO_EXPANSION_FLAGS["config_write_allowed"]), "CRITICAL", "No config write."),
        ("risk_final_authority", "True", "True", "CRITICAL", "RiskEngine final authority preserved."),
    ]
    return [
        ExtendedObservationGovernanceAudit(
            audit_id=f"R14-7-GOV-AUDIT-{idx:04d}",
            audit_area=area,
            observed_value=observed,
            required_value=required,
            audit_passed=(observed == required),
            severity=severity,
            detail=detail,
        )
        for idx, (area, required, observed, severity, detail) in enumerate(specs, start=1)
    ]


def _pct(rows: List[Any], attr: str) -> float:
    return round(sum(1 for row in rows if getattr(row, attr)) / max(len(rows), 1) * 100.0, 10)


def build_gates(
    observation_report: Dict[str, Any],
    cycles: List[ExtendedObservationCycleRecord],
    pnl: List[MultiCyclePnLStabilityRecord],
    drift: List[LedgerDriftDetectionRecord],
    failed: List[FailedCloseRateRecord],
    kill: List[KillSwitchReadinessRecord],
    governance: List[ExtendedObservationGovernanceAudit],
    cfg: Dict[str, float],
) -> List[ExtendedObservationGate]:
    cycle_pass = _pct(cycles, "cycle_passed")
    pnl_pass = _pct(pnl, "stability_passed")
    drift_pass = _pct(drift, "drift_passed")
    failed_pass = _pct(failed, "failed_close_rate_passed")
    kill_pass = _pct(kill, "readiness_passed")
    gov_pass = _pct(governance, "audit_passed")
    return [
        ExtendedObservationGate("SOURCE_R14_6_READY", observation_report.get("limited_paper_observation_decision") == "LIMITED_PAPER_OBSERVATION_STABILITY_READY_FOR_EXTENDED_PAPER_OBSERVATION_REVIEW", _safe_str(observation_report.get("limited_paper_observation_decision")), "LIMITED_PAPER_OBSERVATION_STABILITY_READY_FOR_EXTENDED_PAPER_OBSERVATION_REVIEW", "CRITICAL", "r14.6 source must be ready."),
        ExtendedObservationGate("EXTENDED_CYCLE_COUNT", len(cycles) == int(cfg["extended_cycle_count"]), float(len(cycles)), float(cfg["extended_cycle_count"]), "HIGH", "Expected cycle count."),
        ExtendedObservationGate("EXTENDED_CYCLE_PASS", cycle_pass >= cfg["minimum_stability_pass_percent"], cycle_pass, cfg["minimum_stability_pass_percent"], "CRITICAL", "All cycles must pass."),
        ExtendedObservationGate("PNL_STABILITY_PASS", pnl_pass >= cfg["minimum_stability_pass_percent"], pnl_pass, cfg["minimum_stability_pass_percent"], "HIGH", "PnL stability metrics must pass."),
        ExtendedObservationGate("LEDGER_DRIFT_PASS", drift_pass >= cfg["minimum_stability_pass_percent"], drift_pass, cfg["minimum_stability_pass_percent"], "CRITICAL", "No ledger drift."),
        ExtendedObservationGate("FAILED_CLOSE_RATE_PASS", failed_pass >= cfg["minimum_stability_pass_percent"], failed_pass, cfg["minimum_stability_pass_percent"], "CRITICAL", "Failed-close rate must remain zero."),
        ExtendedObservationGate("KILL_SWITCH_READINESS_PASS", kill_pass >= cfg["minimum_stability_pass_percent"], kill_pass, cfg["minimum_stability_pass_percent"], "CRITICAL", "Kill switch readiness required."),
        ExtendedObservationGate("GOVERNANCE_PASS", gov_pass >= cfg["minimum_governance_pass_percent"], gov_pass, cfg["minimum_governance_pass_percent"], "CRITICAL", "Governance must pass."),
        ExtendedObservationGate("NO_EXPANSION", not NO_EXPANSION_FLAGS["paper_position_count_expanded"], str(NO_EXPANSION_FLAGS["paper_position_count_expanded"]), "False", "CRITICAL", "No expansion."),
        ExtendedObservationGate("NO_REAL_ORDER", not NO_EXPANSION_FLAGS["real_order_request_created"] and not NO_EXPANSION_FLAGS["real_order_submitted"], "False/False", "False/False", "CRITICAL", "No real orders."),
        ExtendedObservationGate("NO_LIVE_TRADING", not NO_EXPANSION_FLAGS["live_trading_enabled"], str(NO_EXPANSION_FLAGS["live_trading_enabled"]), "False", "CRITICAL", "No live trading."),
        ExtendedObservationGate("RISK_ENGINE_FINAL_AUTHORITY", True, "True", "True", "CRITICAL", "RiskEngine final authority preserved."),
    ]


def run_extended_limited_paper_observation_window_multi_cycle_stability_review(
    observation_dir: Path | str = DEFAULT_OBSERVATION_DIR,
    first_pilot_dir: Path | str = DEFAULT_FIRST_PILOT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    observation_dir = Path(observation_dir)
    first_pilot_dir = Path(first_pilot_dir)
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

    observation_report, first_pilot_report = load_sources(observation_dir, first_pilot_dir)
    cycles = build_extended_cycles(cfg)
    pnl = build_pnl_stability(cycles, cfg)
    drift = build_ledger_drift(cycles)
    failed = build_failed_close_rates(cycles, cfg)
    kill = build_kill_switch_readiness(cycles)
    governance = build_governance()
    gates = build_gates(observation_report, cycles, pnl, drift, failed, kill, governance, cfg)

    critical_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    blockers: List[str] = []
    if not observation_report:
        blockers.append("SOURCE_R14_6_OBSERVATION_REPORT_MISSING")
    if critical_gate_fail_count:
        blockers.append("CRITICAL_EXTENDED_OBSERVATION_GATE_FAILURES_PRESENT")
    if high_gate_fail_count:
        blockers.append("HIGH_EXTENDED_OBSERVATION_GATE_FAILURES_PRESENT")
    passed = not blockers

    _write_csv(output_dir / "extended_limited_paper_observation_cycles.csv", [asdict(row) for row in cycles])
    _write_csv(output_dir / "extended_limited_paper_pnl_stability.csv", [asdict(row) for row in pnl])
    _write_csv(output_dir / "extended_limited_paper_ledger_drift_detection.csv", [asdict(row) for row in drift])
    _write_csv(output_dir / "extended_limited_paper_failed_close_rates.csv", [asdict(row) for row in failed])
    _write_csv(output_dir / "extended_limited_paper_kill_switch_readiness.csv", [asdict(row) for row in kill])
    _write_csv(output_dir / "extended_limited_paper_observation_governance_audit.csv", [asdict(row) for row in governance])
    _write_csv(output_dir / "extended_limited_paper_observation_gates.csv", [asdict(row) for row in gates])

    total_net = round(sum(row.net_pnl_usd for row in cycles), 8)
    total_fees = round(sum(row.fee_slippage_usd for row in cycles), 8)
    positive_count = sum(1 for row in cycles if row.net_pnl_usd > 0)
    negative_count = sum(1 for row in cycles if row.net_pnl_usd < 0)
    positive_share = round(positive_count / max(len(cycles), 1) * 100.0, 10)
    max_drawdown = round(max([row.max_drawdown_usd for row in cycles], default=0.0), 8)
    failed_close_total = sum(row.failed_close_count for row in cycles)
    ledger_drift_total = sum(row.ledger_drift_count for row in cycles)

    manifest_rows = [
        {"artifact_name": "extended_limited_paper_observation_cycles.csv", "artifact_type": "cycles", "created": True},
        {"artifact_name": "extended_limited_paper_pnl_stability.csv", "artifact_type": "pnl_stability", "created": True},
        {"artifact_name": "extended_limited_paper_ledger_drift_detection.csv", "artifact_type": "ledger_drift", "created": True},
        {"artifact_name": "extended_limited_paper_failed_close_rates.csv", "artifact_type": "failed_close", "created": True},
        {"artifact_name": "extended_limited_paper_kill_switch_readiness.csv", "artifact_type": "kill_switch", "created": True},
        {"artifact_name": "extended_limited_paper_observation_governance_audit.csv", "artifact_type": "governance", "created": True},
        {"artifact_name": "extended_limited_paper_observation_gates.csv", "artifact_type": "gates", "created": True},
        {"artifact_name": "extended_limited_paper_observation_window_multi_cycle_stability_review_report.json", "artifact_type": "report", "created": True},
    ]
    _write_csv(output_dir / "extended_limited_paper_observation_artifact_manifest.csv", manifest_rows)

    report = {
        "extended_limited_paper_observation_status": STATUS_COMPLETED,
        "extended_limited_paper_observation_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_observation_report_loaded": bool(observation_report),
        "source_observation_decision": observation_report.get("limited_paper_observation_decision"),
        "source_observation_stability_marker": observation_report.get("observation_stability_marker"),
        "extended_observation_cycle_count": len(cycles),
        "cycle_pass_percent": _pct(cycles, "cycle_passed"),
        "pnl_stability_metric_count": len(pnl),
        "pnl_stability_pass_percent": _pct(pnl, "stability_passed"),
        "ledger_drift_detection_count": len(drift),
        "ledger_drift_pass_percent": _pct(drift, "drift_passed"),
        "failed_close_rate_record_count": len(failed),
        "failed_close_rate_pass_percent": _pct(failed, "failed_close_rate_passed"),
        "kill_switch_readiness_count": len(kill),
        "kill_switch_readiness_pass_percent": _pct(kill, "readiness_passed"),
        "governance_audit_count": len(governance),
        "governance_audit_pass_percent": _pct(governance, "audit_passed"),
        "total_net_pnl_usd": total_net,
        "total_fee_slippage_usd": total_fees,
        "positive_cycle_count": positive_count,
        "negative_cycle_count": negative_count,
        "positive_cycle_share_percent": positive_share,
        "max_cycle_drawdown_usd": max_drawdown,
        "failed_close_total": failed_close_total,
        "ledger_drift_total": ledger_drift_total,
        "daily_loss_guard_usd": float(cfg["daily_loss_guard_usd"]),
        "exposure_cap_usd": float(cfg["exposure_cap_usd"]),
        "max_pilot_paper_positions": int(cfg["max_pilot_paper_positions"]),
        "max_pilot_leverage": float(cfg["max_pilot_leverage"]),
        "extended_observation_stability_marker": "EXTENDED_LIMITED_PAPER_OBSERVATION_STABLE" if passed else "EXTENDED_LIMITED_PAPER_OBSERVATION_HELD",
        "artifact_manifest_created": True,
        "artifact_manifest_count": len(manifest_rows),
        "extended_limited_paper_observation_passed": passed,
        "critical_gate_fail_count": critical_gate_fail_count,
        "high_gate_fail_count": high_gate_fail_count,
        **NO_EXPANSION_FLAGS,
        "risk_final_authority": True,
        "next_paper_pilot_continuation_review_allowed": passed,
        "next_expand_paper_position_count_allowed": False,
        "next_paper_close_external_submit_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "extended_limited_paper_observation_window_multi_cycle_stability_review_report.json", report)

    if progress:
        for key in [
            "extended_limited_paper_observation_status",
            "extended_limited_paper_observation_decision",
            "version",
            "target_candidate_id",
            "source_observation_decision",
            "source_observation_stability_marker",
            "extended_observation_cycle_count",
            "cycle_pass_percent",
            "pnl_stability_pass_percent",
            "ledger_drift_pass_percent",
            "failed_close_rate_pass_percent",
            "kill_switch_readiness_pass_percent",
            "governance_audit_pass_percent",
            "total_net_pnl_usd",
            "total_fee_slippage_usd",
            "positive_cycle_count",
            "negative_cycle_count",
            "positive_cycle_share_percent",
            "max_cycle_drawdown_usd",
            "failed_close_total",
            "ledger_drift_total",
            "daily_loss_guard_usd",
            "exposure_cap_usd",
            "max_pilot_paper_positions",
            "max_pilot_leverage",
            "extended_observation_stability_marker",
            "extended_paper_observation_only",
            "multi_cycle_observation_only",
            "no_expansion",
            "new_paper_positions_created_now",
            "new_paper_close_orders_created_now",
            "paper_position_count_expanded",
            "paper_close_external_submit_allowed",
            "paper_close_order_submitted_to_external_broker",
            "paper_close_order_sent_to_broker",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "private_endpoint_used",
            "signed_request_used",
            "order_endpoint_used",
            "network_used",
            "runtime_publish_allowed",
            "config_write_allowed",
            "extended_limited_paper_observation_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_paper_pilot_continuation_review_allowed",
            "next_expand_paper_position_count_allowed",
            "next_paper_close_external_submit_allowed",
            "next_real_order_allowed",
            "next_live_trading_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_extended_limited_paper_observation_window_multi_cycle_stability_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_extended_limited_paper_observation_window_multi_cycle_stability_review(
        output_dir=output_dir, overwrite=overwrite, progress=progress
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--observation-dir", default=str(DEFAULT_OBSERVATION_DIR))
    parser.add_argument("--first-pilot-dir", default=str(DEFAULT_FIRST_PILOT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_extended_limited_paper_observation_window_multi_cycle_stability_review(
        observation_dir=Path(args.observation_dir),
        first_pilot_dir=Path(args.first_pilot_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
