"""
AlSultanBot r58.1-r2 — Clean 24H Public Paper Runner Restoration
Paper Only / Binance Public Data Only / No Real Credentials / No Orders

Purpose:
- Restore a clean 24h public-paper runner path after the invalid r58.1 TTL5 smoke run.
- Keep PnL accounting clean: open PnL + closed PnL = total PnL, with no double counting on close cycles.
- Allow controlled re-entry only after a position is actually closed and only inside the fixed paper budget.
- Treat short smoke runs as diagnostics only, never as approval evidence.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import time
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "0.45.7.58-r58.1-r2"
STEP_NAME = "Clean 24H Public Paper Runner Restoration"
DEFAULT_OUTPUT_DIR = Path(
    "memory/auto_edge_discovery_engine_r56/r58_1_r2_clean_24h_public_paper_runner_restoration"
)
BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"
BINANCE_PUBLIC_TICKER_PRICE_ROUTE = "/api/v3/ticker/price"
DEFAULT_SYMBOLS = ("BTCUSDT", "BNBUSDT", "SOLUSDT")
DEFAULT_BUDGET_SPLIT = {"BTCUSDT": 0.50, "BNBUSDT": 0.25, "SOLUSDT": 0.25}
DIRECTION_LONG = "LONG"
DIRECTION_SHORT = "SHORT"

# Approval evidence must be a real 24h-style run, not a 5-cycle smoke.
MIN_APPROVAL_HOURS = 24.0
MIN_APPROVAL_CYCLES = 120

FORBIDDEN_ROUTE_MARKERS = (
    "/api/v3/order",
    "/api/v3/account",
    "/api/v3/myTrades",
    "/api/v3/openOrders",
    "/sapi/",
    "/fapi/v1/order",
    "/fapi/v2/account",
    "/fapi/v1/account",
)
FORBIDDEN_ENV_MARKERS = (
    "BINANCE_API_KEY",
    "BINANCE_SECRET_KEY",
    "BINANCE_API_SECRET",
    "BYBIT_API_KEY",
    "BYBIT_SECRET_KEY",
)


@dataclass
class PublicFetchRecord:
    cycle_id: int
    symbol: str
    route: str
    status: str
    price: Optional[float]
    error: str = ""


@dataclass
class PaperPosition:
    paper_position_id: str
    symbol: str
    direction: str
    entry_cycle: int
    entry_price: float
    applied_budget_usd: float
    open: bool = True
    exit_cycle: Optional[int] = None
    exit_price: Optional[float] = None
    closed_paper_pnl_usd: float = 0.0
    close_reason: str = ""
    paper_order_request_created: bool = False
    real_order_request_created: bool = False

    def quantity(self) -> float:
        if self.entry_price <= 0:
            return 0.0
        return self.applied_budget_usd / self.entry_price

    def pnl_at_price(self, price: Optional[float]) -> float:
        if price is None or price <= 0:
            return 0.0
        qty = self.quantity()
        if self.direction == DIRECTION_LONG:
            return (price - self.entry_price) * qty
        if self.direction == DIRECTION_SHORT:
            return (self.entry_price - price) * qty
        raise ValueError(f"Unsupported direction: {self.direction}")

    def pnl_pct_at_price(self, price: Optional[float]) -> float:
        if self.applied_budget_usd <= 0:
            return 0.0
        return (self.pnl_at_price(price) / self.applied_budget_usd) * 100.0

    def close(self, cycle_id: int, price: float, reason: str) -> None:
        if not self.open:
            return
        self.exit_cycle = cycle_id
        self.exit_price = float(price)
        self.closed_paper_pnl_usd = round(self.pnl_at_price(price), 6)
        self.close_reason = reason
        self.open = False


@dataclass
class RuntimeConfig:
    operator_id: str
    allow_public_network: bool
    symbols: List[str]
    total_budget_usd: float
    max_positions: int
    hours: float
    cycles: int
    sleep_seconds: float
    output_dir: Path
    progress: bool
    overwrite: bool
    close_at_end: bool
    enable_reentry: bool
    enable_controlled_exits: bool
    take_profit_pct: Optional[float]
    stop_loss_pct: Optional[float]
    max_position_age_cycles: int
    offline_prices_path: Optional[Path]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def round6(value: float) -> float:
    if value == 0:
        return 0.0
    return round(float(value), 6)


def assert_public_route_only(route: str) -> None:
    for forbidden in FORBIDDEN_ROUTE_MARKERS:
        if forbidden in route:
            raise RuntimeError(f"Forbidden non-public/private/order route blocked: {route}")


def detect_real_credentials_loaded() -> bool:
    return any(os.environ.get(name) for name in FORBIDDEN_ENV_MARKERS)


def safe_float(value: object) -> Optional[float]:
    try:
        price = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if not math.isfinite(price) or price <= 0:
        return None
    return price


def read_offline_price_book(path: Optional[Path]) -> Dict[str, List[float]]:
    if path is None:
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Offline price fixture must be a JSON object: {symbol: [prices...]}")
    book: Dict[str, List[float]] = {}
    for symbol, values in payload.items():
        if not isinstance(values, list) or not values:
            raise ValueError(f"Offline prices for {symbol} must be a non-empty list")
        parsed = [safe_float(v) for v in values]
        if any(v is None for v in parsed):
            raise ValueError(f"Offline prices for {symbol} contain invalid values")
        book[str(symbol).upper()] = [float(v) for v in parsed if v is not None]
    return book


def fetch_public_price(symbol: str, allow_public_network: bool, cycle_id: int) -> Tuple[Optional[float], PublicFetchRecord]:
    route = f"{BINANCE_PUBLIC_TICKER_PRICE_ROUTE}?symbol={urllib.parse.quote(symbol)}"
    assert_public_route_only(route)
    if not allow_public_network:
        return None, PublicFetchRecord(cycle_id, symbol, route, "NETWORK_NOT_ALLOWED", None, "allow_public_network=false")
    url = f"{BINANCE_PUBLIC_BASE_URL}{route}"
    req = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r58.1-r2-public-paper/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=10) as response:  # nosec - public market data only
            body = response.read().decode("utf-8")
        payload = json.loads(body)
        price = safe_float(payload.get("price"))
        status = "OK" if price is not None else "INVALID_PRICE"
        return price, PublicFetchRecord(cycle_id, symbol, route, status, price, "" if price is not None else body[:120])
    except Exception as exc:  # pragma: no cover - network conditions vary
        return None, PublicFetchRecord(cycle_id, symbol, route, "FETCH_ERROR", None, str(exc)[:240])


def get_cycle_prices(
    symbols: Sequence[str],
    cycle_id: int,
    allow_public_network: bool,
    offline_price_book: Dict[str, List[float]],
) -> Tuple[Dict[str, Optional[float]], List[PublicFetchRecord]]:
    prices: Dict[str, Optional[float]] = {}
    records: List[PublicFetchRecord] = []
    for symbol in symbols:
        symbol = symbol.upper().strip()
        if offline_price_book:
            sequence = offline_price_book.get(symbol)
            if not sequence:
                prices[symbol] = None
                records.append(PublicFetchRecord(cycle_id, symbol, "OFFLINE_FIXTURE", "MISSING_SYMBOL", None, ""))
            else:
                idx = min(max(cycle_id - 1, 0), len(sequence) - 1)
                prices[symbol] = sequence[idx]
                records.append(PublicFetchRecord(cycle_id, symbol, "OFFLINE_FIXTURE", "OK", sequence[idx], ""))
        else:
            price, record = fetch_public_price(symbol, allow_public_network, cycle_id)
            prices[symbol] = price
            records.append(record)
    return prices, records


def initial_budget_for_symbol(symbol: str, total_budget_usd: float, symbols: Sequence[str]) -> float:
    if symbol in DEFAULT_BUDGET_SPLIT:
        return round6(total_budget_usd * DEFAULT_BUDGET_SPLIT[symbol])
    return round6(total_budget_usd / max(len(symbols), 1))


def open_new_position(
    positions: List[PaperPosition],
    symbol: str,
    price: float,
    cycle_id: int,
    total_budget_usd: float,
    symbols: Sequence[str],
) -> PaperPosition:
    sequence = 1 + sum(1 for pos in positions if pos.symbol == symbol)
    paper_position_id = f"R58_1_R2_PAPER_{sequence:05d}_{symbol}_C{cycle_id}"
    pos = PaperPosition(
        paper_position_id=paper_position_id,
        symbol=symbol,
        direction=DIRECTION_LONG,
        entry_cycle=cycle_id,
        entry_price=float(price),
        applied_budget_usd=initial_budget_for_symbol(symbol, total_budget_usd, symbols),
    )
    positions.append(pos)
    return pos


def should_close_position(
    pos: PaperPosition,
    current_price: Optional[float],
    cycle_id: int,
    enable_controlled_exits: bool,
    take_profit_pct: Optional[float],
    stop_loss_pct: Optional[float],
    max_position_age_cycles: int,
) -> Tuple[bool, str]:
    if not pos.open or current_price is None:
        return False, ""
    if not enable_controlled_exits:
        return False, ""
    pnl_pct = pos.pnl_pct_at_price(current_price)
    if take_profit_pct is not None and pnl_pct >= take_profit_pct:
        return True, "TAKE_PROFIT_PCT"
    if stop_loss_pct is not None and pnl_pct <= -abs(stop_loss_pct):
        return True, "STOP_LOSS_PCT"
    if max_position_age_cycles > 0 and (cycle_id - pos.entry_cycle + 1) >= max_position_age_cycles:
        return True, "MAX_POSITION_AGE_CYCLES"
    return False, ""


def validate_accounting_row(row: Dict[str, object], tolerance: float = 1e-6) -> None:
    open_count = int(row["open_position_count"])
    open_pnl = float(row["open_paper_pnl_usd"])
    closed_pnl = float(row["closed_paper_pnl_usd"])
    total_pnl = float(row["total_public_price_pnl_usd"])
    if open_count == 0 and abs(open_pnl) > tolerance:
        raise AssertionError("Accounting invariant failed: open_pnl must be 0 when open_position_count is 0")
    if abs((open_pnl + closed_pnl) - total_pnl) > tolerance:
        raise AssertionError("Accounting invariant failed: total_pnl must equal open_pnl + closed_pnl")


def build_portfolio_row(
    cycle_id: int,
    config: RuntimeConfig,
    positions: Sequence[PaperPosition],
    current_prices: Dict[str, Optional[float]],
    hwm_usd: float,
) -> Tuple[Dict[str, object], float]:
    open_positions = [p for p in positions if p.open]
    closed_positions = [p for p in positions if not p.open]
    open_pnl = round6(sum(p.pnl_at_price(current_prices.get(p.symbol)) for p in open_positions))
    closed_pnl = round6(sum(p.closed_paper_pnl_usd for p in closed_positions))
    total_pnl = round6(open_pnl + closed_pnl)
    new_hwm = max(hwm_usd, total_pnl)
    valid_pnl_position_count = sum(1 for p in positions if current_prices.get(p.symbol) is not None or not p.open)
    positive_count = 0
    negative_count = 0
    flat_count = 0
    for p in positions:
        pnl = p.closed_paper_pnl_usd if not p.open else p.pnl_at_price(current_prices.get(p.symbol))
        if pnl > 0:
            positive_count += 1
        elif pnl < 0:
            negative_count += 1
        else:
            flat_count += 1
    row: Dict[str, object] = {
        "cycle_id": cycle_id,
        "timestamp_utc": utc_now_iso(),
        "monitoring_window_hours": config.hours,
        "cycle_interval_seconds": config.sleep_seconds,
        "approval_eligible_runtime_hours": config.hours >= MIN_APPROVAL_HOURS,
        "approval_eligible_cycle_count": config.cycles >= MIN_APPROVAL_CYCLES,
        "open_position_count": len(open_positions),
        "closed_position_count": len(closed_positions),
        "valid_pnl_position_count": valid_pnl_position_count,
        "total_allocated_budget_usd": round6(sum(p.applied_budget_usd for p in positions)),
        "open_paper_pnl_usd": open_pnl,
        "closed_paper_pnl_usd": closed_pnl,
        "total_public_price_pnl_usd": total_pnl,
        "return_on_allocated_percent": round6((total_pnl / config.total_budget_usd) * 100.0 if config.total_budget_usd else 0.0),
        "positive_position_count": positive_count,
        "negative_position_count": negative_count,
        "flat_position_count": flat_count,
        "session_hwm_usd": round6(new_hwm),
        "drawdown_from_hwm_usd": round6(total_pnl - new_hwm),
        "circuit_breaker_triggered": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
    }
    validate_accounting_row(row)
    return row, new_hwm


def write_csv(path: Path, rows: Sequence[Dict[str, object]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def position_to_row(pos: PaperPosition) -> Dict[str, object]:
    return {
        "paper_position_id": pos.paper_position_id,
        "symbol": pos.symbol,
        "direction": pos.direction,
        "entry_cycle": pos.entry_cycle,
        "exit_cycle": pos.exit_cycle if pos.exit_cycle is not None else "",
        "entry_price": pos.entry_price,
        "exit_price": pos.exit_price if pos.exit_price is not None else "",
        "applied_budget_usd": pos.applied_budget_usd,
        "closed_paper_pnl_usd": pos.closed_paper_pnl_usd,
        "close_reason": pos.close_reason,
        "paper_order_request_created": pos.paper_order_request_created,
        "real_order_request_created": pos.real_order_request_created,
    }


def write_artifacts(
    config: RuntimeConfig,
    positions: Sequence[PaperPosition],
    pnl_rows: Sequence[Dict[str, object]],
    fetch_records: Sequence[PublicFetchRecord],
    report: Dict[str, object],
) -> None:
    out = config.output_dir
    out.mkdir(parents=True, exist_ok=True)
    position_fields = [
        "paper_position_id",
        "symbol",
        "direction",
        "entry_cycle",
        "exit_cycle",
        "entry_price",
        "exit_price",
        "applied_budget_usd",
        "closed_paper_pnl_usd",
        "close_reason",
        "paper_order_request_created",
        "real_order_request_created",
    ]
    open_rows = [position_to_row(p) for p in positions if p.open]
    closed_rows = [position_to_row(p) for p in positions if not p.open]
    write_csv(out / "r58_1_r2_open_paper_positions.csv", open_rows, position_fields)
    write_csv(out / "r58_1_r2_closed_paper_positions.csv", closed_rows, position_fields)
    pnl_fields = [
        "cycle_id",
        "timestamp_utc",
        "monitoring_window_hours",
        "cycle_interval_seconds",
        "approval_eligible_runtime_hours",
        "approval_eligible_cycle_count",
        "open_position_count",
        "closed_position_count",
        "valid_pnl_position_count",
        "total_allocated_budget_usd",
        "open_paper_pnl_usd",
        "closed_paper_pnl_usd",
        "total_public_price_pnl_usd",
        "return_on_allocated_percent",
        "positive_position_count",
        "negative_position_count",
        "flat_position_count",
        "session_hwm_usd",
        "drawdown_from_hwm_usd",
        "circuit_breaker_triggered",
        "paper_order_request_created",
        "real_order_request_created",
    ]
    write_csv(out / "r58_1_r2_portfolio_pnl_timeseries.csv", pnl_rows, pnl_fields)
    fetch_fields = ["cycle_id", "symbol", "route", "status", "price", "error"]
    write_csv(out / "r58_1_r2_public_fetch_manifest.csv", [asdict(r) for r in fetch_records], fetch_fields)
    (out / "r58_1_r2_clean_24h_runner_report.json").write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    runtime_contract = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "paper_only": True,
        "public_data_only": True,
        "allowed_public_routes": [BINANCE_PUBLIC_TICKER_PRICE_ROUTE],
        "forbidden_private_order_routes": list(FORBIDDEN_ROUTE_MARKERS),
        "no_real_credentials_required": True,
        "no_private_endpoints": True,
        "no_signed_requests": True,
        "no_real_orders": True,
        "no_budget_expansion": True,
        "ttl5_smoke_runner_approval_disallowed": True,
        "accounting_invariant": "total_public_price_pnl_usd == open_paper_pnl_usd + closed_paper_pnl_usd; open_paper_pnl_usd == 0 when open_position_count == 0",
        "created_at_utc": utc_now_iso(),
    }
    (out / "r58_1_r2_runtime_contract.json").write_text(json.dumps(runtime_contract, indent=2, sort_keys=True), encoding="utf-8")


def run_restored_runner(config: RuntimeConfig) -> Dict[str, object]:
    if config.output_dir.exists() and config.overwrite:
        for child in config.output_dir.iterdir():
            if child.is_file():
                child.unlink()
    config.output_dir.mkdir(parents=True, exist_ok=True)

    offline_price_book = read_offline_price_book(config.offline_prices_path)
    network_used = bool(config.allow_public_network and not offline_price_book)
    positions: List[PaperPosition] = []
    pnl_rows: List[Dict[str, object]] = []
    fetch_records: List[PublicFetchRecord] = []
    hwm_usd = 0.0
    open_event_count = 0
    close_event_count = 0
    reentry_event_count = 0

    for cycle_id in range(1, config.cycles + 1):
        prices, records = get_cycle_prices(config.symbols, cycle_id, config.allow_public_network, offline_price_book)
        fetch_records.extend(records)

        # Close first, then re-enter. This prevents a close-cycle double count and makes re-entry explicit.
        for pos in list(positions):
            close_now, reason = should_close_position(
                pos,
                prices.get(pos.symbol),
                cycle_id,
                config.enable_controlled_exits,
                config.take_profit_pct,
                config.stop_loss_pct,
                config.max_position_age_cycles,
            )
            if close_now and prices.get(pos.symbol) is not None:
                pos.close(cycle_id, float(prices[pos.symbol]), reason)
                close_event_count += 1

        open_symbols = {p.symbol for p in positions if p.open}
        capacity = max(config.max_positions - len(open_symbols), 0)
        if cycle_id == 1 or config.enable_reentry:
            for symbol in config.symbols:
                if capacity <= 0:
                    break
                if symbol in open_symbols:
                    continue
                price = prices.get(symbol)
                if price is None or price <= 0:
                    continue
                # Fixed source-approved observation basket; this restoration step does not create new strategy tuning.
                new_pos = open_new_position(positions, symbol, price, cycle_id, config.total_budget_usd, config.symbols)
                open_event_count += 1
                if cycle_id > 1:
                    reentry_event_count += 1
                open_symbols.add(new_pos.symbol)
                capacity -= 1

        # Optional final close is executed before final accounting row so open_pnl is never double-counted.
        if config.close_at_end and cycle_id == config.cycles:
            for pos in list(positions):
                if pos.open and prices.get(pos.symbol) is not None:
                    pos.close(cycle_id, float(prices[pos.symbol]), "END_OF_RUN_CLOSE")
                    close_event_count += 1

        row, hwm_usd = build_portfolio_row(cycle_id, config, positions, prices, hwm_usd)
        pnl_rows.append(row)

        if config.progress:
            print(
                "r58.1-r2 clean public-paper "
                f"cycle={cycle_id}/{config.cycles} "
                f"open={row['open_position_count']} closed={row['closed_position_count']} "
                f"total_pnl_usd={row['total_public_price_pnl_usd']} "
                f"network_used={network_used}"
            )

        if cycle_id < config.cycles and config.sleep_seconds > 0 and not offline_price_book:
            time.sleep(config.sleep_seconds)

    final_row = pnl_rows[-1] if pnl_rows else {}
    public_failures = [r for r in fetch_records if r.status not in {"OK"}]
    short_run = config.hours < MIN_APPROVAL_HOURS or config.cycles < MIN_APPROVAL_CYCLES
    accounting_passed = True
    accounting_failures: List[str] = []
    for row in pnl_rows:
        try:
            validate_accounting_row(row)
        except AssertionError as exc:
            accounting_passed = False
            accounting_failures.append(f"cycle={row.get('cycle_id')}: {exc}")

    r58_1_r2_passed = bool(accounting_passed and not detect_real_credentials_loaded())
    approval_ready = bool(r58_1_r2_passed and not short_run and len(public_failures) == 0 and network_used)
    if approval_ready:
        decision = "R58_1_R2_CLEAN_24H_PUBLIC_PAPER_RUNNER_COMPLETED_READY_FOR_REVIEW_NO_REAL_ORDERS"
        next_step_allowed = "R58_2_24H_PUBLIC_PAPER_RESULT_REVIEW_NO_BUDGET_EXPANSION"
    elif short_run:
        decision = "R58_1_R2_COMPLETED_DIAGNOSTIC_ONLY_HELD_NOT_24H_EVIDENCE"
        next_step_allowed = "RUN_FULL_24H_PUBLIC_PAPER_OBSERVATION"
    elif public_failures:
        decision = "R58_1_R2_COMPLETED_HELD_PUBLIC_FETCH_FAILURES"
        next_step_allowed = "REPAIR_PUBLIC_FETCH_STABILITY_THEN_RERUN"
    else:
        decision = "R58_1_R2_COMPLETED_HELD_REVIEW_REQUIRED"
        next_step_allowed = "REVIEW_OUTPUTS_BEFORE_NEXT_STEP"

    report: Dict[str, object] = {
        "r58_1_r2_status": "R58_1_R2_CLEAN_24H_PUBLIC_PAPER_RUNNER_RESTORATION_COMPLETED",
        "r58_1_r2_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "operator_id": config.operator_id,
        "symbols": config.symbols,
        "configured_hours": config.hours,
        "configured_cycles": config.cycles,
        "cycle_interval_seconds": config.sleep_seconds,
        "approval_eligible_runtime_hours": config.hours >= MIN_APPROVAL_HOURS,
        "approval_eligible_cycle_count": config.cycles >= MIN_APPROVAL_CYCLES,
        "short_run_diagnostic_only": short_run,
        "paper_only": True,
        "public_data_only": True,
        "live_public_market_data_used": network_used,
        "offline_fixture_used": bool(offline_price_book),
        "provider": "binance" if network_used else "offline_fixture",
        "public_route_count": len({r.route for r in fetch_records if r.route != "OFFLINE_FIXTURE"}),
        "successful_public_response_count": sum(1 for r in fetch_records if r.status == "OK"),
        "fetch_failure_count": len(public_failures),
        "real_credentials_loaded": detect_real_credentials_loaded(),
        "api_key_required": False,
        "api_key_used": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "account_endpoint_used": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "budget_expansion_allowed_now": False,
        "runtime_change_allowed": False,
        "ttl5_smoke_runner_used": False,
        "invalid_r58_1_ttl5_result_approved": False,
        "max_positions": config.max_positions,
        "total_budget_usd": config.total_budget_usd,
        "open_event_count": open_event_count,
        "close_event_count": close_event_count,
        "reentry_event_count": reentry_event_count,
        "open_paper_position_count": int(final_row.get("open_position_count", 0)) if final_row else 0,
        "closed_paper_position_count": int(final_row.get("closed_position_count", 0)) if final_row else 0,
        "total_allocated_budget_usd": final_row.get("total_allocated_budget_usd", 0.0) if final_row else 0.0,
        "open_paper_pnl_usd": final_row.get("open_paper_pnl_usd", 0.0) if final_row else 0.0,
        "closed_paper_pnl_usd": final_row.get("closed_paper_pnl_usd", 0.0) if final_row else 0.0,
        "total_public_price_pnl_usd": final_row.get("total_public_price_pnl_usd", 0.0) if final_row else 0.0,
        "return_on_allocated_percent": final_row.get("return_on_allocated_percent", 0.0) if final_row else 0.0,
        "session_hwm_usd": final_row.get("session_hwm_usd", 0.0) if final_row else 0.0,
        "drawdown_from_hwm_usd": final_row.get("drawdown_from_hwm_usd", 0.0) if final_row else 0.0,
        "accounting_invariant_passed": accounting_passed,
        "accounting_failure_count": len(accounting_failures),
        "accounting_failures": accounting_failures,
        "r58_1_r2_passed": r58_1_r2_passed,
        "approval_ready": approval_ready,
        "next_step_allowed": next_step_allowed,
        "blocker_summary": ([] if approval_ready else (["SHORT_RUN_DIAGNOSTIC_ONLY_NOT_24H_EVIDENCE"] if short_run else [])) + (["PUBLIC_FETCH_FAILURES"] if public_failures else []) + (["REAL_CREDENTIALS_LOADED"] if detect_real_credentials_loaded() else []) + (["ACCOUNTING_INVARIANT_FAILED"] if not accounting_passed else []),
        "created_at_utc": utc_now_iso(),
    }
    write_artifacts(config, positions, pnl_rows, fetch_records, report)
    return report


def parse_symbols(raw: str) -> List[str]:
    symbols = [item.strip().upper() for item in raw.split(",") if item.strip()]
    if not symbols:
        raise argparse.ArgumentTypeError("At least one symbol is required")
    return symbols


def build_config_from_args(argv: Optional[Sequence[str]] = None) -> RuntimeConfig:
    parser = argparse.ArgumentParser(description=f"r58.1-r2 — {STEP_NAME}")
    parser.add_argument("--operator-id", required=True)
    parser.add_argument("--allow-public-network", action="store_true")
    parser.add_argument("--symbols", type=parse_symbols, default=list(DEFAULT_SYMBOLS))
    parser.add_argument("--total-budget-usd", type=float, default=500.0)
    parser.add_argument("--max-positions", type=int, default=3)
    parser.add_argument("--hours", type=float, default=24.0)
    parser.add_argument("--cycles", type=int, default=0, help="0 = derive from hours / sleep_seconds")
    parser.add_argument("--sleep-seconds", type=float, default=60.0)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--close-at-end", action="store_true", help="Close remaining paper positions on the final cycle before final PnL row")
    parser.add_argument("--disable-reentry", action="store_true")
    parser.add_argument("--enable-controlled-exits", action="store_true")
    parser.add_argument("--take-profit-pct", type=float, default=None)
    parser.add_argument("--stop-loss-pct", type=float, default=None)
    parser.add_argument("--max-position-age-cycles", type=int, default=0, help="0 disables age-based closure; do not use TTL5 as approval evidence")
    parser.add_argument("--offline-prices", type=Path, default=None, help="JSON fixture for tests/offline diagnostics only")
    args = parser.parse_args(argv)

    cycles = args.cycles
    if cycles <= 0:
        if args.sleep_seconds <= 0:
            raise SystemExit("--sleep-seconds must be > 0 when --cycles is 0")
        cycles = max(1, int(round((args.hours * 3600.0) / args.sleep_seconds)))

    if args.total_budget_usd <= 0:
        raise SystemExit("--total-budget-usd must be positive")
    if args.max_positions <= 0:
        raise SystemExit("--max-positions must be positive")
    if args.max_position_age_cycles == 5 and cycles <= 5:
        raise SystemExit("Blocked: TTL5 smoke shape cannot be used as a restored 24h runner")

    return RuntimeConfig(
        operator_id=args.operator_id,
        allow_public_network=bool(args.allow_public_network),
        symbols=list(args.symbols),
        total_budget_usd=float(args.total_budget_usd),
        max_positions=int(args.max_positions),
        hours=float(args.hours),
        cycles=int(cycles),
        sleep_seconds=float(args.sleep_seconds),
        output_dir=args.output_dir,
        progress=bool(args.progress),
        overwrite=bool(args.overwrite),
        close_at_end=bool(args.close_at_end),
        enable_reentry=not bool(args.disable_reentry),
        enable_controlled_exits=bool(args.enable_controlled_exits),
        take_profit_pct=args.take_profit_pct,
        stop_loss_pct=args.stop_loss_pct,
        max_position_age_cycles=int(args.max_position_age_cycles),
        offline_prices_path=args.offline_prices,
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    config = build_config_from_args(argv)
    report = run_restored_runner(config)
    for key in [
        "r58_1_r2_status",
        "r58_1_r2_decision",
        "version",
        "configured_hours",
        "configured_cycles",
        "paper_only",
        "public_data_only",
        "live_public_market_data_used",
        "offline_fixture_used",
        "open_event_count",
        "close_event_count",
        "reentry_event_count",
        "open_paper_position_count",
        "closed_paper_position_count",
        "open_paper_pnl_usd",
        "closed_paper_pnl_usd",
        "total_public_price_pnl_usd",
        "return_on_allocated_percent",
        "accounting_invariant_passed",
        "r58_1_r2_passed",
        "approval_ready",
        "next_step_allowed",
        "blocker_summary",
    ]:
        print(f"{key}={report.get(key)}")
    return 0 if report.get("r58_1_r2_passed") else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
