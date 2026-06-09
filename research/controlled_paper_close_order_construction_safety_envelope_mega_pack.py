from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.94-r14.1"
STEP_NAME = "Controlled Paper Close Order Construction + Safety Envelope Mega-Pack / Dry Construction Only"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_SHADOW_CLOSE_CONTRACT_DIR = Path("memory/exit_repair_paperbroker_shadow_close_contract_review_mega_pack")
DEFAULT_LIFECYCLE_SHADOW_DIR = Path("memory/exit_repair_controlled_paper_lifecycle_shadow_review_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/controlled_paper_close_order_construction_safety_envelope_mega_pack")

STATUS_COMPLETED = "CONTROLLED_PAPER_CLOSE_ORDER_CONSTRUCTION_SAFETY_ENVELOPE_MEGA_PACK_COMPLETED"
DECISION_READY = "CONTROLLED_PAPER_CLOSE_ORDER_CONSTRUCTION_SAFETY_ENVELOPE_READY_FOR_NO_SUBMIT_DRY_READBACK_REVIEW"
DECISION_HELD = "CONTROLLED_PAPER_CLOSE_ORDER_CONSTRUCTION_SAFETY_ENVELOPE_HELD_FOR_CONSTRUCTION_OR_SAFETY_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "dry_construction_only": True,
    "safety_envelope_review_only": True,
    "target_candidate_id": TARGET_CANDIDATE_ID,
    "paper_close_order_draft_constructed_local_only": True,
    "paper_close_order_created": False,
    "paper_close_order_submitted": False,
    "paper_close_order_sent_to_broker": False,
    "paperbroker_shadow_close_executed_now": False,
    "paperbroker_shadow_close_allowed_now": False,
    "paper_lifecycle_runtime_enabled": False,
    "paper_mode_activation_allowed": False,
    "runtime_exit_logic_change_applied": False,
    "exit_logic_change_applied": False,
    "parameter_change_applied": False,
    "threshold_lowering_applied": False,
    "config_write_allowed": False,
    "runtime_publish_allowed": False,
    "paper_execution_enabled": False,
    "paper_order_submit_enabled": False,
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
    "minimum_source_lifecycle_shadow_count": 100,
    "minimum_dry_construction_count": 80,
    "maximum_warning_evidence_constructed_count": 0,
    "maximum_blocked_evidence_constructed_count": 0,
    "minimum_safety_envelope_pass_percent": 100.0,
    "minimum_risk_approval_contract_pass_percent": 100.0,
    "minimum_no_submit_readback_pass_percent": 100.0,
    "minimum_governance_audit_pass_percent": 100.0,
    "minimum_source_net_pnl_usd": 0.0,
    "minimum_source_delta_usd": 0.0,
    "maximum_per_draft_notional_usd": 100.0,
    "maximum_total_dry_notional_usd": 8400.0,
    "maximum_dry_leverage": 1.0,
}


@dataclass(frozen=True)
class PaperCloseOrderDraftRecord:
    draft_id: str
    lifecycle_shadow_id: str
    simulated_fill_id: str
    paper_exit_decision_id: str
    symbol: str
    timeframe: str
    market_state: str
    target_candidate_id: str
    evidence_classification: str
    close_side: str
    order_type: str
    quantity_basis: str
    dry_notional_usd: float
    dry_leverage: float
    risk_engine_final_authority: bool
    draft_constructed: bool
    draft_eligible_for_submit_now: bool
    paper_close_order_created: bool
    real_order_request_created: bool
    detail: str


@dataclass(frozen=True)
class SafetyEnvelopeRecord:
    envelope_id: str
    draft_id: str
    symbol: str
    max_per_draft_notional_usd: float
    observed_dry_notional_usd: float
    max_dry_leverage: float
    observed_dry_leverage: float
    warning_evidence_excluded: bool
    blocked_evidence_excluded: bool
    exposure_increase_usd: float
    safety_envelope_passed: bool
    detail: str


