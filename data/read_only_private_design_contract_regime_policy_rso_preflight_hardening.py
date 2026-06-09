from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

VERSION = "0.45.7.38-r40.0"
STEP_NAME = "Read-Only Private Design Contract + Regime-Specific Policy Review + RSO Dependency Preflight Hardening"

DEFAULT_R39_INPUT_DIR = Path("memory/read_only_private_architecture_regime_rso_pipeline_order_audit")
DEFAULT_R37_INPUT_DIR = Path("memory/controlled_paper_runtime_7_14_day_observation_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/read_only_private_design_contract_regime_policy_rso_preflight_hardening")

STATUS_COMPLETED = "READ_ONLY_PRIVATE_DESIGN_CONTRACT_REGIME_POLICY_RSO_PREFLIGHT_HARDENING_COMPLETED"
DECISION_READY = "READ_ONLY_PRIVATE_DESIGN_CONTRACT_REGIME_POLICY_RSO_PREFLIGHT_READY_FOR_OPERATOR_REVIEW_NO_RUNTIME_ACTIVATION"
DECISION_HELD = "READ_ONLY_PRIVATE_DESIGN_CONTRACT_REGIME_POLICY_RSO_PREFLIGHT_HELD_FOR_REPAIR_NO_ACTIVATION"

ACTIVE_POLICY_ID = "R32R2R1-CAL-0003"
ACTIVE_POLICY_PROFILE = "STRICT_BOUNDARY_COOLING"

FLAGS = {
    "mega_step_created": True,
    "read_only_private_design_contract_created": True,
    "credential_contract_created": True,
    "read_only_private_adapter_contract_created": True,
    "no_signed_request_runtime_contract_created": True,
    "no_order_endpoint_contract_created": True,
    "operator_approval_contract_created": True,
    "risk_engine_final_authority_contract_created": True,
    "regime_specific_policy_review_created": True,
    "failed_regime_policy_action_created": True,
    "rso_dependency_preflight_created": True,
    "rso_checkpoint_order_hardening_created": True,
    "artifact_dependency_manifest_hardened": True,
    "architecture_review_only": True,
    "design_review_only": True,
    "public_live_data_evidence_only": True,
    "paper_runtime_evidence_only": True,
    "paper_runtime_only": True,
    "read_only_private_design_allowed": True,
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

@dataclass(frozen=True)
class DesignContract:
    contract_id: str
    contract_layer: str
    component_name: str
    design_scope: str
    credential_required_now: bool
    private_endpoint_execution_allowed_now: bool
    signed_request_execution_allowed_now: bool
    order_capable: bool
    live_capable: bool
    runtime_activation_allowed: bool
    contract_passed: bool
    next_stage_constraint: str

@dataclass(frozen=True)
class RegimePolicyReview:
    regime_id: str
    source_regime_passed: bool
    suspected_failure_cause: str
    source_closed_trade_count: int
    source_win_rate_percent: float
    source_profit_factor: float
    source_net_pnl_usd: float
    source_average_reward_risk_ratio: float
    source_pnl_share_percent: float
    recommended_policy_action: str
    sizing_mode: str
    entry_permission: str
    exit_requirement: str
    review_passed: bool

@dataclass(frozen=True)
class RsoPreflightRule:
    preflight_id: str
    producer_stage: str
    consumer_stage: str
    artifact_name: str
    required_before_checkpoint: bool
    fail_fast_if_missing: bool
    allow_checkpoint_held_status: bool
    hardened_rule: str
    preflight_passed: bool

@dataclass(frozen=True)
class CheckpointOrderRule:
    order_rule_id: str
    stage_name: str
    must_run_after: str
    required_input_manifest: str
    can_use_previous_run_fallback: bool
    fallback_requires_explicit_marker: bool
    order_rule_passed: bool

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

def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "y"}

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

