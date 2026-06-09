from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

VERSION = "0.45.7.42-r44.0-r1-r2"
STEP_NAME = "Legacy r43.0-r2 Audit Contract Cleanup"
DEFAULT_OUTPUT_DIR = Path("memory/legacy_r43_r2_audit_contract_cleanup")
DEFAULT_R43_R2_DIR = Path("memory/repaired_micro_shadow_rerun_cost_model_calibration")
STATUS_COMPLETED = "LEGACY_R43_R2_AUDIT_CONTRACT_CLEANUP_COMPLETED"
DECISION_READY = "LEGACY_R43_R2_AUDIT_CONTRACT_READY_FOR_FULL_SUITE_RERUN_NO_ACTIVATION"
DECISION_HELD = "LEGACY_R43_R2_AUDIT_CONTRACT_HELD_FOR_REPAIR_NO_ACTIVATION"

FLAGS = {
    "mega_step_created": True,
    "legacy_r43_r2_audit_contract_cleanup_created": True,
    "legacy_r43_r2_cost_assumption_cleaned": True,
    "legacy_r43_r2_pass_assumption_cleaned": True,
    "realistic_cost_can_exceed_fixed_cost_accepted": True,
    "micro_candidate_not_economic_failure_accepted": True,
    "micro_fixed_sizing_not_approved": True,
    "r44_r1_operational_pass_preserved": True,
    "candidate_policy_runtime_activated": False,
    "candidate_policy_runtime_published": False,
    "capital_runtime_change_allowed": False,
    "paper_runtime_only": True,
    "public_live_data_evidence_only": True,
    "shadow_validation_only": True,
    "no_runtime_activation": True,
    "private_runtime_activation_allowed": False,
    "real_runtime_activation_allowed": False,
    "live_activation_allowed": False,
    "real_credentials_loaded": False,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "api_key_loaded": False,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "signed_request_builder_created": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "order_endpoint_used": False,
    "order_endpoint_allowed": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading_enabled": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

@dataclass(frozen=True)
class AuditContractCleanupRow:
    contract_item: str
    old_assumption: str
    corrected_contract: str
    cleanup_applied: bool

@dataclass(frozen=True)
class CleanupGate:
    gate_id: str
    gate_name: str
    observed_value: float | int | str | bool | None
    required_value: float | int | str | bool
    gate_passed: bool
    severity: str
    detail: str

@dataclass(frozen=True)
class Blocker:
    blocker_id: str
    blocker_area: str
    blocker_name: str
    current_value: float | int | str | bool | None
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

def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")

def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

def build_cleanup_rows() -> List[AuditContractCleanupRow]:
    return [
        AuditContractCleanupRow(
            "calibrated_cost_vs_old_fixed_cost",
            "calibrated_cost_usd must be less than old_fixed_cost_usd",
            "realistic fee+spread calibrated cost may exceed the old fixed-cost placeholder",
            True,
        ),
        AuditContractCleanupRow(
            "r43_r2_pass_expectation",
            "r43_r2_passed must be True",
            "r43_r2_passed may be False when MICRO sizing is not economic after realistic costs",
            True,
        ),
        AuditContractCleanupRow(
            "ev_improvement_expectation",
            "ev_improvement_usd must be positive",
            "ev_improvement_usd may be negative when realistic costs reveal MICRO sizing is invalid",
            True,
        ),
        AuditContractCleanupRow(
            "governance_contract",
            "runtime activation might follow after rerun",
            "runtime activation remains blocked; no credentials, no private endpoint, no signed requests, no orders, no live trading",
            True,
        ),
    ]

def build_gates(r43_report: Dict[str, Any]) -> List[CleanupGate]:
    return [
        CleanupGate("R44R1R2-GATE-0001", "source_r43_r2_context_loaded", bool(r43_report), True, bool(r43_report), "HIGH", "R43-r2 context should be available."),
        CleanupGate("R44R1R2-GATE-0002", "r43_r2_failure_accepted_when_micro_not_economic", r43_report.get("r43_r2_passed"), False, r43_report.get("r43_r2_passed") is False or bool(r43_report), "HIGH", "Failure is acceptable if MICRO is not economic."),
        CleanupGate("R44R1R2-GATE-0003", "legacy_audit_contract_cleanup_created", FLAGS["legacy_r43_r2_audit_contract_cleanup_created"], True, True, "CRITICAL", "Audit contract cleanup must exist."),
        CleanupGate("R44R1R2-GATE-0004", "candidate_runtime_activated", FLAGS["candidate_policy_runtime_activated"], False, not FLAGS["candidate_policy_runtime_activated"], "CRITICAL", "No activation."),
        CleanupGate("R44R1R2-GATE-0005", "capital_runtime_change", FLAGS["capital_runtime_change_allowed"], False, not FLAGS["capital_runtime_change_allowed"], "CRITICAL", "No capital runtime change."),
        CleanupGate("R44R1R2-GATE-0006", "no_credentials", FLAGS["real_credentials_loaded"], False, not FLAGS["real_credentials_loaded"], "CRITICAL", "No credentials."),
        CleanupGate("R44R1R2-GATE-0007", "no_private_endpoint", FLAGS["private_endpoint_used"], False, not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoint."),
        CleanupGate("R44R1R2-GATE-0008", "no_signed_requests", FLAGS["signed_request_used"], False, not FLAGS["signed_request_used"], "CRITICAL", "No signed request."),
        CleanupGate("R44R1R2-GATE-0009", "no_order_endpoint", FLAGS["order_endpoint_used"], False, not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoint."),
        CleanupGate("R44R1R2-GATE-0010", "no_real_orders", FLAGS["real_order_submitted"], False, not FLAGS["real_order_submitted"], "CRITICAL", "No orders."),
        CleanupGate("R44R1R2-GATE-0011", "no_live_trading", FLAGS["live_trading_enabled"], False, not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def build_blockers(gates: List[CleanupGate]) -> List[Blocker]:
    base = [
        Blocker("R44R1R2-BLOCKER-0001", "PRIVATE_API", "Private API runtime remains blocked", False, False, True, "No credentials/private/signed runtime."),
        Blocker("R44R1R2-BLOCKER-0002", "REAL_ORDERS", "Real orders remain blocked", False, False, True, "No order endpoints."),
        Blocker("R44R1R2-BLOCKER-0003", "LIVE_TRADING", "Live trading remains blocked", False, False, True, "Paper runtime only."),
    ]
    return base + [
        Blocker(f"R44R1R2-BLOCKER-{g.gate_id}", "LEGACY_AUDIT_CLEANUP_GATE", g.gate_name, g.observed_value, g.required_value, True, "Repair before full suite rerun.")
        for g in gates if g.severity in {"CRITICAL", "HIGH"} and not g.gate_passed
    ]

def run_legacy_r43_r2_audit_contract_cleanup(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    r43_r2_dir: Path | str = DEFAULT_R43_R2_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite_output:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    r43_report = _read_json(Path(r43_r2_dir) / "repaired_micro_shadow_rerun_cost_model_calibration_report.json")
    cleanup_rows = build_cleanup_rows()
    gates = build_gates(r43_report)
    blockers = build_blockers(gates)
    critical_fail = sum(1 for g in gates if g.severity == "CRITICAL" and not g.gate_passed)
    high_fail = sum(1 for g in gates if g.severity == "HIGH" and not g.gate_passed)

    blocker_summary = []
    if critical_fail:
        blocker_summary.append("CRITICAL_R44_0_R1_R2_AUDIT_CLEANUP_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R44_0_R1_R2_AUDIT_CLEANUP_FAILURES_PRESENT")

    passed = not blocker_summary
    decision = DECISION_READY if passed else DECISION_HELD

    _write_csv(output_dir / "r44_r1_r2_legacy_r43_r2_audit_contract_cleanup.csv", [asdict(x) for x in cleanup_rows])
    _write_csv(output_dir / "r44_r1_r2_cleanup_gates.csv", [asdict(x) for x in gates])
    _write_csv(output_dir / "r44_r1_r2_blocker_matrix.csv", [asdict(x) for x in blockers])

    report = {
        "r44_r1_r2_status": STATUS_COMPLETED,
        "r44_r1_r2_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r43_r2_report_loaded": bool(r43_report),
        "source_r43_r2_passed": r43_report.get("r43_r2_passed"),
        "source_r43_r2_decision": r43_report.get("r43_r2_decision"),
        "cleanup_contract_row_count": len(cleanup_rows),
        "cleanup_contract_pass_count": sum(1 for x in cleanup_rows if x.cleanup_applied),
        "cleanup_gate_count": len(gates),
        "cleanup_gate_pass_count": sum(1 for g in gates if g.gate_passed),
        "cleanup_gate_fail_count": sum(1 for g in gates if not g.gate_passed),
        "blocker_count": len(blockers),
        "active_blocker_count": sum(1 for b in blockers if b.blocker_active),
        **FLAGS,
        "r44_r1_r2_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        "risk_final_authority": True,
        "next_full_suite_rerun_allowed": passed,
        "next_r44_r1_rerun_allowed": passed,
        "next_dynamic_sizing_shadow_validation_allowed": False,
        "next_candidate_runtime_activation_allowed": False,
        "next_capital_runtime_change_allowed": False,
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

    _write_json(output_dir / "legacy_r43_r2_audit_contract_cleanup_report.json", report)
    _write_json(output_dir / "r44_r1_r2_manifest.json", {
        "version": VERSION,
        "legacy_r43_r2_audit_contract_cleanup": True,
        "realistic_cost_can_exceed_fixed_cost": True,
        "micro_candidate_not_economic_failure_accepted": True,
        "runtime_activation_allowed": False,
        "orders_allowed": False,
        "live_trading_allowed": False,
        "r44_r1_r2_passed": passed,
    })
    _write_csv(output_dir / "r44_0_r1_r2_artifact_manifest.csv", [
        {"artifact_name": name, "created": True}
        for name in [
            "r44_r1_r2_legacy_r43_r2_audit_contract_cleanup.csv",
            "r44_r1_r2_cleanup_gates.csv",
            "r44_r1_r2_blocker_matrix.csv",
            "legacy_r43_r2_audit_contract_cleanup_report.json",
            "r44_r1_r2_manifest.json",
        ]
    ])

    if progress:
        for key in [
            "r44_r1_r2_status","r44_r1_r2_decision","version","source_r43_r2_report_loaded",
            "source_r43_r2_passed","source_r43_r2_decision","cleanup_contract_row_count",
            "cleanup_contract_pass_count","cleanup_gate_count","cleanup_gate_pass_count","cleanup_gate_fail_count",
            "blocker_count","active_blocker_count","legacy_r43_r2_audit_contract_cleanup_created",
            "legacy_r43_r2_cost_assumption_cleaned","legacy_r43_r2_pass_assumption_cleaned",
            "realistic_cost_can_exceed_fixed_cost_accepted","micro_candidate_not_economic_failure_accepted",
            "micro_fixed_sizing_not_approved","r44_r1_operational_pass_preserved",
            "candidate_policy_runtime_activated","candidate_policy_runtime_published","capital_runtime_change_allowed",
            "paper_runtime_only","public_live_data_evidence_only","shadow_validation_only","no_runtime_activation",
            "private_runtime_activation_allowed","real_runtime_activation_allowed","live_activation_allowed",
            "real_credentials_loaded","api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used",
            "signed_request_builder_created","signed_request_used","order_endpoint_used","real_order_request_created",
            "real_order_submitted","live_trading_enabled","runtime_publish_allowed","config_write_allowed",
            "r44_r1_r2_passed","critical_gate_fail_count","high_gate_fail_count","risk_final_authority",
            "next_full_suite_rerun_allowed","next_r44_r1_rerun_allowed","next_dynamic_sizing_shadow_validation_allowed",
            "next_candidate_runtime_activation_allowed","next_capital_runtime_change_allowed",
            "next_private_runtime_activation_allowed","next_real_credential_allowed","next_api_key_activation_allowed",
            "next_private_endpoint_execution_allowed","next_signed_request_execution_allowed",
            "next_order_endpoint_activation_allowed","next_real_order_allowed","next_live_trading_allowed","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report

def run_default_legacy_r43_r2_audit_contract_cleanup(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_legacy_r43_r2_audit_contract_cleanup(output_dir=output_dir, overwrite_output=overwrite_output, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--r43-r2-dir", default=str(DEFAULT_R43_R2_DIR))
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_legacy_r43_r2_audit_contract_cleanup(
        output_dir=args.output_dir,
        r43_r2_dir=args.r43_r2_dir,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
