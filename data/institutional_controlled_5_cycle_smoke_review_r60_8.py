
from __future__ import annotations

"""
r60.8 — Controlled 5-Cycle Paper Smoke Review / No Auto-Start

No Real Orders

Purpose:
- Review readiness for a controlled 5-cycle paper smoke using the r60 institutional stack.
- This step does NOT auto-start runtime and does NOT open paper positions.
- It simulates 5 dry decision cycles from existing r60 artifacts.
- If no entry is approved, all cycles remain NO_POSITION_OPENED_BY_ENTRY_GATE.
- If future artifacts contain approved entries, this step only marks smoke readiness, not order creation.

Strict boundaries:
- No real orders.
- No private endpoints.
- No signed requests.
- No order endpoints.
- No API keys.
- No live trading.
- No actual paper order requests.
"""

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

VERSION = "0.45.7.60-r60.8"
STEP_NAME = "Controlled 5-Cycle Paper Smoke Review / No Auto-Start"

R60_ROOT = Path("memory/institutional_runner_v2")
DRY_CYCLE_PATH = R60_ROOT / "r60_7_dry_cycle_latest.json"
ENTRY_GATE_PATH = R60_ROOT / "r60_4_entry_gate_latest.json"
PORTFOLIO_RISK_PATH = R60_ROOT / "r60_5_portfolio_risk_latest.json"
POSITION_CONTRACT_PATH = R60_ROOT / "r60_6_position_manager_contract.json"

SMOKE_REVIEW_JSON_PATH = R60_ROOT / "r60_8_controlled_5_cycle_smoke_review_latest.json"
SMOKE_REVIEW_CSV_PATH = R60_ROOT / "r60_8_controlled_5_cycle_smoke_review_cycles.csv"
SMOKE_REVIEW_HISTORY_CSV_PATH = R60_ROOT / "r60_8_controlled_5_cycle_smoke_review_history.csv"
SOURCE_OF_TRUTH_PATH = R60_ROOT / "r60_8_source_of_truth.json"
DASHBOARD_STATUS_PATH = R60_ROOT / "r60_8_latest_runtime_status_smoke_review.json"

CYCLE_COUNT = 5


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
        "paper_smoke_auto_started": False,
        "paper_smoke_manual_start_allowed_now": False,
        "auto_start_enabled": False,
        "manual_start_executed": False,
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


def build_cycle_rows(dry: dict, entry: dict, portfolio: dict) -> List[Dict[str, object]]:
    rows = []
    entry_approved = int(entry.get("entry_approved_review_only_count", dry.get("entry_approved_review_only_count", 0)) or 0)
    portfolio_approved = int(portfolio.get("portfolio_approved_review_only_count", dry.get("portfolio_approved_review_only_count", 0)) or 0)
    allocation_usd = float(portfolio.get("total_proposed_allocation_usd", dry.get("total_proposed_allocation_usd", 0.0)) or 0.0)

    if entry_approved == 0:
        reason = "NO_POSITION_OPENED_BY_ENTRY_GATE"
    elif portfolio_approved == 0:
        reason = "NO_POSITION_OPENED_BY_PORTFOLIO_RISK"
    else:
        reason = "PAPER_SMOKE_READY_BUT_NO_AUTO_START"

    for idx in range(1, CYCLE_COUNT + 1):
        rows.append({
            "cycle_index": idx,
            "cycle_status": "REVIEW_ONLY_COMPLETED",
            "resolved_regime": dry.get("resolved_regime"),
            "entry_approved_review_only_count": entry_approved,
            "portfolio_approved_review_only_count": portfolio_approved,
            "total_proposed_allocation_usd": allocation_usd,
            "cycle_decision": reason,
            "position_opening_enabled": False,
            "paper_position_created": False,
            "paper_order_request_created": False,
            "real_order_submitted": False,
            "runner_loop_executed": False,
        })
    return rows