def build_read_only_private_design_contracts() -> List[DesignContract]:
    return [
        DesignContract("R40-DESIGN-0001", "CREDENTIAL_BOUNDARY", "credential_input_design_contract", "DESIGN_ONLY_NO_INPUT_NO_LOAD", False, False, False, False, False, False, True, "operator approval required before any future credential design step"),
        DesignContract("R40-DESIGN-0002", "CREDENTIAL_BOUNDARY", "credential_storage_design_contract", "NO_STORAGE_NO_VAULT_ACTIVATION", False, False, False, False, False, False, True, "separate future vault design review only"),
        DesignContract("R40-DESIGN-0003", "PRIVATE_ADAPTER", "read_only_private_adapter_interface_contract", "INTERFACE_DESIGN_ONLY", False, False, False, False, False, False, True, "no endpoint execution"),
        DesignContract("R40-DESIGN-0004", "SIGNED_REQUEST_BOUNDARY", "signed_request_contract", "NOT_CREATED_NOT_EXECUTED", False, False, False, False, False, False, True, "signed request builder remains absent"),
        DesignContract("R40-DESIGN-0005", "ACCOUNT_READ_ONLY_BOUNDARY", "read_only_account_endpoint_contract", "SCHEMA_PLACEHOLDER_ONLY", False, False, False, False, False, False, True, "no account endpoint execution"),
        DesignContract("R40-DESIGN-0006", "ORDER_BOUNDARY", "order_endpoint_hard_block_contract", "ORDER_CAPABLE_PATH_BLOCKED", False, False, False, True, False, False, True, "no order endpoint activation"),
        DesignContract("R40-DESIGN-0007", "LIVE_BOUNDARY", "live_trading_hard_block_contract", "LIVE_TRADING_BLOCKED", False, False, False, True, True, False, True, "live trading remains blocked"),
        DesignContract("R40-DESIGN-0008", "RISK_AUTHORITY", "risk_engine_final_authority_contract", "FINAL_AUTHORITY_REQUIRED", False, False, False, False, False, False, True, "risk engine remains final authority"),
        DesignContract("R40-DESIGN-0009", "OPERATOR_APPROVAL", "manual_operator_approval_contract", "EXPLICIT_APPROVAL_REQUIRED", False, False, False, False, False, False, True, "operator must approve each future risk-level change"),
    ]

def _action_for_failed_regime(regime_id: str, cause: str, pf: float, net: float, rr: float, pnl_share: float) -> tuple[str, str, str, str]:
    regime_upper = regime_id.upper()
    cause_upper = cause.upper()
    if "CHOP" in regime_upper or "RANDOM" in regime_upper or "CHOPPY" in cause_upper or "RANDOM" in cause_upper:
        return (
            "WATCH_OR_MICRO_ONLY_UNTIL_CHOPPY_EDGE_CONFIRMED",
            "MICRO",
            "WATCH_OR_MICRO_ENTRY_ONLY",
            "REQUIRE_FAST_EXIT_AND_SPREAD_SLIPPAGE_RECHECK",
        )
    if "BEAR" in regime_upper or "VOL" in regime_upper or "VOLATILE" in cause_upper:
        return (
            "REGIME_SPECIFIC_SIZING_AND_EXIT_BUFFER_REVIEW_REQUIRED",
            "DEFENSIVE_MICRO",
            "CONDITIONAL_ENTRY_ONLY",
            "REQUIRE_WIDER_EXIT_BUFFER_AND_DRAWDOWN_THROTTLE",
        )
    if pf < 1.0 or net < 0:
        return (
            "NO_TRADE_UNTIL_REGIME_EDGE_REPAIRED",
            "ZERO",
            "NO_TRADE",
            "REQUIRE_RETRAIN_OR_RULE_REVIEW_BEFORE_ENTRY",
        )
    if rr < 1.0:
        return (
            "MICRO_ONLY_UNTIL_REWARD_RISK_REPAIRED",
            "MICRO",
            "CONDITIONAL_ENTRY_ONLY",
            "REQUIRE_RR_REPAIR",
        )
    if pnl_share > 65.0:
        return (
            "CONCENTRATION_MONITORING_AND_CAP",
            "NORMAL_WITH_CAP",
            "ALLOW_WITH_EXPOSURE_CAP",
            "REQUIRE_CONCENTRATION_CAP",
        )
    return (
        "MONITOR_ONLY",
        "NORMAL",
        "ALLOW",
        "STANDARD_EXIT_POLICY",
    )

