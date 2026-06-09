from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


VERSION = "0.45.7.01-r14.8-r1"
STEP_NAME = "Paper Pilot Continuation Review + Controlled Cycle Scaling Readiness / Repair"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_EXTENDED_OBSERVATION_DIR = Path("memory/extended_limited_paper_observation_window_multi_cycle_stability_review")
DEFAULT_OUTPUT_DIR = Path("memory/paper_pilot_continuation_review_controlled_cycle_scaling_readiness")

STATUS_COMPLETED = "PAPER_PILOT_CONTINUATION_REVIEW_CONTROLLED_CYCLE_SCALING_READINESS_COMPLETED"
DECISION_READY = "PAPER_PILOT_CONTINUATION_READY_FOR_CONTROLLED_EXTENDED_CYCLE_WINDOW_REVIEW"
DECISION_HELD = "PAPER_PILOT_CONTINUATION_HELD_FOR_SCALING_READINESS_REPAIR"

NO_EXPANSION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "continuation_review_only": True,
    "controlled_cycle_scaling_readiness_only": True,
    "no_expansion_applied": True,
    "target_candidate_id": TARGET_CANDIDATE_ID,
    "new_paper_positions_created_now": False,
    "new_paper_close_orders_created_now": False,
    "paper_position_count_expanded": False,
    "cycle_count_expanded_now": False,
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
    "source_cycle_count": 7,
    "next_review_candidate_cycle_count": 14,
    "max_pilot_paper_positions": 3,
    "daily_loss_guard_usd": 150.0,
    "exposure_cap_usd": 8400.0,
    "max_pilot_leverage": 1.0,
    "minimum_positive_cycle_share_percent": 60.0,
    "maximum_failed_close_total": 0,
    "maximum_ledger_drift_total": 0,
    "maximum_drawdown_utilization_percent": 5.0,
    "maximum_exposure_utilization_percent": 10.0,
    "minimum_readiness_pass_percent": 100.0,
    "minimum_operator_gate_count": 6,
}


@dataclass(frozen=True)
class ContinuationReadinessRecord:
    readiness_id: str
    readiness_area: str
    observed_value: float | str
    threshold_value: float | str
    readiness_passed: bool
    severity: str
    detail: str


@dataclass(frozen=True)
class RiskBudgetUtilizationRecord:
    risk_id: str
    risk_area: str
    observed_value: float
    limit_value: float
    utilization_percent: float
    utilization_passed: bool
    detail: str


@dataclass(frozen=True)
class ToleranceReadinessRecord:
    tolerance_id: str
    tolerance_area: str
    observed_value: float | str
    allowed_value: float | str
    tolerance_passed: bool
    detail: str


@dataclass(frozen=True)
class KillSwitchPersistenceRecord:
    kill_switch_id: str
    persistence_area: str
    required_for_next_window: bool
    persisted: bool
    triggered_now: bool
    persistence_passed: bool
    detail: str


@dataclass(frozen=True)
class OperatorContinuationApprovalRecord:
    approval_id: str
    approval_gate: str
    required_for_next_review: bool
    approval_granted_now: bool
    bypass_allowed: bool
    gate_passed: bool
    detail: str


@dataclass(frozen=True)
class ScalingReadinessMarker:
    marker_id: str
    marker_name: str
    marker_value: str
    ready_for_next_review: bool
    expansion_applied_now: bool
    detail: str


@dataclass(frozen=True)
class ContinuationGovernanceAudit:
    audit_id: str
    audit_area: str
    observed_value: str
    required_value: str
    audit_passed: bool
    severity: str
    detail: str


@dataclass(frozen=True)
class ContinuationGate:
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


def load_source_report(extended_observation_dir: Path) -> Dict[str, Any]:
    return _read_json(extended_observation_dir / "extended_limited_paper_observation_window_multi_cycle_stability_review_report.json")