def build_smoke_review() -> Dict[str, object]:
    dry = _read_json(DRY_CYCLE_PATH)
    entry = _read_json(ENTRY_GATE_PATH)
    portfolio = _read_json(PORTFOLIO_RISK_PATH)
    contract = _read_json(POSITION_CONTRACT_PATH)

    blockers = []
    if not dry:
        blockers.append("SOURCE_R60_7_DRY_CYCLE_MISSING")
    if not dry.get("r60_7_passed"):
        blockers.append("SOURCE_R60_7_NOT_PASSED")
    if not entry:
        blockers.append("SOURCE_R60_4_ENTRY_GATE_MISSING")
    if not entry.get("r60_4_passed"):
        blockers.append("SOURCE_R60_4_NOT_PASSED")
    if not portfolio:
        blockers.append("SOURCE_R60_5_PORTFOLIO_RISK_MISSING")
    if not portfolio.get("r60_5_passed"):
        blockers.append("SOURCE_R60_5_NOT_PASSED")
    if not contract:
        blockers.append("SOURCE_R60_6_POSITION_CONTRACT_MISSING")

    cycles = [] if blockers else build_cycle_rows(dry, entry, portfolio)
    entry_approved = int(entry.get("entry_approved_review_only_count", dry.get("entry_approved_review_only_count", 0)) or 0)
    portfolio_approved = int(portfolio.get("portfolio_approved_review_only_count", dry.get("portfolio_approved_review_only_count", 0)) or 0)

    no_position_reason = None
    if not blockers and entry_approved == 0:
        no_position_reason = "NO_POSITION_OPENED_BY_ENTRY_GATE"
    elif not blockers and portfolio_approved == 0:
        no_position_reason = "NO_POSITION_OPENED_BY_PORTFOLIO_RISK"
    elif not blockers:
        no_position_reason = "SMOKE_REVIEW_READY_REQUIRES_SEPARATE_MANUAL_START_STEP"

    payload = {
        "step_name": STEP_NAME,
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "smoke_review_status": "CONTROLLED_5_CYCLE_PAPER_SMOKE_REVIEW_COMPLETED" if not blockers else "CONTROLLED_5_CYCLE_PAPER_SMOKE_REVIEW_HELD",
        "smoke_review_decision": "READY_FOR_R60_9_30_CYCLE_OBSERVATION_REVIEW_ONLY_IF_OPERATOR_APPROVES_AND_ENTRY_GATE_APPROVES" if not blockers else "HELD_FOR_LAYER_REPAIR",
        "source_r60_7_dry_cycle_loaded": bool(dry),
        "source_r60_7_passed": bool(dry.get("r60_7_passed")),
        "source_r60_4_entry_gate_loaded": bool(entry),
        "source_r60_4_passed": bool(entry.get("r60_4_passed")),
        "source_r60_5_portfolio_risk_loaded": bool(portfolio),
        "source_r60_5_passed": bool(portfolio.get("r60_5_passed")),
        "source_r60_6_position_contract_loaded": bool(contract),
        "resolved_regime": dry.get("resolved_regime", portfolio.get("resolved_regime")),
        "regime_confidence": dry.get("regime_confidence"),
        "configured_cycle_count": CYCLE_COUNT,
        "review_cycle_count": len(cycles),
        "cycle_rows": cycles,
        "entry_approved_review_only_count": entry_approved,
        "portfolio_approved_review_only_count": portfolio_approved,
        "total_proposed_allocation_usd": float(portfolio.get("total_proposed_allocation_usd", dry.get("total_proposed_allocation_usd", 0.0)) or 0.0),
        "no_position_reason": no_position_reason,
        "smoke_review_only": True,
        "auto_start_enabled": False,
        "manual_start_executed": False,
        "operator_approval_required_for_real_smoke": True,
        "next_step_allowed": "r60.9_30_CYCLE_OBSERVATION_REVIEW_ONLY_AFTER_OPERATOR_APPROVAL_AND_NONZERO_ENTRY_APPROVAL",
        "blocker_summary": blockers,
        "r60_8_passed": len(blockers) == 0,
        **governance_locks(),
    }

    # hard enforce no openings/orders
    payload["position_opening_enabled"] = False
    payload["paper_position_created"] = False
    payload["paper_order_request_created"] = False
    payload["real_order_submitted"] = False
    payload["runner_execution_started"] = False
    payload["paper_runtime_started"] = False
    return payload


def dashboard_payload(payload: Dict[str, object]) -> Dict[str, object]:
    return {
        "version": VERSION,
        "mode": "R60_CONTROLLED_5_CYCLE_SMOKE_REVIEW_NO_AUTO_START",
        "active_regime": payload.get("resolved_regime"),
        "resolved_regime": payload.get("resolved_regime"),
        "smoke_review_status": payload.get("smoke_review_status"),
        "smoke_review_decision": payload.get("smoke_review_decision"),
        "configured_cycle_count": payload.get("configured_cycle_count"),
        "review_cycle_count": payload.get("review_cycle_count"),
        "entry_approved_review_only_count": payload.get("entry_approved_review_only_count"),
        "portfolio_approved_review_only_count": payload.get("portfolio_approved_review_only_count"),
        "total_proposed_allocation_usd": payload.get("total_proposed_allocation_usd"),
        "no_position_reason": payload.get("no_position_reason"),
        "auto_start_enabled": False,
        "manual_start_executed": False,
        "position_opening_enabled": False,
        "paper_position_created": False,
        "paper_order_request_created": False,
        "real_order_submitted": False,
        "runner_execution_started": False,
        "paper_runtime_started": False,
        "live_trading": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "r60_8_passed": payload.get("r60_8_passed"),
        "blocker_summary": payload.get("blocker_summary", []),
    }


