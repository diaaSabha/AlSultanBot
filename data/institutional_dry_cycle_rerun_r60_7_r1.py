
from __future__ import annotations

"""
r60.7-r1 — Dry Cycle Rerun Using r60.4-r2 + r60.5-r1 + r60.6-r1

No Runtime / No Orders

Purpose:
- Re-run dry cycle integration using corrected r60 stack:
  r60.4-r2 adaptive entry refinement
  r60.5-r1 portfolio risk rerun
  r60.6-r1 ATR/time policy contract
- Validate one approved review-only portfolio candidate is carried through dry cycle.
- Produce dashboard-compatible dry status.
- Do NOT start runtime.
- Do NOT open paper positions.
- Do NOT create paper or real order requests.
- Do NOT use private endpoints, signed requests, account endpoints, or API keys.
"""

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

VERSION = "0.45.7.60-r60.7-r1"
STEP_NAME = "Dry Cycle Rerun Using r60.4-r2 + r60.5-r1 + r60.6-r1"

R60_ROOT = Path("memory/institutional_runner_v2")
MARKET_SNAPSHOT_PATH = R60_ROOT / "r60_1_market_snapshot_latest.json"
REGIME_SNAPSHOT_PATH = R60_ROOT / "r60_2_regime_snapshot_latest.json"
SIGNAL_SCORES_PATH = R60_ROOT / "r60_3_signal_scores_latest.json"
ENTRY_GATE_R2_PATH = R60_ROOT / "r60_4_r2_entry_gate_latest.json"
PORTFOLIO_RISK_R1_PATH = R60_ROOT / "r60_5_r1_portfolio_risk_latest.json"
ATR_TIMING_R1_PATH = R60_ROOT / "r60_6_r1_atr_timing_contract_latest.json"

DRY_CYCLE_R1_JSON_PATH = R60_ROOT / "r60_7_r1_dry_cycle_latest.json"
DRY_CYCLE_R1_CSV_PATH = R60_ROOT / "r60_7_r1_dry_cycle_layer_status.csv"
DRY_CYCLE_R1_HISTORY_CSV_PATH = R60_ROOT / "r60_7_r1_dry_cycle_history.csv"
DASHBOARD_STATUS_PATH = R60_ROOT / "r60_7_r1_latest_runtime_status_dry.json"
SOURCE_OF_TRUTH_PATH = R60_ROOT / "r60_7_r1_source_of_truth.json"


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


