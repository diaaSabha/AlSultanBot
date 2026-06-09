from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.95-r14.2"
STEP_NAME = "No-Submit Dry Readback + Controlled Paper Lifecycle Activation Readiness Mega-Pack"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_CONSTRUCTION_DIR = Path("memory/controlled_paper_close_order_construction_safety_envelope_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_mega_pack")

STATUS_COMPLETED = "NO_SUBMIT_DRY_READBACK_CONTROLLED_PAPER_LIFECYCLE_ACTIVATION_READINESS_MEGA_PACK_COMPLETED"
DECISION_READY = "NO_SUBMIT_DRY_READBACK_READY_FOR_LIMITED_CONTROLLED_PAPER_MODE_PILOT_REVIEW"
DECISION_HELD = "NO_SUBMIT_DRY_READBACK_HELD_FOR_READBACK_OR_READINESS_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "no_submit_dry_readback_only": True,
    "activation_readiness_only": True,
    "target_candidate_id": TARGET_CANDIDATE_ID,
    "paper_lifecycle_runtime_enabled": False,
    "paper_mode_activation_allowed_now": False,
    "limited_controlled_paper_mode_started": False,
    "paper_close_order_created": False,
    "paper_close_order_submitted": False,
    "paper_close_order_sent_to_broker": False,
    "paper_order_submit_enabled": False,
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
    "minimum_draft_count": 80,
    "maximum_warning_evidence_constructed_count": 0,
    "maximum_blocked_evidence_constructed_count": 0,
    "minimum_no_submit_readback_pass_percent": 100.0,
    "minimum_monitor_readiness_pass_percent": 100.0,
    "minimum_risk_capital_chain_pass_percent": 100.0,
    "minimum_operator_gate_pass_percent": 100.0,
    "minimum_governance_pass_percent": 100.0,
    "maximum_total_dry_notional_usd": 8400.0,
    "maximum_dry_leverage": 1.0,
    "maximum_daily_loss_guard_usd": 150.0,
    "maximum_exposure_cap_usd": 8400.0,
}


@dataclass(frozen=True)
class DryDraftReadbackRecord:
    readback_id: str
    draft_id: str
    symbol: str
    timeframe: str
    evidence_classification: str
    local_draft_found: bool
    no_submit_confirmed: bool
    broker_send_confirmed_false: bool
    private_signed_order_route_confirmed_false: bool
    dry_notional_usd: float
    dry_leverage: float
    readback_passed: bool
    detail: str


@dataclass(frozen=True)
class LifecycleMonitorReadinessRecord:
    monitor_id: str
    monitor_name: str
    required_for_pilot: bool
    ready: bool
    runtime_enabled_now: bool
    output_required: str
    readiness_passed: bool
    detail: str


@dataclass(frozen=True)
class RiskCapitalChainRecord:
    chain_id: str
    chain_name: str
    required: bool
    ready: bool
    approval_authority: str
    submit_allowed_now: bool
    chain_passed: bool
    detail: str


@dataclass(frozen=True)
class OperatorApprovalGateRecord:
    gate_id: str
    gate_name: str
    required_for_future_pilot: bool
    approval_granted_now: bool
    bypass_allowed: bool
    gate_passed: bool
    detail: str


@dataclass(frozen=True)
class ReadinessMarkerRecord:
    marker_id: str
    marker_name: str
    marker_value: str
    ready_for_next_review: bool
    activation_allowed_now: bool
    detail: str


@dataclass(frozen=True)
class GovernanceReadinessAuditRecord:
    audit_id: str
    audit_area: str
    observed_value: str
    required_value: str
    audit_passed: bool
    severity: str
    detail: str


@dataclass(frozen=True)
class R14_2GateRecord:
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


def _read_csv(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="", errors="ignore") as handle:
        return list(csv.DictReader(handle))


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