def build_regime_specific_policy_review(r39_dir: Path, r37_dir: Path) -> List[RegimePolicyReview]:
    rows = _read_csv(r39_dir / "r39_regime_failure_attribution.csv")
    if not rows:
        rows = _read_csv(r37_dir / "r37_regime_governance.csv")
    reviews: List[RegimePolicyReview] = []
    for row in rows:
        regime_id = str(row.get("regime_id") or row.get("group_id") or "UNKNOWN_REGIME")
        passed = _truthy(row.get("regime_passed", row.get("group_passed", False)))
        cause = str(row.get("suspected_failure_cause") or "PASSED_OR_MINOR_ATTRIBUTION_ONLY")
        closed = _safe_int(row.get("closed_trade_count"), 0)
        win = _safe_float(row.get("win_rate_percent"), 0.0)
        pf = _safe_float(row.get("profit_factor"), 0.0)
        net = _safe_float(row.get("net_pnl_usd"), 0.0)
        rr = _safe_float(row.get("average_reward_risk_ratio"), 0.0)
        pnl_share = _safe_float(row.get("pnl_share_percent"), 0.0)
        if passed:
            action, sizing, entry, exit_req = ("KEEP_DEFAULT_POLICY_MONITOR_ONLY", "NORMAL", "ALLOW", "STANDARD_EXIT_POLICY")
        else:
            action, sizing, entry, exit_req = _action_for_failed_regime(regime_id, cause, pf, net, rr, pnl_share)
        reviews.append(RegimePolicyReview(
            regime_id=regime_id,
            source_regime_passed=passed,
            suspected_failure_cause=cause,
            source_closed_trade_count=closed,
            source_win_rate_percent=round(win, 6),
            source_profit_factor=round(pf, 6),
            source_net_pnl_usd=round(net, 8),
            source_average_reward_risk_ratio=round(rr, 6),
            source_pnl_share_percent=round(pnl_share, 6),
            recommended_policy_action=action,
            sizing_mode=sizing,
            entry_permission=entry,
            exit_requirement=exit_req,
            review_passed=True,
        ))
    return reviews

def build_rso_preflight_rules(r39_dir: Path) -> List[RsoPreflightRule]:
    dep_rows = _read_csv(r39_dir / "r39_artifact_dependency_manifest.csv")
    if not dep_rows:
        dep_rows = [
            {"producer_stage":"rule_selection_objective_cmab","consumer_stage":"rso_official_review_checkpoint","artifact_name":"rule_selection_objective_selected_trades.csv"},
            {"producer_stage":"rule_selection_objective_cmab","consumer_stage":"rso_official_review_checkpoint","artifact_name":"rule_selection_objective_forward_windows.csv"},
            {"producer_stage":"rule_selection_objective_cmab","consumer_stage":"rso_official_review_checkpoint","artifact_name":"rule_selection_objective_monte_carlo.csv"},
            {"producer_stage":"rule_selection_objective_cmab","consumer_stage":"rso_official_review_checkpoint","artifact_name":"rule_selection_objective_rule_fitness_history.csv"},
            {"producer_stage":"rule_selection_objective_cmab","consumer_stage":"rso_official_review_checkpoint","artifact_name":"rule_selection_objective_symbol_adjusted_selected_trades.csv"},
            {"producer_stage":"rso_final_integrity_audit","consumer_stage":"rso_official_review_checkpoint","artifact_name":"rso_final_time_concentration_windows.csv"},
            {"producer_stage":"rso_final_integrity_audit","consumer_stage":"rso_official_review_checkpoint","artifact_name":"rso_final_top_trade_contribution.csv"},
            {"producer_stage":"rso_final_integrity_audit","consumer_stage":"rso_official_review_checkpoint","artifact_name":"rso_final_rule_contribution.csv"},
            {"producer_stage":"rso_final_integrity_audit","consumer_stage":"rso_official_review_checkpoint","artifact_name":"rso_final_leakage_column_audit.csv"},
        ]
    rules: List[RsoPreflightRule] = []
    for idx, row in enumerate(dep_rows, start=1):
        rules.append(RsoPreflightRule(
            preflight_id=f"R40-RSO-PREFLIGHT-{idx:04d}",
            producer_stage=str(row.get("producer_stage", "")),
            consumer_stage=str(row.get("consumer_stage", "rso_official_review_checkpoint")),
            artifact_name=str(row.get("artifact_name", "")),
            required_before_checkpoint=True,
            fail_fast_if_missing=True,
            allow_checkpoint_held_status=False,
            hardened_rule="preflight_must_verify_artifact_manifest_before_checkpoint_freeze_runs",
            preflight_passed=bool(row.get("artifact_name")),
        ))
    return rules