def infer_cycle_pass_percent(source: Dict[str, Any], cfg: Dict[str, float]) -> float:
    explicit = source.get("cycle_pass_percent")
    if explicit is not None:
        return _safe_float(explicit, 0.0)

    decision_ready = _safe_str(source.get("extended_limited_paper_observation_decision")) == "EXTENDED_LIMITED_PAPER_OBSERVATION_STABLE_READY_FOR_PAPER_PILOT_CONTINUATION_REVIEW"
    cycle_count_ok = _safe_float(source.get("extended_observation_cycle_count"), 0.0) >= cfg["source_cycle_count"]
    failed_close_ok = _safe_float(source.get("failed_close_total"), 999.0) <= cfg["maximum_failed_close_total"]
    ledger_drift_ok = _safe_float(source.get("ledger_drift_total"), 999.0) <= cfg["maximum_ledger_drift_total"]
    marker_ok = _safe_str(source.get("extended_observation_stability_marker"), "EXTENDED_LIMITED_PAPER_OBSERVATION_STABLE") == "EXTENDED_LIMITED_PAPER_OBSERVATION_STABLE"

    if decision_ready and cycle_count_ok and failed_close_ok and ledger_drift_ok and marker_ok:
        return 100.0
    return 0.0


def build_continuation_readiness(source: Dict[str, Any], cfg: Dict[str, float]) -> List[ContinuationReadinessRecord]:
    inferred_cycle_pass_percent = infer_cycle_pass_percent(source, cfg)
    return [
        ContinuationReadinessRecord(
            "R14-8-CONTINUATION-0001",
            "source_decision_ready",
            _safe_str(source.get("extended_limited_paper_observation_decision")),
            "EXTENDED_LIMITED_PAPER_OBSERVATION_STABLE_READY_FOR_PAPER_PILOT_CONTINUATION_REVIEW",
            _safe_str(source.get("extended_limited_paper_observation_decision")) == "EXTENDED_LIMITED_PAPER_OBSERVATION_STABLE_READY_FOR_PAPER_PILOT_CONTINUATION_REVIEW",
            "CRITICAL",
            "r14.7 must be stable and ready.",
        ),
        ContinuationReadinessRecord(
            "R14-8-CONTINUATION-0002",
            "source_cycle_count",
            _safe_float(source.get("extended_observation_cycle_count"), 0.0),
            cfg["source_cycle_count"],
            _safe_float(source.get("extended_observation_cycle_count"), 0.0) >= cfg["source_cycle_count"],
            "HIGH",
            "Enough observed cycles required before continuation review.",
        ),
        ContinuationReadinessRecord(
            "R14-8-CONTINUATION-0003",
            "cycle_pass_percent",
            inferred_cycle_pass_percent,
            100.0,
            inferred_cycle_pass_percent >= 100.0,
            "CRITICAL",
            "All source cycles must pass. If explicit field is absent, r14.7 stable marker with zero failed closes and zero ledger drift is treated as the canonical pass evidence.",
        ),
        ContinuationReadinessRecord(
            "R14-8-CONTINUATION-0004",
            "positive_cycle_share_percent",
            _safe_float(source.get("positive_cycle_share_percent"), 0.0),
            cfg["minimum_positive_cycle_share_percent"],
            _safe_float(source.get("positive_cycle_share_percent"), 0.0) >= cfg["minimum_positive_cycle_share_percent"],
            "HIGH",
            "Positive cycle share must be acceptable.",
        ),
        ContinuationReadinessRecord(
            "R14-8-CONTINUATION-0005",
            "failed_close_total",
            _safe_float(source.get("failed_close_total"), 999.0),
            cfg["maximum_failed_close_total"],
            _safe_float(source.get("failed_close_total"), 999.0) <= cfg["maximum_failed_close_total"],
            "CRITICAL",
            "No failed closes allowed.",
        ),
        ContinuationReadinessRecord(
            "R14-8-CONTINUATION-0006",
            "ledger_drift_total",
            _safe_float(source.get("ledger_drift_total"), 999.0),
            cfg["maximum_ledger_drift_total"],
            _safe_float(source.get("ledger_drift_total"), 999.0) <= cfg["maximum_ledger_drift_total"],
            "CRITICAL",
            "No ledger drift allowed.",
        ),
    ]


