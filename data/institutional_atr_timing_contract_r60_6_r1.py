
from __future__ import annotations

"""
r60.6-r1 — ATR Timeframe Policy + Position Timing Contract

No Runtime / No Orders

Purpose:
- Extend r60.6 Position Manager contract with edge-specific ATR timeframe policy.
- Add position timing policy using cycle_seconds and minimum_age_seconds.
- Consume r60.4-r2 adaptive entry gate.
- Produce position-management readiness contract for approved review-only entries.
- Do NOT start runtime.
- Do NOT open paper positions.
- Do NOT create paper or real order requests.
- Do NOT use private endpoints, signed requests, account endpoints, or API keys.

Core policy:
- TREND_BULL_LONG -> blended ATR 15m/1h, leaning 1h.
- VOLATILITY_PULLBACK -> ATR 15m.
- FUNDING_SHORT -> blended ATR 15m/1h.
- MEAN_REVERSION -> ATR 5m.
- Momentum failure uses minimum_age_seconds instead of raw cycles only.
"""

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

VERSION = "0.45.7.60-r60.6-r1"
STEP_NAME = "ATR Timeframe Policy + Position Timing Contract"

R60_ROOT = Path("memory/institutional_runner_v2")
ENTRY_GATE_R2_PATH = R60_ROOT / "r60_4_r2_entry_gate_latest.json"
POSITION_CONTRACT_R60_6_PATH = R60_ROOT / "r60_6_position_manager_contract.json"
POSITION_SCENARIOS_R60_6_PATH = R60_ROOT / "r60_6_position_manager_scenarios_latest.json"

ATR_TIMING_CONTRACT_JSON_PATH = R60_ROOT / "r60_6_r1_atr_timing_contract_latest.json"
ATR_TIMING_ENTRY_PLAN_CSV_PATH = R60_ROOT / "r60_6_r1_atr_timing_entry_plan_latest.csv"
ATR_TIMING_HISTORY_CSV_PATH = R60_ROOT / "r60_6_r1_atr_timing_history.csv"
SOURCE_OF_TRUTH_PATH = R60_ROOT / "r60_6_r1_source_of_truth.json"

DEFAULT_CYCLE_SECONDS = 60
MINIMUM_AGE_SECONDS_BY_EDGE = {
    "TREND_BULL_LONG": 900,
    "VOLATILITY_PULLBACK": 600,
    "FUNDING_SHORT": 1200,
    "MEAN_REVERSION": 300,
}
ATR_POLICY_BY_EDGE = {
    "TREND_BULL_LONG": {
        "atr_policy_name": "BLENDED_15M_1H_TREND_ATR",
        "primary_atr_key": "natr_1h_percent",
        "secondary_atr_key": "natr_5m_percent",
        "primary_weight": 0.70,
        "secondary_weight": 0.30,
        "initial_stop_atr_multiple": 1.35,
        "trail_arm_atr_multiple": 1.80,
        "trail_distance_atr_multiple": 0.90,
        "tp1_atr_multiple": 1.00,
        "tp2_atr_multiple": 2.30,
        "rationale": "Trend entries need wider structure than 5m but not a blind full 1h stop.",
    },
    "VOLATILITY_PULLBACK": {
        "atr_policy_name": "PULLBACK_MEDIUM_ATR_PROXY_15M",
        "primary_atr_key": "natr_5m_percent",
        "secondary_atr_key": "natr_1h_percent",
        "primary_weight": 0.65,
        "secondary_weight": 0.35,
        "initial_stop_atr_multiple": 1.20,
        "trail_arm_atr_multiple": 1.50,
        "trail_distance_atr_multiple": 0.75,
        "tp1_atr_multiple": 0.90,
        "tp2_atr_multiple": 1.80,
        "rationale": "Pullback entries need medium ATR; current artifact lacks true ATR_15m, so r60.6-r1 uses 5m/1h blend until r60.1-r1 stores true ATR_15m.",
    },
    "FUNDING_SHORT": {
        "atr_policy_name": "FUNDING_SHORT_15M_1H_ATR_BLEND",
        "primary_atr_key": "natr_1h_percent",
        "secondary_atr_key": "natr_5m_percent",
        "primary_weight": 0.55,
        "secondary_weight": 0.45,
        "initial_stop_atr_multiple": 1.25,
        "trail_arm_atr_multiple": 1.60,
        "trail_distance_atr_multiple": 0.85,
        "tp1_atr_multiple": 0.95,
        "tp2_atr_multiple": 2.00,
        "rationale": "Funding unwind shorts need enough time to express while avoiding wide trend-bull losses.",
    },
    "MEAN_REVERSION": {
        "atr_policy_name": "MEAN_REVERSION_FAST_5M_ATR",
        "primary_atr_key": "natr_5m_percent",
        "secondary_atr_key": "natr_5m_percent",
        "primary_weight": 1.00,
        "secondary_weight": 0.00,
        "initial_stop_atr_multiple": 0.90,
        "trail_arm_atr_multiple": 1.20,
        "trail_distance_atr_multiple": 0.60,
        "tp1_atr_multiple": 0.75,
        "tp2_atr_multiple": 1.40,
        "rationale": "Mean reversion needs tight invalidation and short holding time.",
    },
}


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


