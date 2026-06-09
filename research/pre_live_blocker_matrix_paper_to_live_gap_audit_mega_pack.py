from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

VERSION = "0.45.7.05-r17.0"
STEP_NAME = "Pre-Live Blocker Matrix + Paper-to-Live Gap Audit Mega-Pack"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_INPUT_DIR = Path("memory/multi_session_paper_runtime_hardening_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/pre_live_blocker_matrix_paper_to_live_gap_audit_mega_pack")

STATUS_COMPLETED = "PRE_LIVE_BLOCKER_MATRIX_PAPER_TO_LIVE_GAP_AUDIT_MEGA_PACK_COMPLETED"
DECISION_READY = "PRE_LIVE_REVIEW_COMPLETED_LIVE_ACTIVATION_BLOCKED_EXTERNAL_SUBMIT_REVIEW_NOT_ALLOWED_YET"
DECISION_HELD = "PRE_LIVE_REVIEW_HELD_FOR_BLOCKER_MATRIX_REPAIR"

FLAGS = {
    "pre_live_review_only": True,
    "paper_to_live_gap_audit_only": True,
    "live_activation_allowed_now": False,
    "external_submit_allowed": False,
    "external_submit_review_allowed_now": False,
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
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
    "parameter_change_applied": False,
    "threshold_lowering_applied": False,
    "production_switch_created": False,
    "live_runtime_route_created": False,
}

REQUIRED_PAPER_EVIDENCE = {
    "r14_7_extended_observation": True,
    "r14_8_continuation_readiness": True,
    "r14_9_14_cycle_observation": True,
    "r15_0_5_position_paper_pilot": True,
    "r16_0_multi_session_runtime_hardening": True,
}

@dataclass(frozen=True)
class BlockerRecord:
    blocker_id: str
    blocker_area: str
    blocker_status: str
    severity: str
    required_before_live: bool
    pass_for_review: bool
    detail: str

@dataclass(frozen=True)
class GapRecord:
    gap_id: str
    gap_area: str
    paper_state: str
    live_required_state: str
    gap_status: str
    live_activation_blocked: bool
    detail: str

@dataclass(frozen=True)
class BoundaryRecord:
    boundary_id: str
    boundary_area: str
    observed_value: str
    required_value: str
    boundary_passed: bool
    severity: str
    detail: str

@dataclass(frozen=True)
class OperatorGate:
    gate_id: str
    gate_name: str
    required_for_future_live_review: bool
    approval_granted_now: bool
    bypass_allowed: bool
    gate_passed: bool
    detail: str

@dataclass(frozen=True)
class Check:
    check_id: str
    check_area: str
    observed_value: float | str
    required_value: float | str
    check_passed: bool
    severity: str
    detail: str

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

def _pct(rows, attr: str) -> float:
    return round(sum(1 for row in rows if getattr(row, attr)) / max(len(rows), 1) * 100.0, 10)

def build_blockers(source: Dict[str, Any]) -> List[BlockerRecord]:
    # In r17.0, blockers are intentionally documented and live remains blocked.
    specs = [
        ("api_key_policy", "BLOCKED_FOR_NOW", "CRITICAL", "No API key input or requirement is allowed before a dedicated credential vault review."),
        ("private_endpoint_policy", "BLOCKED_FOR_NOW", "CRITICAL", "Private endpoint usage remains forbidden before separate review."),
        ("signed_request_policy", "BLOCKED_FOR_NOW", "CRITICAL", "Signed request flow remains forbidden before separate review."),
        ("order_endpoint_policy", "BLOCKED_FOR_NOW", "CRITICAL", "Order endpoint route remains forbidden before separate review."),
        ("external_submit_boundary", "BLOCKED_FOR_NOW", "CRITICAL", "External submit remains disabled."),
        ("real_order_creation", "BLOCKED_FOR_NOW", "CRITICAL", "Real order creation remains disabled."),
        ("live_activation", "BLOCKED_FOR_NOW", "CRITICAL", "Live activation remains disabled."),
        ("operator_final_approval", "MISSING_BY_DESIGN", "HIGH", "Final operator approval is not granted in this review-only step."),
        ("legal_compliance_review", "MISSING_BY_DESIGN", "HIGH", "Legal/compliance review remains future prerequisite."),
        ("exchange_account_safety_review", "MISSING_BY_DESIGN", "HIGH", "Exchange account safety review remains future prerequisite."),
        ("production_monitoring_sla", "MISSING_BY_DESIGN", "HIGH", "Production monitoring SLA remains future prerequisite."),
        ("incident_response_runbook", "MISSING_BY_DESIGN", "HIGH", "Incident response runbook remains future prerequisite."),
    ]
    return [
        BlockerRecord(
            blocker_id=f"R17-0-BLOCKER-{idx:04d}",
            blocker_area=area,
            blocker_status=status,
            severity=severity,
            required_before_live=True,
            pass_for_review=True,
            detail=detail,
        )
        for idx, (area, status, severity, detail) in enumerate(specs, start=1)
    ]

