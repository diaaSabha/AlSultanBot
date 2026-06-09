
from __future__ import annotations

"""
r60.8-r2 — Controlled 5-Cycle Smoke Review Rerun / No Auto-Start

No Real Orders

Purpose:
- Rerun 5-cycle controlled smoke review using corrected r60 chain:
  r60.7-r1 dry cycle
  r60.4-r2 adaptive entry refinement
  r60.5-r1 portfolio risk rerun
  r60.6-r1 ATR/time policy contract
- Carry BTCUSDT as a review-only candidate through 5 cycles.
- Verify no auto-start, no paper position, no order request, no real order.
- This is still a smoke review, not a runner.

Strict boundaries:
- No private endpoints.
- No signed requests.
- No order endpoints.
- No API keys.
- No real orders.
- No live trading.
- No actual paper order requests.
"""

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

VERSION = "0.45.7.60-r60.8-r2"
STEP_NAME = "Controlled 5-Cycle Smoke Review Rerun / No Auto-Start"

R60_ROOT = Path("memory/institutional_runner_v2")
DRY_CYCLE_R1_PATH = R60_ROOT / "r60_7_r1_dry_cycle_latest.json"
ENTRY_GATE_R2_PATH = R60_ROOT / "r60_4_r2_entry_gate_latest.json"
PORTFOLIO_RISK_R1_PATH = R60_ROOT / "r60_5_r1_portfolio_risk_latest.json"
ATR_TIMING_R1_PATH = R60_ROOT / "r60_6_r1_atr_timing_contract_latest.json"

SMOKE_REVIEW_R2_JSON_PATH = R60_ROOT / "r60_8_r2_controlled_5_cycle_smoke_review_latest.json"
SMOKE_REVIEW_R2_CSV_PATH = R60_ROOT / "r60_8_r2_controlled_5_cycle_smoke_review_cycles.csv"
SMOKE_REVIEW_R2_HISTORY_CSV_PATH = R60_ROOT / "r60_8_r2_controlled_5_cycle_smoke_review_history.csv"
DASHBOARD_STATUS_PATH = R60_ROOT / "r60_8_r2_latest_runtime_status_smoke_review.json"
SOURCE_OF_TRUTH_PATH = R60_ROOT / "r60_8_r2_source_of_truth.json"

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
        "auto_start_enabled": False,
        "manual_start_executed": False,
        "r60_runtime_start_allowed": False,
        "position_opening_enabled": False,
        "network_used": False,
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


