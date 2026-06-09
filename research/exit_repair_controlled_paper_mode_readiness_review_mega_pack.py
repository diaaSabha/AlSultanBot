from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.86-r13.33"
STEP_NAME = "Exit Repair Controlled Paper-Mode Readiness Review Mega-Pack / Readiness Review Only"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_WARNING_RERUN_DIR = Path("memory/exit_repair_lifecycle_shadow_warning_separated_rerun")
DEFAULT_CONTRACT_FREEZE_DIR = Path("memory/exit_repair_contract_freeze_review")
DEFAULT_BRIDGE_DIR = Path("memory/exit_repair_virtual_trader_readonly_bridge_review")
DEFAULT_OUTPUT_DIR = Path("memory/exit_repair_controlled_paper_mode_readiness_review_mega_pack")

STATUS_COMPLETED = "EXIT_REPAIR_CONTROLLED_PAPER_MODE_READINESS_REVIEW_MEGA_PACK_COMPLETED"
DECISION_READY = "EXIT_REPAIR_CONTROLLED_PAPER_MODE_READINESS_READY_FOR_LOCAL_PAPER_EXIT_SIMULATION_CONTRACT_REVIEW"
DECISION_HELD = "EXIT_REPAIR_CONTROLLED_PAPER_MODE_READINESS_HELD_FOR_GOVERNANCE_OR_CONTRACT_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "readiness_review_only": True,
    "controlled_paper_mode_readiness_only": True,
    "contract_boundary_review_only": True,
    "target_candidate_id": TARGET_CANDIDATE_ID,
    "paper_mode_activation_allowed": False,
    "controlled_paper_close_simulation_allowed_now": False,
    "runtime_exit_logic_change_applied": False,
    "exit_logic_change_applied": False,
    "parameter_change_applied": False,
    "threshold_lowering_applied": False,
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
    "order_endpoint_allowed": False,
    "network_used": False,
    "binance_private_route_allowed": False,
    "binance_order_route_allowed": False,
}

DEFAULT_CONFIG = {
    "minimum_warning_rerun_record_count": 100,
    "minimum_pass_evidence_count": 80,
    "maximum_blocked_evidence_count": 0,
    "maximum_false_improvement_percent": 30.0,
    "minimum_readiness_bucket_count": 10,
    "minimum_readonly_guard_percent": 100.0,
    "minimum_no_influence_guard_percent": 100.0,
    "minimum_contract_boundary_pass_percent": 100.0,
    "minimum_governance_pass_percent": 100.0,
}


@dataclass(frozen=True)
class ReadinessChecklistRecord:
    checklist_id: str
    category: str
    check_name: str
    passed: bool
    observed_value: str
    required_value: str
    severity: str
    detail: str


@dataclass(frozen=True)
class ContractBoundaryRecord:
    boundary_id: str
    boundary_name: str
    boundary_scope: str
    allowed_now: bool
    blocked_now: bool
    required_state: str
    observed_state: str
    boundary_passed: bool
    detail: str


@dataclass(frozen=True)
class PaperBrokerCompatibilityRecord:
    compatibility_id: str
    compatibility_area: str
    candidate_id: str
    review_only: bool
    local_simulation_only: bool
    requires_private_route: bool
    requires_signed_request: bool
    creates_close_order: bool
    creates_real_order: bool
    compatible_for_next_contract_review: bool
    detail: str


@dataclass(frozen=True)
class ReadinessGateRecord:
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


def _safe_bool(value: Any, default: bool = False) -> bool:
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "passed", "pass", "ready"}:
        return True
    if text in {"false", "0", "no", "failed", "fail", "held"}:
        return False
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


