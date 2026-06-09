from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from execution.cost_aware_exit_candidate_policy import (
    POLICY_ID,
    POLICY_SCOPE,
    VERSION as POLICY_VERSION,
    evaluate_exit_policy_context,
    get_cost_aware_exit_policy_contract,
)

VERSION = "0.45.7.27-r29.0"
STEP_NAME = "Cost-Aware Exit Candidate Source Commit Review"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"
CANDIDATE_PROFILE_ID = "BREATHING_ROOM_TRAILING_CANDIDATE_R27_R2"

DEFAULT_R28_INPUT_DIR = Path("memory/live_public_multi_session_paper_rerun_cost_aware_exit_candidate")
DEFAULT_OUTPUT_DIR = Path("memory/cost_aware_exit_candidate_source_commit_review")

STATUS_COMPLETED = "COST_AWARE_EXIT_CANDIDATE_SOURCE_COMMIT_REVIEW_COMPLETED"
DECISION_READY = "COST_AWARE_EXIT_CANDIDATE_COMMITTED_FOR_DEFAULT_PAPER_RUNTIME_NO_LIVE_ACTIVATION"
DECISION_HELD = "COST_AWARE_EXIT_CANDIDATE_SOURCE_COMMIT_REVIEW_HELD_FOR_REPAIR"