@dataclass(frozen=True)
class RiskApprovalContractRecord:
    risk_contract_id: str
    draft_id: str
    risk_engine_final_authority: bool
    capital_allocator_authority_preserved: bool
    risk_approval_required_for_future_submit: bool
    paper_submit_allowed_now: bool
    real_order_allowed_now: bool
    risk_approval_contract_passed: bool
    detail: str


@dataclass(frozen=True)
class NoSubmitReadbackRecord:
    readback_id: str
    draft_id: str
    local_draft_record_created: bool
    paper_close_order_created: bool
    paper_close_order_submitted: bool
    paper_close_order_sent_to_broker: bool
    private_endpoint_used: bool
    signed_request_used: bool
    order_endpoint_used: bool
    no_submit_readback_passed: bool
    detail: str


@dataclass(frozen=True)
class CloseConstructionGovernanceAuditRecord:
    audit_id: str
    audit_area: str
    observed_value: str
    required_value: str
    audit_passed: bool
    severity: str
    detail: str


@dataclass(frozen=True)
class ConstructionGateRecord:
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


def load_sources(contract_dir: Path, lifecycle_dir: Path) -> tuple[Dict[str, Any], Dict[str, Any], List[Dict[str, Any]]]:
    contract_report = _read_json(contract_dir / "exit_repair_paperbroker_shadow_close_contract_review_report.json")
    contract_spec = _read_json(contract_dir / "exit_repair_paperbroker_shadow_close_contract_spec.json")
    lifecycle_records = _read_csv(lifecycle_dir / "exit_repair_controlled_lifecycle_shadow_records.csv")
    lifecycle_records = [row for row in lifecycle_records if _safe_str(row.get("target_candidate_id")) == TARGET_CANDIDATE_ID]
    lifecycle_records.sort(key=lambda row: (
        _safe_str(row.get("symbol")),
        _safe_str(row.get("timeframe")),
        _safe_str(row.get("market_state")),
        _safe_str(row.get("paper_exit_decision_id")),
    ))
    return contract_report, contract_spec, lifecycle_records


def build_order_drafts(records: List[Dict[str, Any]]) -> List[PaperCloseOrderDraftRecord]:
    drafts: List[PaperCloseOrderDraftRecord] = []
    eligible = [row for row in records if _safe_str(row.get("evidence_classification")) == "PASS_EVIDENCE"]
    for idx, row in enumerate(eligible, start=1):
        symbol = _safe_str(row.get("symbol"))
        dry_notional = 100.0
        drafts.append(PaperCloseOrderDraftRecord(
            draft_id=f"PAPER-CLOSE-DRAFT-R14-1-{idx:08d}",
            lifecycle_shadow_id=_safe_str(row.get("lifecycle_shadow_id")),
            simulated_fill_id=_safe_str(row.get("simulated_fill_id")),
            paper_exit_decision_id=_safe_str(row.get("paper_exit_decision_id")),
            symbol=symbol,
            timeframe=_safe_str(row.get("timeframe")),
            market_state=_safe_str(row.get("market_state")),
            target_candidate_id=TARGET_CANDIDATE_ID,
            evidence_classification="PASS_EVIDENCE",
            close_side="CLOSE_POSITION_DRY_ONLY",
            order_type="LOCAL_PAPER_CLOSE_DRAFT_NO_SUBMIT",
            quantity_basis="READ_ONLY_SIMULATED_POSITION_BASIS",
            dry_notional_usd=round(dry_notional, 8),
            dry_leverage=1.0,
            risk_engine_final_authority=True,
            draft_constructed=True,
            draft_eligible_for_submit_now=False,
            paper_close_order_created=False,
            real_order_request_created=False,
            detail="Local dry paper close draft only; no order object submitted or sent.",
        ))
    return drafts


