"""r57.26 Final Live Public Paper Observation Graduation Gate / No Real Orders.

Consumes r57.25 controlled live-public observation outputs and produces one
final graduation decision: extend public-paper observation, recalibrate, or hold.
It is review-only: no runtime, no network, no orders, no activation, and no
budget expansion unless strict evidence is met. This step intentionally closes
r57.19-r57.25 into a single final gate instead of spawning more micro-steps.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

VERSION = "0.45.7.57-r57.26"
STEP_NAME = "Final Live Public Paper Observation Graduation Gate / No Real Orders"

MEMORY_ROOT = Path("memory") / "auto_edge_discovery_engine_r56"
SOURCE_R57_25_DIR = MEMORY_ROOT / "r57_25_controlled_24h_live_public_price_observation"
OUTPUT_DIR = MEMORY_ROOT / "r57_26_final_live_public_paper_observation_graduation_gate"

SOURCE_R57_25_REPORT = SOURCE_R57_25_DIR / "r57_25_controlled_24h_live_public_price_observation_report.json"
SOURCE_R57_25_PORTFOLIO_TS = SOURCE_R57_25_DIR / "r57_25_portfolio_pnl_timeseries.csv"
SOURCE_R57_25_POSITION_TS = SOURCE_R57_25_DIR / "r57_25_position_pnl_timeseries.csv"
SOURCE_R57_25_SAFETY = SOURCE_R57_25_DIR / "r57_25_safety_boundary_review.csv"

REPORT_JSON = OUTPUT_DIR / "r57_26_final_live_public_paper_observation_graduation_gate_report.json"
PERFORMANCE_ATTRIBUTION_CSV = OUTPUT_DIR / "r57_26_performance_attribution.csv"
STABILITY_ATTRIBUTION_CSV = OUTPUT_DIR / "r57_26_stability_attribution.csv"
BUDGET_DECISION_JSON = OUTPUT_DIR / "r57_26_budget_decision.json"
FINAL_RUNTIME_PLAN_JSON = OUTPUT_DIR / "r57_26_final_runtime_plan.json"
SAFETY_REVIEW_CSV = OUTPUT_DIR / "r57_26_safety_boundary_review.csv"
DASHBOARD_STATUS_JSON = OUTPUT_DIR / "r57_26_dashboard_status.json"

MIN_PUBLIC_RESPONSE_COUNT = 1
MIN_OBSERVATION_CYCLES = 24
MIN_RETURN_FOR_SMALL_BUDGET_EXPANSION_PERCENT = 0.50
MIN_PNL_FOR_SMALL_BUDGET_EXPANSION_USD = 2.50
MAX_FETCH_FAILURE_COUNT_FOR_PASS = 0

DISALLOWED_TRUE_FLAGS = {
    "activation_allowed": False,
    "runtime_change_allowed": False,
    "order_creation_allowed": False,
    "paper_order_request_created": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "order_endpoint_used": False,
    "live_trading": False,
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, sort_keys=False)


def _read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _write_csv(path: Path, rows: List[Dict[str, Any]], fieldnames: Iterable[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    names = list(fieldnames)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=names)
        writer.writeheader()
        for row in rows:
            writer.writerow({name: row.get(name, "") for name in names})


def _float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        out = float(value)
        return out if math.isfinite(out) else default
    except (TypeError, ValueError):
        return default


def _bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "y"}
    return bool(value)


def _safety_passed(rows: List[Dict[str, str]]) -> bool:
    if not rows:
        return False
    return all(_bool(row.get("passed")) for row in rows)


def _series_stats(rows: List[Dict[str, str]]) -> Dict[str, Any]:
    pnl_values = [_float(row.get("total_public_price_pnl_usd"), 0.0) for row in rows]
    if not pnl_values:
        return {
            "cycle_count": 0,
            "min_total_pnl_usd": 0.0,
            "max_total_pnl_usd": 0.0,
            "final_total_pnl_usd": 0.0,
            "positive_cycle_count": 0,
            "negative_cycle_count": 0,
            "flat_cycle_count": 0,
            "positive_cycle_share_percent": 0.0,
            "pnl_range_usd": 0.0,
        }
    positive = sum(1 for v in pnl_values if v > 0)
    negative = sum(1 for v in pnl_values if v < 0)
    flat = len(pnl_values) - positive - negative
    return {
        "cycle_count": len(pnl_values),
        "min_total_pnl_usd": round(min(pnl_values), 6),
        "max_total_pnl_usd": round(max(pnl_values), 6),
        "final_total_pnl_usd": round(pnl_values[-1], 6),
        "positive_cycle_count": positive,
        "negative_cycle_count": negative,
        "flat_cycle_count": flat,
        "positive_cycle_share_percent": round((positive / len(pnl_values)) * 100.0, 6),
        "pnl_range_usd": round(max(pnl_values) - min(pnl_values), 6),
    }


def _position_final_attribution(position_rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    latest_by_position: Dict[str, Dict[str, str]] = {}
    for row in position_rows:
        pid = row.get("paper_position_id") or row.get("symbol") or "UNKNOWN"
        latest_by_position[pid] = row
    out: List[Dict[str, Any]] = []
    for pid, row in sorted(latest_by_position.items()):
        out.append({
            "paper_position_id": pid,
            "symbol": row.get("symbol", ""),
            "direction": row.get("direction", ""),
            "entry_price": row.get("entry_price", ""),
            "final_public_price": row.get("public_price", ""),
            "applied_budget_usd": row.get("applied_budget_usd", ""),
            "final_price_delta_percent": row.get("price_delta_percent", ""),
            "final_paper_pnl_usd": row.get("paper_pnl_usd", ""),
            "pnl_status": row.get("pnl_status", ""),
            "paper_order_request_created": row.get("paper_order_request_created", "False"),
            "real_order_request_created": row.get("real_order_request_created", "False"),
        })
    return out


def run_review(operator_id: str, overwrite: bool, progress: bool) -> Dict[str, Any]:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    source = _read_json(SOURCE_R57_25_REPORT)
    portfolio_rows = _read_csv(SOURCE_R57_25_PORTFOLIO_TS)
    position_rows = _read_csv(SOURCE_R57_25_POSITION_TS)
    safety_rows = _read_csv(SOURCE_R57_25_SAFETY)

    source_loaded = bool(source)
    source_passed = bool(source.get("r57_25_passed"))
    safety_ok = _safety_passed(safety_rows)

    cycle_count = int(_float(source.get("live_public_observation_cycle_count"), 0.0))
    successful_public_response_count = int(_float(source.get("successful_public_response_count"), 0.0))
    fetch_failure_count = int(_float(source.get("fetch_failure_count"), 0.0))
    final_pnl = _float(source.get("final_public_price_pnl_usd"), 0.0)
    final_return_pct = _float(source.get("final_return_on_allocated_percent"), 0.0)
    circuit_breaker_triggered = bool(source.get("circuit_breaker_triggered"))
    total_allocated = _float(source.get("total_allocated_budget_usd"), 0.0)

    stats = _series_stats(portfolio_rows)
    position_attr = _position_final_attribution(position_rows)

    observation_complete = cycle_count >= MIN_OBSERVATION_CYCLES
    public_data_complete = successful_public_response_count >= MIN_PUBLIC_RESPONSE_COUNT and fetch_failure_count <= MAX_FETCH_FAILURE_COUNT_FOR_PASS
    no_disallowed_runtime_flags = all(not bool(source.get(key)) for key in DISALLOWED_TRUE_FLAGS)
    final_pnl_positive = final_pnl > 0
    sufficient_for_budget_expansion = (
        final_pnl >= MIN_PNL_FOR_SMALL_BUDGET_EXPANSION_USD
        and final_return_pct >= MIN_RETURN_FOR_SMALL_BUDGET_EXPANSION_PERCENT
        and stats.get("positive_cycle_share_percent", 0.0) >= 90.0
        and not circuit_breaker_triggered
        and public_data_complete
        and safety_ok
    )

    budget_expansion_allowed_now = False
    if sufficient_for_budget_expansion:
        # Intentionally still blocked: this final gate can recommend, not publish runtime budget changes.
        recommended_budget_decision = "SMALL_PAPER_BUDGET_EXPANSION_ELIGIBLE_FOR_OPERATOR_REVIEW_ONLY"
    elif final_pnl_positive and observation_complete and public_data_complete:
        recommended_budget_decision = "EXTEND_OBSERVATION_72H_NO_BUDGET_EXPANSION"
    elif not public_data_complete or not safety_ok or not no_disallowed_runtime_flags:
        recommended_budget_decision = "REPAIR_REQUIRED_NO_EXPANSION"
    else:
        recommended_budget_decision = "HOLD_NO_EXPANSION_ENTRY_EXIT_REVIEW_REQUIRED"

    r57_26_passed = bool(source_loaded and source_passed and safety_ok and no_disallowed_runtime_flags and observation_complete and public_data_complete)
    if r57_26_passed and recommended_budget_decision == "EXTEND_OBSERVATION_72H_NO_BUDGET_EXPANSION":
        final_decision = "R57_26_FINAL_GATE_COMPLETED_EXTEND_72H_PUBLIC_PAPER_OBSERVATION_NO_BUDGET_EXPANSION"
        final_status = "FINAL_GATE_COMPLETED_EXTENSION_RECOMMENDED"
    elif r57_26_passed and recommended_budget_decision.startswith("SMALL_PAPER"):
        final_decision = "R57_26_FINAL_GATE_COMPLETED_OPERATOR_REVIEW_REQUIRED_NO_AUTO_EXPANSION"
        final_status = "FINAL_GATE_COMPLETED_OPERATOR_REVIEW_ONLY"
    elif r57_26_passed:
        final_decision = "R57_26_FINAL_GATE_COMPLETED_HOLD_NO_EXPANSION"
        final_status = "FINAL_GATE_COMPLETED_HOLD"
    else:
        final_decision = "R57_26_FINAL_GATE_HELD_REPAIR_REQUIRED_NO_EXPANSION"
        final_status = "FINAL_GATE_HELD_REPAIR_REQUIRED"

    blockers: List[str] = []
    if not source_loaded:
        blockers.append("SOURCE_R57_25_REPORT_MISSING")
    if not source_passed:
        blockers.append("SOURCE_R57_25_NOT_PASSED")
    if not safety_ok:
        blockers.append("SOURCE_R57_25_SAFETY_NOT_PASSED")
    if not no_disallowed_runtime_flags:
        blockers.append("DISALLOWED_RUNTIME_OR_ORDER_FLAG_PRESENT")
    if not observation_complete:
        blockers.append("OBSERVATION_CYCLE_COUNT_BELOW_GATE")
    if not public_data_complete:
        blockers.append("PUBLIC_DATA_FETCH_GATE_FAILED")

    performance_rows = [
        {"metric": "total_allocated_budget_usd", "value": total_allocated, "status": "INFO", "detail": "paper allocation only"},
        {"metric": "final_public_price_pnl_usd", "value": round(final_pnl, 6), "status": "POSITIVE" if final_pnl_positive else "NON_POSITIVE", "detail": "final paper PnL from r57.25"},
        {"metric": "final_return_on_allocated_percent", "value": round(final_return_pct, 6), "status": "BELOW_EXPANSION_GATE" if final_return_pct < MIN_RETURN_FOR_SMALL_BUDGET_EXPANSION_PERCENT else "AT_OR_ABOVE_GATE", "detail": f"gate={MIN_RETURN_FOR_SMALL_BUDGET_EXPANSION_PERCENT}%"},
        {"metric": "positive_cycle_share_percent", "value": stats["positive_cycle_share_percent"], "status": "INFO", "detail": "share of portfolio cycles with positive total PnL"},
        {"metric": "pnl_range_usd", "value": stats["pnl_range_usd"], "status": "INFO", "detail": "max-min observed portfolio paper PnL"},
    ]

    stability_rows = [
        {"check": "SOURCE_R57_25_PASSED", "passed": source_passed, "detail": str(SOURCE_R57_25_REPORT)},
        {"check": "OBSERVATION_CYCLES_COMPLETE", "passed": observation_complete, "detail": f"cycles={cycle_count}; gate={MIN_OBSERVATION_CYCLES}"},
        {"check": "PUBLIC_FETCHES_CLEAN", "passed": public_data_complete, "detail": f"successful={successful_public_response_count}; failures={fetch_failure_count}"},
        {"check": "CIRCUIT_BREAKER_NOT_TRIGGERED", "passed": not circuit_breaker_triggered, "detail": f"circuit_breaker_triggered={circuit_breaker_triggered}"},
        {"check": "BUDGET_EXPANSION_BLOCKED", "passed": not budget_expansion_allowed_now, "detail": "final gate cannot publish budget changes"},
    ]

    budget_decision = {
        "budget_decision_status": "R57_26_BUDGET_DECISION_CREATED",
        "version": VERSION,
        "recommended_budget_decision": recommended_budget_decision,
        "budget_expansion_allowed_now": budget_expansion_allowed_now,
        "automatic_budget_change_allowed": False,
        "reason": (
            "r57.25 is safe and positive, but final return is too small for expansion; continue public-paper observation without increasing budget."
            if recommended_budget_decision == "EXTEND_OBSERVATION_72H_NO_BUDGET_EXPANSION"
            else "final gate outcome computed from r57.25 evidence"
        ),
        "final_public_price_pnl_usd": round(final_pnl, 6),
        "final_return_on_allocated_percent": round(final_return_pct, 6),
        "minimum_return_for_expansion_percent": MIN_RETURN_FOR_SMALL_BUDGET_EXPANSION_PERCENT,
        "minimum_pnl_for_expansion_usd": MIN_PNL_FOR_SMALL_BUDGET_EXPANSION_USD,
    }

    runtime_plan = {
        "final_runtime_plan_status": "R57_26_FINAL_RUNTIME_PLAN_CREATED",
        "version": VERSION,
        "operator_id": operator_id,
        "plan_decision": recommended_budget_decision,
        "next_action": "RUN_72H_PUBLIC_PAPER_OBSERVATION_ONLY" if recommended_budget_decision == "EXTEND_OBSERVATION_72H_NO_BUDGET_EXPANSION" else "HOLD_AND_REVIEW",
        "runtime_change_allowed": False,
        "order_creation_allowed": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "live_trading": False,
        "network_allowed_in_future_plan": "public market data only with explicit flag",
        "notes": "This closes the 24h public-paper gate; no budget expansion or activation is approved.",
    }

    safety_review = [
        {"check": "SOURCE_R57_25_LOADED", "passed": source_loaded, "detail": str(SOURCE_R57_25_REPORT)},
        {"check": "SOURCE_R57_25_PASSED", "passed": source_passed, "detail": "r57_25_passed must be true"},
        {"check": "SOURCE_R57_25_SAFETY_PASSED", "passed": safety_ok, "detail": str(SOURCE_R57_25_SAFETY)},
        {"check": "REVIEW_ONLY_NO_RUNTIME_CHANGE", "passed": True, "detail": "r57.26 reads artifacts only"},
        {"check": "NO_ORDER_REQUESTS_CREATED", "passed": no_disallowed_runtime_flags, "detail": "order flags remain false"},
        {"check": "NO_PRIVATE_SIGNED_OR_ORDER_ENDPOINTS", "passed": no_disallowed_runtime_flags, "detail": "private/signed/order endpoints remain false"},
        {"check": "NO_REAL_ORDERS_OR_LIVE_TRADING", "passed": no_disallowed_runtime_flags, "detail": "real_order_submitted=False; live_trading=False"},
        {"check": "BUDGET_EXPANSION_BLOCKED", "passed": not budget_expansion_allowed_now, "detail": "no automatic budget expansion"},
    ]

    report = {
        "r57_26_status": "R57_26_FINAL_LIVE_PUBLIC_PAPER_OBSERVATION_GRADUATION_GATE_COMPLETED" if r57_26_passed else "R57_26_FINAL_LIVE_PUBLIC_PAPER_OBSERVATION_GRADUATION_GATE_HELD",
        "r57_26_decision": final_decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r57_25_report_loaded": source_loaded,
        "source_r57_25_passed": source_passed,
        "source_r57_25_safety_passed": safety_ok,
        "operator_id": operator_id,
        "selected_regime_v2": source.get("selected_regime_v2", ""),
        "selected_confidence_tier": source.get("selected_confidence_tier", ""),
        "observation_hours": source.get("observation_hours", 0.0),
        "live_public_observation_cycle_count": cycle_count,
        "successful_public_response_count": successful_public_response_count,
        "fetch_failure_count": fetch_failure_count,
        "total_allocated_budget_usd": total_allocated,
        "final_public_price_pnl_usd": round(final_pnl, 6),
        "final_return_on_allocated_percent": round(final_return_pct, 6),
        "min_total_pnl_usd": stats["min_total_pnl_usd"],
        "max_total_pnl_usd": stats["max_total_pnl_usd"],
        "positive_cycle_share_percent": stats["positive_cycle_share_percent"],
        "final_positive_position_count": source.get("final_positive_position_count", 0),
        "final_negative_position_count": source.get("final_negative_position_count", 0),
        "final_flat_position_count": source.get("final_flat_position_count", 0),
        "circuit_breaker_triggered": circuit_breaker_triggered,
        "recommended_budget_decision": recommended_budget_decision,
        "budget_expansion_allowed_now": budget_expansion_allowed_now,
        "activation_allowed": False,
        "runtime_change_allowed": False,
        "order_creation_allowed": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "live_trading": False,
        "network_used": False,
        "review_only": True,
        "final_gate_status": final_status,
        "r57_26_passed": r57_26_passed,
        "blocker_summary": blockers,
        "artifacts": {
            "performance_attribution_csv": str(PERFORMANCE_ATTRIBUTION_CSV),
            "stability_attribution_csv": str(STABILITY_ATTRIBUTION_CSV),
            "budget_decision_json": str(BUDGET_DECISION_JSON),
            "final_runtime_plan_json": str(FINAL_RUNTIME_PLAN_JSON),
            "safety_boundary_review_csv": str(SAFETY_REVIEW_CSV),
            "dashboard_status_json": str(DASHBOARD_STATUS_JSON),
        },
    }

    _write_csv(PERFORMANCE_ATTRIBUTION_CSV, performance_rows, ["metric", "value", "status", "detail"])
    _write_csv(STABILITY_ATTRIBUTION_CSV, stability_rows, ["check", "passed", "detail"])
    _write_json(BUDGET_DECISION_JSON, budget_decision)
    _write_json(FINAL_RUNTIME_PLAN_JSON, runtime_plan)
    _write_csv(SAFETY_REVIEW_CSV, safety_review, ["check", "passed", "detail"])
    _write_json(DASHBOARD_STATUS_JSON, {
        "dashboard_status": "R57_26_FINAL_GATE_DASHBOARD_STATUS_CREATED",
        "version": VERSION,
        "final_public_price_pnl_usd": round(final_pnl, 6),
        "final_return_on_allocated_percent": round(final_return_pct, 6),
        "recommended_budget_decision": recommended_budget_decision,
        "budget_expansion_allowed_now": budget_expansion_allowed_now,
        "activation_allowed": False,
        "live_trading": False,
    })
    _write_json(REPORT_JSON, report)

    if progress:
        for key in [
            "r57_26_status", "r57_26_decision", "version", "source_r57_25_passed",
            "source_r57_25_safety_passed", "live_public_observation_cycle_count",
            "successful_public_response_count", "fetch_failure_count", "final_public_price_pnl_usd",
            "final_return_on_allocated_percent", "recommended_budget_decision",
            "budget_expansion_allowed_now", "activation_allowed", "paper_order_request_created",
            "real_order_request_created", "real_order_submitted", "live_trading", "r57_26_passed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")

    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--operator-id", default="LOCAL_OPERATOR")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    report = run_review(operator_id=args.operator_id, overwrite=args.overwrite, progress=args.progress)
    return 0 if report.get("r57_26_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