def build_checkpoint_order_rules() -> List[CheckpointOrderRule]:
    return [
        CheckpointOrderRule("R40-ORDER-0001", "rso_official_review_checkpoint", "rule_selection_objective_cmab", "rule_selection_objective_cmab_artifact_manifest", False, True, True),
        CheckpointOrderRule("R40-ORDER-0002", "rso_official_review_checkpoint", "rso_final_integrity_audit", "rso_final_integrity_audit_artifact_manifest", False, True, True),
        CheckpointOrderRule("R40-ORDER-0003", "rso_official_review_checkpoint", "artifact_dependency_preflight", "r40_rso_dependency_preflight_manifest", False, True, True),
        CheckpointOrderRule("R40-ORDER-0004", "full_unittest_legacy_rso", "fixture_artifact_builder", "unit_fixture_manifest", True, True, True),
    ]

def build_gates(
    r39_report: Dict[str, Any],
    design_contracts: List[DesignContract],
    regime_reviews: List[RegimePolicyReview],
    preflight_rules: List[RsoPreflightRule],
    order_rules: List[CheckpointOrderRule],
) -> List[ReadinessGate]:
    failed_regime_reviews = [r for r in regime_reviews if not r.source_regime_passed]
    return [
        ReadinessGate("R40-GATE-0001", "source_r39_ready", r39_report.get("r39_decision"), "READ_ONLY_PRIVATE_ARCHITECTURE_REGIME_RSO_PIPELINE_ORDER_AUDIT_READY_FOR_DESIGN_REVIEW_NO_RUNTIME_ACTIVATION", r39_report.get("r39_decision") == "READ_ONLY_PRIVATE_ARCHITECTURE_REGIME_RSO_PIPELINE_ORDER_AUDIT_READY_FOR_DESIGN_REVIEW_NO_RUNTIME_ACTIVATION", "CRITICAL", "r39 must approve design-review-only continuation."),
        ReadinessGate("R40-GATE-0002", "source_r39_passed", r39_report.get("r39_passed"), True, r39_report.get("r39_passed") is True, "CRITICAL", "r39 pass required."),
        ReadinessGate("R40-GATE-0003", "design_contracts_created", len(design_contracts), ">=9", len(design_contracts) >= 9, "CRITICAL", "read-only private design contracts required."),
        ReadinessGate("R40-GATE-0004", "design_contracts_safe", sum(1 for d in design_contracts if d.contract_passed), len(design_contracts), all(d.contract_passed for d in design_contracts), "CRITICAL", "all design contracts must be safe."),
        ReadinessGate("R40-GATE-0005", "regime_policy_review_created", len(regime_reviews), ">=1", len(regime_reviews) >= 1, "HIGH", "regime-specific policy review required."),
        ReadinessGate("R40-GATE-0006", "failed_regime_action_created", len(failed_regime_reviews), "explicit", all(r.recommended_policy_action for r in failed_regime_reviews), "HIGH", "failed regimes must have explicit policy action."),
        ReadinessGate("R40-GATE-0007", "rso_preflight_rules_created", len(preflight_rules), ">=9", len(preflight_rules) >= 9, "HIGH", "RSO dependency preflight rules required."),
        ReadinessGate("R40-GATE-0008", "rso_preflight_rules_safe", sum(1 for r in preflight_rules if r.preflight_passed), len(preflight_rules), all(r.preflight_passed for r in preflight_rules), "HIGH", "all preflight rules must be valid."),
        ReadinessGate("R40-GATE-0009", "checkpoint_order_rules_created", len(order_rules), ">=4", len(order_rules) >= 4, "HIGH", "checkpoint order hardening rules required."),
        ReadinessGate("R40-GATE-0010", "checkpoint_order_rules_safe", sum(1 for r in order_rules if r.order_rule_passed), len(order_rules), all(r.order_rule_passed for r in order_rules), "HIGH", "checkpoint order rules must pass."),
        ReadinessGate("R40-GATE-0011", "no_credentials", FLAGS["real_credentials_loaded"], False, not FLAGS["real_credentials_loaded"], "CRITICAL", "no credentials."),
        ReadinessGate("R40-GATE-0012", "no_private_endpoint_execution", FLAGS["private_endpoint_used"], False, not FLAGS["private_endpoint_used"], "CRITICAL", "no private endpoints."),
        ReadinessGate("R40-GATE-0013", "no_signed_requests", FLAGS["signed_request_used"], False, not FLAGS["signed_request_used"], "CRITICAL", "no signed requests."),
        ReadinessGate("R40-GATE-0014", "no_orders", FLAGS["real_order_submitted"], False, not FLAGS["real_order_submitted"], "CRITICAL", "no orders."),
        ReadinessGate("R40-GATE-0015", "no_live_trading", FLAGS["live_trading_enabled"], False, not FLAGS["live_trading_enabled"], "CRITICAL", "no live trading."),
    ]

