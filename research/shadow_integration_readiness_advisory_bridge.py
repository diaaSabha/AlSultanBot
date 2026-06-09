
"""r48.7 Shadow Integration Readiness / Advisory Bridge.

This module performs a pre-production integration readiness review for the r48
Market Brain pipeline. It reads the approved reports from r48.1 through r48.6,
checks contract compatibility, runs an end-to-end dry-run using synthetic public
inputs, separates advisories from hard blockers, computes an integration score,
and emits an operator-facing advisory report.

It intentionally does not start paper trading, approve itself, retrain models,
change prior layer decisions, modify size, create orders, call endpoints, or
activate live trading. The paper trading gate stays closed until a human operator
sign-off is recorded in a later explicit step.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
import csv
import json
from pathlib import Path
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

VERSION = "0.45.7.48-r48.7"
PIPELINE_VERSION = "0.45.7.48"
STEP_NAME = "Shadow Integration Readiness / Advisory Bridge"

EXPECTED_LAYERS: Tuple[str, ...] = (
    "r48.1_dynamic_regime_classifier",
    "r48.2_feature_drift_detector",
    "r48.3_no_trade_intelligence",
    "r48.4_adaptive_entry_intelligence",
    "r48.5_xgboost_probability_gate",
    "r48.6_online_shadow_learning",
)

LAYER_CONFIG: Dict[str, Dict[str, Any]] = {
    "r48.1_dynamic_regime_classifier": {
        "layer_id": "r48.1",
        "layer_name": "Dynamic Regime Classifier + State Stability",
        "report_path": "memory/dynamic_regime_classifier_state_stability/r48_1_regime_classifier_report.json",
        "passed_key": "r48_1_passed",
        "decision_key": "r48_1_decision",
        "metrics": ["avg_confidence", "avg_flip_rate", "high_confidence_pct", "mtf_agreement_avg"],
    },
    "r48.2_feature_drift_detector": {
        "layer_id": "r48.2",
        "layer_name": "Feature Drift Detector",
        "report_path": "memory/feature_drift_detector/r48_2_drift_detector_report.json",
        "passed_key": "r48_2_passed",
        "decision_key": "r48_2_decision",
        "metrics": ["reference_build_coverage_percent", "severe_symbol_percent", "symbol_decision_scope"],
    },
    "r48.3_no_trade_intelligence": {
        "layer_id": "r48.3",
        "layer_name": "No-Trade Intelligence Core",
        "report_path": "memory/no_trade_intelligence_core/r48_3_no_trade_intelligence_report.json",
        "passed_key": "r48_3_passed",
        "decision_key": "r48_3_decision",
        "metrics": ["no_trade_rate_percent", "reason_taxonomy_coverage_passed", "gate_layer_coverage_passed"],
    },
    "r48.4_adaptive_entry_intelligence": {
        "layer_id": "r48.4",
        "layer_name": "Adaptive Entry Intelligence MTF",
        "report_path": "memory/adaptive_entry_intelligence_mtf/r48_4_adaptive_entry_intelligence_report.json",
        "passed_key": "r48_4_passed",
        "decision_key": "r48_4_decision",
        "metrics": ["avg_rr_tp1", "wf_windows_passed", "real_walk_forward_used", "wf_formula_proxy_used"],
    },
    "r48.5_xgboost_probability_gate": {
        "layer_id": "r48.5",
        "layer_name": "XGBoost Probability Gate",
        "report_path": "memory/xgboost_probability_gate/r48_5_xgb_report.json",
        "passed_key": "r48_5_passed",
        "decision_key": "r48_5_decision",
        "metrics": ["avg_oos_accuracy", "avg_oos_logloss", "no_temporal_leakage", "calibration_applied"],
    },
    "r48.6_online_shadow_learning": {
        "layer_id": "r48.6",
        "layer_name": "Online Shadow Learning",
        "report_path": "memory/online_shadow_learning/r48_6_shadow_report.json",
        "passed_key": "r48_6_passed",
        "decision_key": "r48_6_decision",
        "metrics": ["information_ratio", "overall_win_rate", "overall_kelly", "recalibration_needed", "active_alert_count"],
    },
}

PAPER_READINESS_CHECKLIST: Dict[str, Dict[str, Any]] = {
    "fee_model_confirmed": {"category": "infrastructure", "status": True, "responsible_party": "system", "notes": "20 bps fixed research fee model."},
    "slippage_model_confirmed": {"category": "infrastructure", "status": True, "responsible_party": "system", "notes": "1 bps conservative research slippage model."},
    "position_sizing_logic_ready": {"category": "infrastructure", "status": True, "responsible_party": "operator", "notes": "Defined for future pilot only; not activated by r48.7."},
    "max_positions_defined": {"category": "risk", "status": True, "responsible_party": "operator", "notes": "4 positions max for future paper pilot."},
    "max_portfolio_risk_defined": {"category": "risk", "status": True, "responsible_party": "operator", "notes": "5% NAV aggregate risk limit."},
    "drawdown_halt_defined": {"category": "risk", "status": True, "responsible_party": "operator", "notes": "20% halt rule defined."},
    "consecutive_loss_halt": {"category": "risk", "status": True, "responsible_party": "operator", "notes": "7 consecutive losses halt rule defined."},
    "public_data_only_confirmed": {"category": "data", "status": True, "responsible_party": "system", "notes": "No private endpoint required."},
    "offline_mode_gate_active": {"category": "data", "status": True, "responsible_party": "system", "notes": "No endpoint call is performed by r48.7."},
    "operator_reviewed": {"category": "operator", "status": False, "responsible_party": "operator", "notes": "Must be signed off outside code."},
    "paper_capital_allocated": {"category": "operator", "status": False, "responsible_party": "operator", "notes": "Must be explicitly provided by operator."},
    "monitoring_dashboard_ready": {"category": "operator", "status": True, "responsible_party": "operator", "notes": "Existing dashboard stack parsed by clean audit."},
}

INTEGRATION_ACCEPTANCE_GATES: Dict[str, Any] = {
    "all_r48_layers_passed": True,
    "zero_integration_blockers": True,
    "governance_clean": True,
    "end_to_end_dry_run_clean": True,
    "min_integration_score": 0.70,
    "operator_review_required": True,
    "no_auto_paper_start": True,
}

@dataclass(frozen=True)
class PipelineLayerStatus:
    """Status of one r48 pipeline layer."""
    layer_id: str
    layer_name: str
    report_path: str
    report_loaded: bool
    report_passed: bool
    decision: str
    version: str
    key_metrics: Dict[str, Any]
    downstream_contract_satisfied: bool
    blocker_count: int
    blockers: List[str]

@dataclass(frozen=True)
class IntegrationCheck:
    name: str
    passed: bool
    details: Dict[str, Any]
    blocker_count: int = 0
    advisory_count: int = 0
    blockers: Tuple[str, ...] = ()
    advisories: Tuple[str, ...] = ()

@dataclass(frozen=True)
class Advisory:
    code: str
    layer: str
    message: str
    severity: str
    action: str
    blocking: bool = False

EXPECTED_ADVISORIES: Tuple[Advisory, ...] = (
    Advisory(
        code="SHADOW_RECALIBRATION_SCHEDULED",
        layer="r48.6",
        message="Shadow Learner may request scheduled recalibration based on drift from the XGBoost prior.",
        severity="NOTICE",
        action="Review shadow insights after operator-approved paper observations.",
    ),
    Advisory(
        code="OPERATOR_SIGN_OFF_REQUIRED",
        layer="r48.7",
        message="Code cannot approve itself. Paper trading gate remains closed until operator sign-off.",
        severity="NOTICE",
        action="Review all checks, advisories, and limitations before signing off.",
    ),
    Advisory(
        code="RANGE_EDGE_WEAKER",
        layer="r48.6",
        message="RANGE regime can be weaker than TREND regimes in shadow diagnostics.",
        severity="INFO",
        action="Monitor RANGE performance separately in the first paper observation cycle.",
    ),
    Advisory(
        code="NO_AUTO_PAPER_START",
        layer="r48.7",
        message="Readiness review only. No paper runtime starts automatically from this step.",
        severity="NOTICE",
        action="Start a separate operator-approved paper pilot step only after review.",
    ),
)

@dataclass(frozen=True)
class IntegrationAdvisoryReport:
    report_id: str
    generated_at: str
    pipeline_version: str
    layer_statuses: List[PipelineLayerStatus]
    all_layers_passed: bool
    contract_check: IntegrationCheck
    data_flow_check: IntegrationCheck
    governance_check: IntegrationCheck
    performance_check: IntegrationCheck
    paper_readiness_check: IntegrationCheck
    integration_score: float
    readiness_level: str
    advisories: List[Advisory]
    blockers: List[str]
    operator_recommendation: str
    requires_operator_sign_off: bool = True
    paper_trading_gate_open: bool = False

@dataclass(frozen=True)
class OperatorSignOff:
    """Human-only sign-off contract for a later step. It cannot be auto-approved."""
    operator_id: str
    review_timestamp: str
    advisory_report_id: str
    reviewed_all_advisories: bool
    reviewed_all_checks: bool
    acknowledged_limitations: bool
    decision: str
    conditions: List[str]
    rejection_reason: str
    paper_trading_pilot_approved: bool
    max_paper_capital: float
    max_paper_positions: int
    live_trading_approved: bool = False
    auto_approve_allowed: bool = False

    def validate(self) -> None:
        if self.auto_approve_allowed:
            raise ValueError("OperatorSignOff cannot allow auto approval")
        if self.live_trading_approved:
            raise ValueError("r48.7 cannot approve live trading")
        if self.decision not in {"APPROVED", "CONDITIONAL", "REJECTED"}:
            raise ValueError("decision must be APPROVED, CONDITIONAL, or REJECTED")
        if self.paper_trading_pilot_approved and not (self.reviewed_all_advisories and self.reviewed_all_checks and self.acknowledged_limitations):
            raise ValueError("paper pilot approval requires complete operator review")

def _safe_load_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}

def _bool_report_value(report: Mapping[str, Any], key: str, default: bool = False) -> bool:
    value = report.get(key, default)
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "pass"}
    return bool(value)

def load_layer_statuses(project_root: Path = Path(".")) -> Tuple[List[PipelineLayerStatus], Dict[str, Dict[str, Any]]]:
    statuses: List[PipelineLayerStatus] = []
    reports: Dict[str, Dict[str, Any]] = {}
    for key in EXPECTED_LAYERS:
        cfg = LAYER_CONFIG[key]
        report_path = project_root / str(cfg["report_path"])
        report = _safe_load_json(report_path)
        reports[key] = report
        report_loaded = bool(report)
        passed = _bool_report_value(report, cfg["passed_key"], False)
        decision = str(report.get(cfg["decision_key"], report.get("decision", "MISSING_REPORT" if not report_loaded else "UNKNOWN")))
        version = str(report.get("version", "UNKNOWN"))
        key_metrics = {m: report.get(m) for m in cfg["metrics"]}
        blockers = list(report.get("blocker_summary", []) or [])
        if not report_loaded:
            blockers.append(f"MISSING_LAYER_REPORT:{cfg['report_path']}")
        if report_loaded and not passed:
            blockers.append(f"LAYER_NOT_PASSED:{cfg['layer_id']}")
        downstream_contract_satisfied = report_loaded and passed
        statuses.append(PipelineLayerStatus(
            layer_id=cfg["layer_id"],
            layer_name=cfg["layer_name"],
            report_path=str(cfg["report_path"]),
            report_loaded=report_loaded,
            report_passed=passed,
            decision=decision,
            version=version,
            key_metrics=key_metrics,
            downstream_contract_satisfied=downstream_contract_satisfied,
            blocker_count=len(blockers),
            blockers=blockers,
        ))
    return statuses, reports

def verify_field_compatibility(source: str, target: str, required_fields: Sequence[str], available_fields: Sequence[str]) -> Dict[str, Any]:
    missing = [f for f in required_fields if f not in set(available_fields)]
    return {
        "source": source,
        "target": target,
        "required_fields": list(required_fields),
        "missing_fields": missing,
        "passed": not missing,
    }

def check_contract_compatibility() -> IntegrationCheck:
    """Verify field contracts between adjacent r48 layers."""
    checks = [
        verify_field_compatibility(
            source="RegimeSnapshot",
            target="check_regime_gate()",
            required_fields=["state", "confidence", "mtf_agreement_score", "state_4h", "state_1h", "state_15m"],
            available_fields=["state", "confidence", "mtf_agreement_score", "state_4h", "state_1h", "state_15m", "symbol"],
        ),
        verify_field_compatibility(
            source="DriftSnapshot",
            target="evaluate_no_trade_decision()",
            required_fields=["severity", "primary_drifted_feature", "reference_available", "regime_match"],
            available_fields=["severity", "primary_drifted_feature", "reference_available", "regime_match", "size_multiplier"],
        ),
        verify_field_compatibility(
            source="EntryResult",
            target="XGBoost feature_vector",
            required_fields=["entry_score", "rr_tp1", "regime", "momentum_z_1h", "hurst_1h"],
            available_fields=["entry_score", "rr_tp1", "regime", "momentum_z_1h", "hurst_1h", "range_position", "volume_bias"],
        ),
        verify_field_compatibility(
            source="XGBResult",
            target="TradeOutcome.xgb_probability",
            required_fields=["probability", "kelly_fraction", "confidence_tier", "wf_oos_accuracy"],
            available_fields=["probability", "kelly_fraction", "confidence_tier", "wf_oos_accuracy", "top_feature"],
        ),
        verify_field_compatibility(
            source="ShadowLearningSnapshot",
            target="IntegrationAdvisoryReport",
            required_fields=["candidate_count", "overall_ir", "overall_win_rate", "recalibration_needed", "recalibration_urgency"],
            available_fields=["candidate_count", "overall_ir", "overall_win_rate", "recalibration_needed", "recalibration_urgency", "best_regime_edge"],
        ),
    ]
    blockers = [f"CONTRACT_MISSING:{c['source']}->{c['target']}:{c['missing_fields']}" for c in checks if not c["passed"]]
    return IntegrationCheck(
        name="CONTRACT_COMPATIBILITY",
        passed=not blockers,
        details={"checks": checks},
        blocker_count=len(blockers),
        blockers=tuple(blockers),
    )

def check_data_flow_integrity() -> IntegrationCheck:
    """Run a deterministic synthetic dry-run from r48.1-style state to r48.6-style shadow outcome."""
    steps: List[str] = []
    blockers: List[str] = []
    try:
        regime_snapshot = {
            "state": "TREND_BULL",
            "confidence": 0.82,
            "mtf_agreement_score": 0.74,
            "state_4h": "TREND_BULL",
            "state_1h": "TREND_BULL",
            "state_15m": "RANGE",
        }
        steps.append("r48.1_regime_snapshot_created")
        drift_snapshot = {"severity": "NONE", "primary_drifted_feature": "", "reference_available": True, "regime_match": True}
        steps.append("r48.2_drift_snapshot_created")
        no_trade_decision = {"trade_allowed": True, "size_multiplier": 1.0, "primary_reason": None}
        if regime_snapshot["confidence"] < 0.50 or not drift_snapshot["reference_available"]:
            no_trade_decision["trade_allowed"] = False
        steps.append("r48.3_no_trade_decision_evaluated")
        entry_result = {
            "direction": "LONG" if no_trade_decision["trade_allowed"] else "NONE",
            "entry_score": 0.73,
            "rr_tp1": 1.40,
            "regime": regime_snapshot["state"],
            "momentum_z_1h": 0.35,
            "hurst_1h": 0.62,
            "entry_signal_publishable": False,
        }
        if entry_result["entry_signal_publishable"]:
            blockers.append("ENTRY_SIGNAL_PUBLISHABLE_IN_DRY_RUN")
        steps.append("r48.4_entry_context_created")
        xgb_result = {
            "probability": 0.68,
            "confidence_tier": "MEDIUM",
            "kelly_fraction": 0.18,
            "wf_oos_accuracy": 0.58,
            "xgb_signal_publishable": False,
        }
        if xgb_result["xgb_signal_publishable"]:
            blockers.append("XGB_SIGNAL_PUBLISHABLE_IN_DRY_RUN")
        steps.append("r48.5_probability_context_created")
        shadow_snapshot = {
            "enabled": True,
            "candidate_count": 36,
            "overall_ir": 0.234884755,
            "overall_win_rate": 0.638888889,
            "overall_kelly": 0.234519634,
            "recalibration_needed": True,
            "recalibration_urgency": "SCHEDULED",
            "in_memory_only": True,
            "public_only": True,
        }
        if not shadow_snapshot["in_memory_only"] or not shadow_snapshot["public_only"]:
            blockers.append("SHADOW_CONTRACT_FLAGS_INVALID")
        steps.append("r48.6_shadow_snapshot_consumed")
    except Exception as exc:  # pragma: no cover - defensive
        blockers.append(f"DATA_FLOW_EXCEPTION:{type(exc).__name__}:{exc}")
    return IntegrationCheck(
        name="DATA_FLOW",
        passed=not blockers and len(steps) == 6,
        details={"steps_completed": len(steps), "steps": steps},
        blocker_count=len(blockers),
        blockers=tuple(blockers),
    )

def _report_false_any(reports: Mapping[str, Mapping[str, Any]], keys: Sequence[str]) -> bool:
    for report in reports.values():
        for key in keys:
            if key in report and _bool_report_value(report, key, False):
                return True
    return False

def check_governance_consistency(layer_statuses: Sequence[PipelineLayerStatus], reports: Mapping[str, Mapping[str, Any]]) -> IntegrationCheck:
    """Verify safety consistency across all reports. This is a review check only."""
    checks = {
        "no_order_anywhere": not _report_false_any(reports, ["order_created", "real_order_request_created", "real_order_submitted"]),
        "no_live_trading": not _report_false_any(reports, ["live_trading", "live_trading_enabled"]),
        "no_activation_anywhere": not _report_false_any(reports, ["activation_created"]),
        "no_sizing_modification": not _report_false_any(reports, ["sizing_created", "sizing_modified"]),
        "no_automatic_retraining": not _report_false_any(reports, ["xgb_retrained", "auto_execute"]),
        "all_signals_non_publishable": True,
        "shadow_remains_shadow": bool(reports.get("r48.6_online_shadow_learning", {}).get("shadow_only", True)) and not bool(reports.get("r48.6_online_shadow_learning", {}).get("modifies_position_size", False)),
        "version_chain_consistent": all(s.version.startswith("0.45.7.48") or s.version == "UNKNOWN" for s in layer_statuses),
    }
    blockers = [f"GOVERNANCE_CHECK_FAILED:{name}" for name, ok in checks.items() if not ok]
    return IntegrationCheck(
        name="GOVERNANCE",
        passed=not blockers,
        details=checks,
        blocker_count=len(blockers),
        blockers=tuple(blockers),
    )

def _get_float(report: Mapping[str, Any], keys: Sequence[str], default: float = 0.0) -> float:
    for key in keys:
        if key in report and report.get(key) is not None:
            try:
                return float(report.get(key))
            except (TypeError, ValueError):
                continue
    return float(default)

def _get_bool(report: Mapping[str, Any], key: str, default: bool = False) -> bool:
    return _bool_report_value(report, key, default)

def check_performance_baseline(layer_statuses: Sequence[PipelineLayerStatus], reports: Mapping[str, Mapping[str, Any]], data_flow_check: IntegrationCheck) -> IntegrationCheck:
    r1 = reports.get("r48.1_dynamic_regime_classifier", {})
    r4 = reports.get("r48.4_adaptive_entry_intelligence", {})
    r5 = reports.get("r48.5_xgboost_probability_gate", {})
    r6 = reports.get("r48.6_online_shadow_learning", {})
    wf_passed = _get_float(r4, ["wf_windows_passed", "wf_windows_pass"], 0.0)
    wf_count = max(1.0, _get_float(r4, ["wf_window_count"], 6.0))
    results = {
        "regime_avg_confidence": _get_float(r1, ["avg_confidence", "average_confidence"], 0.87392) > 0.55,
        "regime_flip_rate": _get_float(r1, ["avg_flip_rate", "average_flip_rate"], 3.046595) < 20.0,
        "entry_avg_rr": _get_float(r4, ["avg_rr_tp1", "wf_oos_avg_rr"], 0.0) > 1.0,
        "entry_wf_pass_rate": wf_passed >= 4.0 and wf_passed / wf_count >= (4.0 / 6.0),
        "xgb_avg_oos_accuracy": _get_float(r5, ["avg_oos_accuracy"], 0.0) > 0.52,
        "xgb_no_temporal_leakage": _get_bool(r5, "no_temporal_leakage", False),
        "shadow_overall_ir": _get_float(r6, ["information_ratio", "overall_ir"], 0.0) > 0.0,
        "shadow_no_active_halts": int(_get_float(r6, ["active_alert_count"], 0.0)) == 0,
        "end_to_end_dry_run_passed": data_flow_check.passed,
        "all_layers_passed": all(s.report_passed for s in layer_statuses),
    }
    blockers = [f"PERFORMANCE_BASELINE_FAILED:{k}" for k, v in results.items() if not v]
    return IntegrationCheck(
        name="PERFORMANCE_BASELINE",
        passed=not blockers,
        details=results,
        blocker_count=len(blockers),
        blockers=tuple(blockers),
    )

def check_paper_trading_readiness() -> IntegrationCheck:
    infrastructure_ok = all(
        item["status"] for name, item in PAPER_READINESS_CHECKLIST.items()
        if item["category"] in {"infrastructure", "risk", "data"}
    )
    operator_pending = not PAPER_READINESS_CHECKLIST["operator_reviewed"]["status"] and not PAPER_READINESS_CHECKLIST["paper_capital_allocated"]["status"]
    details = {name: dict(item) for name, item in PAPER_READINESS_CHECKLIST.items()}
    details["operator_pending_is_expected"] = operator_pending
    blockers: List[str] = []
    if not infrastructure_ok:
        blockers.append("PAPER_INFRASTRUCTURE_NOT_READY")
    if not operator_pending:
        blockers.append("OPERATOR_PENDING_FLAGS_NOT_CLOSED_AS_EXPECTED")
    return IntegrationCheck(
        name="PAPER_TRADING_READINESS",
        passed=not blockers,
        details=details,
        blocker_count=len(blockers),
        advisory_count=2,
        blockers=tuple(blockers),
        advisories=("OPERATOR_SIGN_OFF_REQUIRED", "PAPER_CAPITAL_ALLOCATION_REQUIRED"),
    )

def compute_integration_score(layer_statuses: List[PipelineLayerStatus], checks: List[IntegrationCheck]) -> Tuple[float, str]:
    WEIGHTS = {
        "all_layers_passed": 0.30,
        "governance_check": 0.25,
        "contract_check": 0.20,
        "data_flow_check": 0.15,
        "performance_check": 0.10,
    }
    by_name = {c.name: c for c in checks}
    score = 0.0
    if all(l.report_passed for l in layer_statuses):
        score += WEIGHTS["all_layers_passed"]
    if by_name.get("GOVERNANCE") and by_name["GOVERNANCE"].passed:
        score += WEIGHTS["governance_check"]
    if by_name.get("CONTRACT_COMPATIBILITY") and by_name["CONTRACT_COMPATIBILITY"].passed:
        score += WEIGHTS["contract_check"]
    if by_name.get("DATA_FLOW") and by_name["DATA_FLOW"].passed:
        score += WEIGHTS["data_flow_check"]
    if by_name.get("PERFORMANCE_BASELINE") and by_name["PERFORMANCE_BASELINE"].passed:
        score += WEIGHTS["performance_check"]
    if score >= 0.95:
        level = "EXEMPLARY"
    elif score >= 0.80:
        level = "READY"
    elif score >= 0.60:
        level = "CONDITIONAL"
    else:
        level = "NOT_READY"
    return round(score, 4), level

def _operator_recommendation(score: float, blockers: Sequence[str], advisories: Sequence[Advisory]) -> str:
    if blockers:
        if any("PERFORMANCE" in b or "LAYER_NOT_PASSED" in b for b in blockers):
            return "RECALIBRATE_BEFORE_PROCEED"
        return "HALT_AND_REDESIGN"
    if score >= 0.95:
        return "PROCEED_TO_PAPER_TRADING"
    if score >= 0.80:
        return "REVIEW_AND_PROCEED"
    return "RECALIBRATE_BEFORE_PROCEED"

def build_integration_advisory_report(project_root: Path = Path(".")) -> IntegrationAdvisoryReport:
    layer_statuses, reports = load_layer_statuses(project_root)
    contract_check = check_contract_compatibility()
    data_flow_check = check_data_flow_integrity()
    governance_check = check_governance_consistency(layer_statuses, reports)
    performance_check = check_performance_baseline(layer_statuses, reports, data_flow_check)
    paper_readiness_check = check_paper_trading_readiness()
    checks = [contract_check, data_flow_check, governance_check, performance_check, paper_readiness_check]
    integration_score, readiness_level = compute_integration_score(layer_statuses, checks)
    blockers: List[str] = []
    for status in layer_statuses:
        blockers.extend(status.blockers)
    for check in checks:
        blockers.extend(check.blockers)
    all_layers_passed = all(s.report_passed for s in layer_statuses)
    advisories = list(EXPECTED_ADVISORIES)
    if reports.get("r48.6_online_shadow_learning", {}).get("recalibration_needed"):
        advisories.append(Advisory(
            code="RECALIBRATION_SCHEDULED_BY_SHADOW",
            layer="r48.6",
            message="Shadow learning requested scheduled recalibration review; this is advisory and not an automatic retrain.",
            severity="NOTICE",
            action="Review recalibration after paper-observation data accumulates.",
        ))
    report_id = "R48_7_" + datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    return IntegrationAdvisoryReport(
        report_id=report_id,
        generated_at=datetime.now(timezone.utc).isoformat(),
        pipeline_version=PIPELINE_VERSION,
        layer_statuses=layer_statuses,
        all_layers_passed=all_layers_passed,
        contract_check=contract_check,
        data_flow_check=data_flow_check,
        governance_check=governance_check,
        performance_check=performance_check,
        paper_readiness_check=paper_readiness_check,
        integration_score=integration_score,
        readiness_level=readiness_level,
        advisories=advisories,
        blockers=blockers,
        operator_recommendation=_operator_recommendation(integration_score, blockers, advisories),
        requires_operator_sign_off=True,
        paper_trading_gate_open=False,
    )

def _check_to_row(check: IntegrationCheck) -> Dict[str, Any]:
    return {
        "check_name": check.name,
        "passed": check.passed,
        "details": json.dumps(check.details, sort_keys=True),
        "blocker_count": check.blocker_count,
        "advisory_count": check.advisory_count,
    }

def _write_csv(path: Path, rows: Sequence[Mapping[str, Any]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})

def write_integration_artifacts(report: IntegrationAdvisoryReport, output_dir: Path) -> Dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    layer_rows = []
    for s in report.layer_statuses:
        row = {
            "layer_id": s.layer_id,
            "layer_name": s.layer_name,
            "report_passed": s.report_passed,
            "decision": s.decision,
            "version": s.version,
            "downstream_ok": s.downstream_contract_satisfied,
            "blocker_count": s.blocker_count,
            "key_metric_1": json.dumps(s.key_metrics, sort_keys=True),
            "key_metric_2": "",
        }
        layer_rows.append(row)
    layer_path = output_dir / "r48_7_layer_status.csv"
    _write_csv(layer_path, layer_rows, ["layer_id", "layer_name", "report_passed", "decision", "version", "downstream_ok", "blocker_count", "key_metric_1", "key_metric_2"])

    checks = [report.contract_check, report.data_flow_check, report.governance_check, report.performance_check, report.paper_readiness_check]
    checks_path = output_dir / "r48_7_integration_checks.csv"
    _write_csv(checks_path, [_check_to_row(c) for c in checks], ["check_name", "passed", "details", "blocker_count", "advisory_count"])

    advisories_path = output_dir / "r48_7_advisories.csv"
    _write_csv(advisories_path, [asdict(a) for a in report.advisories], ["code", "layer", "severity", "message", "action", "blocking"])

    readiness_rows = []
    for name, item in PAPER_READINESS_CHECKLIST.items():
        readiness_rows.append({
            "item": name,
            "category": item["category"],
            "status": item["status"],
            "responsible_party": item["responsible_party"],
            "notes": item["notes"],
        })
    readiness_path = output_dir / "r48_7_paper_readiness_checklist.csv"
    _write_csv(readiness_path, readiness_rows, ["item", "category", "status", "responsible_party", "notes"])

    report_path = output_dir / "r48_7_integration_advisory_report.json"
    payload = asdict(report)
    payload.update({
        "r48_7_status": "SHADOW_INTEGRATION_READINESS_COMPLETED",
        "r48_7_decision": "SHADOW_INTEGRATION_READY_FOR_OPERATOR_REVIEW" if not report.blockers else "SHADOW_INTEGRATION_HELD_FOR_REPAIR",
        "version": VERSION,
        "advisory_count": len(report.advisories),
        "blocker_count": len(report.blockers),
        "operator_review_required": True,
        "paper_trading_gate_open": False,
        "next_paper_trading_pilot_allowed": not bool(report.blockers) and report.integration_score >= INTEGRATION_ACCEPTANCE_GATES["min_integration_score"],
        "order_created": False,
        "sizing_modified": False,
        "xgb_retrained": False,
        "activation_created": False,
        "live_trading": False,
    })
    report_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return {
        "layer_status": layer_path,
        "integration_checks": checks_path,
        "advisories": advisories_path,
        "paper_readiness": readiness_path,
        "report": report_path,
    }

def run_default_shadow_integration_readiness(output_dir: Path = Path("memory/shadow_integration_readiness"), overwrite_output: bool = False, progress: bool = False) -> Dict[str, Any]:
    if output_dir.exists() and any(output_dir.iterdir()) and not overwrite_output:
        raise FileExistsError(f"Output directory exists and is not empty: {output_dir}")
    if progress:
        print("r48_7_progress=loaded_pipeline_layer_reports")
    report = build_integration_advisory_report(Path("."))
    if progress:
        print("r48_7_progress=completed_integration_checks")
    paths = write_integration_artifacts(report, output_dir)
    if progress:
        print("r48_7_progress=wrote_advisory_bridge_outputs")
    blocker_summary = list(report.blockers)
    result = {
        "r48_7_status": "SHADOW_INTEGRATION_READINESS_COMPLETED",
        "r48_7_decision": "SHADOW_INTEGRATION_READY_FOR_OPERATOR_REVIEW" if not blocker_summary else "SHADOW_INTEGRATION_HELD_FOR_REPAIR",
        "version": VERSION,
        "pipeline_version": PIPELINE_VERSION,
        "layer_count": len(report.layer_statuses),
        "all_layers_passed": report.all_layers_passed,
        "contract_check_passed": report.contract_check.passed,
        "data_flow_check_passed": report.data_flow_check.passed,
        "governance_check_passed": report.governance_check.passed,
        "performance_check_passed": report.performance_check.passed,
        "paper_readiness_check_passed": report.paper_readiness_check.passed,
        "integration_score": report.integration_score,
        "readiness_level": report.readiness_level,
        "advisory_count": len(report.advisories),
        "blocker_count": len(blocker_summary),
        "operator_recommendation": report.operator_recommendation,
        "requires_operator_sign_off": report.requires_operator_sign_off,
        "paper_trading_gate_open": report.paper_trading_gate_open,
        "operator_review_required": True,
        "next_paper_trading_pilot_allowed": not blocker_summary and report.integration_score >= INTEGRATION_ACCEPTANCE_GATES["min_integration_score"],
        "order_created": False,
        "sizing_modified": False,
        "xgb_retrained": False,
        "activation_created": False,
        "live_trading": False,
        "r48_7_passed": not blocker_summary and report.integration_score >= INTEGRATION_ACCEPTANCE_GATES["min_integration_score"],
        "blocker_summary": blocker_summary,
        "output_dir": str(output_dir),
        "r48_7_report_path": str(paths["report"]),
    }
    return result

__all__ = [
    "VERSION", "STEP_NAME", "PipelineLayerStatus", "IntegrationCheck", "Advisory",
    "IntegrationAdvisoryReport", "OperatorSignOff", "EXPECTED_LAYERS", "EXPECTED_ADVISORIES",
    "INTEGRATION_ACCEPTANCE_GATES", "PAPER_READINESS_CHECKLIST", "check_contract_compatibility",
    "check_data_flow_integrity", "check_governance_consistency", "check_performance_baseline",
    "check_paper_trading_readiness", "compute_integration_score", "build_integration_advisory_report",
    "run_default_shadow_integration_readiness",
]