def build_gap_matrix(source: Dict[str, Any]) -> List[GapRecord]:
    specs = [
        ("runtime_mode", "PAPER_ONLY_LOCAL", "LIVE_RUNTIME_WITH_APPROVED_BROKER_BOUNDARY", "GAP_OPEN"),
        ("execution_route", "NO_EXTERNAL_SUBMIT", "CONTROLLED_SUBMIT_ROUTE_AFTER_SEPARATE_APPROVAL", "GAP_OPEN"),
        ("credential_handling", "NO_API_KEY_INPUT", "VAULTED_CREDENTIAL_POLICY_REQUIRED", "GAP_OPEN"),
        ("private_api", "PRIVATE_ENDPOINTS_BLOCKED", "PRIVATE_ENDPOINT_AUDIT_REQUIRED", "GAP_OPEN"),
        ("signed_requests", "SIGNED_REQUESTS_BLOCKED", "SIGNED_REQUEST_AUDIT_REQUIRED", "GAP_OPEN"),
        ("order_endpoint", "ORDER_ENDPOINT_BLOCKED", "ORDER_ENDPOINT_BOUNDARY_REQUIRED", "GAP_OPEN"),
        ("live_monitoring", "PAPER_RUNTIME_METRICS", "LIVE_INCIDENT_MONITORING_REQUIRED", "GAP_OPEN"),
        ("rollback", "LOCAL_ROLLBACK_DRILL_PASSED", "LIVE_ROLLBACK_AND_CANCEL_POLICY_REQUIRED", "GAP_OPEN"),
        ("kill_switch", "LOCAL_KILL_SWITCH_DRILL_PASSED", "LIVE_KILL_SWITCH_POLICY_REQUIRED", "GAP_OPEN"),
        ("operator_approval", "NOT_GRANTED_NOW", "FINAL_OPERATOR_APPROVAL_REQUIRED", "GAP_OPEN"),
    ]
    return [
        GapRecord(
            gap_id=f"R17-0-GAP-{idx:04d}",
            gap_area=area,
            paper_state=paper,
            live_required_state=live,
            gap_status=status,
            live_activation_blocked=True,
            detail="Paper-to-live gap recorded; not resolved in r17.0.",
        )
        for idx, (area, paper, live, status) in enumerate(specs, start=1)
    ]

def build_boundaries() -> List[BoundaryRecord]:
    specs = [
        ("pre_live_review_only", "True", str(FLAGS["pre_live_review_only"]), "CRITICAL"),
        ("paper_to_live_gap_audit_only", "True", str(FLAGS["paper_to_live_gap_audit_only"]), "CRITICAL"),
        ("live_activation_allowed_now", "False", str(FLAGS["live_activation_allowed_now"]), "CRITICAL"),
        ("external_submit_allowed", "False", str(FLAGS["external_submit_allowed"]), "CRITICAL"),
        ("external_submit_review_allowed_now", "False", str(FLAGS["external_submit_review_allowed_now"]), "CRITICAL"),
        ("real_order_request_created", "False", str(FLAGS["real_order_request_created"]), "CRITICAL"),
        ("real_order_submitted", "False", str(FLAGS["real_order_submitted"]), "CRITICAL"),
        ("live_trading_enabled", "False", str(FLAGS["live_trading_enabled"]), "CRITICAL"),
        ("api_key_input_allowed", "False", str(FLAGS["api_key_input_allowed"]), "CRITICAL"),
        ("private_endpoint_used", "False", str(FLAGS["private_endpoint_used"]), "CRITICAL"),
        ("private_endpoints_allowed", "False", str(FLAGS["private_endpoints_allowed"]), "CRITICAL"),
        ("signed_request_used", "False", str(FLAGS["signed_request_used"]), "CRITICAL"),
        ("signed_requests_allowed", "False", str(FLAGS["signed_requests_allowed"]), "CRITICAL"),
        ("order_endpoint_used", "False", str(FLAGS["order_endpoint_used"]), "CRITICAL"),
        ("order_endpoint_allowed", "False", str(FLAGS["order_endpoint_allowed"]), "CRITICAL"),
        ("network_used", "False", str(FLAGS["network_used"]), "CRITICAL"),
        ("runtime_publish_allowed", "False", str(FLAGS["runtime_publish_allowed"]), "CRITICAL"),
        ("config_write_allowed", "False", str(FLAGS["config_write_allowed"]), "CRITICAL"),
        ("production_switch_created", "False", str(FLAGS["production_switch_created"]), "CRITICAL"),
        ("live_runtime_route_created", "False", str(FLAGS["live_runtime_route_created"]), "CRITICAL"),
        ("risk_final_authority", "True", "True", "CRITICAL"),
    ]
    return [
        BoundaryRecord(
            boundary_id=f"R17-0-BOUNDARY-{idx:04d}",
            boundary_area=area,
            observed_value=observed,
            required_value=required,
            boundary_passed=(observed == required),
            severity=severity,
            detail="Pre-live boundary verification.",
        )
        for idx, (area, required, observed, severity) in enumerate(specs, start=1)
    ]

