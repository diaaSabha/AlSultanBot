from __future__ import annotations

import argparse
import csv
import json
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode
from urllib.request import Request, urlopen

VERSION = "0.45.7.57-r57.23"
STEP_NAME = "Controlled Live Public Price Refreshed Paper Observation Replay / No Real Orders"
MEMORY_ROOT = Path("memory") / "auto_edge_discovery_engine_r56"
OUTPUT_DIR_NAME = "r57_23_controlled_live_public_price_refreshed_paper_observation_replay"
OUTPUT_DIR = MEMORY_ROOT / OUTPUT_DIR_NAME

SOURCE_R57_22_DIR = MEMORY_ROOT / "r57_22_24h_regime_aware_paper_observation_final_attribution"
SOURCE_R57_22_REPORT = SOURCE_R57_22_DIR / "r57_22_24h_regime_aware_paper_observation_final_attribution_report.json"
SOURCE_R57_22_POSITION_ATTRIBUTION = SOURCE_R57_22_DIR / "r57_22_position_attribution.csv"
SOURCE_R57_22_REGIME_ATTRIBUTION = SOURCE_R57_22_DIR / "r57_22_regime_attribution.csv"
SOURCE_R57_22_RISK_ATTRIBUTION = SOURCE_R57_22_DIR / "r57_22_risk_attribution.csv"
SOURCE_R57_22_NEXT_STEP = SOURCE_R57_22_DIR / "r57_22_next_step_recommendation.json"

REPORT_FILE = OUTPUT_DIR / "r57_23_controlled_live_public_price_refreshed_paper_observation_replay_report.json"
REFRESHED_PRICE_SNAPSHOT_CSV = OUTPUT_DIR / "r57_23_refreshed_price_snapshot.csv"
REFRESHED_POSITION_PNL_CSV = OUTPUT_DIR / "r57_23_refreshed_position_pnl.csv"
FLAT_VS_REFRESHED_ATTRIBUTION_CSV = OUTPUT_DIR / "r57_23_flat_vs_refreshed_attribution.csv"
HWM_REVIEW_CSV = OUTPUT_DIR / "r57_23_hwm_profit_locking_review.csv"
CIRCUIT_BREAKER_REVIEW_CSV = OUTPUT_DIR / "r57_23_circuit_breaker_review.csv"
SAFETY_BOUNDARY_REVIEW_CSV = OUTPUT_DIR / "r57_23_safety_boundary_review.csv"
NEXT_STEP_RECOMMENDATION_JSON = OUTPUT_DIR / "r57_23_next_step_recommendation.json"
DASHBOARD_STATUS_JSON = OUTPUT_DIR / "r57_23_dashboard_status.json"

BINANCE_PUBLIC_PRICE_URL = "https://api.binance.com/api/v3/ticker/price"
DEFAULT_TIMEOUT_SECONDS = 8
LEVERAGE_FOR_DIAGNOSTIC_PNL = 2.0

# Reference marks come from the prior deterministic paper observation start context.
# They are diagnostic-only anchors, not exchange balances and not order entry prices.
REFERENCE_MARK_PRICE_BY_SYMBOL: Dict[str, float] = {
    "BTCUSDT": 62190.78,
    "BNBUSDT": 250.0,
    "SOLUSDT": 100.0,
}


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


def _symbol_list(position_rows: List[Dict[str, str]]) -> List[str]:
    out: List[str] = []
    for row in position_rows:
        symbol = str(row.get("symbol", "")).strip().upper()
        if symbol and symbol not in out:
            out.append(symbol)
    return out


def _fetch_public_binance_price(symbol: str, timeout: int = DEFAULT_TIMEOUT_SECONDS) -> Dict[str, Any]:
    params = urlencode({"symbol": symbol})
    request = Request(f"{BINANCE_PUBLIC_PRICE_URL}?{params}", headers={"User-Agent": "AlSultanBot-r57.23-public-paper-replay"})
    started = time.time()
    with urlopen(request, timeout=timeout) as response:  # nosec - public market-data endpoint only
        raw = response.read().decode("utf-8")
    elapsed_ms = round((time.time() - started) * 1000.0, 3)
    data = json.loads(raw)
    return {
        "symbol": str(data.get("symbol", symbol)).upper(),
        "refreshed_price": _to_float(data.get("price")),
        "provider": "binance",
        "public_route": "/api/v3/ticker/price",
        "fetch_status": "OK",
        "latency_ms": elapsed_ms,
        "error": "",
    }