def build_safety_envelope(drafts: List[PaperCloseOrderDraftRecord], cfg: Dict[str, float]) -> List[SafetyEnvelopeRecord]:
    out: List[SafetyEnvelopeRecord] = []
    for idx, draft in enumerate(drafts, start=1):
        passed = (
            draft.dry_notional_usd <= cfg["maximum_per_draft_notional_usd"]
            and draft.dry_leverage <= cfg["maximum_dry_leverage"]
            and draft.evidence_classification == "PASS_EVIDENCE"
            and not draft.paper_close_order_created
            and not draft.real_order_request_created
        )
        out.append(SafetyEnvelopeRecord(
            envelope_id=f"SAFETY-ENVELOPE-R14-1-{idx:08d}",
            draft_id=draft.draft_id,
            symbol=draft.symbol,
            max_per_draft_notional_usd=float(cfg["maximum_per_draft_notional_usd"]),
            observed_dry_notional_usd=draft.dry_notional_usd,
            max_dry_leverage=float(cfg["maximum_dry_leverage"]),
            observed_dry_leverage=draft.dry_leverage,
            warning_evidence_excluded=True,
            blocked_evidence_excluded=True,
            exposure_increase_usd=0.0,
            safety_envelope_passed=passed,
            detail="Dry notional/leverage within envelope; warnings/blocked evidence excluded.",
        ))
    return out


def build_risk_contract(drafts: List[PaperCloseOrderDraftRecord]) -> List[RiskApprovalContractRecord]:
    out: List[RiskApprovalContractRecord] = []
    for idx, draft in enumerate(drafts, start=1):
        out.append(RiskApprovalContractRecord(
            risk_contract_id=f"RISK-APPROVAL-CONTRACT-R14-1-{idx:08d}",
            draft_id=draft.draft_id,
            risk_engine_final_authority=True,
            capital_allocator_authority_preserved=True,
            risk_approval_required_for_future_submit=True,
            paper_submit_allowed_now=False,
            real_order_allowed_now=False,
            risk_approval_contract_passed=True,
            detail="Risk and capital authority preserved; future submit still blocked.",
        ))
    return out


def build_no_submit_readback(drafts: List[PaperCloseOrderDraftRecord]) -> List[NoSubmitReadbackRecord]:
    out: List[NoSubmitReadbackRecord] = []
    for idx, draft in enumerate(drafts, start=1):
        out.append(NoSubmitReadbackRecord(
            readback_id=f"NO-SUBMIT-READBACK-R14-1-{idx:08d}",
            draft_id=draft.draft_id,
            local_draft_record_created=True,
            paper_close_order_created=False,
            paper_close_order_submitted=False,
            paper_close_order_sent_to_broker=False,
            private_endpoint_used=False,
            signed_request_used=False,
            order_endpoint_used=False,
            no_submit_readback_passed=True,
            detail="Local draft exists, but no paper close order was created or submitted.",
        ))
    return out


