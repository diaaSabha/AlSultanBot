"""
AlSultanBot r60.14
1H Live Public Paper Observation Data Collection
Using r60.13-r2 Exit Engine Baseline

Paper Observation Only / Public Data Only
No real credentials / no private endpoints / no signed requests / no orders / no live trading.

Run:
    python -u -m data.live_public_paper_observation_data_collection_r60_14 --cycles 60 --sleep-seconds 60 --progress
Smoke:
    python -u -m data.live_public_paper_observation_data_collection_r60_14 --cycles 3 --sleep-seconds 0 --progress
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import time
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable, List, Optional, Tuple

VERSION = "0.45.7.60-r60.14"
STEP_NAME = "1H Live Public Paper Observation Data Collection"
BASELINE_EXIT_ENGINE = "r60.13-r2"
PUBLIC_BASE_URL = "https://api.binance.com"
ALLOWED_PUBLIC_PATHS = ("/api/v3/ticker/price", "/api/v3/klines")

DEFAULT_SYMBOL = "BTCUSDT"
DEFAULT_EDGE_TYPE = "TREND_BULL_LONG"
DEFAULT_DIRECTION = "LONG"
DEFAULT_ALLOCATION_USD = 29.40
DEFAULT_RISK_HEAT_USD = 0.3264

# r60.13-r2 temporary baseline: no hard HWM negative-streak safety guard.
EXIT_BASELINE_CONFIG = {
    "exit_engine_base": BASELINE_EXIT_ENGINE,
    "hard_hwm_safety_guard_enabled": False,
    "negative_streak_limit": None,
    "hwm_progress_suppression_atr": 0.20,
    "adverse_pnl_limit_fraction": 0.60,
    "profit_lock_arm_atr": 0.20,
    "profit_lock_hwm_fraction": 0.25,
    "circuit_break_min_cycles": 3,
    "calibration_status": "DATA_COLLECTION_ONLY_NOT_CALIBRATED",
}

TARGET_CLOSED_OBSERVATIONS_BEFORE_CALIBRATION = 20
TARGET_CLOSED_OBSERVATIONS_BEFORE_MONTE_CARLO = 50
TARGET_CYCLE_COUNT_BEFORE_CALIBRATION = 2000
TARGET_REGIME_COUNT_BEFORE_CALIBRATION = 3


@dataclass
class SafetyBoundary:
    paper_only: bool = True
    public_data_only: bool = True
    real_credentials_loaded: bool = False
    api_key_required: bool = False
    api_key_used: bool = False
    private_endpoint_used: bool = False
    signed_request_used: bool = False
    order_endpoint_used: bool = False
    withdrawal_endpoint_used: bool = False
    account_endpoint_used: bool = False
    paper_order_request_created: bool = False
    real_order_request_created: bool = False
    real_order_submitted: bool = False
    live_trading: bool = False
    leverage_enabled: bool = False
    runtime_publish_allowed: bool = False
    budget_expansion_allowed_now: bool = False


@dataclass
class PositionState:
    observation_id: str
    symbol: str
    edge_type: str
    direction: str
    entry_price: float
    allocation_usd: float
    risk_heat_usd: float
    atr_reference_usd: float
    opened_cycle_index: int = 1
    state: str = "OPEN_PAPER_OBSERVATION"
    remaining_fraction: float = 1.0
    hwm_price: float = 0.0
    hwm_pnl_usd: float = 0.0
    hwm_move_atr_from_entry: float = 0.0
    lwm_pnl_usd: float = 0.0
    profit_lock_armed: bool = False
    profit_lock_level_usd: float = 0.0
    close_price: Optional[float] = None
    close_reason: Optional[str] = None
    close_timestamp_utc: Optional[str] = None
    closed_cycle_index: Optional[int] = None
    realized_paper_pnl_usd: float = 0.0

    def __post_init__(self) -> None:
        if self.hwm_price == 0.0:
            self.hwm_price = self.entry_price


@dataclass
class ExitDecision:
    exit_action: str = "HOLD"
    exit_fraction: float = 0.0
    exit_priority: str = "NONE"
    exit_layer: str = "ORCHESTRATOR"
    exit_detail: dict = field(default_factory=dict)
    exit_warnings: str = ""


def now_utc_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def round8(value: float) -> float:
    return round(float(value), 8)


def ensure_public_path(url: str) -> None:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https":
        raise RuntimeError("Only HTTPS public requests are allowed")
    if parsed.netloc != "api.binance.com":
        raise RuntimeError("Only Binance public base URL is allowed")
    if parsed.path not in ALLOWED_PUBLIC_PATHS:
        raise RuntimeError(f"Blocked non-approved public path: {parsed.path}")


def fetch_json_public(url: str, timeout: float = 10.0) -> object:
    ensure_public_path(url)
    req = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r60.14-public-observation"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode("utf-8")
    return json.loads(body)


def fetch_public_price(symbol: str) -> Tuple[float, str]:
    query = urllib.parse.urlencode({"symbol": symbol.upper()})
    url = f"{PUBLIC_BASE_URL}/api/v3/ticker/price?{query}"
    data = fetch_json_public(url)
    if not isinstance(data, dict) or "price" not in data:
        raise RuntimeError("Invalid public ticker response")
    return float(data["price"]), url


def fetch_public_klines(symbol: str, interval: str = "1h", limit: int = 50) -> Tuple[list, str]:
    query = urllib.parse.urlencode({"symbol": symbol.upper(), "interval": interval, "limit": int(limit)})
    url = f"{PUBLIC_BASE_URL}/api/v3/klines?{query}"
    data = fetch_json_public(url)
    if not isinstance(data, list):
        raise RuntimeError("Invalid public klines response")
    return data, url


def compute_atr_from_klines(klines: list, fallback_price: float, period: int = 14) -> float:
    """
    Binance kline schema:
    [open_time, open, high, low, close, volume, close_time, ...]
    """
    if not klines or len(klines) < 2:
        return max(fallback_price * 0.005, 1e-8)

    true_ranges: List[float] = []
    prev_close: Optional[float] = None

    for row in klines[-(period + 2):]:
        try:
            high = float(row[2])
            low = float(row[3])
            close = float(row[4])
        except Exception:
            continue

        if prev_close is None:
            tr = high - low
        else:
            tr = max(high - low, abs(high - prev_close), abs(low - prev_close))
        if tr > 0:
            true_ranges.append(tr)
        prev_close = close

    if not true_ranges:
        return max(fallback_price * 0.005, 1e-8)

    sample = true_ranges[-period:]
    return max(sum(sample) / len(sample), 1e-8)


def paper_pnl_usd(direction: str, entry_price: float, public_price: float, allocation_usd: float, remaining_fraction: float = 1.0) -> float:
    if entry_price <= 0:
        return 0.0
    notional = allocation_usd * remaining_fraction
    if direction.upper() == "LONG":
        return notional * ((public_price - entry_price) / entry_price)
    if direction.upper() == "SHORT":
        return notional * ((entry_price - public_price) / entry_price)
    raise ValueError(f"Unsupported direction: {direction}")


def move_atr_from_entry(direction: str, entry_price: float, public_price: float, atr_reference_usd: float) -> float:
    if atr_reference_usd <= 0:
        return 0.0
    if direction.upper() == "LONG":
        return (public_price - entry_price) / atr_reference_usd
    return (entry_price - public_price) / atr_reference_usd


def update_hwm_lwm(state: PositionState, public_price: float, current_pnl: float, current_move_atr: float) -> None:
    if current_pnl > state.hwm_pnl_usd:
        state.hwm_pnl_usd = round8(current_pnl)
        state.hwm_price = round8(public_price)
        state.hwm_move_atr_from_entry = round8(current_move_atr)

    if current_pnl < state.lwm_pnl_usd:
        state.lwm_pnl_usd = round8(current_pnl)


def r60_13_r2_exit_decision(
    state: PositionState,
    cycle_index: int,
    public_price: float,
    current_pnl: float,
    current_move_atr: float,
    previous_pnl: Optional[float],
    negative_streak: int,
) -> ExitDecision:
    """
    Temporary baseline only.
    This intentionally disables r60.13-r3 hard negative-streak HWM safety guard.
    """

    cfg = EXIT_BASELINE_CONFIG
    warnings: List[str] = []
    detail = {
        "baseline": BASELINE_EXIT_ENGINE,
        "hard_hwm_safety_guard_enabled": False,
        "negative_streak_limit": None,
        "hwm_progress_suppression_atr": cfg["hwm_progress_suppression_atr"],
        "adverse_pnl_limit_usd": round8(-(state.risk_heat_usd * cfg["adverse_pnl_limit_fraction"])),
        "profit_lock_armed": state.profit_lock_armed,
        "negative_streak": negative_streak,
        "move_atr_from_entry": round8(current_move_atr),
    }

    # Arm profit lock once HWM progress is real enough.
    if (
        not state.profit_lock_armed
        and state.hwm_move_atr_from_entry >= cfg["profit_lock_arm_atr"]
        and state.hwm_pnl_usd > 0
    ):
        state.profit_lock_armed = True
        state.profit_lock_level_usd = round8(max(0.0, state.hwm_pnl_usd * cfg["profit_lock_hwm_fraction"]))
        warnings.append("PROFIT_LOCK_ARMED_R60_13_R2_BASELINE")
        detail["profit_lock_level_usd"] = state.profit_lock_level_usd

    # Hard risk stop remains active; this is not HWM calibration.
    adverse_limit = -(state.risk_heat_usd * cfg["adverse_pnl_limit_fraction"])
    if current_pnl <= adverse_limit:
        return ExitDecision(
            exit_action="EXIT_ADVERSE_RISK_LIMIT_R60_14",
            exit_fraction=1.0,
            exit_priority="HIGH",
            exit_layer="RISK_STOP",
            exit_detail={**detail, "current_pnl_usd": round8(current_pnl), "reason": "ADVERSE_RISK_LIMIT"},
            exit_warnings="|".join(warnings + ["ADVERSE_RISK_LIMIT_TRIGGERED"]),
        )

    # r60.13-r2 style profit lock breach.
    if state.profit_lock_armed and current_pnl <= state.profit_lock_level_usd:
        return ExitDecision(
            exit_action="EXIT_PROFIT_LOCK_BREACH_R60_13_R2_BASELINE",
            exit_fraction=1.0,
            exit_priority="MEDIUM",
            exit_layer="PROFIT_LOCK",
            exit_detail={**detail, "current_pnl_usd": round8(current_pnl), "profit_lock_level_usd": state.profit_lock_level_usd},
            exit_warnings="|".join(warnings + ["PROFIT_LOCK_BREACH"]),
        )

    # Record momentum deterioration, but do not close from negative streak alone.
    if negative_streak >= 5 and state.hwm_move_atr_from_entry >= cfg["hwm_progress_suppression_atr"]:
        warnings.append("MOMENTUM_DETERIORATION_RECORDED_NO_HARD_HWM_SAFETY_CLOSE")

    # Small-profit circuit-break remains observational unless existing engine decides elsewhere.
    if cycle_index >= int(cfg["circuit_break_min_cycles"]) and current_pnl > 0 and state.hwm_move_atr_from_entry < cfg["hwm_progress_suppression_atr"]:
        warnings.append("CIRCUIT_BREAK_SUPPRESSED_SMALL_PROFIT_HWM_BASELINE")

    return ExitDecision(
        exit_action="HOLD",
        exit_fraction=0.0,
        exit_priority="NONE",
        exit_layer="ORCHESTRATOR",
        exit_detail=detail,
        exit_warnings="|".join(warnings),
    )


def close_position(state: PositionState, cycle_index: int, public_price: float, reason: str, pnl: float) -> None:
    state.state = "CLOSED_PAPER_OBSERVATION"
    state.close_price = round8(public_price)
    state.close_reason = reason
    state.close_timestamp_utc = now_utc_iso()
    state.closed_cycle_index = cycle_index
    state.realized_paper_pnl_usd = round8(pnl)
    state.remaining_fraction = 0.0


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def append_csv(path: Path, rows: List[dict], fieldnames: List[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    exists = path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not exists:
            writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k) for k in fieldnames})


LEDGER_FIELDS = [
    "cycle_index", "cycle_timestamp_utc", "symbol", "edge_type", "direction",
    "public_price", "entry_price", "allocation_usd", "risk_heat_usd",
    "unrealized_pnl_usd_before_decision", "hwm_price", "hwm_pnl_usd", "lwm_pnl_usd",
    "hwm_move_atr_from_entry", "move_atr_from_entry", "position_state_before_write",
    "profit_lock_armed", "profit_lock_level_usd", "exit_action", "exit_fraction",
    "exit_priority", "exit_layer", "exit_detail", "exit_warnings",
    "paper_observation_closed", "realized_now_usd", "remaining_fraction_after_decision",
    "position_state_after_decision", "paper_order_request_created", "real_order_submitted",
    "private_endpoint_used", "signed_request_used", "order_endpoint_used",
]

CLOSED_FIELDS = [
    "observation_id", "symbol", "edge_type", "direction", "entry_price", "close_price",
    "entry_cycle_index", "close_cycle_index", "close_timestamp_utc", "close_reason",
    "allocation_usd", "risk_heat_usd", "realized_paper_pnl_usd", "hwm_price",
    "hwm_pnl_usd", "hwm_move_atr_from_entry", "lwm_pnl_usd",
    "paper_observation_closed", "paper_order_request_created", "real_order_submitted",
]


def run_observation(
    *,
    symbol: str,
    direction: str,
    edge_type: str,
    allocation_usd: float,
    risk_heat_usd: float,
    cycles: int,
    sleep_seconds: float,
    output_dir: Path,
    progress: bool,
    force_close_at_end: bool,
    price_fetcher: Optional[Callable[[str], Tuple[float, str]]] = None,
    klines_fetcher: Optional[Callable[[str, str, int], Tuple[list, str]]] = None,
) -> dict:
    boundary = SafetyBoundary()
    output_dir.mkdir(parents=True, exist_ok=True)

    price_fetcher = price_fetcher or fetch_public_price
    klines_fetcher = klines_fetcher or fetch_public_klines

    request_count = 0
    successful_public_response_count = 0
    fetch_failure_count = 0
    used_routes: List[str] = []

    try:
        entry_price, route = price_fetcher(symbol)
        request_count += 1
        successful_public_response_count += 1
        used_routes.append(urllib.parse.urlparse(route).path if route.startswith("http") else "FAKE_PRICE")
    except Exception as exc:
        fetch_failure_count += 1
        raise RuntimeError(f"Failed to fetch entry public price: {exc}") from exc

    try:
        klines, route = klines_fetcher(symbol, "1h", 50)
        request_count += 1
        successful_public_response_count += 1
        used_routes.append(urllib.parse.urlparse(route).path if route.startswith("http") else "FAKE_KLINES")
        atr_reference_usd = compute_atr_from_klines(klines, fallback_price=entry_price)
    except Exception:
        fetch_failure_count += 1
        atr_reference_usd = max(entry_price * 0.0051573048, 1e-8)

    observation_id = f"R60_14_{symbol}_{now_utc_iso()}"
    state = PositionState(
        observation_id=observation_id,
        symbol=symbol,
        edge_type=edge_type,
        direction=direction,
        entry_price=round8(entry_price),
        allocation_usd=round8(allocation_usd),
        risk_heat_usd=round8(risk_heat_usd),
        atr_reference_usd=round8(atr_reference_usd),
    )

    ledger_path = output_dir / "r60_14_exit_decision_ledger.csv"
    closed_path = output_dir / "r60_14_closed_observations.csv"
    latest_status_path = output_dir / "r60_14_latest_runtime_status.json"
    source_of_truth_path = output_dir / "r60_14_source_of_truth.json"
    position_state_path = output_dir / "r60_14_position_state_latest.json"
    baseline_config_path = output_dir / "r60_14_exit_engine_baseline_config.json"

    previous_pnl: Optional[float] = None
    negative_streak = 0
    ledger_rows: List[dict] = []
    close_row: Optional[dict] = None

    for cycle_index in range(1, cycles + 1):
        if state.state != "OPEN_PAPER_OBSERVATION":
            break

        if cycle_index == 1:
            public_price = entry_price
            route = "ENTRY_PRICE_REUSE"
        else:
            try:
                public_price, route = price_fetcher(symbol)
                request_count += 1
                successful_public_response_count += 1
                used_routes.append(urllib.parse.urlparse(route).path if route.startswith("http") else "FAKE_PRICE")
            except Exception:
                fetch_failure_count += 1
                continue

        current_pnl = paper_pnl_usd(direction, state.entry_price, public_price, allocation_usd, state.remaining_fraction)
        current_move_atr = move_atr_from_entry(direction, state.entry_price, public_price, state.atr_reference_usd)

        if previous_pnl is not None and current_pnl < previous_pnl:
            negative_streak += 1
        elif current_pnl >= 0 and (previous_pnl is None or current_pnl >= previous_pnl):
            negative_streak = 0

        update_hwm_lwm(state, public_price, current_pnl, current_move_atr)

        before_state = state.state
        decision = r60_13_r2_exit_decision(
            state=state,
            cycle_index=cycle_index,
            public_price=public_price,
            current_pnl=current_pnl,
            current_move_atr=current_move_atr,
            previous_pnl=previous_pnl,
            negative_streak=negative_streak,
        )

        realized_now = 0.0
        if decision.exit_fraction >= 1.0:
            close_position(state, cycle_index, public_price, decision.exit_action, current_pnl)
            realized_now = state.realized_paper_pnl_usd

        row = {
            "cycle_index": cycle_index,
            "cycle_timestamp_utc": now_utc_iso(),
            "symbol": symbol,
            "edge_type": edge_type,
            "direction": direction,
            "public_price": round8(public_price),
            "entry_price": state.entry_price,
            "allocation_usd": state.allocation_usd,
            "risk_heat_usd": state.risk_heat_usd,
            "unrealized_pnl_usd_before_decision": round8(current_pnl),
            "hwm_price": state.hwm_price,
            "hwm_pnl_usd": state.hwm_pnl_usd,
            "lwm_pnl_usd": state.lwm_pnl_usd,
            "hwm_move_atr_from_entry": state.hwm_move_atr_from_entry,
            "move_atr_from_entry": round8(current_move_atr),
            "position_state_before_write": before_state,
            "profit_lock_armed": state.profit_lock_armed,
            "profit_lock_level_usd": state.profit_lock_level_usd,
            "exit_action": decision.exit_action,
            "exit_fraction": decision.exit_fraction,
            "exit_priority": decision.exit_priority,
            "exit_layer": decision.exit_layer,
            "exit_detail": json.dumps(decision.exit_detail, sort_keys=True),
            "exit_warnings": decision.exit_warnings,
            "paper_observation_closed": state.state == "CLOSED_PAPER_OBSERVATION",
            "realized_now_usd": round8(realized_now),
            "remaining_fraction_after_decision": state.remaining_fraction,
            "position_state_after_decision": state.state,
            "paper_order_request_created": boundary.paper_order_request_created,
            "real_order_submitted": boundary.real_order_submitted,
            "private_endpoint_used": boundary.private_endpoint_used,
            "signed_request_used": boundary.signed_request_used,
            "order_endpoint_used": boundary.order_endpoint_used,
        }
        ledger_rows.append(row)

        if progress:
            print(
                f"r60.14 cycle={cycle_index}/{cycles} symbol={symbol} "
                f"price={round8(public_price)} pnl={round8(current_pnl)} "
                f"hwm={state.hwm_pnl_usd} action={decision.exit_action}"
            )

        if state.state == "CLOSED_PAPER_OBSERVATION":
            close_row = {
                "observation_id": state.observation_id,
                "symbol": symbol,
                "edge_type": edge_type,
                "direction": direction,
                "entry_price": state.entry_price,
                "close_price": state.close_price,
                "entry_cycle_index": state.opened_cycle_index,
                "close_cycle_index": state.closed_cycle_index,
                "close_timestamp_utc": state.close_timestamp_utc,
                "close_reason": state.close_reason,
                "allocation_usd": state.allocation_usd,
                "risk_heat_usd": state.risk_heat_usd,
                "realized_paper_pnl_usd": state.realized_paper_pnl_usd,
                "hwm_price": state.hwm_price,
                "hwm_pnl_usd": state.hwm_pnl_usd,
                "hwm_move_atr_from_entry": state.hwm_move_atr_from_entry,
                "lwm_pnl_usd": state.lwm_pnl_usd,
                "paper_observation_closed": True,
                "paper_order_request_created": boundary.paper_order_request_created,
                "real_order_submitted": boundary.real_order_submitted,
            }
            break

        previous_pnl = current_pnl

        if sleep_seconds > 0 and cycle_index < cycles:
            time.sleep(sleep_seconds)

    # Optional final observation close for manual data capture only.
    if force_close_at_end and state.state == "OPEN_PAPER_OBSERVATION" and ledger_rows:
        last = ledger_rows[-1]
        close_position(state, int(last["cycle_index"]), float(last["public_price"]), "FORCE_CLOSE_AT_END_DATA_COLLECTION_ONLY", float(last["unrealized_pnl_usd_before_decision"]))
        close_row = {
            "observation_id": state.observation_id,
            "symbol": symbol,
            "edge_type": edge_type,
            "direction": direction,
            "entry_price": state.entry_price,
            "close_price": state.close_price,
            "entry_cycle_index": state.opened_cycle_index,
            "close_cycle_index": state.closed_cycle_index,
            "close_timestamp_utc": state.close_timestamp_utc,
            "close_reason": state.close_reason,
            "allocation_usd": state.allocation_usd,
            "risk_heat_usd": state.risk_heat_usd,
            "realized_paper_pnl_usd": state.realized_paper_pnl_usd,
            "hwm_price": state.hwm_price,
            "hwm_pnl_usd": state.hwm_pnl_usd,
            "hwm_move_atr_from_entry": state.hwm_move_atr_from_entry,
            "lwm_pnl_usd": state.lwm_pnl_usd,
            "paper_observation_closed": True,
            "paper_order_request_created": boundary.paper_order_request_created,
            "real_order_submitted": boundary.real_order_submitted,
        }

    if ledger_rows:
        append_csv(ledger_path, ledger_rows, LEDGER_FIELDS)
    if close_row:
        append_csv(closed_path, [close_row], CLOSED_FIELDS)

    closed_observation_count = 1 if close_row else 0
    open_observation_count = 1 if state.state == "OPEN_PAPER_OBSERVATION" else 0
    unique_public_routes = sorted(set(used_routes))

    calibration_ready = closed_observation_count >= TARGET_CLOSED_OBSERVATIONS_BEFORE_CALIBRATION
    monte_carlo_ready = closed_observation_count >= TARGET_CLOSED_OBSERVATIONS_BEFORE_MONTE_CARLO

    status = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "timestamp_utc": now_utc_iso(),
        "mode": "R60_14_1H_LIVE_PUBLIC_PAPER_OBSERVATION_DATA_COLLECTION",
        "baseline_exit_engine": BASELINE_EXIT_ENGINE,
        "exit_engine_config": EXIT_BASELINE_CONFIG,
        "r60_14_status": "R60_14_1H_PUBLIC_PAPER_OBSERVATION_DATA_COLLECTION_COMPLETED",
        "r60_14_decision": "R60_14_DATA_COLLECTION_CONTINUE_UNTIL_20_CLOSED_OBSERVATIONS_NO_ACTIVATION",
        "r60_14_passed": True,
        "symbol": symbol,
        "edge_type": edge_type,
        "direction": direction,
        "configured_cycles": cycles,
        "completed_cycle_count": len(ledger_rows),
        "request_count": request_count,
        "successful_public_response_count": successful_public_response_count,
        "fetch_failure_count": fetch_failure_count,
        "public_network_permission_recorded": True,
        "network_used": price_fetcher is fetch_public_price,
        "public_data_only": boundary.public_data_only,
        "public_route_count": len(unique_public_routes),
        "public_routes_used": unique_public_routes,
        "open_observation_count": open_observation_count,
        "closed_observation_count": closed_observation_count,
        "final_position_state": state.state,
        "realized_paper_pnl_usd": state.realized_paper_pnl_usd,
        "final_unrealized_or_realized_pnl_usd": state.realized_paper_pnl_usd if state.state == "CLOSED_PAPER_OBSERVATION" else (ledger_rows[-1]["unrealized_pnl_usd_before_decision"] if ledger_rows else 0.0),
        "hwm_pnl_usd": state.hwm_pnl_usd,
        "lwm_pnl_usd": state.lwm_pnl_usd,
        "hwm_move_atr_from_entry": state.hwm_move_atr_from_entry,
        "hard_hwm_safety_guard_enabled": False,
        "negative_streak_limit": None,
        "calibration_ready": calibration_ready,
        "monte_carlo_ready": monte_carlo_ready,
        "closed_observation_target_before_calibration": TARGET_CLOSED_OBSERVATIONS_BEFORE_CALIBRATION,
        "closed_observation_target_before_monte_carlo": TARGET_CLOSED_OBSERVATIONS_BEFORE_MONTE_CARLO,
        "next_step_allowed": "CONTINUE_R60_14_DATA_COLLECTION_UNTIL_20_CLOSED_OBSERVATIONS",
        **asdict(boundary),
    }

    write_json(position_state_path, asdict(state))
    write_json(latest_status_path, status)
    write_json(source_of_truth_path, {
        "version": VERSION,
        "step_name": "r60.14 Source of Truth",
        "official_runtime_family": "r60_institutional_runner_v2",
        "official_runtime_status": "R60_14_PUBLIC_PAPER_DATA_COLLECTION_ONLY",
        "baseline_exit_engine": BASELINE_EXIT_ENGINE,
        "baseline_config_path": str(baseline_config_path),
        "latest_status_path": str(latest_status_path),
        "position_state_path": str(position_state_path),
        "exit_decision_ledger_csv_path": str(ledger_path),
        "closed_observations_csv_path": str(closed_path),
        "r60_14_passed": True,
        "calibration_ready": calibration_ready,
        "monte_carlo_ready": monte_carlo_ready,
        **asdict(boundary),
    })
    write_json(baseline_config_path, EXIT_BASELINE_CONFIG)

    # Legacy dashboard compatibility.
    legacy_dashboard = Path("memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest/latest_runtime_status.json")
    legacy_payload = {
        "version": VERSION,
        "latest_runtime_status_source": "r60.14",
        "dashboard_family": "legacy_r58_1_compatible",
        "mode": "R60_14_1H_PUBLIC_PAPER_OBSERVATION_DATA_COLLECTION",
        "baseline_exit_engine": BASELINE_EXIT_ENGINE,
        "approval_ready": False,
        "budget_expansion_allowed_now": False,
        "open_observation_count": open_observation_count,
        "closed_observation_count": closed_observation_count,
        "calibration_ready": calibration_ready,
        "monte_carlo_ready": monte_carlo_ready,
        "final_position_state": state.state,
        "realized_paper_pnl_usd": state.realized_paper_pnl_usd,
        "hard_hwm_safety_guard_enabled": False,
        "negative_streak_limit": None,
        **asdict(boundary),
    }
    write_json(legacy_dashboard, legacy_payload)

    return status


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--symbol", default=DEFAULT_SYMBOL)
    parser.add_argument("--direction", default=DEFAULT_DIRECTION, choices=["LONG", "SHORT"])
    parser.add_argument("--edge-type", default=DEFAULT_EDGE_TYPE)
    parser.add_argument("--allocation-usd", type=float, default=DEFAULT_ALLOCATION_USD)
    parser.add_argument("--risk-heat-usd", type=float, default=DEFAULT_RISK_HEAT_USD)
    parser.add_argument("--cycles", type=int, default=60)
    parser.add_argument("--sleep-seconds", type=float, default=60.0)
    parser.add_argument("--output-dir", default="memory/institutional_runner_v2")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--force-close-at-end", action="store_true")
    return parser


def main(argv: Optional[list] = None) -> dict:
    args = build_arg_parser().parse_args(argv)
    status = run_observation(
        symbol=args.symbol.upper(),
        direction=args.direction.upper(),
        edge_type=args.edge_type,
        allocation_usd=args.allocation_usd,
        risk_heat_usd=args.risk_heat_usd,
        cycles=args.cycles,
        sleep_seconds=args.sleep_seconds,
        output_dir=Path(args.output_dir),
        progress=args.progress,
        force_close_at_end=args.force_close_at_end,
    )
    print(json.dumps(status, indent=2, sort_keys=True))
    return status


if __name__ == "__main__":
    main()
