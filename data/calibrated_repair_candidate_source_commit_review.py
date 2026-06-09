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
    get_cost_aware_exit_policy_contract,
)

VERSION = "0.45.7.30-r32.0-r3"
STEP_NAME = "Calibrated Repair Candidate Source Commit Review"

DEFAULT_R32_R2_R1_INPUT_DIR = Path("memory/repair_candidate_boundary_calibration_review")
DEFAULT_OUTPUT_DIR = Path("memory/calibrated_repair_candidate_source_commit_review")

STATUS_COMPLETED = "CALIBRATED_REPAIR_CANDIDATE_SOURCE_COMMIT_REVIEW_COMPLETED"
DECISION_READY = "CALIBRATED_REPAIR_CANDIDATE_SOURCE_COMMIT_READY_FOR_DEFAULT_PAPER_POLICY_REVIEW_NO_ACTIVATION"
DECISION_HELD = "CALIBRATED_REPAIR_CANDIDATE_SOURCE_COMMIT_HELD_FOR_REPAIR_NO_ACTIVATION"

TARGET = {
    "calibrated_candidate_id": "R32R2R1-CAL-0003",
    "calibrated_candidate_name": "Strict Boundary Cooling",
    "calibrated_candidate_profile": "STRICT_BOUNDARY_COOLING",
    "source_scope": "SOURCE_COMMIT_REVIEW_ONLY",
    "activation_scope": "NO_ACTIVATION",
    "derived_from": "R32R2-CANDIDATE-0002",
    "derived_from_name": "Micro-Winner Breathing Floor",
}

