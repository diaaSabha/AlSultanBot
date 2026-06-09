from __future__ import annotations

import argparse
import csv
import json
import math
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VERSION = "0.45.7.60-r60.16"
STEP_NAME = "Bound Candidate Paper Observation Consumer / Public Data Only / No Orders"

R60_ROOT = Path("memory/institutional_runner_v2")

BOUND_CANDIDATE_CONTRACT_PATH = R60_ROOT / "r60_15_bound_candidate_contract_latest.json"
SOURCE_R60_15_STATUS_PATH = R60_ROOT / "r60_15_latest_runtime_status.json"

REPORT_PATH = R60_ROOT / "r60_16_bound_candidate_consumer_report.json"
LATEST_STATUS_PATH = R60_ROOT / "r60_16_latest_runtime_status.json"
POSITION_STATE_PATH = R60_ROOT / "r60_16_position_state_latest.json"
CYCLE_LEDGER_PATH = R60_ROOT / "r60_16_bound_observation_cycle_ledger.csv"
OPEN_LEDGER_PATH = R60_ROOT / "r60_16_bound_open_observation_latest.csv"
CLOSED_LEDGER_PATH = R60_ROOT / "r60_16_bound_closed_observation_latest.csv"
SOURCE_OF_TRUTH_PATH = R60_ROOT / "r60_16_source_of_truth.json"

BINANCE_PUBLIC_BASE = "https://api.binance.com"
ALLOWED_PUBLIC_PATHS = {"/api/v3/ticker/price", "/api/v3/klines"}
ALLOWED_DIRECTIONS = {"LONG", "SHORT"}
ALLOWED_EDGE_TYPES = {"TREND_BULL_LONG", "VOLATILITY_PULLBACK", "FUNDING_SHORT"}

DEFAULT_ACCOUNT_SIZE_USD = 500.0
DEFAULT_ALLOCATION_USD = 44.625
DEFAULT_RISK_HEAT_USD = 0.322161
DEFAULT_ATR_FALLBACK_PCT = 0.0072


@dataclass
class BoundPosition:
    observation_id: str
    symbol: str
    edge_type: str
    direction: str
    allocation_usd: float
    risk_heat_usd: float
    entry_price: float
    atr_reference_usd: float
    opened_cycle_index: int
    opened_timestamp_utc: str
    hwm_price: float
    lwm_price: float
    hwm_pnl_usd: float = 0.0
    lwm_pnl_usd: float = 0.0
    hwm_move_atr_from_entry: float = 0.0
    remaining_fraction: float = 1.0
    state: str = "OPEN_BOUND_PAPER_OBSERVATION"


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _round8(value: float) -> float:
    return round(float(value), 8)


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        value = float(value)
        if math.isnan(value) or math.isinf(value):
            return default
        return value
    except Exception:
        return default


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def _append_csv(path: Path, row: dict[str, Any], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    exists = path.exists()
    with path.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        if not exists:
            writer.writeheader()
        writer.writerow({k: row.get(k) for k in fieldnames})


def _write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k) for k in fieldnames})


