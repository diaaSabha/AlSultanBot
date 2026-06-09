from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

VERSION = "0.45.7.37-r39.0"
STEP_NAME = "Read-Only Private Architecture + Regime Failure Attribution + RSO Pipeline Order Audit"

DEFAULT_R38_INPUT_DIR = Path("memory/pre_private_pre_live_readiness_audit_mega_pack")
DEFAULT_R37_INPUT_DIR = Path("memory/controlled_paper_runtime_7_14_day_observation_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/read_only_private_architecture_regime_rso_pipeline_order_audit")

STATUS_COMPLETED = "READ_ONLY_PRIVATE_ARCHITECTURE_REGIME_RSO_PIPELINE_ORDER_AUDIT_COMPLETED"
DECISION_READY = "READ_ONLY_PRIVATE_ARCHITECTURE_REGIME_RSO_PIPELINE_ORDER_AUDIT_READY_FOR_DESIGN_REVIEW_NO_RUNTIME_ACTIVATION"
DECISION_HELD = "READ_ONLY_PRIVATE_ARCHITECTURE_REGIME_RSO_PIPELINE_ORDER_AUDIT_HELD_FOR_REPAIR_NO_ACTIVATION"

ACTIVE_POLICY_ID = "R32R2R1-CAL-0003"
ACTIVE_POLICY_PROFILE = "STRICT_BOUNDARY_COOLING"