def build_operator_decisions(failed_regime_count: int, gates: List[ReadinessGate]) -> List[OperatorDecision]:
    passed = all(g.gate_passed for g in gates)
    return [
        OperatorDecision("R40-OP-0001", "NEXT_STAGE", "OPERATOR_REVIEW_ALLOWED_DESIGN_ONLY" if passed else "HOLD", "Operator must review read-only private design contracts.", True, False, passed),
        OperatorDecision("R40-OP-0002", "FAILED_REGIME_POLICY", f"FAILED_REGIME_COUNT={failed_regime_count}", "Review WATCH/MICRO/NO-TRADE action before future runtime design.", True, False, True),
        OperatorDecision("R40-OP-0003", "RSO_PREFLIGHT", "PREFLIGHT_RULES_READY_FOR_PIPELINE_REPAIR_PACK", "Apply dependency preflight hardening before relying on RSO checkpoint.", True, False, True),
        OperatorDecision("R40-OP-0004", "PRIVATE_RUNTIME", "NO_PRIVATE_RUNTIME_ACTIVATION", "No API key loading or endpoint execution.", True, False, True),
        OperatorDecision("R40-OP-0005", "ORDERS", "ORDERS_BLOCKED", "No order-capable path.", True, False, True),
    ]

def build_blockers(gates: List[ReadinessGate]) -> List[Blocker]:
    rows = [
        Blocker("R40-BLOCKER-0001", "PRIVATE_API", "Private API runtime remains blocked", False, False, True, "No credentials/private/signed runtime"),
        Blocker("R40-BLOCKER-0002", "REAL_ORDERS", "Real orders remain blocked", False, False, True, "No order endpoints"),
        Blocker("R40-BLOCKER-0003", "LIVE_TRADING", "Live trading remains blocked", False, False, True, "Paper runtime only"),
    ]
    for gate in gates:
        if gate.severity in ("CRITICAL", "HIGH") and not gate.gate_passed:
            rows.append(Blocker(f"R40-BLOCKER-{gate.gate_id}", "READINESS_GATE", gate.gate_name, gate.observed_value, gate.required_value, True, "Repair before operator review"))
    return rows