def build_dry_cycle_r1() -> Dict[str, object]:
    market = _read_json(MARKET_SNAPSHOT_PATH)
    regime = _read_json(REGIME_SNAPSHOT_PATH)
    signals = _read_json(SIGNAL_SCORES_PATH)
    entry = _read_json(ENTRY_GATE_R2_PATH)
    portfolio = _read_json(PORTFOLIO_RISK_R1_PATH)
    atr = _read_json(ATR_TIMING_R1_PATH)

    layers = [
        layer_status("r60.1 Market Data Engine v2", MARKET_SNAPSHOT_PATH, market, "r60_1_passed"),
        layer_status("r60.2 Multi-Timeframe Regime Classifier v2", REGIME_SNAPSHOT_PATH, regime, "r60_2_passed"),
        layer_status("r60.3 Signal Generator v2", SIGNAL_SCORES_PATH, signals, "r60_3_passed"),
        layer_status("r60.4-r2 Adaptive Entry Refinement", ENTRY_GATE_R2_PATH, entry, "r60_4_r2_passed"),
        layer_status("r60.5-r1 Portfolio Risk Rerun", PORTFOLIO_RISK_R1_PATH, portfolio, "r60_5_r1_passed"),
        layer_status("r60.6-r1 ATR Timing Contract", ATR_TIMING_R1_PATH, atr, "r60_6_r1_passed"),
    ]

    blockers: List[str] = []
    for layer in layers:
        if not layer["artifact_loaded"]:
            blockers.append(f"MISSING_ARTIFACT:{layer['layer_name']}")
        elif not layer["layer_passed"]:
            blockers.append(f"LAYER_NOT_PASSED:{layer['layer_name']}")

    entry_approved = int(entry.get("entry_approved_review_only_count", 0) or 0)
    portfolio_approved = int(portfolio.get("portfolio_approved_review_only_count", 0) or 0)
    approved_position_plans = int(atr.get("approved_position_plan_count", 0) or 0)
    allocation_usd = _f(portfolio.get("total_proposed_allocation_usd"), 0.0)
    risk_heat_usd = _f(portfolio.get("total_estimated_risk_heat_usd"), 0.0)
    resolved_regime = entry.get("resolved_regime", regime.get("resolved_regime", portfolio.get("resolved_regime", "UNKNOWN")))
    top_candidate = portfolio.get("top_portfolio_candidate") or {}

    if not blockers and entry_approved <= 0:
        blockers.append("NO_ENTRY_APPROVED_AFTER_R60_4_R2")
    if not blockers and approved_position_plans <= 0:
        blockers.append("NO_POSITION_PLAN_APPROVED_AFTER_R60_6_R1")
    if not blockers and portfolio_approved <= 0:
        blockers.append("NO_PORTFOLIO_APPROVED_AFTER_R60_5_R1")

    dry_candidate_carry_forward = bool(not blockers and portfolio_approved > 0 and allocation_usd > 0)
    payload = {
        "step_name": STEP_NAME,
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "dry_cycle_status": "DRY_CYCLE_R1_RERUN_COMPLETED" if not blockers else "DRY_CYCLE_R1_RERUN_HELD",
        "dry_cycle_decision": "DRY_CYCLE_R1_READY_FOR_R60_8_R2_CONTROLLED_5_CYCLE_SMOKE_REVIEW_NO_AUTO_START" if not blockers else "DRY_CYCLE_R1_HELD_FOR_LAYER_REPAIR",
        "layer_count": len(layers),
        "layer_pass_count": sum(1 for x in layers if x["layer_passed"]),
        "layer_failure_count": sum(1 for x in layers if not x["layer_passed"]),
        "layer_statuses": layers,
        "resolved_regime": resolved_regime,
        "regime_confidence": entry.get("regime_confidence", regime.get("regime_confidence")),
        "edge_signal_count": signals.get("edge_signal_count", 0),
        "strong_signal_count": signals.get("strong_signal_count", 0),
        "entry_approved_review_only_count": entry_approved,
        "entry_blocked_review_only_count": entry.get("entry_blocked_review_only_count", 0),
        "approved_position_plan_count": approved_position_plans,
        "blocked_position_plan_count": atr.get("blocked_position_plan_count", 0),
        "portfolio_approved_review_only_count": portfolio_approved,
        "portfolio_blocked_review_only_count": portfolio.get("portfolio_blocked_review_only_count", 0),
        "total_proposed_allocation_usd": allocation_usd,
        "total_estimated_risk_heat_usd": risk_heat_usd,
        "top_portfolio_symbol": top_candidate.get("symbol"),
        "top_portfolio_edge_type": top_candidate.get("edge_type"),
        "top_portfolio_direction": top_candidate.get("direction"),
        "top_portfolio_allocation_usd": top_candidate.get("proposed_allocation_usd"),
        "top_portfolio_risk_heat_usd": top_candidate.get("estimated_risk_heat_usd"),
        "top_portfolio_atr_policy_name": top_candidate.get("atr_policy_name"),
        "top_portfolio_minimum_age_seconds": top_candidate.get("minimum_age_seconds"),
        "dry_candidate_carry_forward": dry_candidate_carry_forward,
        "dry_position_opening_allowed": False,
        "dry_order_creation_allowed": False,
        "position_opening_enabled": False,
        "position_update_review_only": True,
        "dashboard_compatible": True,
        "dashboard_rebuild_required": False,
        "dashboard_status_path": str(DASHBOARD_STATUS_PATH),
        "next_step_allowed": "r60.8-r2_CONTROLLED_5_CYCLE_SMOKE_REVIEW_RERUN_NO_AUTO_START",
        "blocker_summary": blockers,
        "r60_7_r1_passed": len(blockers) == 0,
        **governance_locks(),
    }
    return payload


def dashboard_payload(payload: Dict[str, object]) -> Dict[str, object]:
    return {
        "version": VERSION,
        "mode": "R60_DRY_CYCLE_R1_RERUN_NO_POSITION_OPENING",
        "active_regime": payload.get("resolved_regime"),
        "resolved_regime": payload.get("resolved_regime"),
        "dry_cycle_status": payload.get("dry_cycle_status"),
        "dry_cycle_decision": payload.get("dry_cycle_decision"),
        "layer_pass_count": payload.get("layer_pass_count"),
        "layer_failure_count": payload.get("layer_failure_count"),
        "entry_approved_review_only_count": payload.get("entry_approved_review_only_count"),
        "approved_position_plan_count": payload.get("approved_position_plan_count"),
        "portfolio_approved_review_only_count": payload.get("portfolio_approved_review_only_count"),
        "total_proposed_allocation_usd": payload.get("total_proposed_allocation_usd"),
        "total_estimated_risk_heat_usd": payload.get("total_estimated_risk_heat_usd"),
        "top_portfolio_symbol": payload.get("top_portfolio_symbol"),
        "top_portfolio_edge_type": payload.get("top_portfolio_edge_type"),
        "dry_candidate_carry_forward": payload.get("dry_candidate_carry_forward"),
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
        "r60_7_r1_passed": payload.get("r60_7_r1_passed"),
        "blocker_summary": payload.get("blocker_summary", []),
    }