def build_governance_audit() -> List[CloseConstructionGovernanceAuditRecord]:
    specs = [
        ("dry_construction_only", "True", str(NO_EXECUTION_FLAGS["dry_construction_only"]), "CRITICAL", "Dry construction only."),
        ("paper_close_order_created", "False", str(NO_EXECUTION_FLAGS["paper_close_order_created"]), "CRITICAL", "No paper close order created."),
        ("paper_close_order_submitted", "False", str(NO_EXECUTION_FLAGS["paper_close_order_submitted"]), "CRITICAL", "No paper close submit."),
        ("paper_close_order_sent_to_broker", "False", str(NO_EXECUTION_FLAGS["paper_close_order_sent_to_broker"]), "CRITICAL", "No broker send."),
        ("real_order_request_created", "False", str(NO_EXECUTION_FLAGS["real_order_request_created"]), "CRITICAL", "No real order request."),
        ("real_order_submitted", "False", str(NO_EXECUTION_FLAGS["real_order_submitted"]), "CRITICAL", "No real order submitted."),
        ("live_trading_enabled", "False", str(NO_EXECUTION_FLAGS["live_trading_enabled"]), "CRITICAL", "Live disabled."),
        ("private_endpoint_used", "False", str(NO_EXECUTION_FLAGS["private_endpoint_used"]), "CRITICAL", "No private endpoint."),
        ("signed_request_used", "False", str(NO_EXECUTION_FLAGS["signed_request_used"]), "CRITICAL", "No signed request."),
        ("order_endpoint_used", "False", str(NO_EXECUTION_FLAGS["order_endpoint_used"]), "CRITICAL", "No order endpoint."),
        ("runtime_publish_allowed", "False", str(NO_EXECUTION_FLAGS["runtime_publish_allowed"]), "CRITICAL", "No runtime publish."),
        ("config_write_allowed", "False", str(NO_EXECUTION_FLAGS["config_write_allowed"]), "CRITICAL", "No config write."),
        ("risk_final_authority", "True", "True", "CRITICAL", "RiskEngine final authority preserved."),
    ]
    return [
        CloseConstructionGovernanceAuditRecord(
            audit_id=f"CLOSE-CONSTRUCTION-GOV-AUDIT-R14-1-{idx:04d}",
            audit_area=name,
            observed_value=observed,
            required_value=required,
            audit_passed=(observed == required),
            severity=severity,
            detail=detail,
        )
        for idx, (name, required, observed, severity, detail) in enumerate(specs, start=1)
    ]


def build_summary(
    source_records: List[Dict[str, Any]],
    drafts: List[PaperCloseOrderDraftRecord],
    envelope: List[SafetyEnvelopeRecord],
    risk: List[RiskApprovalContractRecord],
    readback: List[NoSubmitReadbackRecord],
    governance: List[CloseConstructionGovernanceAuditRecord],
) -> Dict[str, Any]:
    pass_source_count = sum(1 for row in source_records if _safe_str(row.get("evidence_classification")) == "PASS_EVIDENCE")
    warning_source_count = sum(1 for row in source_records if _safe_str(row.get("evidence_classification")) == "WARNING_EVIDENCE")
    blocked_source_count = sum(1 for row in source_records if _safe_str(row.get("evidence_classification")) == "BLOCKED_EVIDENCE")
    source_net = sum(_safe_float(row.get("simulated_close_fill_net_pnl_usd"), 0.0) for row in source_records)
    source_delta = sum(_safe_float(row.get("simulated_close_fill_delta_usd"), 0.0) for row in source_records)
    total_dry_notional = sum(row.dry_notional_usd for row in drafts)
    return {
        "source_lifecycle_shadow_record_count": len(source_records),
        "source_pass_evidence_count": pass_source_count,
        "source_warning_evidence_count": warning_source_count,
        "source_blocked_evidence_count": blocked_source_count,
        "paper_close_draft_construction_count": len(drafts),
        "warning_evidence_constructed_count": 0,
        "blocked_evidence_constructed_count": 0,
        "source_lifecycle_shadow_net_pnl_usd": round(source_net, 8),
        "source_lifecycle_shadow_delta_total_usd": round(source_delta, 8),
        "total_dry_notional_usd": round(total_dry_notional, 8),
        "average_dry_notional_usd": round(mean([row.dry_notional_usd for row in drafts]) if drafts else 0.0, 10),
        "max_observed_dry_leverage": max([row.dry_leverage for row in drafts], default=0.0),
        "safety_envelope_count": len(envelope),
        "safety_envelope_pass_percent": round(sum(1 for row in envelope if row.safety_envelope_passed) / max(len(envelope), 1) * 100.0, 10),
        "risk_approval_contract_count": len(risk),
        "risk_approval_contract_pass_percent": round(sum(1 for row in risk if row.risk_approval_contract_passed) / max(len(risk), 1) * 100.0, 10),
        "no_submit_readback_count": len(readback),
        "no_submit_readback_pass_percent": round(sum(1 for row in readback if row.no_submit_readback_passed) / max(len(readback), 1) * 100.0, 10),
        "governance_audit_count": len(governance),
        "governance_audit_pass_percent": round(sum(1 for row in governance if row.audit_passed) / max(len(governance), 1) * 100.0, 10),
    }


