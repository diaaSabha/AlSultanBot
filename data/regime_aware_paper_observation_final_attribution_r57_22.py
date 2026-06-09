from __future__ import annotations

import argparse
import csv
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

VERSION = "0.45.7.57-r57.22"
STEP_NAME = "24H Regime-Aware Paper Observation Final Attribution / No Real Orders"
MEMORY_ROOT = Path("memory") / "auto_edge_discovery_engine_r56"
OUTPUT_DIR_NAME = "r57_22_24h_regime_aware_paper_observation_final_attribution"
OUTPUT_DIR = MEMORY_ROOT / OUTPUT_DIR_NAME

SOURCE_R57_21_DIR = MEMORY_ROOT / "r57_21_controlled_regime_aware_24h_paper_observation_lifecycle_review"
SOURCE_R57_21_REPORT = SOURCE_R57_21_DIR / "r57_21_controlled_regime_aware_24h_paper_observation_lifecycle_review_report.json"
SOURCE_R57_21_FINAL_REVIEW = SOURCE_R57_21_DIR / "r57_21_final_review.json"
SOURCE_R57_21_INTERIM_REVIEW = SOURCE_R57_21_DIR / "r57_21_interim_review.json"
SOURCE_R57_21_PNL_TIMESERIES = SOURCE_R57_21_DIR / "r57_21_pnl_timeseries.csv"
SOURCE_R57_21_OPEN_POSITIONS = SOURCE_R57_21_DIR / "r57_21_open_position_state.csv"
SOURCE_R57_21_SAFETY = SOURCE_R57_21_DIR / "r57_21_safety_boundary_review.csv"

REPORT_FILE = OUTPUT_DIR / "r57_22_24h_regime_aware_paper_observation_final_attribution_report.json"
POSITION_ATTRIBUTION_CSV = OUTPUT_DIR / "r57_22_position_attribution.csv"
REGIME_ATTRIBUTION_CSV = OUTPUT_DIR / "r57_22_regime_attribution.csv"
RISK_ATTRIBUTION_CSV = OUTPUT_DIR / "r57_22_risk_attribution.csv"
PERFORMANCE_SUMMARY_JSON = OUTPUT_DIR / "r57_22_performance_summary.json"
NEXT_STEP_RECOMMENDATION_JSON = OUTPUT_DIR / "r57_22_next_step_recommendation.json"
SAFETY_BOUNDARY_REVIEW_CSV = OUTPUT_DIR / "r57_22_safety_boundary_review.csv"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    return data if isinstance(data, dict) else {}


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)