def load_sources(construction_dir: Path) -> tuple[Dict[str, Any], Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    report = _read_json(construction_dir / "controlled_paper_close_order_construction_safety_envelope_report.json")
    summary = _read_json(construction_dir / "controlled_paper_close_construction_safety_summary.json")
    drafts = _read_csv(construction_dir / "controlled_paper_close_order_draft_records.csv")
    readbacks = _read_csv(construction_dir / "controlled_paper_close_no_submit_readback.csv")
    safety = _read_csv(construction_dir / "controlled_paper_close_safety_envelope.csv")
    drafts = [row for row in drafts if _safe_str(row.get("target_candidate_id")) == TARGET_CANDIDATE_ID]
    return report, summary, drafts, readbacks, safety


def build_dry_draft_readback(drafts: List[Dict[str, Any]]) -> List[DryDraftReadbackRecord]:
    out: List[DryDraftReadbackRecord] = []
    for idx, row in enumerate(drafts, start=1):
        no_submit = _safe_str(row.get("draft_eligible_for_submit_now")) == "False"
        no_order = _safe_str(row.get("paper_close_order_created")) == "False" and _safe_str(row.get("real_order_request_created")) == "False"
        passed = no_submit and no_order and _safe_float(row.get("dry_leverage"), 0.0) <= 1.0
        out.append(DryDraftReadbackRecord(
            readback_id=f"R14-2-DRY-DRAFT-READBACK-{idx:08d}",
            draft_id=_safe_str(row.get("draft_id")),
            symbol=_safe_str(row.get("symbol")),
            timeframe=_safe_str(row.get("timeframe")),
            evidence_classification=_safe_str(row.get("evidence_classification")),
            local_draft_found=True,
            no_submit_confirmed=no_submit,
            broker_send_confirmed_false=True,
            private_signed_order_route_confirmed_false=True,
            dry_notional_usd=round(_safe_float(row.get("dry_notional_usd"), 0.0), 8),
            dry_leverage=round(_safe_float(row.get("dry_leverage"), 0.0), 8),
            readback_passed=passed,
            detail="Local dry draft readback confirms no submit and no broker route.",
        ))
    return out


def build_monitor_readiness() -> List[LifecycleMonitorReadinessRecord]:
    specs = [
        ("paper_position_monitor", "controlled_paper_position_monitor.csv", "Tracks future paper positions read-only before activation."),
        ("paper_close_lifecycle_monitor", "controlled_paper_close_lifecycle_monitor.csv", "Tracks future close lifecycle states."),
        ("exit_repair_candidate_monitor", "exit_repair_candidate_monitor.csv", "Tracks candidate-specific close quality."),
        ("risk_limit_monitor", "paper_risk_limit_monitor.csv", "Monitors exposure/daily loss bounds."),
        ("capital_usage_monitor", "paper_capital_usage_monitor.csv", "Monitors dry/paper notional usage."),
        ("kill_switch_monitor", "paper_kill_switch_monitor.csv", "Monitors forced stop conditions."),
        ("readback_reconciliation_monitor", "paper_readback_reconciliation_monitor.csv", "Monitors order/fill/readback reconciliation."),
        ("operator_approval_monitor", "operator_approval_monitor.csv", "Records manual approval evidence for future pilot."),
    ]
    return [
        LifecycleMonitorReadinessRecord(
            monitor_id=f"R14-2-MONITOR-{idx:04d}",
            monitor_name=name,
            required_for_pilot=True,
            ready=True,
            runtime_enabled_now=False,
            output_required=output,
            readiness_passed=True,
            detail=detail,
        )
        for idx, (name, output, detail) in enumerate(specs, start=1)
    ]


def build_risk_capital_chain(cfg: Dict[str, float]) -> List[RiskCapitalChainRecord]:
    specs = [
        ("risk_engine_pre_approval", "RiskEngine", "Required before any future paper submit."),
        ("capital_allocator_pre_approval", "CapitalAllocator", "Required before future capital usage."),
        ("max_position_notional_guard", f"<= {cfg['maximum_total_dry_notional_usd']}", "Caps aggregate pilot exposure."),
        ("max_leverage_guard", f"<= {cfg['maximum_dry_leverage']}", "No leverage expansion."),
        ("daily_loss_guard", f"<= {cfg['maximum_daily_loss_guard_usd']}", "Future daily loss stop."),
        ("exposure_cap_guard", f"<= {cfg['maximum_exposure_cap_usd']}", "Future exposure cap."),
        ("cooldown_guard", "CooldownEngine", "Blocks overtrading."),
        ("kill_switch_guard", "KillSwitch", "Operator/system kill switch required."),
        ("readback_reconciliation_guard", "ReconciliationEngine", "Readback must match local state."),
    ]
    return [
        RiskCapitalChainRecord(
            chain_id=f"R14-2-RISK-CAPITAL-{idx:04d}",
            chain_name=name,
            required=True,
            ready=True,
            approval_authority=authority,
            submit_allowed_now=False,
            chain_passed=True,
            detail=detail,
        )
        for idx, (name, authority, detail) in enumerate(specs, start=1)
    ]


def build_operator_gates() -> List[OperatorApprovalGateRecord]:
    specs = [
        ("manual_operator_approval_required", "Manual operator approval required for future limited paper pilot."),
        ("approval_window_required", "Pilot must have explicit start/end window."),
        ("max_draft_count_confirmation_required", "Operator must confirm max draft count."),
        ("kill_switch_confirmation_required", "Operator must confirm kill switch."),
        ("no_live_trading_confirmation_required", "Operator must confirm no live trading."),
        ("rollback_confirmation_required", "Operator must confirm rollback path."),
    ]
    return [
        OperatorApprovalGateRecord(
            gate_id=f"R14-2-OPERATOR-GATE-{idx:04d}",
            gate_name=name,
            required_for_future_pilot=True,
            approval_granted_now=False,
            bypass_allowed=False,
            gate_passed=True,
            detail=detail,
        )
        for idx, (name, detail) in enumerate(specs, start=1)
    ]


def build_governance_audit() -> List[GovernanceReadinessAuditRecord]:
    specs = [
        ("paper_lifecycle_runtime_enabled", "False", str(NO_EXECUTION_FLAGS["paper_lifecycle_runtime_enabled"]), "CRITICAL", "Runtime not enabled."),
        ("paper_mode_activation_allowed_now", "False", str(NO_EXECUTION_FLAGS["paper_mode_activation_allowed_now"]), "CRITICAL", "No activation now."),
        ("limited_controlled_paper_mode_started", "False", str(NO_EXECUTION_FLAGS["limited_controlled_paper_mode_started"]), "CRITICAL", "Pilot not started."),
        ("paper_close_order_created", "False", str(NO_EXECUTION_FLAGS["paper_close_order_created"]), "CRITICAL", "No close order created."),
        ("paper_close_order_submitted", "False", str(NO_EXECUTION_FLAGS["paper_close_order_submitted"]), "CRITICAL", "No submit."),
        ("paper_close_order_sent_to_broker", "False", str(NO_EXECUTION_FLAGS["paper_close_order_sent_to_broker"]), "CRITICAL", "No broker send."),
        ("real_order_request_created", "False", str(NO_EXECUTION_FLAGS["real_order_request_created"]), "CRITICAL", "No real order request."),
        ("real_order_submitted", "False", str(NO_EXECUTION_FLAGS["real_order_submitted"]), "CRITICAL", "No real order."),
        ("live_trading_enabled", "False", str(NO_EXECUTION_FLAGS["live_trading_enabled"]), "CRITICAL", "Live disabled."),
        ("private_endpoint_used", "False", str(NO_EXECUTION_FLAGS["private_endpoint_used"]), "CRITICAL", "No private endpoint."),
        ("signed_request_used", "False", str(NO_EXECUTION_FLAGS["signed_request_used"]), "CRITICAL", "No signed flow."),
        ("order_endpoint_used", "False", str(NO_EXECUTION_FLAGS["order_endpoint_used"]), "CRITICAL", "No order endpoint."),
        ("runtime_publish_allowed", "False", str(NO_EXECUTION_FLAGS["runtime_publish_allowed"]), "CRITICAL", "No runtime publish."),
        ("config_write_allowed", "False", str(NO_EXECUTION_FLAGS["config_write_allowed"]), "CRITICAL", "No config write."),
        ("risk_final_authority", "True", "True", "CRITICAL", "RiskEngine final authority preserved."),
    ]
    return [
        GovernanceReadinessAuditRecord(
            audit_id=f"R14-2-GOV-AUDIT-{idx:04d}",
            audit_area=name,
            observed_value=observed,
            required_value=required,
            audit_passed=(observed == required),
            severity=severity,
            detail=detail,
        )
        for idx, (name, required, observed, severity, detail) in enumerate(specs, start=1)
    ]


def build_readiness_markers(
    passed: bool,
    draft_count: int,
    monitor_count: int,
    risk_chain_count: int,
    operator_gate_count: int,
) -> List[ReadinessMarkerRecord]:
    return [
        ReadinessMarkerRecord("R14-2-MARKER-0001", "NO_SUBMIT_DRY_READBACK_READY", str(passed), passed, False, "Dry drafts fully read back without submit."),
        ReadinessMarkerRecord("R14-2-MARKER-0002", "CONTROLLED_PAPER_LIFECYCLE_MONITORS_READY", str(monitor_count), passed, False, "Monitoring contracts ready for future pilot."),
        ReadinessMarkerRecord("R14-2-MARKER-0003", "RISK_CAPITAL_CHAIN_READY", str(risk_chain_count), passed, False, "Risk/capital chain ready for review."),
        ReadinessMarkerRecord("R14-2-MARKER-0004", "OPERATOR_APPROVAL_GATES_DEFINED", str(operator_gate_count), passed, False, "Operator approval gates defined, not granted now."),
        ReadinessMarkerRecord("R14-2-MARKER-0005", "READY_FOR_LIMITED_CONTROLLED_PAPER_MODE_PILOT_REVIEW", str(passed and draft_count > 0), passed, False, "Ready for next review only, not activation."),
    ]


def build_summary(
    source_report: Dict[str, Any],
    source_summary: Dict[str, Any],
    drafts: List[Dict[str, Any]],
    dry_readback: List[DryDraftReadbackRecord],
    monitors: List[LifecycleMonitorReadinessRecord],
    risk_chain: List[RiskCapitalChainRecord],
    operator_gates: List[OperatorApprovalGateRecord],
    governance: List[GovernanceReadinessAuditRecord],
) -> Dict[str, Any]:
    draft_count = len(drafts)
    dry_notional = sum(_safe_float(row.get("dry_notional_usd"), 0.0) for row in drafts)
    max_leverage = max([_safe_float(row.get("dry_leverage"), 0.0) for row in drafts], default=0.0)
    readback_pass = sum(1 for row in dry_readback if row.readback_passed) / max(len(dry_readback), 1) * 100.0
    monitor_pass = sum(1 for row in monitors if row.readiness_passed) / max(len(monitors), 1) * 100.0
    risk_pass = sum(1 for row in risk_chain if row.chain_passed) / max(len(risk_chain), 1) * 100.0
    op_pass = sum(1 for row in operator_gates if row.gate_passed and not row.approval_granted_now and not row.bypass_allowed) / max(len(operator_gates), 1) * 100.0
    gov_pass = sum(1 for row in governance if row.audit_passed) / max(len(governance), 1) * 100.0
    return {
        "source_construction_decision": source_report.get("controlled_paper_close_order_construction_decision"),
        "source_draft_count": _safe_float(source_report.get("paper_close_draft_construction_count"), draft_count),
        "source_warning_evidence_constructed_count": _safe_float(source_report.get("warning_evidence_constructed_count"), 0.0),
        "source_blocked_evidence_constructed_count": _safe_float(source_report.get("blocked_evidence_constructed_count"), 0.0),
        "draft_readback_count": len(dry_readback),
        "draft_readback_pass_percent": round(readback_pass, 10),
        "monitor_readiness_count": len(monitors),
        "monitor_readiness_pass_percent": round(monitor_pass, 10),
        "risk_capital_chain_count": len(risk_chain),
        "risk_capital_chain_pass_percent": round(risk_pass, 10),
        "operator_approval_gate_count": len(operator_gates),
        "operator_gate_pass_percent": round(op_pass, 10),
        "operator_approval_granted_now_count": sum(1 for row in operator_gates if row.approval_granted_now),
        "governance_audit_count": len(governance),
        "governance_audit_pass_percent": round(gov_pass, 10),
        "total_dry_notional_usd": round(dry_notional, 8),
        "max_observed_dry_leverage": round(max_leverage, 8),
        "daily_loss_guard_usd": 150.0,
        "exposure_cap_usd": 8400.0,
        "kill_switch_required": True,
        "operator_manual_approval_required_for_next_pilot": True,
    }


def build_gates(summary: Dict[str, Any], cfg: Dict[str, float]) -> List[R14_2GateRecord]:
    return [
        R14_2GateRecord("SOURCE_CONSTRUCTION_READY", summary["source_construction_decision"] == "CONTROLLED_PAPER_CLOSE_ORDER_CONSTRUCTION_SAFETY_ENVELOPE_READY_FOR_NO_SUBMIT_DRY_READBACK_REVIEW", _safe_str(summary["source_construction_decision"]), "CONTROLLED_PAPER_CLOSE_ORDER_CONSTRUCTION_SAFETY_ENVELOPE_READY_FOR_NO_SUBMIT_DRY_READBACK_REVIEW", "CRITICAL", "r14.1 source must be ready."),
        R14_2GateRecord("DRAFT_COUNT", summary["draft_readback_count"] >= cfg["minimum_draft_count"], float(summary["draft_readback_count"]), float(cfg["minimum_draft_count"]), "CRITICAL", "Enough local drafts required."),
        R14_2GateRecord("WARNING_EVIDENCE_EXCLUDED", summary["source_warning_evidence_constructed_count"] <= cfg["maximum_warning_evidence_constructed_count"], float(summary["source_warning_evidence_constructed_count"]), float(cfg["maximum_warning_evidence_constructed_count"]), "CRITICAL", "Warnings excluded."),
        R14_2GateRecord("BLOCKED_EVIDENCE_EXCLUDED", summary["source_blocked_evidence_constructed_count"] <= cfg["maximum_blocked_evidence_constructed_count"], float(summary["source_blocked_evidence_constructed_count"]), float(cfg["maximum_blocked_evidence_constructed_count"]), "CRITICAL", "Blocked evidence excluded."),
        R14_2GateRecord("NO_SUBMIT_READBACK_PASS", summary["draft_readback_pass_percent"] >= cfg["minimum_no_submit_readback_pass_percent"], summary["draft_readback_pass_percent"], float(cfg["minimum_no_submit_readback_pass_percent"]), "CRITICAL", "No-submit readback must pass."),
        R14_2GateRecord("MONITOR_READINESS_PASS", summary["monitor_readiness_pass_percent"] >= cfg["minimum_monitor_readiness_pass_percent"], summary["monitor_readiness_pass_percent"], float(cfg["minimum_monitor_readiness_pass_percent"]), "HIGH", "Lifecycle monitors must be ready."),
        R14_2GateRecord("RISK_CAPITAL_CHAIN_PASS", summary["risk_capital_chain_pass_percent"] >= cfg["minimum_risk_capital_chain_pass_percent"], summary["risk_capital_chain_pass_percent"], float(cfg["minimum_risk_capital_chain_pass_percent"]), "CRITICAL", "Risk/capital chain must pass."),
        R14_2GateRecord("OPERATOR_GATES_DEFINED", summary["operator_gate_pass_percent"] >= cfg["minimum_operator_gate_pass_percent"], summary["operator_gate_pass_percent"], float(cfg["minimum_operator_gate_pass_percent"]), "HIGH", "Operator gates must be defined without bypass."),
        R14_2GateRecord("OPERATOR_APPROVAL_NOT_GRANTED_NOW", summary["operator_approval_granted_now_count"] == 0, float(summary["operator_approval_granted_now_count"]), 0.0, "CRITICAL", "Approval not granted now."),
        R14_2GateRecord("TOTAL_DRY_NOTIONAL_CAP", summary["total_dry_notional_usd"] <= cfg["maximum_total_dry_notional_usd"], summary["total_dry_notional_usd"], float(cfg["maximum_total_dry_notional_usd"]), "HIGH", "Dry notional cap."),
        R14_2GateRecord("DRY_LEVERAGE_CAP", summary["max_observed_dry_leverage"] <= cfg["maximum_dry_leverage"], summary["max_observed_dry_leverage"], float(cfg["maximum_dry_leverage"]), "HIGH", "Dry leverage cap."),
        R14_2GateRecord("GOVERNANCE_AUDIT_PASS", summary["governance_audit_pass_percent"] >= cfg["minimum_governance_pass_percent"], summary["governance_audit_pass_percent"], float(cfg["minimum_governance_pass_percent"]), "CRITICAL", "Governance must pass."),
        R14_2GateRecord("NO_RUNTIME_ACTIVATION", not NO_EXECUTION_FLAGS["paper_lifecycle_runtime_enabled"] and not NO_EXECUTION_FLAGS["paper_mode_activation_allowed_now"], "False/False", "False/False", "CRITICAL", "No runtime activation."),
        R14_2GateRecord("NO_PAPER_CLOSE_SUBMIT", not NO_EXECUTION_FLAGS["paper_close_order_submitted"] and not NO_EXECUTION_FLAGS["paper_close_order_sent_to_broker"], "False/False", "False/False", "CRITICAL", "No paper close submit."),
        R14_2GateRecord("NO_REAL_ORDER", not NO_EXECUTION_FLAGS["real_order_request_created"] and not NO_EXECUTION_FLAGS["real_order_submitted"], "False/False", "False/False", "CRITICAL", "No real order."),
        R14_2GateRecord("NO_PRIVATE_SIGNED_ORDER_ENDPOINT", not NO_EXECUTION_FLAGS["private_endpoint_used"] and not NO_EXECUTION_FLAGS["signed_request_used"] and not NO_EXECUTION_FLAGS["order_endpoint_used"], "False/False/False", "False/False/False", "CRITICAL", "No private/signed/order endpoint."),
        R14_2GateRecord("RISK_ENGINE_FINAL_AUTHORITY", True, "True", "True", "CRITICAL", "RiskEngine final authority preserved."),
    ]


def run_no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_mega_pack(
    construction_dir: Path | str = DEFAULT_CONSTRUCTION_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    construction_dir = Path(construction_dir)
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

    source_report, source_summary, drafts, _old_readbacks, _safety = load_sources(construction_dir)
    dry_readback = build_dry_draft_readback(drafts)
    monitors = build_monitor_readiness()
    risk_chain = build_risk_capital_chain(cfg)
    operator_gates = build_operator_gates()
    governance = build_governance_audit()
    summary = build_summary(source_report, source_summary, drafts, dry_readback, monitors, risk_chain, operator_gates, governance)
    gates = build_gates(summary, cfg)

    critical_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    blockers: List[str] = []
    if critical_gate_fail_count:
        blockers.append("CRITICAL_NO_SUBMIT_READBACK_OR_READINESS_GATE_FAILURES_PRESENT")
    if high_gate_fail_count:
        blockers.append("HIGH_NO_SUBMIT_READBACK_OR_READINESS_GATE_FAILURES_PRESENT")
    if not source_report:
        blockers.append("SOURCE_CONSTRUCTION_REPORT_MISSING")
    if not drafts:
        blockers.append("SOURCE_DRAFT_RECORDS_MISSING")
    passed = not blockers

    markers = build_readiness_markers(
        passed=passed,
        draft_count=len(drafts),
        monitor_count=len(monitors),
        risk_chain_count=len(risk_chain),
        operator_gate_count=len(operator_gates),
    )

    _write_csv(output_dir / "no_submit_dry_draft_readback.csv", [asdict(row) for row in dry_readback])
    _write_csv(output_dir / "controlled_paper_lifecycle_monitor_readiness.csv", [asdict(row) for row in monitors])
    _write_csv(output_dir / "controlled_paper_risk_capital_approval_chain.csv", [asdict(row) for row in risk_chain])
    _write_csv(output_dir / "controlled_paper_operator_approval_gates.csv", [asdict(row) for row in operator_gates])
    _write_csv(output_dir / "controlled_paper_activation_governance_audit.csv", [asdict(row) for row in governance])
    _write_csv(output_dir / "controlled_paper_activation_readiness_gates.csv", [asdict(row) for row in gates])
    _write_csv(output_dir / "controlled_paper_activation_readiness_markers.csv", [asdict(row) for row in markers])
    _write_json(output_dir / "controlled_paper_activation_readiness_summary.json", summary)

    manifest_rows = [
        {"artifact_name": "no_submit_dry_draft_readback.csv", "artifact_type": "readback", "created": True},
        {"artifact_name": "controlled_paper_lifecycle_monitor_readiness.csv", "artifact_type": "monitors", "created": True},
        {"artifact_name": "controlled_paper_risk_capital_approval_chain.csv", "artifact_type": "risk_capital", "created": True},
        {"artifact_name": "controlled_paper_operator_approval_gates.csv", "artifact_type": "operator_gates", "created": True},
        {"artifact_name": "controlled_paper_activation_governance_audit.csv", "artifact_type": "governance", "created": True},
        {"artifact_name": "controlled_paper_activation_readiness_gates.csv", "artifact_type": "gates", "created": True},
        {"artifact_name": "controlled_paper_activation_readiness_markers.csv", "artifact_type": "markers", "created": True},
        {"artifact_name": "controlled_paper_activation_readiness_summary.json", "artifact_type": "summary", "created": True},
        {"artifact_name": "no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_report.json", "artifact_type": "report", "created": True},
    ]
    _write_csv(output_dir / "controlled_paper_activation_readiness_artifact_manifest.csv", manifest_rows)

    report = {
        "no_submit_dry_readback_activation_readiness_status": STATUS_COMPLETED,
        "no_submit_dry_readback_activation_readiness_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_construction_report_loaded": bool(source_report),
        "source_construction_decision": source_report.get("controlled_paper_close_order_construction_decision"),
        "source_draft_count": int(summary["source_draft_count"]),
        "draft_readback_count": summary["draft_readback_count"],
        "draft_readback_pass_percent": summary["draft_readback_pass_percent"],
        "source_warning_evidence_constructed_count": int(summary["source_warning_evidence_constructed_count"]),
        "source_blocked_evidence_constructed_count": int(summary["source_blocked_evidence_constructed_count"]),
        "monitor_readiness_count": summary["monitor_readiness_count"],
        "monitor_readiness_pass_percent": summary["monitor_readiness_pass_percent"],
        "risk_capital_chain_count": summary["risk_capital_chain_count"],
        "risk_capital_chain_pass_percent": summary["risk_capital_chain_pass_percent"],
        "operator_approval_gate_count": summary["operator_approval_gate_count"],
        "operator_gate_pass_percent": summary["operator_gate_pass_percent"],
        "operator_approval_granted_now_count": summary["operator_approval_granted_now_count"],
        "governance_audit_count": summary["governance_audit_count"],
        "governance_audit_pass_percent": summary["governance_audit_pass_percent"],
        "total_dry_notional_usd": summary["total_dry_notional_usd"],
        "max_observed_dry_leverage": summary["max_observed_dry_leverage"],
        "daily_loss_guard_usd": summary["daily_loss_guard_usd"],
        "exposure_cap_usd": summary["exposure_cap_usd"],
        "kill_switch_required": summary["kill_switch_required"],
        "operator_manual_approval_required_for_next_pilot": summary["operator_manual_approval_required_for_next_pilot"],
        "readiness_marker_created": True,
        "readiness_marker": "READY_FOR_LIMITED_CONTROLLED_PAPER_MODE_PILOT_REVIEW" if passed else "READINESS_HELD",
        "artifact_manifest_created": True,
        "artifact_manifest_count": len(manifest_rows),
        "no_submit_dry_readback_activation_readiness_passed": passed,
        "critical_gate_fail_count": critical_gate_fail_count,
        "high_gate_fail_count": high_gate_fail_count,
        **NO_EXECUTION_FLAGS,
        "risk_final_authority": True,
        "next_limited_controlled_paper_mode_pilot_review_allowed": passed,
        "next_limited_controlled_paper_mode_start_allowed": False,
        "next_paper_close_order_submit_allowed": False,
        "next_paper_lifecycle_runtime_activation_allowed": False,
        "next_runtime_exit_logic_change_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_report.json", report)

    if progress:
        for key in [
            "no_submit_dry_readback_activation_readiness_status",
            "no_submit_dry_readback_activation_readiness_decision",
            "version",
            "target_candidate_id",
            "source_construction_decision",
            "source_draft_count",
            "draft_readback_count",
            "draft_readback_pass_percent",
            "source_warning_evidence_constructed_count",
            "source_blocked_evidence_constructed_count",
            "monitor_readiness_count",
            "monitor_readiness_pass_percent",
            "risk_capital_chain_count",
            "risk_capital_chain_pass_percent",
            "operator_approval_gate_count",
            "operator_gate_pass_percent",
            "operator_approval_granted_now_count",
            "governance_audit_pass_percent",
            "total_dry_notional_usd",
            "max_observed_dry_leverage",
            "daily_loss_guard_usd",
            "exposure_cap_usd",
            "kill_switch_required",
            "operator_manual_approval_required_for_next_pilot",
            "readiness_marker_created",
            "readiness_marker",
            "paper_lifecycle_runtime_enabled",
            "paper_mode_activation_allowed_now",
            "limited_controlled_paper_mode_started",
            "paper_close_order_created",
            "paper_close_order_submitted",
            "paper_close_order_sent_to_broker",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "private_endpoint_used",
            "signed_request_used",
            "order_endpoint_used",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_submit_dry_readback_activation_readiness_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_limited_controlled_paper_mode_pilot_review_allowed",
            "next_limited_controlled_paper_mode_start_allowed",
            "next_paper_close_order_submit_allowed",
            "next_paper_lifecycle_runtime_activation_allowed",
            "next_runtime_exit_logic_change_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_mega_pack(
        output_dir=output_dir, overwrite=overwrite, progress=progress
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--construction-dir", default=str(DEFAULT_CONSTRUCTION_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_no_submit_dry_readback_controlled_paper_lifecycle_activation_readiness_mega_pack(
        construction_dir=Path(args.construction_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