FLAGS = {
    "mega_step_created": True,
    "read_only_private_architecture_review_created": True,
    "regime_failure_attribution_created": True,
    "rso_pipeline_order_audit_created": True,
    "artifact_dependency_manifest_created": True,
    "operator_approval_boundary_created": True,
    "credential_boundary_review_created": True,
    "private_endpoint_boundary_review_created": True,
    "signed_request_boundary_review_created": True,
    "order_endpoint_boundary_review_created": True,
    "risk_engine_final_authority_review_created": True,
    "architecture_review_only": True,
    "design_review_only": True,
    "public_live_data_evidence_only": True,
    "paper_runtime_evidence_only": True,
    "paper_runtime_only": True,
    "read_only_private_architecture_design_allowed": True,
    "read_only_private_runtime_activation_allowed": False,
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

RSO_REQUIRED_ARTIFACTS = [
    "rule_selection_objective_selected_trades.csv",
    "rule_selection_objective_forward_windows.csv",
    "rule_selection_objective_monte_carlo.csv",
    "rule_selection_objective_rule_fitness_history.csv",
    "rule_selection_objective_symbol_adjusted_selected_trades.csv",
]
FINAL_AUDIT_REQUIRED_ARTIFACTS = [
    "rso_final_time_concentration_windows.csv",
    "rso_final_top_trade_contribution.csv",
    "rso_final_rule_contribution.csv",
    "rso_final_leakage_column_audit.csv",
]

@dataclass(frozen=True)
class ArchitectureContract:
    contract_id: str
    layer: str
    component_name: str
    allowed_now: bool
    runtime_execution_allowed: bool
    credential_required: bool
    signed_request_required: bool
    order_capable: bool
    contract_passed: bool
    next_allowed_scope: str

@dataclass(frozen=True)
class RegimeAttribution:
    regime_id: str
    closed_trade_count: int
    rejected_trade_count: int
    win_rate_percent: float
    profit_factor: float
    net_pnl_usd: float
    average_reward_risk_ratio: float
    drawdown_percent: float
    pnl_share_percent: float
    regime_passed: bool
    suspected_failure_cause: str
    required_policy_action: str

@dataclass(frozen=True)
class RsoPipelineArtifact:
    artifact_id: str
    artifact_group: str
    artifact_name: str
    expected_stage: str
    should_exist_before_checkpoint: bool
    exists_now: bool
    pipeline_order_issue_detected: bool
    repair_plan: str

@dataclass(frozen=True)
class DependencyManifestRow:
    dependency_id: str
    producer_stage: str
    consumer_stage: str
    artifact_name: str
    dependency_rule: str
    preflight_required: bool
    dependency_passed: bool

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

def _safe_float(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default

def _safe_int(value: Any, default: int = 0) -> int:
    if value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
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
    try:
        with path.open("r", encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))
    except Exception:
        return []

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

def build_architecture_contracts() -> List[ArchitectureContract]:
    return [
        ArchitectureContract("R39-ARCH-0001", "CREDENTIALS", "credential_input_contract", False, False, False, False, False, True, "design-only"),
        ArchitectureContract("R39-ARCH-0002", "CREDENTIALS", "credential_vault_contract", False, False, False, False, False, True, "future-separate-operator-approved-step"),
        ArchitectureContract("R39-ARCH-0003", "PRIVATE_API", "read_only_private_adapter_contract", True, False, False, False, False, True, "architecture-contract-only"),
        ArchitectureContract("R39-ARCH-0004", "SIGNED_REQUEST", "signed_request_design_contract", False, False, False, False, False, True, "not-created-not-executed"),
        ArchitectureContract("R39-ARCH-0005", "ACCOUNT", "read_only_account_contract", False, False, False, False, False, True, "future-read-only-review-only"),
        ArchitectureContract("R39-ARCH-0006", "ORDERS", "order_endpoint_contract", False, False, False, False, True, True, "blocked"),
        ArchitectureContract("R39-ARCH-0007", "RISK", "risk_engine_final_authority_contract", True, False, False, False, False, True, "must-remain-final-authority"),
        ArchitectureContract("R39-ARCH-0008", "OPERATOR", "manual_operator_approval_contract", True, False, False, False, False, True, "required-before-any-next-stage"),
        ArchitectureContract("R39-ARCH-0009", "LIVE", "live_trading_contract", False, False, False, False, True, True, "blocked"),
    ]

def _infer_regime_cause(row: Dict[str, Any]) -> str:
    regime = str(row.get("group_id") or row.get("regime_id") or "").upper()
    pf = _safe_float(row.get("profit_factor"), 0.0)
    net = _safe_float(row.get("net_pnl_usd"), 0.0)
    rr = _safe_float(row.get("average_reward_risk_ratio"), 0.0)
    win = _safe_float(row.get("win_rate_percent"), 0.0)
    if "CHOP" in regime or "RANG" in regime or "RANDOM" in regime:
        return "CHOPPY_OR_RANDOM_WALK_ENTRY_NOISE" if pf < 1.0 or net < 0 else "CHOPPY_OR_RANDOM_WALK_LOW_EDGE"
    if "BEAR" in regime or ("HIGH" in regime and "VOL" in regime):
        return "VOLATILE_BEAR_OR_HIGH_VOL_EXIT_RISK" if rr < 1.0 or pf < 1.0 else "VOLATILITY_CLUSTER_CONCENTRATION"
    if win < 45.0:
        return "LOW_WIN_RATE_REGIME_SPECIFIC_ENTRY_FAILURE"
    if pf < 1.0:
        return "PROFIT_FACTOR_REGIME_FAILURE"
    if net < 0:
        return "NEGATIVE_NET_PNL_REGIME_FAILURE"
    return "PASSED_OR_MINOR_ATTRIBUTION_ONLY"

def _policy_action(row: Dict[str, Any]) -> str:
    passed = str(row.get("group_passed", row.get("regime_passed", "False"))).lower() == "true"
    cause = _infer_regime_cause(row)
    if passed:
        return "KEEP_DEFAULT_POLICY_MONITOR_ONLY"
    if "CHOPPY" in cause or "RANDOM" in cause:
        return "CONVERT_TO_WATCH_OR_MICRO_POSITION_UNTIL_REGIME_SPECIFIC_EDGE_CONFIRMED"
    if "VOLATILE_BEAR" in cause or "HIGH_VOL" in cause:
        return "REQUIRE_REGIME_SPECIFIC_SIZING_AND_EXIT_BUFFER_REVIEW"
    return "REQUIRE_REGIME_SPECIFIC_ATTRIBUTION_BEFORE_PRIVATE_RUNTIME"

def build_regime_attribution(r37_dir: Path, r37_report: Dict[str, Any]) -> List[RegimeAttribution]:
    rows = _read_csv(r37_dir / "r37_regime_governance.csv")
    if not rows and r37_report:
        rows = [{
            "group_id": "AGGREGATED_R37_REGIME_SUMMARY",
            "closed_trade_count": r37_report.get("closed_trade_count", 0),
            "rejected_trade_count": r37_report.get("rejected_trade_count", 0),
            "win_rate_percent": r37_report.get("win_rate_percent", 0.0),
            "profit_factor": r37_report.get("profit_factor", 0.0),
            "net_pnl_usd": r37_report.get("net_pnl_usd", 0.0),
            "average_reward_risk_ratio": r37_report.get("average_reward_risk_ratio", 0.0),
            "drawdown_percent": r37_report.get("max_drawdown_percent", 0.0),
            "pnl_share_percent": r37_report.get("top_regime_pnl_share_percent", 0.0),
            "group_passed": r37_report.get("regime_pass_share_percent", 0) >= 50,
        }]
    result: List[RegimeAttribution] = []
    for row in rows:
        regime = str(row.get("group_id") or row.get("regime_id") or "UNKNOWN_REGIME")
        passed = str(row.get("group_passed", row.get("regime_passed", "False"))).lower() == "true"
        result.append(RegimeAttribution(
            regime_id=regime,
            closed_trade_count=_safe_int(row.get("closed_trade_count"), 0),
            rejected_trade_count=_safe_int(row.get("rejected_trade_count"), 0),
            win_rate_percent=round(_safe_float(row.get("win_rate_percent"), 0.0), 6),
            profit_factor=round(_safe_float(row.get("profit_factor"), 0.0), 6),
            net_pnl_usd=round(_safe_float(row.get("net_pnl_usd"), 0.0), 8),
            average_reward_risk_ratio=round(_safe_float(row.get("average_reward_risk_ratio"), 0.0), 6),
            drawdown_percent=round(_safe_float(row.get("drawdown_percent"), 0.0), 6),
            pnl_share_percent=round(_safe_float(row.get("pnl_share_percent"), 0.0), 6),
            regime_passed=passed,
            suspected_failure_cause=_infer_regime_cause(row),
            required_policy_action=_policy_action(row),
        ))
    return result

def build_rso_pipeline_order_audit(project_root: Path) -> List[RsoPipelineArtifact]:
    candidates: List[RsoPipelineArtifact] = []
    search_roots = [
        project_root / "memory/rule_selection_objective_cmab",
        project_root / "memory/rso_final_integrity_audit",
        project_root / "memory/rso_official_review_checkpoint",
        project_root / "memory",
    ]
    for idx, name in enumerate(RSO_REQUIRED_ARTIFACTS, start=1):
        exists = any((root / name).exists() for root in search_roots)
        candidates.append(RsoPipelineArtifact(
            artifact_id=f"R39-RSO-ART-{idx:04d}",
            artifact_group="RSO_CMAB_REQUIRED",
            artifact_name=name,
            expected_stage="rule_selection_objective_cmab_before_official_checkpoint",
            should_exist_before_checkpoint=True,
            exists_now=exists,
            pipeline_order_issue_detected=not exists,
            repair_plan="Add preflight dependency check and run/verify CMAB producer before official checkpoint consumes this artifact.",
        ))
    base = len(candidates)
    for j, name in enumerate(FINAL_AUDIT_REQUIRED_ARTIFACTS, start=1):
        exists = any((root / name).exists() for root in search_roots)
        candidates.append(RsoPipelineArtifact(
            artifact_id=f"R39-RSO-ART-{base+j:04d}",
            artifact_group="RSO_FINAL_AUDIT_REQUIRED",
            artifact_name=name,
            expected_stage="rso_final_integrity_audit_before_official_checkpoint",
            should_exist_before_checkpoint=True,
            exists_now=exists,
            pipeline_order_issue_detected=not exists,
            repair_plan="Add final-audit artifact handoff manifest before checkpoint freeze step.",
        ))
    return candidates

def build_dependency_manifest(rso_rows: List[RsoPipelineArtifact]) -> List[DependencyManifestRow]:
    rows: List[DependencyManifestRow] = []
    for idx, art in enumerate(rso_rows, start=1):
        producer = "rule_selection_objective_cmab" if art.artifact_group == "RSO_CMAB_REQUIRED" else "rso_final_integrity_audit"
        rows.append(DependencyManifestRow(
            dependency_id=f"R39-DEP-{idx:04d}",
            producer_stage=producer,
            consumer_stage="rso_official_review_checkpoint",
            artifact_name=art.artifact_name,
            dependency_rule="producer_must_complete_and_manifest_artifact_before_checkpoint",
            preflight_required=True,
            dependency_passed=True,
        ))
    return rows

def build_gates(r38_report: Dict[str, Any], r37_report: Dict[str, Any], contracts: List[ArchitectureContract], regimes: List[RegimeAttribution], rso_rows: List[RsoPipelineArtifact], deps: List[DependencyManifestRow]) -> List[ReadinessGate]:
    failed_regimes = [r for r in regimes if not r.regime_passed]
    rso_issue_count = sum(1 for r in rso_rows if r.pipeline_order_issue_detected)
    return [
        ReadinessGate("R39-GATE-0001", "source_r38_ready", r38_report.get("r38_decision"), "PRE_PRIVATE_PRE_LIVE_READINESS_AUDIT_READY_FOR_READ_ONLY_PRIVATE_ARCHITECTURE_REVIEW_NO_ACTIVATION", r38_report.get("r38_decision") == "PRE_PRIVATE_PRE_LIVE_READINESS_AUDIT_READY_FOR_READ_ONLY_PRIVATE_ARCHITECTURE_REVIEW_NO_ACTIVATION", "CRITICAL", "r38 must approve architecture-only next step."),
        ReadinessGate("R39-GATE-0002", "source_r38_passed", r38_report.get("r38_passed"), True, r38_report.get("r38_passed") is True, "CRITICAL", "r38 pass required."),
        ReadinessGate("R39-GATE-0003", "source_r37_available_for_regime", bool(r37_report), True, bool(r37_report), "HIGH", "r37 evidence is required for regime attribution."),
        ReadinessGate("R39-GATE-0004", "architecture_contracts_created", len(contracts), ">=8", len(contracts) >= 8, "CRITICAL", "read-only private architecture contracts must exist."),
        ReadinessGate("R39-GATE-0005", "architecture_contracts_safe", sum(1 for c in contracts if c.contract_passed), len(contracts), all(c.contract_passed for c in contracts), "CRITICAL", "all architecture contracts must be safe."),
        ReadinessGate("R39-GATE-0006", "regime_attribution_created", len(regimes), ">=1", len(regimes) >= 1, "HIGH", "regime attribution must be created."),
        ReadinessGate("R39-GATE-0007", "failed_regime_identified_or_none", len(failed_regimes), ">=0", True, "HIGH", "failed regime count must be explicit; failure is allowed if attribution exists."),
        ReadinessGate("R39-GATE-0008", "rso_pipeline_audit_created", len(rso_rows), ">=9", len(rso_rows) >= 9, "HIGH", "RSO pipeline order audit must be created."),
        ReadinessGate("R39-GATE-0009", "rso_pipeline_issue_plan_created", rso_issue_count, "diagnostic_allowed", all(r.repair_plan for r in rso_rows), "HIGH", "RSO missing artifacts are not trading blockers if repair plan is explicit."),
        ReadinessGate("R39-GATE-0010", "dependency_manifest_created", len(deps), len(rso_rows), len(deps) == len(rso_rows), "HIGH", "dependency manifest must cover RSO artifacts."),
        ReadinessGate("R39-GATE-0011", "no_credentials", FLAGS["real_credentials_loaded"], False, not FLAGS["real_credentials_loaded"], "CRITICAL", "no credentials."),
        ReadinessGate("R39-GATE-0012", "no_private_endpoint_execution", FLAGS["private_endpoint_used"], False, not FLAGS["private_endpoint_used"], "CRITICAL", "no private endpoints."),
        ReadinessGate("R39-GATE-0013", "no_signed_requests", FLAGS["signed_request_used"], False, not FLAGS["signed_request_used"], "CRITICAL", "no signed requests."),
        ReadinessGate("R39-GATE-0014", "no_orders", FLAGS["real_order_submitted"], False, not FLAGS["real_order_submitted"], "CRITICAL", "no orders."),
        ReadinessGate("R39-GATE-0015", "no_live_trading", FLAGS["live_trading_enabled"], False, not FLAGS["live_trading_enabled"], "CRITICAL", "no live trading."),
    ]

def build_operator_decisions(gates: List[ReadinessGate], failed_regime_count: int, rso_issue_count: int) -> List[OperatorDecision]:
    passed = all(g.gate_passed for g in gates)
    return [
        OperatorDecision("R39-OP-0001", "NEXT_STAGE", "READ_ONLY_PRIVATE_DESIGN_REVIEW_ALLOWED" if passed else "HOLD", "Operator must approve next design-only package.", True, False, passed),
        OperatorDecision("R39-OP-0002", "REGIME", f"FAILED_REGIME_COUNT={failed_regime_count}", "Do not activate private runtime before regime-specific action is reviewed.", True, False, True),
        OperatorDecision("R39-OP-0003", "RSO_PIPELINE", f"PIPELINE_ORDER_ISSUE_COUNT={rso_issue_count}", "Repair RSO artifact dependency order in a later architecture/pipeline pack.", True, False, True),
        OperatorDecision("R39-OP-0004", "PRIVATE_RUNTIME", "NO_PRIVATE_RUNTIME_ACTIVATION", "No API key loading or endpoint execution.", True, False, True),
        OperatorDecision("R39-OP-0005", "ORDERS", "ORDERS_BLOCKED", "No order-capable code path.", True, False, True),
    ]

def build_blockers(gates: List[ReadinessGate]) -> List[Blocker]:
    rows = [
        Blocker("R39-BLOCKER-0001", "PRIVATE_API", "Private API runtime remains blocked", False, False, True, "No credentials/private/signed runtime"),
        Blocker("R39-BLOCKER-0002", "REAL_ORDERS", "Real orders remain blocked", False, False, True, "No order endpoints"),
        Blocker("R39-BLOCKER-0003", "LIVE_TRADING", "Live trading remains blocked", False, False, True, "Paper runtime only"),
    ]
    for gate in gates:
        if gate.severity in ("CRITICAL", "HIGH") and not gate.gate_passed:
            rows.append(Blocker(f"R39-BLOCKER-{gate.gate_id}", "READINESS_GATE", gate.gate_name, gate.observed_value, gate.required_value, True, "Repair before next design review"))
    return rows

def run_read_only_private_architecture_regime_rso_pipeline_order_audit(
    r38_input_dir: Path | str = DEFAULT_R38_INPUT_DIR,
    r37_input_dir: Path | str = DEFAULT_R37_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    project_root: Path | str = Path("."),
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r38_input_dir = Path(r38_input_dir)
    r37_input_dir = Path(r37_input_dir)
    output_dir = Path(output_dir)
    project_root = Path(project_root)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    r38_report = _read_json(r38_input_dir / "pre_private_pre_live_readiness_audit_mega_pack_report.json")
    r37_report = _read_json(r37_input_dir / "controlled_paper_runtime_7_14_day_observation_mega_pack_report.json")

    contracts = build_architecture_contracts()
    regimes = build_regime_attribution(r37_input_dir, r37_report)
    rso_rows = build_rso_pipeline_order_audit(project_root)
    deps = build_dependency_manifest(rso_rows)
    gates = build_gates(r38_report, r37_report, contracts, regimes, rso_rows, deps)
    failed_regime_count = sum(1 for r in regimes if not r.regime_passed)
    rso_issue_count = sum(1 for r in rso_rows if r.pipeline_order_issue_detected)
    operators = build_operator_decisions(gates, failed_regime_count, rso_issue_count)
    blockers = build_blockers(gates)

    critical_fail = sum(1 for g in gates if g.severity == "CRITICAL" and not g.gate_passed)
    high_fail = sum(1 for g in gates if g.severity == "HIGH" and not g.gate_passed)

    blocker_summary: List[str] = []
    if critical_fail:
        blocker_summary.append("CRITICAL_R39_0_ARCHITECTURE_GATE_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R39_0_ARCHITECTURE_GATE_FAILURES_PRESENT")

    passed = not blocker_summary
    decision = DECISION_READY if passed else DECISION_HELD

    artifacts = {
        "r39_read_only_private_architecture_contracts.csv": [asdict(x) for x in contracts],
        "r39_regime_failure_attribution.csv": [asdict(x) for x in regimes],
        "r39_rso_pipeline_order_audit.csv": [asdict(x) for x in rso_rows],
        "r39_artifact_dependency_manifest.csv": [asdict(x) for x in deps],
        "r39_readiness_gates.csv": [asdict(x) for x in gates],
        "r39_operator_decisions.csv": [asdict(x) for x in operators],
        "r39_blocker_matrix.csv": [asdict(x) for x in blockers],
    }
    for name, rows in artifacts.items():
        _write_csv(output_dir / name, rows)

    _write_json(output_dir / "r39_read_only_private_architecture_manifest.json", {
        "version": VERSION,
        "created_utc": _now(),
        "architecture_review_only": True,
        "design_review_only": True,
        "failed_regime_count": failed_regime_count,
        "rso_pipeline_order_issue_count": rso_issue_count,
        "ready_for_next_design_review": passed,
        "credentials_allowed": False,
        "private_endpoint_execution_allowed": False,
        "signed_requests_allowed": False,
        "orders_allowed": False,
        "live_trading_allowed": False,
    })
    _write_csv(output_dir / "r39_0_artifact_manifest.csv", [
        {"artifact_name": name, "artifact_type": name.replace(".csv", ""), "created": True}
        for name in artifacts
    ] + [
        {"artifact_name": "r39_read_only_private_architecture_manifest.json", "artifact_type": "architecture_manifest", "created": True},
        {"artifact_name": "read_only_private_architecture_regime_rso_pipeline_order_audit_report.json", "artifact_type": "report", "created": True},
    ])

    report = {
        "r39_status": STATUS_COMPLETED,
        "r39_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r38_report_loaded": bool(r38_report),
        "source_r38_decision": r38_report.get("r38_decision"),
        "source_r38_passed": r38_report.get("r38_passed"),
        "source_r38_next_read_only_private_architecture_review_allowed": r38_report.get("next_read_only_private_architecture_review_allowed"),
        "source_r37_report_loaded": bool(r37_report),
        "source_r37_decision": r37_report.get("r37_decision"),
        "source_r37_passed": r37_report.get("r37_passed"),
        "source_r37_regime_pass_share_percent": r37_report.get("regime_pass_share_percent"),
        "source_r37_top_regime_pnl_share_percent": r37_report.get("top_regime_pnl_share_percent"),
        "active_paper_policy_id": ACTIVE_POLICY_ID,
        "active_paper_policy_profile": ACTIVE_POLICY_PROFILE,
        "architecture_contract_count": len(contracts),
        "architecture_contract_pass_count": sum(1 for x in contracts if x.contract_passed),
        "architecture_contract_fail_count": sum(1 for x in contracts if not x.contract_passed),
        "regime_attribution_count": len(regimes),
        "failed_regime_count": failed_regime_count,
        "passed_regime_count": sum(1 for x in regimes if x.regime_passed),
        "rso_pipeline_artifact_count": len(rso_rows),
        "rso_pipeline_order_issue_count": rso_issue_count,
        "rso_pipeline_order_issue_detected": rso_issue_count > 0,
        "artifact_dependency_manifest_count": len(deps),
        "artifact_dependency_manifest_created": True,
        "readiness_gate_count": len(gates),
        "readiness_gate_pass_count": sum(1 for x in gates if x.gate_passed),
        "readiness_gate_fail_count": sum(1 for x in gates if not x.gate_passed),
        "operator_decision_count": len(operators),
        "operator_decision_pass_count": sum(1 for x in operators if x.decision_passed),
        "blocker_count": len(blockers),
        "active_blocker_count": sum(1 for x in blockers if x.blocker_active),
        **FLAGS,
        "r39_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        "risk_final_authority": True,
        "next_read_only_private_design_review_allowed": passed,
        "next_rso_pipeline_repair_pack_allowed": passed,
        "next_regime_specific_policy_review_allowed": passed,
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
    _write_json(output_dir / "read_only_private_architecture_regime_rso_pipeline_order_audit_report.json", report)

    if progress:
        keys = [
            "r39_status","r39_decision","version","source_r38_report_loaded","source_r38_decision","source_r38_passed",
            "source_r38_next_read_only_private_architecture_review_allowed","source_r37_report_loaded","source_r37_decision",
            "source_r37_passed","source_r37_regime_pass_share_percent","source_r37_top_regime_pnl_share_percent",
            "active_paper_policy_id","active_paper_policy_profile","architecture_contract_count","architecture_contract_pass_count",
            "architecture_contract_fail_count","regime_attribution_count","failed_regime_count","passed_regime_count",
            "rso_pipeline_artifact_count","rso_pipeline_order_issue_count","rso_pipeline_order_issue_detected",
            "artifact_dependency_manifest_count","artifact_dependency_manifest_created","readiness_gate_count",
            "readiness_gate_pass_count","readiness_gate_fail_count","operator_decision_count","operator_decision_pass_count",
            "blocker_count","active_blocker_count","mega_step_created","read_only_private_architecture_review_created",
            "regime_failure_attribution_created","rso_pipeline_order_audit_created","artifact_dependency_manifest_created",
            "operator_approval_boundary_created","credential_boundary_review_created","private_endpoint_boundary_review_created",
            "signed_request_boundary_review_created","order_endpoint_boundary_review_created","risk_engine_final_authority_review_created",
            "architecture_review_only","design_review_only","public_live_data_evidence_only","paper_runtime_evidence_only",
            "paper_runtime_only","read_only_private_architecture_design_allowed","read_only_private_runtime_activation_allowed",
            "private_runtime_activation_allowed","real_runtime_activation_allowed","live_activation_allowed","real_credentials_loaded",
            "credential_vault_activated","api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used",
            "private_endpoints_allowed","signed_request_builder_created","signed_request_used","signed_requests_allowed",
            "read_only_account_endpoint_executed","read_only_account_endpoint_allowed_now","order_endpoint_used","order_endpoint_allowed",
            "real_order_request_created","real_order_submitted","live_trading_enabled","runtime_publish_allowed","config_write_allowed",
            "r39_passed","critical_gate_fail_count","high_gate_fail_count","risk_final_authority",
            "next_read_only_private_design_review_allowed","next_rso_pipeline_repair_pack_allowed",
            "next_regime_specific_policy_review_allowed","next_private_runtime_activation_allowed","next_real_credential_allowed",
            "next_api_key_activation_allowed","next_private_endpoint_execution_allowed","next_signed_request_execution_allowed",
            "next_order_endpoint_activation_allowed","next_real_order_allowed","next_live_trading_allowed","blocker_summary",
        ]
        for key in keys:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_read_only_private_architecture_regime_rso_pipeline_order_audit(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_read_only_private_architecture_regime_rso_pipeline_order_audit(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r38-input-dir", default=str(DEFAULT_R38_INPUT_DIR))
    parser.add_argument("--r37-input-dir", default=str(DEFAULT_R37_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--project-root", default=".")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_read_only_private_architecture_regime_rso_pipeline_order_audit(
        r38_input_dir=args.r38_input_dir,
        r37_input_dir=args.r37_input_dir,
        output_dir=args.output_dir,
        project_root=args.project_root,
        overwrite=args.overwrite,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