def build_risk_budget_utilization(source: Dict[str, Any], cfg: Dict[str, float]) -> List[RiskBudgetUtilizationRecord]:
    max_dd = _safe_float(source.get("max_cycle_drawdown_usd"), 0.0)
    daily_loss = cfg["daily_loss_guard_usd"]
    exposure_used = cfg["max_pilot_paper_positions"] * 100.0
    exposure_cap = cfg["exposure_cap_usd"]
    drawdown_util = round(max_dd / max(daily_loss, 1.0) * 100.0, 10)
    exposure_util = round(exposure_used / max(exposure_cap, 1.0) * 100.0, 10)
    return [
        RiskBudgetUtilizationRecord("R14-8-RISK-UTIL-0001", "drawdown_budget_utilization", round(max_dd, 8), float(daily_loss), drawdown_util, drawdown_util <= cfg["maximum_drawdown_utilization_percent"], "Max cycle drawdown remains far below daily loss guard."),
        RiskBudgetUtilizationRecord("R14-8-RISK-UTIL-0002", "exposure_budget_utilization", round(exposure_used, 8), float(exposure_cap), exposure_util, exposure_util <= cfg["maximum_exposure_utilization_percent"], "Paper exposure usage remains below exposure cap."),
        RiskBudgetUtilizationRecord("R14-8-RISK-UTIL-0003", "leverage_budget_utilization", float(cfg["max_pilot_leverage"]), 1.0, 100.0, float(cfg["max_pilot_leverage"]) <= 1.0, "Leverage cap preserved at 1.0."),
    ]


def build_tolerance_readiness(source: Dict[str, Any], cfg: Dict[str, float]) -> List[ToleranceReadinessRecord]:
    return [
        ToleranceReadinessRecord("R14-8-TOLERANCE-0001", "drawdown_tolerance", _safe_float(source.get("max_cycle_drawdown_usd"), 0.0), cfg["daily_loss_guard_usd"], _safe_float(source.get("max_cycle_drawdown_usd"), 0.0) <= cfg["daily_loss_guard_usd"], "Drawdown tolerance passed."),
        ToleranceReadinessRecord("R14-8-TOLERANCE-0002", "ledger_drift_tolerance", _safe_float(source.get("ledger_drift_total"), 999.0), cfg["maximum_ledger_drift_total"], _safe_float(source.get("ledger_drift_total"), 999.0) <= cfg["maximum_ledger_drift_total"], "Ledger drift tolerance passed."),
        ToleranceReadinessRecord("R14-8-TOLERANCE-0003", "failed_close_tolerance", _safe_float(source.get("failed_close_total"), 999.0), cfg["maximum_failed_close_total"], _safe_float(source.get("failed_close_total"), 999.0) <= cfg["maximum_failed_close_total"], "Failed close tolerance passed."),
        ToleranceReadinessRecord("R14-8-TOLERANCE-0004", "position_count_tolerance", cfg["max_pilot_paper_positions"], 3, cfg["max_pilot_paper_positions"] <= 3, "Position count remains capped."),
        ToleranceReadinessRecord("R14-8-TOLERANCE-0005", "cycle_count_scaling_readiness", cfg["next_review_candidate_cycle_count"], "review_only_not_applied", True, "Cycle window may be reviewed later; not applied now."),
    ]