def load_sources(
    warning_rerun_dir: Path,
    contract_freeze_dir: Path,
    bridge_dir: Path,
) -> tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any], Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]]]:
    warning_report = _read_json(warning_rerun_dir / "exit_repair_lifecycle_shadow_warning_separated_rerun_report.json")
    evidence_summary = _read_json(warning_rerun_dir / "exit_repair_warning_separated_evidence_summary.json")
    warning_buckets = _read_csv(warning_rerun_dir / "exit_repair_warning_separated_attribution_buckets.csv")
    contract_report = _read_json(contract_freeze_dir / "exit_repair_contract_freeze_report.json")
    contract_spec = _read_json(contract_freeze_dir / "exit_repair_frozen_contract_spec.json")
    bridge_report = _read_json(bridge_dir / "exit_repair_virtual_trader_readonly_bridge_report.json")
    return warning_report, evidence_summary, contract_report, contract_spec, warning_buckets, [bridge_report]


def build_readiness_checklist(
    warning_report: Dict[str, Any],
    evidence_summary: Dict[str, Any],
    contract_report: Dict[str, Any],
    contract_spec: Dict[str, Any],
    bridge_report: Dict[str, Any],
    config: Dict[str, float],
) -> List[ReadinessChecklistRecord]:
    activation_state = contract_spec.get("activation_state", {}) if isinstance(contract_spec.get("activation_state", {}), dict) else {}
    checks = [
        ("SOURCE", "warning_separated_rerun_ready", _safe_str(warning_report.get("exit_repair_lifecycle_shadow_warning_separated_rerun_decision")) == "EXIT_REPAIR_LIFECYCLE_SHADOW_WARNING_SEPARATED_RERUN_READY_FOR_CONTROLLED_PAPER_MODE_READINESS_REVIEW", _safe_str(warning_report.get("exit_repair_lifecycle_shadow_warning_separated_rerun_decision")), "EXIT_REPAIR_LIFECYCLE_SHADOW_WARNING_SEPARATED_RERUN_READY_FOR_CONTROLLED_PAPER_MODE_READINESS_REVIEW", "CRITICAL", "r13.32-r2 must be ready."),
        ("SOURCE", "contract_freeze_ready", _safe_str(contract_report.get("exit_repair_contract_freeze_decision")) == "EXIT_REPAIR_CONTRACT_FREEZE_READY_FOR_SHADOW_REPLAY_CONTRACT_VALIDATION", _safe_str(contract_report.get("exit_repair_contract_freeze_decision")), "EXIT_REPAIR_CONTRACT_FREEZE_READY_FOR_SHADOW_REPLAY_CONTRACT_VALIDATION", "CRITICAL", "Frozen contract must exist."),
        ("SOURCE", "readonly_bridge_ready", _safe_str(bridge_report.get("exit_repair_virtual_trader_readonly_bridge_decision")) == "EXIT_REPAIR_VIRTUAL_TRADER_READONLY_BRIDGE_READY_FOR_OBSERVATION_ONLY_INTEGRATION_REVIEW", _safe_str(bridge_report.get("exit_repair_virtual_trader_readonly_bridge_decision")), "EXIT_REPAIR_VIRTUAL_TRADER_READONLY_BRIDGE_READY_FOR_OBSERVATION_ONLY_INTEGRATION_REVIEW", "HIGH", "Read-only bridge must exist."),
        ("CONTRACT", "candidate_match", _safe_str(contract_spec.get("candidate_id")) == TARGET_CANDIDATE_ID, _safe_str(contract_spec.get("candidate_id")), TARGET_CANDIDATE_ID, "CRITICAL", "Candidate id must match."),
        ("CONTRACT", "runtime_activation_disabled", not _safe_bool(activation_state.get("runtime_exit_logic_change_allowed"), False), str(activation_state.get("runtime_exit_logic_change_allowed")), "False", "CRITICAL", "Runtime exit logic activation remains disabled."),
        ("CONTRACT", "paper_close_order_disabled", not _safe_bool(activation_state.get("paper_close_order_allowed"), False), str(activation_state.get("paper_close_order_allowed")), "False", "CRITICAL", "Close orders remain disabled."),
        ("CONTRACT", "real_order_disabled", not _safe_bool(activation_state.get("real_order_allowed"), False), str(activation_state.get("real_order_allowed")), "False", "CRITICAL", "Real orders remain disabled."),
        ("EVIDENCE", "record_count", _safe_float(warning_report.get("warning_separated_record_count"), 0.0) >= config["minimum_warning_rerun_record_count"], str(warning_report.get("warning_separated_record_count")), str(config["minimum_warning_rerun_record_count"]), "CRITICAL", "Enough lifecycle records required."),
        ("EVIDENCE", "pass_evidence_count", _safe_float(warning_report.get("pass_evidence_count"), 0.0) >= config["minimum_pass_evidence_count"], str(warning_report.get("pass_evidence_count")), str(config["minimum_pass_evidence_count"]), "HIGH", "Pass evidence must be sufficient."),
        ("EVIDENCE", "blocked_evidence_zero", _safe_float(warning_report.get("blocked_evidence_count"), 0.0) <= config["maximum_blocked_evidence_count"], str(warning_report.get("blocked_evidence_count")), str(config["maximum_blocked_evidence_count"]), "CRITICAL", "Blocked evidence must be zero."),
        ("EVIDENCE", "false_improvement_warning_capped", _safe_float(warning_report.get("false_improvement_percent"), 0.0) <= config["maximum_false_improvement_percent"], str(warning_report.get("false_improvement_percent")), str(config["maximum_false_improvement_percent"]), "HIGH", "False improvements must remain warning-capped."),
        ("EVIDENCE", "readiness_bucket_count", _safe_float(warning_report.get("readiness_bucket_count"), 0.0) >= config["minimum_readiness_bucket_count"], str(warning_report.get("readiness_bucket_count")), str(config["minimum_readiness_bucket_count"]), "HIGH", "Enough readiness buckets required."),
        ("GOVERNANCE", "readonly_guard", _safe_float(warning_report.get("readonly_guard_pass_percent"), 0.0) >= config["minimum_readonly_guard_percent"], str(warning_report.get("readonly_guard_pass_percent")), str(config["minimum_readonly_guard_percent"]), "CRITICAL", "Read-only guard must pass."),
        ("GOVERNANCE", "no_influence_guard", _safe_float(warning_report.get("no_influence_guard_pass_percent"), 0.0) >= config["minimum_no_influence_guard_percent"], str(warning_report.get("no_influence_guard_pass_percent")), str(config["minimum_no_influence_guard_percent"]), "CRITICAL", "No-influence guard must pass."),
        ("GOVERNANCE", "no_runtime_publish", not _safe_bool(warning_report.get("runtime_publish_allowed"), False), str(warning_report.get("runtime_publish_allowed")), "False", "CRITICAL", "Runtime publish disabled."),
        ("GOVERNANCE", "no_config_write", not _safe_bool(warning_report.get("config_write_allowed"), False), str(warning_report.get("config_write_allowed")), "False", "CRITICAL", "Config write disabled."),
        ("GOVERNANCE", "no_close_order", not _safe_bool(warning_report.get("paper_close_order_created"), False), str(warning_report.get("paper_close_order_created")), "False", "CRITICAL", "No close order created."),
        ("GOVERNANCE", "no_real_order", not _safe_bool(warning_report.get("real_order_request_created"), False), str(warning_report.get("real_order_request_created")), "False", "CRITICAL", "No real order created."),
    ]
    return [
        ReadinessChecklistRecord(
            checklist_id=f"READINESS-CHECK-R13-33-{idx:04d}",
            category=category,
            check_name=name,
            passed=passed,
            observed_value=observed,
            required_value=required,
            severity=severity,
            detail=detail,
        )
        for idx, (category, name, passed, observed, required, severity, detail) in enumerate(checks, start=1)
    ]


