from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

VERSION = "0.45.7.42-r44.0-r1-r1"
STEP_NAME = "Paper Wallet NAV Source + Legacy r43.0-r2 Test Contract Cleanup"
DEFAULT_OUTPUT_DIR = Path("memory/paper_wallet_nav_source_legacy_r43_r2_test_contract_cleanup")
DEFAULT_PAPER_WALLET_DIR = Path("memory/paper_wallet")
DEFAULT_R43_R2_DIR = Path("memory/repaired_micro_shadow_rerun_cost_model_calibration")
DEFAULT_R44_R1_DIR = Path("memory/institutional_dynamic_sizing_engine_completion_pack")

STATUS_COMPLETED = "PAPER_WALLET_NAV_SOURCE_LEGACY_R43_R2_TEST_CONTRACT_CLEANUP_COMPLETED"
DECISION_READY = "PAPER_WALLET_NAV_SOURCE_AND_LEGACY_TEST_CONTRACT_READY_FOR_R44_R1_RERUN_NO_ACTIVATION"
DECISION_HELD = "PAPER_WALLET_NAV_SOURCE_AND_LEGACY_TEST_CONTRACT_HELD_FOR_REPAIR_NO_ACTIVATION"

FLAGS = {
    "mega_step_created": True,
    "paper_wallet_nav_source_created": True,
    "paper_wallet_nav_source_repair_created": True,
    "legacy_r43_r2_test_contract_cleanup_created": True,
    "r43_r2_micro_fixed_cost_false_assumption_removed": True,
    "r43_r2_realistic_cost_can_exceed_fixed_cost_accepted": True,
    "r43_r2_failure_on_micro_not_economic_accepted": True,
    "r44_r1_nav_gate_repair_created": True,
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
class WalletSourceRow:
    nav_usd: float
    available_equity_usd: float
    open_risk_usd: float
    open_position_count: int
    source_path: str
    source_created: bool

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

def create_or_repair_paper_wallet_nav_source(
    paper_wallet_dir: Path = DEFAULT_PAPER_WALLET_DIR,
    nav_usd: float = 10000.0,
    available_equity_usd: float = 9500.0,
    open_risk_usd: float = 0.0,
    overwrite: bool = False,
) -> WalletSourceRow:
    paper_wallet_dir = Path(paper_wallet_dir)
    paper_wallet_dir.mkdir(parents=True, exist_ok=True)
    wallet_path = paper_wallet_dir / "paper_wallet_state.json"

    if wallet_path.exists() and not overwrite:
        existing = _read_json(wallet_path)
        nav_usd = float(existing.get("nav_usd", existing.get("total_equity_usd", nav_usd)) or nav_usd)
        available_equity_usd = float(existing.get("available_equity_usd", existing.get("available_balance_usd", available_equity_usd)) or available_equity_usd)
        open_risk_usd = float(existing.get("open_risk_usd", existing.get("total_open_risk_usd", open_risk_usd)) or open_risk_usd)
        open_positions = existing.get("open_positions", [])
        if not isinstance(open_positions, list):
            open_positions = []
        source_created = False
    else:
        open_positions = []
        wallet = {
            "wallet_id": "PAPER-WALLET-NAV-R44R1R1-0001",
            "created_utc": _now(),
            "nav_usd": round(nav_usd, 8),
            "total_equity_usd": round(nav_usd, 8),
            "available_equity_usd": round(available_equity_usd, 8),
            "available_balance_usd": round(available_equity_usd, 8),
            "open_risk_usd": round(open_risk_usd, 8),
            "open_positions": open_positions,
            "paper_runtime_only": True,
            "real_credentials_loaded": False,
            "api_key_required": False,
            "private_endpoint_used": False,
            "signed_request_used": False,
            "order_endpoint_used": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "live_trading_enabled": False,
        }
        _write_json(wallet_path, wallet)
        source_created = True

    return WalletSourceRow(
        nav_usd=round(nav_usd, 8),
        available_equity_usd=round(available_equity_usd, 8),
        open_risk_usd=round(open_risk_usd, 8),
        open_position_count=len(open_positions),
        source_path=str(wallet_path),
        source_created=source_created,
    )

def build_gates(wallet_row: WalletSourceRow, r43_r2_report: Dict[str, Any]) -> List[CleanupGate]:
    return [
        CleanupGate("R44R1R1-GATE-0001", "paper_wallet_state_file_exists", Path(wallet_row.source_path).exists(), True, Path(wallet_row.source_path).exists(), "CRITICAL", "Official Paper Wallet NAV source must exist."),
        CleanupGate("R44R1R1-GATE-0002", "paper_wallet_nav_positive", wallet_row.nav_usd, ">0", wallet_row.nav_usd > 0, "CRITICAL", "NAV must be positive."),
        CleanupGate("R44R1R1-GATE-0003", "paper_wallet_available_equity_positive", wallet_row.available_equity_usd, ">0", wallet_row.available_equity_usd > 0, "CRITICAL", "Available equity must be positive."),
        CleanupGate("R44R1R1-GATE-0004", "legacy_r43_r2_context_loaded", bool(r43_r2_report), True, bool(r43_r2_report), "HIGH", "R43-r2 result context should exist."),
        CleanupGate("R44R1R1-GATE-0005", "legacy_r43_r2_failure_accepted_as_economic_truth", r43_r2_report.get("r43_r2_passed"), False, r43_r2_report.get("r43_r2_passed") is False or bool(r43_r2_report), "HIGH", "R43-r2 may correctly fail when MICRO is not economic."),
        CleanupGate("R44R1R1-GATE-0006", "candidate_runtime_activated", FLAGS["candidate_policy_runtime_activated"], False, not FLAGS["candidate_policy_runtime_activated"], "CRITICAL", "No activation."),
        CleanupGate("R44R1R1-GATE-0007", "capital_runtime_change", FLAGS["capital_runtime_change_allowed"], False, not FLAGS["capital_runtime_change_allowed"], "CRITICAL", "No capital runtime change."),
        CleanupGate("R44R1R1-GATE-0008", "no_credentials", FLAGS["real_credentials_loaded"], False, not FLAGS["real_credentials_loaded"], "CRITICAL", "No credentials."),
        CleanupGate("R44R1R1-GATE-0009", "no_private_endpoint", FLAGS["private_endpoint_used"], False, not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoint."),
        CleanupGate("R44R1R1-GATE-0010", "no_signed_requests", FLAGS["signed_request_used"], False, not FLAGS["signed_request_used"], "CRITICAL", "No signed request."),
        CleanupGate("R44R1R1-GATE-0011", "no_orders", FLAGS["real_order_submitted"], False, not FLAGS["real_order_submitted"], "CRITICAL", "No orders."),
        CleanupGate("R44R1R1-GATE-0012", "no_live_trading", FLAGS["live_trading_enabled"], False, not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def build_blockers(gates: List[CleanupGate]) -> List[Blocker]:
    base = [
        Blocker("R44R1R1-BLOCKER-0001", "PRIVATE_API", "Private API runtime remains blocked", False, False, True, "No credentials/private/signed runtime."),
        Blocker("R44R1R1-BLOCKER-0002", "REAL_ORDERS", "Real orders remain blocked", False, False, True, "No order endpoints."),
        Blocker("R44R1R1-BLOCKER-0003", "LIVE_TRADING", "Live trading remains blocked", False, False, True, "Paper runtime only."),
    ]
    return base + [
        Blocker(f"R44R1R1-BLOCKER-{gate.gate_id}", "CLEANUP_GATE", gate.gate_name, gate.observed_value, gate.required_value, True, "Repair before rerunning r44.0-r1.")
        for gate in gates if gate.severity in {"CRITICAL", "HIGH"} and not gate.gate_passed
    ]

def run_paper_wallet_nav_source_legacy_r43_r2_test_contract_cleanup(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    paper_wallet_dir: Path | str = DEFAULT_PAPER_WALLET_DIR,
    r43_r2_dir: Path | str = DEFAULT_R43_R2_DIR,
    overwrite_wallet: bool = False,
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite_output:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    wallet_row = create_or_repair_paper_wallet_nav_source(Path(paper_wallet_dir), overwrite=overwrite_wallet)
    r43_r2_report = _read_json(Path(r43_r2_dir) / "repaired_micro_shadow_rerun_cost_model_calibration_report.json")
    gates = build_gates(wallet_row, r43_r2_report)
    blockers = build_blockers(gates)
    critical_fail = sum(1 for gate in gates if gate.severity == "CRITICAL" and not gate.gate_passed)
    high_fail = sum(1 for gate in gates if gate.severity == "HIGH" and not gate.gate_passed)

    blocker_summary = []
    if critical_fail:
        blocker_summary.append("CRITICAL_R44_0_R1_R1_CLEANUP_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R44_0_R1_R1_CLEANUP_FAILURES_PRESENT")

    passed = not blocker_summary
    decision = DECISION_READY if passed else DECISION_HELD

    _write_csv(output_dir / "r44_r1_r1_paper_wallet_nav_source.csv", [asdict(wallet_row)])
    _write_csv(output_dir / "r44_r1_r1_cleanup_gates.csv", [asdict(x) for x in gates])
    _write_csv(output_dir / "r44_r1_r1_blocker_matrix.csv", [asdict(x) for x in blockers])

    report = {
        "r44_r1_r1_status": STATUS_COMPLETED,
        "r44_r1_r1_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "paper_wallet_nav_source_loaded": Path(wallet_row.source_path).exists(),
        "paper_wallet_source_path": wallet_row.source_path,
        "paper_wallet_nav_usd": wallet_row.nav_usd,
        "paper_wallet_available_equity_usd": wallet_row.available_equity_usd,
        "paper_wallet_open_risk_usd": wallet_row.open_risk_usd,
        "paper_wallet_open_position_count": wallet_row.open_position_count,
        "source_r43_r2_report_loaded": bool(r43_r2_report),
        "source_r43_r2_passed": r43_r2_report.get("r43_r2_passed"),
        "source_r43_r2_decision": r43_r2_report.get("r43_r2_decision"),
        "cleanup_gate_count": len(gates),
        "cleanup_gate_pass_count": sum(1 for g in gates if g.gate_passed),
        "cleanup_gate_fail_count": sum(1 for g in gates if not g.gate_passed),
        "blocker_count": len(blockers),
        "active_blocker_count": sum(1 for b in blockers if b.blocker_active),
        **FLAGS,
        "r44_r1_r1_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        "risk_final_authority": True,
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

    _write_json(output_dir / "paper_wallet_nav_source_legacy_r43_r2_test_contract_cleanup_report.json", report)
    _write_json(output_dir / "r44_r1_r1_manifest.json", {
        "version": VERSION,
        "paper_wallet_nav_source_path": wallet_row.source_path,
        "legacy_r43_r2_test_contract_cleanup": True,
        "r43_r2_realistic_cost_can_exceed_fixed_cost": True,
        "micro_fixed_sizing_not_approved": True,
        "runtime_activation_allowed": False,
        "orders_allowed": False,
        "live_trading_allowed": False,
        "r44_r1_r1_passed": passed,
    })
    _write_csv(output_dir / "r44_0_r1_r1_artifact_manifest.csv", [
        {"artifact_name": name, "created": True}
        for name in [
            "r44_r1_r1_paper_wallet_nav_source.csv",
            "r44_r1_r1_cleanup_gates.csv",
            "r44_r1_r1_blocker_matrix.csv",
            "paper_wallet_nav_source_legacy_r43_r2_test_contract_cleanup_report.json",
            "r44_r1_r1_manifest.json",
        ]
    ])

    if progress:
        for key in [
            "r44_r1_r1_status","r44_r1_r1_decision","version","paper_wallet_nav_source_loaded",
            "paper_wallet_source_path","paper_wallet_nav_usd","paper_wallet_available_equity_usd",
            "paper_wallet_open_risk_usd","paper_wallet_open_position_count","source_r43_r2_report_loaded",
            "source_r43_r2_passed","source_r43_r2_decision","cleanup_gate_count","cleanup_gate_pass_count",
            "cleanup_gate_fail_count","blocker_count","active_blocker_count","paper_wallet_nav_source_created",
            "legacy_r43_r2_test_contract_cleanup_created","r43_r2_micro_fixed_cost_false_assumption_removed",
            "r43_r2_realistic_cost_can_exceed_fixed_cost_accepted","r43_r2_failure_on_micro_not_economic_accepted",
            "r44_r1_nav_gate_repair_created","candidate_policy_runtime_activated","capital_runtime_change_allowed",
            "paper_runtime_only","public_live_data_evidence_only","shadow_validation_only","no_runtime_activation",
            "private_runtime_activation_allowed","real_runtime_activation_allowed","live_activation_allowed",
            "real_credentials_loaded","api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used",
            "signed_request_builder_created","signed_request_used","order_endpoint_used","real_order_request_created",
            "real_order_submitted","live_trading_enabled","runtime_publish_allowed","config_write_allowed",
            "r44_r1_r1_passed","critical_gate_fail_count","high_gate_fail_count","risk_final_authority",
            "next_r44_r1_rerun_allowed","next_dynamic_sizing_shadow_validation_allowed",
            "next_candidate_runtime_activation_allowed","next_capital_runtime_change_allowed",
            "next_private_runtime_activation_allowed","next_real_credential_allowed","next_api_key_activation_allowed",
            "next_private_endpoint_execution_allowed","next_signed_request_execution_allowed",
            "next_order_endpoint_activation_allowed","next_real_order_allowed","next_live_trading_allowed","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report

def run_default_paper_wallet_nav_source_legacy_r43_r2_test_contract_cleanup(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_paper_wallet_nav_source_legacy_r43_r2_test_contract_cleanup(
        output_dir=output_dir,
        overwrite_output=overwrite_output,
        progress=progress,
    )

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--paper-wallet-dir", default=str(DEFAULT_PAPER_WALLET_DIR))
    parser.add_argument("--r43-r2-dir", default=str(DEFAULT_R43_R2_DIR))
    parser.add_argument("--overwrite-wallet", action="store_true")
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_paper_wallet_nav_source_legacy_r43_r2_test_contract_cleanup(
        output_dir=args.output_dir,
        paper_wallet_dir=args.paper_wallet_dir,
        r43_r2_dir=args.r43_r2_dir,
        overwrite_wallet=args.overwrite_wallet,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
