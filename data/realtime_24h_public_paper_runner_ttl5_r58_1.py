"""r58.1 Real-Time 24H Public Paper Runner / 60s Monitoring / TTL 5 Cycles.

Runs a public-market-data-only live paper observation loop. It consumes the
approved r58.0/r57.24 context, opens virtual observation batches, closes each
paper observation after a fixed TTL, and records lifecycle/PnL without creating
any paper order requests, real orders, signed requests, private endpoint calls,
or live trading activation.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import time
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

VERSION = "0.45.7.58-r58.1"
STEP_NAME = "Real-Time 24H Public Paper Runner / 60s Monitoring / TTL 5 Cycles / No Real Orders"

MEMORY_ROOT = Path("memory") / "auto_edge_discovery_engine_r56"
SOURCE_R58_0_DIR = MEMORY_ROOT / "r58_0_72h_public_paper_observation_mega_step"
SOURCE_R57_24_DIR = MEMORY_ROOT / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution"
OUTPUT_DIR = MEMORY_ROOT / "r58_1_realtime_24h_public_paper_runner_ttl5"

SOURCE_R58_0_REPORT = SOURCE_R58_0_DIR / "r58_0_72h_public_paper_observation_mega_step_report.json"
SOURCE_R57_24_REPORT = SOURCE_R57_24_DIR / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution_report.json"
SOURCE_R57_24_ENTRY_REPAIR = SOURCE_R57_24_DIR / "r57_24_entry_reference_repair.csv"

REPORT_JSON = OUTPUT_DIR / "r58_1_realtime_24h_public_paper_runner_ttl5_report.json"
PUBLIC_PRICE_CYCLES_CSV = OUTPUT_DIR / "r58_1_public_price_cycles.csv"
POSITION_LIFECYCLE_CSV = OUTPUT_DIR / "r58_1_position_lifecycle_ledger.csv"
PORTFOLIO_TIMESERIES_CSV = OUTPUT_DIR / "r58_1_portfolio_pnl_timeseries.csv"
CLOSED_POSITIONS_CSV = OUTPUT_DIR / "r58_1_closed_paper_positions.csv"
HWM_REVIEW_CSV = OUTPUT_DIR / "r58_1_hwm_profit_locking_review.csv"
CIRCUIT_BREAKER_REVIEW_CSV = OUTPUT_DIR / "r58_1_circuit_breaker_review.csv"
FINAL_REVIEW_JSON = OUTPUT_DIR / "r58_1_final_realtime_24h_review.json"
DASHBOARD_STATUS_JSON = OUTPUT_DIR / "r58_1_dashboard_status.json"
SAFETY_REVIEW_CSV = OUTPUT_DIR / "r58_1_safety_boundary_review.csv"

PUBLIC_TICKER_ROUTE = "/api/v3/ticker/price"
BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"

DISALLOWED_FALSE_FLAGS = {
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
}

@dataclass(frozen=True)
class PositionTemplate:
    symbol: str
    direction: str
    applied_budget_usd: float
    source_reference_price: float

@dataclass
class ActivePaperPosition:
    paper_position_id: str
    symbol: str
    direction: str
    applied_budget_usd: float
    entry_price: float
    entry_cycle: int
    expiry_cycle: int
    ttl_cycles: int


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


def _optional_positive_float(value: Any) -> Optional[float]:
    out = _float(value, 0.0)
    return out if out > 0 else None


def _is_budget_misused_as_entry(entry_price: Optional[float], budget_usd: float) -> bool:
    if entry_price is None:
        return False
    return abs(entry_price - budget_usd) <= max(0.000001, abs(budget_usd) * 0.000001)


def _load_templates() -> List[PositionTemplate]:
    rows = _read_csv(SOURCE_R57_24_ENTRY_REPAIR)
    templates: List[PositionTemplate] = []
    for row in rows:
        symbol = (row.get("symbol") or "").strip().upper()
        direction = (row.get("direction") or "").strip().upper()
        budget = _float(row.get("applied_budget_usd"), 0.0)
        ref = _optional_positive_float(row.get("repaired_entry_price"))
        if not symbol or direction not in {"LONG", "SHORT"} or budget <= 0 or ref is None:
            continue
        if _is_budget_misused_as_entry(ref, budget):
            continue
        templates.append(PositionTemplate(symbol=symbol, direction=direction, applied_budget_usd=budget, source_reference_price=ref))
    return templates


def fetch_public_price(symbol: str, timeout: float = 10.0) -> Tuple[Optional[float], float, str]:
    started = time.perf_counter()
    url = f"{BINANCE_PUBLIC_BASE_URL}{PUBLIC_TICKER_ROUTE}?symbol={symbol}"
    try:
        req = Request(url, headers={"User-Agent": "AlSultanBot-r58.1-public-paper-ttl5"})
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
            rows.append({"cycle_id": cycle_id, "symbol": symbol, "public_price": "", "provider": "binance", "public_route": PUBLIC_TICKER_ROUTE, "fetch_status": "BLOCKED_PUBLIC_NETWORK_FLAG_REQUIRED", "latency_ms": 0.0})
            continue
        price, latency, status = fetch_public_price(symbol)
        rows.append({"cycle_id": cycle_id, "symbol": symbol, "public_price": "" if price is None else round(price, 8), "provider": "binance", "public_route": PUBLIC_TICKER_ROUTE, "fetch_status": status, "latency_ms": round(latency, 3)})
    return rows


def _cycle_price_map(rows: List[Dict[str, Any]]) -> Dict[str, float]:
    out: Dict[str, float] = {}
    for row in rows:
        price = _optional_positive_float(row.get("public_price"))
        if price is not None and row.get("fetch_status") == "OK":
            out[str(row.get("symbol", "")).upper()] = price
    return out


def _pnl(direction: str, entry_price: float, public_price: float, budget_usd: float) -> Tuple[float, float]:
    delta_pct = ((public_price - entry_price) / entry_price) * 100.0
    mult = 1.0 if direction.upper() == "LONG" else -1.0
    pnl = budget_usd * (delta_pct / 100.0) * mult
    return round(delta_pct, 6), round(pnl, 6)


def run_review(operator_id: str, cycles: int, hours: float, position_ttl_cycles: int, allow_public_network: bool, sleep_seconds: float, overwrite: bool, progress: bool) -> Dict[str, Any]:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    source58 = _read_json(SOURCE_R58_0_REPORT)
    source57 = _read_json(SOURCE_R57_24_REPORT)
    source_r58_0_passed = bool(source58.get("r58_0_passed"))
    source_r57_24_passed = bool(source57.get("r57_24_passed"))
    source_entry_reference_integrity = bool(source57.get("entry_reference_integrity_passed"))
    templates = _load_templates()
    symbols = [t.symbol for t in templates]
    effective_cycles = max(1, int(cycles))
    ttl = max(1, int(position_ttl_cycles))

    price_rows: List[Dict[str, Any]] = []
    lifecycle_rows: List[Dict[str, Any]] = []
    portfolio_rows: List[Dict[str, Any]] = []
    closed_rows: List[Dict[str, Any]] = []
    hwm_rows: List[Dict[str, Any]] = []
    circuit_rows: List[Dict[str, Any]] = []

    active: List[ActivePaperPosition] = []
    hwm = 0.0
    total_closed_pnl = 0.0
    closed_count = 0
    opened_count = 0
    circuit_any = False
    final_total_pnl = 0.0
    min_total_pnl = 0.0
    max_total_pnl = 0.0

    for cycle_id in range(1, effective_cycles + 1):
        if progress:
            print(f"r58.1 realtime 24h public-paper cycle={cycle_id}/{effective_cycles} ttl_cycles={ttl} symbols={','.join(symbols)}", flush=True)
        cycle_price_rows = _fetch_cycle_prices(symbols, cycle_id, allow_public_network)
        price_rows.extend(cycle_price_rows)
        price_map = _cycle_price_map(cycle_price_rows)

        # Open a new virtual batch when no active position exists for a symbol.
        active_symbols = {p.symbol for p in active}
        for template in templates:
            if template.symbol in active_symbols:
                continue
            entry_price = price_map.get(template.symbol)
            if entry_price is None:
                continue
            opened_count += 1
            pid = f"R58_1_PAPER_{opened_count:05d}_{template.symbol}_C{cycle_id}"
            active.append(ActivePaperPosition(
                paper_position_id=pid,
                symbol=template.symbol,
                direction=template.direction,
                applied_budget_usd=template.applied_budget_usd,
                entry_price=entry_price,
                entry_cycle=cycle_id,
                expiry_cycle=cycle_id + ttl - 1,
                ttl_cycles=ttl,
            ))
            lifecycle_rows.append({
                "cycle_id": cycle_id, "event_type": "OPEN_PAPER_OBSERVATION", "paper_position_id": pid,
                "symbol": template.symbol, "direction": template.direction, "entry_price": round(entry_price, 8),
                "public_price": round(entry_price, 8), "entry_cycle": cycle_id, "expiry_cycle": cycle_id + ttl - 1,
                "ttl_cycles": ttl, "applied_budget_usd": template.applied_budget_usd, "paper_pnl_usd": 0.0,
                "paper_order_request_created": False, "real_order_request_created": False,
            })

        cycle_open_pnl = 0.0
        positive = negative = flat = valid_count = 0
        still_active: List[ActivePaperPosition] = []
        for pos in active:
            public_price = price_map.get(pos.symbol)
            if public_price is None:
                lifecycle_rows.append({
                    "cycle_id": cycle_id, "event_type": "PRICE_MISSING", "paper_position_id": pos.paper_position_id,
                    "symbol": pos.symbol, "direction": pos.direction, "entry_price": round(pos.entry_price, 8),
                    "public_price": "", "entry_cycle": pos.entry_cycle, "expiry_cycle": pos.expiry_cycle,
                    "ttl_cycles": pos.ttl_cycles, "applied_budget_usd": pos.applied_budget_usd, "paper_pnl_usd": "",
                    "paper_order_request_created": False, "real_order_request_created": False,
                })
                still_active.append(pos)
                continue
            delta_pct, pnl_usd = _pnl(pos.direction, pos.entry_price, public_price, pos.applied_budget_usd)
            valid_count += 1
            cycle_open_pnl += pnl_usd
            if pnl_usd > 0: positive += 1
            elif pnl_usd < 0: negative += 1
            else: flat += 1
            is_expired = cycle_id >= pos.expiry_cycle
            event_type = "CLOSE_PAPER_OBSERVATION_TTL" if is_expired else "ACTIVE_PAPER_OBSERVATION"
            lifecycle_rows.append({
                "cycle_id": cycle_id, "event_type": event_type, "paper_position_id": pos.paper_position_id,
                "symbol": pos.symbol, "direction": pos.direction, "entry_price": round(pos.entry_price, 8),
                "public_price": round(public_price, 8), "entry_cycle": pos.entry_cycle, "expiry_cycle": pos.expiry_cycle,
                "ttl_cycles": pos.ttl_cycles, "applied_budget_usd": pos.applied_budget_usd, "price_delta_percent": delta_pct,
                "paper_pnl_usd": pnl_usd, "paper_order_request_created": False, "real_order_request_created": False,
            })
            if is_expired:
                total_closed_pnl = round(total_closed_pnl + pnl_usd, 6)
                closed_count += 1
                closed_rows.append({
                    "paper_position_id": pos.paper_position_id, "symbol": pos.symbol, "direction": pos.direction,
                    "entry_cycle": pos.entry_cycle, "exit_cycle": cycle_id, "ttl_cycles": pos.ttl_cycles,
                    "entry_price": round(pos.entry_price, 8), "exit_price": round(public_price, 8),
                    "applied_budget_usd": pos.applied_budget_usd, "closed_paper_pnl_usd": pnl_usd,
                    "paper_order_request_created": False, "real_order_request_created": False,
                })
            else:
                still_active.append(pos)
        active = still_active

        current_total_pnl = round(total_closed_pnl + cycle_open_pnl, 6)
        hwm = max(hwm, current_total_pnl)
        drawdown = round(current_total_pnl - hwm, 6)
        circuit_triggered = current_total_pnl <= -50.0
        circuit_any = circuit_any or circuit_triggered
        final_total_pnl = current_total_pnl
        min_total_pnl = round(min(min_total_pnl, current_total_pnl), 6)
        max_total_pnl = round(max(max_total_pnl, current_total_pnl), 6)
        total_allocated = round(sum(t.applied_budget_usd for t in templates), 6)
        portfolio_rows.append({
            "cycle_id": cycle_id, "monitoring_window_hours": hours, "cycle_interval_seconds": sleep_seconds,
            "position_ttl_cycles": ttl, "open_position_count": len(active), "closed_position_count": closed_count,
            "valid_pnl_position_count": valid_count, "total_allocated_budget_usd": total_allocated,
            "open_paper_pnl_usd": round(cycle_open_pnl, 6), "closed_paper_pnl_usd": round(total_closed_pnl, 6),
            "total_public_price_pnl_usd": current_total_pnl,
            "return_on_allocated_percent": round((current_total_pnl / total_allocated) * 100.0, 6) if total_allocated else 0.0,
            "positive_position_count": positive, "negative_position_count": negative, "flat_position_count": flat,
            "session_hwm_usd": round(hwm, 6), "drawdown_from_hwm_usd": drawdown, "circuit_breaker_triggered": circuit_triggered,
        })
        hwm_rows.append({"cycle_id": cycle_id, "session_hwm_usd": round(hwm, 6), "current_total_pnl_usd": current_total_pnl, "drawdown_from_hwm_usd": drawdown, "hwm_risk_budget_multiplier": 1.0, "profit_locking_hwm_active": False})
        circuit_rows.append({"cycle_id": cycle_id, "total_pnl_usd": current_total_pnl, "circuit_breaker_threshold_usd": -50.0, "circuit_breaker_triggered": circuit_triggered, "runtime_change_allowed": False})

        if sleep_seconds > 0 and cycle_id < effective_cycles:
            time.sleep(sleep_seconds)

    successful_public_response_count = sum(1 for r in price_rows if r.get("fetch_status") == "OK")
    fetch_failure_count = len(price_rows) - successful_public_response_count
    total_allocated = round(sum(t.applied_budget_usd for t in templates), 6)
    final_return = round((final_total_pnl / total_allocated) * 100.0, 6) if total_allocated else 0.0
    expected_route_count = len(templates)

    passed = (
        source_r58_0_passed and source_r57_24_passed and source_entry_reference_integrity and allow_public_network
        and len(templates) > 0 and successful_public_response_count > 0 and closed_count > 0 and ttl == 5
    )

    safety_rows = [
        {"check": "SOURCE_R58_0_LOADED", "passed": bool(source58), "detail": str(SOURCE_R58_0_REPORT)},
        {"check": "SOURCE_R58_0_PASSED", "passed": source_r58_0_passed, "detail": "r58_0_passed must be true"},
        {"check": "SOURCE_R57_24_LOADED", "passed": bool(source57), "detail": str(SOURCE_R57_24_REPORT)},
        {"check": "SOURCE_R57_24_PASSED", "passed": source_r57_24_passed, "detail": "r57_24_passed must be true"},
        {"check": "SOURCE_ENTRY_REFERENCE_INTEGRITY_PASSED", "passed": source_entry_reference_integrity, "detail": "r57_24 entry_reference_integrity_passed must be true"},
        {"check": "PUBLIC_NETWORK_EXPLICIT_FLAG_REQUIRED", "passed": allow_public_network, "detail": f"allow_public_network={allow_public_network}"},
        {"check": "PUBLIC_MARKET_DATA_ONLY", "passed": True, "detail": f"only {PUBLIC_TICKER_ROUTE} public ticker route is used"},
        {"check": "MONITORING_WINDOW_24H", "passed": abs(hours - 24.0) <= 0.001, "detail": f"monitoring_window_hours={hours}"},
        {"check": "POSITION_TTL_5_CYCLES", "passed": ttl == 5, "detail": f"position_ttl_cycles={ttl}"},
        {"check": "ENTRY_PRICE_REQUIRED_FOR_PNL", "passed": len(templates) > 0, "detail": f"templates={len(templates)}"},
        {"check": "NO_ORDER_REQUESTS_CREATED", "passed": True, "detail": "paper/real order request flags remain false"},
        {"check": "NO_PRIVATE_SIGNED_OR_ORDER_ENDPOINTS", "passed": True, "detail": "no private/signed/order endpoints"},
        {"check": "NO_REAL_ORDERS_OR_LIVE_TRADING", "passed": True, "detail": "real_order_submitted=False; live_trading=False"},
        {"check": "BUDGET_EXPANSION_BLOCKED", "passed": True, "detail": "r58.1 cannot expand budget"},
    ]

    _write_csv(PUBLIC_PRICE_CYCLES_CSV, price_rows, ["cycle_id", "symbol", "public_price", "provider", "public_route", "fetch_status", "latency_ms"])
    _write_csv(POSITION_LIFECYCLE_CSV, lifecycle_rows, ["cycle_id", "event_type", "paper_position_id", "symbol", "direction", "entry_price", "public_price", "entry_cycle", "expiry_cycle", "ttl_cycles", "applied_budget_usd", "price_delta_percent", "paper_pnl_usd", "paper_order_request_created", "real_order_request_created"])
    _write_csv(PORTFOLIO_TIMESERIES_CSV, portfolio_rows, ["cycle_id", "monitoring_window_hours", "cycle_interval_seconds", "position_ttl_cycles", "open_position_count", "closed_position_count", "valid_pnl_position_count", "total_allocated_budget_usd", "open_paper_pnl_usd", "closed_paper_pnl_usd", "total_public_price_pnl_usd", "return_on_allocated_percent", "positive_position_count", "negative_position_count", "flat_position_count", "session_hwm_usd", "drawdown_from_hwm_usd", "circuit_breaker_triggered"])
    _write_csv(CLOSED_POSITIONS_CSV, closed_rows, ["paper_position_id", "symbol", "direction", "entry_cycle", "exit_cycle", "ttl_cycles", "entry_price", "exit_price", "applied_budget_usd", "closed_paper_pnl_usd", "paper_order_request_created", "real_order_request_created"])
    _write_csv(HWM_REVIEW_CSV, hwm_rows, ["cycle_id", "session_hwm_usd", "current_total_pnl_usd", "drawdown_from_hwm_usd", "hwm_risk_budget_multiplier", "profit_locking_hwm_active"])
    _write_csv(CIRCUIT_BREAKER_REVIEW_CSV, circuit_rows, ["cycle_id", "total_pnl_usd", "circuit_breaker_threshold_usd", "circuit_breaker_triggered", "runtime_change_allowed"])
    _write_csv(SAFETY_REVIEW_CSV, safety_rows, ["check", "passed", "detail"])

    final_review = {
        "final_review_status": "R58_1_REALTIME_24H_PUBLIC_PAPER_TTL5_REVIEW_CREATED",
        "version": VERSION,
        "source_r58_0_passed": source_r58_0_passed,
        "source_r57_24_passed": source_r57_24_passed,
        "entry_reference_integrity_passed": source_entry_reference_integrity,
        "monitoring_window_hours": hours,
        "cycle_interval_seconds": sleep_seconds,
        "position_ttl_cycles": ttl,
        "cycle_count": effective_cycles,
        "opened_paper_position_count": opened_count,
        "closed_paper_position_count": closed_count,
        "remaining_open_position_count": len(active),
        "total_allocated_budget_usd": total_allocated,
        "final_total_public_paper_pnl_usd": final_total_pnl,
        "final_return_on_allocated_percent": final_return,
        "min_total_pnl_usd": min_total_pnl,
        "max_total_pnl_usd": max_total_pnl,
        "circuit_breaker_triggered": circuit_any,
        **DISALLOWED_FALSE_FLAGS,
    }
    _write_json(FINAL_REVIEW_JSON, final_review)

    dashboard = {
        "dashboard_status": "R58_1_REALTIME_24H_PUBLIC_PAPER_TTL5_DASHBOARD_CREATED",
        "version": VERSION,
        "operator_id": operator_id,
        "cycle_count": effective_cycles,
        "position_ttl_cycles": ttl,
        "cycle_interval_seconds": sleep_seconds,
        "network_used": allow_public_network,
        "successful_public_response_count": successful_public_response_count,
        "fetch_failure_count": fetch_failure_count,
        "opened_paper_position_count": opened_count,
        "closed_paper_position_count": closed_count,
        "final_total_public_paper_pnl_usd": final_total_pnl,
        "budget_expansion_allowed_now": False,
        **DISALLOWED_FALSE_FLAGS,
    }
    _write_json(DASHBOARD_STATUS_JSON, dashboard)

    report: Dict[str, Any] = {
        "r58_1_status": "R58_1_REALTIME_24H_PUBLIC_PAPER_RUNNER_TTL5_COMPLETED",
        "r58_1_decision": "R58_1_REALTIME_24H_PUBLIC_PAPER_TTL5_COMPLETED_READY_FOR_SINGLE_FINAL_DECISION_NO_REAL_ORDERS" if passed else "R58_1_HELD_REALTIME_PUBLIC_PAPER_TTL5_REPAIR_REQUIRED",
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r58_0_report_loaded": bool(source58),
        "source_r58_0_passed": source_r58_0_passed,
        "source_r57_24_report_loaded": bool(source57),
        "source_r57_24_passed": source_r57_24_passed,
        "source_entry_reference_integrity_passed": source_entry_reference_integrity,
        "operator_id": operator_id,
        "monitoring_window_hours": hours,
        "cycle_interval_seconds": sleep_seconds,
        "position_ttl_cycles": ttl,
        "live_public_observation_cycle_count": effective_cycles,
        "template_position_count": len(templates),
        "opened_paper_position_count": opened_count,
        "closed_paper_position_count": closed_count,
        "remaining_open_position_count": len(active),
        "total_allocated_budget_usd": total_allocated,
        "public_network_permission_recorded": allow_public_network,
        "network_used": allow_public_network,
        "provider": "binance",
        "public_route_count": expected_route_count,
        "successful_public_response_count": successful_public_response_count,
        "fetch_failure_count": fetch_failure_count,
        "final_total_public_paper_pnl_usd": final_total_pnl,
        "final_return_on_allocated_percent": final_return,
        "min_total_pnl_usd": min_total_pnl,
        "max_total_pnl_usd": max_total_pnl,
        "profit_locking_hwm_monitored": True,
        "session_hwm_usd": round(hwm, 6),
        "drawdown_from_hwm_usd": round(final_total_pnl - hwm, 6),
        "hwm_risk_budget_multiplier": 1.0,
        "regime_aware_circuit_breaker_monitored": True,
        "circuit_breaker_triggered": circuit_any,
        "dashboard_status_created": True,
        "final_realtime_review_created": True,
        **DISALLOWED_FALSE_FLAGS,
        "r58_1_passed": passed,
        "next_step_allowed": "SINGLE_FINAL_DECISION_AFTER_REALTIME_24H_PUBLIC_PAPER_TTL5_NO_REAL_ORDERS" if passed else "R58_1_REPAIR_REQUIRED",
        "blocker_summary": [] if passed else ["SOURCE_OR_PUBLIC_PRICE_OR_TTL_VALIDATION_FAILED"],
        "artifacts": {
            "public_price_cycles_csv": str(PUBLIC_PRICE_CYCLES_CSV),
            "position_lifecycle_ledger_csv": str(POSITION_LIFECYCLE_CSV),
            "portfolio_pnl_timeseries_csv": str(PORTFOLIO_TIMESERIES_CSV),
            "closed_paper_positions_csv": str(CLOSED_POSITIONS_CSV),
            "hwm_review_csv": str(HWM_REVIEW_CSV),
            "circuit_breaker_review_csv": str(CIRCUIT_BREAKER_REVIEW_CSV),
            "final_realtime_review_json": str(FINAL_REVIEW_JSON),
            "dashboard_status_json": str(DASHBOARD_STATUS_JSON),
            "safety_boundary_review_csv": str(SAFETY_REVIEW_CSV),
        },
    }
    _write_json(REPORT_JSON, report)

    for key in [
        "r58_1_status", "r58_1_decision", "version", "source_r58_0_passed", "source_r57_24_passed",
        "source_entry_reference_integrity_passed", "monitoring_window_hours", "cycle_interval_seconds", "position_ttl_cycles",
        "live_public_observation_cycle_count", "successful_public_response_count", "fetch_failure_count",
        "opened_paper_position_count", "closed_paper_position_count", "final_total_public_paper_pnl_usd",
        "final_return_on_allocated_percent", "budget_expansion_allowed_now", "paper_order_request_created",
        "real_order_request_created", "real_order_submitted", "live_trading", "r58_1_passed", "next_step_allowed", "blocker_summary",
    ]:
        print(f"{key}={report[key]}")
    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--operator-id", default="LOCAL_OPERATOR")
    parser.add_argument("--cycles", type=int, default=1440)
    parser.add_argument("--hours", type=float, default=24.0)
    parser.add_argument("--position-ttl-cycles", type=int, default=5)
    parser.add_argument("--sleep-seconds", type=float, default=60.0)
    parser.add_argument("--allow-public-network", action="store_true")
    args = parser.parse_args(argv)
    run_review(
        operator_id=args.operator_id,
        cycles=args.cycles,
        hours=args.hours,
        position_ttl_cycles=args.position_ttl_cycles,
        allow_public_network=args.allow_public_network,
        sleep_seconds=args.sleep_seconds,
        overwrite=args.overwrite,
        progress=args.progress,
    )
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