def write_outputs(payload: Dict[str, object]) -> None:
    R60_ROOT.mkdir(parents=True, exist_ok=True)
    _write_json(SMOKE_REVIEW_JSON_PATH, payload)
    _write_json(DASHBOARD_STATUS_PATH, dashboard_payload(payload))
    _write_json(SOURCE_OF_TRUTH_PATH, {
        "step_name": "r60.8 Source of Truth",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "official_runtime_family": "r60_institutional_runner_v2",
        "official_runtime_status": "CONTROLLED_5_CYCLE_SMOKE_REVIEW_ONLY_NO_AUTO_START",
        "smoke_review_path": str(SMOKE_REVIEW_JSON_PATH),
        "smoke_review_csv_path": str(SMOKE_REVIEW_CSV_PATH),
        "dashboard_status_path": str(DASHBOARD_STATUS_PATH),
        "next_implementation_step": "r60.9 30-Cycle Observation Review / requires operator approval and nonzero entry approval",
        "r60_8_passed": payload.get("r60_8_passed"),
        **governance_locks(),
    })

    with SMOKE_REVIEW_CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        fields = [
            "timestamp_utc", "cycle_index", "cycle_status", "resolved_regime",
            "entry_approved_review_only_count", "portfolio_approved_review_only_count",
            "total_proposed_allocation_usd", "cycle_decision",
            "position_opening_enabled", "paper_position_created", "paper_order_request_created",
            "real_order_submitted", "runner_loop_executed",
        ]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in payload.get("cycle_rows", []):
            out = dict(row)
            out["timestamp_utc"] = payload.get("timestamp_utc")
            writer.writerow(out)

    hist_exists = SMOKE_REVIEW_HISTORY_CSV_PATH.exists()
    with SMOKE_REVIEW_HISTORY_CSV_PATH.open("a", encoding="utf-8", newline="") as f:
        fields = [
            "timestamp_utc", "resolved_regime", "configured_cycle_count", "review_cycle_count",
            "entry_approved_review_only_count", "portfolio_approved_review_only_count",
            "total_proposed_allocation_usd", "no_position_reason", "auto_start_enabled",
            "manual_start_executed", "r60_8_passed",
        ]
        writer = csv.DictWriter(f, fieldnames=fields)
        if not hist_exists:
            writer.writeheader()
        writer.writerow({
            "timestamp_utc": payload.get("timestamp_utc"),
            "resolved_regime": payload.get("resolved_regime"),
            "configured_cycle_count": payload.get("configured_cycle_count"),
            "review_cycle_count": payload.get("review_cycle_count"),
            "entry_approved_review_only_count": payload.get("entry_approved_review_only_count"),
            "portfolio_approved_review_only_count": payload.get("portfolio_approved_review_only_count"),
            "total_proposed_allocation_usd": payload.get("total_proposed_allocation_usd"),
            "no_position_reason": payload.get("no_position_reason"),
            "auto_start_enabled": payload.get("auto_start_enabled"),
            "manual_start_executed": payload.get("manual_start_executed"),
            "r60_8_passed": payload.get("r60_8_passed"),
        })


def run_smoke_review(overwrite: bool = False, progress: bool = False) -> Dict[str, object]:
    payload = build_smoke_review()
    write_outputs(payload)
    if progress:
        print(f"r60.8 smoke_review_status={payload['smoke_review_status']}")
        print(f"r60.8 resolved_regime={payload['resolved_regime']} review_cycle_count={payload['review_cycle_count']}")
        print(f"r60.8 entry_approved={payload['entry_approved_review_only_count']} portfolio_approved={payload['portfolio_approved_review_only_count']} allocation_usd={payload['total_proposed_allocation_usd']}")
        print(f"r60.8 no_position_reason={payload['no_position_reason']}")
        print(f"r60.8 auto_start_enabled={payload['auto_start_enabled']} manual_start_executed={payload['manual_start_executed']}")
        print(f"r60.8 next_step_allowed={payload['next_step_allowed']}")
    return payload


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--progress", action="store_true")
    args = p.parse_args(argv)
    payload = run_smoke_review(overwrite=args.overwrite, progress=args.progress)

    for key in [
        "smoke_review_status",
        "smoke_review_decision",
        "version",
        "source_r60_7_dry_cycle_loaded",
        "source_r60_7_passed",
        "source_r60_4_entry_gate_loaded",
        "source_r60_4_passed",
        "source_r60_5_portfolio_risk_loaded",
        "source_r60_5_passed",
        "source_r60_6_position_contract_loaded",
        "resolved_regime",
        "regime_confidence",
        "configured_cycle_count",
        "review_cycle_count",
        "entry_approved_review_only_count",
        "portfolio_approved_review_only_count",
        "total_proposed_allocation_usd",
        "no_position_reason",
        "smoke_review_only",
        "auto_start_enabled",
        "manual_start_executed",
        "operator_approval_required_for_real_smoke",
        "position_opening_enabled",
        "paper_position_created",
        "paper_order_request_created",
        "real_order_request_created",
        "real_order_submitted",
        "runner_execution_started",
        "paper_runtime_started",
        "private_endpoint_used",
        "signed_request_used",
        "order_endpoint_used",
        "live_trading",
        "network_used",
        "r60_8_passed",
        "next_step_allowed",
        "blocker_summary",
    ]:
        print(f"{key}={payload[key]}")
    return 0 if payload.get("r60_8_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
