
from __future__ import annotations

"""
r60.5-r1 — Portfolio Risk Manager Rerun Using r60.4-r2 + r60.6-r1

No Runtime / No Orders

Purpose:
- Rerun portfolio risk using the corrected r60.4-r2 entry gate and r60.6-r1 ATR timing contract.
- Allocate review-only risk only to entries approved by r60.4-r2 and position plans ready in r60.6-r1.
- Use ATR stop distance from r60.6-r1 to estimate risk heat.
- Enforce max portfolio heat, max symbol exposure, and correlation basket guard.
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

VERSION = "0.45.7.60-r60.5-r1"
STEP_NAME = "Portfolio Risk Manager Rerun Using r60.4-r2 + r60.6-r1"

R60_ROOT = Path("memory/institutional_runner_v2")
ENTRY_GATE_R2_PATH = R60_ROOT / "r60_4_r2_entry_gate_latest.json"
ATR_TIMING_CONTRACT_PATH = R60_ROOT / "r60_6_r1_atr_timing_contract_latest.json"

PORTFOLIO_RISK_R1_JSON_PATH = R60_ROOT / "r60_5_r1_portfolio_risk_latest.json"
PORTFOLIO_RISK_R1_CSV_PATH = R60_ROOT / "r60_5_r1_portfolio_risk_latest.csv"
PORTFOLIO_RISK_R1_HISTORY_CSV_PATH = R60_ROOT / "r60_5_r1_portfolio_risk_history.csv"
SOURCE_OF_TRUTH_PATH = R60_ROOT / "r60_5_r1_source_of_truth.json"

REFERENCE_ACCOUNT_SIZE_USD = 500.0
MAX_OPEN_POSITIONS = 2
MAX_CORRELATED_LONG_POSITIONS = 1
MAX_SYMBOL_EXPOSURE_FRACTION = 0.35
MAX_PORTFOLIO_HEAT_FRACTION = 0.015
MAX_SOFT_WARNING_HEAT_FRACTION = 0.010

REGIME_EDGE_BUDGET_FRACTION = {
    "EXTREME_BULL": {
        "TREND_BULL_LONG": 0.35,
        "VOLATILITY_PULLBACK": 0.20,
        "FUNDING_SHORT": 0.00,
    },
    "BULL": {
        "TREND_BULL_LONG": 0.30,
        "VOLATILITY_PULLBACK": 0.20,
        "FUNDING_SHORT": 0.05,
    },
    "SIDEWAYS": {
        "TREND_BULL_LONG": 0.00,
        "VOLATILITY_PULLBACK": 0.10,
        "FUNDING_SHORT": 0.20,
    },
    "HIGH_VOLATILITY": {
        "TREND_BULL_LONG": 0.10,
        "VOLATILITY_PULLBACK": 0.10,
        "FUNDING_SHORT": 0.10,
    },
    "BEAR": {
        "TREND_BULL_LONG": 0.00,
        "VOLATILITY_PULLBACK": 0.00,
        "FUNDING_SHORT": 0.25,
    },
    "EXTREME_BEAR": {
        "TREND_BULL_LONG": 0.00,
        "VOLATILITY_PULLBACK": 0.00,
        "FUNDING_SHORT": 0.20,
    },
}

CORRELATION_GROUPS = {
    "MAJOR_CRYPTO_BETA_LONG": {"BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT"},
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


def entry_key(row: dict) -> tuple:
    return (row.get("symbol"), row.get("edge_type"), row.get("direction"))


def position_plan_map(contract: dict) -> Dict[tuple, dict]:
    out = {}
    for plan in contract.get("position_plans", []):
        out[(plan.get("symbol"), plan.get("edge_type"), plan.get("direction"))] = plan
    return out


def edge_budget_fraction(regime: str, edge_type: str) -> float:
    return _f(REGIME_EDGE_BUDGET_FRACTION.get(regime, {}).get(edge_type), 0.0)


def correlation_bucket(symbol: str, direction: str) -> str:
    if direction == "LONG" and symbol in CORRELATION_GROUPS["MAJOR_CRYPTO_BETA_LONG"]:
        return "MAJOR_CRYPTO_BETA_LONG"
    return f"{symbol}_{direction}_ISOLATED"


def proposed_allocation_fraction(entry: dict, plan: dict, regime: str) -> float:
    edge_budget = edge_budget_fraction(regime, entry.get("edge_type"))
    if edge_budget <= 0:
        return 0.0

    signal_score = _f(entry.get("signal_score"), 0.0)
    gate_score = _f(entry.get("entry_gate_score"), 0.0)
    quality = max(0.0, min(1.0, 0.60 * (gate_score / 100.0) + 0.40 * (signal_score / 10.0)))

    # reduce exposure when entry is approved but still has soft warnings
    soft_count = len(entry.get("entry_soft_block_codes", []) or [])
    warning_discount = max(0.55, 1.0 - soft_count * 0.15)

    stop_distance_pct = _f(plan.get("initial_stop_distance_percent"), 1.0)
    stop_risk_discount = 1.0
    if stop_distance_pct > 1.0:
        stop_risk_discount = 0.80
    if stop_distance_pct > 1.5:
        stop_risk_discount = 0.65

    raw = edge_budget * 0.30 * quality * warning_discount * stop_risk_discount
    return round(min(raw, MAX_SYMBOL_EXPOSURE_FRACTION), 8)


def risk_heat_fraction(allocation_fraction: float, plan: dict) -> float:
    stop_distance_fraction = _f(plan.get("initial_stop_distance_percent"), 1.0) / 100.0
    return round(allocation_fraction * stop_distance_fraction, 10)


def evaluate_portfolio(entry_gate: dict, atr_contract: dict) -> List[Dict[str, object]]:
    regime = entry_gate.get("resolved_regime", atr_contract.get("resolved_regime", "UNKNOWN"))
    plans = position_plan_map(atr_contract)
    candidates = [r for r in entry_gate.get("entry_gate_results", []) if r.get("entry_approved_review_only") is True]
    candidates = sorted(candidates, key=lambda r: (_f(r.get("entry_gate_score")), _f(r.get("signal_score"))), reverse=True)

    accepted: List[Dict[str, object]] = []
    results: List[Dict[str, object]] = []
    used_heat = 0.0
    bucket_counts: Dict[str, int] = {}
    edge_used: Dict[str, float] = {}

    for row in candidates:
        plan = plans.get(entry_key(row), {})
        hard_blocks: List[str] = []
        pass_codes: List[str] = []
        symbol = row.get("symbol")
        edge_type = row.get("edge_type")
        direction = row.get("direction")
        bucket = correlation_bucket(symbol, direction)

        if not plan:
            hard_blocks.append("ATR_TIMING_POSITION_PLAN_MISSING")
        elif plan.get("position_plan_decision") != "POSITION_PLAN_READY_REVIEW_ONLY":
            hard_blocks.append("ATR_TIMING_POSITION_PLAN_NOT_READY")
        else:
            pass_codes.append("ATR_TIMING_POSITION_PLAN_READY")

        alloc = proposed_allocation_fraction(row, plan, regime) if not hard_blocks else 0.0
        heat = risk_heat_fraction(alloc, plan) if not hard_blocks else 0.0
        edge_budget = edge_budget_fraction(regime, edge_type)

        if alloc <= 0:
            hard_blocks.append("REGIME_EDGE_BUDGET_ZERO_OR_ALLOCATION_ZERO")
        else:
            pass_codes.append("REGIME_EDGE_BUDGET_AVAILABLE")

        if alloc > MAX_SYMBOL_EXPOSURE_FRACTION:
            hard_blocks.append("SYMBOL_EXPOSURE_LIMIT_EXCEEDED")
        else:
            pass_codes.append("SYMBOL_EXPOSURE_LIMIT_PASSED")

        if len(accepted) >= MAX_OPEN_POSITIONS:
            hard_blocks.append("MAX_OPEN_POSITIONS_LIMIT_REACHED")
        else:
            pass_codes.append("MAX_OPEN_POSITIONS_PASSED")

        max_heat = MAX_SOFT_WARNING_HEAT_FRACTION if row.get("entry_soft_block_codes") else MAX_PORTFOLIO_HEAT_FRACTION
        if used_heat + heat > max_heat:
            hard_blocks.append("PORTFOLIO_HEAT_LIMIT_EXCEEDED")
        else:
            pass_codes.append("PORTFOLIO_HEAT_LIMIT_PASSED")

        if edge_used.get(edge_type, 0.0) + alloc > edge_budget:
            hard_blocks.append("EDGE_BUDGET_LIMIT_EXCEEDED")
        else:
            pass_codes.append("EDGE_BUDGET_LIMIT_PASSED")

        if bucket == "MAJOR_CRYPTO_BETA_LONG" and bucket_counts.get(bucket, 0) >= MAX_CORRELATED_LONG_POSITIONS:
            hard_blocks.append("CORRELATED_LONG_BASKET_LIMIT_EXCEEDED")
        else:
            pass_codes.append("CORRELATION_BUCKET_LIMIT_PASSED")

        approved = len(hard_blocks) == 0
        out = {
            "symbol": symbol,
            "edge_type": edge_type,
            "direction": direction,
            "entry_gate_score": row.get("entry_gate_score"),
            "signal_score": row.get("signal_score"),
            "signal_tier": row.get("signal_tier"),
            "entry_soft_block_codes": row.get("entry_soft_block_codes", []),
            "atr_policy_name": plan.get("atr_policy_name"),
            "effective_natr_percent": plan.get("effective_natr_percent"),
            "initial_stop_distance_percent": plan.get("initial_stop_distance_percent"),
            "minimum_age_seconds": plan.get("minimum_age_seconds"),
            "minimum_age_cycles": plan.get("minimum_age_cycles"),
            "correlation_bucket": bucket,
            "portfolio_approved_review_only": approved,
            "portfolio_decision": "PORTFOLIO_APPROVED_REVIEW_ONLY" if approved else "PORTFOLIO_BLOCKED_REVIEW_ONLY",
            "portfolio_pass_codes": pass_codes,
            "portfolio_hard_block_codes": hard_blocks,
            "proposed_allocation_fraction": alloc if approved else 0.0,
            "proposed_allocation_usd": round(alloc * REFERENCE_ACCOUNT_SIZE_USD, 6) if approved else 0.0,
            "estimated_risk_heat_fraction": heat if approved else 0.0,
            "estimated_risk_heat_usd": round(heat * REFERENCE_ACCOUNT_SIZE_USD, 6) if approved else 0.0,
            "reference_account_size_usd": REFERENCE_ACCOUNT_SIZE_USD,
            "paper_position_created": False,
            "paper_order_request_created": False,
            "real_order_submitted": False,
            "live_trading": False,
        }
        results.append(out)

        if approved:
            accepted.append(out)
            used_heat += heat
            bucket_counts[bucket] = bucket_counts.get(bucket, 0) + 1
            edge_used[edge_type] = edge_used.get(edge_type, 0.0) + alloc

    return results


def build_portfolio_risk_r1() -> Dict[str, object]:
    entry_gate = _read_json(ENTRY_GATE_R2_PATH)
    atr_contract = _read_json(ATR_TIMING_CONTRACT_PATH)

    blockers: List[str] = []
    if not entry_gate:
        blockers.append("SOURCE_R60_4_R2_ENTRY_GATE_MISSING")
    if not entry_gate.get("r60_4_r2_passed"):
        blockers.append("SOURCE_R60_4_R2_NOT_PASSED")
    if not atr_contract:
        blockers.append("SOURCE_R60_6_R1_ATR_TIMING_CONTRACT_MISSING")
    if not atr_contract.get("r60_6_r1_passed"):
        blockers.append("SOURCE_R60_6_R1_NOT_PASSED")

    portfolio_results: List[Dict[str, object]] = []
    if not blockers:
        portfolio_results = evaluate_portfolio(entry_gate, atr_contract)

    approved = [r for r in portfolio_results if r.get("portfolio_approved_review_only")]
    blocked = [r for r in portfolio_results if not r.get("portfolio_approved_review_only")]
    total_allocation_fraction = sum(_f(r.get("proposed_allocation_fraction")) for r in approved)
    total_allocation_usd = sum(_f(r.get("proposed_allocation_usd")) for r in approved)
    total_heat = sum(_f(r.get("estimated_risk_heat_fraction")) for r in approved)
    total_heat_usd = sum(_f(r.get("estimated_risk_heat_usd")) for r in approved)

    payload = {
        "step_name": STEP_NAME,
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "source_r60_4_r2_entry_gate_loaded": bool(entry_gate),
        "source_r60_4_r2_passed": bool(entry_gate.get("r60_4_r2_passed")),
        "source_r60_6_r1_atr_timing_loaded": bool(atr_contract),
        "source_r60_6_r1_passed": bool(atr_contract.get("r60_6_r1_passed")),
        "resolved_regime": entry_gate.get("resolved_regime", atr_contract.get("resolved_regime", "UNKNOWN")),
        "regime_confidence": entry_gate.get("regime_confidence", atr_contract.get("regime_confidence")),
        "portfolio_risk_status": "PORTFOLIO_RISK_MANAGER_R1_RERUN_COMPLETED",
        "portfolio_risk_decision": "PORTFOLIO_RISK_R1_READY_FOR_R60_7_R1_DRY_CYCLE_RERUN_NO_RUNTIME",
        "entry_approved_review_only_count": entry_gate.get("entry_approved_review_only_count", 0),
        "approved_position_plan_count": atr_contract.get("approved_position_plan_count", 0),
        "portfolio_candidate_count": len(portfolio_results),
        "portfolio_approved_review_only_count": len(approved),
        "portfolio_blocked_review_only_count": len(blocked),
        "top_portfolio_candidate": approved[0] if approved else None,
        "portfolio_results": portfolio_results,
        "reference_account_size_usd": REFERENCE_ACCOUNT_SIZE_USD,
        "max_open_positions": MAX_OPEN_POSITIONS,
        "max_correlated_long_positions": MAX_CORRELATED_LONG_POSITIONS,
        "max_symbol_exposure_fraction": MAX_SYMBOL_EXPOSURE_FRACTION,
        "max_portfolio_heat_fraction": MAX_PORTFOLIO_HEAT_FRACTION,
        "max_soft_warning_heat_fraction": MAX_SOFT_WARNING_HEAT_FRACTION,
        "regime_edge_budget_fraction": REGIME_EDGE_BUDGET_FRACTION.get(entry_gate.get("resolved_regime", "UNKNOWN"), {}),
        "total_proposed_allocation_fraction": round(total_allocation_fraction, 8),
        "total_proposed_allocation_usd": round(total_allocation_usd, 6),
        "total_estimated_risk_heat_fraction": round(total_heat, 10),
        "total_estimated_risk_heat_usd": round(total_heat_usd, 6),
        "atr_timing_integrated": True,
        "entry_r60_4_r2_integrated": True,
        "portfolio_risk_review_only": True,
        "position_manager_executed": False,
        "dashboard_compatible": True,
        "dashboard_rebuild_required": False,
        "next_step_allowed": "r60.7-r1_DRY_CYCLE_RERUN_USING_R60_4_R2_R60_5_R1_R60_6_R1",
        "blocker_summary": blockers,
        "r60_5_r1_passed": len(blockers) == 0,
        **governance_locks(),
    }
    return payload


def write_outputs(payload: Dict[str, object]) -> None:
    R60_ROOT.mkdir(parents=True, exist_ok=True)
    _write_json(PORTFOLIO_RISK_R1_JSON_PATH, payload)
    _write_json(SOURCE_OF_TRUTH_PATH, {
        "step_name": "r60.5-r1 Source of Truth",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "official_runtime_family": "r60_institutional_runner_v2",
        "official_runtime_status": "PORTFOLIO_RISK_R1_LAYER_ONLY_NO_RUNTIME",
        "portfolio_risk_r1_path": str(PORTFOLIO_RISK_R1_JSON_PATH),
        "portfolio_risk_r1_csv_path": str(PORTFOLIO_RISK_R1_CSV_PATH),
        "source_entry_gate_r2_path": str(ENTRY_GATE_R2_PATH),
        "source_atr_timing_contract_path": str(ATR_TIMING_CONTRACT_PATH),
        "next_implementation_step": "r60.7-r1 Dry Cycle rerun using r60.4-r2 + r60.5-r1 + r60.6-r1",
        "portfolio_approved_review_only_count": payload.get("portfolio_approved_review_only_count"),
        "total_proposed_allocation_usd": payload.get("total_proposed_allocation_usd"),
        "total_estimated_risk_heat_usd": payload.get("total_estimated_risk_heat_usd"),
        "r60_5_r1_passed": payload.get("r60_5_r1_passed"),
        **governance_locks(),
    })

    fields = [
        "timestamp_utc", "symbol", "edge_type", "direction", "entry_gate_score", "signal_score", "signal_tier",
        "atr_policy_name", "effective_natr_percent", "initial_stop_distance_percent",
        "minimum_age_seconds", "minimum_age_cycles", "correlation_bucket",
        "portfolio_decision", "portfolio_approved_review_only", "portfolio_pass_codes", "portfolio_hard_block_codes",
        "proposed_allocation_fraction", "proposed_allocation_usd", "estimated_risk_heat_fraction", "estimated_risk_heat_usd",
        "paper_position_created", "paper_order_request_created", "real_order_submitted"
    ]
    with PORTFOLIO_RISK_R1_CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in payload.get("portfolio_results", []):
            writer.writerow({
                "timestamp_utc": payload.get("timestamp_utc"),
                "symbol": row.get("symbol"),
                "edge_type": row.get("edge_type"),
                "direction": row.get("direction"),
                "entry_gate_score": row.get("entry_gate_score"),
                "signal_score": row.get("signal_score"),
                "signal_tier": row.get("signal_tier"),
                "atr_policy_name": row.get("atr_policy_name"),
                "effective_natr_percent": row.get("effective_natr_percent"),
                "initial_stop_distance_percent": row.get("initial_stop_distance_percent"),
                "minimum_age_seconds": row.get("minimum_age_seconds"),
                "minimum_age_cycles": row.get("minimum_age_cycles"),
                "correlation_bucket": row.get("correlation_bucket"),
                "portfolio_decision": row.get("portfolio_decision"),
                "portfolio_approved_review_only": row.get("portfolio_approved_review_only"),
                "portfolio_pass_codes": "|".join(row.get("portfolio_pass_codes", [])),
                "portfolio_hard_block_codes": "|".join(row.get("portfolio_hard_block_codes", [])),
                "proposed_allocation_fraction": row.get("proposed_allocation_fraction"),
                "proposed_allocation_usd": row.get("proposed_allocation_usd"),
                "estimated_risk_heat_fraction": row.get("estimated_risk_heat_fraction"),
                "estimated_risk_heat_usd": row.get("estimated_risk_heat_usd"),
                "paper_position_created": row.get("paper_position_created"),
                "paper_order_request_created": row.get("paper_order_request_created"),
                "real_order_submitted": row.get("real_order_submitted"),
            })

    hist_exists = PORTFOLIO_RISK_R1_HISTORY_CSV_PATH.exists()
    with PORTFOLIO_RISK_R1_HISTORY_CSV_PATH.open("a", encoding="utf-8", newline="") as f:
        fields = [
            "timestamp_utc", "resolved_regime", "entry_approved_review_only_count",
            "approved_position_plan_count", "portfolio_approved_review_only_count",
            "total_proposed_allocation_usd", "total_estimated_risk_heat_usd",
            "top_portfolio_symbol", "top_portfolio_edge_type", "r60_5_r1_passed"
        ]
        writer = csv.DictWriter(f, fieldnames=fields)
        if not hist_exists:
            writer.writeheader()
        top = payload.get("top_portfolio_candidate") or {}
        writer.writerow({
            "timestamp_utc": payload.get("timestamp_utc"),
            "resolved_regime": payload.get("resolved_regime"),
            "entry_approved_review_only_count": payload.get("entry_approved_review_only_count"),
            "approved_position_plan_count": payload.get("approved_position_plan_count"),
            "portfolio_approved_review_only_count": payload.get("portfolio_approved_review_only_count"),
            "total_proposed_allocation_usd": payload.get("total_proposed_allocation_usd"),
            "total_estimated_risk_heat_usd": payload.get("total_estimated_risk_heat_usd"),
            "top_portfolio_symbol": top.get("symbol"),
            "top_portfolio_edge_type": top.get("edge_type"),
            "r60_5_r1_passed": payload.get("r60_5_r1_passed"),
        })


def run_portfolio_risk_r1(overwrite: bool = False, progress: bool = False) -> Dict[str, object]:
    payload = build_portfolio_risk_r1()
    write_outputs(payload)
    if progress:
        print(f"r60.5-r1 resolved_regime={payload['resolved_regime']} portfolio_approved={payload['portfolio_approved_review_only_count']} allocation_usd={payload['total_proposed_allocation_usd']} heat_usd={payload['total_estimated_risk_heat_usd']}")
        for row in payload.get("portfolio_results", []):
            print(f"r60.5-r1 {row['symbol']} {row['edge_type']} decision={row['portfolio_decision']} alloc_usd={row['proposed_allocation_usd']} heat_usd={row['estimated_risk_heat_usd']} blocks={row['portfolio_hard_block_codes']}", flush=True)
        print(f"r60.5-r1 next_step_allowed={payload['next_step_allowed']}")
    return payload


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--progress", action="store_true")
    args = p.parse_args(argv)
    payload = run_portfolio_risk_r1(overwrite=args.overwrite, progress=args.progress)

    for key in [
        "portfolio_risk_status",
        "portfolio_risk_decision",
        "version",
        "source_r60_4_r2_entry_gate_loaded",
        "source_r60_4_r2_passed",
        "source_r60_6_r1_atr_timing_loaded",
        "source_r60_6_r1_passed",
        "resolved_regime",
        "regime_confidence",
        "entry_approved_review_only_count",
        "approved_position_plan_count",
        "portfolio_candidate_count",
        "portfolio_approved_review_only_count",
        "portfolio_blocked_review_only_count",
        "total_proposed_allocation_usd",
        "total_estimated_risk_heat_usd",
        "atr_timing_integrated",
        "entry_r60_4_r2_integrated",
        "portfolio_risk_review_only",
        "position_manager_executed",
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
        "r60_5_r1_passed",
        "next_step_allowed",
        "blocker_summary",
    ]:
        print(f"{key}={payload[key]}")
    return 0 if payload.get("r60_5_r1_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