def _f(value, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except Exception:
        return default


def build_cycle_rows(dry: dict, portfolio: dict, atr: dict) -> List[Dict[str, object]]:
    top = portfolio.get("top_portfolio_candidate") or {}
    btc_plan = atr.get("top_approved_position_plan") or atr.get("btc_trend_position_plan") or {}
    rows = []
    for idx in range(1, CYCLE_COUNT + 1):
        rows.append({
            "cycle_index": idx,
            "cycle_status": "SMOKE_REVIEW_ONLY_COMPLETED",
            "resolved_regime": dry.get("resolved_regime"),
            "candidate_symbol": top.get("symbol"),
            "candidate_edge_type": top.get("edge_type"),
            "candidate_direction": top.get("direction"),
            "portfolio_approved_review_only": bool(top),
            "proposed_allocation_usd": top.get("proposed_allocation_usd"),
            "estimated_risk_heat_usd": top.get("estimated_risk_heat_usd"),
            "atr_policy_name": top.get("atr_policy_name") or btc_plan.get("atr_policy_name"),
            "minimum_age_seconds": top.get("minimum_age_seconds") or btc_plan.get("minimum_age_seconds"),
            "initial_stop_distance_percent": top.get("initial_stop_distance_percent") or btc_plan.get("initial_stop_distance_percent"),
            "cycle_decision": "CANDIDATE_CARRIED_FORWARD_REVIEW_ONLY_NO_AUTO_START",
            "position_opening_enabled": False,
            "paper_position_created": False,
            "paper_order_request_created": False,
            "real_order_submitted": False,
            "runner_loop_executed": False,
            "auto_start_enabled": False,
            "manual_start_executed": False,
        })
    return rows


def build_smoke_review_r2() -> Dict[str, object]:
    dry = _read_json(DRY_CYCLE_R1_PATH)
    entry = _read_json(ENTRY_GATE_R2_PATH)
    portfolio = _read_json(PORTFOLIO_RISK_R1_PATH)
    atr = _read_json(ATR_TIMING_R1_PATH)

    blockers: List[str] = []
    if not dry:
        blockers.append("SOURCE_R60_7_R1_DRY_CYCLE_MISSING")
    if not dry.get("r60_7_r1_passed"):
        blockers.append("SOURCE_R60_7_R1_NOT_PASSED")
    if not entry:
        blockers.append("SOURCE_R60_4_R2_ENTRY_GATE_MISSING")
    if not entry.get("r60_4_r2_passed"):
        blockers.append("SOURCE_R60_4_R2_NOT_PASSED")
    if not portfolio:
        blockers.append("SOURCE_R60_5_R1_PORTFOLIO_RISK_MISSING")
    if not portfolio.get("r60_5_r1_passed"):
        blockers.append("SOURCE_R60_5_R1_NOT_PASSED")
    if not atr:
        blockers.append("SOURCE_R60_6_R1_ATR_TIMING_MISSING")
    if not atr.get("r60_6_r1_passed"):
        blockers.append("SOURCE_R60_6_R1_NOT_PASSED")

    entry_approved = int(entry.get("entry_approved_review_only_count", 0) or 0)
    portfolio_approved = int(portfolio.get("portfolio_approved_review_only_count", 0) or 0)
    position_plans = int(atr.get("approved_position_plan_count", 0) or 0)
    dry_carry = bool(dry.get("dry_candidate_carry_forward"))

    if not blockers and entry_approved <= 0:
        blockers.append("NO_ENTRY_APPROVED_FOR_SMOKE_RERUN")
    if not blockers and position_plans <= 0:
        blockers.append("NO_POSITION_PLAN_APPROVED_FOR_SMOKE_RERUN")
    if not blockers and portfolio_approved <= 0:
        blockers.append("NO_PORTFOLIO_APPROVED_FOR_SMOKE_RERUN")
    if not blockers and not dry_carry:
        blockers.append("DRY_CYCLE_DID_NOT_CARRY_FORWARD_CANDIDATE")

    cycles = [] if blockers else build_cycle_rows(dry, portfolio, atr)
    top = portfolio.get("top_portfolio_candidate") or {}

    payload = {
        "step_name": STEP_NAME,
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "smoke_review_status": "CONTROLLED_5_CYCLE_SMOKE_R2_REVIEW_COMPLETED" if not blockers else "CONTROLLED_5_CYCLE_SMOKE_R2_REVIEW_HELD",
        "smoke_review_decision": "SMOKE_R2_READY_FOR_OPERATOR_REVIEW_BEFORE_ANY_RUNTIME_START" if not blockers else "SMOKE_R2_HELD_FOR_LAYER_REPAIR",
        "source_r60_7_r1_dry_cycle_loaded": bool(dry),
        "source_r60_7_r1_passed": bool(dry.get("r60_7_r1_passed")),
        "source_r60_4_r2_entry_gate_loaded": bool(entry),
        "source_r60_4_r2_passed": bool(entry.get("r60_4_r2_passed")),
        "source_r60_5_r1_portfolio_risk_loaded": bool(portfolio),
        "source_r60_5_r1_passed": bool(portfolio.get("r60_5_r1_passed")),
        "source_r60_6_r1_atr_timing_loaded": bool(atr),
        "source_r60_6_r1_passed": bool(atr.get("r60_6_r1_passed")),
        "resolved_regime": dry.get("resolved_regime", entry.get("resolved_regime", portfolio.get("resolved_regime"))),
        "regime_confidence": dry.get("regime_confidence", entry.get("regime_confidence")),
        "configured_cycle_count": CYCLE_COUNT,
        "review_cycle_count": len(cycles),
        "cycle_rows": cycles,
        "entry_approved_review_only_count": entry_approved,
        "approved_position_plan_count": position_plans,
        "portfolio_approved_review_only_count": portfolio_approved,
        "candidate_symbol": top.get("symbol"),
        "candidate_edge_type": top.get("edge_type"),
        "candidate_direction": top.get("direction"),
        "candidate_allocation_usd": top.get("proposed_allocation_usd"),
        "candidate_risk_heat_usd": top.get("estimated_risk_heat_usd"),
        "candidate_atr_policy_name": top.get("atr_policy_name"),
        "candidate_minimum_age_seconds": top.get("minimum_age_seconds"),
        "smoke_review_only": True,
        "candidate_carried_forward_review_only": bool(not blockers and top),
        "auto_start_enabled": False,
        "manual_start_executed": False,
        "operator_approval_required_for_runtime_start": True,
        "next_step_allowed": "OPERATOR_REVIEW_BEFORE_R60_9_OR_RUNTIME_SMOKE_START",
        "blocker_summary": blockers,
        "r60_8_r2_passed": len(blockers) == 0,
        **governance_locks(),
    }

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
        "mode": "R60_CONTROLLED_5_CYCLE_SMOKE_R2_REVIEW_NO_AUTO_START",
        "active_regime": payload.get("resolved_regime"),
        "resolved_regime": payload.get("resolved_regime"),
        "smoke_review_status": payload.get("smoke_review_status"),
        "smoke_review_decision": payload.get("smoke_review_decision"),
        "configured_cycle_count": payload.get("configured_cycle_count"),
        "review_cycle_count": payload.get("review_cycle_count"),
        "candidate_symbol": payload.get("candidate_symbol"),
        "candidate_edge_type": payload.get("candidate_edge_type"),
        "candidate_allocation_usd": payload.get("candidate_allocation_usd"),
        "candidate_risk_heat_usd": payload.get("candidate_risk_heat_usd"),
        "candidate_carried_forward_review_only": payload.get("candidate_carried_forward_review_only"),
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
        "r60_8_r2_passed": payload.get("r60_8_r2_passed"),
        "blocker_summary": payload.get("blocker_summary", []),
    }


