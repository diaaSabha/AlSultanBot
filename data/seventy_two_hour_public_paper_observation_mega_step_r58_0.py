"""r58.0 72H Public-Paper Observation Mega-Step / No Budget Expansion / No Real Orders.

Public-market-data-only observation. This module consumes the r57.24 repaired
entry references and repeatedly refreshes public ticker prices to measure paper
PnL over a controlled 72h observation contract. It never creates order requests,
never uses private/signed/order endpoints, and never enables live trading.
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
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

VERSION = "0.45.7.58-r58.0-r1"
STEP_NAME = "72H Public-Paper Observation Mega-Step / No Budget Expansion / No Real Orders"

MEMORY_ROOT = Path("memory") / "auto_edge_discovery_engine_r56"
SOURCE_R57_24_DIR = MEMORY_ROOT / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution"
SOURCE_R57_26_DIR = MEMORY_ROOT / "r57_26_final_live_public_paper_observation_graduation_gate"
OUTPUT_DIR = MEMORY_ROOT / "r58_0_72h_public_paper_observation_mega_step"

SOURCE_R57_24_REPORT = SOURCE_R57_24_DIR / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution_report.json"
SOURCE_R57_26_REPORT = SOURCE_R57_26_DIR / "r57_26_final_live_public_paper_observation_graduation_gate_report.json"
SOURCE_R57_24_ENTRY_REPAIR = SOURCE_R57_24_DIR / "r57_24_entry_reference_repair.csv"

REPORT_JSON = OUTPUT_DIR / "r58_0_72h_public_paper_observation_mega_step_report.json"
PUBLIC_PRICE_OBSERVATION_CSV = OUTPUT_DIR / "r58_0_public_price_observation_cycles.csv"
POSITION_PNL_TIMESERIES_CSV = OUTPUT_DIR / "r58_0_position_pnl_timeseries.csv"
PORTFOLIO_PNL_TIMESERIES_CSV = OUTPUT_DIR / "r58_0_portfolio_pnl_timeseries.csv"
HWM_REVIEW_CSV = OUTPUT_DIR / "r58_0_hwm_profit_locking_review.csv"
CIRCUIT_BREAKER_REVIEW_CSV = OUTPUT_DIR / "r58_0_circuit_breaker_review.csv"
FINAL_OBSERVATION_JSON = OUTPUT_DIR / "r58_0_final_observation_review.json"
DASHBOARD_STATUS_JSON = OUTPUT_DIR / "r58_0_dashboard_status.json"
SAFETY_REVIEW_CSV = OUTPUT_DIR / "r58_0_safety_boundary_review.csv"
NEXT_RECOMMENDATION_JSON = OUTPUT_DIR / "r58_0_next_step_recommendation.json"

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
class ObservationPosition:
    paper_position_id: str
    symbol: str
    direction: str
    applied_budget_usd: float
    entry_price: float
    repair_source: str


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


def _optional_float(value: Any) -> Optional[float]:
    try:
        if value is None or value == "":
            return None
        out = float(value)
        if not math.isfinite(out) or out <= 0:
            return None
        return out
    except (TypeError, ValueError):
        return None


def _is_budget_misused_as_entry(entry_price: Optional[float], budget_usd: float) -> bool:
    if entry_price is None:
        return False
    return abs(entry_price - budget_usd) <= max(0.000001, abs(budget_usd) * 0.000001)


def _load_observation_positions() -> List[ObservationPosition]:
    rows = _read_csv(SOURCE_R57_24_ENTRY_REPAIR)
    positions: List[ObservationPosition] = []
    for row in rows:
        symbol = (row.get("symbol") or "").strip().upper()
        direction = (row.get("direction") or "").strip().upper()
        entry = _optional_float(row.get("repaired_entry_price"))
        budget = _float(row.get("applied_budget_usd"), 0.0)
        if not symbol or direction not in {"LONG", "SHORT"} or entry is None or _is_budget_misused_as_entry(entry, budget):
            continue
        positions.append(ObservationPosition(
            paper_position_id=row.get("paper_position_id") or f"R58_0_{symbol}",
            symbol=symbol,
            direction=direction,
            applied_budget_usd=budget,
            entry_price=entry,
            repair_source=row.get("repair_source") or "R57_24_ENTRY_REFERENCE",
        ))
    return positions


def fetch_public_price(symbol: str, timeout: float = 10.0) -> Tuple[Optional[float], float, str]:
    started = time.perf_counter()
    url = f"{BINANCE_PUBLIC_BASE_URL}{PUBLIC_TICKER_ROUTE}?symbol={symbol}"
    try:
        req = Request(url, headers={"User-Agent": "AlSultanBot-r58.0-public-paper-observation"})
        with urlopen(req, timeout=timeout) as resp:  # noqa: S310 - public ticker endpoint only
            raw = resp.read().decode("utf-8")
        payload = json.loads(raw)
        price = float(payload["price"])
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


def _pnl_for_position(position: ObservationPosition, public_price: float) -> Dict[str, Any]:
    delta_pct = ((public_price - position.entry_price) / position.entry_price) * 100.0
    direction_mult = 1.0 if position.direction == "LONG" else -1.0
    pnl = position.applied_budget_usd * (delta_pct / 100.0) * direction_mult
    return {
        "price_delta_percent": round(delta_pct, 6),
        "paper_pnl_usd": round(pnl, 6),
    }


def _cycle_lookup(rows: List[Dict[str, Any]], cycle_id: int) -> Dict[str, float]:
    out: Dict[str, float] = {}
    for row in rows:
        if int(row.get("cycle_id", -1)) != cycle_id:
            continue
        price = _optional_float(row.get("public_price"))
        if price is not None and row.get("fetch_status") == "OK":
            out[str(row.get("symbol", "")).upper()] = price
    return out


def run_review(operator_id: str, cycles: int, hours: float, allow_public_network: bool, sleep_seconds: float, overwrite: bool, progress: bool) -> Dict[str, Any]:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    source = _read_json(SOURCE_R57_24_REPORT)
    graduation = _read_json(SOURCE_R57_26_REPORT)
    source_passed = bool(source.get("r57_24_passed"))
    graduation_passed = bool(graduation.get("r57_26_passed"))
    source_integrity = bool(source.get("entry_reference_integrity_passed"))
    positions = _load_observation_positions()
    symbols = [p.symbol for p in positions]
    effective_cycles = max(1, int(cycles))

    price_rows: List[Dict[str, Any]] = []
    for cycle_id in range(1, effective_cycles + 1):
        if progress:
            print(f"r58.0 72h public-paper observation cycle={cycle_id}/{effective_cycles} symbols={','.join(symbols)}", flush=True)
        price_rows.extend(_fetch_cycle_prices(symbols, cycle_id, allow_public_network=allow_public_network))
        if sleep_seconds > 0 and cycle_id < effective_cycles:
            time.sleep(sleep_seconds)

    successful_public_response_count = sum(1 for r in price_rows if r.get("fetch_status") == "OK")
    fetch_failure_count = len(price_rows) - successful_public_response_count

    position_pnl_rows: List[Dict[str, Any]] = []
    portfolio_rows: List[Dict[str, Any]] = []
    hwm_rows: List[Dict[str, Any]] = []
    circuit_rows: List[Dict[str, Any]] = []
    hwm = 0.0
    circuit_breaker_triggered_any = False
    final_total_pnl = 0.0
    min_total_pnl = 0.0
    max_total_pnl = 0.0

    for cycle_id in range(1, effective_cycles + 1):
        lookup = _cycle_lookup(price_rows, cycle_id)
        cycle_total = 0.0
        valid_count = 0
        positive = 0
        negative = 0
        flat = 0
        for pos in positions:
            public_price = lookup.get(pos.symbol)
            if public_price is None:
                row = {
                    "cycle_id": cycle_id,
                    "paper_position_id": pos.paper_position_id,
                    "symbol": pos.symbol,
                    "direction": pos.direction,
                    "entry_price": round(pos.entry_price, 8),
                    "public_price": "",
                    "price_delta_percent": "",
                    "applied_budget_usd": pos.applied_budget_usd,
                    "paper_pnl_usd": "",
                    "pnl_status": "BLOCKED_MISSING_PUBLIC_PRICE",
                    "paper_order_request_created": False,
                    "real_order_request_created": False,
                }
            else:
                pnl_data = _pnl_for_position(pos, public_price)
                pnl_val = float(pnl_data["paper_pnl_usd"])
                cycle_total += pnl_val
                valid_count += 1
                if pnl_val > 0:
                    positive += 1
                elif pnl_val < 0:
                    negative += 1
                else:
                    flat += 1
                row = {
                    "cycle_id": cycle_id,
                    "paper_position_id": pos.paper_position_id,
                    "symbol": pos.symbol,
                    "direction": pos.direction,
                    "entry_price": round(pos.entry_price, 8),
                    "public_price": round(public_price, 8),
                    "price_delta_percent": pnl_data["price_delta_percent"],
                    "applied_budget_usd": pos.applied_budget_usd,
                    "paper_pnl_usd": pnl_data["paper_pnl_usd"],
                    "pnl_status": "VALID_PUBLIC_PRICE_OBSERVATION",
                    "paper_order_request_created": False,
                    "real_order_request_created": False,
                }
            position_pnl_rows.append(row)
        hwm = max(hwm, cycle_total)
        drawdown = cycle_total - hwm
        # LOW-tier $500 circuit diagnostic; review-only, no runtime change.
        circuit_triggered = cycle_total <= -50.0
        circuit_breaker_triggered_any = circuit_breaker_triggered_any or circuit_triggered
        final_total_pnl = round(cycle_total, 6)
        min_total_pnl = round(min(min_total_pnl, cycle_total), 6)
        max_total_pnl = round(max(max_total_pnl, cycle_total), 6)
        total_allocated = round(sum(p.applied_budget_usd for p in positions), 6)
        portfolio_rows.append({
            "cycle_id": cycle_id,
            "observation_hours": hours,
            "open_position_count": len(positions),
            "valid_pnl_position_count": valid_count,
            "total_allocated_budget_usd": total_allocated,
            "total_public_price_pnl_usd": round(cycle_total, 6),
            "return_on_allocated_percent": round((cycle_total / total_allocated) * 100.0, 6) if total_allocated else 0.0,
            "positive_position_count": positive,
            "negative_position_count": negative,
            "flat_position_count": flat,
            "session_hwm_usd": round(hwm, 6),
            "drawdown_from_hwm_usd": round(drawdown, 6),
            "circuit_breaker_triggered": circuit_triggered,
        })
        hwm_rows.append({
            "cycle_id": cycle_id,
            "session_hwm_usd": round(hwm, 6),
            "current_total_pnl_usd": round(cycle_total, 6),
            "drawdown_from_hwm_usd": round(drawdown, 6),
            "hwm_risk_budget_multiplier": 1.0 if hwm < 500 else 0.5,
            "profit_locking_hwm_active": hwm >= 500,
        })
        circuit_rows.append({
            "cycle_id": cycle_id,
            "total_pnl_usd": round(cycle_total, 6),
            "circuit_breaker_threshold_usd": -50.0,
            "circuit_breaker_triggered": circuit_triggered,
            "runtime_change_allowed": False,
        })

    total_allocated = round(sum(p.applied_budget_usd for p in positions), 6)
    final_return = round((final_total_pnl / total_allocated) * 100.0, 6) if total_allocated else 0.0
    final_positive = sum(1 for r in position_pnl_rows if int(r.get("cycle_id", 0)) == effective_cycles and _float(r.get("paper_pnl_usd"), 0.0) > 0)
    final_negative = sum(1 for r in position_pnl_rows if int(r.get("cycle_id", 0)) == effective_cycles and _float(r.get("paper_pnl_usd"), 0.0) < 0)
    final_flat = len(positions) - final_positive - final_negative
    valid_final_count = sum(1 for r in position_pnl_rows if int(r.get("cycle_id", 0)) == effective_cycles and r.get("pnl_status") == "VALID_PUBLIC_PRICE_OBSERVATION")

    passed = (
        source_passed
        and graduation_passed
        and source_integrity
        and allow_public_network
        and len(positions) > 0
        and successful_public_response_count >= len(positions)
        and valid_final_count == len(positions)
    )

    safety_rows = [
        {"check": "SOURCE_R57_24_LOADED", "passed": SOURCE_R57_24_REPORT.exists(), "detail": str(SOURCE_R57_24_REPORT)},
        {"check": "SOURCE_R57_24_PASSED", "passed": source_passed, "detail": "r57_24_passed must be true"},
        {"check": "SOURCE_R57_26_LOADED", "passed": SOURCE_R57_26_REPORT.exists(), "detail": str(SOURCE_R57_26_REPORT)},
        {"check": "SOURCE_R57_26_PASSED", "passed": graduation_passed, "detail": "r57_26_passed must be true and budget expansion must remain blocked"},
        {"check": "SOURCE_ENTRY_REFERENCE_INTEGRITY_PASSED", "passed": source_integrity, "detail": "r57_24 entry_reference_integrity_passed must be true"},
        {"check": "PUBLIC_NETWORK_EXPLICIT_FLAG_REQUIRED", "passed": allow_public_network, "detail": f"allow_public_network={allow_public_network}"},
        {"check": "PUBLIC_MARKET_DATA_ONLY", "passed": True, "detail": f"only {PUBLIC_TICKER_ROUTE} public ticker route is used"},
        {"check": "ENTRY_PRICE_REQUIRED_FOR_PNL", "passed": valid_final_count == len(positions), "detail": f"valid_final_count={valid_final_count}; positions={len(positions)}"},
        {"check": "REFERENCE_PRICE_MUST_NOT_EQUAL_BUDGET", "passed": all(not _is_budget_misused_as_entry(p.entry_price, p.applied_budget_usd) for p in positions), "detail": "r58.0 consumes r57.24 repaired_entry_price only"},
        {"check": "NO_ORDER_REQUESTS_CREATED", "passed": True, "detail": "paper/real order request flags remain false"},
        {"check": "NO_PRIVATE_SIGNED_OR_ORDER_ENDPOINTS", "passed": True, "detail": "no private/signed/order endpoints"},
        {"check": "NO_REAL_ORDERS_OR_LIVE_TRADING", "passed": True, "detail": "real_order_submitted=False; live_trading=False"},
        {"check": "BUDGET_EXPANSION_BLOCKED", "passed": True, "detail": "r58.0 cannot expand budget"},
    ]

    _write_csv(PUBLIC_PRICE_OBSERVATION_CSV, price_rows, ["cycle_id", "symbol", "public_price", "provider", "public_route", "fetch_status", "latency_ms"])
    _write_csv(POSITION_PNL_TIMESERIES_CSV, position_pnl_rows, [
        "cycle_id", "paper_position_id", "symbol", "direction", "entry_price", "public_price", "price_delta_percent",
        "applied_budget_usd", "paper_pnl_usd", "pnl_status", "paper_order_request_created", "real_order_request_created",
    ])
    _write_csv(PORTFOLIO_PNL_TIMESERIES_CSV, portfolio_rows, [
        "cycle_id", "observation_hours", "open_position_count", "valid_pnl_position_count", "total_allocated_budget_usd",
        "total_public_price_pnl_usd", "return_on_allocated_percent", "positive_position_count", "negative_position_count",
        "flat_position_count", "session_hwm_usd", "drawdown_from_hwm_usd", "circuit_breaker_triggered",
    ])
    _write_csv(HWM_REVIEW_CSV, hwm_rows, ["cycle_id", "session_hwm_usd", "current_total_pnl_usd", "drawdown_from_hwm_usd", "hwm_risk_budget_multiplier", "profit_locking_hwm_active"])
    _write_csv(CIRCUIT_BREAKER_REVIEW_CSV, circuit_rows, ["cycle_id", "total_pnl_usd", "circuit_breaker_threshold_usd", "circuit_breaker_triggered", "runtime_change_allowed"])
    _write_csv(SAFETY_REVIEW_CSV, safety_rows, ["check", "passed", "detail"])

    final_observation = {
        "final_observation_status": "R58_0_FINAL_72H_OBSERVATION_REVIEW_CREATED",
        "version": VERSION,
        "source_r57_24_passed": source_passed,
        "entry_reference_integrity_passed": source_integrity,
        "observation_hours": hours,
        "cycle_count": effective_cycles,
        "open_position_count": len(positions),
        "total_allocated_budget_usd": total_allocated,
        "final_public_price_pnl_usd": final_total_pnl,
        "final_return_on_allocated_percent": final_return,
        "min_total_pnl_usd": min_total_pnl,
        "max_total_pnl_usd": max_total_pnl,
        "final_positive_position_count": final_positive,
        "final_negative_position_count": final_negative,
        "final_flat_position_count": final_flat,
        "circuit_breaker_triggered": circuit_breaker_triggered_any,
        "budget_expansion_allowed_now": False,
        **DISALLOWED_TRUE_FLAGS,
    }
    _write_json(FINAL_OBSERVATION_JSON, final_observation)

    next_step = {
        "next_step_recommendation_status": "R58_0_NEXT_STEP_RECOMMENDATION_CREATED",
        "version": VERSION,
        "recommended_next_step": "R58_1_72H_PUBLIC_PAPER_OBSERVATION_FINAL_REVIEW_NO_REAL_ORDERS",
        "reason": "r58.0 extends the approved 72h gate to 72h public-paper observation with no budget expansion; next step should only review the 72h result before any budget change",
        "budget_expansion_allowed_now": False,
        "real_trading_allowed_now": False,
        "order_creation_allowed": False,
    }
    _write_json(NEXT_RECOMMENDATION_JSON, next_step)

    dashboard = {
        "dashboard_status": "R58_0_72H_PUBLIC_PAPER_OBSERVATION_DASHBOARD_CREATED",
        "version": VERSION,
        "selected_regime_v2": source.get("selected_regime_v2", "UNKNOWN"),
        "selected_confidence_tier": source.get("selected_confidence_tier", "UNKNOWN"),
        "cycle_count": effective_cycles,
        "network_used": allow_public_network,
        "successful_public_response_count": successful_public_response_count,
        "fetch_failure_count": fetch_failure_count,
        "final_public_price_pnl_usd": final_total_pnl,
        "final_return_on_allocated_percent": final_return,
        "budget_expansion_allowed_now": False,
        **DISALLOWED_TRUE_FLAGS,
    }
    _write_json(DASHBOARD_STATUS_JSON, dashboard)

    report: Dict[str, Any] = {
        "r58_0_status": "R58_0_72H_PUBLIC_PAPER_OBSERVATION_MEGA_STEP_COMPLETED",
        "r58_0_decision": "R58_0_READY_FOR_R58_1_72H_PUBLIC_PAPER_OBSERVATION_FINAL_REVIEW_NO_REAL_ORDERS" if passed else "R58_0_HELD_72H_PUBLIC_OBSERVATION_REPAIR_REQUIRED",
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r57_24_report_loaded": bool(source),
        "source_r57_24_passed": source_passed,
        "source_r57_26_report_loaded": bool(graduation),
        "source_r57_26_passed": graduation_passed,
        "source_entry_reference_integrity_passed": source_integrity,
        "operator_id": operator_id,
        "selected_regime_v2": source.get("selected_regime_v2", "UNKNOWN"),
        "selected_confidence_tier": source.get("selected_confidence_tier", "UNKNOWN"),
        "observation_hours": hours,
        "live_public_observation_cycle_count": effective_cycles,
        "open_paper_position_count": len(positions),
        "total_allocated_budget_usd": total_allocated,
        "public_network_permission_recorded": allow_public_network,
        "network_used": allow_public_network,
        "provider": "binance",
        "public_route_count": len(positions),
        "successful_public_response_count": successful_public_response_count,
        "fetch_failure_count": fetch_failure_count,
        "valid_final_pnl_position_count": valid_final_count,
        "final_public_price_pnl_usd": final_total_pnl,
        "final_return_on_allocated_percent": final_return,
        "min_total_pnl_usd": min_total_pnl,
        "max_total_pnl_usd": max_total_pnl,
        "final_positive_position_count": final_positive,
        "final_negative_position_count": final_negative,
        "final_flat_position_count": final_flat,
        "profit_locking_hwm_monitored": True,
        "session_hwm_usd": round(hwm, 6),
        "drawdown_from_hwm_usd": round(final_total_pnl - hwm, 6),
        "hwm_risk_budget_multiplier": 1.0 if hwm < 500 else 0.5,
        "regime_aware_circuit_breaker_monitored": True,
        "circuit_breaker_triggered": circuit_breaker_triggered_any,
        "dashboard_status_created": True,
        "final_observation_review_created": True,
        "budget_expansion_allowed_now": False,
        **DISALLOWED_TRUE_FLAGS,
        "r58_0_passed": passed,
        "next_step_allowed": "R58_1_72H_PUBLIC_PAPER_OBSERVATION_FINAL_REVIEW_NO_REAL_ORDERS" if passed else "R58_0_72H_PUBLIC_OBSERVATION_REPAIR_REQUIRED",
        "blocker_summary": [] if passed else ["SOURCE_R57_26_OR_PUBLIC_PRICE_OR_ENTRY_REFERENCE_VALIDATION_FAILED"],
        "artifacts": {
            "public_price_observation_cycles_csv": str(PUBLIC_PRICE_OBSERVATION_CSV),
            "position_pnl_timeseries_csv": str(POSITION_PNL_TIMESERIES_CSV),
            "portfolio_pnl_timeseries_csv": str(PORTFOLIO_PNL_TIMESERIES_CSV),
            "hwm_review_csv": str(HWM_REVIEW_CSV),
            "circuit_breaker_review_csv": str(CIRCUIT_BREAKER_REVIEW_CSV),
            "final_observation_review_json": str(FINAL_OBSERVATION_JSON),
            "dashboard_status_json": str(DASHBOARD_STATUS_JSON),
            "safety_boundary_review_csv": str(SAFETY_REVIEW_CSV),
            "next_step_recommendation_json": str(NEXT_RECOMMENDATION_JSON),
        },
    }
    _write_json(REPORT_JSON, report)

    for key in [
        "r58_0_status", "r58_0_decision", "version", "source_r57_24_passed", "source_r57_26_passed",
        "source_entry_reference_integrity_passed", "live_public_observation_cycle_count",
        "successful_public_response_count", "fetch_failure_count", "final_public_price_pnl_usd",
        "final_return_on_allocated_percent", "budget_expansion_allowed_now",
        "paper_order_request_created", "real_order_request_created", "real_order_submitted", "live_trading",
        "r58_0_passed", "next_step_allowed", "blocker_summary",
    ]:
        print(f"{key}={report[key]}")
    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--operator-id", default="LOCAL_OPERATOR")
    parser.add_argument("--cycles", type=int, default=72)
    parser.add_argument("--hours", type=float, default=72.0)
    parser.add_argument("--sleep-seconds", type=float, default=0.0)
    parser.add_argument("--allow-public-network", action="store_true")
    args = parser.parse_args(argv)
    run_review(
        operator_id=args.operator_id,
        cycles=args.cycles,
        hours=args.hours,
        allow_public_network=args.allow_public_network,
        sleep_seconds=args.sleep_seconds,
        overwrite=args.overwrite,
        progress=args.progress,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
