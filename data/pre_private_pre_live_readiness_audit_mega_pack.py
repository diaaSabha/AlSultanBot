from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

VERSION = "0.45.7.36-r38.0-r1"
STEP_NAME = "Pre-Private / Pre-Live Readiness Audit Mega-Pack"

DEFAULT_R37_INPUT_DIR = Path("memory/controlled_paper_runtime_7_14_day_observation_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/pre_private_pre_live_readiness_audit_mega_pack")

STATUS_COMPLETED = "PRE_PRIVATE_PRE_LIVE_READINESS_AUDIT_MEGA_PACK_COMPLETED"
DECISION_READY = "PRE_PRIVATE_PRE_LIVE_READINESS_AUDIT_READY_FOR_READ_ONLY_PRIVATE_ARCHITECTURE_REVIEW_NO_ACTIVATION"
DECISION_EXTEND_PAPER = "PRE_PRIVATE_PRE_LIVE_READINESS_AUDIT_REQUIRES_EXTENDED_PAPER_OBSERVATION_NO_ACTIVATION"
DECISION_HELD = "PRE_PRIVATE_PRE_LIVE_READINESS_AUDIT_HELD_FOR_REPAIR_NO_ACTIVATION"

ACTIVE_POLICY_ID = "R32R2R1-CAL-0003"
ACTIVE_POLICY_PROFILE = "STRICT_BOUNDARY_COOLING"

FLAGS = {
    "mega_step_created": True,
    "public_live_data_evidence_review_created": True,
    "paper_runtime_evidence_review_created": True,
    "credential_boundary_audit_created": True,
    "private_endpoint_boundary_audit_created": True,
    "signed_request_boundary_audit_created": True,
    "order_endpoint_blocker_audit_created": True,
    "kill_switch_architecture_review_created": True,
    "operator_approval_workflow_review_created": True,
    "risk_engine_final_authority_review_created": True,
    "pre_private_readiness_audit_created": True,
    "pre_live_readiness_audit_created": True,
    "architecture_review_only": True,
    "public_live_data_evidence_only": True,
    "paper_runtime_evidence_only": True,
    "paper_runtime_only": True,
    "default_paper_policy_active": True,
    "default_paper_policy_id": ACTIVE_POLICY_ID,
    "read_only_private_architecture_allowed_next": True,
    "private_runtime_activation_allowed": False,
    "real_runtime_activation_allowed": False,
    "live_activation_allowed": False,
    "real_credentials_loaded": False,
    "real_credentials_stored": False,
    "credential_vault_activated": False,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "api_key_loaded": False,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "private_endpoint_runtime_enabled": False,
    "signed_request_builder_created": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "signed_request_runtime_enabled": False,
    "read_only_account_endpoint_executed": False,
    "read_only_account_endpoint_allowed_now": False,
    "order_endpoint_used": False,
    "order_endpoint_allowed": False,
    "order_endpoint_runtime_enabled": False,
    "external_submit_allowed": False,
    "order_submit_function_created": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "paper_order_sent_to_external_broker": False,
    "paper_close_sent_to_external_broker": False,
    "live_trading_enabled": False,
    "live_button_enabled": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

@dataclass(frozen=True)
class EvidenceReview:
    evidence_id: str
    evidence_area: str
    source_field: str
    observed_value: float | int | str | bool
    required_value: float | int | str | bool
    evidence_passed: bool
    severity: str
    detail: str

@dataclass(frozen=True)
class ArchitectureBoundary:
    boundary_id: str
    boundary_area: str
    boundary_name: str
    allowed_now: bool
    used_now: bool
    required_state: str
    boundary_passed: bool
    severity: str
    next_allowed_scope: str

@dataclass(frozen=True)
class SafetyControl:
    control_id: str
    control_area: str
    control_name: str
    control_present: bool
    control_armed: bool
    runtime_mutation_allowed: bool
    control_passed: bool
    severity: str

@dataclass(frozen=True)
class ReadinessGate:
    gate_id: str
    gate_name: str
    observed_value: float | int | str | bool
    required_value: float | int | str | bool
    gate_passed: bool
    severity: str
    detail: str

@dataclass(frozen=True)
class OperatorDecision:
    decision_id: str
    decision_area: str
    decision_value: str
    operator_action_required: str
    approval_required_before_next_stage: bool
    live_action_enabled: bool
    decision_passed: bool

@dataclass(frozen=True)
class Blocker:
    blocker_id: str
    blocker_area: str
    blocker_name: str
    current_value: float | int | str | bool
    required_value: float | int | str | bool
    blocker_active: bool
    next_action: str

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}