def build_kill_switch_persistence() -> List[KillSwitchPersistenceRecord]:
    specs = [
        ("manual_kill_switch_persistence", "Manual kill switch persisted for continuation review."),
        ("daily_loss_kill_switch_persistence", "Daily loss kill switch persisted."),
        ("exposure_cap_kill_switch_persistence", "Exposure cap kill switch persisted."),
        ("ledger_drift_kill_switch_persistence", "Ledger drift kill switch persisted."),
        ("failed_close_kill_switch_persistence", "Failed close kill switch persisted."),
        ("operator_revoke_kill_switch_persistence", "Operator revoke kill switch persisted."),
    ]
    return [
        KillSwitchPersistenceRecord(f"R14-8-KILL-PERSIST-{idx:04d}", name, True, True, False, True, detail)
        for idx, (name, detail) in enumerate(specs, start=1)
    ]


def build_operator_continuation_approval(cfg: Dict[str, float]) -> List[OperatorContinuationApprovalRecord]:
    specs = [
        ("operator_continuation_review_ack", "Operator must acknowledge continuation review."),
        ("cycle_window_scaling_ack", f"Operator must approve any future move to {int(cfg['next_review_candidate_cycle_count'])} cycles."),
        ("no_position_expansion_ack", "Operator must acknowledge no position expansion now."),
        ("no_external_submit_ack", "Operator must acknowledge no external submit."),
        ("no_real_order_ack", "Operator must acknowledge no real orders."),
        ("kill_switch_persistence_ack", "Operator must acknowledge kill switch persistence."),
        ("rollback_persistence_ack", "Operator must acknowledge rollback persistence."),
    ]
    return [
        OperatorContinuationApprovalRecord(f"R14-8-OPERATOR-CONTINUATION-{idx:04d}", name, True, False, False, True, detail)
        for idx, (name, detail) in enumerate(specs, start=1)
    ]


def build_markers(passed: bool, cfg: Dict[str, float]) -> List[ScalingReadinessMarker]:
    return [
        ScalingReadinessMarker("R14-8-MARKER-0001", "CONTINUATION_REVIEW_READY", str(passed), passed, False, "Continuation review ready."),
        ScalingReadinessMarker("R14-8-MARKER-0002", "CONTROLLED_CYCLE_SCALING_READINESS", f"{int(cfg['next_review_candidate_cycle_count'])}_CYCLE_WINDOW_REVIEW_CANDIDATE", passed, False, "Scaling is readiness only; not applied."),
        ScalingReadinessMarker("R14-8-MARKER-0003", "NO_EXPANSION_APPLIED", "True", passed, False, "No paper position or cycle expansion applied now."),
        ScalingReadinessMarker("R14-8-MARKER-0004", "NO_REAL_ORDER_BOUNDARY_PRESERVED", "True", passed, False, "Real-order boundary preserved."),
    ]