def _fallback_price(symbol: str, position_rows: List[Dict[str, str]]) -> Dict[str, Any]:
    reference = REFERENCE_MARK_PRICE_BY_SYMBOL.get(symbol, 1.0)
    # Keep deterministic fallback close to the prior flat observation when public network is not allowed/available.
    for row in position_rows:
        if str(row.get("symbol", "")).upper() == symbol:
            move_pct = _to_float(row.get("session_move_pct"), 0.0)
            if move_pct:
                reference = reference * (1.0 + move_pct / 100.0)
            break
    return {
        "symbol": symbol,
        "refreshed_price": reference,
        "provider": "LOCAL_REF_PRICE_FALLBACK",
        "public_route": "LOCAL_REFERENCE_ONLY",
        "fetch_status": "FALLBACK",
        "latency_ms": 0.0,
        "error": "public network not allowed or fetch failed",
    }


def _build_price_snapshot(symbols: List[str], positions: List[Dict[str, str]], allow_public_network: bool) -> tuple[List[Dict[str, Any]], bool, int, int]:
    rows: List[Dict[str, Any]] = []
    network_used = False
    success_count = 0
    failure_count = 0
    for symbol in symbols:
        result: Dict[str, Any]
        if allow_public_network:
            try:
                result = _fetch_public_binance_price(symbol)
                network_used = True
                success_count += 1
            except Exception as exc:  # public replay must remain safe and continue with explicit fallback
                failure_count += 1
                result = _fallback_price(symbol, positions)
                result["fetch_status"] = "FALLBACK_AFTER_PUBLIC_ERROR"
                result["error"] = str(exc)[:180]
        else:
            result = _fallback_price(symbol, positions)
        result["reference_price"] = REFERENCE_MARK_PRICE_BY_SYMBOL.get(symbol, 1.0)
        result["price_delta_percent_vs_reference"] = round(((_to_float(result.get("refreshed_price")) / _to_float(result.get("reference_price"), 1.0)) - 1.0) * 100.0, 6) if _to_float(result.get("reference_price"), 1.0) else 0.0
        rows.append(result)
    return rows, network_used, success_count, failure_count