def _read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _write_csv(path: Path, rows: List[Dict[str, Any]], fieldnames: List[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({name: row.get(name, "") for name in fieldnames})


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        if value in (None, ""):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _to_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def _position_attribution(open_positions: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    total_pnl = sum(_to_float(row.get("paper_unrealized_pnl_usd")) for row in open_positions)
    for row in open_positions:
        pnl = _to_float(row.get("paper_unrealized_pnl_usd"))
        share = (pnl / total_pnl * 100.0) if total_pnl else 0.0
        rows.append(
            {
                "paper_position_id": row.get("paper_position_id", ""),
                "symbol": row.get("symbol", ""),
                "direction": row.get("direction", ""),
                "regime_v2": row.get("regime_v2", ""),
                "confidence_tier": row.get("confidence_tier", ""),
                "applied_budget_usd": _to_float(row.get("applied_budget_usd")),
                "paper_unrealized_pnl_usd": pnl,
                "pnl_contribution_percent": round(share, 6),
                "position_state": row.get("position_state", ""),
                "paper_order_request_created": _to_bool(row.get("paper_order_request_created")),
                "real_order_request_created": _to_bool(row.get("real_order_request_created")),
            }
        )
    return rows


def _pnl_stability(pnl_rows: List[Dict[str, str]]) -> Dict[str, Any]:
    values = [_to_float(row.get("total_unrealized_pnl_usd")) for row in pnl_rows]
    if not values:
        return {"pnl_series_loaded": False, "min_unrealized_pnl_usd": 0.0, "max_unrealized_pnl_usd": 0.0, "ending_unrealized_pnl_usd": 0.0, "pnl_series_flat": True}
    minimum = min(values)
    maximum = max(values)
    ending = values[-1]
    unique_count = len({round(v, 8) for v in values})
    return {
        "pnl_series_loaded": True,
        "pnl_point_count": len(values),
        "min_unrealized_pnl_usd": minimum,
        "max_unrealized_pnl_usd": maximum,
        "ending_unrealized_pnl_usd": ending,
        "pnl_range_usd": maximum - minimum,
        "pnl_series_unique_value_count": unique_count,
        "pnl_series_flat": unique_count <= 1,
    }


def _safety_rows(report: Dict[str, Any], safety21: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    source_safety_passed = all(_to_bool(row.get("passed")) for row in safety21) if safety21 else False
    return [
        {"check": "SOURCE_R57_21_LOADED", "passed": bool(report), "detail": str(SOURCE_R57_21_REPORT)},
        {"check": "SOURCE_R57_21_PASSED", "passed": bool(report.get("r57_21_passed")), "detail": "r57_21_passed must be true"},
        {"check": "SOURCE_R57_21_SAFETY_PASSED", "passed": source_safety_passed, "detail": "all r57.21 safety rows must pass"},
        {"check": "FINAL_ATTRIBUTION_REVIEW_ONLY", "passed": True, "detail": "no runtime loop and no position mutation"},
        {"check": "NO_ORDER_REQUESTS_CREATED", "passed": not bool(report.get("paper_order_request_created")) and not bool(report.get("real_order_request_created")), "detail": "paper/real order flags remain false"},
        {"check": "NO_PRIVATE_SIGNED_OR_ORDER_ENDPOINTS", "passed": not bool(report.get("private_endpoint_used")) and not bool(report.get("signed_request_used")) and not bool(report.get("order_endpoint_used")), "detail": "no private, signed, or order endpoint"},
        {"check": "NO_REAL_ORDERS_OR_LIVE_TRADING", "passed": not bool(report.get("real_order_submitted")) and not bool(report.get("live_trading")), "detail": "real_order_submitted=False; live_trading=False"},
    ]


def run(output_dir: Path = OUTPUT_DIR, overwrite: bool = False, operator_id: str = "LOCAL_OPERATOR") -> Dict[str, Any]:
    if overwrite and output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    source_report = _read_json(SOURCE_R57_21_REPORT)
    source_final = _read_json(SOURCE_R57_21_FINAL_REVIEW)
    source_interim = _read_json(SOURCE_R57_21_INTERIM_REVIEW)
    pnl_rows = _read_csv(SOURCE_R57_21_PNL_TIMESERIES)
    open_positions = _read_csv(SOURCE_R57_21_OPEN_POSITIONS)
    safety21 = _read_csv(SOURCE_R57_21_SAFETY)

    source_loaded = bool(source_report)
    source_passed = bool(source_report.get("r57_21_passed"))
    source_safety_passed = all(_to_bool(row.get("passed")) for row in safety21) if safety21 else False
    position_rows = _position_attribution(open_positions)
    stability = _pnl_stability(pnl_rows)

    total_unrealized = _to_float(source_report.get("total_unrealized_pnl_usd", source_final.get("total_unrealized_pnl_usd", 0.0)))
    total_allocated = _to_float(source_report.get("total_allocated_budget_usd", 0.0))
    return_on_allocated_percent = (total_unrealized / total_allocated * 100.0) if total_allocated else 0.0
    open_count = int(_to_float(source_report.get("open_paper_position_count", len(open_positions))))
    closed_count = int(_to_float(source_report.get("closed_paper_position_count", 0)))
    positive_count = int(_to_float(source_report.get("positive_position_count", 0)))
    negative_count = int(_to_float(source_report.get("negative_position_count", 0)))
    flat_count = int(_to_float(source_report.get("flat_position_count", 0)))
    hwm = _to_float(source_report.get("session_hwm_usd", 0.0))
    drawdown = _to_float(source_report.get("drawdown_from_hwm_usd", 0.0))
    hwm_multiplier = _to_float(source_report.get("hwm_risk_budget_multiplier", 1.0), 1.0)

    regime = str(source_report.get("selected_regime_v2", "UNKNOWN"))
    confidence = str(source_report.get("selected_confidence_tier", "UNKNOWN"))

    regime_rows = [
        {
            "regime_v2": regime,
            "confidence_tier": confidence,
            "open_position_count": open_count,
            "closed_position_count": closed_count,
            "total_allocated_budget_usd": total_allocated,
            "total_unrealized_pnl_usd": total_unrealized,
            "return_on_allocated_percent": round(return_on_allocated_percent, 6),
            "short_budget_usd": _to_float(source_report.get("selected_short_budget_usd", 0.0)),
            "long_budget_usd": _to_float(source_report.get("selected_long_budget_usd", total_allocated)),
            "extreme_bull_short_block_effective": regime == "EXTREME_BULL" and _to_float(source_report.get("selected_short_budget_usd", 0.0)) == 0.0,
            "attribution_note": "positive low-tier long-only observation; flat deterministic price path limits live inference",
        }
    ]

    risk_rows = [
        {
            "risk_component": "HWM_PROFIT_LOCKING",
            "observed_value": hwm,
            "status": "MONITORED_NOT_ACTIVE" if not bool(source_report.get("profit_locking_hwm_active")) else "ACTIVE",
            "detail": f"session_hwm_usd={hwm}; drawdown_from_hwm_usd={drawdown}; risk_budget_multiplier={hwm_multiplier}",
        },
        {
            "risk_component": "CIRCUIT_BREAKER",
            "observed_value": bool(source_report.get("circuit_breaker_triggered")),
            "status": "NOT_TRIGGERED" if not bool(source_report.get("circuit_breaker_triggered")) else "TRIGGERED",
            "detail": "regime-aware circuit breaker monitored during 24h lifecycle",
        },
        {
            "risk_component": "POSITION_STATE",
            "observed_value": open_count,
            "status": "OPEN_ONLY_NO_CLOSED_POSITIONS" if closed_count == 0 else "HAS_CLOSED_POSITIONS",
            "detail": f"open={open_count}; closed={closed_count}; positive={positive_count}; negative={negative_count}; flat={flat_count}",
        },
        {
            "risk_component": "PNL_SERIES_VARIATION",
            "observed_value": stability.get("pnl_range_usd", 0.0),
            "status": "FLAT_SERIES_DIAGNOSTIC_LIMITATION" if stability.get("pnl_series_flat") else "VARIED_SERIES",
            "detail": "flat time series means this is a controlled lifecycle review, not a live-market proof",
        },
    ]

    performance_summary = {
        "performance_summary_status": "R57_22_PERFORMANCE_SUMMARY_CREATED",
        "version": VERSION,
        "source_r57_21_passed": source_passed,
        "source_final_review_loaded": bool(source_final),
        "source_interim_review_loaded": bool(source_interim),
        "selected_regime_v2": regime,
        "selected_confidence_tier": confidence,
        "open_paper_position_count": open_count,
        "closed_paper_position_count": closed_count,
        "total_allocated_budget_usd": total_allocated,
        "total_unrealized_pnl_usd": total_unrealized,
        "return_on_allocated_percent": round(return_on_allocated_percent, 6),
        "positive_position_count": positive_count,
        "negative_position_count": negative_count,
        "session_hwm_usd": hwm,
        "drawdown_from_hwm_usd": drawdown,
        "pnl_series_flat": stability.get("pnl_series_flat"),
        "interpretation": "positive controlled paper observation, but insufficient for budget expansion without live-public varied price replay",
    }

    next_step = {
        "next_step_recommendation_status": "R57_22_NEXT_STEP_RECOMMENDATION_CREATED",
        "version": VERSION,
        "current_step_decision": "FINAL_ATTRIBUTION_COMPLETED_NO_REAL_ORDERS",
        "recommended_next_step": "R57_23_CONTROLLED_LIVE_PUBLIC_PRICE_REFRESHED_PAPER_OBSERVATION_REPLAY_NO_REAL_ORDERS",
        "reason": "r57.21 was positive and safe, but PnL series is flat with no closed positions; next review should use refreshed public market prices and attribution before any budget expansion",
        "budget_expansion_allowed_now": False,
        "real_trading_allowed_now": False,
        "order_creation_allowed": False,
        "network_permission_required_for_next_step": "public market data only, explicit flag required",
    }

    safety_rows = _safety_rows(source_report, safety21)
    safety_passed = all(bool(row["passed"]) for row in safety_rows)

    attribution_passed = bool(
        source_loaded
        and source_passed
        and source_safety_passed
        and open_count >= 1
        and total_unrealized >= 0.0
        and not bool(source_report.get("paper_order_request_created"))
        and not bool(source_report.get("real_order_request_created"))
        and not bool(source_report.get("live_trading"))
        and safety_passed
    )

    blocker_summary: List[str] = []
    if not source_loaded:
        blocker_summary.append("SOURCE_R57_21_REPORT_MISSING")
    if not source_passed:
        blocker_summary.append("SOURCE_R57_21_NOT_PASSED")
    if not source_safety_passed:
        blocker_summary.append("SOURCE_R57_21_SAFETY_NOT_PASSED")
    if total_unrealized < 0:
        blocker_summary.append("NEGATIVE_24H_UNREALIZED_PNL")
    if bool(source_report.get("paper_order_request_created")) or bool(source_report.get("real_order_request_created")):
        blocker_summary.append("ORDER_REQUEST_FLAG_DETECTED")
    if bool(source_report.get("live_trading")):
        blocker_summary.append("LIVE_TRADING_FLAG_DETECTED")

    decision = "R57_22_24H_FINAL_ATTRIBUTION_COMPLETED_READY_FOR_R57_23_LIVE_PUBLIC_PRICE_REFRESHED_REPLAY_NO_REAL_ORDERS" if attribution_passed else "R57_22_24H_FINAL_ATTRIBUTION_HELD_FOR_REPAIR_NO_REAL_ORDERS"

    report = {
        "r57_22_status": "R57_22_24H_REGIME_AWARE_PAPER_OBSERVATION_FINAL_ATTRIBUTION_COMPLETED",
        "r57_22_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _utc_now(),
        "source_r57_21_report_loaded": source_loaded,
        "source_r57_21_passed": source_passed,
        "source_r57_21_safety_passed": source_safety_passed,
        "operator_id": operator_id,
        "selected_regime_v2": regime,
        "selected_confidence_tier": confidence,
        "review_hours": int(_to_float(source_report.get("review_hours", 24), 24)),
        "runtime_lifecycle_cycle_count": int(_to_float(source_report.get("runtime_lifecycle_cycle_count", 0))),
        "open_paper_position_count": open_count,
        "closed_paper_position_count": closed_count,
        "total_allocated_budget_usd": total_allocated,
        "total_unrealized_pnl_usd": total_unrealized,
        "return_on_allocated_percent": round(return_on_allocated_percent, 6),
        "positive_position_count": positive_count,
        "negative_position_count": negative_count,
        "flat_position_count": flat_count,
        "position_attribution_created": True,
        "regime_attribution_created": True,
        "risk_attribution_created": True,
        "performance_summary_created": True,
        "next_step_recommendation_created": True,
        "session_hwm_usd": hwm,
        "drawdown_from_hwm_usd": drawdown,
        "hwm_risk_budget_multiplier": hwm_multiplier,
        "circuit_breaker_triggered": bool(source_report.get("circuit_breaker_triggered")),
        "pnl_series_flat": bool(stability.get("pnl_series_flat")),
        "closed_position_evidence_available": closed_count > 0,
        "budget_expansion_allowed_now": False,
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
        "r57_22_passed": attribution_passed,
        "next_step_allowed": "R57_23_CONTROLLED_LIVE_PUBLIC_PRICE_REFRESHED_PAPER_OBSERVATION_REPLAY_NO_REAL_ORDERS" if attribution_passed else "R57_22_REPAIR_REQUIRED_NO_REAL_ORDERS",
        "blocker_summary": blocker_summary,
        "artifacts": {
            "position_attribution_csv": str(POSITION_ATTRIBUTION_CSV),
            "regime_attribution_csv": str(REGIME_ATTRIBUTION_CSV),
            "risk_attribution_csv": str(RISK_ATTRIBUTION_CSV),
            "performance_summary_json": str(PERFORMANCE_SUMMARY_JSON),
            "next_step_recommendation_json": str(NEXT_STEP_RECOMMENDATION_JSON),
            "safety_boundary_review_csv": str(SAFETY_BOUNDARY_REVIEW_CSV),
        },
    }

    _write_csv(POSITION_ATTRIBUTION_CSV, position_rows, [
        "paper_position_id", "symbol", "direction", "regime_v2", "confidence_tier", "applied_budget_usd", "paper_unrealized_pnl_usd", "pnl_contribution_percent", "position_state", "paper_order_request_created", "real_order_request_created"
    ])
    _write_csv(REGIME_ATTRIBUTION_CSV, regime_rows, [
        "regime_v2", "confidence_tier", "open_position_count", "closed_position_count", "total_allocated_budget_usd", "total_unrealized_pnl_usd", "return_on_allocated_percent", "short_budget_usd", "long_budget_usd", "extreme_bull_short_block_effective", "attribution_note"
    ])
    _write_csv(RISK_ATTRIBUTION_CSV, risk_rows, ["risk_component", "observed_value", "status", "detail"])
    _write_json(PERFORMANCE_SUMMARY_JSON, performance_summary)
    _write_json(NEXT_STEP_RECOMMENDATION_JSON, next_step)
    _write_csv(SAFETY_BOUNDARY_REVIEW_CSV, safety_rows, ["check", "passed", "detail"])
    _write_json(REPORT_FILE, report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--operator-id", default="LOCAL_OPERATOR")
    args = parser.parse_args()

    report = run(output_dir=OUTPUT_DIR, overwrite=args.overwrite, operator_id=args.operator_id)
    keys = [
        "r57_22_status",
        "r57_22_decision",
        "version",
        "source_r57_21_passed",
        "selected_regime_v2",
        "selected_confidence_tier",
        "open_paper_position_count",
        "closed_paper_position_count",
        "total_allocated_budget_usd",
        "total_unrealized_pnl_usd",
        "return_on_allocated_percent",
        "pnl_series_flat",
        "budget_expansion_allowed_now",
        "activation_allowed",
        "paper_order_request_created",
        "real_order_request_created",
        "real_order_submitted",
        "live_trading",
        "r57_22_passed",
        "next_step_allowed",
        "blocker_summary",
    ]
    for key in keys:
        print(f"{key}={report.get(key)}")


if __name__ == "__main__":
    main()