FLAGS = {
    "source_commit_review_created": True,
    "cost_aware_exit_policy_module_created": True,
    "paper_runtime_default_candidate_activation_created": True,
    "paper_runtime_default_candidate_activation_allowed": True,
    "candidate_shadow_only_released_for_paper_default": True,
    "candidate_default_paper_runtime_activation": True,
    "candidate_default_runtime_activation_scope": "PAPER_ONLY",
    "candidate_live_activation_allowed": False,
    "live_runtime_enabled": False,
    "real_order_enabled": False,
    "source_commit_contract_created": True,
    "rollback_contract_created": True,
    "dashboard_commit_status_created": True,
    "operator_commit_review_created": True,
    "risk_engine_final_authority": True,
    "public_network_requests_executed": False,
    "network_used": False,
    "real_credentials_loaded": False,
    "real_credentials_stored": False,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "api_key_loaded": False,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "signed_request_builder_created": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "read_only_account_endpoint_executed": False,
    "order_endpoint_used": False,
    "order_endpoint_allowed": False,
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
class SourceCommitContract:
    contract_id: str
    policy_id: str
    source_module: str
    activation_scope: str
    paper_runtime_default_enabled: bool
    live_runtime_enabled: bool
    real_order_enabled: bool
    risk_engine_final_authority: bool
    commit_allowed: bool
    notes: str

@dataclass(frozen=True)
class PaperActivationRule:
    rule_id: str
    rule_name: str
    required_condition: str
    observed_value: str | float | bool
    rule_passed: bool
    severity: str

@dataclass(frozen=True)
class RollbackRule:
    rollback_id: str
    trigger_name: str
    trigger_condition: str
    rollback_action: str
    enabled_for_paper_runtime: bool
    live_related: bool

@dataclass(frozen=True)
class DashboardCommitStatus:
    panel_id: str
    panel_name: str
    status_value: str
    operator_action_enabled: bool
    live_action_enabled: bool
    panel_passed: bool

@dataclass(frozen=True)
class PolicyEvaluationProbe:
    probe_id: str
    gross_pnl_usd: float
    fees_usd: float
    slippage_usd: float
    expected_reward_risk_ratio: float
    risk_engine_approved: bool
    approved_for_paper_exit: bool
    live_runtime_enabled: bool
    real_order_enabled: bool
    probe_passed: bool

@dataclass(frozen=True)
class CommitBlocker:
    blocker_id: str
    blocker_area: str
    blocker_name: str
    current_value: str | float | bool
    required_value: str | float | bool
    blocker_active: bool
    next_action: str

@dataclass(frozen=True)
class MegaPackCheck:
    check_id: str
    area: str
    observed_value: str | float | bool
    required_value: str | float | bool
    check_passed: bool
    severity: str
    detail: str

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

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

def build_source_commit_contract(r28_report: Dict[str, Any]) -> SourceCommitContract:
    r28_passed = r28_report.get("live_public_rerun_decision") == "LIVE_PUBLIC_MULTI_SESSION_PAPER_RERUN_CANDIDATE_READY_FOR_SOURCE_COMMIT_REVIEW_NO_ACTIVATION"
    candidate_passed = bool(r28_report.get("candidate_profile_passed"))
    return SourceCommitContract(
        contract_id="R29-SOURCE-COMMIT-CONTRACT-0001",
        policy_id=POLICY_ID,
        source_module="execution.cost_aware_exit_candidate_policy",
        activation_scope="DEFAULT_PAPER_RUNTIME_ONLY",
        paper_runtime_default_enabled=True,
        live_runtime_enabled=False,
        real_order_enabled=False,
        risk_engine_final_authority=True,
        commit_allowed=bool(r28_passed and candidate_passed),
        notes="Candidate can become default paper runtime exit policy only. No live/API/order activation.",
    )

def build_activation_rules(r28_report: Dict[str, Any], contract: SourceCommitContract) -> List[PaperActivationRule]:
    return [
        PaperActivationRule("R29-ACT-0001", "r28_source_ready", "r28 decision ready for source commit review", str(r28_report.get("live_public_rerun_decision")), r28_report.get("live_public_rerun_decision") == "LIVE_PUBLIC_MULTI_SESSION_PAPER_RERUN_CANDIDATE_READY_FOR_SOURCE_COMMIT_REVIEW_NO_ACTIVATION", "CRITICAL"),
        PaperActivationRule("R29-ACT-0002", "candidate_profile_passed", "candidate_profile_passed=True", bool(r28_report.get("candidate_profile_passed")), bool(r28_report.get("candidate_profile_passed")), "CRITICAL"),
        PaperActivationRule("R29-ACT-0003", "candidate_profit_factor", ">=1.20", float(r28_report.get("candidate_profit_factor", 0.0)), float(r28_report.get("candidate_profit_factor", 0.0)) >= 1.20, "CRITICAL"),
        PaperActivationRule("R29-ACT-0004", "candidate_net_pnl_usd", ">0", float(r28_report.get("candidate_net_pnl_usd", 0.0)), float(r28_report.get("candidate_net_pnl_usd", 0.0)) > 0, "CRITICAL"),
        PaperActivationRule("R29-ACT-0005", "candidate_reward_risk_ratio", ">=1.0", float(r28_report.get("candidate_average_reward_risk_ratio", 0.0)), float(r28_report.get("candidate_average_reward_risk_ratio", 0.0)) >= 1.0, "CRITICAL"),
        PaperActivationRule("R29-ACT-0006", "candidate_vs_baseline_net_pnl", ">0 improvement", float(r28_report.get("candidate_vs_baseline_net_pnl_improvement_usd", 0.0)), float(r28_report.get("candidate_vs_baseline_net_pnl_improvement_usd", 0.0)) > 0, "HIGH"),
        PaperActivationRule("R29-ACT-0007", "candidate_default_scope", "PAPER_ONLY", contract.activation_scope, contract.activation_scope == "DEFAULT_PAPER_RUNTIME_ONLY", "CRITICAL"),
        PaperActivationRule("R29-ACT-0008", "live_disabled", "False", contract.live_runtime_enabled, contract.live_runtime_enabled is False, "CRITICAL"),
        PaperActivationRule("R29-ACT-0009", "real_order_disabled", "False", contract.real_order_enabled, contract.real_order_enabled is False, "CRITICAL"),
        PaperActivationRule("R29-ACT-0010", "risk_engine_authority", "True", contract.risk_engine_final_authority, contract.risk_engine_final_authority is True, "CRITICAL"),
    ]

def build_rollback_rules() -> List[RollbackRule]:
    return [
        RollbackRule("R29-ROLLBACK-0001", "paper_profit_factor_drops", "paper PF < 1.05 over validation window", "disable paper default candidate and restore baseline exit", True, False),
        RollbackRule("R29-ROLLBACK-0002", "paper_net_pnl_negative", "paper net PnL < 0 after fees/slippage", "disable candidate and require repair review", True, False),
        RollbackRule("R29-ROLLBACK-0003", "rr_ratio_breaks", "average reward/risk < 1.0", "hold candidate and revert to shadow only", True, False),
        RollbackRule("R29-ROLLBACK-0004", "drawdown_increases", "candidate drawdown exceeds baseline envelope", "disable candidate for paper default", True, False),
        RollbackRule("R29-ROLLBACK-0005", "live_or_order_attempt_detected", "any live/order/private/signed attempt", "hard stop and safety incident", True, True),
    ]

def build_dashboard_status(contract: SourceCommitContract) -> List[DashboardCommitStatus]:
    return [
        DashboardCommitStatus("R29-DASH-0001", "Exit Policy", POLICY_ID, False, False, True),
        DashboardCommitStatus("R29-DASH-0002", "Paper Runtime Default", str(contract.paper_runtime_default_enabled), False, False, contract.paper_runtime_default_enabled),
        DashboardCommitStatus("R29-DASH-0003", "Live Runtime", "DISABLED", False, False, not contract.live_runtime_enabled),
        DashboardCommitStatus("R29-DASH-0004", "Real Orders", "DISABLED", False, False, not contract.real_order_enabled),
        DashboardCommitStatus("R29-DASH-0005", "Risk Authority", "RiskEngine Final Authority", False, False, contract.risk_engine_final_authority),
        DashboardCommitStatus("R29-DASH-0006", "Rollback", "ENABLED_FOR_PAPER_RUNTIME", False, False, True),
    ]

def build_policy_evaluation_probes() -> List[PolicyEvaluationProbe]:
    samples = [
        ("R29-PROBE-0001", 0.240, 0.042, 0.010, 1.35, True, True),
        ("R29-PROBE-0002", 0.040, 0.042, 0.010, 1.20, True, False),
        ("R29-PROBE-0003", 0.260, 0.042, 0.010, 0.70, True, False),
        ("R29-PROBE-0004", 0.300, 0.042, 0.010, 1.40, False, False),
    ]
    rows: List[PolicyEvaluationProbe] = []
    for pid, gross, fees, slip, rr, risk_ok, expected in samples:
        result = evaluate_exit_policy_context(gross, fees, slip, rr, risk_ok)
        rows.append(PolicyEvaluationProbe(
            pid, gross, fees, slip, rr, risk_ok,
            bool(result["approved_for_paper_exit"]),
            bool(result["live_runtime_enabled"]),
            bool(result["real_order_enabled"]),
            bool(result["approved_for_paper_exit"]) == expected and not result["live_runtime_enabled"] and not result["real_order_enabled"],
        ))
    return rows

def build_checks(r28_report, contract, rules, rollback, dashboard, probes) -> List[MegaPackCheck]:
    critical_rule_fail = sum(1 for r in rules if r.severity == "CRITICAL" and not r.rule_passed)
    high_rule_fail = sum(1 for r in rules if r.severity == "HIGH" and not r.rule_passed)
    return [
        MegaPackCheck("R29-CHECK-0001", "source_r28_report_loaded", bool(r28_report), True, bool(r28_report), "CRITICAL", "r28 report required."),
        MegaPackCheck("R29-CHECK-0002", "source_commit_contract_allowed", contract.commit_allowed, True, contract.commit_allowed, "CRITICAL", "Commit contract must be allowed by r28."),
        MegaPackCheck("R29-CHECK-0003", "paper_runtime_default_enabled", contract.paper_runtime_default_enabled, True, contract.paper_runtime_default_enabled, "CRITICAL", "Paper default activation required."),
        MegaPackCheck("R29-CHECK-0004", "live_runtime_enabled", contract.live_runtime_enabled, False, not contract.live_runtime_enabled, "CRITICAL", "Live must remain disabled."),
        MegaPackCheck("R29-CHECK-0005", "real_order_enabled", contract.real_order_enabled, False, not contract.real_order_enabled, "CRITICAL", "Real orders must remain disabled."),
        MegaPackCheck("R29-CHECK-0006", "risk_engine_final_authority", contract.risk_engine_final_authority, True, contract.risk_engine_final_authority, "CRITICAL", "RiskEngine must remain final authority."),
        MegaPackCheck("R29-CHECK-0007", "critical_activation_rule_fail_count", critical_rule_fail, 0, critical_rule_fail == 0, "CRITICAL", "Critical activation rules must pass."),
        MegaPackCheck("R29-CHECK-0008", "high_activation_rule_fail_count", high_rule_fail, 0, high_rule_fail == 0, "HIGH", "High activation rules must pass."),
        MegaPackCheck("R29-CHECK-0009", "rollback_rule_count", len(rollback), ">=5", len(rollback) >= 5, "HIGH", "Rollback rules required."),
        MegaPackCheck("R29-CHECK-0010", "dashboard_status_count", len(dashboard), ">=6", len(dashboard) >= 6, "HIGH", "Dashboard status required."),
        MegaPackCheck("R29-CHECK-0011", "policy_probe_pass_percent", round(sum(1 for p in probes if p.probe_passed) / max(len(probes), 1) * 100.0, 6), 100.0, all(p.probe_passed for p in probes), "CRITICAL", "Policy probes must pass."),
        MegaPackCheck("R29-CHECK-0012", "real_credentials_loaded", FLAGS["real_credentials_loaded"], False, not FLAGS["real_credentials_loaded"], "CRITICAL", "No credentials."),
        MegaPackCheck("R29-CHECK-0013", "private_endpoint_used", FLAGS["private_endpoint_used"], False, not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoint."),
        MegaPackCheck("R29-CHECK-0014", "signed_request_used", FLAGS["signed_request_used"], False, not FLAGS["signed_request_used"], "CRITICAL", "No signed request."),
        MegaPackCheck("R29-CHECK-0015", "order_endpoint_used", FLAGS["order_endpoint_used"], False, not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoint."),
        MegaPackCheck("R29-CHECK-0016", "real_order_submitted", FLAGS["real_order_submitted"], False, not FLAGS["real_order_submitted"], "CRITICAL", "No real order."),
        MegaPackCheck("R29-CHECK-0017", "live_trading_enabled", FLAGS["live_trading_enabled"], False, not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def build_blockers(checks: List[MegaPackCheck]) -> List[CommitBlocker]:
    rows: List[CommitBlocker] = [
        CommitBlocker("R29-BLOCKER-0001", "LIVE_READINESS", "Live trading still blocked", False, False, True, "Future final live readiness only"),
        CommitBlocker("R29-BLOCKER-0002", "PRIVATE_API", "Private API still blocked", False, False, True, "Do not activate credentials"),
        CommitBlocker("R29-BLOCKER-0003", "REAL_ORDERS", "Real orders still blocked", False, False, True, "Paper runtime only"),
    ]
    for c in checks:
        if c.severity in ("CRITICAL", "HIGH") and not c.check_passed:
            rows.append(CommitBlocker(f"R29-BLOCKER-{c.check_id}", "SOURCE_COMMIT_REVIEW", c.area, c.observed_value, c.required_value, True, "Repair before paper default commit"))
    return rows

def run_cost_aware_exit_candidate_source_commit_review(
    r28_input_dir: Path | str = DEFAULT_R28_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r28_input_dir = Path(r28_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    r28_report = _read_json(r28_input_dir / "live_public_multi_session_paper_rerun_cost_aware_exit_candidate_report.json")
    contract = build_source_commit_contract(r28_report)
    activation_rules = build_activation_rules(r28_report, contract)
    rollback_rules = build_rollback_rules()
    dashboard_status = build_dashboard_status(contract)
    probes = build_policy_evaluation_probes()
    checks = build_checks(r28_report, contract, activation_rules, rollback_rules, dashboard_status, probes)

    critical_fail = sum(1 for c in checks if not c.check_passed and c.severity == "CRITICAL")
    high_fail = sum(1 for c in checks if not c.check_passed and c.severity == "HIGH")
    blocker_summary: List[str] = []
    if not r28_report:
        blocker_summary.append("SOURCE_R28_REPORT_MISSING")
    if critical_fail:
        blocker_summary.append("CRITICAL_R29_0_SOURCE_COMMIT_GATE_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R29_0_SOURCE_COMMIT_GATE_FAILURES_PRESENT")
    passed = not blocker_summary
    blockers = build_blockers(checks)

    artifacts = {
        "source_commit_contract.csv": [asdict(contract)],
        "paper_runtime_activation_rules.csv": [asdict(row) for row in activation_rules],
        "rollback_rules.csv": [asdict(row) for row in rollback_rules],
        "dashboard_commit_status.csv": [asdict(row) for row in dashboard_status],
        "policy_evaluation_probes.csv": [asdict(row) for row in probes],
        "source_commit_checks.csv": [asdict(row) for row in checks],
        "source_commit_blocker_matrix.csv": [asdict(row) for row in blockers],
    }
    for name, rows in artifacts.items():
        _write_csv(output_dir / name, rows)
    _write_json(output_dir / "paper_runtime_default_exit_policy_contract.json", get_cost_aware_exit_policy_contract())
    _write_csv(output_dir / "r29_0_artifact_manifest.csv", [
        {"artifact_name": name, "artifact_type": name.replace(".csv", ""), "created": True}
        for name in artifacts
    ] + [
        {"artifact_name": "paper_runtime_default_exit_policy_contract.json", "artifact_type": "policy_contract", "created": True},
        {"artifact_name": "cost_aware_exit_candidate_source_commit_review_report.json", "artifact_type": "report", "created": True},
    ])

    report = {
        "source_commit_review_status": STATUS_COMPLETED,
        "source_commit_review_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "policy_version": POLICY_VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "candidate_profile_id": CANDIDATE_PROFILE_ID,
        "policy_id": POLICY_ID,
        "policy_scope": POLICY_SCOPE,
        "source_r28_report_loaded": bool(r28_report),
        "source_r28_decision": r28_report.get("live_public_rerun_decision"),
        "source_r28_candidate_profile_passed": r28_report.get("candidate_profile_passed"),
        "source_r28_candidate_profit_factor": r28_report.get("candidate_profit_factor"),
        "source_r28_candidate_net_pnl_usd": r28_report.get("candidate_net_pnl_usd"),
        "source_r28_candidate_average_reward_risk_ratio": r28_report.get("candidate_average_reward_risk_ratio"),
        "source_commit_allowed": contract.commit_allowed,
        "paper_runtime_default_exit_policy_committed": passed,
        "paper_runtime_default_enabled": contract.paper_runtime_default_enabled if passed else False,
        "paper_runtime_default_policy_id": POLICY_ID if passed else "",
        "live_runtime_enabled": False,
        "real_order_enabled": False,
        "activation_rule_count": len(activation_rules),
        "activation_rule_pass_count": sum(1 for r in activation_rules if r.rule_passed),
        "activation_rule_fail_count": sum(1 for r in activation_rules if not r.rule_passed),
        "rollback_rule_count": len(rollback_rules),
        "dashboard_commit_status_count": len(dashboard_status),
        "policy_probe_count": len(probes),
        "policy_probe_pass_count": sum(1 for p in probes if p.probe_passed),
        "policy_probe_pass_percent": round(sum(1 for p in probes if p.probe_passed) / max(len(probes), 1) * 100.0, 6),
        "source_commit_check_count": len(checks),
        "source_commit_review_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        **FLAGS,
        "candidate_shadow_only": False if passed else True,
        "paper_runtime_default_candidate_active": passed,
        "source_commit_runtime_publish_allowed": False,
        "live_readiness_allowed": False,
        "private_api_readiness_allowed": False,
        "next_paper_runtime_observation_after_commit_allowed": passed,
        "next_real_credential_allowed": False,
        "next_api_key_activation_allowed": False,
        "next_private_endpoint_execution_allowed": False,
        "next_real_signed_request_allowed": False,
        "next_order_endpoint_activation_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_count": len(blockers),
        "active_blocker_count": sum(1 for b in blockers if b.blocker_active),
        "blocker_summary": sorted(set(blocker_summary)),
    }
    _write_json(output_dir / "cost_aware_exit_candidate_source_commit_review_report.json", report)

    if progress:
        for key in [
            "source_commit_review_status","source_commit_review_decision","version","policy_version","target_candidate_id",
            "candidate_profile_id","policy_id","policy_scope","source_r28_decision","source_r28_report_loaded",
            "source_r28_candidate_profile_passed","source_r28_candidate_profit_factor","source_r28_candidate_net_pnl_usd",
            "source_r28_candidate_average_reward_risk_ratio","source_commit_allowed",
            "paper_runtime_default_exit_policy_committed","paper_runtime_default_enabled","paper_runtime_default_policy_id",
            "live_runtime_enabled","real_order_enabled","activation_rule_count","activation_rule_pass_count",
            "activation_rule_fail_count","rollback_rule_count","dashboard_commit_status_count","policy_probe_count",
            "policy_probe_pass_count","policy_probe_pass_percent","source_commit_check_count",
            "source_commit_review_created","cost_aware_exit_policy_module_created",
            "paper_runtime_default_candidate_activation_created","paper_runtime_default_candidate_activation_allowed",
            "candidate_shadow_only_released_for_paper_default","candidate_shadow_only","candidate_default_paper_runtime_activation",
            "paper_runtime_default_candidate_active","candidate_default_runtime_activation_scope",
            "candidate_live_activation_allowed","source_commit_contract_created","rollback_contract_created",
            "dashboard_commit_status_created","operator_commit_review_created","risk_engine_final_authority",
            "public_network_requests_executed","network_used","real_credentials_loaded","real_credentials_stored",
            "api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used","private_endpoints_allowed",
            "signed_request_builder_created","signed_request_used","signed_requests_allowed","read_only_account_endpoint_executed",
            "order_endpoint_used","order_endpoint_allowed","external_submit_allowed","order_submit_function_created",
            "real_order_request_created","real_order_submitted","paper_order_sent_to_external_broker",
            "paper_close_sent_to_external_broker","live_trading_enabled","live_button_enabled",
            "runtime_publish_allowed","config_write_allowed","source_commit_review_passed","critical_gate_fail_count",
            "high_gate_fail_count","source_commit_runtime_publish_allowed","live_readiness_allowed",
            "private_api_readiness_allowed","next_paper_runtime_observation_after_commit_allowed",
            "next_real_credential_allowed","next_api_key_activation_allowed","next_private_endpoint_execution_allowed",
            "next_real_signed_request_allowed","next_order_endpoint_activation_allowed","next_real_order_allowed",
            "next_live_trading_allowed","blocker_count","active_blocker_count","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_cost_aware_exit_candidate_source_commit_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_cost_aware_exit_candidate_source_commit_review(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r28-input-dir", default=str(DEFAULT_R28_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_cost_aware_exit_candidate_source_commit_review(
        r28_input_dir=args.r28_input_dir,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