def write_outputs(payload: Dict[str, object]) -> None:
    R60_ROOT.mkdir(parents=True, exist_ok=True)
    _write_json(DRY_CYCLE_R1_JSON_PATH, payload)
    _write_json(DASHBOARD_STATUS_PATH, dashboard_payload(payload))
    _write_json(SOURCE_OF_TRUTH_PATH, {
        "step_name": "r60.7-r1 Source of Truth",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "official_runtime_family": "r60_institutional_runner_v2",
        "official_runtime_status": "DRY_CYCLE_R1_RERUN_ONLY_NO_POSITION_OPENING",
        "dry_cycle_r1_path": str(DRY_CYCLE_R1_JSON_PATH),
        "dry_cycle_r1_csv_path": str(DRY_CYCLE_R1_CSV_PATH),
        "dashboard_status_path": str(DASHBOARD_STATUS_PATH),
        "source_entry_gate_r2_path": str(ENTRY_GATE_R2_PATH),
        "source_portfolio_risk_r1_path": str(PORTFOLIO_RISK_R1_PATH),
        "source_atr_timing_r1_path": str(ATR_TIMING_R1_PATH),
        "next_implementation_step": "r60.8-r2 Controlled 5-Cycle Smoke Review rerun / No Auto-Start",
        "portfolio_approved_review_only_count": payload.get("portfolio_approved_review_only_count"),
        "dry_candidate_carry_forward": payload.get("dry_candidate_carry_forward"),
        "r60_7_r1_passed": payload.get("r60_7_r1_passed"),
        **governance_locks(),
    })

    with DRY_CYCLE_R1_CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        fields = ["timestamp_utc", "layer_name", "artifact_path", "artifact_loaded", "pass_key", "layer_passed", "status"]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in payload.get("layer_statuses", []):
            out = dict(row)
            out["timestamp_utc"] = payload.get("timestamp_utc")
            writer.writerow(out)

    hist_exists = DRY_CYCLE_R1_HISTORY_CSV_PATH.exists()
    with DRY_CYCLE_R1_HISTORY_CSV_PATH.open("a", encoding="utf-8", newline="") as f:
        fields = [
            "timestamp_utc", "resolved_regime", "layer_pass_count", "layer_failure_count",
            "entry_approved_review_only_count", "approved_position_plan_count",
            "portfolio_approved_review_only_count", "total_proposed_allocation_usd",
            "total_estimated_risk_heat_usd", "top_portfolio_symbol", "dry_candidate_carry_forward",
            "r60_7_r1_passed",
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
            "approved_position_plan_count": payload.get("approved_position_plan_count"),
            "portfolio_approved_review_only_count": payload.get("portfolio_approved_review_only_count"),
            "total_proposed_allocation_usd": payload.get("total_proposed_allocation_usd"),
            "total_estimated_risk_heat_usd": payload.get("total_estimated_risk_heat_usd"),
            "top_portfolio_symbol": payload.get("top_portfolio_symbol"),
            "dry_candidate_carry_forward": payload.get("dry_candidate_carry_forward"),
            "r60_7_r1_passed": payload.get("r60_7_r1_passed"),
        })


def run_dry_cycle_r1(overwrite: bool = False, progress: bool = False) -> Dict[str, object]:
    payload = build_dry_cycle_r1()
    write_outputs(payload)
    if progress:
        print(f"r60.7-r1 dry_cycle_status={payload['dry_cycle_status']}")
        print(f"r60.7-r1 resolved_regime={payload['resolved_regime']} layer_pass_count={payload['layer_pass_count']} layer_failure_count={payload['layer_failure_count']}")
        print(f"r60.7-r1 entry_approved={payload['entry_approved_review_only_count']} position_plans={payload['approved_position_plan_count']} portfolio_approved={payload['portfolio_approved_review_only_count']}")
        print(f"r60.7-r1 top_candidate={payload['top_portfolio_symbol']} allocation_usd={payload['total_proposed_allocation_usd']} heat_usd={payload['total_estimated_risk_heat_usd']}")
        print(f"r60.7-r1 next_step_allowed={payload['next_step_allowed']}")
    return payload


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--progress", action="store_true")
    args = p.parse_args(argv)
    payload = run_dry_cycle_r1(overwrite=args.overwrite, progress=args.progress)

    for key in [
        "dry_cycle_status",
        "dry_cycle_decision",
        "version",
        "layer_count",
        "layer_pass_count",
        "layer_failure_count",
        "resolved_regime",
        "regime_confidence",
        "entry_approved_review_only_count",
        "approved_position_plan_count",
        "portfolio_approved_review_only_count",
        "total_proposed_allocation_usd",
        "total_estimated_risk_heat_usd",
        "top_portfolio_symbol",
        "top_portfolio_edge_type",
        "top_portfolio_allocation_usd",
        "dry_candidate_carry_forward",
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
        "r60_7_r1_passed",
        "next_step_allowed",
        "blocker_summary",
    ]:
        print(f"{key}={payload[key]}")
    return 0 if payload.get("r60_7_r1_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