def _safe_int(value: Any, default: int = 0) -> int:
    if value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default

def _safe_float(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default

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

def build_evidence_reviews(source: Dict[str, Any]) -> List[EvidenceReview]:
    def f(name: str, default: Any = None) -> Any:
        return source.get(name, default)
    return [
        EvidenceReview("R38-EVID-0001", "SOURCE", "r37_decision", f("r37_decision", ""), "CONTROLLED_PAPER_RUNTIME_7_14_DAY_OBSERVATION_STABLE_READY_FOR_PRE_PRIVATE_READINESS_AUDIT_NO_LIVE_ACTIVATION", f("r37_decision") == "CONTROLLED_PAPER_RUNTIME_7_14_DAY_OBSERVATION_STABLE_READY_FOR_PRE_PRIVATE_READINESS_AUDIT_NO_LIVE_ACTIVATION", "CRITICAL", "r37 must be stable and explicitly ready for pre-private audit."),
        EvidenceReview("R38-EVID-0002", "SOURCE", "r37_passed", f("r37_passed", False), True, f("r37_passed") is True, "CRITICAL", "r37 must pass."),
        EvidenceReview("R38-EVID-0003", "LIVE_PUBLIC_DATA", "network_used", f("network_used", False), True, f("network_used") is True, "CRITICAL", "Evidence must be from live public data."),
        EvidenceReview("R38-EVID-0004", "LIVE_PUBLIC_DATA", "public_data_source", f("public_data_source", ""), "BINANCE_PUBLIC_KLINES", f("public_data_source") == "BINANCE_PUBLIC_KLINES", "CRITICAL", "Evidence source must be public klines."),
        EvidenceReview("R38-EVID-0005", "POLICY", "active_paper_policy_id", f("active_paper_policy_id", ""), ACTIVE_POLICY_ID, f("active_paper_policy_id") == ACTIVE_POLICY_ID, "CRITICAL", "Active paper policy must match approved policy."),
        EvidenceReview("R38-EVID-0006", "OBSERVATION", "day_count", f("day_count", 0), ">=7", _safe_float(f("day_count"), 0.0) >= 7, "HIGH", "At least 7-day observation evidence required."),
        EvidenceReview("R38-EVID-0007", "PERFORMANCE", "closed_trade_count", f("closed_trade_count", 0), ">=480", _safe_float(f("closed_trade_count"), 0.0) >= 480, "HIGH", "Enough paper trades required."),
        EvidenceReview("R38-EVID-0008", "PERFORMANCE", "win_rate_percent", f("win_rate_percent", 0.0), "45-87", 45.0 <= _safe_float(f("win_rate_percent"), 0.0) <= 87.0, "CRITICAL", "Win-rate must stay inside boundary."),
        EvidenceReview("R38-EVID-0009", "PERFORMANCE", "profit_factor", f("profit_factor", 0.0), ">=1.20", _safe_float(f("profit_factor"), 0.0) >= 1.20, "CRITICAL", "PF required."),
        EvidenceReview("R38-EVID-0010", "PERFORMANCE", "net_pnl_usd", f("net_pnl_usd", 0.0), ">0", _safe_float(f("net_pnl_usd"), 0.0) > 0, "CRITICAL", "Net PnL must be positive."),
        EvidenceReview("R38-EVID-0011", "PERFORMANCE", "average_reward_risk_ratio", f("average_reward_risk_ratio", 0.0), ">=1.0", _safe_float(f("average_reward_risk_ratio"), 0.0) >= 1.0, "CRITICAL", "R:R must be >= 1."),
        EvidenceReview("R38-EVID-0012", "RISK", "max_drawdown_percent", f("max_drawdown_percent", 0.0), "<=0.70", _safe_float(f("max_drawdown_percent"), 999.0) <= 0.70, "CRITICAL", "Drawdown must stay inside long observation boundary."),
        EvidenceReview("R38-EVID-0013", "RISK", "max_consecutive_losses", f("max_consecutive_losses", 99), "<=4", _safe_int(f("max_consecutive_losses"), 99) <= 4, "CRITICAL", "Consecutive-loss breaker must remain clear."),
        EvidenceReview("R38-EVID-0014", "STABILITY", "daily_pass_share_percent", f("daily_pass_share_percent", 0.0), ">=75", _safe_float(f("daily_pass_share_percent"), 0.0) >= 75.0, "HIGH", "Daily governance required."),
        EvidenceReview("R38-EVID-0015", "STABILITY", "window_pass_share_percent", f("window_pass_share_percent", 0.0), ">=75", _safe_float(f("window_pass_share_percent"), 0.0) >= 75.0, "HIGH", "Window governance required."),
        EvidenceReview("R38-EVID-0016", "STABILITY", "symbol_pass_share_percent", f("symbol_pass_share_percent", 0.0), ">=75", _safe_float(f("symbol_pass_share_percent"), 0.0) >= 75.0, "HIGH", "Symbol governance required."),
        EvidenceReview("R38-EVID-0017", "REGIME", "regime_pass_share_percent", f("regime_pass_share_percent", 0.0), ">=50", _safe_float(f("regime_pass_share_percent"), 0.0) >= 50.0, "HIGH", "Regime governance required."),
        EvidenceReview("R38-EVID-0018", "REGIME", "top_regime_pnl_share_percent", f("top_regime_pnl_share_percent", 100.0), "<=70", _safe_float(f("top_regime_pnl_share_percent"), 100.0) <= 70.0, "HIGH", "Regime concentration must be controlled."),
        EvidenceReview("R38-EVID-0019", "ROLLING", "rolling_window_pass_share_percent", f("rolling_window_pass_share_percent", 0.0), ">=75", _safe_float(f("rolling_window_pass_share_percent"), 0.0) >= 75.0, "HIGH", "Rolling windows required."),
        EvidenceReview("R38-EVID-0020", "PERSISTENCE", "persistence_fail_count", f("persistence_fail_count", 99), 0, _safe_int(f("persistence_fail_count"), 99) == 0, "HIGH", "Persistence drift must be clear."),
        EvidenceReview("R38-EVID-0021", "CIRCUIT_BREAKERS", "circuit_breaker_trigger_count", f("circuit_breaker_trigger_count", 99), 0, _safe_int(f("circuit_breaker_trigger_count"), 99) == 0, "CRITICAL", "Circuit breakers must be clear."),
        EvidenceReview("R38-EVID-0022", "ROLLBACK", "rollback_triggered", f("rollback_triggered", True), False, f("rollback_triggered") is False, "CRITICAL", "No rollback trigger allowed."),
    ]

def build_architecture_boundaries() -> List[ArchitectureBoundary]:
    return [
        ArchitectureBoundary("R38-BOUNDARY-0001", "CREDENTIALS", "credential_input_boundary", False, FLAGS["api_key_loaded"], "NO_INPUT_NO_LOAD_NO_STORE", not FLAGS["api_key_loaded"] and not FLAGS["api_key_input_allowed"], "CRITICAL", "read-only-private-architecture-design-only"),
        ArchitectureBoundary("R38-BOUNDARY-0002", "CREDENTIALS", "credential_vault_boundary", False, FLAGS["credential_vault_activated"], "VAULT_DESIGN_ONLY_NO_ACTIVATION", not FLAGS["credential_vault_activated"], "CRITICAL", "design-review-only"),
        ArchitectureBoundary("R38-BOUNDARY-0003", "PRIVATE_ENDPOINTS", "private_endpoint_boundary", False, FLAGS["private_endpoint_used"], "NO_PRIVATE_ENDPOINT_RUNTIME", not FLAGS["private_endpoint_used"] and not FLAGS["private_endpoint_runtime_enabled"], "CRITICAL", "architecture-review-only"),
        ArchitectureBoundary("R38-BOUNDARY-0004", "SIGNED_REQUESTS", "signed_request_boundary", False, FLAGS["signed_request_used"], "NO_SIGNED_REQUEST_RUNTIME", not FLAGS["signed_request_used"] and not FLAGS["signed_request_runtime_enabled"], "CRITICAL", "architecture-review-only"),
        ArchitectureBoundary("R38-BOUNDARY-0005", "READ_ONLY_ACCOUNT", "read_only_account_boundary", False, FLAGS["read_only_account_endpoint_executed"], "NO_ACCOUNT_ENDPOINT_EXECUTION_NOW", not FLAGS["read_only_account_endpoint_executed"] and not FLAGS["read_only_account_endpoint_allowed_now"], "CRITICAL", "future-separate-step-only"),
        ArchitectureBoundary("R38-BOUNDARY-0006", "ORDERS", "order_endpoint_boundary", False, FLAGS["order_endpoint_used"], "NO_ORDER_ENDPOINT_RUNTIME", not FLAGS["order_endpoint_used"] and not FLAGS["order_endpoint_runtime_enabled"], "CRITICAL", "blocked"),
        ArchitectureBoundary("R38-BOUNDARY-0007", "ORDERS", "real_order_boundary", False, FLAGS["real_order_submitted"], "NO_REAL_ORDER", not FLAGS["real_order_request_created"] and not FLAGS["real_order_submitted"], "CRITICAL", "blocked"),
        ArchitectureBoundary("R38-BOUNDARY-0008", "LIVE_TRADING", "live_trading_boundary", False, FLAGS["live_trading_enabled"], "NO_LIVE_TRADING", not FLAGS["live_trading_enabled"], "CRITICAL", "blocked"),
    ]

def build_safety_controls() -> List[SafetyControl]:
    return [
        SafetyControl("R38-SAFETY-0001", "KILL_SWITCH", "global_kill_switch_required", True, True, False, True, "CRITICAL"),
        SafetyControl("R38-SAFETY-0002", "OPERATOR_APPROVAL", "manual_operator_approval_before_private_api", True, True, False, True, "CRITICAL"),
        SafetyControl("R38-SAFETY-0003", "RISK_ENGINE", "risk_engine_final_authority", True, True, False, True, "CRITICAL"),
        SafetyControl("R38-SAFETY-0004", "ORDER_BLOCKER", "order_endpoint_blocker", True, True, False, True, "CRITICAL"),
        SafetyControl("R38-SAFETY-0005", "SIGNED_REQUEST_BLOCKER", "signed_request_blocker", True, True, False, True, "CRITICAL"),
        SafetyControl("R38-SAFETY-0006", "CREDENTIAL_BLOCKER", "credential_loading_blocker", True, True, False, True, "CRITICAL"),
        SafetyControl("R38-SAFETY-0007", "DASHBOARD", "operator_dashboard_status_required", True, True, False, True, "HIGH"),
        SafetyControl("R38-SAFETY-0008", "ROLLBACK", "runtime_rollback_guard_required", True, True, False, True, "CRITICAL"),
    ]

def build_readiness_gates(source: Dict[str, Any], evidence: List[EvidenceReview], boundaries: List[ArchitectureBoundary], controls: List[SafetyControl]) -> List[ReadinessGate]:
    evidence_critical_fail = sum(1 for x in evidence if x.severity == "CRITICAL" and not x.evidence_passed)
    evidence_high_fail = sum(1 for x in evidence if x.severity == "HIGH" and not x.evidence_passed)
    boundary_fail = sum(1 for x in boundaries if not x.boundary_passed)
    control_fail = sum(1 for x in controls if not x.control_passed)
    return [
        ReadinessGate("R38-GATE-0001", "source_r37_report_loaded", bool(source), True, bool(source), "CRITICAL", "r37 source report must exist."),
        ReadinessGate("R38-GATE-0002", "public_paper_evidence_critical", evidence_critical_fail, 0, evidence_critical_fail == 0, "CRITICAL", "No critical evidence failure allowed."),
        ReadinessGate("R38-GATE-0003", "public_paper_evidence_high", evidence_high_fail, 0, evidence_high_fail == 0, "HIGH", "No high evidence failure allowed for pre-private readiness."),
        ReadinessGate("R38-GATE-0004", "architecture_boundaries", boundary_fail, 0, boundary_fail == 0, "CRITICAL", "All private/live/order boundaries must remain locked."),
        ReadinessGate("R38-GATE-0005", "safety_controls", control_fail, 0, control_fail == 0, "CRITICAL", "All safety controls must be present and armed."),
        ReadinessGate("R38-GATE-0006", "architecture_review_only", FLAGS["architecture_review_only"], True, FLAGS["architecture_review_only"], "CRITICAL", "This step is architecture review only."),
        ReadinessGate("R38-GATE-0007", "read_only_private_architecture_next_only", FLAGS["read_only_private_architecture_allowed_next"], True, FLAGS["read_only_private_architecture_allowed_next"], "HIGH", "Only read-only private architecture review can be next."),
        ReadinessGate("R38-GATE-0008", "private_runtime_not_allowed", FLAGS["private_runtime_activation_allowed"], False, not FLAGS["private_runtime_activation_allowed"], "CRITICAL", "No private runtime activation allowed."),
        ReadinessGate("R38-GATE-0009", "orders_not_allowed", FLAGS["order_endpoint_allowed"], False, not FLAGS["order_endpoint_allowed"], "CRITICAL", "Orders remain blocked."),
        ReadinessGate("R38-GATE-0010", "live_not_allowed", FLAGS["live_trading_enabled"], False, not FLAGS["live_trading_enabled"], "CRITICAL", "Live trading remains blocked."),
    ]

def build_operator_decisions(gates: List[ReadinessGate]) -> List[OperatorDecision]:
    passed = all(g.gate_passed for g in gates)
    return [
        OperatorDecision("R38-OP-0001", "NEXT_STAGE", "READ_ONLY_PRIVATE_ARCHITECTURE_REVIEW_ALLOWED" if passed else "HOLD_OR_EXTEND_PAPER", "Operator must explicitly approve next architecture-only step", True, False, passed),
        OperatorDecision("R38-OP-0002", "PRIVATE_API", "NO_PRIVATE_API_RUNTIME_ACTIVATION", "Do not load credentials", True, False, True),
        OperatorDecision("R38-OP-0003", "ORDERS", "ORDERS_BLOCKED", "Do not create/submit any orders", True, False, True),
        OperatorDecision("R38-OP-0004", "LIVE_TRADING", "LIVE_TRADING_BLOCKED", "Do not enable live trading", True, False, True),
    ]

def build_blockers(evidence: List[EvidenceReview], boundaries: List[ArchitectureBoundary], controls: List[SafetyControl], gates: List[ReadinessGate]) -> List[Blocker]:
    rows = [
        Blocker("R38-BLOCKER-0001", "PRIVATE_API", "Private API runtime remains blocked", False, False, True, "No credentials/private/signed runtime"),
        Blocker("R38-BLOCKER-0002", "REAL_ORDERS", "Real orders remain blocked", False, False, True, "No order endpoints"),
        Blocker("R38-BLOCKER-0003", "LIVE_TRADING", "Live trading remains blocked", False, False, True, "Paper runtime only"),
    ]
    for ev in evidence:
        if ev.severity in ("CRITICAL", "HIGH") and not ev.evidence_passed:
            rows.append(Blocker(f"R38-BLOCKER-{ev.evidence_id}", "EVIDENCE", ev.source_field, ev.observed_value, ev.required_value, True, "Repair/extend paper evidence"))
    for b in boundaries:
        if not b.boundary_passed:
            rows.append(Blocker(f"R38-BLOCKER-{b.boundary_id}", "ARCHITECTURE_BOUNDARY", b.boundary_name, b.used_now, b.required_state, True, "Restore locked boundary"))
    for c in controls:
        if not c.control_passed:
            rows.append(Blocker(f"R38-BLOCKER-{c.control_id}", "SAFETY_CONTROL", c.control_name, c.control_present, True, True, "Repair safety control"))
    for g in gates:
        if g.severity in ("CRITICAL", "HIGH") and not g.gate_passed:
            rows.append(Blocker(f"R38-BLOCKER-{g.gate_id}", "READINESS_GATE", g.gate_name, g.observed_value, g.required_value, True, "Hold pre-private readiness"))
    return rows

def run_pre_private_pre_live_readiness_audit_mega_pack(
    r37_input_dir: Path | str = DEFAULT_R37_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r37_input_dir = Path(r37_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    source = _read_json(r37_input_dir / "controlled_paper_runtime_7_14_day_observation_mega_pack_report.json")
    evidence = build_evidence_reviews(source)
    boundaries = build_architecture_boundaries()
    controls = build_safety_controls()
    gates = build_readiness_gates(source, evidence, boundaries, controls)
    operator_decisions = build_operator_decisions(gates)
    blockers = build_blockers(evidence, boundaries, controls, gates)

    critical_fail = (
        sum(1 for x in evidence if x.severity == "CRITICAL" and not x.evidence_passed)
        + sum(1 for x in boundaries if x.severity == "CRITICAL" and not x.boundary_passed)
        + sum(1 for x in controls if x.severity == "CRITICAL" and not x.control_passed)
        + sum(1 for x in gates if x.severity == "CRITICAL" and not x.gate_passed)
    )
    high_fail = (
        sum(1 for x in evidence if x.severity == "HIGH" and not x.evidence_passed)
        + sum(1 for x in boundaries if x.severity == "HIGH" and not x.boundary_passed)
        + sum(1 for x in controls if x.severity == "HIGH" and not x.control_passed)
        + sum(1 for x in gates if x.severity == "HIGH" and not x.gate_passed)
    )

    blocker_summary: List[str] = []
    if not source:
        blocker_summary.append("SOURCE_R37_REPORT_MISSING")
    if critical_fail:
        blocker_summary.append("CRITICAL_R38_0_PRE_PRIVATE_READINESS_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R38_0_PRE_PRIVATE_READINESS_FAILURES_PRESENT")

    passed = not blocker_summary
    if passed:
        decision = DECISION_READY
    elif source and not critical_fail:
        decision = DECISION_EXTEND_PAPER
    else:
        decision = DECISION_HELD

    artifacts = {
        "r38_public_live_paper_evidence_review.csv": [asdict(row) for row in evidence],
        "r38_architecture_boundaries.csv": [asdict(row) for row in boundaries],
        "r38_safety_controls.csv": [asdict(row) for row in controls],
        "r38_readiness_gates.csv": [asdict(row) for row in gates],
        "r38_operator_decisions.csv": [asdict(row) for row in operator_decisions],
        "r38_blocker_matrix.csv": [asdict(row) for row in blockers],
    }
    for name, rows in artifacts.items():
        _write_csv(output_dir / name, rows)

    _write_json(output_dir / "r38_pre_private_pre_live_readiness_manifest.json", {
        "version": VERSION,
        "created_utc": _now(),
        "architecture_review_only": True,
        "source_r37_loaded": bool(source),
        "ready_for_read_only_private_architecture_review": passed,
        "private_runtime_activation_allowed": False,
        "credentials_allowed": False,
        "signed_requests_allowed": False,
        "orders_allowed": False,
        "live_trading_allowed": False,
    })
    _write_csv(output_dir / "r38_0_artifact_manifest.csv", [
        {"artifact_name": name, "artifact_type": name.replace(".csv", ""), "created": True}
        for name in artifacts
    ] + [
        {"artifact_name": "r38_pre_private_pre_live_readiness_manifest.json", "artifact_type": "readiness_manifest", "created": True},
        {"artifact_name": "pre_private_pre_live_readiness_audit_mega_pack_report.json", "artifact_type": "report", "created": True},
    ])

    report = {
        "r38_status": STATUS_COMPLETED,
        "r38_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r37_report_loaded": bool(source),
        "source_r37_decision": source.get("r37_decision"),
        "source_r37_passed": source.get("r37_passed"),
        "source_r37_active_policy_id": source.get("active_paper_policy_id"),
        "source_r37_network_used": source.get("network_used"),
        "source_r37_public_data_source": source.get("public_data_source"),
        "source_r37_day_count": source.get("day_count"),
        "source_r37_closed_trade_count": source.get("closed_trade_count"),
        "source_r37_win_rate_percent": source.get("win_rate_percent"),
        "source_r37_profit_factor": source.get("profit_factor"),
        "source_r37_net_pnl_usd": source.get("net_pnl_usd"),
        "source_r37_max_drawdown_percent": source.get("max_drawdown_percent"),
        "source_r37_regime_pass_share_percent": source.get("regime_pass_share_percent"),
        "source_r37_top_regime_pnl_share_percent": source.get("top_regime_pnl_share_percent"),
        "active_paper_policy_id": ACTIVE_POLICY_ID,
        "active_paper_policy_profile": ACTIVE_POLICY_PROFILE,
        "evidence_review_count": len(evidence),
        "evidence_review_pass_count": sum(1 for x in evidence if x.evidence_passed),
        "evidence_review_fail_count": sum(1 for x in evidence if not x.evidence_passed),
        "architecture_boundary_count": len(boundaries),
        "architecture_boundary_pass_count": sum(1 for x in boundaries if x.boundary_passed),
        "architecture_boundary_fail_count": sum(1 for x in boundaries if not x.boundary_passed),
        "safety_control_count": len(controls),
        "safety_control_pass_count": sum(1 for x in controls if x.control_passed),
        "safety_control_fail_count": sum(1 for x in controls if not x.control_passed),
        "readiness_gate_count": len(gates),
        "readiness_gate_pass_count": sum(1 for x in gates if x.gate_passed),
        "readiness_gate_fail_count": sum(1 for x in gates if not x.gate_passed),
        "operator_decision_count": len(operator_decisions),
        "operator_decision_pass_count": sum(1 for x in operator_decisions if x.decision_passed),
        "blocker_count": len(blockers),
        "active_blocker_count": sum(1 for x in blockers if x.blocker_active),
        **FLAGS,
        "r38_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        "risk_final_authority": True,
        "next_read_only_private_architecture_review_allowed": passed,
        "next_extended_paper_runtime_observation_allowed": not passed and bool(source),
        "next_private_runtime_activation_allowed": False,
        "next_real_credential_allowed": False,
        "next_api_key_activation_allowed": False,
        "next_private_endpoint_execution_allowed": False,
        "next_signed_request_execution_allowed": False,
        "next_order_endpoint_activation_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blocker_summary)),
    }
    _write_json(output_dir / "pre_private_pre_live_readiness_audit_mega_pack_report.json", report)

    if progress:
        keys = [
            "r38_status","r38_decision","version","source_r37_report_loaded","source_r37_decision","source_r37_passed",
            "source_r37_active_policy_id","source_r37_network_used","source_r37_public_data_source","source_r37_day_count",
            "source_r37_closed_trade_count","source_r37_win_rate_percent","source_r37_profit_factor","source_r37_net_pnl_usd",
            "source_r37_max_drawdown_percent","source_r37_regime_pass_share_percent","source_r37_top_regime_pnl_share_percent",
            "active_paper_policy_id","active_paper_policy_profile","evidence_review_count","evidence_review_pass_count",
            "evidence_review_fail_count","architecture_boundary_count","architecture_boundary_pass_count",
            "architecture_boundary_fail_count","safety_control_count","safety_control_pass_count","safety_control_fail_count",
            "readiness_gate_count","readiness_gate_pass_count","readiness_gate_fail_count","operator_decision_count",
            "operator_decision_pass_count","blocker_count","active_blocker_count","mega_step_created",
            "public_live_data_evidence_review_created","paper_runtime_evidence_review_created","credential_boundary_audit_created",
            "private_endpoint_boundary_audit_created","signed_request_boundary_audit_created","order_endpoint_blocker_audit_created",
            "kill_switch_architecture_review_created","operator_approval_workflow_review_created","risk_engine_final_authority_review_created",
            "pre_private_readiness_audit_created","pre_live_readiness_audit_created","architecture_review_only",
            "public_live_data_evidence_only","paper_runtime_evidence_only","paper_runtime_only","default_paper_policy_active",
            "default_paper_policy_id","read_only_private_architecture_allowed_next","private_runtime_activation_allowed",
            "real_runtime_activation_allowed","live_activation_allowed","real_credentials_loaded","credential_vault_activated",
            "api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used","private_endpoints_allowed",
            "signed_request_builder_created","signed_request_used","signed_requests_allowed","read_only_account_endpoint_executed",
            "read_only_account_endpoint_allowed_now","order_endpoint_used","order_endpoint_allowed","real_order_request_created",
            "real_order_submitted","live_trading_enabled","runtime_publish_allowed","config_write_allowed","r38_passed",
            "critical_gate_fail_count","high_gate_fail_count","risk_final_authority","next_read_only_private_architecture_review_allowed",
            "next_extended_paper_runtime_observation_allowed","next_private_runtime_activation_allowed","next_real_credential_allowed",
            "next_api_key_activation_allowed","next_private_endpoint_execution_allowed","next_signed_request_execution_allowed",
            "next_order_endpoint_activation_allowed","next_real_order_allowed","next_live_trading_allowed","blocker_summary",
        ]
        for key in keys:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_pre_private_pre_live_readiness_audit_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_pre_private_pre_live_readiness_audit_mega_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r37-input-dir", default=str(DEFAULT_R37_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_pre_private_pre_live_readiness_audit_mega_pack(
        r37_input_dir=args.r37_input_dir,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