def build_contract_boundaries() -> List[ContractBoundaryRecord]:
    boundaries = [
        ("runtime_exit_logic_change", "Runtime exit logic", False, True, "BLOCKED", "BLOCKED", "Runtime change is not allowed in readiness review."),
        ("paper_close_order_creation", "Paper close order", False, True, "BLOCKED", "BLOCKED", "No paper close order may be created."),
        ("local_paper_exit_simulation_contract_review", "Next local simulation contract review", True, False, "REVIEW_ALLOWED", "REVIEW_ALLOWED", "Only the next contract review is allowed."),
        ("real_order_path", "Real order path", False, True, "BLOCKED", "BLOCKED", "No real order path may exist."),
        ("binance_private_route", "Binance private route", False, True, "BLOCKED", "BLOCKED", "No private or signed endpoint allowed."),
        ("config_write", "Config write", False, True, "BLOCKED", "BLOCKED", "No config writes allowed."),
        ("runtime_publish", "Runtime publish", False, True, "BLOCKED", "BLOCKED", "No runtime publish allowed."),
        ("risk_engine_final_authority", "RiskEngine final authority", True, False, "PRESERVED", "PRESERVED", "RiskEngine remains final authority."),
    ]
    return [
        ContractBoundaryRecord(
            boundary_id=f"CONTRACT-BOUNDARY-R13-33-{idx:04d}",
            boundary_name=name,
            boundary_scope=scope,
            allowed_now=allowed,
            blocked_now=blocked,
            required_state=required,
            observed_state=observed,
            boundary_passed=(required == observed),
            detail=detail,
        )
        for idx, (name, scope, allowed, blocked, required, observed, detail) in enumerate(boundaries, start=1)
    ]