FLAGS = {
    "source_commit_review_created": True,
    "calibrated_candidate_source_commit_review_only": True,
    "public_live_data_only": True,
    "paper_runtime_only": True,
    "default_paper_exit_policy_active": True,
    "current_default_paper_exit_policy_id": POLICY_ID,
    "calibrated_candidate_source_committed": True,
    "calibrated_candidate_activation_allowed": False,
    "calibrated_candidate_default_policy_activation": False,
    "runtime_policy_change_applied": False,
    "default_policy_change_applied": False,
    "source_commit_allowed_now": True,
    "operator_review_required_before_activation": True,
    "rollback_execution_created": False,
    "rollback_execution_allowed": False,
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
class SourceCommitRecord:
    commit_id: str
    candidate_id: str
    candidate_name: str
    candidate_profile: str
    source_version: str
    source_decision: str
    source_metric_name: str
    source_metric_value: float | str | bool
    committed_for_review: bool
    activation_allowed: bool

@dataclass(frozen=True)
class CommitLineageRecord:
    lineage_id: str
    current_candidate_id: str
    parent_candidate_id: str
    parent_candidate_name: str
    source_step: str
    source_report_loaded: bool
    lineage_validation_passed: bool

@dataclass(frozen=True)
class CommitGovernanceLock:
    lock_id: str
    lock_name: str
    observed_value: float | str | bool
    required_value: float | str | bool
    lock_passed: bool
    severity: str

@dataclass(frozen=True)
class CommitReadinessCheck:
    check_id: str
    check_name: str
    observed_value: float | str | bool
    required_value: float | str | bool
    check_passed: bool
    severity: str
    detail: str

@dataclass(frozen=True)
class CommitBlocker:
    blocker_id: str
    blocker_area: str
    blocker_name: str
    current_value: float | str | bool
    required_value: float | str | bool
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

def build_source_commit_records(source: Dict[str, Any]) -> List[SourceCommitRecord]:
    metrics = [
        ("best_win_rate_percent", source.get("best_win_rate_percent")),
        ("best_profit_factor", source.get("best_profit_factor")),
        ("best_net_pnl_usd", source.get("best_net_pnl_usd")),
        ("best_average_reward_risk_ratio", source.get("best_average_reward_risk_ratio")),
        ("best_window_pass_share_percent", source.get("best_window_pass_share_percent")),
        ("best_symbol_pass_share_percent", source.get("best_symbol_pass_share_percent")),
        ("best_top_window_pnl_share_percent", source.get("best_top_window_pnl_share_percent")),
        ("best_top_symbol_pnl_share_percent", source.get("best_top_symbol_pnl_share_percent")),
        ("best_calibration_passed", source.get("best_calibration_passed")),
    ]
    return [
        SourceCommitRecord(
            f"R32R3-COMMIT-{i:04d}",
            TARGET["calibrated_candidate_id"],
            TARGET["calibrated_candidate_name"],
            TARGET["calibrated_candidate_profile"],
            str(source.get("version", "")),
            str(source.get("boundary_calibration_decision", "")),
            name,
            value if value is not None else "",
            True,
            False,
        )
        for i, (name, value) in enumerate(metrics, start=1)
    ]

def build_lineage(source: Dict[str, Any]) -> List[CommitLineageRecord]:
    return [
        CommitLineageRecord(
            "R32R3-LINEAGE-0001",
            TARGET["calibrated_candidate_id"],
            TARGET["derived_from"],
            TARGET["derived_from_name"],
            "r32.0-r2-r1",
            bool(source),
            bool(source and source.get("best_calibration_id") == TARGET["calibrated_candidate_id"]),
        )
    ]

def build_locks(source: Dict[str, Any]) -> List[CommitGovernanceLock]:
    return [
        CommitGovernanceLock("R32R3-LOCK-0001", "no_activation_in_source_commit", FLAGS["calibrated_candidate_activation_allowed"], False, FLAGS["calibrated_candidate_activation_allowed"] is False, "CRITICAL"),
        CommitGovernanceLock("R32R3-LOCK-0002", "no_default_policy_change", FLAGS["default_policy_change_applied"], False, FLAGS["default_policy_change_applied"] is False, "CRITICAL"),
        CommitGovernanceLock("R32R3-LOCK-0003", "no_runtime_policy_change", FLAGS["runtime_policy_change_applied"], False, FLAGS["runtime_policy_change_applied"] is False, "CRITICAL"),
        CommitGovernanceLock("R32R3-LOCK-0004", "no_credentials", FLAGS["real_credentials_loaded"], False, FLAGS["real_credentials_loaded"] is False, "CRITICAL"),
        CommitGovernanceLock("R32R3-LOCK-0005", "no_api_key_input", FLAGS["api_key_input_allowed"], False, FLAGS["api_key_input_allowed"] is False, "CRITICAL"),
        CommitGovernanceLock("R32R3-LOCK-0006", "no_private_endpoint", FLAGS["private_endpoint_used"], False, FLAGS["private_endpoint_used"] is False, "CRITICAL"),
        CommitGovernanceLock("R32R3-LOCK-0007", "no_signed_request", FLAGS["signed_request_used"], False, FLAGS["signed_request_used"] is False, "CRITICAL"),
        CommitGovernanceLock("R32R3-LOCK-0008", "no_order_endpoint", FLAGS["order_endpoint_used"], False, FLAGS["order_endpoint_used"] is False, "CRITICAL"),
        CommitGovernanceLock("R32R3-LOCK-0009", "no_real_order", FLAGS["real_order_submitted"], False, FLAGS["real_order_submitted"] is False, "CRITICAL"),
        CommitGovernanceLock("R32R3-LOCK-0010", "no_live_trading", FLAGS["live_trading_enabled"], False, FLAGS["live_trading_enabled"] is False, "CRITICAL"),
    ]

def build_checks(source: Dict[str, Any], lineage: List[CommitLineageRecord], locks: List[CommitGovernanceLock]) -> List[CommitReadinessCheck]:
    return [
        CommitReadinessCheck("R32R3-CHECK-0001", "source_report_loaded", bool(source), True, bool(source), "CRITICAL", "r32.0 r2-r1 report is required."),
        CommitReadinessCheck("R32R3-CHECK-0002", "source_decision_ready", str(source.get("boundary_calibration_decision")), "REPAIR_CANDIDATE_BOUNDARY_CALIBRATION_READY_FOR_SOURCE_COMMIT_REVIEW_NO_ACTIVATION", source.get("boundary_calibration_decision") == "REPAIR_CANDIDATE_BOUNDARY_CALIBRATION_READY_FOR_SOURCE_COMMIT_REVIEW_NO_ACTIVATION", "CRITICAL", "Source calibration must be ready for source commit review."),
        CommitReadinessCheck("R32R3-CHECK-0003", "source_live_public_confirmed", source.get("network_used"), True, source.get("network_used") is True, "CRITICAL", "Source evidence must be live public data."),
        CommitReadinessCheck("R32R3-CHECK-0004", "source_public_data_source", str(source.get("public_data_source")), "BINANCE_PUBLIC_KLINES", source.get("public_data_source") == "BINANCE_PUBLIC_KLINES", "CRITICAL", "Only Binance public klines evidence is accepted."),
        CommitReadinessCheck("R32R3-CHECK-0005", "candidate_id_match", str(source.get("best_calibration_id")), TARGET["calibrated_candidate_id"], source.get("best_calibration_id") == TARGET["calibrated_candidate_id"], "CRITICAL", "Committed candidate must be r32.0 r2-r1 best calibration."),
        CommitReadinessCheck("R32R3-CHECK-0006", "candidate_passed", source.get("best_calibration_passed"), True, source.get("best_calibration_passed") is True, "CRITICAL", "Candidate must have passed calibration gates."),
        CommitReadinessCheck("R32R3-CHECK-0007", "win_rate_boundary", source.get("best_win_rate_percent", 0.0), "<=87", float(source.get("best_win_rate_percent", 999) or 999) <= 87.0, "CRITICAL", "Win-rate must be inside accepted boundary."),
        CommitReadinessCheck("R32R3-CHECK-0008", "window_stability", source.get("best_window_pass_share_percent", 0.0), ">=75", float(source.get("best_window_pass_share_percent", 0) or 0) >= 75.0, "HIGH", "Window stability required."),
        CommitReadinessCheck("R32R3-CHECK-0009", "profit_factor_floor", source.get("best_profit_factor", 0.0), ">=1.20", float(source.get("best_profit_factor", 0) or 0) >= 1.20, "CRITICAL", "PF required."),
        CommitReadinessCheck("R32R3-CHECK-0010", "net_pnl_positive", source.get("best_net_pnl_usd", 0.0), ">0", float(source.get("best_net_pnl_usd", 0) or 0) > 0, "CRITICAL", "Positive net PnL required."),
        CommitReadinessCheck("R32R3-CHECK-0011", "reward_risk_floor", source.get("best_average_reward_risk_ratio", 0.0), ">=1.0", float(source.get("best_average_reward_risk_ratio", 0) or 0) >= 1.0, "CRITICAL", "R:R required."),
        CommitReadinessCheck("R32R3-CHECK-0012", "lineage_validation", all(x.lineage_validation_passed for x in lineage), True, all(x.lineage_validation_passed for x in lineage), "CRITICAL", "Lineage must validate."),
        CommitReadinessCheck("R32R3-CHECK-0013", "governance_locks", all(x.lock_passed for x in locks), True, all(x.lock_passed for x in locks), "CRITICAL", "All governance locks must pass."),
    ]

def build_blockers(checks: List[CommitReadinessCheck]) -> List[CommitBlocker]:
    rows = [
        CommitBlocker("R32R3-BLOCKER-0001", "LIVE_TRADING", "Live trading remains blocked", False, False, True, "Continue paper runtime only"),
        CommitBlocker("R32R3-BLOCKER-0002", "PRIVATE_API", "Private API remains blocked", False, False, True, "No credentials/private/signed"),
        CommitBlocker("R32R3-BLOCKER-0003", "REAL_ORDERS", "Real orders remain blocked", False, False, True, "No order endpoints"),
        CommitBlocker("R32R3-BLOCKER-0004", "ACTIVATION", "Calibrated candidate activation remains blocked", False, False, True, "Next step must be default paper policy review, not activation"),
    ]
    for check in checks:
        if check.severity in ("CRITICAL", "HIGH") and not check.check_passed:
            rows.append(CommitBlocker(f"R32R3-BLOCKER-{check.check_id}", "SOURCE_COMMIT_REVIEW", check.check_name, check.observed_value, check.required_value, True, "Repair source evidence before commit"))
    return rows

def run_calibrated_repair_candidate_source_commit_review(
    r32_r2_r1_input_dir: Path | str = DEFAULT_R32_R2_R1_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r32_r2_r1_input_dir = Path(r32_r2_r1_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    source = _read_json(r32_r2_r1_input_dir / "repair_candidate_boundary_calibration_review_report.json")
    policy_contract = get_cost_aware_exit_policy_contract()
    records = build_source_commit_records(source)
    lineage = build_lineage(source)
    locks = build_locks(source)
    checks = build_checks(source, lineage, locks)
    blockers = build_blockers(checks)

    critical_fail = sum(1 for c in checks if not c.check_passed and c.severity == "CRITICAL")
    high_fail = sum(1 for c in checks if not c.check_passed and c.severity == "HIGH")
    blocker_summary: List[str] = []
    if not source:
        blocker_summary.append("SOURCE_R32_R2_R1_REPORT_MISSING")
    if critical_fail:
        blocker_summary.append("CRITICAL_R32_0_R3_SOURCE_COMMIT_GATE_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R32_0_R3_SOURCE_COMMIT_GATE_FAILURES_PRESENT")

    passed = not blocker_summary
    decision = DECISION_READY if passed else DECISION_HELD

    artifacts = {
        "calibrated_candidate_source_commit_records.csv": [asdict(row) for row in records],
        "calibrated_candidate_lineage.csv": [asdict(row) for row in lineage],
        "calibrated_candidate_governance_locks.csv": [asdict(row) for row in locks],
        "source_commit_readiness_checks.csv": [asdict(row) for row in checks],
        "source_commit_blocker_matrix.csv": [asdict(row) for row in blockers],
    }
    for name, rows in artifacts.items():
        _write_csv(output_dir / name, rows)
    _write_json(output_dir / "current_default_paper_exit_policy_contract.json", policy_contract)
    _write_json(output_dir / "calibrated_candidate_source_commit_manifest.json", {
        "version": VERSION,
        "created_utc": _now(),
        **TARGET,
        "source_commit_review_only": True,
        "activation_allowed": False,
        "default_policy_change_applied": False,
        "runtime_policy_change_applied": False,
    })
    _write_csv(output_dir / "r32_0_r3_artifact_manifest.csv", [
        {"artifact_name": name, "artifact_type": name.replace(".csv", ""), "created": True}
        for name in artifacts
    ] + [
        {"artifact_name": "current_default_paper_exit_policy_contract.json", "artifact_type": "policy_contract", "created": True},
        {"artifact_name": "calibrated_candidate_source_commit_manifest.json", "artifact_type": "source_commit_manifest", "created": True},
        {"artifact_name": "calibrated_repair_candidate_source_commit_review_report.json", "artifact_type": "report", "created": True},
    ])

    report = {
        "source_commit_status": STATUS_COMPLETED,
        "source_commit_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r32_r2_r1_report_loaded": bool(source),
        "source_r32_r2_r1_decision": source.get("boundary_calibration_decision"),
        "source_r32_r2_r1_candidate_id": source.get("best_calibration_id"),
        "source_r32_r2_r1_candidate_name": source.get("best_calibration_name"),
        "source_r32_r2_r1_candidate_profile": source.get("best_calibration_profile"),
        "source_r32_r2_r1_network_used": source.get("network_used"),
        "source_r32_r2_r1_public_data_source": source.get("public_data_source"),
        "source_r32_r2_r1_win_rate_percent": source.get("best_win_rate_percent"),
        "source_r32_r2_r1_profit_factor": source.get("best_profit_factor"),
        "source_r32_r2_r1_net_pnl_usd": source.get("best_net_pnl_usd"),
        "source_r32_r2_r1_average_reward_risk_ratio": source.get("best_average_reward_risk_ratio"),
        "source_r32_r2_r1_window_pass_share_percent": source.get("best_window_pass_share_percent"),
        "source_r32_r2_r1_symbol_pass_share_percent": source.get("best_symbol_pass_share_percent"),
        "committed_candidate_id": TARGET["calibrated_candidate_id"],
        "committed_candidate_name": TARGET["calibrated_candidate_name"],
        "committed_candidate_profile": TARGET["calibrated_candidate_profile"],
        "committed_candidate_scope": TARGET["source_scope"],
        "committed_candidate_activation_scope": TARGET["activation_scope"],
        "active_policy_id": POLICY_ID,
        "active_policy_scope": POLICY_SCOPE,
        "active_policy_contract_loaded": bool(policy_contract),
        "source_commit_record_count": len(records),
        "lineage_record_count": len(lineage),
        "governance_lock_count": len(locks),
        "governance_lock_pass_count": sum(1 for x in locks if x.lock_passed),
        "source_commit_check_count": len(checks),
        "source_commit_check_pass_count": sum(1 for x in checks if x.check_passed),
        "source_commit_check_fail_count": sum(1 for x in checks if not x.check_passed),
        "blocker_count": len(blockers),
        "active_blocker_count": sum(1 for x in blockers if x.blocker_active),
        **FLAGS,
        "source_commit_review_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        "risk_final_authority": True,
        "next_default_paper_policy_review_allowed": passed,
        "next_policy_activation_allowed": False,
        "next_real_credential_allowed": False,
        "next_api_key_activation_allowed": False,
        "next_private_endpoint_execution_allowed": False,
        "next_order_endpoint_activation_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blocker_summary)),
    }
    _write_json(output_dir / "calibrated_repair_candidate_source_commit_review_report.json", report)

    if progress:
        for key in [
            "source_commit_status","source_commit_decision","version","source_r32_r2_r1_decision",
            "source_r32_r2_r1_report_loaded","source_r32_r2_r1_candidate_id","source_r32_r2_r1_candidate_name",
            "source_r32_r2_r1_candidate_profile","source_r32_r2_r1_network_used","source_r32_r2_r1_public_data_source",
            "source_r32_r2_r1_win_rate_percent","source_r32_r2_r1_profit_factor","source_r32_r2_r1_net_pnl_usd",
            "source_r32_r2_r1_average_reward_risk_ratio","source_r32_r2_r1_window_pass_share_percent",
            "source_r32_r2_r1_symbol_pass_share_percent","committed_candidate_id","committed_candidate_name",
            "committed_candidate_profile","committed_candidate_scope","committed_candidate_activation_scope",
            "active_policy_id","active_policy_scope","active_policy_contract_loaded","source_commit_record_count",
            "lineage_record_count","governance_lock_count","governance_lock_pass_count","source_commit_check_count",
            "source_commit_check_pass_count","source_commit_check_fail_count","blocker_count","active_blocker_count",
            "source_commit_review_created","calibrated_candidate_source_commit_review_only","public_live_data_only",
            "paper_runtime_only","default_paper_exit_policy_active","current_default_paper_exit_policy_id",
            "calibrated_candidate_source_committed","calibrated_candidate_activation_allowed",
            "calibrated_candidate_default_policy_activation","runtime_policy_change_applied","default_policy_change_applied",
            "source_commit_allowed_now","operator_review_required_before_activation","rollback_execution_created",
            "rollback_execution_allowed","real_credentials_loaded","api_key_required","api_key_input_allowed",
            "api_key_loaded","private_endpoint_used","signed_request_used","order_endpoint_used","real_order_request_created",
            "real_order_submitted","live_trading_enabled","runtime_publish_allowed","config_write_allowed",
            "source_commit_review_passed","critical_gate_fail_count","high_gate_fail_count","risk_final_authority",
            "next_default_paper_policy_review_allowed","next_policy_activation_allowed","next_real_credential_allowed",
            "next_api_key_activation_allowed","next_private_endpoint_execution_allowed","next_order_endpoint_activation_allowed",
            "next_real_order_allowed","next_live_trading_allowed","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_calibrated_repair_candidate_source_commit_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_calibrated_repair_candidate_source_commit_review(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r32-r2-r1-input-dir", default=str(DEFAULT_R32_R2_R1_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_calibrated_repair_candidate_source_commit_review(
        r32_r2_r1_input_dir=args.r32_r2_r1_input_dir,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