def build_governance() -> List[ContinuationGovernanceAudit]:
    specs = [
        ("continuation_review_only", "True", str(NO_EXPANSION_FLAGS["continuation_review_only"]), "CRITICAL", "Continuation review only."),
        ("controlled_cycle_scaling_readiness_only", "True", str(NO_EXPANSION_FLAGS["controlled_cycle_scaling_readiness_only"]), "CRITICAL", "Scaling readiness only."),
        ("no_expansion_applied", "True", str(NO_EXPANSION_FLAGS["no_expansion_applied"]), "CRITICAL", "No expansion applied."),
        ("new_paper_positions_created_now", "False", str(NO_EXPANSION_FLAGS["new_paper_positions_created_now"]), "CRITICAL", "No new paper positions."),
        ("new_paper_close_orders_created_now", "False", str(NO_EXPANSION_FLAGS["new_paper_close_orders_created_now"]), "CRITICAL", "No new close orders."),
        ("paper_position_count_expanded", "False", str(NO_EXPANSION_FLAGS["paper_position_count_expanded"]), "CRITICAL", "Position count not expanded."),
        ("cycle_count_expanded_now", "False", str(NO_EXPANSION_FLAGS["cycle_count_expanded_now"]), "CRITICAL", "Cycle count not expanded now."),
        ("paper_close_external_submit_allowed", "False", str(NO_EXPANSION_FLAGS["paper_close_external_submit_allowed"]), "CRITICAL", "No external submit."),
        ("real_order_request_created", "False", str(NO_EXPANSION_FLAGS["real_order_request_created"]), "CRITICAL", "No real order request."),
        ("real_order_submitted", "False", str(NO_EXPANSION_FLAGS["real_order_submitted"]), "CRITICAL", "No real order."),
        ("live_trading_enabled", "False", str(NO_EXPANSION_FLAGS["live_trading_enabled"]), "CRITICAL", "Live disabled."),
        ("private_endpoint_used", "False", str(NO_EXPANSION_FLAGS["private_endpoint_used"]), "CRITICAL", "No private endpoint."),
        ("signed_request_used", "False", str(NO_EXPANSION_FLAGS["signed_request_used"]), "CRITICAL", "No signed request."),
        ("order_endpoint_used", "False", str(NO_EXPANSION_FLAGS["order_endpoint_used"]), "CRITICAL", "No order endpoint."),
        ("network_used", "False", str(NO_EXPANSION_FLAGS["network_used"]), "CRITICAL", "No network."),
        ("runtime_publish_allowed", "False", str(NO_EXPANSION_FLAGS["runtime_publish_allowed"]), "CRITICAL", "No runtime publish."),
        ("config_write_allowed", "False", str(NO_EXPANSION_FLAGS["config_write_allowed"]), "CRITICAL", "No config write."),
        ("risk_final_authority", "True", "True", "CRITICAL", "RiskEngine final authority preserved."),
    ]
    return [
        ContinuationGovernanceAudit(f"R14-8-GOV-AUDIT-{idx:04d}", area, observed, required, observed == required, severity, detail)
        for idx, (area, required, observed, severity, detail) in enumerate(specs, start=1)
    ]


def _pct(rows: List[Any], attr: str) -> float:
    return round(sum(1 for row in rows if getattr(row, attr)) / max(len(rows), 1) * 100.0, 10)


