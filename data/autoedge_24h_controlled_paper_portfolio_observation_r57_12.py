"""AlSultanBot r57.12 - 24H Controlled Paper Portfolio Observation.

Observes the integrated r57 paper portfolio created by r57.11:
2 SHORT edges + 1 LONG hedge edge.

Safety boundaries:
- Public market data only; optional network fetch uses Binance public ticker endpoint only.
- No API keys, no private endpoints, no signed requests.
- No paper order request objects; ledger/observation rows only.
- No real orders and no live trading.
- Does not create new entries; it observes/marks/closes the paper observations opened by r57.11.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "0.45.7.57-r57.12"
STEP_NAME = "24H Controlled Paper Portfolio Observation"
OUTPUT_DIR = Path("memory") / "auto_edge_discovery_engine_r56"

SOURCE_R57_11_REPORT = OUTPUT_DIR / "r57_11_controlled_public_paper_portfolio_signal_pump_ledger_writer_report.json"
SOURCE_R57_11_RUNTIME_STATE = OUTPUT_DIR / "r57_11_paper_portfolio_runtime_state.json"
SOURCE_R57_11_OPEN_POSITIONS = OUTPUT_DIR / "r57_11_open_positions.csv"
SOURCE_R57_11_LEDGER = OUTPUT_DIR / "r57_11_paper_portfolio_ledger.csv"

REPORT_JSON = OUTPUT_DIR / "r57_12_24h_controlled_paper_portfolio_observation_report.json"
RUNTIME_STATE_JSON = OUTPUT_DIR / "r57_12_paper_portfolio_observation_state.json"
DASHBOARD_STATUS_JSON = OUTPUT_DIR / "r57_12_dashboard_status.json"
HEARTBEAT_CSV = OUTPUT_DIR / "r57_12_observation_heartbeat.csv"
PRICE_AUDIT_CSV = OUTPUT_DIR / "r57_12_price_source_audit.csv"
OPEN_POSITIONS_CSV = OUTPUT_DIR / "r57_12_open_positions.csv"
CLOSED_POSITIONS_CSV = OUTPUT_DIR / "r57_12_closed_positions.csv"
OBSERVATION_LEDGER_CSV = OUTPUT_DIR / "r57_12_portfolio_observation_ledger.csv"
SAFETY_CHECKS_CSV = OUTPUT_DIR / "r57_12_safety_checks.csv"
KILL_SWITCH_EVENTS_CSV = OUTPUT_DIR / "r57_12_kill_switch_events.csv"

DEFAULT_MAX_PAPER_CAPITAL_USD = 10000.0
DEFAULT_MAX_PAPER_POSITIONS = 5
DEFAULT_CYCLES = 1
DEFAULT_SLEEP_SECONDS = 60.0
DEFAULT_TARGET_HOURS = 24.0
EXPECTED_PORTFOLIO_EDGE_COUNT = 3
EXPECTED_SHORT_EDGE_COUNT = 2
EXPECTED_LONG_EDGE_COUNT = 1
OBSERVATION_MODE = "CONTROLLED_24H_PUBLIC_PAPER_PORTFOLIO_OBSERVATION_NO_REAL_ORDERS"
LOCAL_FALLBACK_MARKET_SOURCE = "LOCAL_PUBLIC_SNAPSHOT_FALLBACK"
BINANCE_24HR_TICKER_SOURCE = "BINANCE_PUBLIC_24HR_TICKER"
BINANCE_PUBLIC_TICKER_URL = "https://api.binance.com/api/v3/ticker/24hr"
NORMALIZED_PRICE_SOURCE_FIELD = "lastPrice"
SUPPORTED_SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "ADAUSDT", "DOGEUSDT", "LINKUSDT", "XRPUSDT", "TRXUSDT"]
TAKE_PROFIT_R = 1.0
STOP_LOSS_R = -1.0
R_UNIT_PRICE_MOVE_PERCENT = 0.50  # 0.50% price move = 1R for observation accounting only.


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path) -> Optional[Dict[str, Any]]:
    if not path.exists():
        return None
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, sort_keys=True)


def _read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    except OSError:
        return []


def _fieldnames(rows: Iterable[Dict[str, Any]], fallback: Optional[List[str]] = None) -> List[str]:
    keys: List[str] = []
    for row in rows:
        for key in row.keys():
            if key not in keys:
                keys.append(key)
    return keys or fallback or ["empty"]


def _write_csv(path: Path, rows: Iterable[Dict[str, Any]], fieldnames: Optional[List[str]] = None) -> None:
    row_list = list(rows)
    if fieldnames is None:
        fieldnames = _fieldnames(row_list)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in row_list:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def _append_csv(path: Path, rows: Iterable[Dict[str, Any]], fieldnames: Optional[List[str]] = None) -> None:
    row_list = list(rows)
    if not row_list:
        return
    if fieldnames is None:
        if path.exists():
            existing = _read_csv(path)
            fieldnames = _fieldnames(existing + row_list)
        else:
            fieldnames = _fieldnames(row_list)
    path.parent.mkdir(parents=True, exist_ok=True)
    exists = path.exists() and path.stat().st_size > 0
    with path.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not exists:
            writer.writeheader()
        for row in row_list:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def _bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "y", "passed"}
    return bool(value)


def _int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        val = float(value)
        if not math.isfinite(val):
            return default
        return val
    except (TypeError, ValueError):
        return default


def _source_value(primary: Dict[str, Any], fallback: Dict[str, Any], key: str, default: Any = None) -> Any:
    if key in primary and primary.get(key) not in (None, ""):
        return primary.get(key)
    if key in fallback and fallback.get(key) not in (None, ""):
        return fallback.get(key)
    return default


def local_public_snapshot() -> List[Dict[str, Any]]:
    return [
        {"symbol": "BTCUSDT", "lastPrice": "68120.50", "priceChangePercent": "0.72", "quoteVolume": "1570000000"},
        {"symbol": "ETHUSDT", "lastPrice": "3542.20", "priceChangePercent": "0.88", "quoteVolume": "980000000"},
        {"symbol": "BNBUSDT", "lastPrice": "602.10", "priceChangePercent": "0.31", "quoteVolume": "190000000"},
        {"symbol": "SOLUSDT", "lastPrice": "151.44", "priceChangePercent": "1.25", "quoteVolume": "410000000"},
        {"symbol": "ADAUSDT", "lastPrice": "0.4562", "priceChangePercent": "-0.18", "quoteVolume": "120000000"},
        {"symbol": "DOGEUSDT", "lastPrice": "0.1625", "priceChangePercent": "1.85", "quoteVolume": "260000000"},
        {"symbol": "LINKUSDT", "lastPrice": "17.82", "priceChangePercent": "0.43", "quoteVolume": "95000000"},
        {"symbol": "XRPUSDT", "lastPrice": "0.5361", "priceChangePercent": "-0.24", "quoteVolume": "130000000"},
        {"symbol": "TRXUSDT", "lastPrice": "0.1134", "priceChangePercent": "0.12", "quoteVolume": "70000000"},
    ]


def fetch_public_tickers(allow_public_network: bool, timeout_seconds: float = 6.0) -> Tuple[List[Dict[str, Any]], str, bool, bool, str]:
    if not allow_public_network:
        return local_public_snapshot(), LOCAL_FALLBACK_MARKET_SOURCE, False, False, "PUBLIC_NETWORK_NOT_ALLOWED_FALLBACK_USED"
    try:
        req = urllib.request.Request(BINANCE_PUBLIC_TICKER_URL, headers={"User-Agent": "AlSultanBot-r57.12-public-paper"})
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            raw = resp.read().decode("utf-8")
        payload = json.loads(raw)
        if not isinstance(payload, list):
            raise ValueError("public ticker payload is not a list")
        filtered = [row for row in payload if isinstance(row, dict) and row.get("symbol") in SUPPORTED_SYMBOLS]
        if not filtered:
            raise ValueError("no supported symbols in public ticker payload")
        return filtered, BINANCE_24HR_TICKER_SOURCE, True, True, "PUBLIC_NETWORK_FETCH_SUCCEEDED"
    except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError, OSError) as exc:
        return local_public_snapshot(), LOCAL_FALLBACK_MARKET_SOURCE, False, True, f"PUBLIC_NETWORK_FETCH_FAILED_FALLBACK_USED:{exc.__class__.__name__}"


def normalize_tickers(tickers: List[Dict[str, Any]], created_at: str, market_source: str) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for row in tickers:
        symbol = str(row.get("symbol", "")).upper()
        if symbol not in SUPPORTED_SYMBOLS:
            continue
        last_price = _float(row.get("lastPrice"), 0.0)
        if last_price <= 0:
            continue
        rows.append({
            "created_utc": created_at,
            "symbol": symbol,
            "lastPrice": last_price,
            "priceChangePercent": _float(row.get("priceChangePercent"), 0.0),
            "quoteVolume": _float(row.get("quoteVolume"), 0.0),
            "normalized_price_source_field": NORMALIZED_PRICE_SOURCE_FIELD,
            "market_source": market_source,
        })
    return rows


def price_map(tickers: Sequence[Dict[str, Any]]) -> Dict[str, float]:
    return {str(t.get("symbol", "")).upper(): _float(t.get("lastPrice")) for t in tickers if _float(t.get("lastPrice")) > 0}


def load_sources(memory_dir: Path) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]], List[Dict[str, str]], List[Dict[str, str]], Dict[str, Any]]:
    report_path = memory_dir / SOURCE_R57_11_REPORT.name
    state_path = memory_dir / SOURCE_R57_11_RUNTIME_STATE.name
    open_path = memory_dir / SOURCE_R57_11_OPEN_POSITIONS.name
    ledger_path = memory_dir / SOURCE_R57_11_LEDGER.name
    report = _read_json(report_path)
    state = _read_json(state_path)
    open_rows = _read_csv(open_path)
    ledger_rows = _read_csv(ledger_path)
    meta = {
        "source_r57_11_report_loaded": report is not None,
        "source_r57_11_runtime_state_loaded": state is not None,
        "source_r57_11_open_positions_loaded": bool(open_rows),
        "source_r57_11_ledger_loaded": bool(ledger_rows),
        "source_r57_11_report_path": str(report_path),
        "source_r57_11_runtime_state_path": str(state_path),
        "source_r57_11_open_positions_path": str(open_path),
        "source_r57_11_ledger_path": str(ledger_path),
    }
    return report, state, open_rows, ledger_rows, meta


def seed_open_positions(memory_dir: Path, source_rows: List[Dict[str, str]], append: bool) -> List[Dict[str, Any]]:
    r57_12_open_path = memory_dir / OPEN_POSITIONS_CSV.name
    if append and r57_12_open_path.exists():
        rows = _read_csv(r57_12_open_path)
        if rows:
            return [dict(row) for row in rows]
    return [dict(row) for row in source_rows]


def compute_unrealized_r(direction: str, entry_price: float, latest_price: float) -> float:
    if entry_price <= 0 or latest_price <= 0:
        return 0.0
    direction_norm = direction.upper()
    if direction_norm == "SELL_PAPER":
        pct_move = (entry_price - latest_price) / entry_price * 100.0
    else:
        pct_move = (latest_price - entry_price) / entry_price * 100.0
    return round(pct_move / R_UNIT_PRICE_MOVE_PERCENT, 6)


def update_positions(
    open_rows: Sequence[Dict[str, Any]],
    latest_prices: Dict[str, float],
    created_at: str,
    cycle_id: str,
    max_age_cycles: int,
    max_capital: float,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    still_open: List[Dict[str, Any]] = []
    closed: List[Dict[str, Any]] = []
    ledger_events: List[Dict[str, Any]] = []
    rejections: List[Dict[str, Any]] = []

    for row in open_rows:
        pos = dict(row)
        symbol = str(pos.get("symbol", "")).upper()
        latest = latest_prices.get(symbol)
        if latest is None or latest <= 0:
            pos["last_update_at"] = created_at
            still_open.append(pos)
            rejections.append({
                "created_utc": created_at,
                "cycle_id": cycle_id,
                "paper_position_id": pos.get("paper_position_id", ""),
                "symbol": symbol,
                "rejection_reason": "LATEST_PRICE_NOT_AVAILABLE",
            })
            continue
        entry = _float(pos.get("entry_price"), 0.0)
        direction = str(pos.get("direction", ""))
        unrealized_r = compute_unrealized_r(direction, entry, latest)
        age_cycles = _int(pos.get("age_cycles"), 0) + 1
        risk_budget_usd = _float(pos.get("risk_budget_usd"), max_capital * 0.01)
        paper_pnl_usd = round(unrealized_r * risk_budget_usd, 6)
        pos.update({
            "last_update_at": created_at,
            "latest_price": latest,
            "latest_price_source_field": NORMALIZED_PRICE_SOURCE_FIELD,
            "age_cycles": age_cycles,
            "unrealized_r": unrealized_r,
            "paper_unrealized_pnl_usd": paper_pnl_usd,
            "status": "OPEN_PAPER_OBSERVATION",
        })

        close_reason = ""
        if unrealized_r >= TAKE_PROFIT_R:
            close_reason = "TAKE_PROFIT_R_REACHED"
        elif unrealized_r <= STOP_LOSS_R:
            close_reason = "STOP_LOSS_R_REACHED"
        elif max_age_cycles > 0 and age_cycles >= max_age_cycles:
            close_reason = "MAX_OBSERVATION_AGE_REACHED"

        event = dict(pos)
        event.update({
            "cycle_id": cycle_id,
            "ledger_event": "MARK_TO_MARKET_UPDATE",
            "paper_order_request_created": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "live_trading": False,
        })
        ledger_events.append(event)

        if close_reason:
            closed_row = dict(pos)
            closed_row.update({
                "closed_utc": created_at,
                "close_reason": close_reason,
                "realized_r": unrealized_r,
                "paper_pnl_usd": paper_pnl_usd,
                "status": "CLOSED_PAPER_OBSERVATION",
                "exit_price": latest,
                "exit_price_source_field": NORMALIZED_PRICE_SOURCE_FIELD,
                "paper_order_request_created": False,
                "real_order_request_created": False,
                "real_order_submitted": False,
                "live_trading": False,
            })
            closed.append(closed_row)
            close_event = dict(closed_row)
            close_event["cycle_id"] = cycle_id
            close_event["ledger_event"] = "CLOSE_PAPER_OBSERVATION"
            ledger_events.append(close_event)
        else:
            still_open.append(pos)

    return still_open, closed, ledger_events, rejections


def build_safety_checks(source_report: Dict[str, Any], source_state: Dict[str, Any], max_positions: int, open_count: int, network_used: bool, allow_public_network: bool) -> List[Dict[str, Any]]:
    checks = [
        ("source_r57_11_passed", _bool(source_report.get("r57_11_passed"))),
        ("source_signal_pump_started", _bool(source_report.get("signal_pump_started"))),
        ("source_ledger_writer_started", _bool(source_report.get("ledger_writer_started"))),
        ("source_price_integrity_passed", _bool(source_report.get("price_integrity_passed"))),
        ("source_risk_engine_final_authority", _bool(source_report.get("risk_engine_final_authority", True))),
        ("source_paper_portfolio_started", _bool(source_state.get("paper_portfolio_started", source_report.get("paper_portfolio_started", True)))),
        ("open_positions_within_cap", open_count <= max_positions),
        ("public_network_only_when_allowed", (not network_used) or allow_public_network),
        ("normalized_price_source_lastPrice", NORMALIZED_PRICE_SOURCE_FIELD == "lastPrice"),
        ("no_paper_order_request_created", True),
        ("no_real_order_request_created", True),
        ("no_real_order_submitted", True),
        ("no_live_trading", True),
    ]
    return [{"check_name": name, "passed": bool(passed)} for name, passed in checks]


def _init_output_files(memory_dir: Path, overwrite: bool) -> None:
    if not overwrite:
        return
    for path in [REPORT_JSON, RUNTIME_STATE_JSON, DASHBOARD_STATUS_JSON, HEARTBEAT_CSV, PRICE_AUDIT_CSV, OPEN_POSITIONS_CSV, CLOSED_POSITIONS_CSV, OBSERVATION_LEDGER_CSV, SAFETY_CHECKS_CSV, KILL_SWITCH_EVENTS_CSV]:
        target = memory_dir / path.name
        if target.exists():
            target.unlink()


def run_observation_cycle(
    *,
    root: Optional[Path] = None,
    operator_id: str = "LOCAL_OPERATOR",
    max_paper_capital_usd: float = DEFAULT_MAX_PAPER_CAPITAL_USD,
    max_paper_positions: int = DEFAULT_MAX_PAPER_POSITIONS,
    allow_public_network: bool = False,
    append: bool = False,
    overwrite: bool = False,
    max_age_cycles: int = 1440,
) -> Dict[str, Any]:
    project_root = Path.cwd() if root is None else Path(root)
    memory_dir = project_root / OUTPUT_DIR
    memory_dir.mkdir(parents=True, exist_ok=True)
    if overwrite:
        _init_output_files(memory_dir, overwrite=True)

    source_report, source_state, source_open_rows, source_ledger_rows, source_meta = load_sources(memory_dir)
    blockers: List[str] = []
    if source_report is None:
        blockers.append("SOURCE_R57_11_REPORT_MISSING")
        source_report = {}
    if source_state is None:
        blockers.append("SOURCE_R57_11_RUNTIME_STATE_MISSING")
        source_state = {}
    if not source_open_rows:
        blockers.append("SOURCE_R57_11_OPEN_POSITIONS_MISSING")
    if not source_ledger_rows:
        blockers.append("SOURCE_R57_11_LEDGER_MISSING")

    source_r57_11_passed = _bool(source_report.get("r57_11_passed"))
    source_signal_pump_started = _bool(source_report.get("signal_pump_started"))
    source_ledger_writer_started = _bool(source_report.get("ledger_writer_started"))
    source_price_integrity_passed = _bool(source_report.get("price_integrity_passed"))
    source_max_positions = _int(_source_value(source_report, source_state, "max_paper_positions", 0))
    portfolio_edge_count = _int(_source_value(source_report, source_state, "portfolio_edge_count", EXPECTED_PORTFOLIO_EDGE_COUNT))
    short_edge_count = _int(_source_value(source_report, source_state, "short_edge_count", EXPECTED_SHORT_EDGE_COUNT))
    long_edge_count = _int(_source_value(source_report, source_state, "long_edge_count", EXPECTED_LONG_EDGE_COUNT))

    if not source_r57_11_passed:
        blockers.append("SOURCE_R57_11_NOT_PASSED")
    if not source_signal_pump_started:
        blockers.append("SOURCE_SIGNAL_PUMP_NOT_STARTED")
    if not source_ledger_writer_started:
        blockers.append("SOURCE_LEDGER_WRITER_NOT_STARTED")
    if not source_price_integrity_passed:
        blockers.append("SOURCE_PRICE_INTEGRITY_NOT_PASSED")
    if source_max_positions and source_max_positions != max_paper_positions:
        blockers.append("REQUESTED_MAX_POSITIONS_DOES_NOT_MATCH_SOURCE_CAP")
    if portfolio_edge_count != EXPECTED_PORTFOLIO_EDGE_COUNT or short_edge_count != EXPECTED_SHORT_EDGE_COUNT or long_edge_count != EXPECTED_LONG_EDGE_COUNT:
        blockers.append("SOURCE_PORTFOLIO_STRUCTURE_MISMATCH")

    created_at = utc_now()
    session_id = str(_source_value(source_state, source_report, "session_id", "R57_9_SESSION_ACTIVE"))
    cycle_id = f"R57_12_CYCLE_{created_at.replace(':', '').replace('-', '').split('.')[0]}"

    open_before = seed_open_positions(memory_dir, source_open_rows, append=append)
    tickers_raw, market_source, network_used, public_network_requests_executed, market_fetch_status = fetch_public_tickers(allow_public_network)
    tickers = normalize_tickers(tickers_raw, created_at, market_source)
    latest_prices = price_map(tickers)

    open_after, closed_this_cycle, ledger_events, price_rejections = update_positions(
        open_before,
        latest_prices,
        created_at,
        cycle_id,
        max_age_cycles,
        max_paper_capital_usd,
    )

    safety_checks = build_safety_checks(source_report, source_state, max_paper_positions, len(open_after), network_used, allow_public_network)
    failed_safety = [row for row in safety_checks if not row["passed"]]
    if failed_safety:
        blockers.append("OBSERVATION_SAFETY_CHECK_FAILURES_PRESENT")
    if not tickers:
        blockers.append("NO_PUBLIC_MARKET_TICKERS_AVAILABLE")
    if len(open_after) > max_paper_positions:
        blockers.append("OPEN_POSITION_COUNT_ABOVE_APPROVED_CAP")
    if price_rejections and len(price_rejections) == len(open_before):
        blockers.append("NO_OPEN_POSITION_COULD_BE_PRICED")

    kill_switch_events: List[Dict[str, Any]] = []
    total_unrealized_r = round(sum(_float(row.get("unrealized_r")) for row in open_after), 6)
    total_realized_r_this_cycle = round(sum(_float(row.get("realized_r")) for row in closed_this_cycle), 6)
    total_unrealized_pnl_usd = round(sum(_float(row.get("paper_unrealized_pnl_usd")) for row in open_after), 6)
    total_realized_pnl_this_cycle_usd = round(sum(_float(row.get("paper_pnl_usd")) for row in closed_this_cycle), 6)
    kill_switch_triggered = total_unrealized_r <= -6.0 or len(open_after) > max_paper_positions
    if kill_switch_triggered:
        kill_switch_events.append({
            "created_utc": created_at,
            "cycle_id": cycle_id,
            "event": "OBSERVATION_KILL_SWITCH_TRIGGERED",
            "total_unrealized_r": total_unrealized_r,
            "open_position_count": len(open_after),
            "detail": "Paper observation kill switch only; no real trading action.",
        })
        blockers.append("OBSERVATION_KILL_SWITCH_TRIGGERED")

    observation_passed = len(blockers) == 0
    observation_cycle_completed = observation_passed
    observation_started = source_r57_11_passed and source_signal_pump_started and bool(open_before)
    observation_status = "OBSERVATION_ACTIVE" if observation_started else "OBSERVATION_HELD"

    heartbeat_row = {
        "created_utc": created_at,
        "cycle_id": cycle_id,
        "session_id": session_id,
        "operator_id": operator_id,
        "observation_status": observation_status,
        "market_source": market_source,
        "open_position_count": len(open_after),
        "closed_position_count_this_cycle": len(closed_this_cycle),
        "total_unrealized_r": total_unrealized_r,
        "network_used": network_used,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
    }

    runtime_state = {
        "version": VERSION,
        "session_id": session_id,
        "cycle_id": cycle_id,
        "updated_utc": created_at,
        "observation_mode": OBSERVATION_MODE,
        "observation_status": observation_status,
        "observation_started": observation_started,
        "observation_cycle_completed": observation_cycle_completed,
        "target_observation_hours": DEFAULT_TARGET_HOURS,
        "paper_portfolio_started": True,
        "signal_pump_started": True,
        "ledger_writer_started": True,
        "market_source": market_source,
        "normalized_price_source_field": NORMALIZED_PRICE_SOURCE_FIELD,
        "max_paper_capital_usd": max_paper_capital_usd,
        "max_paper_positions": max_paper_positions,
        "portfolio_edge_count": portfolio_edge_count,
        "short_edge_count": short_edge_count,
        "long_edge_count": long_edge_count,
        "open_position_count": len(open_after),
        "closed_position_count_this_cycle": len(closed_this_cycle),
        "total_unrealized_r": total_unrealized_r,
        "total_realized_r_this_cycle": total_realized_r_this_cycle,
        "total_unrealized_pnl_usd": total_unrealized_pnl_usd,
        "total_realized_pnl_this_cycle_usd": total_realized_pnl_this_cycle_usd,
        "kill_switch_triggered": kill_switch_triggered,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "network_used": network_used,
        "risk_engine_final_authority": True,
    }

    dashboard_status = dict(runtime_state)
    dashboard_status["r57_12_status"] = "24H_CONTROLLED_PAPER_PORTFOLIO_OBSERVATION_COMPLETED"
    dashboard_status["r57_12_passed"] = observation_passed

    report: Dict[str, Any] = {
        "r57_12_status": "24H_CONTROLLED_PAPER_PORTFOLIO_OBSERVATION_COMPLETED",
        "r57_12_decision": (
            "R57_12_24H_CONTROLLED_PAPER_PORTFOLIO_OBSERVATION_RUNNING_READY_FOR_CONTINUED_OBSERVATION_NO_REAL_ORDERS"
            if observation_passed
            else "R57_12_24H_CONTROLLED_PAPER_PORTFOLIO_OBSERVATION_HELD_NO_REAL_ORDERS"
        ),
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": created_at,
        "cycle_id": cycle_id,
        "session_id": session_id,
        **source_meta,
        "source_r57_11_passed": source_r57_11_passed,
        "source_signal_pump_started": source_signal_pump_started,
        "source_ledger_writer_started": source_ledger_writer_started,
        "source_price_integrity_passed": source_price_integrity_passed,
        "source_max_paper_positions": source_max_positions,
        "max_paper_positions": max_paper_positions,
        "max_paper_capital_usd": max_paper_capital_usd,
        "portfolio_edge_count": portfolio_edge_count,
        "short_edge_count": short_edge_count,
        "long_edge_count": long_edge_count,
        "selected_candidate_id": "R57_2_LONG_R57_2_MARKET_BREADTH_UPSIDE_Q90",
        "selected_mechanism": "MARKET_WIDE_UPSIDE_BREADTH",
        "observation_mode": OBSERVATION_MODE,
        "target_observation_hours": DEFAULT_TARGET_HOURS,
        "observation_started": observation_started,
        "observation_cycle_completed": observation_cycle_completed,
        "allow_public_network": allow_public_network,
        "public_market_data_read": bool(tickers),
        "market_source": market_source,
        "market_fetch_status": market_fetch_status,
        "network_used": network_used,
        "public_network_requests_executed": public_network_requests_executed,
        "normalized_price_source_field": NORMALIZED_PRICE_SOURCE_FIELD,
        "raw_ticker_audit_record_count": len(tickers),
        "source_open_position_count": len(source_open_rows),
        "open_position_count_before_cycle": len(open_before),
        "closed_position_count_this_cycle": len(closed_this_cycle),
        "open_position_count": len(open_after),
        "ledger_rows_appended_this_cycle": len(ledger_events),
        "price_update_rejection_count": len(price_rejections),
        "total_unrealized_r": total_unrealized_r,
        "total_realized_r_this_cycle": total_realized_r_this_cycle,
        "total_unrealized_pnl_usd": total_unrealized_pnl_usd,
        "total_realized_pnl_this_cycle_usd": total_realized_pnl_this_cycle_usd,
        "price_integrity_passed": len(price_rejections) < len(open_before) if open_before else False,
        "ledger_writer_started": True,
        "signal_pump_started": True,
        "runner_execution_started": True,
        "paper_portfolio_started": True,
        "kill_switch_triggered": kill_switch_triggered,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "runtime_activation_created": False,
        "safety_review_passed": len(failed_safety) == 0,
        "risk_engine_final_authority": True,
        "controlled_24h_paper_portfolio_observation_passed": observation_passed,
        "r57_12_passed": observation_passed,
        "next_step_allowed": (
            "CONTINUE_R57_12_24H_OBSERVATION_THEN_R57_13_OBSERVATION_REVIEW_NO_REAL_ORDERS"
            if observation_passed
            else "REPAIR_REQUIRED_NO_REAL_ORDERS"
        ),
        "blocker_summary": blockers,
        "report_path": str(memory_dir / REPORT_JSON.name),
    }

    # CSV fields intentionally cover both open and closed rows.
    position_fields = [
        "created_utc", "last_update_at", "closed_utc", "session_id", "paper_position_id", "edge_id", "edge_slot", "mechanism",
        "symbol", "direction", "entry_price", "latest_price", "exit_price", "entry_price_source_field", "latest_price_source_field",
        "exit_price_source_field", "risk_budget_usd", "age_cycles", "unrealized_r", "realized_r", "paper_unrealized_pnl_usd", "paper_pnl_usd",
        "close_reason", "status", "paper_order_request_created", "real_order_request_created", "real_order_submitted", "live_trading",
    ]
    ledger_fields = position_fields + ["cycle_id", "ledger_event"]
    ticker_fields = ["created_utc", "symbol", "lastPrice", "priceChangePercent", "quoteVolume", "normalized_price_source_field", "market_source"]
    heartbeat_fields = list(heartbeat_row.keys())
    safety_fields = ["check_name", "passed"]

    _write_json(memory_dir / REPORT_JSON.name, report)
    _write_json(memory_dir / RUNTIME_STATE_JSON.name, runtime_state)
    _write_json(memory_dir / DASHBOARD_STATUS_JSON.name, dashboard_status)
    _append_csv(memory_dir / HEARTBEAT_CSV.name, [heartbeat_row], heartbeat_fields)
    _append_csv(memory_dir / PRICE_AUDIT_CSV.name, tickers, ticker_fields)
    _write_csv(memory_dir / OPEN_POSITIONS_CSV.name, open_after, position_fields)
    _append_csv(memory_dir / CLOSED_POSITIONS_CSV.name, closed_this_cycle, position_fields)
    _append_csv(memory_dir / OBSERVATION_LEDGER_CSV.name, ledger_events, ledger_fields)
    _write_csv(memory_dir / SAFETY_CHECKS_CSV.name, safety_checks, safety_fields)
    _append_csv(memory_dir / KILL_SWITCH_EVENTS_CSV.name, kill_switch_events)

    return report


def run_default_24h_controlled_paper_portfolio_observation(
    *,
    root: Optional[Path] = None,
    operator_id: str = "LOCAL_OPERATOR",
    max_paper_capital_usd: float = DEFAULT_MAX_PAPER_CAPITAL_USD,
    max_paper_positions: int = DEFAULT_MAX_PAPER_POSITIONS,
    allow_public_network: bool = False,
    overwrite: bool = False,
    append: bool = False,
    cycles: int = DEFAULT_CYCLES,
    sleep_seconds: float = 0.0,
    max_age_cycles: int = 1440,
) -> Dict[str, Any]:
    if cycles <= 0:
        cycles = 1
    final_report: Dict[str, Any] = {}
    for idx in range(cycles):
        final_report = run_observation_cycle(
            root=root,
            operator_id=operator_id,
            max_paper_capital_usd=max_paper_capital_usd,
            max_paper_positions=max_paper_positions,
            allow_public_network=allow_public_network,
            append=(append or idx > 0),
            overwrite=(overwrite and idx == 0),
            max_age_cycles=max_age_cycles,
        )
        if idx < cycles - 1 and sleep_seconds > 0:
            time.sleep(sleep_seconds)
    final_report["requested_cycle_count"] = cycles
    final_report["completed_cycle_count"] = cycles
    # Persist final cycle count fields.
    root_path = Path.cwd() if root is None else Path(root)
    report_path = root_path / OUTPUT_DIR / REPORT_JSON.name
    existing = _read_json(report_path) or final_report
    existing.update({"requested_cycle_count": cycles, "completed_cycle_count": cycles})
    _write_json(report_path, existing)
    return existing


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=STEP_NAME)
    p.add_argument("--operator-id", default="LOCAL_OPERATOR")
    p.add_argument("--max-paper-capital-usd", type=float, default=DEFAULT_MAX_PAPER_CAPITAL_USD)
    p.add_argument("--max-paper-positions", type=int, default=DEFAULT_MAX_PAPER_POSITIONS)
    p.add_argument("--allow-public-network", action="store_true")
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--append", action="store_true")
    p.add_argument("--cycles", type=int, default=DEFAULT_CYCLES)
    p.add_argument("--sleep-seconds", type=float, default=0.0)
    p.add_argument("--duration-hours", type=float, default=0.0, help="Optional helper; if >0 and cycles not explicitly raised, cycles are derived from duration/sleep.")
    p.add_argument("--max-age-cycles", type=int, default=1440)
    p.add_argument("--progress", action="store_true")
    return p


def main(argv: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    cycles = args.cycles
    if args.duration_hours > 0 and args.sleep_seconds > 0 and cycles == DEFAULT_CYCLES:
        cycles = max(1, int(args.duration_hours * 3600 / args.sleep_seconds))
    report = run_default_24h_controlled_paper_portfolio_observation(
        operator_id=args.operator_id,
        max_paper_capital_usd=args.max_paper_capital_usd,
        max_paper_positions=args.max_paper_positions,
        allow_public_network=args.allow_public_network,
        overwrite=args.overwrite,
        append=args.append,
        cycles=cycles,
        sleep_seconds=args.sleep_seconds,
        max_age_cycles=args.max_age_cycles,
    )
    if args.progress:
        keys = [
            "r57_12_status", "r57_12_decision", "version", "source_r57_11_report_loaded", "source_r57_11_runtime_state_loaded",
            "source_r57_11_open_positions_loaded", "source_r57_11_ledger_loaded", "source_r57_11_passed", "source_signal_pump_started",
            "source_ledger_writer_started", "source_price_integrity_passed", "source_max_paper_positions", "max_paper_positions", "max_paper_capital_usd",
            "portfolio_edge_count", "short_edge_count", "long_edge_count", "selected_candidate_id", "selected_mechanism", "observation_mode",
            "target_observation_hours", "observation_started", "observation_cycle_completed", "requested_cycle_count", "completed_cycle_count",
            "allow_public_network", "public_market_data_read", "market_source", "market_fetch_status", "network_used", "public_network_requests_executed",
            "normalized_price_source_field", "raw_ticker_audit_record_count", "source_open_position_count", "open_position_count_before_cycle",
            "closed_position_count_this_cycle", "open_position_count", "ledger_rows_appended_this_cycle", "price_update_rejection_count",
            "total_unrealized_r", "total_realized_r_this_cycle", "total_unrealized_pnl_usd", "total_realized_pnl_this_cycle_usd",
            "price_integrity_passed", "ledger_writer_started", "signal_pump_started", "runner_execution_started", "paper_portfolio_started",
            "kill_switch_triggered", "paper_order_request_created", "real_order_request_created", "real_order_submitted", "live_trading", "runtime_activation_created",
            "safety_review_passed", "risk_engine_final_authority", "controlled_24h_paper_portfolio_observation_passed", "r57_12_passed",
            "next_step_allowed", "blocker_summary", "report_path",
        ]
        for key in keys:
            print(f"{key}={report.get(key)}")
    return report


if __name__ == "__main__":
    result = main()
    raise SystemExit(0 if result.get("r57_12_passed") else 1)