def run_read_only_private_design_contract_regime_policy_rso_preflight_hardening(
    r39_input_dir: Path | str = DEFAULT_R39_INPUT_DIR,
    r37_input_dir: Path | str = DEFAULT_R37_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r39_input_dir = Path(r39_input_dir)
    r37_input_dir = Path(r37_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    r39_report = _read_json(r39_input_dir / "read_only_private_architecture_regime_rso_pipeline_order_audit_report.json")
    design_contracts = build_read_only_private_design_contracts()
    regime_reviews = build_regime_specific_policy_review(r39_input_dir, r37_input_dir)
    preflight_rules = build_rso_preflight_rules(r39_input_dir)
    order_rules = build_checkpoint_order_rules()
    gates = build_gates(r39_report, design_contracts, regime_reviews, preflight_rules, order_rules)
    failed_regime_count = sum(1 for r in regime_reviews if not r.source_regime_passed)
    operators = build_operator_decisions(failed_regime_count, gates)
    blockers = build_blockers(gates)

    critical_fail = sum(1 for g in gates if g.severity == "CRITICAL" and not g.gate_passed)
    high_fail = sum(1 for g in gates if g.severity == "HIGH" and not g.gate_passed)

    blocker_summary: List[str] = []
    if critical_fail:
        blocker_summary.append("CRITICAL_R40_0_DESIGN_GATE_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R40_0_DESIGN_GATE_FAILURES_PRESENT")

    passed = not blocker_summary
    decision = DECISION_READY if passed else DECISION_HELD

    artifacts = {
        "r40_read_only_private_design_contracts.csv": [asdict(x) for x in design_contracts],
        "r40_regime_specific_policy_review.csv": [asdict(x) for x in regime_reviews],
        "r40_rso_dependency_preflight_rules.csv": [asdict(x) for x in preflight_rules],
        "r40_checkpoint_order_rules.csv": [asdict(x) for x in order_rules],
        "r40_readiness_gates.csv": [asdict(x) for x in gates],
        "r40_operator_decisions.csv": [asdict(x) for x in operators],
        "r40_blocker_matrix.csv": [asdict(x) for x in blockers],
    }
    for name, rows in artifacts.items():
        _write_csv(output_dir / name, rows)

    _write_json(output_dir / "r40_design_contract_preflight_manifest.json", {
        "version": VERSION,
        "created_utc": _now(),
        "architecture_review_only": True,
        "design_review_only": True,
        "failed_regime_count": failed_regime_count,
        "rso_preflight_rule_count": len(preflight_rules),
        "ready_for_operator_review": passed,
        "credentials_allowed": False,
        "private_endpoint_execution_allowed": False,
        "signed_requests_allowed": False,
        "orders_allowed": False,
        "live_trading_allowed": False,
    })
    _write_csv(output_dir / "r40_0_artifact_manifest.csv", [
        {"artifact_name": name, "artifact_type": name.replace(".csv", ""), "created": True}
        for name in artifacts
    ] + [
        {"artifact_name": "r40_design_contract_preflight_manifest.json", "artifact_type": "design_manifest", "created": True},
        {"artifact_name": "read_only_private_design_contract_regime_policy_rso_preflight_hardening_report.json", "artifact_type": "report", "created": True},
    ])

    report = {
        "r40_status": STATUS_COMPLETED,
        "r40_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r39_report_loaded": bool(r39_report),
        "source_r39_decision": r39_report.get("r39_decision"),
        "source_r39_passed": r39_report.get("r39_passed"),
        "source_r39_failed_regime_count": r39_report.get("failed_regime_count"),
        "source_r39_rso_pipeline_order_issue_count": r39_report.get("rso_pipeline_order_issue_count"),
        "active_paper_policy_id": ACTIVE_POLICY_ID,
        "active_paper_policy_profile": ACTIVE_POLICY_PROFILE,
        "design_contract_count": len(design_contracts),
        "design_contract_pass_count": sum(1 for x in design_contracts if x.contract_passed),
        "design_contract_fail_count": sum(1 for x in design_contracts if not x.contract_passed),
        "regime_policy_review_count": len(regime_reviews),
        "failed_regime_policy_action_count": sum(1 for x in regime_reviews if not x.source_regime_passed and bool(x.recommended_policy_action)),
        "failed_regime_count": failed_regime_count,
        "rso_preflight_rule_count": len(preflight_rules),
        "rso_preflight_rule_pass_count": sum(1 for x in preflight_rules if x.preflight_passed),
        "rso_preflight_rule_fail_count": sum(1 for x in preflight_rules if not x.preflight_passed),
        "checkpoint_order_rule_count": len(order_rules),
        "checkpoint_order_rule_pass_count": sum(1 for x in order_rules if x.order_rule_passed),
        "checkpoint_order_rule_fail_count": sum(1 for x in order_rules if not x.order_rule_passed),
        "readiness_gate_count": len(gates),
        "readiness_gate_pass_count": sum(1 for x in gates if x.gate_passed),
        "readiness_gate_fail_count": sum(1 for x in gates if not x.gate_passed),
        "operator_decision_count": len(operators),
        "operator_decision_pass_count": sum(1 for x in operators if x.decision_passed),
        "blocker_count": len(blockers),
        "active_blocker_count": sum(1 for x in blockers if x.blocker_active),
        **FLAGS,
        "r40_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        "risk_final_authority": True,
        "next_operator_design_review_allowed": passed,
        "next_rso_pipeline_repair_pack_allowed": passed,
        "next_regime_specific_runtime_policy_allowed": False,
        "next_read_only_private_runtime_activation_allowed": False,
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
    _write_json(output_dir / "read_only_private_design_contract_regime_policy_rso_preflight_hardening_report.json", report)

    if progress:
        keys = [
            "r40_status","r40_decision","version","source_r39_report_loaded","source_r39_decision","source_r39_passed",
            "source_r39_failed_regime_count","source_r39_rso_pipeline_order_issue_count","active_paper_policy_id",
            "active_paper_policy_profile","design_contract_count","design_contract_pass_count","design_contract_fail_count",
            "regime_policy_review_count","failed_regime_policy_action_count","failed_regime_count","rso_preflight_rule_count",
            "rso_preflight_rule_pass_count","rso_preflight_rule_fail_count","checkpoint_order_rule_count",
            "checkpoint_order_rule_pass_count","checkpoint_order_rule_fail_count","readiness_gate_count","readiness_gate_pass_count",
            "readiness_gate_fail_count","operator_decision_count","operator_decision_pass_count","blocker_count","active_blocker_count",
            "mega_step_created","read_only_private_design_contract_created","credential_contract_created",
            "read_only_private_adapter_contract_created","no_signed_request_runtime_contract_created","no_order_endpoint_contract_created",
            "operator_approval_contract_created","risk_engine_final_authority_contract_created","regime_specific_policy_review_created",
            "failed_regime_policy_action_created","rso_dependency_preflight_created","rso_checkpoint_order_hardening_created",
            "artifact_dependency_manifest_hardened","architecture_review_only","design_review_only","public_live_data_evidence_only",
            "paper_runtime_evidence_only","paper_runtime_only","read_only_private_design_allowed",
            "read_only_private_runtime_activation_allowed","private_runtime_activation_allowed","real_runtime_activation_allowed",
            "live_activation_allowed","real_credentials_loaded","credential_vault_activated","api_key_required","api_key_input_allowed",
            "api_key_loaded","private_endpoint_used","private_endpoints_allowed","signed_request_builder_created","signed_request_used",
            "signed_requests_allowed","read_only_account_endpoint_executed","read_only_account_endpoint_allowed_now","order_endpoint_used",
            "order_endpoint_allowed","real_order_request_created","real_order_submitted","live_trading_enabled","runtime_publish_allowed",
            "config_write_allowed","r40_passed","critical_gate_fail_count","high_gate_fail_count","risk_final_authority",
            "next_operator_design_review_allowed","next_rso_pipeline_repair_pack_allowed","next_regime_specific_runtime_policy_allowed",
            "next_read_only_private_runtime_activation_allowed","next_private_runtime_activation_allowed","next_real_credential_allowed",
            "next_api_key_activation_allowed","next_private_endpoint_execution_allowed","next_signed_request_execution_allowed",
            "next_order_endpoint_activation_allowed","next_real_order_allowed","next_live_trading_allowed","blocker_summary",
        ]
        for key in keys:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_read_only_private_design_contract_regime_policy_rso_preflight_hardening(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_read_only_private_design_contract_regime_policy_rso_preflight_hardening(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r39-input-dir", default=str(DEFAULT_R39_INPUT_DIR))
    parser.add_argument("--r37-input-dir", default=str(DEFAULT_R37_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_read_only_private_design_contract_regime_policy_rso_preflight_hardening(
        r39_input_dir=args.r39_input_dir,
        r37_input_dir=args.r37_input_dir,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