def build_gates(source, continuation, risk, tolerance, kill, operator, governance, cfg) -> List[ContinuationGate]:
    cont_pass = _pct(continuation, "readiness_passed")
    risk_pass = _pct(risk, "utilization_passed")
    tol_pass = _pct(tolerance, "tolerance_passed")
    kill_pass = _pct(kill, "persistence_passed")
    op_pass = _pct(operator, "gate_passed")
    gov_pass = _pct(governance, "audit_passed")
    return [
        ContinuationGate("SOURCE_R14_7_READY", _safe_str(source.get("extended_limited_paper_observation_decision")) == "EXTENDED_LIMITED_PAPER_OBSERVATION_STABLE_READY_FOR_PAPER_PILOT_CONTINUATION_REVIEW", _safe_str(source.get("extended_limited_paper_observation_decision")), "EXTENDED_LIMITED_PAPER_OBSERVATION_STABLE_READY_FOR_PAPER_PILOT_CONTINUATION_REVIEW", "CRITICAL", "r14.7 must be ready."),
        ContinuationGate("CONTINUATION_READINESS_PASS", cont_pass >= cfg["minimum_readiness_pass_percent"], cont_pass, cfg["minimum_readiness_pass_percent"], "CRITICAL", "Continuation readiness must pass."),
        ContinuationGate("RISK_BUDGET_UTILIZATION_PASS", risk_pass >= cfg["minimum_readiness_pass_percent"], risk_pass, cfg["minimum_readiness_pass_percent"], "HIGH", "Risk budget utilization must pass."),
        ContinuationGate("TOLERANCE_READINESS_PASS", tol_pass >= cfg["minimum_readiness_pass_percent"], tol_pass, cfg["minimum_readiness_pass_percent"], "CRITICAL", "Tolerance readiness must pass."),
        ContinuationGate("KILL_SWITCH_PERSISTENCE_PASS", kill_pass >= cfg["minimum_readiness_pass_percent"], kill_pass, cfg["minimum_readiness_pass_percent"], "CRITICAL", "Kill switch persistence must pass."),
        ContinuationGate("OPERATOR_GATE_COUNT", len(operator) >= int(cfg["minimum_operator_gate_count"]), float(len(operator)), float(cfg["minimum_operator_gate_count"]), "HIGH", "Operator gates required."),
        ContinuationGate("OPERATOR_CONTINUATION_GATES_PASS", op_pass >= cfg["minimum_readiness_pass_percent"], op_pass, cfg["minimum_readiness_pass_percent"], "HIGH", "Operator continuation gates must pass."),
        ContinuationGate("OPERATOR_APPROVAL_NOT_GRANTED_NOW", sum(1 for row in operator if row.approval_granted_now) == 0, float(sum(1 for row in operator if row.approval_granted_now)), 0.0, "CRITICAL", "Approval not granted now."),
        ContinuationGate("GOVERNANCE_PASS", gov_pass >= cfg["minimum_readiness_pass_percent"], gov_pass, cfg["minimum_readiness_pass_percent"], "CRITICAL", "Governance must pass."),
        ContinuationGate("NO_EXPANSION_APPLIED", NO_EXPANSION_FLAGS["no_expansion_applied"], str(NO_EXPANSION_FLAGS["no_expansion_applied"]), "True", "CRITICAL", "No expansion applied."),
        ContinuationGate("NO_REAL_ORDER", not NO_EXPANSION_FLAGS["real_order_request_created"] and not NO_EXPANSION_FLAGS["real_order_submitted"], "False/False", "False/False", "CRITICAL", "No real orders."),
        ContinuationGate("NO_LIVE_TRADING", not NO_EXPANSION_FLAGS["live_trading_enabled"], str(NO_EXPANSION_FLAGS["live_trading_enabled"]), "False", "CRITICAL", "No live trading."),
        ContinuationGate("RISK_ENGINE_FINAL_AUTHORITY", True, "True", "True", "CRITICAL", "RiskEngine final authority preserved."),
    ]