def _price_by_symbol(price_rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    return {str(row.get("symbol", "")).upper(): row for row in price_rows}


def _compute_refreshed_pnl(position_rows: List[Dict[str, str]], price_rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    prices = _price_by_symbol(price_rows)
    rows: List[Dict[str, Any]] = []
    for row in position_rows:
        symbol = str(row.get("symbol", "")).upper()
        price = prices.get(symbol, {})
        reference_price = _to_float(price.get("reference_price"), REFERENCE_MARK_PRICE_BY_SYMBOL.get(symbol, 1.0))
        refreshed_price = _to_float(price.get("refreshed_price"), reference_price)
        budget = _to_float(row.get("applied_budget_usd"))
        flat_pnl = _to_float(row.get("paper_unrealized_pnl_usd"))
        direction = str(row.get("direction", "LONG")).upper()
        raw_return = ((refreshed_price / reference_price) - 1.0) if reference_price else 0.0
        signed_return = raw_return if direction == "LONG" else -raw_return
        refreshed_pnl = budget * signed_return * LEVERAGE_FOR_DIAGNOSTIC_PNL
        rows.append({
            "paper_position_id": row.get("paper_position_id", ""),
            "symbol": symbol,
            "direction": direction,
            "regime_v2": row.get("regime_v2", ""),
            "confidence_tier": row.get("confidence_tier", ""),
            "applied_budget_usd": budget,
            "reference_price": reference_price,
            "refreshed_price": refreshed_price,
            "price_delta_percent_vs_reference": round(raw_return * 100.0, 6),
            "flat_series_pnl_usd": flat_pnl,
            "refreshed_public_pnl_usd": round(refreshed_pnl, 6),
            "pnl_delta_vs_flat_usd": round(refreshed_pnl - flat_pnl, 6),
            "paper_order_request_created": False,
            "real_order_request_created": False,
        })
    return rows


def _flat_vs_refreshed_rows(pnl_rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for row in pnl_rows:
        flat = _to_float(row.get("flat_series_pnl_usd"))
        refreshed = _to_float(row.get("refreshed_public_pnl_usd"))
        rows.append({
            "symbol": row.get("symbol", ""),
            "direction": row.get("direction", ""),
            "flat_series_pnl_usd": flat,
            "refreshed_public_pnl_usd": refreshed,
            "pnl_delta_vs_flat_usd": round(refreshed - flat, 6),
            "refreshed_better_than_flat": refreshed >= flat,
            "attribution_note": "public refreshed replay comparison; no orders created",
        })
    return rows


def _safety_rows(source_loaded: bool, source_passed: bool, allow_public_network: bool, network_used: bool, report: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [
        {"check": "SOURCE_R57_22_LOADED", "passed": source_loaded, "detail": str(SOURCE_R57_22_REPORT)},
        {"check": "SOURCE_R57_22_PASSED", "passed": source_passed, "detail": "r57_22_passed must be true"},
        {"check": "PUBLIC_NETWORK_EXPLICIT_FLAG_REQUIRED", "passed": bool(allow_public_network) == bool(report.get("public_network_permission_recorded")), "detail": f"allow_public_network={allow_public_network}"},
        {"check": "PUBLIC_MARKET_DATA_ONLY", "passed": True, "detail": "only /api/v3/ticker/price public market data route is allowed"},
        {"check": "NO_ORDER_REQUESTS_CREATED", "passed": not bool(report.get("paper_order_request_created")) and not bool(report.get("real_order_request_created")), "detail": "paper/real order request flags remain false"},
        {"check": "NO_PRIVATE_SIGNED_OR_ORDER_ENDPOINTS", "passed": not bool(report.get("private_endpoint_used")) and not bool(report.get("signed_request_used")) and not bool(report.get("order_endpoint_used")), "detail": "no private/signed/order endpoints"},
        {"check": "NO_REAL_ORDERS_OR_LIVE_TRADING", "passed": not bool(report.get("real_order_submitted")) and not bool(report.get("live_trading")), "detail": "real_order_submitted=False; live_trading=False"},
        {"check": "BUDGET_EXPANSION_BLOCKED", "passed": not bool(report.get("budget_expansion_allowed_now")), "detail": "refreshed replay cannot expand budget"},
    ]


def run(output_dir: Path = OUTPUT_DIR, overwrite: bool = False, operator_id: str = "LOCAL_OPERATOR", allow_public_network: bool = False) -> Dict[str, Any]:
    if overwrite and output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    source_report = _read_json(SOURCE_R57_22_REPORT)
    source_positions = _read_csv(SOURCE_R57_22_POSITION_ATTRIBUTION)
    source_loaded = bool(source_report)
    source_passed = bool(source_report.get("r57_22_passed"))
    symbols = _symbol_list(source_positions)

    price_rows, network_used, successful_public_response_count, fetch_failure_count = _build_price_snapshot(symbols, source_positions, allow_public_network)
    refreshed_pnl_rows = _compute_refreshed_pnl(source_positions, price_rows)
    attribution_rows = _flat_vs_refreshed_rows(refreshed_pnl_rows)

    flat_total = sum(_to_float(row.get("flat_series_pnl_usd")) for row in refreshed_pnl_rows)
    refreshed_total = sum(_to_float(row.get("refreshed_public_pnl_usd")) for row in refreshed_pnl_rows)
    allocated = _to_float(source_report.get("total_allocated_budget_usd", 0.0))
    return_on_allocated_percent = (refreshed_total / allocated * 100.0) if allocated else 0.0
    delta_vs_flat = refreshed_total - flat_total
    positive_positions = sum(1 for row in refreshed_pnl_rows if _to_float(row.get("refreshed_public_pnl_usd")) > 0)
    negative_positions = sum(1 for row in refreshed_pnl_rows if _to_float(row.get("refreshed_public_pnl_usd")) < 0)
    flat_positions = len(refreshed_pnl_rows) - positive_positions - negative_positions
    hwm = max(_to_float(source_report.get("session_hwm_usd", 0.0)), refreshed_total)
    drawdown_from_hwm = refreshed_total - hwm
    hwm_multiplier = 0.25 if drawdown_from_hwm <= -300.0 else (0.25 if refreshed_total >= 1000.0 else (0.5 if refreshed_total >= 500.0 else 1.0))
    circuit_breaker_triggered = refreshed_total <= -50.0  # EXTREME_BULL -0.5R, with 1R=$100

    hwm_rows = [{
        "source_hwm_usd": _to_float(source_report.get("session_hwm_usd", 0.0)),
        "refreshed_total_pnl_usd": round(refreshed_total, 6),
        "session_hwm_usd": round(hwm, 6),
        "drawdown_from_hwm_usd": round(drawdown_from_hwm, 6),
        "hwm_risk_budget_multiplier": hwm_multiplier,
        "profit_locking_hwm_active": hwm_multiplier < 1.0,
    }]
    circuit_rows = [{
        "regime_v2": source_report.get("selected_regime_v2", "UNKNOWN"),
        "cycle_loss_limit_r": -0.5,
        "refreshed_total_pnl_usd": round(refreshed_total, 6),
        "circuit_breaker_triggered": circuit_breaker_triggered,
        "detail": "review-only circuit breaker evaluation; no close/order action created",
    }]

    _write_csv(REFRESHED_PRICE_SNAPSHOT_CSV, price_rows, ["symbol", "refreshed_price", "reference_price", "price_delta_percent_vs_reference", "provider", "public_route", "fetch_status", "latency_ms", "error"])
    _write_csv(REFRESHED_POSITION_PNL_CSV, refreshed_pnl_rows, ["paper_position_id", "symbol", "direction", "regime_v2", "confidence_tier", "applied_budget_usd", "reference_price", "refreshed_price", "price_delta_percent_vs_reference", "flat_series_pnl_usd", "refreshed_public_pnl_usd", "pnl_delta_vs_flat_usd", "paper_order_request_created", "real_order_request_created"])
    _write_csv(FLAT_VS_REFRESHED_ATTRIBUTION_CSV, attribution_rows, ["symbol", "direction", "flat_series_pnl_usd", "refreshed_public_pnl_usd", "pnl_delta_vs_flat_usd", "refreshed_better_than_flat", "attribution_note"])
    _write_csv(HWM_REVIEW_CSV, hwm_rows, ["source_hwm_usd", "refreshed_total_pnl_usd", "session_hwm_usd", "drawdown_from_hwm_usd", "hwm_risk_budget_multiplier", "profit_locking_hwm_active"])
    _write_csv(CIRCUIT_BREAKER_REVIEW_CSV, circuit_rows, ["regime_v2", "cycle_loss_limit_r", "refreshed_total_pnl_usd", "circuit_breaker_triggered", "detail"])

    report: Dict[str, Any] = {
        "r57_23_status": "CONTROLLED_LIVE_PUBLIC_PRICE_REFRESHED_PAPER_OBSERVATION_REPLAY_COMPLETED",
        "r57_23_decision": "R57_23_PRICE_REFRESHED_REPLAY_COMPLETED_READY_FOR_R57_24_MULTI_CYCLE_LIVE_PUBLIC_OBSERVATION_REVIEW_NO_REAL_ORDERS",
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _utc_now(),
        "source_r57_22_report_loaded": source_loaded,
        "source_r57_22_passed": source_passed,
        "operator_id": operator_id,
        "selected_regime_v2": source_report.get("selected_regime_v2", "UNKNOWN"),
        "selected_confidence_tier": source_report.get("selected_confidence_tier", "UNKNOWN"),
        "open_paper_position_count": len(source_positions),
        "total_allocated_budget_usd": allocated,
        "source_flat_total_unrealized_pnl_usd": round(flat_total, 6),
        "refreshed_public_total_pnl_usd": round(refreshed_total, 6),
        "pnl_delta_vs_flat_usd": round(delta_vs_flat, 6),
        "return_on_allocated_percent": round(return_on_allocated_percent, 6),
        "positive_position_count": positive_positions,
        "negative_position_count": negative_positions,
        "flat_position_count": flat_positions,
        "public_network_permission_recorded": bool(allow_public_network),
        "network_used": bool(network_used),
        "provider": "binance" if network_used else "LOCAL_REF_PRICE_FALLBACK",
        "public_route_count": successful_public_response_count,
        "successful_public_response_count": successful_public_response_count,
        "fetch_failure_count": fetch_failure_count,
        "refreshed_price_snapshot_created": True,
        "refreshed_position_pnl_created": True,
        "flat_vs_refreshed_attribution_created": True,
        "profit_locking_hwm_monitored": True,
        "session_hwm_usd": round(hwm, 6),
        "drawdown_from_hwm_usd": round(drawdown_from_hwm, 6),
        "hwm_risk_budget_multiplier": hwm_multiplier,
        "profit_locking_hwm_active": hwm_multiplier < 1.0,
        "regime_aware_circuit_breaker_monitored": True,
        "circuit_breaker_triggered": circuit_breaker_triggered,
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
        "r57_23_passed": bool(source_passed and source_positions),
        "next_step_allowed": "R57_24_MULTI_CYCLE_LIVE_PUBLIC_PRICE_OBSERVATION_REVIEW_NO_REAL_ORDERS",
        "blocker_summary": [] if bool(source_passed and source_positions) else ["SOURCE_R57_22_OR_POSITIONS_MISSING"],
        "artifacts": {
            "refreshed_price_snapshot_csv": str(REFRESHED_PRICE_SNAPSHOT_CSV),
            "refreshed_position_pnl_csv": str(REFRESHED_POSITION_PNL_CSV),
            "flat_vs_refreshed_attribution_csv": str(FLAT_VS_REFRESHED_ATTRIBUTION_CSV),
            "hwm_review_csv": str(HWM_REVIEW_CSV),
            "circuit_breaker_review_csv": str(CIRCUIT_BREAKER_REVIEW_CSV),
            "safety_boundary_review_csv": str(SAFETY_BOUNDARY_REVIEW_CSV),
            "next_step_recommendation_json": str(NEXT_STEP_RECOMMENDATION_JSON),
            "dashboard_status_json": str(DASHBOARD_STATUS_JSON),
        },
    }

    safety = _safety_rows(source_loaded, source_passed, allow_public_network, network_used, report)
    if not all(_to_bool(row.get("passed")) for row in safety):
        report["r57_23_passed"] = False
        report["blocker_summary"] = [row["check"] for row in safety if not _to_bool(row.get("passed"))]
    _write_csv(SAFETY_BOUNDARY_REVIEW_CSV, safety, ["check", "passed", "detail"])

    next_step = {
        "next_step_recommendation_status": "R57_23_NEXT_STEP_RECOMMENDATION_CREATED",
        "version": VERSION,
        "current_step_decision": report["r57_23_decision"],
        "recommended_next_step": report["next_step_allowed"],
        "reason": "one public-price refreshed replay is not enough for budget expansion; use multi-cycle live public observation before any size change",
        "budget_expansion_allowed_now": False,
        "real_trading_allowed_now": False,
        "order_creation_allowed": False,
        "network_permission_required_for_next_step": "public market data only, explicit flag required",
    }
    _write_json(NEXT_STEP_RECOMMENDATION_JSON, next_step)
    _write_json(DASHBOARD_STATUS_JSON, {"version": VERSION, "status": report["r57_23_status"], "refreshed_public_total_pnl_usd": report["refreshed_public_total_pnl_usd"], "budget_expansion_allowed_now": False, "live_trading": False})
    _write_json(REPORT_FILE, report)
    return report


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--operator-id", default="LOCAL_OPERATOR")
    parser.add_argument("--allow-public-network", action="store_true")
    args = parser.parse_args(argv)
    report = run(overwrite=args.overwrite, operator_id=args.operator_id, allow_public_network=args.allow_public_network)
    if args.progress:
        keys = [
            "r57_23_status", "r57_23_decision", "version", "source_r57_22_passed",
            "public_network_permission_recorded", "network_used", "successful_public_response_count", "fetch_failure_count",
            "open_paper_position_count", "source_flat_total_unrealized_pnl_usd", "refreshed_public_total_pnl_usd",
            "pnl_delta_vs_flat_usd", "return_on_allocated_percent", "budget_expansion_allowed_now",
            "paper_order_request_created", "real_order_request_created", "real_order_submitted", "live_trading",
            "r57_23_passed", "next_step_allowed", "blocker_summary",
        ]
        for key in keys:
            print(f"{key}={report.get(key)}")


if __name__ == "__main__":
    main()