def atr_policy_for_edge(edge_type: str) -> Dict[str, object]:
    return dict(ATR_POLICY_BY_EDGE.get(edge_type, ATR_POLICY_BY_EDGE["MEAN_REVERSION"]))


def compute_effective_natr_percent(indicator_snapshot: dict, policy: dict) -> float:
    primary = _f(indicator_snapshot.get(policy["primary_atr_key"]), 0.0)
    secondary = _f(indicator_snapshot.get(policy["secondary_atr_key"]), 0.0)
    effective = primary * _f(policy.get("primary_weight")) + secondary * _f(policy.get("secondary_weight"))
    return round(max(effective, 0.000001), 8)


def minimum_age_cycles(edge_type: str, cycle_seconds: int) -> int:
    min_seconds = int(MINIMUM_AGE_SECONDS_BY_EDGE.get(edge_type, 600))
    return max(1, int((min_seconds + cycle_seconds - 1) // cycle_seconds))


def build_position_plan_for_entry(row: dict, cycle_seconds: int) -> Dict[str, object]:
    edge_type = row.get("edge_type")
    symbol = row.get("symbol")
    direction = row.get("direction")
    indicator_snapshot = row.get("indicator_snapshot", {}) or {}
    policy = atr_policy_for_edge(edge_type)
    effective_natr = compute_effective_natr_percent(indicator_snapshot, policy)
    min_age_seconds = int(MINIMUM_AGE_SECONDS_BY_EDGE.get(edge_type, 600))
    min_cycles = minimum_age_cycles(edge_type, cycle_seconds)

    stop_distance_percent = round(effective_natr * _f(policy.get("initial_stop_atr_multiple")), 8)
    trail_arm_percent = round(effective_natr * _f(policy.get("trail_arm_atr_multiple")), 8)
    trail_distance_percent = round(effective_natr * _f(policy.get("trail_distance_atr_multiple")), 8)
    tp1_distance_percent = round(effective_natr * _f(policy.get("tp1_atr_multiple")), 8)
    tp2_distance_percent = round(effective_natr * _f(policy.get("tp2_atr_multiple")), 8)

    warnings: List[str] = []
    if "ADAPTIVE_CHASING_SPIKE_SOFT_WARNING" in (row.get("entry_soft_block_codes") or []):
        warnings.append("ENTRY_HAS_ADAPTIVE_CHASE_SOFT_WARNING")
    if effective_natr <= 0:
        warnings.append("EFFECTIVE_NATR_UNAVAILABLE")
    if edge_type == "TREND_BULL_LONG" and policy["primary_atr_key"] != "natr_1h_percent":
        warnings.append("TREND_ATR_PRIMARY_NOT_1H")

    approved = bool(row.get("entry_approved_review_only"))
    return {
        "symbol": symbol,
        "edge_type": edge_type,
        "direction": direction,
        "entry_approved_review_only": approved,
        "position_timing_review_only": True,
        "atr_policy_name": policy["atr_policy_name"],
        "primary_atr_key": policy["primary_atr_key"],
        "secondary_atr_key": policy["secondary_atr_key"],
        "primary_weight": policy["primary_weight"],
        "secondary_weight": policy["secondary_weight"],
        "effective_natr_percent": effective_natr,
        "initial_stop_distance_percent": stop_distance_percent,
        "trail_arm_distance_percent": trail_arm_percent,
        "trail_distance_percent": trail_distance_percent,
        "tp1_distance_percent": tp1_distance_percent,
        "tp2_distance_percent": tp2_distance_percent,
        "cycle_seconds": cycle_seconds,
        "minimum_age_seconds": min_age_seconds,
        "minimum_age_cycles": min_cycles,
        "momentum_failure_uses_seconds": True,
        "partial_exit_state_required": True,
        "partial_exit_update_requires_execution_confirmation": True,
        "position_plan_decision": "POSITION_PLAN_READY_REVIEW_ONLY" if approved else "POSITION_PLAN_BLOCKED_NO_ENTRY_APPROVAL",
        "position_plan_warnings": warnings,
        "paper_position_created": False,
        "paper_order_request_created": False,
        "real_order_submitted": False,
    }


def build_atr_timing_contract(cycle_seconds: int = DEFAULT_CYCLE_SECONDS) -> Dict[str, object]:
    entry_gate = _read_json(ENTRY_GATE_R2_PATH)
    r60_6_contract = _read_json(POSITION_CONTRACT_R60_6_PATH)
    r60_6_scenarios = _read_json(POSITION_SCENARIOS_R60_6_PATH)

    blockers: List[str] = []
    if not entry_gate:
        blockers.append("SOURCE_R60_4_R2_ENTRY_GATE_MISSING")
    if not entry_gate.get("r60_4_r2_passed"):
        blockers.append("SOURCE_R60_4_R2_NOT_PASSED")
    if not r60_6_contract:
        blockers.append("SOURCE_R60_6_POSITION_CONTRACT_MISSING")
    if not r60_6_scenarios:
        blockers.append("SOURCE_R60_6_POSITION_SCENARIOS_MISSING")
    if not r60_6_scenarios.get("r60_6_passed"):
        blockers.append("SOURCE_R60_6_NOT_PASSED")
    if cycle_seconds <= 0:
        blockers.append("CYCLE_SECONDS_INVALID")

    plans: List[Dict[str, object]] = []
    if not blockers:
        for row in entry_gate.get("entry_gate_results", []):
            plans.append(build_position_plan_for_entry(row, cycle_seconds))

    approved_plans = [p for p in plans if p.get("entry_approved_review_only")]
    blocked_plans = [p for p in plans if not p.get("entry_approved_review_only")]
    btc_plan = next((p for p in plans if p.get("symbol") == "BTCUSDT" and p.get("edge_type") == "TREND_BULL_LONG"), None)

    payload = {
        "step_name": STEP_NAME,
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "source_r60_4_r2_entry_gate_loaded": bool(entry_gate),
        "source_r60_4_r2_passed": bool(entry_gate.get("r60_4_r2_passed")),
        "source_r60_6_position_contract_loaded": bool(r60_6_contract),
        "source_r60_6_position_scenarios_loaded": bool(r60_6_scenarios),
        "source_r60_6_passed": bool(r60_6_scenarios.get("r60_6_passed")),
        "resolved_regime": entry_gate.get("resolved_regime", "UNKNOWN"),
        "regime_confidence": entry_gate.get("regime_confidence"),
        "position_timing_status": "ATR_TIMEFRAME_POLICY_POSITION_TIMING_CONTRACT_COMPLETED",
        "position_timing_decision": "ATR_TIMING_READY_FOR_R60_5_R1_PORTFOLIO_RISK_RERUN_NO_RUNTIME",
        "cycle_seconds": cycle_seconds,
        "position_plan_count": len(plans),
        "approved_position_plan_count": len(approved_plans),
        "blocked_position_plan_count": len(blocked_plans),
        "top_approved_position_plan": approved_plans[0] if approved_plans else None,
        "btc_trend_position_plan": btc_plan,
        "position_plans": plans,
        "atr_policy_by_edge": ATR_POLICY_BY_EDGE,
        "minimum_age_seconds_by_edge": MINIMUM_AGE_SECONDS_BY_EDGE,
        "momentum_failure_uses_seconds": True,
        "partial_exit_update_requires_execution_confirmation": True,
        "position_timing_review_only": True,
        "portfolio_risk_executed": False,
        "paper_position_opening_allowed_now": False,
        "dashboard_compatible": True,
        "dashboard_rebuild_required": False,
        "next_step_allowed": "r60.5-r1_PORTFOLIO_RISK_MANAGER_RERUN_USING_R60_4_R2_AND_R60_6_R1",
        "blocker_summary": blockers,
        "r60_6_r1_passed": len(blockers) == 0 and len(plans) > 0,
        **governance_locks(),
    }
    return payload


def write_outputs(payload: Dict[str, object]) -> None:
    R60_ROOT.mkdir(parents=True, exist_ok=True)
    _write_json(ATR_TIMING_CONTRACT_JSON_PATH, payload)
    _write_json(SOURCE_OF_TRUTH_PATH, {
        "step_name": "r60.6-r1 Source of Truth",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "official_runtime_family": "r60_institutional_runner_v2",
        "official_runtime_status": "ATR_TIMEFRAME_POLICY_POSITION_TIMING_ONLY_NO_RUNTIME",
        "atr_timing_contract_path": str(ATR_TIMING_CONTRACT_JSON_PATH),
        "atr_timing_entry_plan_csv_path": str(ATR_TIMING_ENTRY_PLAN_CSV_PATH),
        "source_entry_gate_r2_path": str(ENTRY_GATE_R2_PATH),
        "source_position_contract_r60_6_path": str(POSITION_CONTRACT_R60_6_PATH),
        "next_implementation_step": "r60.5-r1 Portfolio Risk Manager rerun using r60.4-r2 and r60.6-r1",
        "approved_position_plan_count": payload.get("approved_position_plan_count"),
        "r60_6_r1_passed": payload.get("r60_6_r1_passed"),
        **governance_locks(),
    })

    with ATR_TIMING_ENTRY_PLAN_CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        fields = [
            "timestamp_utc", "symbol", "edge_type", "direction", "entry_approved_review_only",
            "position_plan_decision", "atr_policy_name", "effective_natr_percent",
            "initial_stop_distance_percent", "trail_arm_distance_percent", "trail_distance_percent",
            "tp1_distance_percent", "tp2_distance_percent", "cycle_seconds", "minimum_age_seconds",
            "minimum_age_cycles", "momentum_failure_uses_seconds",
            "partial_exit_update_requires_execution_confirmation", "position_plan_warnings",
            "paper_position_created", "paper_order_request_created", "real_order_submitted",
        ]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in payload.get("position_plans", []):
            writer.writerow({
                "timestamp_utc": payload.get("timestamp_utc"),
                "symbol": row.get("symbol"),
                "edge_type": row.get("edge_type"),
                "direction": row.get("direction"),
                "entry_approved_review_only": row.get("entry_approved_review_only"),
                "position_plan_decision": row.get("position_plan_decision"),
                "atr_policy_name": row.get("atr_policy_name"),
                "effective_natr_percent": row.get("effective_natr_percent"),
                "initial_stop_distance_percent": row.get("initial_stop_distance_percent"),
                "trail_arm_distance_percent": row.get("trail_arm_distance_percent"),
                "trail_distance_percent": row.get("trail_distance_percent"),
                "tp1_distance_percent": row.get("tp1_distance_percent"),
                "tp2_distance_percent": row.get("tp2_distance_percent"),
                "cycle_seconds": row.get("cycle_seconds"),
                "minimum_age_seconds": row.get("minimum_age_seconds"),
                "minimum_age_cycles": row.get("minimum_age_cycles"),
                "momentum_failure_uses_seconds": row.get("momentum_failure_uses_seconds"),
                "partial_exit_update_requires_execution_confirmation": row.get("partial_exit_update_requires_execution_confirmation"),
                "position_plan_warnings": "|".join(row.get("position_plan_warnings", [])),
                "paper_position_created": row.get("paper_position_created"),
                "paper_order_request_created": row.get("paper_order_request_created"),
                "real_order_submitted": row.get("real_order_submitted"),
            })

    hist_exists = ATR_TIMING_HISTORY_CSV_PATH.exists()
    with ATR_TIMING_HISTORY_CSV_PATH.open("a", encoding="utf-8", newline="") as f:
        fields = [
            "timestamp_utc", "resolved_regime", "cycle_seconds", "position_plan_count",
            "approved_position_plan_count", "blocked_position_plan_count", "top_approved_symbol",
            "top_approved_edge_type", "r60_6_r1_passed",
        ]
        writer = csv.DictWriter(f, fieldnames=fields)
        if not hist_exists:
            writer.writeheader()
        top = payload.get("top_approved_position_plan") or {}
        writer.writerow({
            "timestamp_utc": payload.get("timestamp_utc"),
            "resolved_regime": payload.get("resolved_regime"),
            "cycle_seconds": payload.get("cycle_seconds"),
            "position_plan_count": payload.get("position_plan_count"),
            "approved_position_plan_count": payload.get("approved_position_plan_count"),
            "blocked_position_plan_count": payload.get("blocked_position_plan_count"),
            "top_approved_symbol": top.get("symbol"),
            "top_approved_edge_type": top.get("edge_type"),
            "r60_6_r1_passed": payload.get("r60_6_r1_passed"),
        })


def run_atr_timing_contract(overwrite: bool = False, progress: bool = False, cycle_seconds: int = DEFAULT_CYCLE_SECONDS) -> Dict[str, object]:
    payload = build_atr_timing_contract(cycle_seconds=cycle_seconds)
    write_outputs(payload)
    if progress:
        print(f"r60.6-r1 resolved_regime={payload['resolved_regime']} approved_plans={payload['approved_position_plan_count']} blocked_plans={payload['blocked_position_plan_count']}")
        for row in payload.get("position_plans", []):
            print(f"r60.6-r1 {row['symbol']} {row['edge_type']} decision={row['position_plan_decision']} atr_policy={row['atr_policy_name']} stop_pct={row['initial_stop_distance_percent']} min_age_seconds={row['minimum_age_seconds']}", flush=True)
        print(f"r60.6-r1 next_step_allowed={payload['next_step_allowed']}")
    return payload


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--progress", action="store_true")
    p.add_argument("--cycle-seconds", type=int, default=DEFAULT_CYCLE_SECONDS)
    args = p.parse_args(argv)
    payload = run_atr_timing_contract(overwrite=args.overwrite, progress=args.progress, cycle_seconds=args.cycle_seconds)

    for key in [
        "position_timing_status",
        "position_timing_decision",
        "version",
        "source_r60_4_r2_entry_gate_loaded",
        "source_r60_4_r2_passed",
        "source_r60_6_position_contract_loaded",
        "source_r60_6_position_scenarios_loaded",
        "source_r60_6_passed",
        "resolved_regime",
        "regime_confidence",
        "cycle_seconds",
        "position_plan_count",
        "approved_position_plan_count",
        "blocked_position_plan_count",
        "momentum_failure_uses_seconds",
        "partial_exit_update_requires_execution_confirmation",
        "position_timing_review_only",
        "paper_position_opening_allowed_now",
        "portfolio_risk_executed",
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
        "r60_6_r1_passed",
        "next_step_allowed",
        "blocker_summary",
    ]:
        print(f"{key}={payload[key]}")
    return 0 if payload.get("r60_6_r1_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