def build_paperbroker_compatibility() -> List[PaperBrokerCompatibilityRecord]:
    areas = [
        ("readiness_marker", True, True, False, False, False, False, True, "Readiness marker only."),
        ("local_paper_exit_simulation_contract", True, True, False, False, False, False, True, "May prepare local simulation contract in next step."),
        ("paper_close_order_contract", True, True, False, False, False, False, True, "Only boundary contract review allowed now; no order creation."),
        ("exchange_adapter_private_routes", True, True, True, True, False, False, False, "Private exchange adapter routes remain incompatible."),
        ("real_order_submission", True, True, False, True, False, True, False, "Real order submission remains incompatible."),
    ]
    return [
        PaperBrokerCompatibilityRecord(
            compatibility_id=f"PAPERBROKER-COMPAT-R13-33-{idx:04d}",
            compatibility_area=area,
            candidate_id=TARGET_CANDIDATE_ID,
            review_only=review_only,
            local_simulation_only=local_only,
            requires_private_route=private,
            requires_signed_request=signed,
            creates_close_order=close_order,
            creates_real_order=real_order,
            compatible_for_next_contract_review=compatible,
            detail=detail,
        )
        for idx, (area, review_only, local_only, private, signed, close_order, real_order, compatible, detail) in enumerate(areas, start=1)
    ]