def write_outputs(payload: Dict[str, object]) -> None:
    R60_ROOT.mkdir(parents=True, exist_ok=True)
    _write_json(SMOKE_REVIEW_R2_JSON_PATH, payload)
    _write_json(DASHBOARD_STATUS_PATH, dashboard_payload(payload))
    _write_json(SOURCE_OF_TRUTH_PATH, {
        "step_name": "r60.8-r2 Source of Truth",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "official_runtime_family": "r60_institutional_runner_v2",
        "official_runtime_status": "CONTROLLED_5_CYCLE_SMOKE_R2_REVIEW_ONLY_NO_AUTO_START",
        "smoke_review_r2_path": str(SMOKE_REVIEW_R2_JSON_PATH),
        "smoke_review_r2_csv_path": str(SMOKE_REVIEW_R2_CSV_PATH),
        "dashboard_status_path": str(DASHBOARD_STATUS_PATH),
        "source_dry_cycle_r1_path": str(DRY_CYCLE_R1_PATH),
        "source_portfolio_risk_r1_path": str(PORTFOLIO_RISK_R1_PATH),
        "source_atr_timing_r1_path": str(ATR_TIMING_R1_PATH),
        "next_implementation_step": "Operator review before r60.9 or any runtime smoke start",
        "candidate_symbol": payload.get("candidate_symbol"),
        "candidate_allocation_usd": payload.get("candidate_allocation_usd"),
        "candidate_carried_forward_review_only": payload.get("candidate_carried_forward_review_only"),
        "r60_8_r2_passed": payload.get("r60_8_r2_passed"),
        **governance_locks(),
    })

    fields = [
        "timestamp_utc", "cycle_index", "cycle_status", "resolved_regime", "candidate_symbol",
        "candidate_edge_type", "candidate_direction", "portfolio_approved_review_only",
        "proposed_allocation_usd", "estimated_risk_heat_usd", "atr_policy_name",
        "minimum_age_seconds", "initial_stop_distance_percent", "cycle_decision",
        "position_opening_enabled", "paper_position_created", "paper_order_request_created",
        "real_order_submitted", "runner_loop_executed", "auto_start_enabled", "manual_start_executed",
    ]
    with SMOKE_REVIEW_R2_CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in payload.get("cycle_rows", []):
            out = dict(row)
            out["timestamp_utc"] = payload.get("timestamp_utc")
            writer.writerow(out)

    hist_exists = SMOKE_REVIEW_R2_HISTORY_CSV_PATH.exists()
    with SMOKE_REVIEW_R2_HISTORY_CSV_PATH.open("a", encoding="utf-8", newline="") as f:
        fields = [
            "timestamp_utc", "resolved_regime", "configured_cycle_count", "review_cycle_count",
            "candidate_symbol", "candidate_edge_type", "candidate_allocation_usd",
            "candidate_risk_heat_usd", "candidate_carried_forward_review_only",
            "auto_start_enabled", "manual_start_executed", "r60_8_r2_passed",
        ]
        writer = csv.DictWriter(f, fieldnames=fields)
        if not hist_exists:
            writer.writeheader()
        writer.writerow({
            "timestamp_utc": payload.get("timestamp_utc"),
            "resolved_regime": payload.get("resolved_regime"),
            "configured_cycle_count": payload.get("configured_cycle_count"),
            "review_cycle_count": payload.get("review_cycle_count"),
            "candidate_symbol": payload.get("candidate_symbol"),
            "candidate_edge_type": payload.get("candidate_edge_type"),
            "candidate_allocation_usd": payload.get("candidate_allocation_usd"),
            "candidate_risk_heat_usd": payload.get("candidate_risk_heat_usd"),
            "candidate_carried_forward_review_only": payload.get("candidate_carried_forward_review_only"),
            "auto_start_enabled": payload.get("auto_start_enabled"),
            "manual_start_executed": payload.get("manual_start_executed"),
            "r60_8_r2_passed": payload.get("r60_8_r2_passed"),
        })