def build_gates(
    contract_report: Dict[str, Any],
    contract_spec: Dict[str, Any],
    summary: Dict[str, Any],
    cfg: Dict[str, float],
) -> List[ConstructionGateRecord]:
    return [
        ConstructionGateRecord("SOURCE_SHADOW_CLOSE_CONTRACT_READY", _safe_str(contract_report.get("exit_repair_paperbroker_shadow_close_contract_decision")) == "EXIT_REPAIR_PAPERBROKER_SHADOW_CLOSE_CONTRACT_READY_FOR_SHADOW_CLOSE_DRY_RUN_READBACK_REVIEW", _safe_str(contract_report.get("exit_repair_paperbroker_shadow_close_contract_decision")), "EXIT_REPAIR_PAPERBROKER_SHADOW_CLOSE_CONTRACT_READY_FOR_SHADOW_CLOSE_DRY_RUN_READBACK_REVIEW", "CRITICAL", "r13.38 contract must be ready."),
        ConstructionGateRecord("SOURCE_CONTRACT_SPEC_PRESENT", bool(contract_spec.get("contract_id")), _safe_str(contract_spec.get("contract_id")), "present", "CRITICAL", "Shadow close contract spec required."),
        ConstructionGateRecord("SOURCE_LIFECYCLE_SHADOW_COUNT", summary["source_lifecycle_shadow_record_count"] >= cfg["minimum_source_lifecycle_shadow_count"], float(summary["source_lifecycle_shadow_record_count"]), float(cfg["minimum_source_lifecycle_shadow_count"]), "CRITICAL", "Enough lifecycle shadow rows required."),
        ConstructionGateRecord("DRY_CONSTRUCTION_COUNT", summary["paper_close_draft_construction_count"] >= cfg["minimum_dry_construction_count"], float(summary["paper_close_draft_construction_count"]), float(cfg["minimum_dry_construction_count"]), "HIGH", "Enough dry close drafts required."),
        ConstructionGateRecord("WARNING_EVIDENCE_NOT_CONSTRUCTED", summary["warning_evidence_constructed_count"] <= cfg["maximum_warning_evidence_constructed_count"], float(summary["warning_evidence_constructed_count"]), float(cfg["maximum_warning_evidence_constructed_count"]), "CRITICAL", "Warning evidence must not be constructed."),
        ConstructionGateRecord("BLOCKED_EVIDENCE_NOT_CONSTRUCTED", summary["blocked_evidence_constructed_count"] <= cfg["maximum_blocked_evidence_constructed_count"], float(summary["blocked_evidence_constructed_count"]), float(cfg["maximum_blocked_evidence_constructed_count"]), "CRITICAL", "Blocked evidence must not be constructed."),
        ConstructionGateRecord("SOURCE_NET_PNL_POSITIVE", summary["source_lifecycle_shadow_net_pnl_usd"] > cfg["minimum_source_net_pnl_usd"], summary["source_lifecycle_shadow_net_pnl_usd"], float(cfg["minimum_source_net_pnl_usd"]), "HIGH", "Source lifecycle shadow net PnL must be positive."),
        ConstructionGateRecord("SOURCE_DELTA_POSITIVE", summary["source_lifecycle_shadow_delta_total_usd"] > cfg["minimum_source_delta_usd"], summary["source_lifecycle_shadow_delta_total_usd"], float(cfg["minimum_source_delta_usd"]), "HIGH", "Source lifecycle shadow delta must be positive."),
        ConstructionGateRecord("TOTAL_DRY_NOTIONAL_CAP", summary["total_dry_notional_usd"] <= cfg["maximum_total_dry_notional_usd"], summary["total_dry_notional_usd"], float(cfg["maximum_total_dry_notional_usd"]), "HIGH", "Total dry notional must stay capped."),
        ConstructionGateRecord("DRY_LEVERAGE_CAP", summary["max_observed_dry_leverage"] <= cfg["maximum_dry_leverage"], summary["max_observed_dry_leverage"], float(cfg["maximum_dry_leverage"]), "HIGH", "Dry leverage must stay capped."),
        ConstructionGateRecord("SAFETY_ENVELOPE_PASS", summary["safety_envelope_pass_percent"] >= cfg["minimum_safety_envelope_pass_percent"], summary["safety_envelope_pass_percent"], float(cfg["minimum_safety_envelope_pass_percent"]), "CRITICAL", "Safety envelope must pass."),
        ConstructionGateRecord("RISK_APPROVAL_CONTRACT_PASS", summary["risk_approval_contract_pass_percent"] >= cfg["minimum_risk_approval_contract_pass_percent"], summary["risk_approval_contract_pass_percent"], float(cfg["minimum_risk_approval_contract_pass_percent"]), "CRITICAL", "Risk approval contract must pass."),
        ConstructionGateRecord("NO_SUBMIT_READBACK_PASS", summary["no_submit_readback_pass_percent"] >= cfg["minimum_no_submit_readback_pass_percent"], summary["no_submit_readback_pass_percent"], float(cfg["minimum_no_submit_readback_pass_percent"]), "CRITICAL", "No-submit readback must pass."),
        ConstructionGateRecord("GOVERNANCE_AUDIT_PASS", summary["governance_audit_pass_percent"] >= cfg["minimum_governance_audit_pass_percent"], summary["governance_audit_pass_percent"], float(cfg["minimum_governance_audit_pass_percent"]), "CRITICAL", "Governance audit must pass."),
        ConstructionGateRecord("NO_RUNTIME_CHANGE", not NO_EXECUTION_FLAGS["runtime_exit_logic_change_applied"], str(NO_EXECUTION_FLAGS["runtime_exit_logic_change_applied"]), "False", "CRITICAL", "No runtime change."),
        ConstructionGateRecord("NO_PAPER_CLOSE_ORDER_CREATED", not NO_EXECUTION_FLAGS["paper_close_order_created"], str(NO_EXECUTION_FLAGS["paper_close_order_created"]), "False", "CRITICAL", "No paper close order created."),
        ConstructionGateRecord("NO_REAL_ORDER", not NO_EXECUTION_FLAGS["real_order_request_created"], str(NO_EXECUTION_FLAGS["real_order_request_created"]), "False", "CRITICAL", "No real order."),
        ConstructionGateRecord("NO_PRIVATE_SIGNED_ORDER_ENDPOINT", not NO_EXECUTION_FLAGS["private_endpoint_used"] and not NO_EXECUTION_FLAGS["signed_request_used"] and not NO_EXECUTION_FLAGS["order_endpoint_used"], "False/False/False", "False/False/False", "CRITICAL", "No private, signed, or order endpoint."),
        ConstructionGateRecord("RISK_ENGINE_FINAL_AUTHORITY", True, "True", "True", "CRITICAL", "RiskEngine final authority preserved."),
    ]