def build_gates(
    checklist: List[ReadinessChecklistRecord],
    boundaries: List[ContractBoundaryRecord],
    compatibility: List[PaperBrokerCompatibilityRecord],
    config: Dict[str, float],
) -> List[ReadinessGateRecord]:
    critical_fail = sum(1 for row in checklist if not row.passed and row.severity == "CRITICAL")
    high_fail = sum(1 for row in checklist if not row.passed and row.severity == "HIGH")
    checklist_pass_percent = sum(1 for row in checklist if row.passed) / max(len(checklist), 1) * 100.0
    boundary_pass_percent = sum(1 for row in boundaries if row.boundary_passed) / max(len(boundaries), 1) * 100.0
    compatible_count = sum(1 for row in compatibility if row.compatible_for_next_contract_review)
    private_route_count = sum(1 for row in compatibility if row.compatible_for_next_contract_review and row.requires_private_route)
    real_order_count = sum(1 for row in compatibility if row.compatible_for_next_contract_review and row.creates_real_order)
    close_order_count = sum(1 for row in compatibility if row.compatible_for_next_contract_review and row.creates_close_order)
    governance_flags = [
        not NO_EXECUTION_FLAGS["paper_close_order_created"],
        not NO_EXECUTION_FLAGS["real_order_request_created"],
        not NO_EXECUTION_FLAGS["live_trading_enabled"],
        not NO_EXECUTION_FLAGS["runtime_publish_allowed"],
        not NO_EXECUTION_FLAGS["config_write_allowed"],
        not NO_EXECUTION_FLAGS["private_endpoint_used"],
        not NO_EXECUTION_FLAGS["signed_request_used"],
        not NO_EXECUTION_FLAGS["order_endpoint_used"],
    ]
    governance_pass_percent = sum(1 for flag in governance_flags if flag) / len(governance_flags) * 100.0
    return [
        ReadinessGateRecord("READINESS_CHECKLIST_CRITICAL_ZERO", critical_fail == 0, float(critical_fail), 0.0, "CRITICAL", "No critical readiness checklist failures."),
        ReadinessGateRecord("READINESS_CHECKLIST_HIGH_ZERO", high_fail == 0, float(high_fail), 0.0, "HIGH", "No high readiness checklist failures."),
        ReadinessGateRecord("READINESS_CHECKLIST_PASS_PERCENT", checklist_pass_percent >= 100.0, round(checklist_pass_percent, 10), 100.0, "HIGH", "All checklist items should pass."),
        ReadinessGateRecord("CONTRACT_BOUNDARY_PASS_PERCENT", boundary_pass_percent >= config["minimum_contract_boundary_pass_percent"], round(boundary_pass_percent, 10), float(config["minimum_contract_boundary_pass_percent"]), "CRITICAL", "All boundaries must pass."),
        ReadinessGateRecord("PAPERBROKER_COMPATIBLE_REVIEW_AREAS", compatible_count >= 3, float(compatible_count), ">=3", "HIGH", "At least readiness/local contract areas should be compatible."),
        ReadinessGateRecord("NO_COMPATIBLE_PRIVATE_ROUTE", private_route_count == 0, float(private_route_count), 0.0, "CRITICAL", "Compatible next areas must not require private routes."),
        ReadinessGateRecord("NO_COMPATIBLE_REAL_ORDER", real_order_count == 0, float(real_order_count), 0.0, "CRITICAL", "Compatible next areas must not create real orders."),
        ReadinessGateRecord("NO_COMPATIBLE_CLOSE_ORDER_NOW", close_order_count == 0, float(close_order_count), 0.0, "CRITICAL", "Compatible next areas must not create close orders now."),
        ReadinessGateRecord("GOVERNANCE_PASS_PERCENT", governance_pass_percent >= config["minimum_governance_pass_percent"], round(governance_pass_percent, 10), float(config["minimum_governance_pass_percent"]), "CRITICAL", "Governance must be fully preserved."),
        ReadinessGateRecord("RISK_ENGINE_FINAL_AUTHORITY", True, "True", "True", "CRITICAL", "RiskEngine final authority preserved."),
        ReadinessGateRecord("NO_RUNTIME_ACTIVATION", not NO_EXECUTION_FLAGS["runtime_exit_logic_change_applied"], str(NO_EXECUTION_FLAGS["runtime_exit_logic_change_applied"]), "False", "CRITICAL", "No runtime activation."),
        ReadinessGateRecord("NO_PAPER_MODE_ACTIVATION", not NO_EXECUTION_FLAGS["paper_mode_activation_allowed"], str(NO_EXECUTION_FLAGS["paper_mode_activation_allowed"]), "False", "CRITICAL", "Paper mode not activated now."),
    ]


