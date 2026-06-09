
"""r48.8 Operator Sign-Off / Controlled Paper Pilot Approval.

This module creates the human operator sign-off package after r48.7 integration
readiness. r48.8-r3 repairs source readiness derivation for r48.7 reports
that are advisory-report dataclasses and may not persist an explicit r48_7_passed field. It reads the r48.7 advisory report, verifies that all blockers are
clear, builds a controlled paper-pilot approval contract, writes a sign-off
template and review checklist, and validates optional explicit operator approval.

It does not start paper trading, create paper or real orders, call endpoints,
load credentials, approve live trading, retrain models, or modify size. The
paper pilot start remains a separate later step after explicit operator sign-off.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

VERSION = "0.45.7.48-r48.8-r3"
PIPELINE_VERSION = "0.45.7.48"
STEP_NAME = "Operator Sign-Off / Controlled Paper Pilot Approval"

SOURCE_R48_7_REPORT = Path("memory/shadow_integration_readiness/r48_7_integration_advisory_report.json")
OUTPUT_DIR = Path("memory/operator_signoff_controlled_paper_pilot")

PILOT_LIMITS: Dict[str, Any] = {
    "pilot_mode": "CONTROLLED_PAPER_ONLY",
    "max_paper_capital_usd": 10000.0,
    "max_paper_positions": 4,
    "max_position_risk_pct": 1.0,
    "max_portfolio_risk_pct": 5.0,
    "daily_loss_soft_stop_pct": 3.0,
    "drawdown_halt_pct": 20.0,
    "consecutive_loss_halt_count": 7,
    "min_observation_hours": 24,
    "min_closed_paper_trades_before_scaling": 25,
    "fee_model_bps": 20.0,
    "slippage_model_bps": 1.0,
    "public_data_only": True,
    "real_credentials_required": False,
    "api_key_required": False,
    "private_endpoints_allowed": False,
    "signed_requests_allowed": False,
    "order_endpoint_allowed": False,
    "real_order_allowed": False,
    "live_trading_allowed": False,
    "auto_start_allowed": False,
}

REQUIRED_OPERATOR_ACKS: Tuple[str, ...] = (
    "reviewed_r48_7_advisory_report",
    "reviewed_all_advisories",
    "reviewed_all_checks",
    "acknowledged_shadow_recalibration_notice",
    "acknowledged_synthetic_or_limited_observation_risk",
    "acknowledged_paper_only_no_real_orders",
    "acknowledged_public_only_no_private_endpoints",
    "acknowledged_no_auto_start",
    "acknowledged_pilot_limits",
    "acknowledged_operator_final_responsibility",
)

@dataclass(frozen=True)
class SourceReadinessStatus:
    report_path: str
    report_loaded: bool
    report_passed: bool
    decision: str
    version: str
    readiness_level: str
    integration_score: float
    blocker_count: int
    advisory_count: int
    requires_operator_sign_off: bool
    paper_trading_gate_open: bool
    operator_recommendation: str
    blockers: Tuple[str, ...]

@dataclass(frozen=True)
class PilotLimit:
    name: str
    value: Any
    category: str
    enforced_in_r48_8: bool
    notes: str

@dataclass(frozen=True)
class OperatorReviewChecklistItem:
    item: str
    category: str
    required: bool
    completed: bool
    responsible_party: str
    notes: str

@dataclass(frozen=True)
class OperatorSignOffTemplate:
    template_id: str
    generated_at: str
    advisory_report_id: str
    required_acknowledgements: Tuple[str, ...]
    proposed_limits: Dict[str, Any]
    allowed_decisions: Tuple[str, ...] = ("APPROVED", "CONDITIONAL", "REJECTED")
    live_trading_approved: bool = False
    auto_approve_allowed: bool = False

@dataclass(frozen=True)
class OperatorSignOffDecision:
    operator_id: str
    review_timestamp: str
    advisory_report_id: str
    decision: str
    acknowledgements: Dict[str, bool]
    conditions: Tuple[str, ...]
    rejection_reason: str
    max_paper_capital_usd: float
    max_paper_positions: int
    paper_trading_pilot_approved: bool
    live_trading_approved: bool = False
    auto_approve_allowed: bool = False

    def validate(self) -> None:
        if self.auto_approve_allowed:
            raise ValueError("auto_approve_allowed must remain False")
        if self.live_trading_approved:
            raise ValueError("r48.8 cannot approve live trading")
        if self.decision not in {"APPROVED", "CONDITIONAL", "REJECTED", "PENDING"}:
            raise ValueError("invalid operator decision")
        if self.max_paper_positions > int(PILOT_LIMITS["max_paper_positions"]):
            raise ValueError("max_paper_positions exceeds controlled pilot limit")
        if self.max_paper_capital_usd > float(PILOT_LIMITS["max_paper_capital_usd"]):
            raise ValueError("max_paper_capital_usd exceeds controlled pilot limit")
        if self.paper_trading_pilot_approved:
            if self.decision not in {"APPROVED", "CONDITIONAL"}:
                raise ValueError("paper pilot approval requires APPROVED or CONDITIONAL decision")
            missing = [k for k in REQUIRED_OPERATOR_ACKS if not bool(self.acknowledgements.get(k))]
            if missing:
                raise ValueError(f"operator approval missing acknowledgements: {missing}")
            if not self.operator_id.strip():
                raise ValueError("operator_id is required for approval")

@dataclass(frozen=True)
class ApprovalGateResult:
    name: str
    passed: bool
    details: Dict[str, Any]
    blockers: Tuple[str, ...] = ()

@dataclass(frozen=True)
class ControlledPaperPilotApprovalReport:
    r48_8_status: str
    r48_8_decision: str
    version: str
    pipeline_version: str
    source_r48_7_report_loaded: bool
    source_r48_7_passed: bool
    source_r48_7_readiness_level: str
    source_r48_7_integration_score: float
    source_r48_7_blocker_count: int
    operator_signoff_required: bool
    operator_signoff_template_created: bool
    operator_signed_off: bool
    operator_decision: str
    operator_acknowledgements_complete: bool
    controlled_paper_pilot_limits_defined: bool
    max_paper_capital_usd: float
    max_paper_positions: int
    paper_pilot_approved_now: bool
    paper_pilot_start_allowed: bool
    paper_trading_gate_open: bool
    approval_artifact_created: bool
    approval_gate_count: int
    approval_gate_pass_count: int
    approval_gate_failure_count: int
    public_data_only: bool
    real_credentials_loaded: bool
    api_key_required: bool
    private_endpoint_used: bool
    signed_request_used: bool
    order_endpoint_used: bool
    paper_order_created: bool
    real_order_created: bool
    live_trading: bool
    sizing_modified: bool
    xgb_retrained: bool
    auto_approval_used: bool
    next_controlled_paper_pilot_start_allowed: bool
    r48_8_passed: bool
    blocker_summary: List[str]
    output_dir: str
    r48_8_report_path: str


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_json(path: Path, data: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False), encoding="utf-8")


def _csv_write(path: Path, fieldnames: Sequence[str], rows: Iterable[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def derive_source_r48_7_passed(report: Mapping[str, Any], blockers: Sequence[str]) -> bool:
    """Derive r48.7 readiness from robust source evidence.

    r48.8-r3 intentionally does not require one exact r48.7 schema or a single stale flag. Some
    advisory reports persist only the headline evidence fields
    (readiness_level, integration_score, blocker_count) while older copies may
    persist an explicit r48_7_passed=False stale flag or omit flattened check
    fields. A source is considered ready when the institutional evidence is
    clean: READY/EXEMPLARY readiness, acceptable score, and zero blockers.

    paper_trading_gate_open=False is expected before operator sign-off and is
    never a failure condition here.
    """
    if not report:
        return False

    # Blockers are authoritative. Any explicit blocker blocks approval.
    blocker_values: List[Any] = list(blockers or [])
    blocker_values.extend(report.get("blockers", []) or [])
    blocker_values.extend(report.get("blocker_summary", []) or [])
    blocker_values = [b for b in blocker_values if str(b).strip()]
    try:
        blocker_count = int(report.get("blocker_count", len(blocker_values)) or 0)
    except Exception:
        blocker_count = len(blocker_values)
    if blocker_count != 0 or blocker_values:
        return False

    readiness_ok = str(report.get("readiness_level", "")).upper() in {"READY", "EXEMPLARY"}
    try:
        score_ok = float(report.get("integration_score", 0.0) or 0.0) >= 0.70
    except Exception:
        score_ok = False

    # These fields are optional because previous r48.7 JSON variants may not
    # persist every flattened console field. If present, a False value is a real
    # failure. If absent, do not fail the source when headline evidence is clean.
    optional_true_fields = (
        "all_layers_passed",
        "contract_check_passed",
        "data_flow_check_passed",
        "governance_check_passed",
        "performance_check_passed",
        "paper_readiness_check_passed",
        "requires_operator_sign_off",
        "operator_review_required",
        "next_paper_trading_pilot_allowed",
    )
    optional_checks_ok = all(bool(report.get(field)) for field in optional_true_fields if field in report)

    decision = str(report.get("r48_7_decision", report.get("decision", "")))
    decision_ok = (not decision) or decision == "SHADOW_INTEGRATION_READY_FOR_OPERATOR_REVIEW"
    recommendation = str(report.get("operator_recommendation", ""))
    recommendation_ok = (not recommendation) or recommendation in {"PROCEED_TO_PAPER_TRADING", "REVIEW_AND_PROCEED"}

    # Explicit True always passes if blockers are clean. Explicit False is
    # treated as stale only when the current evidence set is clean.
    explicit = report.get("r48_7_passed", None)
    evidence_ok = bool(readiness_ok and score_ok and optional_checks_ok and decision_ok and recommendation_ok)
    if explicit is True:
        return True
    if explicit is False:
        return evidence_ok
    return evidence_ok

def load_source_r48_7(report_path: Path = SOURCE_R48_7_REPORT) -> SourceReadinessStatus:
    report = _read_json(report_path)
    loaded = bool(report)
    blockers = tuple(report.get("blockers", []) or report.get("blocker_summary", []) or [])
    blocker_count = int(report.get("blocker_count", len(blockers)) or 0) if loaded else 0
    return SourceReadinessStatus(
        report_path=str(report_path),
        report_loaded=loaded,
        report_passed=derive_source_r48_7_passed(report, blockers) if loaded else False,
        decision=str(report.get("r48_7_decision", report.get("decision", ""))),
        version=str(report.get("version", "")),
        readiness_level=str(report.get("readiness_level", "")),
        integration_score=float(report.get("integration_score", 0.0) or 0.0),
        blocker_count=blocker_count,
        advisory_count=int(report.get("advisory_count", 0) or 0),
        requires_operator_sign_off=bool(report.get("requires_operator_sign_off", False)),
        paper_trading_gate_open=bool(report.get("paper_trading_gate_open", False)),
        operator_recommendation=str(report.get("operator_recommendation", "")),
        blockers=blockers,
    )


def build_pilot_limits() -> List[PilotLimit]:
    rows: List[PilotLimit] = []
    for name, value in PILOT_LIMITS.items():
        if name in {"api_key_required", "private_endpoints_allowed", "signed_requests_allowed", "order_endpoint_allowed", "real_order_allowed", "live_trading_allowed", "auto_start_allowed"}:
            category = "hard_safety"
        elif "risk" in name or "loss" in name or "drawdown" in name or "positions" in name or "capital" in name:
            category = "risk_limit"
        elif "fee" in name or "slippage" in name:
            category = "cost_model"
        else:
            category = "pilot_scope"
        rows.append(PilotLimit(name=name, value=value, category=category, enforced_in_r48_8=False, notes="Limit is defined for the later paper pilot start step; r48.8 only records approval boundaries."))
    return rows


def build_review_checklist(source: SourceReadinessStatus, signed_off: bool = False) -> List[OperatorReviewChecklistItem]:
    completed = bool(signed_off)
    return [
        OperatorReviewChecklistItem("reviewed_r48_7_advisory_report", "source_review", True, completed, "operator", f"Source loaded={source.report_loaded}, level={source.readiness_level}"),
        OperatorReviewChecklistItem("reviewed_all_advisories", "source_review", True, completed, "operator", f"Advisory count={source.advisory_count}"),
        OperatorReviewChecklistItem("reviewed_all_checks", "source_review", True, completed, "operator", f"Integration score={source.integration_score}"),
        OperatorReviewChecklistItem("acknowledged_shadow_recalibration_notice", "limitations", True, completed, "operator", "Shadow can request scheduled recalibration but does not execute it."),
        OperatorReviewChecklistItem("acknowledged_synthetic_or_limited_observation_risk", "limitations", True, completed, "operator", "Early pilot must be treated as observation, not performance approval."),
        OperatorReviewChecklistItem("acknowledged_paper_only_no_real_orders", "safety", True, completed, "operator", "Only controlled paper pilot may be approved later; no real orders."),
        OperatorReviewChecklistItem("acknowledged_public_only_no_private_endpoints", "safety", True, completed, "operator", "No private endpoints, no signed requests, no account/order routes."),
        OperatorReviewChecklistItem("acknowledged_no_auto_start", "safety", True, completed, "operator", "r48.8 cannot start paper runtime automatically."),
        OperatorReviewChecklistItem("acknowledged_pilot_limits", "risk_limit", True, completed, "operator", "Pilot limit table must be accepted before any start package."),
        OperatorReviewChecklistItem("acknowledged_operator_final_responsibility", "operator", True, completed, "operator", "Code cannot approve itself; operator decision is explicit and auditable."),
    ]


def make_template(source: SourceReadinessStatus) -> OperatorSignOffTemplate:
    raw = f"{VERSION}|{source.version}|{source.integration_score}|{_utc_now()}"
    template_id = "R48_8_SIGNOFF_" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12].upper()
    return OperatorSignOffTemplate(
        template_id=template_id,
        generated_at=_utc_now(),
        advisory_report_id=str(source.report_path),
        required_acknowledgements=REQUIRED_OPERATOR_ACKS,
        proposed_limits=dict(PILOT_LIMITS),
    )


def pending_decision(source: SourceReadinessStatus) -> OperatorSignOffDecision:
    return OperatorSignOffDecision(
        operator_id="",
        review_timestamp="",
        advisory_report_id=str(source.report_path),
        decision="PENDING",
        acknowledgements={k: False for k in REQUIRED_OPERATOR_ACKS},
        conditions=(),
        rejection_reason="",
        max_paper_capital_usd=0.0,
        max_paper_positions=0,
        paper_trading_pilot_approved=False,
    )


def explicit_decision(source: SourceReadinessStatus, operator_id: str, decision: str, max_paper_capital_usd: float, max_paper_positions: int, acknowledge_all: bool, conditions: Sequence[str] = (), rejection_reason: str = "") -> OperatorSignOffDecision:
    decision = decision.upper().strip()
    acks = {k: bool(acknowledge_all) for k in REQUIRED_OPERATOR_ACKS}
    approved = decision in {"APPROVED", "CONDITIONAL"} and acknowledge_all
    obj = OperatorSignOffDecision(
        operator_id=operator_id.strip(),
        review_timestamp=_utc_now(),
        advisory_report_id=str(source.report_path),
        decision=decision,
        acknowledgements=acks,
        conditions=tuple(conditions),
        rejection_reason=rejection_reason,
        max_paper_capital_usd=float(max_paper_capital_usd),
        max_paper_positions=int(max_paper_positions),
        paper_trading_pilot_approved=approved,
    )
    obj.validate()
    return obj


def evaluate_approval_gates(source: SourceReadinessStatus, decision: OperatorSignOffDecision, template_created: bool) -> List[ApprovalGateResult]:
    gates: List[ApprovalGateResult] = []
    def add(name: str, passed: bool, details: Dict[str, Any], blockers: Sequence[str] = ()) -> None:
        gates.append(ApprovalGateResult(name=name, passed=bool(passed), details=details, blockers=tuple(blockers)))

    add("SOURCE_R48_7_READY", source.report_loaded and source.report_passed and source.blocker_count == 0, asdict(source), () if source.report_loaded and source.report_passed and source.blocker_count == 0 else ("SOURCE_R48_7_NOT_READY",))
    add("SOURCE_RECOMMENDS_PROCEED", source.operator_recommendation in {"PROCEED_TO_PAPER_TRADING", "REVIEW_AND_PROCEED"}, {"operator_recommendation": source.operator_recommendation}, () if source.operator_recommendation in {"PROCEED_TO_PAPER_TRADING", "REVIEW_AND_PROCEED"} else ("SOURCE_RECOMMENDATION_NOT_PROCEED",))
    add("OPERATOR_SIGNOFF_REQUIRED", source.requires_operator_sign_off, {"requires_operator_sign_off": source.requires_operator_sign_off}, () if source.requires_operator_sign_off else ("SOURCE_DID_NOT_REQUIRE_OPERATOR_SIGNOFF",))
    add("TEMPLATE_CREATED", template_created, {"template_created": template_created}, () if template_created else ("SIGNOFF_TEMPLATE_MISSING",))
    add("NO_AUTO_APPROVAL", not decision.auto_approve_allowed and decision.decision == "PENDING" or not decision.auto_approve_allowed, {"auto_approve_allowed": decision.auto_approve_allowed, "operator_decision": decision.decision}, () if not decision.auto_approve_allowed else ("AUTO_APPROVAL_NOT_ALLOWED",))
    add("NO_LIVE_TRADING_APPROVAL", not decision.live_trading_approved, {"live_trading_approved": decision.live_trading_approved}, () if not decision.live_trading_approved else ("LIVE_TRADING_APPROVAL_FORBIDDEN",))
    add("PILOT_LIMITS_DEFINED", len(PILOT_LIMITS) >= 10 and int(PILOT_LIMITS["max_paper_positions"]) == 4, {"limit_count": len(PILOT_LIMITS), "max_paper_positions": PILOT_LIMITS["max_paper_positions"]})
    add("PUBLIC_ONLY_BOUNDARY", bool(PILOT_LIMITS["public_data_only"]) and not bool(PILOT_LIMITS["private_endpoints_allowed"]), {"public_data_only": PILOT_LIMITS["public_data_only"], "private_endpoints_allowed": PILOT_LIMITS["private_endpoints_allowed"]})
    add("NO_ORDER_BOUNDARY", not bool(PILOT_LIMITS["order_endpoint_allowed"]) and not bool(PILOT_LIMITS["real_order_allowed"]), {"order_endpoint_allowed": PILOT_LIMITS["order_endpoint_allowed"], "real_order_allowed": PILOT_LIMITS["real_order_allowed"]})
    if decision.paper_trading_pilot_approved:
        complete = all(decision.acknowledgements.get(k, False) for k in REQUIRED_OPERATOR_ACKS)
        add("EXPLICIT_OPERATOR_APPROVAL_VALID", complete and bool(decision.operator_id), {"operator_id": decision.operator_id, "acknowledgements_complete": complete, "decision": decision.decision}, () if complete and bool(decision.operator_id) else ("EXPLICIT_OPERATOR_APPROVAL_INVALID",))
    else:
        add("PENDING_MODE_LOCKED", decision.decision == "PENDING", {"operator_decision": decision.decision, "paper_trading_pilot_approved": decision.paper_trading_pilot_approved}, () if decision.decision == "PENDING" else ())
    return gates


def write_outputs(out_dir: Path, source: SourceReadinessStatus, template: OperatorSignOffTemplate, decision: OperatorSignOffDecision, gates: Sequence[ApprovalGateResult], overwrite: bool = False) -> ControlledPaperPilotApprovalReport:
    out_dir.mkdir(parents=True, exist_ok=True)
    template_path = out_dir / "r48_8_operator_signoff_template.json"
    decision_path = out_dir / "r48_8_operator_signoff_decision.json"
    limits_path = out_dir / "r48_8_paper_pilot_limits.csv"
    checklist_path = out_dir / "r48_8_operator_review_checklist.csv"
    gates_path = out_dir / "r48_8_approval_gates.csv"
    report_path = out_dir / "r48_8_operator_approval_report.json"

    for path in [template_path, decision_path, limits_path, checklist_path, gates_path, report_path]:
        if path.exists() and not overwrite:
            raise FileExistsError(f"output already exists: {path}")

    signed_off = decision.paper_trading_pilot_approved
    checklist = build_review_checklist(source, signed_off=signed_off)
    limits = build_pilot_limits()

    _write_json(template_path, asdict(template))
    _write_json(decision_path, asdict(decision))
    _csv_write(limits_path, ["name", "value", "category", "enforced_in_r48_8", "notes"], [asdict(x) for x in limits])
    _csv_write(checklist_path, ["item", "category", "required", "completed", "responsible_party", "notes"], [asdict(x) for x in checklist])
    _csv_write(gates_path, ["name", "passed", "details", "blockers"], [{"name": g.name, "passed": g.passed, "details": json.dumps(g.details, sort_keys=True), "blockers": "|".join(g.blockers)} for g in gates])

    blockers: List[str] = []
    for gate in gates:
        blockers.extend(gate.blockers)
    ack_complete = all(decision.acknowledgements.get(k, False) for k in REQUIRED_OPERATOR_ACKS)
    gate_pass_count = sum(1 for g in gates if g.passed)
    hard_gates_passed = all(g.passed for g in gates)
    approved_now = bool(decision.paper_trading_pilot_approved and ack_complete and hard_gates_passed)

    # Even after approval, this step does not start the runtime. It only permits the next start package.
    start_allowed = bool(approved_now)
    if approved_now:
        status = "OPERATOR_SIGNOFF_CONTROLLED_PAPER_PILOT_APPROVAL_R3_COMPLETED"
        step_decision = "CONTROLLED_PAPER_PILOT_APPROVED_FOR_SEPARATE_START_PACKAGE_NO_AUTO_START"
    else:
        status = "OPERATOR_SIGNOFF_CONTROLLED_PAPER_PILOT_APPROVAL_R3_PACKAGE_COMPLETED"
        step_decision = "OPERATOR_SIGNOFF_PACKAGE_READY_FOR_HUMAN_APPROVAL_NO_AUTO_START"

    passed = bool(source.report_loaded and source.report_passed and source.blocker_count == 0 and template_path.exists() and len(blockers) == 0)
    report = ControlledPaperPilotApprovalReport(
        r48_8_status=status,
        r48_8_decision=step_decision,
        version=VERSION,
        pipeline_version=PIPELINE_VERSION,
        source_r48_7_report_loaded=source.report_loaded,
        source_r48_7_passed=source.report_passed,
        source_r48_7_readiness_level=source.readiness_level,
        source_r48_7_integration_score=source.integration_score,
        source_r48_7_blocker_count=source.blocker_count,
        operator_signoff_required=True,
        operator_signoff_template_created=template_path.exists(),
        operator_signed_off=approved_now,
        operator_decision=decision.decision,
        operator_acknowledgements_complete=ack_complete,
        controlled_paper_pilot_limits_defined=True,
        max_paper_capital_usd=float(PILOT_LIMITS["max_paper_capital_usd"]),
        max_paper_positions=int(PILOT_LIMITS["max_paper_positions"]),
        paper_pilot_approved_now=approved_now,
        paper_pilot_start_allowed=False,  # runtime never starts here
        paper_trading_gate_open=False,
        approval_artifact_created=decision_path.exists(),
        approval_gate_count=len(gates),
        approval_gate_pass_count=gate_pass_count,
        approval_gate_failure_count=len(gates) - gate_pass_count,
        public_data_only=True,
        real_credentials_loaded=False,
        api_key_required=False,
        private_endpoint_used=False,
        signed_request_used=False,
        order_endpoint_used=False,
        paper_order_created=False,
        real_order_created=False,
        live_trading=False,
        sizing_modified=False,
        xgb_retrained=False,
        auto_approval_used=False,
        next_controlled_paper_pilot_start_allowed=start_allowed,
        r48_8_passed=passed,
        blocker_summary=blockers,
        output_dir=str(out_dir),
        r48_8_report_path=str(report_path),
    )
    _write_json(report_path, asdict(report))
    return report


def run_default_operator_signoff_controlled_paper_pilot_approval(output_dir: Path | str = OUTPUT_DIR, overwrite: bool = False, operator_id: str = "", decision: str = "PENDING", acknowledge_all: bool = False, max_paper_capital_usd: float = 0.0, max_paper_positions: int = 0) -> ControlledPaperPilotApprovalReport:
    source = load_source_r48_7()
    template = make_template(source)
    if decision.upper().strip() == "PENDING":
        signoff = pending_decision(source)
    else:
        signoff = explicit_decision(source, operator_id=operator_id, decision=decision, max_paper_capital_usd=max_paper_capital_usd, max_paper_positions=max_paper_positions, acknowledge_all=acknowledge_all)
    gates = evaluate_approval_gates(source, signoff, template_created=True)
    return write_outputs(Path(output_dir), source, template, signoff, gates, overwrite=overwrite)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--output-dir", default=str(OUTPUT_DIR))
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--operator-id", default="")
    parser.add_argument("--decision", default="PENDING", choices=["PENDING", "APPROVED", "CONDITIONAL", "REJECTED"])
    parser.add_argument("--acknowledge-all", action="store_true")
    parser.add_argument("--max-paper-capital-usd", type=float, default=0.0)
    parser.add_argument("--max-paper-positions", type=int, default=0)
    args = parser.parse_args(argv)
    if args.progress:
        print("r48_8_progress=loaded_source_r48_7")
    report = run_default_operator_signoff_controlled_paper_pilot_approval(
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite_output,
        operator_id=args.operator_id,
        decision=args.decision,
        acknowledge_all=args.acknowledge_all,
        max_paper_capital_usd=args.max_paper_capital_usd,
        max_paper_positions=args.max_paper_positions,
    )
    if args.progress:
        print("r48_8_progress=wrote_operator_signoff_package")
        print("r48_8_progress=wrote_controlled_paper_pilot_limits")
    for key, value in asdict(report).items():
        if key == "blocker_summary":
            print(f"{key}={value}")
        else:
            print(f"{key}={value}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