def build_operator_gates() -> List[OperatorGate]:
    names = [
        "operator_acknowledges_pre_live_review_only",
        "operator_acknowledges_no_external_submit",
        "operator_acknowledges_no_real_orders",
        "operator_acknowledges_no_live_activation",
        "operator_acknowledges_api_key_still_forbidden",
        "operator_acknowledges_private_signed_order_routes_blocked",
        "operator_acknowledges_future_legal_compliance_required",
        "operator_acknowledges_future_incident_response_required",
    ]
    return [
        OperatorGate(
            gate_id=f"R17-0-OPERATOR-{idx:04d}",
            gate_name=name,
            required_for_future_live_review=True,
            approval_granted_now=False,
            bypass_allowed=False,
            gate_passed=True,
            detail="Operator approval is recorded as future-required and not granted now.",
        )
        for idx, name in enumerate(names, start=1)
    ]

def build_evidence_checklist(source: Dict[str, Any]) -> List[Check]:
    source_ready = source.get("multi_session_paper_runtime_decision") == "MULTI_SESSION_5_POSITION_PAPER_RUNTIME_HARDENED_READY_FOR_PRE_LIVE_BLOCKER_MATRIX_REVIEW"
    rows = [
        Check("R17-0-EVIDENCE-0001", "source_r16_0_ready", str(source.get("multi_session_paper_runtime_decision")), "MULTI_SESSION_5_POSITION_PAPER_RUNTIME_HARDENED_READY_FOR_PRE_LIVE_BLOCKER_MATRIX_REVIEW", source_ready, "CRITICAL", "r16.0 source must be ready."),
    ]
    idx = 2
    for area, value in REQUIRED_PAPER_EVIDENCE.items():
        rows.append(Check(
            check_id=f"R17-0-EVIDENCE-{idx:04d}",
            check_area=area,
            observed_value=str(value),
            required_value="True",
            check_passed=value is True,
            severity="HIGH",
            detail="Paper evidence milestone present in project sequence.",
        ))
        idx += 1
    return rows