def _validate_public_url(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or parsed.netloc != "api.binance.com" or parsed.path not in ALLOWED_PUBLIC_PATHS:
        raise RuntimeError(f"Blocked non-approved public path: {parsed.scheme}://{parsed.netloc}{parsed.path}")
    return url


def public_get_json(path: str, params: dict[str, Any], timeout: int = 10) -> Any:
    query = urllib.parse.urlencode(params)
    url = _validate_public_url(f"{BINANCE_PUBLIC_BASE}{path}?{query}")
    request = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r60.16-public-bound-consumer"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_public_price(symbol: str, allow_public_network: bool = False) -> tuple[float, str]:
    if not allow_public_network:
        raise RuntimeError("PUBLIC_NETWORK_NOT_ALLOWED_FOR_R60_16_BOUND_CONSUMER")
    data = public_get_json("/api/v3/ticker/price", {"symbol": symbol})
    price = _as_float(data.get("price"))
    if price <= 0:
        raise RuntimeError(f"INVALID_PUBLIC_PRICE:{symbol}")
    return price, "/api/v3/ticker/price"


def fetch_klines(symbol: str, interval: str = "15m", limit: int = 40, allow_public_network: bool = False) -> list[list[Any]]:
    if not allow_public_network:
        raise RuntimeError("PUBLIC_NETWORK_NOT_ALLOWED_FOR_R60_16_KLINES")
    data = public_get_json("/api/v3/klines", {"symbol": symbol, "interval": interval, "limit": limit})
    if not isinstance(data, list):
        raise RuntimeError(f"INVALID_KLINES_RESPONSE:{symbol}")
    return data


def compute_atr_from_klines(klines: list[list[Any]], fallback_price: float) -> float:
    ranges = []
    for row in klines:
        try:
            high = float(row[2])
            low = float(row[3])
            if high > 0 and low > 0 and high >= low:
                ranges.append(high - low)
        except Exception:
            continue
    if len(ranges) < 5:
        return max(fallback_price * DEFAULT_ATR_FALLBACK_PCT, 1e-8)
    return max(sum(ranges[-14:]) / min(len(ranges), 14), fallback_price * 0.001, 1e-8)


def paper_pnl_usd(direction: str, entry_price: float, current_price: float, allocation_usd: float, remaining_fraction: float = 1.0) -> float:
    if entry_price <= 0 or current_price <= 0 or allocation_usd <= 0:
        return 0.0
    notional = allocation_usd * remaining_fraction
    if direction == "LONG":
        return notional * ((current_price - entry_price) / entry_price)
    return notional * ((entry_price - current_price) / entry_price)


def move_atr_from_entry(direction: str, entry_price: float, current_price: float, atr_reference_usd: float) -> float:
    if entry_price <= 0 or current_price <= 0 or atr_reference_usd <= 0:
        return 0.0
    if direction == "LONG":
        return (current_price - entry_price) / atr_reference_usd
    return (entry_price - current_price) / atr_reference_usd


def validate_bound_contract(contract: dict[str, Any], source_status: dict[str, Any]) -> tuple[bool, list[str]]:
    blockers: list[str] = []
    if not contract:
        blockers.append("BOUND_CANDIDATE_CONTRACT_MISSING")
    if contract.get("contract_status") != "R60_15_BOUND_CANDIDATE_CONTRACT_CREATED":
        blockers.append("BOUND_CANDIDATE_CONTRACT_STATUS_INVALID")
    if contract.get("source_pipeline_approved") is not True:
        blockers.append("SOURCE_PIPELINE_NOT_APPROVED")
    if contract.get("source_dry_candidate_carry_forward") is not True:
        blockers.append("SOURCE_DRY_CANDIDATE_NOT_CARRIED_FORWARD")

    symbol = str(contract.get("candidate_symbol") or "")
    edge_type = str(contract.get("candidate_edge_type") or "")
    direction = str(contract.get("candidate_direction") or "")
    allocation = _as_float(contract.get("candidate_allocation_usd"))
    heat = _as_float(contract.get("candidate_risk_heat_usd"), DEFAULT_RISK_HEAT_USD)

    if not symbol.endswith("USDT") or len(symbol) < 7:
        blockers.append("INVALID_CANDIDATE_SYMBOL")
    if edge_type not in ALLOWED_EDGE_TYPES:
        blockers.append("INVALID_CANDIDATE_EDGE_TYPE")
    if direction not in ALLOWED_DIRECTIONS:
        blockers.append("INVALID_CANDIDATE_DIRECTION")
    if allocation <= 0:
        blockers.append("INVALID_CANDIDATE_ALLOCATION")
    if heat < 0:
        blockers.append("INVALID_CANDIDATE_RISK_HEAT")

    decision = source_status.get("pre_entry_decision") or {}
    if decision:
        for contract_key, decision_key in [
            ("candidate_symbol", "candidate_symbol"),
            ("candidate_edge_type", "candidate_edge_type"),
            ("candidate_direction", "candidate_direction"),
        ]:
            if contract.get(contract_key) and decision.get(decision_key) and contract.get(contract_key) != decision.get(decision_key):
                blockers.append(f"CONTRACT_SOURCE_STATUS_MISMATCH:{contract_key}")

    return len(blockers) == 0, blockers


def load_existing_position() -> BoundPosition | None:
    raw = _read_json(POSITION_STATE_PATH)
    if not raw or raw.get("state") != "OPEN_BOUND_PAPER_OBSERVATION":
        return None
    try:
        return BoundPosition(
            observation_id=str(raw["observation_id"]),
            symbol=str(raw["symbol"]),
            edge_type=str(raw["edge_type"]),
            direction=str(raw["direction"]),
            allocation_usd=_as_float(raw["allocation_usd"]),
            risk_heat_usd=_as_float(raw.get("risk_heat_usd"), DEFAULT_RISK_HEAT_USD),
            entry_price=_as_float(raw["entry_price"]),
            atr_reference_usd=_as_float(raw["atr_reference_usd"]),
            opened_cycle_index=int(raw.get("opened_cycle_index", 0)),
            opened_timestamp_utc=str(raw.get("opened_timestamp_utc", utc_now())),
            hwm_price=_as_float(raw.get("hwm_price"), _as_float(raw["entry_price"])),
            lwm_price=_as_float(raw.get("lwm_price"), _as_float(raw["entry_price"])),
            hwm_pnl_usd=_as_float(raw.get("hwm_pnl_usd")),
            lwm_pnl_usd=_as_float(raw.get("lwm_pnl_usd")),
            hwm_move_atr_from_entry=_as_float(raw.get("hwm_move_atr_from_entry")),
            remaining_fraction=_as_float(raw.get("remaining_fraction"), 1.0),
            state=str(raw.get("state", "OPEN_BOUND_PAPER_OBSERVATION")),
        )
    except Exception:
        return None


def write_position_state(pos: BoundPosition) -> None:
    _write_json(POSITION_STATE_PATH, {
        "position_state_status": "R60_16_BOUND_POSITION_STATE_OPEN",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "observation_id": pos.observation_id,
        "symbol": pos.symbol,
        "edge_type": pos.edge_type,
        "direction": pos.direction,
        "allocation_usd": _round8(pos.allocation_usd),
        "risk_heat_usd": _round8(pos.risk_heat_usd),
        "entry_price": _round8(pos.entry_price),
        "atr_reference_usd": _round8(pos.atr_reference_usd),
        "opened_cycle_index": pos.opened_cycle_index,
        "opened_timestamp_utc": pos.opened_timestamp_utc,
        "hwm_price": _round8(pos.hwm_price),
        "lwm_price": _round8(pos.lwm_price),
        "hwm_pnl_usd": _round8(pos.hwm_pnl_usd),
        "lwm_pnl_usd": _round8(pos.lwm_pnl_usd),
        "hwm_move_atr_from_entry": _round8(pos.hwm_move_atr_from_entry),
        "remaining_fraction": _round8(pos.remaining_fraction),
        "state": pos.state,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
    })


def open_bound_position(contract: dict[str, Any], entry_price: float, atr_reference_usd: float) -> BoundPosition:
    symbol = str(contract["candidate_symbol"])
    edge_type = str(contract["candidate_edge_type"])
    direction = str(contract["candidate_direction"])
    allocation = _as_float(contract.get("candidate_allocation_usd"), DEFAULT_ALLOCATION_USD)
    heat = _as_float(contract.get("candidate_risk_heat_usd"), DEFAULT_RISK_HEAT_USD)
    now = utc_now()
    return BoundPosition(
        observation_id=f"R60_16_BOUND_{symbol}_{int(time.time())}",
        symbol=symbol,
        edge_type=edge_type,
        direction=direction,
        allocation_usd=allocation,
        risk_heat_usd=heat,
        entry_price=entry_price,
        atr_reference_usd=atr_reference_usd,
        opened_cycle_index=0,
        opened_timestamp_utc=now,
        hwm_price=entry_price,
        lwm_price=entry_price,
    )


def update_position_extremes(pos: BoundPosition, current_price: float, current_pnl: float, current_move_atr: float) -> None:
    if pos.direction == "LONG":
        pos.hwm_price = max(pos.hwm_price, current_price)
        pos.lwm_price = min(pos.lwm_price, current_price)
    else:
        pos.hwm_price = min(pos.hwm_price, current_price) if pos.hwm_price else current_price
        pos.lwm_price = max(pos.lwm_price, current_price)
    pos.hwm_pnl_usd = max(pos.hwm_pnl_usd, current_pnl)
    pos.lwm_pnl_usd = min(pos.lwm_pnl_usd, current_pnl)
    pos.hwm_move_atr_from_entry = max(pos.hwm_move_atr_from_entry, current_move_atr)


def run_bound_candidate_consumer(
    cycles: int = 1,
    sleep_seconds: float = 0.0,
    allow_public_network: bool = False,
    progress: bool = False,
    overwrite: bool = False,
) -> dict[str, Any]:
    R60_ROOT.mkdir(parents=True, exist_ok=True)
    contract = _read_json(BOUND_CANDIDATE_CONTRACT_PATH)
    source_status = _read_json(SOURCE_R60_15_STATUS_PATH)
    contract_valid, blockers = validate_bound_contract(contract, source_status)

    if overwrite:
        for p in [CYCLE_LEDGER_PATH, OPEN_LEDGER_PATH, CLOSED_LEDGER_PATH]:
            try:
                p.unlink()
            except FileNotFoundError:
                pass

    opened_count = 0
    open_count = 0
    closed_count = 0
    fetch_failure_count = 0
    successful_public_response_count = 0
    last_price = 0.0
    final_pnl = 0.0
    route = ""

    pos = load_existing_position()

    if not contract_valid:
        report = {
            "r60_16_status": "R60_16_BOUND_CANDIDATE_CONSUMER_HELD",
            "r60_16_decision": "R60_16_HELD_BOUND_CANDIDATE_CONTRACT_INVALID_NO_OBSERVATION_OPENED",
            "version": VERSION,
            "step_name": STEP_NAME,
            "source_r60_15_status_loaded": bool(source_status),
            "bound_candidate_contract_loaded": bool(contract),
            "bound_candidate_contract_valid": False,
            "contract_blockers": blockers,
            "paper_observation_opened": False,
            "open_observation_count": 0,
            "closed_observation_count": 0,
            "paper_only": True,
            "public_data_only": True,
            "network_used": False,
            "api_key_required": False,
            "api_key_used": False,
            "private_endpoint_used": False,
            "signed_request_used": False,
            "order_endpoint_used": False,
            "paper_order_request_created": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "live_trading": False,
            "r60_16_passed": True,
            "next_step_allowed": "WAIT_FOR_VALID_R60_15_BOUND_CANDIDATE_CONTRACT",
            "blocker_summary": blockers,
        }
        _write_json(REPORT_PATH, report)
        _write_json(LATEST_STATUS_PATH, report)
        if progress:
            print(json.dumps(report, indent=2, sort_keys=True), flush=True)
        return report

    for cycle_index in range(max(1, cycles)):
        try:
            if pos is None:
                entry_price, route = fetch_public_price(str(contract["candidate_symbol"]), allow_public_network=allow_public_network)
                klines = fetch_klines(str(contract["candidate_symbol"]), allow_public_network=allow_public_network)
                successful_public_response_count += 2
                atr_reference_usd = compute_atr_from_klines(klines, fallback_price=entry_price)
                pos = open_bound_position(contract, entry_price=entry_price, atr_reference_usd=atr_reference_usd)
                opened_count += 1
                write_position_state(pos)
            else:
                last_price, route = fetch_public_price(pos.symbol, allow_public_network=allow_public_network)
                successful_public_response_count += 1
                current_pnl = paper_pnl_usd(pos.direction, pos.entry_price, last_price, pos.allocation_usd, pos.remaining_fraction)
                current_move_atr = move_atr_from_entry(pos.direction, pos.entry_price, last_price, pos.atr_reference_usd)
                update_position_extremes(pos, last_price, current_pnl, current_move_atr)
                write_position_state(pos)
                final_pnl = current_pnl

            if pos is not None:
                if last_price <= 0:
                    last_price = pos.entry_price
                current_pnl = paper_pnl_usd(pos.direction, pos.entry_price, last_price, pos.allocation_usd, pos.remaining_fraction)
                current_move_atr = move_atr_from_entry(pos.direction, pos.entry_price, last_price, pos.atr_reference_usd)
                cycle_row = {
                    "timestamp_utc": utc_now(),
                    "cycle_index": cycle_index,
                    "observation_id": pos.observation_id,
                    "symbol": pos.symbol,
                    "edge_type": pos.edge_type,
                    "direction": pos.direction,
                    "entry_price": _round8(pos.entry_price),
                    "public_price": _round8(last_price),
                    "allocation_usd": _round8(pos.allocation_usd),
                    "risk_heat_usd": _round8(pos.risk_heat_usd),
                    "unrealized_pnl_usd": _round8(current_pnl),
                    "move_atr_from_entry": _round8(current_move_atr),
                    "hwm_pnl_usd": _round8(pos.hwm_pnl_usd),
                    "lwm_pnl_usd": _round8(pos.lwm_pnl_usd),
                    "position_state": pos.state,
                    "price_route": route,
                    "paper_order_request_created": False,
                    "real_order_request_created": False,
                    "real_order_submitted": False,
                    "live_trading": False,
                }
                fields = list(cycle_row.keys())
                _append_csv(CYCLE_LEDGER_PATH, cycle_row, fields)
                final_pnl = current_pnl
            if sleep_seconds > 0 and cycle_index < cycles - 1:
                time.sleep(sleep_seconds)
        except Exception as exc:
            fetch_failure_count += 1
            if progress:
                print(f"r60.16_fetch_or_cycle_error={exc}", flush=True)
            break

    if pos is not None:
        open_count = 1 if pos.state == "OPEN_BOUND_PAPER_OBSERVATION" else 0
        open_row = {
            "timestamp_utc": utc_now(),
            "observation_id": pos.observation_id,
            "symbol": pos.symbol,
            "edge_type": pos.edge_type,
            "direction": pos.direction,
            "entry_price": _round8(pos.entry_price),
            "allocation_usd": _round8(pos.allocation_usd),
            "risk_heat_usd": _round8(pos.risk_heat_usd),
            "state": pos.state,
            "hwm_pnl_usd": _round8(pos.hwm_pnl_usd),
            "lwm_pnl_usd": _round8(pos.lwm_pnl_usd),
        }
        _write_csv(OPEN_LEDGER_PATH, [open_row], list(open_row.keys()))

    candidate_match = bool(pos and pos.symbol == contract.get("candidate_symbol") and pos.edge_type == contract.get("candidate_edge_type") and pos.direction == contract.get("candidate_direction"))
    report = {
        "r60_16_status": "R60_16_BOUND_CANDIDATE_CONSUMER_COMPLETED",
        "r60_16_decision": "R60_16_BOUND_CANDIDATE_OBSERVATION_OPENED_OR_MONITORED_NO_ORDERS" if candidate_match else "R60_16_HELD_CANDIDATE_MATCH_FAILED",
        "version": VERSION,
        "step_name": STEP_NAME,
        "source_r60_15_status_loaded": bool(source_status),
        "bound_candidate_contract_loaded": bool(contract),
        "bound_candidate_contract_valid": contract_valid,
        "candidate_symbol": contract.get("candidate_symbol"),
        "candidate_edge_type": contract.get("candidate_edge_type"),
        "candidate_direction": contract.get("candidate_direction"),
        "observed_symbol": pos.symbol if pos else None,
        "observed_edge_type": pos.edge_type if pos else None,
        "observed_direction": pos.direction if pos else None,
        "candidate_match_verified": candidate_match,
        "cycle_count": cycles,
        "opened_bound_observation_count": opened_count,
        "open_observation_count": open_count,
        "closed_observation_count": closed_count,
        "successful_public_response_count": successful_public_response_count,
        "fetch_failure_count": fetch_failure_count,
        "final_public_price_pnl_usd": _round8(final_pnl),
        "paper_only": True,
        "public_data_only": True,
        "network_used": bool(allow_public_network and successful_public_response_count > 0),
        "api_key_required": False,
        "api_key_used": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "r60_16_passed": bool(candidate_match and fetch_failure_count == 0),
        "next_step_allowed": "R60_16_BOUND_OBSERVATION_SHORT_MONITOR_ALLOWED" if candidate_match else "R60_16_REPAIR_REQUIRED",
        "blocker_summary": [] if candidate_match and fetch_failure_count == 0 else ["CANDIDATE_MATCH_OR_FETCH_FAILURE"],
    }

    _write_json(REPORT_PATH, report)
    _write_json(LATEST_STATUS_PATH, report)
    _write_json(SOURCE_OF_TRUTH_PATH, {
        "step_name": "r60.16 Source of Truth",
        "official_runtime_status": "BOUND_CANDIDATE_CONSUMER_PUBLIC_PAPER_ONLY",
        "report_path": str(REPORT_PATH),
        "latest_status_path": str(LATEST_STATUS_PATH),
        "position_state_path": str(POSITION_STATE_PATH),
        "cycle_ledger_path": str(CYCLE_LEDGER_PATH),
        "bound_candidate_contract_path": str(BOUND_CANDIDATE_CONTRACT_PATH),
        "candidate_match_verified": report.get("candidate_match_verified"),
        "r60_16_passed": report.get("r60_16_passed"),
        "no_orders": True,
    })

    if progress:
        for key in [
            "r60_16_status", "r60_16_decision", "version", "candidate_symbol",
            "observed_symbol", "candidate_match_verified", "opened_bound_observation_count",
            "open_observation_count", "successful_public_response_count", "fetch_failure_count",
            "final_public_price_pnl_usd", "r60_16_passed", "next_step_allowed", "blocker_summary",
        ]:
            print(f"{key}={report.get(key)}", flush=True)
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--cycles", type=int, default=1)
    parser.add_argument("--sleep-seconds", type=float, default=0.0)
    parser.add_argument("--allow-public-network", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    run_bound_candidate_consumer(
        cycles=args.cycles,
        sleep_seconds=args.sleep_seconds,
        allow_public_network=args.allow_public_network,
        progress=args.progress,
        overwrite=args.overwrite,
    )


if __name__ == "__main__":
    main()