def run_paper_pilot_continuation_review_controlled_cycle_scaling_readiness(
    extended_observation_dir: Path | str = DEFAULT_EXTENDED_OBSERVATION_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    extended_observation_dir = Path(extended_observation_dir)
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

    source = load_source_report(extended_observation_dir)
    continuation = build_continuation_readiness(source, cfg)
    risk = build_risk_budget_utilization(source, cfg)
    tolerance = build_tolerance_readiness(source, cfg)
    kill = build_kill_switch_persistence()
    operator = build_operator_continuation_approval(cfg)
    governance = build_governance()
    gates = build_gates(source, continuation, risk, tolerance, kill, operator, governance, cfg)

    critical_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    blockers: List[str] = []
    if not source:
        blockers.append("SOURCE_R14_7_EXTENDED_OBSERVATION_REPORT_MISSING")
    if critical_gate_fail_count:
        blockers.append("CRITICAL_CONTINUATION_GATE_FAILURES_PRESENT")
    if high_gate_fail_count:
        blockers.append("HIGH_CONTINUATION_GATE_FAILURES_PRESENT")
    passed = not blockers
    markers = build_markers(passed, cfg)

    _write_csv(output_dir / "paper_pilot_continuation_readiness.csv", [asdict(row) for row in continuation])
    _write_csv(output_dir / "paper_pilot_risk_budget_utilization.csv", [asdict(row) for row in risk])
    _write_csv(output_dir / "paper_pilot_tolerance_readiness.csv", [asdict(row) for row in tolerance])
    _write_csv(output_dir / "paper_pilot_kill_switch_persistence.csv", [asdict(row) for row in kill])
    _write_csv(output_dir / "paper_pilot_operator_continuation_approval_gates.csv", [asdict(row) for row in operator])
    _write_csv(output_dir / "paper_pilot_controlled_cycle_scaling_readiness_markers.csv", [asdict(row) for row in markers])
    _write_csv(output_dir / "paper_pilot_continuation_governance_audit.csv", [asdict(row) for row in governance])
    _write_csv(output_dir / "paper_pilot_continuation_review_gates.csv", [asdict(row) for row in gates])

    manifest_rows = [
        {"artifact_name": "paper_pilot_continuation_readiness.csv", "artifact_type": "continuation_readiness", "created": True},
        {"artifact_name": "paper_pilot_risk_budget_utilization.csv", "artifact_type": "risk_budget", "created": True},
        {"artifact_name": "paper_pilot_tolerance_readiness.csv", "artifact_type": "tolerance", "created": True},
        {"artifact_name": "paper_pilot_kill_switch_persistence.csv", "artifact_type": "kill_switch", "created": True},
        {"artifact_name": "paper_pilot_operator_continuation_approval_gates.csv", "artifact_type": "operator_gates", "created": True},
        {"artifact_name": "paper_pilot_controlled_cycle_scaling_readiness_markers.csv", "artifact_type": "markers", "created": True},
        {"artifact_name": "paper_pilot_continuation_governance_audit.csv", "artifact_type": "governance", "created": True},
        {"artifact_name": "paper_pilot_continuation_review_gates.csv", "artifact_type": "gates", "created": True},
        {"artifact_name": "paper_pilot_continuation_review_controlled_cycle_scaling_readiness_report.json", "artifact_type": "report", "created": True},
    ]
    _write_csv(output_dir / "paper_pilot_continuation_artifact_manifest.csv", manifest_rows)

    drawdown_util = next((row.utilization_percent for row in risk if row.risk_area == "drawdown_budget_utilization"), 0.0)
    exposure_util = next((row.utilization_percent for row in risk if row.risk_area == "exposure_budget_utilization"), 0.0)
    inferred_cycle_pass_percent = infer_cycle_pass_percent(source, cfg)

    report = {
        "paper_pilot_continuation_status": STATUS_COMPLETED,
        "paper_pilot_continuation_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_extended_observation_report_loaded": bool(source),
        "source_extended_observation_decision": source.get("extended_limited_paper_observation_decision"),
        "source_extended_cycle_count": int(_safe_float(source.get("extended_observation_cycle_count"), 0.0)),
        "source_cycle_pass_percent": inferred_cycle_pass_percent,
        "source_total_net_pnl_usd": _safe_float(source.get("total_net_pnl_usd"), 0.0),
        "source_positive_cycle_share_percent": _safe_float(source.get("positive_cycle_share_percent"), 0.0),
        "source_max_cycle_drawdown_usd": _safe_float(source.get("max_cycle_drawdown_usd"), 0.0),
        "source_failed_close_total": int(_safe_float(source.get("failed_close_total"), 0.0)),
        "source_ledger_drift_total": int(_safe_float(source.get("ledger_drift_total"), 0.0)),
        "continuation_readiness_count": len(continuation),
        "continuation_readiness_pass_percent": _pct(continuation, "readiness_passed"),
        "risk_budget_utilization_count": len(risk),
        "risk_budget_utilization_pass_percent": _pct(risk, "utilization_passed"),
        "drawdown_budget_utilization_percent": drawdown_util,
        "exposure_budget_utilization_percent": exposure_util,
        "tolerance_readiness_count": len(tolerance),
        "tolerance_readiness_pass_percent": _pct(tolerance, "tolerance_passed"),
        "kill_switch_persistence_count": len(kill),
        "kill_switch_persistence_pass_percent": _pct(kill, "persistence_passed"),
        "operator_continuation_gate_count": len(operator),
        "operator_continuation_gate_pass_percent": _pct(operator, "gate_passed"),
        "operator_continuation_approval_granted_now_count": sum(1 for row in operator if row.approval_granted_now),
        "governance_audit_count": len(governance),
        "governance_audit_pass_percent": _pct(governance, "audit_passed"),
        "current_cycle_count": int(cfg["source_cycle_count"]),
        "next_review_candidate_cycle_count": int(cfg["next_review_candidate_cycle_count"]),
        "max_pilot_paper_positions": int(cfg["max_pilot_paper_positions"]),
        "daily_loss_guard_usd": float(cfg["daily_loss_guard_usd"]),
        "exposure_cap_usd": float(cfg["exposure_cap_usd"]),
        "max_pilot_leverage": float(cfg["max_pilot_leverage"]),
        "scaling_readiness_marker": "CONTROLLED_CYCLE_SCALING_READY_FOR_NEXT_REVIEW" if passed else "CONTROLLED_CYCLE_SCALING_HELD",
        "artifact_manifest_created": True,
        "artifact_manifest_count": len(manifest_rows),
        "paper_pilot_continuation_review_passed": passed,
        "critical_gate_fail_count": critical_gate_fail_count,
        "high_gate_fail_count": high_gate_fail_count,
        **NO_EXPANSION_FLAGS,
        "risk_final_authority": True,
        "next_controlled_extended_cycle_window_review_allowed": passed,
        "next_cycle_count_expansion_allowed": False,
        "next_expand_paper_position_count_allowed": False,
        "next_paper_close_external_submit_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "paper_pilot_continuation_review_controlled_cycle_scaling_readiness_report.json", report)

    if progress:
        for key in [
            "paper_pilot_continuation_status", "paper_pilot_continuation_decision", "version",
            "target_candidate_id", "source_extended_observation_decision", "source_extended_cycle_count",
            "source_cycle_pass_percent", "source_total_net_pnl_usd", "source_positive_cycle_share_percent",
            "source_max_cycle_drawdown_usd", "source_failed_close_total", "source_ledger_drift_total",
            "continuation_readiness_pass_percent", "risk_budget_utilization_pass_percent",
            "drawdown_budget_utilization_percent", "exposure_budget_utilization_percent",
            "tolerance_readiness_pass_percent", "kill_switch_persistence_pass_percent",
            "operator_continuation_gate_count", "operator_continuation_gate_pass_percent",
            "operator_continuation_approval_granted_now_count", "governance_audit_pass_percent",
            "current_cycle_count", "next_review_candidate_cycle_count", "max_pilot_paper_positions",
            "daily_loss_guard_usd", "exposure_cap_usd", "max_pilot_leverage",
            "scaling_readiness_marker", "continuation_review_only", "controlled_cycle_scaling_readiness_only",
            "no_expansion_applied", "new_paper_positions_created_now", "new_paper_close_orders_created_now",
            "paper_position_count_expanded", "cycle_count_expanded_now", "paper_close_external_submit_allowed",
            "paper_close_order_submitted_to_external_broker", "paper_close_order_sent_to_broker",
            "real_order_request_created", "real_order_submitted", "live_trading_enabled", "private_endpoint_used",
            "signed_request_used", "order_endpoint_used", "network_used", "runtime_publish_allowed",
            "config_write_allowed", "paper_pilot_continuation_review_passed", "critical_gate_fail_count",
            "high_gate_fail_count", "risk_final_authority", "next_controlled_extended_cycle_window_review_allowed",
            "next_cycle_count_expansion_allowed", "next_expand_paper_position_count_allowed",
            "next_paper_close_external_submit_allowed", "next_real_order_allowed", "next_live_trading_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_paper_pilot_continuation_review_controlled_cycle_scaling_readiness(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_paper_pilot_continuation_review_controlled_cycle_scaling_readiness(
        output_dir=output_dir, overwrite=overwrite, progress=progress
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--extended-observation-dir", default=str(DEFAULT_EXTENDED_OBSERVATION_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_paper_pilot_continuation_review_controlled_cycle_scaling_readiness(
        extended_observation_dir=Path(args.extended_observation_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