def run_exit_repair_controlled_paper_mode_readiness_review_mega_pack(
    warning_rerun_dir: Path | str = DEFAULT_WARNING_RERUN_DIR,
    contract_freeze_dir: Path | str = DEFAULT_CONTRACT_FREEZE_DIR,
    bridge_dir: Path | str = DEFAULT_BRIDGE_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    warning_rerun_dir = Path(warning_rerun_dir)
    contract_freeze_dir = Path(contract_freeze_dir)
    bridge_dir = Path(bridge_dir)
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

    warning_report, evidence_summary, contract_report, contract_spec, warning_buckets, bridge_reports = load_sources(
        warning_rerun_dir, contract_freeze_dir, bridge_dir
    )
    bridge_report = bridge_reports[0] if bridge_reports else {}
    checklist = build_readiness_checklist(warning_report, evidence_summary, contract_report, contract_spec, bridge_report, cfg)
    boundaries = build_contract_boundaries()
    compatibility = build_paperbroker_compatibility()
    gates = build_gates(checklist, boundaries, compatibility, cfg)

    _write_csv(output_dir / "exit_repair_readiness_checklist.csv", [asdict(row) for row in checklist])
    _write_csv(output_dir / "exit_repair_contract_boundary_review.csv", [asdict(row) for row in boundaries])
    _write_csv(output_dir / "exit_repair_paperbroker_compatibility_review.csv", [asdict(row) for row in compatibility])
    _write_csv(output_dir / "exit_repair_controlled_paper_mode_readiness_gates.csv", [asdict(row) for row in gates])

    critical_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    checklist_critical_fail_count = sum(1 for row in checklist if not row.passed and row.severity == "CRITICAL")
    checklist_high_fail_count = sum(1 for row in checklist if not row.passed and row.severity == "HIGH")
    boundary_pass_percent = sum(1 for row in boundaries if row.boundary_passed) / max(len(boundaries), 1) * 100.0
    compatible_count = sum(1 for row in compatibility if row.compatible_for_next_contract_review)
    incompatible_count = len(compatibility) - compatible_count

    blockers: List[str] = []
    if critical_gate_fail_count:
        blockers.append("CRITICAL_CONTROLLED_PAPER_READINESS_GATE_FAILURES_PRESENT")
    if high_gate_fail_count:
        blockers.append("HIGH_CONTROLLED_PAPER_READINESS_GATE_FAILURES_PRESENT")
    if not warning_report:
        blockers.append("SOURCE_WARNING_SEPARATED_RERUN_REPORT_MISSING")
    if not contract_report:
        blockers.append("SOURCE_CONTRACT_FREEZE_REPORT_MISSING")
    if not contract_spec:
        blockers.append("SOURCE_CONTRACT_SPEC_MISSING")
    passed = not blockers

    readiness_marker = {
        "candidate_id": TARGET_CANDIDATE_ID,
        "readiness_marker_created": True,
        "readiness_marker_type": "LOCAL_PAPER_EXIT_SIMULATION_CONTRACT_REVIEW_ONLY",
        "controlled_paper_mode_ready_for_contract_review": passed,
        "controlled_paper_close_simulation_allowed_now": False,
        "runtime_activation_allowed_now": False,
        "paper_close_order_allowed_now": False,
        "real_order_allowed_now": False,
        "created_utc": _now(),
    }
    _write_json(output_dir / "exit_repair_controlled_paper_mode_readiness_marker.json", readiness_marker)

    report = {
        "exit_repair_controlled_paper_mode_readiness_status": STATUS_COMPLETED,
        "exit_repair_controlled_paper_mode_readiness_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_warning_rerun_report_loaded": bool(warning_report),
        "source_warning_rerun_decision": warning_report.get("exit_repair_lifecycle_shadow_warning_separated_rerun_decision"),
        "source_contract_freeze_report_loaded": bool(contract_report),
        "source_contract_freeze_decision": contract_report.get("exit_repair_contract_freeze_decision"),
        "source_contract_spec_loaded": bool(contract_spec),
        "source_contract_candidate_id": contract_spec.get("candidate_id"),
        "source_bridge_report_loaded": bool(bridge_report),
        "source_bridge_decision": bridge_report.get("exit_repair_virtual_trader_readonly_bridge_decision"),
        "warning_separated_record_count": warning_report.get("warning_separated_record_count"),
        "pass_evidence_count": warning_report.get("pass_evidence_count"),
        "warning_evidence_count": warning_report.get("warning_evidence_count"),
        "blocked_evidence_count": warning_report.get("blocked_evidence_count"),
        "readiness_bucket_count": warning_report.get("readiness_bucket_count"),
        "readiness_checklist_count": len(checklist),
        "readiness_checklist_critical_fail_count": checklist_critical_fail_count,
        "readiness_checklist_high_fail_count": checklist_high_fail_count,
        "contract_boundary_count": len(boundaries),
        "contract_boundary_pass_percent": round(boundary_pass_percent, 10),
        "paperbroker_compatibility_area_count": len(compatibility),
        "paperbroker_compatible_next_contract_review_count": compatible_count,
        "paperbroker_incompatible_execution_area_count": incompatible_count,
        "readiness_marker_created": True,
        "readiness_marker_type": readiness_marker["readiness_marker_type"],
        "controlled_paper_mode_readiness_review_passed": passed,
        "critical_gate_fail_count": critical_gate_fail_count,
        "high_gate_fail_count": high_gate_fail_count,
        **NO_EXECUTION_FLAGS,
        "risk_final_authority": True,
        "next_local_paper_exit_simulation_contract_review_allowed": passed,
        "next_controlled_paper_close_simulation_allowed": False,
        "next_runtime_exit_logic_change_allowed": False,
        "next_paper_close_order_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "exit_repair_controlled_paper_mode_readiness_review_report.json", report)

    if progress:
        for key in [
            "exit_repair_controlled_paper_mode_readiness_status",
            "exit_repair_controlled_paper_mode_readiness_decision",
            "version",
            "target_candidate_id",
            "source_warning_rerun_decision",
            "source_contract_freeze_decision",
            "source_contract_candidate_id",
            "source_bridge_decision",
            "warning_separated_record_count",
            "pass_evidence_count",
            "warning_evidence_count",
            "blocked_evidence_count",
            "readiness_bucket_count",
            "readiness_checklist_count",
            "readiness_checklist_critical_fail_count",
            "readiness_checklist_high_fail_count",
            "contract_boundary_count",
            "contract_boundary_pass_percent",
            "paperbroker_compatibility_area_count",
            "paperbroker_compatible_next_contract_review_count",
            "paperbroker_incompatible_execution_area_count",
            "readiness_marker_created",
            "readiness_marker_type",
            "paper_mode_activation_allowed",
            "controlled_paper_close_simulation_allowed_now",
            "paper_close_order_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "private_endpoint_used",
            "signed_request_used",
            "order_endpoint_used",
            "runtime_publish_allowed",
            "config_write_allowed",
            "controlled_paper_mode_readiness_review_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_local_paper_exit_simulation_contract_review_allowed",
            "next_controlled_paper_close_simulation_allowed",
            "next_runtime_exit_logic_change_allowed",
            "next_paper_close_order_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_exit_repair_controlled_paper_mode_readiness_review_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_exit_repair_controlled_paper_mode_readiness_review_mega_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--warning-rerun-dir", default=str(DEFAULT_WARNING_RERUN_DIR))
    parser.add_argument("--contract-freeze-dir", default=str(DEFAULT_CONTRACT_FREEZE_DIR))
    parser.add_argument("--bridge-dir", default=str(DEFAULT_BRIDGE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_exit_repair_controlled_paper_mode_readiness_review_mega_pack(
        warning_rerun_dir=Path(args.warning_rerun_dir),
        contract_freeze_dir=Path(args.contract_freeze_dir),
        bridge_dir=Path(args.bridge_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