def run_smoke_review_r2(overwrite: bool = False, progress: bool = False) -> Dict[str, object]:
    payload = build_smoke_review_r2()
    write_outputs(payload)
    if progress:
        print(f"r60.8-r2 smoke_review_status={payload['smoke_review_status']}")
        print(f"r60.8-r2 candidate={payload['candidate_symbol']} edge={payload['candidate_edge_type']} cycles={payload['review_cycle_count']}")
        print(f"r60.8-r2 allocation_usd={payload['candidate_allocation_usd']} heat_usd={payload['candidate_risk_heat_usd']}")
        print(f"r60.8-r2 auto_start_enabled={payload['auto_start_enabled']} manual_start_executed={payload['manual_start_executed']}")
        print(f"r60.8-r2 next_step_allowed={payload['next_step_allowed']}")
    return payload


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--progress", action="store_true")
    args = p.parse_args(argv)
    payload = run_smoke_review_r2(overwrite=args.overwrite, progress=args.progress)

    for key in [
        "smoke_review_status",
        "smoke_review_decision",
        "version",
        "source_r60_7_r1_dry_cycle_loaded",
        "source_r60_7_r1_passed",
        "source_r60_4_r2_entry_gate_loaded",
        "source_r60_4_r2_passed",
        "source_r60_5_r1_portfolio_risk_loaded",
        "source_r60_5_r1_passed",
        "source_r60_6_r1_atr_timing_loaded",
        "source_r60_6_r1_passed",
        "resolved_regime",
        "regime_confidence",
        "configured_cycle_count",
        "review_cycle_count",
        "entry_approved_review_only_count",
        "approved_position_plan_count",
        "portfolio_approved_review_only_count",
        "candidate_symbol",
        "candidate_edge_type",
        "candidate_direction",
        "candidate_allocation_usd",
        "candidate_risk_heat_usd",
        "candidate_atr_policy_name",
        "candidate_minimum_age_seconds",
        "candidate_carried_forward_review_only",
        "smoke_review_only",
        "auto_start_enabled",
        "manual_start_executed",
        "operator_approval_required_for_runtime_start",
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
        "r60_8_r2_passed",
        "next_step_allowed",
        "blocker_summary",
    ]:
        print(f"{key}={payload[key]}")
    return 0 if payload.get("r60_8_r2_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
