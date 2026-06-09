
from __future__ import annotations

"""
r60.7 — Dry Cycle Integration / No Position Opening

No Runtime / No Orders

Purpose:
- Integrate r60.1 -> r60.6 artifacts into one institutional dry cycle snapshot.
- Validate full layer chain without opening positions.
- Produce dashboard-compatible dry status.
- Do NOT start a runner loop.
- Do NOT open paper positions.
- Do NOT create paper or real order requests.
- Do NOT use private endpoints, signed requests, account endpoints, or API keys.

Dry cycle chain:
r60.1 Market Data -> r60.2 Regime -> r60.3 Signal -> r60.4 Entry Gate ->
r60.5 Portfolio Risk -> r60.6 Position Manager Contract
"""

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

VERSION = "0.45.7.60-r60.7"
STEP_NAME = "Dry Cycle Integration / No Position Opening"

R60_ROOT = Path("memory/institutional_runner_v2")
MARKET_SNAPSHOT_PATH = R60_ROOT / "r60_1_market_snapshot_latest.json"
REGIME_SNAPSHOT_PATH = R60_ROOT / "r60_2_regime_snapshot_latest.json"
SIGNAL_SCORES_PATH = R60_ROOT / "r60_3_signal_scores_latest.json"
ENTRY_GATE_PATH = R60_ROOT / "r60_4_entry_gate_latest.json"
PORTFOLIO_RISK_PATH = R60_ROOT / "r60_5_portfolio_risk_latest.json"
POSITION_MANAGER_PATH = R60_ROOT / "r60_6_position_manager_scenarios_latest.json"
POSITION_CONTRACT_PATH = R60_ROOT / "r60_6_position_manager_contract.json"

DRY_CYCLE_JSON_PATH = R60_ROOT / "r60_7_dry_cycle_latest.json"
DRY_CYCLE_CSV_PATH = R60_ROOT / "r60_7_dry_cycle_layer_status.csv"
DRY_CYCLE_HISTORY_CSV_PATH = R60_ROOT / "r60_7_dry_cycle_history.csv"
SOURCE_OF_TRUTH_PATH = R60_ROOT / "r60_7_source_of_truth.json"

# Dashboard-compatible mirror path, without overwriting legacy r58/r59 dashboard.
DRY_DASHBOARD_STATUS_PATH = R60_ROOT / "r60_7_latest_runtime_status_dry.json"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def governance_locks() -> Dict[str, object]:
    return {
        "public_data_only": True,
        "paper_only": True,
        "api_key_required": False,
        "api_key_used": False,
        "real_credentials_loaded": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "account_endpoint_used": False,
        "order_endpoint_used": False,
        "withdrawal_endpoint_used": False,
        "paper_order_request_created": False,
        "paper_position_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "budget_expansion_allowed_now": False,
        "leverage_enabled": False,
        "runtime_publish_allowed": False,
        "runner_execution_started": False,
        "paper_runtime_started": False,
        "r60_runtime_start_allowed": False,
        "network_used": False,
        "position_opening_enabled": False,
    }


