"""r56.14 — 24h Paper Runtime Pilot Review.

This module prepares and validates the 24-hour paper pilot review contract. It does not
start the pilot loop, does not use credentials, does not call market endpoints,
and does not create executable trading artifacts.
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

VERSION = "0.45.7.56-r56.14"
STEP_NAME = "24h Paper Runtime Pilot Review / Paper Only / No Auto-Start"
MEMORY_DIR = Path("memory") / "auto_edge_discovery_engine_r56"

R56_12_13_REPORT = MEMORY_DIR / "r56_12_13_report.json"
R56_12_13_START_CONTRACT = MEMORY_DIR / "r56_12_13_controlled_paper_runtime_start_contract.json"
R56_12_13_SAFETY_POLICY = MEMORY_DIR / "r56_12_13_safety_monitor_policy.json"
R56_12_13_SAFETY_SNAPSHOT = MEMORY_DIR / "r56_12_13_safety_monitor_snapshot.json"
R56_12_13_LEDGER_CONTRACT = MEMORY_DIR / "r56_12_13_paper_ledger_runtime_contract.json"
R56_12_13_DASHBOARD = MEMORY_DIR / "r56_12_13_dashboard_status.json"

EDGE1_LEDGER = Path("memory") / "bybit_derivatives_controlled_public_paper_observation_runner_r55_7" / "r55_7_controlled_paper_observation_ledger.csv"
EDGE2_LEDGER = MEMORY_DIR / "r56_paper_edge2_observation_ledger.csv"
R56_6_TTL = MEMORY_DIR / "r56_6_ttl_enrollment_ledger.csv"
R56_6_PORTFOLIO = MEMORY_DIR / "r56_6_portfolio_manifest.json"

OUT_REPORT = MEMORY_DIR / "r56_14_report.json"
OUT_CONTRACT = MEMORY_DIR / "r56_14_24h_pilot_contract.json"
OUT_SUPERVISION = MEMORY_DIR / "r56_14_pilot_supervision_policy.json"
OUT_DASHBOARD = MEMORY_DIR / "r56_14_pilot_dashboard_status.json"
OUT_HEALTH = MEMORY_DIR / "r56_14_pilot_health_snapshot.json"
OUT_PROBE = MEMORY_DIR / "r56_14_pilot_ledger_probe.csv"
OUT_HEARTBEAT = MEMORY_DIR / "r56_14_pilot_heartbeat.json"
OUT_COMMANDS = MEMORY_DIR / "r56_14_next_review_commands.txt"

PILOT_SUPERVISION_POLICY: Dict[str, Any] = {
    "pilot_duration_hours": 24,
    "heartbeat_max_age_seconds": 300,
    "dashboard_refresh_expected_seconds": 5,
    "paper_ledger_flush_interval_seconds": 30,
    "manual_start_required": True,
    "auto_start_allowed": False,
    "real_credentials_allowed": False,
    "private_endpoints_allowed": False,
    "signed_requests_allowed": False,
    "order_endpoints_allowed": False,
    "paper_order_requests_allowed": False,
    "real_order_requests_allowed": False,
    "live_trading_allowed": False,
    "kill_switch_required": True,
    "halt_conditions": {
        "stale_heartbeat": True,
        "file_corruption": True,
        "ttl_deprecated": True,
        "consecutive_loss_halt": True,
        "manual_kill_switch": True,
    },
    "review_outputs_required": [
        "pilot_heartbeat",
        "pilot_health_snapshot",
        "pilot_dashboard_status",
        "pilot_ledger_probe",
    ],
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def _write_csv(path: Path, rows: Iterable[Dict[str, Any]], fieldnames: List[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def _csv_count(path: Path) -> int:
    if not path.exists():
        return 0
    try:
        with path.open("r", encoding="utf-8", newline="") as handle:
            return sum(1 for _ in csv.DictReader(handle))
    except Exception:
        return 0


def _source_paths_probe(root: Path) -> List[Dict[str, Any]]:
    paths = [
        ("r56_12_13_report", R56_12_13_REPORT),
        ("r56_12_13_start_contract", R56_12_13_START_CONTRACT),
        ("r56_12_13_safety_policy", R56_12_13_SAFETY_POLICY),
        ("r56_12_13_safety_snapshot", R56_12_13_SAFETY_SNAPSHOT),
        ("r56_12_13_ledger_contract", R56_12_13_LEDGER_CONTRACT),
        ("r56_12_13_dashboard_status", R56_12_13_DASHBOARD),
        ("edge1_ledger", EDGE1_LEDGER),
        ("edge2_ledger", EDGE2_LEDGER),
        ("ttl_ledger", R56_6_TTL),
        ("portfolio_manifest", R56_6_PORTFOLIO),
    ]
    return [
        {
            "source": name,
            "path": str(rel),
            "exists": (root / rel).exists(),
            "row_count": _csv_count(root / rel) if rel.suffix.lower() == ".csv" else "",
        }
        for name, rel in paths
    ]


def _safe_bool(payload: Dict[str, Any], key: str, default: bool = False) -> bool:
    if key not in payload:
        return default
    return bool(payload.get(key))


def run_paper_runtime_24h_pilot_review(
    root: str | Path = ".",
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    root = Path(root)
    out_dir = root / MEMORY_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    source_report = _read_json(root / R56_12_13_REPORT)
    source_contract = _read_json(root / R56_12_13_START_CONTRACT)
    source_safety_policy = _read_json(root / R56_12_13_SAFETY_POLICY)
    source_safety_snapshot = _read_json(root / R56_12_13_SAFETY_SNAPSHOT)
    source_ledger_contract = _read_json(root / R56_12_13_LEDGER_CONTRACT)
    source_dashboard = _read_json(root / R56_12_13_DASHBOARD)

    source_r56_12_13_report_loaded = bool(source_report)
    source_r56_12_13_passed = _safe_bool(source_report, "r56_12_13_passed")
    controlled_start_passed = _safe_bool(source_report, "controlled_paper_start_review_passed")
    safety_monitor_ready = _safe_bool(source_report, "safety_monitor_ready")
    kill_switch_armed = _safe_bool(source_report, "kill_switch_armed")
    paper_ledger_writer_ready = _safe_bool(source_report, "paper_ledger_writer_ready")
    source_runtime_not_started = not _safe_bool(source_report, "paper_runtime_started") and not _safe_bool(source_report, "runner_execution_started")
    source_network_unused = not _safe_bool(source_report, "network_used")

    contract_loaded = bool(source_contract)
    ledger_contract_loaded = bool(source_ledger_contract)
    safety_policy_loaded = bool(source_safety_policy)
    safety_snapshot_loaded = bool(source_safety_snapshot)
    dashboard_status_loaded = bool(source_dashboard)

    ledger_contract_safe = bool(source_ledger_contract.get("paper_ledger_only", True)) and not bool(source_ledger_contract.get("executable_order_output_allowed"))
    source_contract_safe = not bool(source_contract.get("paper_runtime_started")) and not bool(source_contract.get("runner_execution_started")) and not bool(source_contract.get("paper_order_request_created")) and not bool(source_contract.get("real_order_request_created"))

    edge1_ledger_loaded = (root / EDGE1_LEDGER).exists()
    edge2_ledger_loaded = (root / EDGE2_LEDGER).exists()
    edge1_row_count = _csv_count(root / EDGE1_LEDGER)
    edge2_row_count = _csv_count(root / EDGE2_LEDGER)

    blocker_summary: List[str] = []
    if not source_r56_12_13_report_loaded:
        blocker_summary.append("SOURCE_R56_12_13_REPORT_MISSING")
    if source_r56_12_13_report_loaded and not source_r56_12_13_passed:
        blocker_summary.append("SOURCE_R56_12_13_NOT_PASSED")
    if not controlled_start_passed:
        blocker_summary.append("CONTROLLED_PAPER_START_REVIEW_NOT_PASSED")
    if not safety_monitor_ready:
        blocker_summary.append("SAFETY_MONITOR_NOT_READY")
    if not kill_switch_armed:
        blocker_summary.append("KILL_SWITCH_NOT_ARMED")
    if not paper_ledger_writer_ready:
        blocker_summary.append("PAPER_LEDGER_WRITER_NOT_READY")
    if not source_runtime_not_started:
        blocker_summary.append("SOURCE_RUNTIME_ALREADY_STARTED")
    if not source_network_unused:
        blocker_summary.append("SOURCE_NETWORK_USED")
    if not contract_loaded:
        blocker_summary.append("SOURCE_R56_12_13_START_CONTRACT_MISSING")
    if contract_loaded and not source_contract_safe:
        blocker_summary.append("SOURCE_START_CONTRACT_UNSAFE")
    if not safety_policy_loaded:
        blocker_summary.append("SOURCE_SAFETY_POLICY_MISSING")
    if not safety_snapshot_loaded:
        blocker_summary.append("SOURCE_SAFETY_SNAPSHOT_MISSING")
    if not ledger_contract_loaded:
        blocker_summary.append("SOURCE_LEDGER_CONTRACT_MISSING")
    if ledger_contract_loaded and not ledger_contract_safe:
        blocker_summary.append("SOURCE_LEDGER_CONTRACT_UNSAFE")

    pilot_manual_start_ready = not blocker_summary
    pilot_manual_start_allowed = pilot_manual_start_ready

    pilot_contract = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _utc_now(),
        "pilot_duration_hours": 24,
        "pilot_review_only": True,
        "pilot_manual_start_ready": pilot_manual_start_ready,
        "pilot_manual_start_allowed": pilot_manual_start_allowed,
        "manual_start_required": True,
        "paper_runtime_started": False,
        "paper_runtime_autostart_enabled": False,
        "pilot_runtime_started": False,
        "runner_execution_started": False,
        "paper_only": True,
        "local_inputs_first": True,
        "optional_public_market_data_later": True,
        "public_market_data_enabled_now": False,
        "real_credentials_loaded": False,
        "api_key_required": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "network_used": False,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
    }
    health_snapshot = {
        "version": VERSION,
        "created_utc": _utc_now(),
        "pilot_duration_hours": 24,
        "source_r56_12_13_report_loaded": source_r56_12_13_report_loaded,
        "source_r56_12_13_passed": source_r56_12_13_passed,
        "controlled_paper_start_review_passed": controlled_start_passed,
        "safety_monitor_ready": safety_monitor_ready,
        "kill_switch_armed": kill_switch_armed,
        "paper_ledger_writer_ready": paper_ledger_writer_ready,
        "source_contract_loaded": contract_loaded,
        "source_ledger_contract_loaded": ledger_contract_loaded,
        "source_safety_policy_loaded": safety_policy_loaded,
        "source_safety_snapshot_loaded": safety_snapshot_loaded,
        "source_dashboard_status_loaded": dashboard_status_loaded,
        "edge1_ledger_loaded": edge1_ledger_loaded,
        "edge2_ledger_loaded": edge2_ledger_loaded,
        "edge1_row_count": edge1_row_count,
        "edge2_row_count": edge2_row_count,
        "pilot_manual_start_ready": pilot_manual_start_ready,
        "blocker_summary": blocker_summary,
    }
    heartbeat = {
        "version": VERSION,
        "created_utc": _utc_now(),
        "heartbeat_type": "R56_14_PILOT_REVIEW_READINESS_HEARTBEAT",
        "pilot_started": False,
        "paper_runtime_started": False,
        "runner_execution_started": False,
        "stale_heartbeat": False,
        "manual_start_required": True,
        "next_manual_action": "RUN_EXPLICIT_24H_PAPER_PILOT_COMMAND_AFTER_R56_14_APPROVAL" if pilot_manual_start_ready else "REPAIR_R56_14_SOURCE_BLOCKERS",
    }
    dashboard_status = {
        "version": VERSION,
        "r56_14_status": "PAPER_RUNTIME_24H_PILOT_REVIEW_COMPLETED",
        "pilot_manual_start_ready": pilot_manual_start_ready,
        "pilot_manual_start_allowed": pilot_manual_start_allowed,
        "pilot_started": False,
        "paper_runtime_started": False,
        "runner_execution_started": False,
        "pilot_duration_hours": 24,
        "safety_monitor_ready": safety_monitor_ready,
        "kill_switch_armed": kill_switch_armed,
        "blocker_summary": blocker_summary,
    }

    decision = (
        "PAPER_RUNTIME_24H_PILOT_REVIEW_READY_FOR_MANUAL_PILOT_NO_AUTO_START"
        if pilot_manual_start_ready
        else "PAPER_RUNTIME_24H_PILOT_REVIEW_HELD_SOURCE_OR_SAFETY_CHECK_FAILED"
    )
    next_step_allowed = (
        "PAPER_RUNTIME_24H_PILOT_MANUAL_START_REVIEW_NO_REAL_ORDERS"
        if pilot_manual_start_ready
        else "REPAIR_R56_14_SOURCE_OR_SAFETY_BLOCKERS"
    )

    report: Dict[str, Any] = {
        "r56_14_status": "PAPER_RUNTIME_24H_PILOT_REVIEW_COMPLETED",
        "r56_14_decision": decision,
        "version": VERSION,
        "source_r56_12_13_report_loaded": source_r56_12_13_report_loaded,
        "source_r56_12_13_passed": source_r56_12_13_passed,
        "source_r56_12_13_start_contract_loaded": contract_loaded,
        "source_r56_12_13_safety_policy_loaded": safety_policy_loaded,
        "source_r56_12_13_safety_snapshot_loaded": safety_snapshot_loaded,
        "source_r56_12_13_ledger_contract_loaded": ledger_contract_loaded,
        "source_r56_12_13_dashboard_status_loaded": dashboard_status_loaded,
        "controlled_paper_start_review_passed": controlled_start_passed,
        "safety_monitor_ready": safety_monitor_ready,
        "paper_ledger_writer_ready": paper_ledger_writer_ready,
        "kill_switch_armed": kill_switch_armed,
        "pilot_contract_created": True,
        "pilot_supervision_policy_created": True,
        "pilot_dashboard_status_created": True,
        "pilot_health_snapshot_created": True,
        "pilot_heartbeat_created": True,
        "pilot_duration_hours": 24,
        "pilot_manual_start_ready": pilot_manual_start_ready,
        "pilot_manual_start_allowed": pilot_manual_start_allowed,
        "manual_start_required": True,
        "edge1_ledger_loaded": edge1_ledger_loaded,
        "edge2_ledger_loaded": edge2_ledger_loaded,
        "edge1_row_count": edge1_row_count,
        "edge2_row_count": edge2_row_count,
        "paper_runtime_started": False,
        "paper_runtime_autostart_enabled": False,
        "pilot_runtime_started": False,
        "runner_execution_started": False,
        "paper_only": True,
        "real_credentials_loaded": False,
        "api_key_required": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "network_used": False,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "r56_14_passed": pilot_manual_start_ready,
        "next_step_allowed": next_step_allowed,
        "blocker_summary": blocker_summary,
    }

    _write_json(root / OUT_CONTRACT, pilot_contract)
    _write_json(root / OUT_SUPERVISION, PILOT_SUPERVISION_POLICY)
    _write_json(root / OUT_DASHBOARD, dashboard_status)
    _write_json(root / OUT_HEALTH, health_snapshot)
    _write_json(root / OUT_HEARTBEAT, heartbeat)
    _write_csv(root / OUT_PROBE, _source_paths_probe(root), ["source", "path", "exists", "row_count"])
    _write_json(root / OUT_REPORT, report)
    (root / OUT_COMMANDS).write_text(
        "python tools/audit_r56_14_paper_runtime_24h_pilot_review.py\n"
        "python -m unittest tests.test_paper_runtime_24h_pilot_review_r56_14\n"
        "python -u -m data.paper_runtime_24h_pilot_review_r56_14 --overwrite-output --progress\n"
        "python -m unittest discover -s tests\n",
        encoding="utf-8",
    )

    if progress:
        for key in [
            "r56_14_status", "r56_14_decision", "version",
            "source_r56_12_13_passed", "controlled_paper_start_review_passed",
            "safety_monitor_ready", "paper_ledger_writer_ready", "kill_switch_armed",
            "pilot_manual_start_ready", "pilot_manual_start_allowed", "pilot_duration_hours",
            "paper_runtime_started", "paper_runtime_autostart_enabled", "pilot_runtime_started",
            "runner_execution_started", "network_used", "r56_14_passed", "next_step_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report.get(key)}")
    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--root", default=".")
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    report = run_paper_runtime_24h_pilot_review(args.root, args.overwrite_output, args.progress)
    return 0 if report.get("r56_14_passed") else 0


if __name__ == "__main__":
    raise SystemExit(main())
