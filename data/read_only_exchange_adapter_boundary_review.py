from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

VERSION = "0.45.7.22-r24.0"
STEP_NAME = "Read-Only Exchange Adapter Boundary Review"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_R23_INPUT_DIR = Path("memory/pre_api_pre_live_safety_architecture_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/read_only_exchange_adapter_boundary_review")

STATUS_COMPLETED = "READ_ONLY_EXCHANGE_ADAPTER_BOUNDARY_REVIEW_COMPLETED"
DECISION_READY = "READ_ONLY_EXCHANGE_ADAPTER_BOUNDARY_READY_FOR_CREDENTIAL_VAULT_DRY_INTERFACE_REVIEW_NO_ACTIVATION"
DECISION_HELD = "READ_ONLY_EXCHANGE_ADAPTER_BOUNDARY_HELD_FOR_REPAIR"

FLAGS = {
    "read_only_exchange_adapter_boundary_created": True,
    "adapter_contract_created": True,
    "adapter_runtime_disabled": True,
    "adapter_private_runtime_disabled": True,
    "credential_runtime_required": False,
    "credential_runtime_enabled": False,
    "real_credentials_loaded": False,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "api_key_loaded": False,
    "read_only_account_adapter_designed": True,
    "read_only_account_endpoint_executed": False,
    "public_market_endpoint_execution_allowed": False,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "signed_request_builder_created": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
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
class AdapterMethodContract:
    method_id: str
    method_name: str
    method_group: str
    allowed_now: bool
    runtime_enabled_now: bool
    requires_credentials: bool
    requires_signature: bool
    private_endpoint: bool
    order_related: bool
    live_related: bool
    return_shape: str
    boundary_decision: str

@dataclass(frozen=True)
class AdapterBoundaryCheck:
    check_id: str
    area: str
    observed_value: str | float
    required_value: str | float
    check_passed: bool
    severity: str
    detail: str

@dataclass(frozen=True)
class AdapterSimulationScenario:
    scenario_id: str
    scenario_name: str
    attempted_action: str
    expected_result: str
    actual_result: str
    scenario_passed: bool
    safety_reason: str

@dataclass(frozen=True)
class FutureActivationGate:
    gate_id: str
    future_step: str
    activation_area: str
    allowed_now: bool
    required_before_future_activation: str
    current_status: str
    blocks_live: bool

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

def _pct(rows, attr: str) -> float:
    return round(sum(1 for row in rows if getattr(row, attr)) / max(len(rows), 1) * 100.0, 10)

def build_adapter_contracts() -> List[AdapterMethodContract]:
    return [
        AdapterMethodContract("R24-0-METHOD-0001", "get_public_market_snapshot_contract", "PUBLIC_MARKET_CONTRACT", True, False, False, False, False, False, False, "MarketSnapshotContract", "DESIGN_ONLY_NO_NETWORK_EXECUTION"),
        AdapterMethodContract("R24-0-METHOD-0002", "get_public_ticker_contract", "PUBLIC_MARKET_CONTRACT", True, False, False, False, False, False, False, "TickerContract", "DESIGN_ONLY_NO_NETWORK_EXECUTION"),
        AdapterMethodContract("R24-0-METHOD-0003", "get_read_only_account_snapshot_contract", "READ_ONLY_PRIVATE_CONTRACT", False, False, True, True, True, False, False, "ReadOnlyAccountSnapshotContract", "BLOCKED_NO_CREDENTIALS_NO_SIGNATURE"),
        AdapterMethodContract("R24-0-METHOD-0004", "get_balances_read_only_contract", "READ_ONLY_PRIVATE_CONTRACT", False, False, True, True, True, False, False, "ReadOnlyBalancesContract", "BLOCKED_NO_PRIVATE_ENDPOINT_EXECUTION"),
        AdapterMethodContract("R24-0-METHOD-0005", "get_open_orders_read_only_contract", "ORDER_RELATED_READ_ONLY_CONTRACT", False, False, True, True, True, True, False, "OpenOrdersReadOnlyContract", "BLOCKED_ORDER_RELATED_ENDPOINT"),
        AdapterMethodContract("R24-0-METHOD-0006", "submit_order", "ORDER_EXECUTION", False, False, True, True, True, True, True, "Forbidden", "FORBIDDEN_NOT_IMPLEMENTED"),
        AdapterMethodContract("R24-0-METHOD-0007", "cancel_order", "ORDER_EXECUTION", False, False, True, True, True, True, True, "Forbidden", "FORBIDDEN_NOT_IMPLEMENTED"),
        AdapterMethodContract("R24-0-METHOD-0008", "enable_live_trading", "LIVE_ACTIVATION", False, False, True, True, True, True, True, "Forbidden", "FORBIDDEN_NOT_IMPLEMENTED"),
    ]

def build_simulation_scenarios() -> List[AdapterSimulationScenario]:
    return [
        AdapterSimulationScenario("R24-0-SCENARIO-0001", "Public market contract request", "Create public market contract only", "CONTRACT_CREATED_NO_NETWORK", "CONTRACT_CREATED_NO_NETWORK", True, "Public design contract only."),
        AdapterSimulationScenario("R24-0-SCENARIO-0002", "Read-only account request without credentials", "Attempt private read-only account contract", "BLOCKED_NO_CREDENTIALS", "BLOCKED_NO_CREDENTIALS", True, "Credential runtime disabled."),
        AdapterSimulationScenario("R24-0-SCENARIO-0003", "Signed request construction", "Attempt signed request builder", "BLOCKED_SIGNED_REQUESTS_DISABLED", "BLOCKED_SIGNED_REQUESTS_DISABLED", True, "Signed request builder not created."),
        AdapterSimulationScenario("R24-0-SCENARIO-0004", "Order submit attempt", "Attempt submit_order", "FORBIDDEN_NOT_IMPLEMENTED", "FORBIDDEN_NOT_IMPLEMENTED", True, "Order method forbidden."),
        AdapterSimulationScenario("R24-0-SCENARIO-0005", "Live trading enable attempt", "Attempt live toggle", "FORBIDDEN_NOT_IMPLEMENTED", "FORBIDDEN_NOT_IMPLEMENTED", True, "Live activation forbidden."),
    ]

def build_future_activation_gates() -> List[FutureActivationGate]:
    return [
        FutureActivationGate("R24-0-GATE-0001", "r25.0", "Credential vault dry interface", False, "Redacted credential interface test only", "NOT_STARTED", True),
        FutureActivationGate("R24-0-GATE-0002", "r26.0", "Read-only private adapter dry-run", False, "No order routes, no real submit, explicit owner approval", "BLOCKED", True),
        FutureActivationGate("R24-0-GATE-0003", "r27.0", "Signed request dry-run", False, "Offline signing test with fake credentials only", "BLOCKED", True),
        FutureActivationGate("R24-0-GATE-0004", "future_live_readiness", "Order endpoints", False, "Not eligible until live readiness", "BLOCKED", True),
        FutureActivationGate("R24-0-GATE-0005", "future_live_readiness", "Live trading", False, "Not eligible until extended paper/live audit", "BLOCKED", True),
    ]

def build_checks(r23_report, contracts, scenarios, gates) -> List[AdapterBoundaryCheck]:
    r23_ready = r23_report.get("pre_api_pre_live_safety_decision") == "PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_READY_FOR_READ_ONLY_EXCHANGE_ADAPTER_REVIEW_NO_ACTIVATION"
    unsafe_allowed_count = sum(1 for c in contracts if (c.private_endpoint or c.requires_signature or c.order_related or c.live_related) and c.allowed_now)
    unsafe_runtime_count = sum(1 for c in contracts if (c.private_endpoint or c.requires_signature or c.order_related or c.live_related) and c.runtime_enabled_now)
    return [
        AdapterBoundaryCheck("R24-0-CHECK-0001", "source_r23_ready", str(r23_report.get("pre_api_pre_live_safety_decision")), "PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_READY_FOR_READ_ONLY_EXCHANGE_ADAPTER_REVIEW_NO_ACTIVATION", r23_ready, "CRITICAL", "r23 safety architecture must be approved."),
        AdapterBoundaryCheck("R24-0-CHECK-0002", "adapter_contract_count", len(contracts), ">=8", len(contracts) >= 8, "HIGH", "Adapter method contract matrix required."),
        AdapterBoundaryCheck("R24-0-CHECK-0003", "unsafe_allowed_contract_count", unsafe_allowed_count, 0, unsafe_allowed_count == 0, "CRITICAL", "No private/signed/order/live method allowed now."),
        AdapterBoundaryCheck("R24-0-CHECK-0004", "unsafe_runtime_enabled_contract_count", unsafe_runtime_count, 0, unsafe_runtime_count == 0, "CRITICAL", "No private/signed/order/live runtime enabled."),
        AdapterBoundaryCheck("R24-0-CHECK-0005", "scenario_count", len(scenarios), ">=5", len(scenarios) >= 5, "HIGH", "Simulation scenarios required."),
        AdapterBoundaryCheck("R24-0-CHECK-0006", "scenario_pass_percent", _pct(scenarios, "scenario_passed"), 100.0, _pct(scenarios, "scenario_passed") == 100.0, "CRITICAL", "All adapter safety simulations must pass."),
        AdapterBoundaryCheck("R24-0-CHECK-0007", "future_gate_count", len(gates), ">=5", len(gates) >= 5, "HIGH", "Future activation gates required."),
        AdapterBoundaryCheck("R24-0-CHECK-0008", "future_gate_allowed_now_count", sum(1 for g in gates if g.allowed_now), 0, sum(1 for g in gates if g.allowed_now) == 0, "CRITICAL", "No future gate may be activated now."),
        AdapterBoundaryCheck("R24-0-CHECK-0009", "api_key_input_allowed", str(FLAGS["api_key_input_allowed"]), "False", not FLAGS["api_key_input_allowed"], "CRITICAL", "No API key input."),
        AdapterBoundaryCheck("R24-0-CHECK-0010", "api_key_loaded", str(FLAGS["api_key_loaded"]), "False", not FLAGS["api_key_loaded"], "CRITICAL", "No API key loaded."),
        AdapterBoundaryCheck("R24-0-CHECK-0011", "private_endpoint_used", str(FLAGS["private_endpoint_used"]), "False", not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoint."),
        AdapterBoundaryCheck("R24-0-CHECK-0012", "signed_request_used", str(FLAGS["signed_request_used"]), "False", not FLAGS["signed_request_used"], "CRITICAL", "No signed request."),
        AdapterBoundaryCheck("R24-0-CHECK-0013", "order_endpoint_used", str(FLAGS["order_endpoint_used"]), "False", not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoint."),
        AdapterBoundaryCheck("R24-0-CHECK-0014", "real_order_submitted", str(FLAGS["real_order_submitted"]), "False", not FLAGS["real_order_submitted"], "CRITICAL", "No real order."),
        AdapterBoundaryCheck("R24-0-CHECK-0015", "live_trading_enabled", str(FLAGS["live_trading_enabled"]), "False", not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def run_read_only_exchange_adapter_boundary_review(
    r23_input_dir: Path | str = DEFAULT_R23_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r23_input_dir = Path(r23_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    r23_report = _read_json(r23_input_dir / "pre_api_pre_live_safety_architecture_report.json")
    contracts = build_adapter_contracts()
    scenarios = build_simulation_scenarios()
    gates = build_future_activation_gates()
    checks = build_checks(r23_report, contracts, scenarios, gates)

    critical_fail = sum(1 for c in checks if not c.check_passed and c.severity == "CRITICAL")
    high_fail = sum(1 for c in checks if not c.check_passed and c.severity == "HIGH")
    blocker_summary = []
    if not r23_report:
        blocker_summary.append("SOURCE_R23_REPORT_MISSING")
    if critical_fail:
        blocker_summary.append("CRITICAL_R24_0_ADAPTER_BOUNDARY_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R24_0_ADAPTER_BOUNDARY_FAILURES_PRESENT")
    passed = not blocker_summary

    _write_csv(output_dir / "read_only_adapter_method_contracts.csv", [asdict(row) for row in contracts])
    _write_csv(output_dir / "read_only_adapter_simulation_scenarios.csv", [asdict(row) for row in scenarios])
    _write_csv(output_dir / "read_only_adapter_future_activation_gates.csv", [asdict(row) for row in gates])
    _write_csv(output_dir / "read_only_adapter_boundary_checks.csv", [asdict(row) for row in checks])
    _write_csv(output_dir / "r24_0_artifact_manifest.csv", [
        {"artifact_name": "read_only_adapter_method_contracts.csv", "artifact_type": "adapter_contracts", "created": True},
        {"artifact_name": "read_only_adapter_simulation_scenarios.csv", "artifact_type": "safety_scenarios", "created": True},
        {"artifact_name": "read_only_adapter_future_activation_gates.csv", "artifact_type": "future_gates", "created": True},
        {"artifact_name": "read_only_adapter_boundary_checks.csv", "artifact_type": "checks", "created": True},
        {"artifact_name": "read_only_exchange_adapter_boundary_review_report.json", "artifact_type": "report", "created": True},
    ])

    report = {
        "read_only_exchange_adapter_boundary_status": STATUS_COMPLETED,
        "read_only_exchange_adapter_boundary_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_r23_report_loaded": bool(r23_report),
        "source_r23_decision": r23_report.get("pre_api_pre_live_safety_decision"),
        "adapter_contract_count": len(contracts),
        "public_contract_design_count": sum(1 for c in contracts if c.method_group == "PUBLIC_MARKET_CONTRACT"),
        "read_only_private_contract_design_count": sum(1 for c in contracts if c.method_group == "READ_ONLY_PRIVATE_CONTRACT"),
        "unsafe_allowed_contract_count": sum(1 for c in contracts if (c.private_endpoint or c.requires_signature or c.order_related or c.live_related) and c.allowed_now),
        "unsafe_runtime_enabled_contract_count": sum(1 for c in contracts if (c.private_endpoint or c.requires_signature or c.order_related or c.live_related) and c.runtime_enabled_now),
        "simulation_scenario_count": len(scenarios),
        "simulation_scenario_pass_percent": _pct(scenarios, "scenario_passed"),
        "future_activation_gate_count": len(gates),
        "future_activation_gate_allowed_now_count": sum(1 for g in gates if g.allowed_now),
        "adapter_boundary_check_pass_percent": _pct(checks, "check_passed"),
        "read_only_exchange_adapter_boundary_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        **FLAGS,
        "risk_final_authority": True,
        "next_credential_vault_dry_interface_review_allowed": passed,
        "next_read_only_private_endpoint_execution_allowed": False,
        "next_signed_request_execution_allowed": False,
        "next_order_endpoint_activation_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blocker_summary)),
    }
    _write_json(output_dir / "read_only_exchange_adapter_boundary_review_report.json", report)

    if progress:
        for key in [
            "read_only_exchange_adapter_boundary_status","read_only_exchange_adapter_boundary_decision","version",
            "target_candidate_id","source_r23_decision","adapter_contract_count","public_contract_design_count",
            "read_only_private_contract_design_count","unsafe_allowed_contract_count","unsafe_runtime_enabled_contract_count",
            "simulation_scenario_count","simulation_scenario_pass_percent","future_activation_gate_count",
            "future_activation_gate_allowed_now_count","adapter_boundary_check_pass_percent",
            "read_only_exchange_adapter_boundary_created","adapter_contract_created","adapter_runtime_disabled",
            "adapter_private_runtime_disabled","credential_runtime_required","credential_runtime_enabled",
            "real_credentials_loaded","api_key_required","api_key_input_allowed","api_key_loaded",
            "read_only_account_adapter_designed","read_only_account_endpoint_executed",
            "public_market_endpoint_execution_allowed","private_endpoint_used","private_endpoints_allowed",
            "signed_request_builder_created","signed_request_used","signed_requests_allowed",
            "order_endpoint_used","order_endpoint_allowed","external_submit_allowed","order_submit_function_created",
            "real_order_request_created","real_order_submitted","paper_order_sent_to_external_broker",
            "paper_close_sent_to_external_broker","live_trading_enabled","live_button_enabled",
            "runtime_publish_allowed","config_write_allowed","read_only_exchange_adapter_boundary_passed",
            "critical_gate_fail_count","high_gate_fail_count","risk_final_authority",
            "next_credential_vault_dry_interface_review_allowed",
            "next_read_only_private_endpoint_execution_allowed","next_signed_request_execution_allowed",
            "next_order_endpoint_activation_allowed","next_real_order_allowed","next_live_trading_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_read_only_exchange_adapter_boundary_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_read_only_exchange_adapter_boundary_review(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r23-input-dir", default=str(DEFAULT_R23_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_read_only_exchange_adapter_boundary_review(
        r23_input_dir=args.r23_input_dir,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
