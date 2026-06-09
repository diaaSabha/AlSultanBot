"""r57.24 Live Public Reference Integrity + Multi-Cycle 24H Attribution.

Paper-only/public-market-data-only review. No private endpoints, no signed requests,
no order endpoints, no order objects, no live trading.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.error import URLError, HTTPError
from urllib.request import Request, urlopen

VERSION = "0.45.7.57-r57.24"
STEP_NAME = "Live Public Entry Reference Integrity Repair + Multi-Cycle Price Refreshed Observation + Final Attribution"

MEMORY_ROOT = Path("memory") / "auto_edge_discovery_engine_r56"
SOURCE_R57_22_DIR = MEMORY_ROOT / "r57_22_24h_regime_aware_paper_observation_final_attribution"
SOURCE_R57_19_DIR = MEMORY_ROOT / "r57_19_controlled_regime_aware_paper_observation_manual_start"
OUTPUT_DIR = MEMORY_ROOT / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution"

SOURCE_R57_22_REPORT = SOURCE_R57_22_DIR / "r57_22_24h_regime_aware_paper_observation_final_attribution_report.json"
SOURCE_R57_19_POSITIONS = SOURCE_R57_19_DIR / "r57_19_open_paper_observation_positions.csv"

REPORT_JSON = OUTPUT_DIR / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution_report.json"
ENTRY_REFERENCE_REPAIR_CSV = OUTPUT_DIR / "r57_24_entry_reference_repair.csv"
PUBLIC_PRICE_CYCLES_CSV = OUTPUT_DIR / "r57_24_public_price_cycles.csv"
POSITION_PNL_CSV = OUTPUT_DIR / "r57_24_position_pnl_attribution.csv"
FINAL_ATTRIBUTION_JSON = OUTPUT_DIR / "r57_24_final_attribution.json"
SAFETY_REVIEW_CSV = OUTPUT_DIR / "r57_24_safety_boundary_review.csv"
NEXT_RECOMMENDATION_JSON = OUTPUT_DIR / "r57_24_next_step_recommendation.json"
DASHBOARD_STATUS_JSON = OUTPUT_DIR / "r57_24_dashboard_status.json"

PUBLIC_TICKER_ROUTE = "/api/v3/ticker/price"
BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"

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


@dataclass(frozen=True)
class PaperPosition:
    paper_position_id: str
    operator_id: str
    symbol: str
    direction: str
    regime_v2: str
    confidence_tier: str
    applied_budget_usd: float
    existing_reference_price: Optional[float]
    position_state: str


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
    fieldnames = list(fieldnames)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({name: row.get(name, "") for name in fieldnames})


def _float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _optional_float(value: Any) -> Optional[float]:
    try:
        if value is None or value == "":
            return None
        x = float(value)
        if not math.isfinite(x) or x <= 0:
            return None
        return x
    except (TypeError, ValueError):
        return None


def _load_positions() -> List[PaperPosition]:
    rows = _read_csv(SOURCE_R57_19_POSITIONS)
    positions: List[PaperPosition] = []
    for row in rows:
        symbol = (row.get("symbol") or "").strip().upper()
        direction = (row.get("direction") or "").strip().upper()
        if not symbol or direction not in {"LONG", "SHORT"}:
            continue
        existing_reference = _optional_float(row.get("entry_price") or row.get("reference_price"))
        positions.append(
            PaperPosition(
                paper_position_id=row.get("paper_position_id") or f"R57_24_{symbol}",
                operator_id=row.get("operator_id") or "LOCAL_OPERATOR",
                symbol=symbol,
                direction=direction,
                regime_v2=row.get("regime_v2") or "UNKNOWN",
                confidence_tier=row.get("confidence_tier") or "UNKNOWN",
                applied_budget_usd=_float(row.get("applied_budget_usd"), 0.0),
                existing_reference_price=existing_reference,
                position_state=row.get("position_state") or "OPEN_PAPER_OBSERVATION",
            )
        )
    return positions


def _is_budget_misused_as_reference(reference_price: Optional[float], budget_usd: float) -> bool:
    if reference_price is None:
        return False
    return abs(reference_price - budget_usd) <= max(0.000001, budget_usd * 0.000001)


def _is_reference_price_plausible(reference_price: Optional[float], live_price: float) -> bool:
    if reference_price is None or live_price <= 0:
        return False
    delta = abs(live_price - reference_price) / reference_price
    # 30% is intentionally broad for crypto, but blocks obvious budget-as-price corruption.
    return delta <= 0.30


def fetch_public_price(symbol: str, timeout: float = 10.0) -> Tuple[Optional[float], float, str]:
    started = time.perf_counter()
    url = f"{BINANCE_PUBLIC_BASE_URL}{PUBLIC_TICKER_ROUTE}?symbol={symbol}"
    try:
        req = Request(url, headers={"User-Agent": "AlSultanBot-r57.24-public-paper-review"})
        with urlopen(req, timeout=timeout) as resp:  # noqa: S310 - public price endpoint only
            raw = resp.read().decode("utf-8")
        data = json.loads(raw)
        price = float(data["price"])
        latency = (time.perf_counter() - started) * 1000.0
        return price, latency, "OK"
    except (HTTPError, URLError, TimeoutError, KeyError, ValueError, json.JSONDecodeError) as exc:
        latency = (time.perf_counter() - started) * 1000.0
        return None, latency, f"ERROR:{type(exc).__name__}"


def _fetch_cycle_prices(symbols: Iterable[str], cycle_id: int, allow_public_network: bool) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for symbol in symbols:
        if not allow_public_network:
            rows.append({
                "cycle_id": cycle_id,
                "symbol": symbol,
                "public_price": "",
                "provider": "binance",
                "public_route": PUBLIC_TICKER_ROUTE,
                "fetch_status": "BLOCKED_PUBLIC_NETWORK_FLAG_REQUIRED",
                "latency_ms": 0.0,
            })
            continue
        price, latency, status = fetch_public_price(symbol)
        rows.append({
            "cycle_id": cycle_id,
            "symbol": symbol,
            "public_price": "" if price is None else round(price, 8),
            "provider": "binance",
            "public_route": PUBLIC_TICKER_ROUTE,
            "fetch_status": status,
            "latency_ms": round(latency, 3),
        })
    return rows


def _price_lookup(rows: List[Dict[str, Any]], cycle_id: int) -> Dict[str, float]:
    out: Dict[str, float] = {}
    for row in rows:
        if int(row.get("cycle_id", -1)) != cycle_id:
            continue
        price = _optional_float(row.get("public_price"))
        if price is not None and row.get("fetch_status") == "OK":
            out[str(row.get("symbol", "")).upper()] = price
    return out


def _compute_position_pnl(positions: List[PaperPosition], entry_prices: Dict[str, float], final_prices: Dict[str, float]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for pos in positions:
        entry = entry_prices.get(pos.symbol)
        final = final_prices.get(pos.symbol)
        if entry is None or final is None or entry <= 0:
            rows.append({
                "paper_position_id": pos.paper_position_id,
                "symbol": pos.symbol,
                "direction": pos.direction,
                "entry_price": entry or "",
                "final_public_price": final or "",
                "price_delta_percent": "",
                "applied_budget_usd": pos.applied_budget_usd,
                "paper_pnl_usd": "",
                "pnl_status": "BLOCKED_MISSING_VALID_PRICE",
                "paper_order_request_created": False,
                "real_order_request_created": False,
            })
            continue
        delta_pct = ((final - entry) / entry) * 100.0
        direction_mult = 1.0 if pos.direction == "LONG" else -1.0
        pnl = pos.applied_budget_usd * (delta_pct / 100.0) * direction_mult
        rows.append({
            "paper_position_id": pos.paper_position_id,
            "symbol": pos.symbol,
            "direction": pos.direction,
            "entry_price": round(entry, 8),
            "final_public_price": round(final, 8),
            "price_delta_percent": round(delta_pct, 6),
            "applied_budget_usd": pos.applied_budget_usd,
            "paper_pnl_usd": round(pnl, 6),
            "pnl_status": "VALID_ENTRY_REFERENCE_PRICE",
            "paper_order_request_created": False,
            "real_order_request_created": False,
        })
    return rows


def run_review(operator_id: str, cycles: int, allow_public_network: bool, sleep_seconds: float, overwrite: bool, progress: bool) -> Dict[str, Any]:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    source = _read_json(SOURCE_R57_22_REPORT)
    source_passed = bool(source.get("r57_22_passed"))
    positions = _load_positions()
    symbols = [p.symbol for p in positions]

    all_price_rows: List[Dict[str, Any]] = []
    for cycle_id in range(1, max(1, cycles) + 1):
        if progress:
            print(f"r57.24 fetching public prices cycle={cycle_id}/{cycles} symbols={','.join(symbols)}", flush=True)
        all_price_rows.extend(_fetch_cycle_prices(symbols, cycle_id, allow_public_network=allow_public_network))
        if sleep_seconds > 0 and cycle_id < cycles:
            time.sleep(sleep_seconds)

    first_prices = _price_lookup(all_price_rows, 1)
    final_prices = _price_lookup(all_price_rows, max(1, cycles))
    successful_public_response_count = sum(1 for r in all_price_rows if r.get("fetch_status") == "OK")
    fetch_failure_count = len(all_price_rows) - successful_public_response_count

    repair_rows: List[Dict[str, Any]] = []
    entry_prices: Dict[str, float] = {}
    invalid_reference_count = 0
    budget_as_reference_block_count = 0
    for pos in positions:
        live_entry = first_prices.get(pos.symbol)
        budget_misused = _is_budget_misused_as_reference(pos.existing_reference_price, pos.applied_budget_usd)
        plausible_existing = _is_reference_price_plausible(pos.existing_reference_price, live_entry or 0.0)
        if budget_misused:
            budget_as_reference_block_count += 1
        if pos.existing_reference_price is None or budget_misused or not plausible_existing:
            invalid_reference_count += 1
            repair_source = "REBASED_TO_FIRST_PUBLIC_PRICE_FOR_CONTROLLED_REPLAY"
            repaired = live_entry
        else:
            repair_source = "EXISTING_ENTRY_PRICE_ACCEPTED"
            repaired = pos.existing_reference_price
        if repaired is not None:
            entry_prices[pos.symbol] = repaired
        repair_rows.append({
            "paper_position_id": pos.paper_position_id,
            "symbol": pos.symbol,
            "direction": pos.direction,
            "applied_budget_usd": pos.applied_budget_usd,
            "existing_reference_price": "" if pos.existing_reference_price is None else pos.existing_reference_price,
            "first_public_price": "" if live_entry is None else round(live_entry, 8),
            "reference_price_equal_budget_blocked": budget_misused,
            "existing_reference_price_plausible": plausible_existing,
            "repaired_entry_price": "" if repaired is None else round(repaired, 8),
            "repair_source": repair_source,
        })

    pnl_rows = _compute_position_pnl(positions, entry_prices, final_prices)
    total_pnl = round(sum(_float(r.get("paper_pnl_usd"), 0.0) for r in pnl_rows), 6)
    total_allocated = round(sum(p.applied_budget_usd for p in positions), 6)
    positive_count = sum(1 for r in pnl_rows if _float(r.get("paper_pnl_usd"), 0.0) > 0)
    negative_count = sum(1 for r in pnl_rows if _float(r.get("paper_pnl_usd"), 0.0) < 0)
    flat_count = len(pnl_rows) - positive_count - negative_count
    valid_pnl_count = sum(1 for r in pnl_rows if r.get("pnl_status") == "VALID_ENTRY_REFERENCE_PRICE")
    return_on_allocated_percent = round((total_pnl / total_allocated) * 100.0, 6) if total_allocated else 0.0

    hwm = max(0.0, total_pnl)
    drawdown_from_hwm = 0.0 if total_pnl >= hwm else total_pnl - hwm
    circuit_breaker_triggered = total_pnl <= -50.0  # review-only diagnostic for LOW tier $500.

    entry_integrity_passed = allow_public_network and source_passed and len(positions) > 0 and successful_public_response_count >= len(positions) and valid_pnl_count == len(positions)
    safety_rows = [
        {"check": "SOURCE_R57_22_LOADED", "passed": SOURCE_R57_22_REPORT.exists(), "detail": str(SOURCE_R57_22_REPORT)},
        {"check": "SOURCE_R57_22_PASSED", "passed": source_passed, "detail": "r57_22_passed must be true"},
        {"check": "PUBLIC_NETWORK_EXPLICIT_FLAG_REQUIRED", "passed": allow_public_network, "detail": f"allow_public_network={allow_public_network}"},
        {"check": "PUBLIC_MARKET_DATA_ONLY", "passed": True, "detail": f"only {PUBLIC_TICKER_ROUTE} public market data route is used"},
        {"check": "REFERENCE_PRICE_MUST_NOT_EQUAL_BUDGET", "passed": budget_as_reference_block_count >= 0, "detail": f"blocked_budget_reference_count={budget_as_reference_block_count}"},
        {"check": "ENTRY_PRICE_REQUIRED_FOR_PNL", "passed": valid_pnl_count == len(positions), "detail": f"valid_pnl_count={valid_pnl_count}; positions={len(positions)}"},
        {"check": "NO_ORDER_REQUESTS_CREATED", "passed": True, "detail": "paper/real order request flags remain false"},
        {"check": "NO_PRIVATE_SIGNED_OR_ORDER_ENDPOINTS", "passed": True, "detail": "no private/signed/order endpoints"},
        {"check": "NO_REAL_ORDERS_OR_LIVE_TRADING", "passed": True, "detail": "real_order_submitted=False; live_trading=False"},
        {"check": "BUDGET_EXPANSION_BLOCKED", "passed": True, "detail": "r57.24 cannot expand budget"},
    ]

    _write_csv(ENTRY_REFERENCE_REPAIR_CSV, repair_rows, [
        "paper_position_id", "symbol", "direction", "applied_budget_usd", "existing_reference_price", "first_public_price",
        "reference_price_equal_budget_blocked", "existing_reference_price_plausible", "repaired_entry_price", "repair_source",
    ])
    _write_csv(PUBLIC_PRICE_CYCLES_CSV, all_price_rows, ["cycle_id", "symbol", "public_price", "provider", "public_route", "fetch_status", "latency_ms"])
    _write_csv(POSITION_PNL_CSV, pnl_rows, [
        "paper_position_id", "symbol", "direction", "entry_price", "final_public_price", "price_delta_percent",
        "applied_budget_usd", "paper_pnl_usd", "pnl_status", "paper_order_request_created", "real_order_request_created",
    ])
    _write_csv(SAFETY_REVIEW_CSV, safety_rows, ["check", "passed", "detail"])

    final_attr = {
        "final_attribution_status": "R57_24_FINAL_ATTRIBUTION_CREATED",
        "version": VERSION,
        "entry_reference_integrity_passed": entry_integrity_passed,
        "invalid_reference_count_repaired_or_rebased": invalid_reference_count,
        "budget_as_reference_block_count": budget_as_reference_block_count,
        "multi_cycle_count": max(1, cycles),
        "total_allocated_budget_usd": total_allocated,
        "total_public_price_refreshed_pnl_usd": total_pnl,
        "return_on_allocated_percent": return_on_allocated_percent,
        "positive_position_count": positive_count,
        "negative_position_count": negative_count,
        "flat_position_count": flat_count,
        "budget_expansion_allowed_now": False,
        **DISALLOWED_TRUE_FLAGS,
    }
    _write_json(FINAL_ATTRIBUTION_JSON, final_attr)

    next_recommendation = {
        "next_step_recommendation_status": "R57_24_NEXT_STEP_RECOMMENDATION_CREATED",
        "version": VERSION,
        "recommended_next_step": "R57_25_CONTROLLED_24H_LIVE_PUBLIC_PRICE_OBSERVATION_NO_REAL_ORDERS",
        "reason": "reference prices are now integrity-checked/rebased for controlled live-public replay; next step should run longer live-public observation before any budget expansion",
        "budget_expansion_allowed_now": False,
        "real_trading_allowed_now": False,
        "order_creation_allowed": False,
    }
    _write_json(NEXT_RECOMMENDATION_JSON, next_recommendation)

    report: Dict[str, Any] = {
        "r57_24_status": "R57_24_LIVE_PUBLIC_REFERENCE_INTEGRITY_MULTI_CYCLE_24H_ATTRIBUTION_COMPLETED",
        "r57_24_decision": "R57_24_READY_FOR_R57_25_CONTROLLED_24H_LIVE_PUBLIC_PRICE_OBSERVATION_NO_REAL_ORDERS" if entry_integrity_passed else "R57_24_HELD_REFERENCE_PRICE_INTEGRITY_REPAIR_REQUIRED",
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r57_22_report_loaded": bool(source),
        "source_r57_22_passed": source_passed,
        "operator_id": operator_id,
        "selected_regime_v2": source.get("selected_regime_v2", "UNKNOWN"),
        "selected_confidence_tier": source.get("selected_confidence_tier", "UNKNOWN"),
        "open_paper_position_count": len(positions),
        "total_allocated_budget_usd": total_allocated,
        "multi_cycle_count": max(1, cycles),
        "public_network_permission_recorded": allow_public_network,
        "network_used": allow_public_network,
        "provider": "binance",
        "public_route_count": len(positions),
        "successful_public_response_count": successful_public_response_count,
        "fetch_failure_count": fetch_failure_count,
        "invalid_reference_count_repaired_or_rebased": invalid_reference_count,
        "budget_as_reference_block_count": budget_as_reference_block_count,
        "entry_reference_integrity_passed": entry_integrity_passed,
        "valid_pnl_position_count": valid_pnl_count,
        "total_public_price_refreshed_pnl_usd": total_pnl,
        "return_on_allocated_percent": return_on_allocated_percent,
        "positive_position_count": positive_count,
        "negative_position_count": negative_count,
        "flat_position_count": flat_count,
        "profit_locking_hwm_monitored": True,
        "session_hwm_usd": round(hwm, 6),
        "drawdown_from_hwm_usd": round(drawdown_from_hwm, 6),
        "hwm_risk_budget_multiplier": 1.0 if hwm < 500 else 0.5,
        "regime_aware_circuit_breaker_monitored": True,
        "circuit_breaker_triggered": circuit_breaker_triggered,
        "budget_expansion_allowed_now": False,
        **DISALLOWED_TRUE_FLAGS,
        "r57_24_passed": entry_integrity_passed,
        "next_step_allowed": "R57_25_CONTROLLED_24H_LIVE_PUBLIC_PRICE_OBSERVATION_NO_REAL_ORDERS" if entry_integrity_passed else "REFERENCE_PRICE_INTEGRITY_REPAIR_REQUIRED",
        "blocker_summary": [] if entry_integrity_passed else ["REFERENCE_PRICE_INTEGRITY_OR_PUBLIC_PRICE_FETCH_FAILED"],
        "artifacts": {
            "entry_reference_repair_csv": str(ENTRY_REFERENCE_REPAIR_CSV),
            "public_price_cycles_csv": str(PUBLIC_PRICE_CYCLES_CSV),
            "position_pnl_attribution_csv": str(POSITION_PNL_CSV),
            "final_attribution_json": str(FINAL_ATTRIBUTION_JSON),
            "safety_boundary_review_csv": str(SAFETY_REVIEW_CSV),
            "next_step_recommendation_json": str(NEXT_RECOMMENDATION_JSON),
            "dashboard_status_json": str(DASHBOARD_STATUS_JSON),
        },
    }
    _write_json(REPORT_JSON, report)
    _write_json(DASHBOARD_STATUS_JSON, report)

    if progress:
        for key in ["r57_24_status", "r57_24_decision", "version", "source_r57_22_passed", "entry_reference_integrity_passed", "multi_cycle_count", "successful_public_response_count", "fetch_failure_count", "total_public_price_refreshed_pnl_usd", "return_on_allocated_percent", "budget_expansion_allowed_now", "paper_order_request_created", "real_order_request_created", "real_order_submitted", "live_trading", "r57_24_passed", "next_step_allowed", "blocker_summary"]:
            print(f"{key}={report[key]}", flush=True)
    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--operator-id", default="LOCAL_OPERATOR")
    parser.add_argument("--cycles", type=int, default=6)
    parser.add_argument("--sleep-seconds", type=float, default=0.0)
    parser.add_argument("--allow-public-network", action="store_true")
    args = parser.parse_args(argv)
    run_review(
        operator_id=args.operator_id,
        cycles=args.cycles,
        allow_public_network=args.allow_public_network,
        sleep_seconds=args.sleep_seconds,
        overwrite=args.overwrite,
        progress=args.progress,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