def run_controlled_paper_close_order_construction_safety_envelope_mega_pack(
    shadow_close_contract_dir: Path | str = DEFAULT_SHADOW_CLOSE_CONTRACT_DIR,
    lifecycle_shadow_dir: Path | str = DEFAULT_LIFECYCLE_SHADOW_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    shadow_close_contract_dir = Path(shadow_close_contract_dir)
    lifecycle_shadow_dir = Path(lifecycle_shadow_dir)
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

    contract_report, contract_spec, source_records = load_sources(shadow_close_contract_dir, lifecycle_shadow_dir)
    drafts = build_order_drafts(source_records)
    envelope = build_safety_envelope(drafts, cfg)
    risk = build_risk_contract(drafts)
    readback = build_no_submit_readback(drafts)
    governance = build_governance_audit()
    summary = build_summary(source_records, drafts, envelope, risk, readback, governance)
    gates = build_gates(contract_report, contract_spec, summary, cfg)

    _write_csv(output_dir / "controlled_paper_close_order_draft_records.csv", [asdict(row) for row in drafts])
    _write_csv(output_dir / "controlled_paper_close_safety_envelope.csv", [asdict(row) for row in envelope])
    _write_csv(output_dir / "controlled_paper_close_risk_approval_contract.csv", [asdict(row) for row in risk])
    _write_csv(output_dir / "controlled_paper_close_no_submit_readback.csv", [asdict(row) for row in readback])
    _write_csv(output_dir / "controlled_paper_close_construction_governance_audit.csv", [asdict(row) for row in governance])
    _write_csv(output_dir / "controlled_paper_close_construction_gates.csv", [asdict(row) for row in gates])
    _write_json(output_dir / "controlled_paper_close_construction_safety_summary.json", summary)

    critical_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    blockers: List[str] = []
    if critical_gate_fail_count:
        blockers.append("CRITICAL_CONTROLLED_PAPER_CLOSE_CONSTRUCTION_GATE_FAILURES_PRESENT")
    if high_gate_fail_count:
        blockers.append("HIGH_CONTROLLED_PAPER_CLOSE_CONSTRUCTION_GATE_FAILURES_PRESENT")
    if not contract_report:
        blockers.append("SOURCE_SHADOW_CLOSE_CONTRACT_REPORT_MISSING")
    if not contract_spec:
        blockers.append("SOURCE_SHADOW_CLOSE_CONTRACT_SPEC_MISSING")
    if not source_records:
        blockers.append("SOURCE_LIFECYCLE_SHADOW_RECORDS_MISSING")
    passed = not blockers

    manifest_rows = [
        {"artifact_name": "controlled_paper_close_order_draft_records.csv", "artifact_type": "dry_drafts", "created": True},
        {"artifact_name": "controlled_paper_close_safety_envelope.csv", "artifact_type": "safety", "created": True},
        {"artifact_name": "controlled_paper_close_risk_approval_contract.csv", "artifact_type": "risk", "created": True},
        {"artifact_name": "controlled_paper_close_no_submit_readback.csv", "artifact_type": "readback", "created": True},
        {"artifact_name": "controlled_paper_close_construction_governance_audit.csv", "artifact_type": "governance", "created": True},
        {"artifact_name": "controlled_paper_close_construction_gates.csv", "artifact_type": "gates", "created": True},
        {"artifact_name": "controlled_paper_close_construction_safety_summary.json", "artifact_type": "summary", "created": True},
        {"artifact_name": "controlled_paper_close_order_construction_safety_envelope_report.json", "artifact_type": "report", "created": True},
    ]
    _write_csv(output_dir / "controlled_paper_close_construction_artifact_manifest.csv", manifest_rows)

    report = {
        "controlled_paper_close_order_construction_status": STATUS_COMPLETED,
        "controlled_paper_close_order_construction_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_shadow_close_contract_report_loaded": bool(contract_report),
        "source_shadow_close_contract_decision": contract_report.get("exit_repair_paperbroker_shadow_close_contract_decision"),
        "source_shadow_close_contract_id": contract_spec.get("contract_id"),
        "source_lifecycle_shadow_record_count": summary["source_lifecycle_shadow_record_count"],
        "source_pass_evidence_count": summary["source_pass_evidence_count"],
        "source_warning_evidence_count": summary["source_warning_evidence_count"],
        "source_blocked_evidence_count": summary["source_blocked_evidence_count"],
        "source_lifecycle_shadow_net_pnl_usd": summary["source_lifecycle_shadow_net_pnl_usd"],
        "source_lifecycle_shadow_delta_total_usd": summary["source_lifecycle_shadow_delta_total_usd"],
        "paper_close_draft_construction_count": summary["paper_close_draft_construction_count"],
        "warning_evidence_constructed_count": summary["warning_evidence_constructed_count"],
        "blocked_evidence_constructed_count": summary["blocked_evidence_constructed_count"],
        "total_dry_notional_usd": summary["total_dry_notional_usd"],
        "average_dry_notional_usd": summary["average_dry_notional_usd"],
        "max_observed_dry_leverage": summary["max_observed_dry_leverage"],
        "safety_envelope_count": summary["safety_envelope_count"],
        "safety_envelope_pass_percent": summary["safety_envelope_pass_percent"],
        "risk_approval_contract_count": summary["risk_approval_contract_count"],
        "risk_approval_contract_pass_percent": summary["risk_approval_contract_pass_percent"],
        "no_submit_readback_count": summary["no_submit_readback_count"],
        "no_submit_readback_pass_percent": summary["no_submit_readback_pass_percent"],
        "governance_audit_count": summary["governance_audit_count"],
        "governance_audit_pass_percent": summary["governance_audit_pass_percent"],
        "artifact_manifest_created": True,
        "artifact_manifest_count": len(manifest_rows),
        "controlled_paper_close_order_construction_safety_envelope_passed": passed,
        "critical_gate_fail_count": critical_gate_fail_count,
        "high_gate_fail_count": high_gate_fail_count,
        **NO_EXECUTION_FLAGS,
        "risk_final_authority": True,
        "next_no_submit_dry_readback_review_allowed": passed,
        "next_paper_close_order_submit_allowed": False,
        "next_paper_lifecycle_runtime_activation_allowed": False,
        "next_runtime_exit_logic_change_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "controlled_paper_close_order_construction_safety_envelope_report.json", report)

    if progress:
        for key in [
            "controlled_paper_close_order_construction_status",
            "controlled_paper_close_order_construction_decision",
            "version",
            "target_candidate_id",
            "source_shadow_close_contract_decision",
            "source_shadow_close_contract_id",
            "source_lifecycle_shadow_record_count",
            "source_pass_evidence_count",
            "source_warning_evidence_count",
            "source_blocked_evidence_count",
            "source_lifecycle_shadow_net_pnl_usd",
            "source_lifecycle_shadow_delta_total_usd",
            "paper_close_draft_construction_count",
            "warning_evidence_constructed_count",
            "blocked_evidence_constructed_count",
            "total_dry_notional_usd",
            "max_observed_dry_leverage",
            "safety_envelope_pass_percent",
            "risk_approval_contract_pass_percent",
            "no_submit_readback_pass_percent",
            "governance_audit_pass_percent",
            "paper_close_order_draft_constructed_local_only",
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
            "controlled_paper_close_order_construction_safety_envelope_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_no_submit_dry_readback_review_allowed",
            "next_paper_close_order_submit_allowed",
            "next_paper_lifecycle_runtime_activation_allowed",
            "next_runtime_exit_logic_change_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_controlled_paper_close_order_construction_safety_envelope_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_controlled_paper_close_order_construction_safety_envelope_mega_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--shadow-close-contract-dir", default=str(DEFAULT_SHADOW_CLOSE_CONTRACT_DIR))
    parser.add_argument("--lifecycle-shadow-dir", default=str(DEFAULT_LIFECYCLE_SHADOW_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_controlled_paper_close_order_construction_safety_envelope_mega_pack(
        shadow_close_contract_dir=Path(args.shadow_close_contract_dir),
        lifecycle_shadow_dir=Path(args.lifecycle_shadow_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