def _read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_json(path: Path, payload: Dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def layer_status(name: str, path: Path, payload: dict, pass_key: str) -> Dict[str, object]:
    loaded = bool(payload)
    passed = bool(payload.get(pass_key))
    return {
        "layer_name": name,
        "artifact_path": str(path),
        "artifact_loaded": loaded,
        "pass_key": pass_key,
        "layer_passed": passed,
        "status": "PASS" if loaded and passed else "FAIL",
    }


def build_dry_cycle() -> Dict[str, object]:
    market = _read_json(MARKET_SNAPSHOT_PATH)
    regime = _read_json(REGIME_SNAPSHOT_PATH)
    signals = _read_json(SIGNAL_SCORES_PATH)
    entry = _read_json(ENTRY_GATE_PATH)
    portfolio = _read_json(PORTFOLIO_RISK_PATH)
    position = _read_json(POSITION_MANAGER_PATH)
    position_contract = _read_json(POSITION_CONTRACT_PATH)

    layers = [
        layer_status("r60.1 Market Data Engine v2", MARKET_SNAPSHOT_PATH, market, "r60_1_passed"),
        layer_status("r60.2 Multi-Timeframe Regime Classifier v2", REGIME_SNAPSHOT_PATH, regime, "r60_2_passed"),
        layer_status("r60.3 Signal Generator v2", SIGNAL_SCORES_PATH, signals, "r60_3_passed"),
        layer_status("r60.4 Entry Quality Gate v2", ENTRY_GATE_PATH, entry, "r60_4_passed"),
        layer_status("r60.5 Portfolio Risk Manager v2", PORTFOLIO_RISK_PATH, portfolio, "r60_5_passed"),
        layer_status("r60.6 Position Manager v2 Contract", POSITION_MANAGER_PATH, position, "r60_6_passed"),
    ]

    blockers = []
    for layer in layers:
        if not layer["artifact_loaded"]:
            blockers.append(f"MISSING_ARTIFACT:{layer['layer_name']}")
        elif not layer["layer_passed"]:
            blockers.append(f"LAYER_NOT_PASSED:{layer['layer_name']}")

    if not position_contract:
        blockers.append("POSITION_MANAGER_CONTRACT_MISSING")

    # Dry-cycle integration must never interpret approvals as actual openings.
    entry_approved_count = int(entry.get("entry_approved_review_only_count", 0) or 0)
    portfolio_approved_count = int(portfolio.get("portfolio_approved_review_only_count", 0) or 0)
    proposed_allocation_usd = float(portfolio.get("total_proposed_allocation_usd", 0.0) or 0.0)
    resolved_regime = regime.get("resolved_regime", portfolio.get("resolved_regime", "UNKNOWN"))
    regime_confidence = regime.get("regime_confidence", portfolio.get("regime_confidence"))

    dry_position_opening_allowed = False
    dry_order_creation_allowed = False
    dry_cycle_ready_for_smoke_review = len(blockers) == 0

    payload = {
        "step_name": STEP_NAME,
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "dry_cycle_status": "DRY_CYCLE_INTEGRATION_COMPLETED",
        "dry_cycle_decision": "DRY_CYCLE_READY_FOR_R60_8_CONTROLLED_5_CYCLE_SMOKE_REVIEW_NO_AUTO_START" if dry_cycle_ready_for_smoke_review else "DRY_CYCLE_HELD_FOR_LAYER_REPAIR",
        "layer_count": len(layers),
        "layer_pass_count": sum(1 for x in layers if x["layer_passed"]),
        "layer_failure_count": sum(1 for x in layers if not x["layer_passed"]),
        "layer_statuses": layers,
        "resolved_regime": resolved_regime,
        "regime_confidence": regime_confidence,
        "market_symbol_count": market.get("symbol_count"),
        "successful_public_response_count": market.get("successful_public_response_count"),
        "fetch_failure_count": market.get("fetch_failure_count"),
        "edge_signal_count": signals.get("edge_signal_count", 0),
        "strong_signal_count": signals.get("strong_signal_count", 0),
        "entry_approved_review_only_count": entry_approved_count,
        "entry_blocked_review_only_count": entry.get("entry_blocked_review_only_count", 0),
        "portfolio_approved_review_only_count": portfolio_approved_count,
        "portfolio_blocked_review_only_count": portfolio.get("portfolio_blocked_review_only_count", 0),
        "total_proposed_allocation_usd": proposed_allocation_usd,
        "position_manager_scenario_count": position.get("scenario_count", 0),
        "dry_position_opening_allowed": dry_position_opening_allowed,
        "dry_order_creation_allowed": dry_order_creation_allowed,
        "position_opening_enabled": False,
        "position_update_review_only": True,
        "dashboard_compatible": True,
        "dashboard_rebuild_required": False,
        "dashboard_status_path": str(DRY_DASHBOARD_STATUS_PATH),
        "next_step_allowed": "r60.8_CONTROLLED_5_CYCLE_PAPER_SMOKE_REVIEW_NO_AUTO_START",
        "blocker_summary": blockers,
        "r60_7_passed": len(blockers) == 0,
        **governance_locks(),
    }

    # In dry mode these are always false regardless of approved counts.
    payload["paper_position_created"] = False
    payload["paper_order_request_created"] = False
    payload["real_order_submitted"] = False
    payload["runner_execution_started"] = False
    payload["paper_runtime_started"] = False
    return payload


def dashboard_payload(payload: Dict[str, object]) -> Dict[str, object]:
    return {
        "version": VERSION,
        "mode": "R60_DRY_CYCLE_NO_POSITION_OPENING",
        "active_regime": payload.get("resolved_regime"),
        "resolved_regime": payload.get("resolved_regime"),
        "regime_confidence": payload.get("regime_confidence"),
        "dry_cycle_status": payload.get("dry_cycle_status"),
        "dry_cycle_decision": payload.get("dry_cycle_decision"),
        "layer_pass_count": payload.get("layer_pass_count"),
        "layer_failure_count": payload.get("layer_failure_count"),
        "edge_signal_count": payload.get("edge_signal_count"),
        "strong_signal_count": payload.get("strong_signal_count"),
        "entry_approved_review_only_count": payload.get("entry_approved_review_only_count"),
        "portfolio_approved_review_only_count": payload.get("portfolio_approved_review_only_count"),
        "total_proposed_allocation_usd": payload.get("total_proposed_allocation_usd"),
        "position_opening_enabled": False,
        "runner_execution_started": False,
        "paper_runtime_started": False,
        "paper_position_created": False,
        "paper_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "r60_7_passed": payload.get("r60_7_passed"),
        "blocker_summary": payload.get("blocker_summary", []),
    }


def write_outputs(payload: Dict[str, object]) -> None:
    R60_ROOT.mkdir(parents=True, exist_ok=True)
    _write_json(DRY_CYCLE_JSON_PATH, payload)
    _write_json(DRY_DASHBOARD_STATUS_PATH, dashboard_payload(payload))
    _write_json(SOURCE_OF_TRUTH_PATH, {
        "step_name": "r60.7 Source of Truth",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "official_runtime_family": "r60_institutional_runner_v2",
        "official_runtime_status": "DRY_CYCLE_INTEGRATION_ONLY_NO_POSITION_OPENING",
        "dry_cycle_path": str(DRY_CYCLE_JSON_PATH),
        "dry_dashboard_status_path": str(DRY_DASHBOARD_STATUS_PATH),
        "next_implementation_step": "r60.8 Controlled 5-Cycle Paper Smoke Review / No Auto-Start",
        "r60_7_passed": payload.get("r60_7_passed"),
        **governance_locks(),
    })

    with DRY_CYCLE_CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        fields = ["timestamp_utc", "layer_name", "artifact_path", "artifact_loaded", "pass_key", "layer_passed", "status"]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in payload.get("layer_statuses", []):
            out = dict(row)
            out["timestamp_utc"] = payload.get("timestamp_utc")
            writer.writerow(out)

    hist_exists = DRY_CYCLE_HISTORY_CSV_PATH.exists()
    with DRY_CYCLE_HISTORY_CSV_PATH.open("a", encoding="utf-8", newline="") as f:
        fields = [
            "timestamp_utc", "resolved_regime", "layer_pass_count", "layer_failure_count",
            "entry_approved_review_only_count", "portfolio_approved_review_only_count",
            "total_proposed_allocation_usd", "position_opening_enabled", "r60_7_passed"
        ]
        writer = csv.DictWriter(f, fieldnames=fields)
        if not hist_exists:
            writer.writeheader()
        writer.writerow({
            "timestamp_utc": payload.get("timestamp_utc"),
            "resolved_regime": payload.get("resolved_regime"),
            "layer_pass_count": payload.get("layer_pass_count"),
            "layer_failure_count": payload.get("layer_failure_count"),
            "entry_approved_review_only_count": payload.get("entry_approved_review_only_count"),
            "portfolio_approved_review_only_count": payload.get("portfolio_approved_review_only_count"),
            "total_proposed_allocation_usd": payload.get("total_proposed_allocation_usd"),
            "position_opening_enabled": payload.get("position_opening_enabled"),
            "r60_7_passed": payload.get("r60_7_passed"),
        })


def run_dry_cycle(overwrite: bool = False, progress: bool = False) -> Dict[str, object]:
    payload = build_dry_cycle()
    write_outputs(payload)
    if progress:
        print(f"r60.7 dry_cycle_status={payload['dry_cycle_status']}")
        print(f"r60.7 resolved_regime={payload['resolved_regime']} layer_pass_count={payload['layer_pass_count']} layer_failure_count={payload['layer_failure_count']}")
        print(f"r60.7 entry_approved={payload['entry_approved_review_only_count']} portfolio_approved={payload['portfolio_approved_review_only_count']} allocation_usd={payload['total_proposed_allocation_usd']}")
        print(f"r60.7 position_opening_enabled={payload['position_opening_enabled']}")
        print(f"r60.7 next_step_allowed={payload['next_step_allowed']}")
    return payload


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--progress", action="store_true")
    args = p.parse_args(argv)
    payload = run_dry_cycle(overwrite=args.overwrite, progress=args.progress)

    for key in [
        "dry_cycle_status",
        "dry_cycle_decision",
        "version",
        "layer_count",
        "layer_pass_count",
        "layer_failure_count",
        "resolved_regime",
        "regime_confidence",
        "edge_signal_count",
        "strong_signal_count",
        "entry_approved_review_only_count",
        "portfolio_approved_review_only_count",
        "total_proposed_allocation_usd",
        "position_manager_scenario_count",
        "dry_position_opening_allowed",
        "dry_order_creation_allowed",
        "position_opening_enabled",
        "position_update_review_only",
        "dashboard_compatible",
        "dashboard_rebuild_required",
        "runner_execution_started",
        "paper_runtime_started",
        "paper_position_created",
        "paper_order_request_created",
        "real_order_request_created",
        "real_order_submitted",
        "private_endpoint_used",
        "signed_request_used",
        "order_endpoint_used",
        "live_trading",
        "network_used",
        "r60_7_passed",
        "next_step_allowed",
        "blocker_summary",
    ]:
        print(f"{key}={payload[key]}")
    return 0 if payload.get("r60_7_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