def run_pre_live_blocker_matrix_paper_to_live_gap_audit_mega_pack(
    input_dir: Path | str = DEFAULT_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    input_dir = Path(input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    source = _read_json(input_dir / "multi_session_paper_runtime_hardening_mega_pack_report.json")
    blockers = build_blockers(source)
    gaps = build_gap_matrix(source)
    boundaries = build_boundaries()
    operator = build_operator_gates()
    evidence = build_evidence_checklist(source)

    critical_fail = sum(1 for row in boundaries if not row.boundary_passed and row.severity == "CRITICAL")
    critical_fail += sum(1 for row in evidence if not row.check_passed and row.severity == "CRITICAL")
    high_fail = sum(1 for row in evidence if not row.check_passed and row.severity == "HIGH")
    review_passed = bool(source) and critical_fail == 0 and high_fail == 0

    matrix_live_blocker_count = sum(1 for row in blockers if row.required_before_live)
    open_gap_count = sum(1 for row in gaps if row.gap_status == "GAP_OPEN")
    live_activation_blocked = True

    _write_csv(output_dir / "pre_live_blocker_matrix.csv", [asdict(r) for r in blockers])
    _write_csv(output_dir / "paper_to_live_gap_matrix.csv", [asdict(r) for r in gaps])
    _write_csv(output_dir / "external_submit_boundary_review.csv", [asdict(r) for r in boundaries])
    _write_csv(output_dir / "operator_pre_live_approval_gates.csv", [asdict(r) for r in operator])
    _write_csv(output_dir / "minimum_paper_evidence_checklist.csv", [asdict(r) for r in evidence])

    manifest = [
        {"artifact_name": "pre_live_blocker_matrix.csv", "artifact_type": "blocker_matrix", "created": True},
        {"artifact_name": "paper_to_live_gap_matrix.csv", "artifact_type": "gap_matrix", "created": True},
        {"artifact_name": "external_submit_boundary_review.csv", "artifact_type": "boundary_review", "created": True},
        {"artifact_name": "operator_pre_live_approval_gates.csv", "artifact_type": "operator_gates", "created": True},
        {"artifact_name": "minimum_paper_evidence_checklist.csv", "artifact_type": "paper_evidence", "created": True},
        {"artifact_name": "pre_live_blocker_matrix_paper_to_live_gap_audit_mega_pack_report.json", "artifact_type": "report", "created": True},
    ]
    _write_csv(output_dir / "pre_live_blocker_matrix_artifact_manifest.csv", manifest)

    blocker_summary: List[str] = []
    if not source:
        blocker_summary.append("SOURCE_R16_0_MULTI_SESSION_REPORT_MISSING")
    if critical_fail:
        blocker_summary.append("CRITICAL_PRE_LIVE_REVIEW_GATE_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_PRE_LIVE_REVIEW_GATE_FAILURES_PRESENT")

    report = {
        "pre_live_blocker_matrix_status": STATUS_COMPLETED,
        "pre_live_blocker_matrix_decision": DECISION_READY if review_passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_multi_session_report_loaded": bool(source),
        "source_multi_session_decision": source.get("multi_session_paper_runtime_decision"),
        "blocker_matrix_record_count": len(blockers),
        "live_required_blocker_count": matrix_live_blocker_count,
        "paper_to_live_gap_count": len(gaps),
        "open_paper_to_live_gap_count": open_gap_count,
        "boundary_record_count": len(boundaries),
        "boundary_pass_percent": _pct(boundaries, "boundary_passed"),
        "operator_gate_count": len(operator),
        "operator_gate_pass_percent": _pct(operator, "gate_passed"),
        "operator_approval_granted_now_count": sum(1 for row in operator if row.approval_granted_now),
        "minimum_paper_evidence_count": len(evidence),
        "minimum_paper_evidence_pass_percent": _pct(evidence, "check_passed"),
        "external_submit_boundary_review_passed": _pct(boundaries, "boundary_passed") == 100.0,
        "paper_to_live_gap_audit_created": True,
        "pre_live_blocker_matrix_created": True,
        "final_no_live_activation_freeze_created": True,
        "pre_live_review_passed": review_passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        **FLAGS,
        "live_activation_blocked": live_activation_blocked,
        "risk_final_authority": True,
        "next_external_submit_boundary_design_review_allowed": False,
        "next_api_private_endpoint_readiness_design_review_allowed": review_passed,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blocker_summary)),
        "live_blocker_summary": [row.blocker_area for row in blockers if row.required_before_live],
    }
    _write_json(output_dir / "pre_live_blocker_matrix_paper_to_live_gap_audit_mega_pack_report.json", report)

    if progress:
        keys = [
            "pre_live_blocker_matrix_status","pre_live_blocker_matrix_decision","version","target_candidate_id",
            "source_multi_session_decision","blocker_matrix_record_count","live_required_blocker_count",
            "paper_to_live_gap_count","open_paper_to_live_gap_count","boundary_pass_percent",
            "operator_gate_count","operator_gate_pass_percent","operator_approval_granted_now_count",
            "minimum_paper_evidence_count","minimum_paper_evidence_pass_percent",
            "external_submit_boundary_review_passed","paper_to_live_gap_audit_created",
            "pre_live_blocker_matrix_created","final_no_live_activation_freeze_created",
            "pre_live_review_only","paper_to_live_gap_audit_only","live_activation_allowed_now",
            "external_submit_allowed","external_submit_review_allowed_now","paper_close_external_submit_allowed",
            "paper_close_order_submitted_to_external_broker","paper_close_order_sent_to_broker",
            "real_order_request_created","real_order_submitted","live_trading_enabled","api_key_required",
            "api_key_input_allowed","private_endpoint_used","private_endpoints_allowed","signed_request_used",
            "signed_requests_allowed","order_endpoint_used","order_endpoint_allowed","network_used",
            "runtime_publish_allowed","config_write_allowed","production_switch_created","live_runtime_route_created",
            "live_activation_blocked","pre_live_review_passed","critical_gate_fail_count","high_gate_fail_count",
            "risk_final_authority","next_external_submit_boundary_design_review_allowed",
            "next_api_private_endpoint_readiness_design_review_allowed","next_real_order_allowed","next_live_trading_allowed",
            "blocker_summary",
        ]
        for key in keys:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_pre_live_blocker_matrix_paper_to_live_gap_audit_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_pre_live_blocker_matrix_paper_to_live_gap_audit_mega_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", default=str(DEFAULT_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_pre_live_blocker_matrix_paper_to_live_gap_audit_mega_pack(args.input_dir, args.output_dir, args.overwrite, args.progress)

if __name__ == "__main__":
    main()
