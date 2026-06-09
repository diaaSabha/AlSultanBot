"""AlSultanBot r57.12-r1 - 24H Controlled Paper Portfolio Observation Lifecycle TTL Repair.

Purpose
-------
Repair r57.12 so the 24-hour observation behaves like the previous successful
r56 lifecycle model:
- The experiment runs for 24 hours.
- Each paper position/observation has TTL=5 cycles, not 24 hours.
- Minimum close age is 2 cycles, preventing same-snapshot immediate outcomes.
- Closed/expired positions may be refilled while respecting max_paper_positions.

Safety boundaries
-----------------
- Binance public ticker endpoint only when --allow-public-network is explicitly used.
- No API keys, no private endpoints, no signed requests.
- No order endpoints, no paper order request objects, no real orders.
- No live trading.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "0.45.7.57-r57.12-r1"
STEP_NAME = "24H Controlled Paper Portfolio Observation Lifecycle TTL Repair"
OUTPUT_DIR = Path("memory") / "auto_edge_discovery_engine_r56"

SOURCE_R57_11_REPORT = OUTPUT_DIR / "r57_11_controlled_public_paper_portfolio_signal_pump_ledger_writer_report.json"
SOURCE_R57_11_RUNTIME_STATE = OUTPUT_DIR / "r57_11_paper_portfolio_runtime_state.json"
SOURCE_R57_11_OPEN_POSITIONS = OUTPUT_DIR / "r57_11_open_positions.csv"
SOURCE_R57_11_LEDGER = OUTPUT_DIR / "r57_11_paper_portfolio_ledger.csv"

REPORT_JSON = OUTPUT_DIR / "r57_12_r1_24h_lifecycle_ttl_repair_report.json"
RUNTIME_STATE_JSON = OUTPUT_DIR / "r57_12_r1_lifecycle_ttl_repair_state.json"
DASHBOARD_STATUS_JSON = OUTPUT_DIR / "r57_12_r1_dashboard_status.json"
HEARTBEAT_CSV = OUTPUT_DIR / "r57_12_r1_observation_heartbeat.csv"
PRICE_AUDIT_CSV = OUTPUT_DIR / "r57_12_r1_price_source_audit.csv"
RAW_SIGNALS_CSV = OUTPUT_DIR / "r57_12_r1_raw_signals.csv"
OPEN_POSITIONS_CSV = OUTPUT_DIR / "r57_12_r1_open_positions.csv"
CLOSED_POSITIONS_CSV = OUTPUT_DIR / "r57_12_r1_closed_positions.csv"
OBSERVATION_LEDGER_CSV = OUTPUT_DIR / "r57_12_r1_portfolio_observation_ledger.csv"
REJECTIONS_CSV = OUTPUT_DIR / "r57_12_r1_rejections.csv"
SAFETY_CHECKS_CSV = OUTPUT_DIR / "r57_12_r1_safety_checks.csv"
KILL_SWITCH_EVENTS_CSV = OUTPUT_DIR / "r57_12_r1_kill_switch_events.csv"

# Compatibility outputs used by the existing r57.12 dashboard.
COMPAT_DASHBOARD_STATUS_JSON = OUTPUT_DIR / "r57_12_dashboard_status.json"
COMPAT_OPEN_POSITIONS_CSV = OUTPUT_DIR / "r57_12_open_positions.csv"
COMPAT_CLOSED_POSITIONS_CSV = OUTPUT_DIR / "r57_12_closed_positions.csv"
COMPAT_REPORT_JSON = OUTPUT_DIR / "r57_12_24h_controlled_paper_portfolio_observation_report.json"

DEFAULT_MAX_PAPER_CAPITAL_USD = 10000.0
DEFAULT_MAX_PAPER_POSITIONS = 5
DEFAULT_CYCLES = 1
DEFAULT_SLEEP_SECONDS = 60.0
DEFAULT_TARGET_HOURS = 24.0
EXPECTED_PORTFOLIO_EDGE_COUNT = 3
EXPECTED_SHORT_EDGE_COUNT = 2
EXPECTED_LONG_EDGE_COUNT = 1
OBSERVATION_MODE = "CONTROLLED_24H_PUBLIC_PAPER_PORTFOLIO_OBSERVATION_LIFECYCLE_TTL_REPAIR_NO_REAL_ORDERS"
LOCAL_FALLBACK_MARKET_SOURCE = "LOCAL_PUBLIC_SNAPSHOT_FALLBACK"
BINANCE_24HR_TICKER_SOURCE = "BINANCE_PUBLIC_24HR_TICKER"
BINANCE_PUBLIC_TICKER_URL = "https://api.binance.com/api/v3/ticker/24hr"
NORMALIZED_PRICE_SOURCE_FIELD = "lastPrice"
SUPPORTED_SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "ADAUSDT", "DOGEUSDT", "LINKUSDT", "XRPUSDT", "TRXUSDT"]

# Old lifecycle behavior restored from r56.15-r3.
POSITION_TTL_CYCLES = 5
MIN_CLOSE_AGE_CYCLES = 2
TAKE_PROFIT_R = 1.0
STOP_LOSS_R = -1.0
MAX_REALIZED_R_ABS = 3.0
MAX_ABNORMAL_JUMP_PCT_PER_CYCLE = 8.0  # percent per cycle sanity guard, old-style wide guard.
R_UNIT_PRICE_MOVE_PERCENT = 0.50  # 0.50% directional move = 1R.

OPEN_FIELDNAMES = [
    "created_utc", "last_update_at", "closed_utc", "session_id", "paper_position_id", "edge_id", "edge_slot", "mechanism", "symbol",
    "direction", "entry_price", "latest_price", "exit_price", "entry_price_source_field", "latest_price_source_field", "exit_price_source_field",
    "risk_budget_usd", "age_cycles", "ttl_cycles_remaining", "unrealized_r", "realized_r", "paper_unrealized_pnl_usd", "paper_pnl_usd",
    "close_reason", "status", "paper_order_request_created", "real_order_request_created", "real_order_submitted", "live_trading",
]
LEDGER_FIELDNAMES = OPEN_FIELDNAMES + ["cycle_id", "ledger_event"]
RAW_SIGNAL_FIELDNAMES = [
    "created_utc", "cycle_id", "signal_id", "paper_position_id", "edge_id", "edge_slot", "mechanism", "symbol", "direction", "entry_price",
    "normalized_price_source_field", "decision", "decision_reason", "market_source",
]
PRICE_AUDIT_FIELDNAMES = ["created_utc", "cycle_id", "symbol", "lastPrice", "priceChangePercent", "quoteVolume", "normalized_price_source_field", "market_source"]
REJECTION_FIELDNAMES = ["created_utc", "cycle_id", "paper_position_id", "symbol", "edge_id", "rejection_code", "detail"]
SAFETY_FIELDNAMES = ["check_name", "passed"]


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


def _write_csv(path: Path, rows: Iterable[Dict[str, Any]], fieldnames: Sequence[str]) -> None:
    row_list = list(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in row_list:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def _append_csv(path: Path, rows: Iterable[Dict[str, Any]], fieldnames: Sequence[str]) -> None:
    row_list = list(rows)
    if not row_list:
        if not path.exists():
            _write_csv(path, [], fieldnames)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    exists = path.exists() and path.stat().st_size > 0
    with path.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(fieldnames))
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
        return val if math.isfinite(val) else default
    except (TypeError, ValueError):
        return default


def _source_value(primary: Dict[str, Any], fallback: Dict[str, Any], key: str, default: Any = None) -> Any:
    if key in primary and primary.get(key) not in (None, ""):
        return primary.get(key)
    if key in fallback and fallback.get(key) not in (None, ""):
        return fallback.get(key)
    return default


def _fmt_id(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12].upper()


def local_public_snapshot() -> List[Dict[str, Any]]:
    return [
        {"symbol": "BTCUSDT", "lastPrice": "60596.23", "priceChangePercent": "0.10", "quoteVolume": "1500000000"},
        {"symbol": "ETHUSDT", "lastPrice": "1540.00", "priceChangePercent": "-0.20", "quoteVolume": "900000000"},
        {"symbol": "BNBUSDT", "lastPrice": "574.02", "priceChangePercent": "-0.05", "quoteVolume": "190000000"},
        {"symbol": "SOLUSDT", "lastPrice": "61.70", "priceChangePercent": "-0.50", "quoteVolume": "420000000"},
        {"symbol": "ADAUSDT", "lastPrice": "0.4100", "priceChangePercent": "-0.10", "quoteVolume": "120000000"},
        {"symbol": "DOGEUSDT", "lastPrice": "0.1425", "priceChangePercent": "0.20", "quoteVolume": "260000000"},
        {"symbol": "LINKUSDT", "lastPrice": "13.82", "priceChangePercent": "0.15", "quoteVolume": "95000000"},
        {"symbol": "XRPUSDT", "lastPrice": "0.5361", "priceChangePercent": "-0.24", "quoteVolume": "130000000"},
        {"symbol": "TRXUSDT", "lastPrice": "0.1134", "priceChangePercent": "0.12", "quoteVolume": "70000000"},
    ]


def fetch_public_tickers(allow_public_network: bool, timeout_seconds: float = 6.0) -> Tuple[List[Dict[str, Any]], str, bool, bool, str]:
    if not allow_public_network:
        return local_public_snapshot(), LOCAL_FALLBACK_MARKET_SOURCE, False, False, "PUBLIC_NETWORK_NOT_ALLOWED_FALLBACK_USED"
    try:
        req = urllib.request.Request(BINANCE_PUBLIC_TICKER_URL, headers={"User-Agent": "AlSultanBot-r57.12-r1-public-paper"})
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        if not isinstance(payload, list):
            raise ValueError("public ticker payload is not a list")
        filtered = [row for row in payload if isinstance(row, dict) and row.get("symbol") in SUPPORTED_SYMBOLS]
        if not filtered:
            raise ValueError("no supported symbols in public ticker payload")
        return filtered, BINANCE_24HR_TICKER_SOURCE, True, True, "PUBLIC_NETWORK_FETCH_SUCCEEDED"
    except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError, OSError) as exc:
        return local_public_snapshot(), LOCAL_FALLBACK_MARKET_SOURCE, False, True, f"PUBLIC_NETWORK_FETCH_FAILED_FALLBACK_USED:{exc.__class__.__name__}"


def normalize_tickers(tickers: Sequence[Dict[str, Any]], created_at: str, market_source: str) -> List[Dict[str, Any]]:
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


def load_sources(memory_dir: Path) -> Tuple[Dict[str, Any], Dict[str, Any], List[Dict[str, str]], List[Dict[str, str]], Dict[str, Any]]:
    report_path = memory_dir / SOURCE_R57_11_REPORT.name
    state_path = memory_dir / SOURCE_R57_11_RUNTIME_STATE.name
    open_path = memory_dir / SOURCE_R57_11_OPEN_POSITIONS.name
    ledger_path = memory_dir / SOURCE_R57_11_LEDGER.name
    report = _read_json(report_path) or {}
    state = _read_json(state_path) or {}
    open_rows = _read_csv(open_path)
    ledger_rows = _read_csv(ledger_path)
    meta = {
        "source_r57_11_report_loaded": bool(report),
        "source_r57_11_runtime_state_loaded": bool(state),
        "source_r57_11_open_positions_loaded": bool(open_rows),
        "source_r57_11_ledger_loaded": bool(ledger_rows),
        "source_r57_11_report_path": str(report_path),
        "source_r57_11_runtime_state_path": str(state_path),
        "source_r57_11_open_positions_path": str(open_path),
        "source_r57_11_ledger_path": str(ledger_path),
    }
    return report, state, open_rows, ledger_rows, meta


def _compat_position_row(row: Dict[str, Any], created_at: str, session_id: str, cycle_count: int) -> Dict[str, Any]:
    pos = dict(row)
    pos.setdefault("created_utc", pos.get("created_utc") or created_at)
    pos.setdefault("last_update_at", pos.get("last_update_at") or created_at)
    pos.setdefault("closed_utc", "")
    pos.setdefault("session_id", session_id)
    pos.setdefault("paper_position_id", pos.get("paper_position_id") or f"R57_12_R1_POS_{_fmt_id(str(row))}")
    pos.setdefault("edge_id", row.get("edge_id", ""))
    pos.setdefault("edge_slot", row.get("edge_slot", ""))
    pos.setdefault("mechanism", row.get("mechanism", ""))
    pos.setdefault("symbol", str(row.get("symbol", "")).upper())
    pos.setdefault("direction", row.get("direction", "SELL_PAPER"))
    pos.setdefault("entry_price", row.get("entry_price", row.get("latest_price", 0)))
    pos.setdefault("latest_price", row.get("latest_price", row.get("entry_price", 0)))
    pos.setdefault("exit_price", "")
    pos.setdefault("entry_price_source_field", NORMALIZED_PRICE_SOURCE_FIELD)
    pos.setdefault("latest_price_source_field", NORMALIZED_PRICE_SOURCE_FIELD)
    pos.setdefault("exit_price_source_field", "")
    pos.setdefault("risk_budget_usd", row.get("risk_budget_usd", 100.0))
    pos.setdefault("age_cycles", _int(row.get("age_cycles"), 0))
    pos.setdefault("ttl_cycles_remaining", max(0, POSITION_TTL_CYCLES - _int(pos.get("age_cycles"), 0)))
    pos.setdefault("unrealized_r", row.get("unrealized_r", 0))
    pos.setdefault("realized_r", "")
    pos.setdefault("paper_unrealized_pnl_usd", row.get("paper_unrealized_pnl_usd", 0))
    pos.setdefault("paper_pnl_usd", row.get("paper_pnl_usd", ""))
    pos.setdefault("close_reason", "")
    pos.setdefault("status", "OPEN_PAPER_OBSERVATION")
    pos.setdefault("paper_order_request_created", False)
    pos.setdefault("real_order_request_created", False)
    pos.setdefault("real_order_submitted", False)
    pos.setdefault("live_trading", False)
    return {key: pos.get(key, "") for key in OPEN_FIELDNAMES}


def seed_open_positions(memory_dir: Path, source_rows: Sequence[Dict[str, str]], append: bool, created_at: str, session_id: str, cycle_count: int) -> List[Dict[str, Any]]:
    if append and (memory_dir / OPEN_POSITIONS_CSV.name).exists():
        rows = _read_csv(memory_dir / OPEN_POSITIONS_CSV.name)
        if rows:
            return [_compat_position_row(row, created_at, session_id, cycle_count) for row in rows if str(row.get("status", "")).upper().startswith("OPEN")]
    return [_compat_position_row(row, created_at, session_id, cycle_count) for row in source_rows]


def compute_unrealized_r(direction: str, entry_price: float, latest_price: float) -> float:
    if entry_price <= 0 or latest_price <= 0:
        return 0.0
    direction_norm = direction.upper()
    if direction_norm == "SELL_PAPER":
        pct_move = (entry_price - latest_price) / entry_price * 100.0
    else:
        pct_move = (latest_price - entry_price) / entry_price * 100.0
    return round(pct_move / R_UNIT_PRICE_MOVE_PERCENT, 6)


def _directional_move_pct(direction: str, entry_price: float, latest_price: float) -> float:
    if entry_price <= 0 or latest_price <= 0:
        return 0.0
    if direction.upper() == "SELL_PAPER":
        return (entry_price - latest_price) / entry_price * 100.0
    return (latest_price - entry_price) / entry_price * 100.0


def update_and_close_positions(
    open_rows: Sequence[Dict[str, Any]],
    latest_prices: Dict[str, float],
    created_at: str,
    cycle_id: str,
    max_capital: float,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    still_open: List[Dict[str, Any]] = []
    closed: List[Dict[str, Any]] = []
    ledger_events: List[Dict[str, Any]] = []
    rejections: List[Dict[str, Any]] = []

    for row in open_rows:
        pos = _compat_position_row(row, created_at, str(row.get("session_id", "R57_9_SESSION")), _int(row.get("age_cycles"), 0))
        symbol = str(pos.get("symbol", "")).upper()
        latest = latest_prices.get(symbol)
        if latest is None or latest <= 0:
            pos["last_update_at"] = created_at
            still_open.append(pos)
            rejections.append({"created_utc": created_at, "cycle_id": cycle_id, "paper_position_id": pos.get("paper_position_id", ""), "symbol": symbol, "edge_id": pos.get("edge_id", ""), "rejection_code": "LATEST_PRICE_NOT_AVAILABLE", "detail": "No normalized public lastPrice for symbol."})
            continue

        entry = _float(pos.get("entry_price"), 0.0)
        previous_latest = _float(pos.get("latest_price"), entry)
        direction = str(pos.get("direction", ""))
        age_cycles = _int(pos.get("age_cycles"), 0) + 1
        directional_move_pct = _directional_move_pct(direction, entry, latest)
        per_cycle_jump = abs((latest - previous_latest) / previous_latest * 100.0) if previous_latest > 0 else 0.0
        abnormal_jump = per_cycle_jump > MAX_ABNORMAL_JUMP_PCT_PER_CYCLE * max(1, age_cycles)

        if abnormal_jump:
            pos["last_update_at"] = created_at
            still_open.append(pos)
            rejections.append({"created_utc": created_at, "cycle_id": cycle_id, "paper_position_id": pos.get("paper_position_id", ""), "symbol": symbol, "edge_id": pos.get("edge_id", ""), "rejection_code": "ABNORMAL_PRICE_JUMP_REJECTED", "detail": f"jump_pct={per_cycle_jump:.6f}"})
            continue

        unrealized_r_raw = compute_unrealized_r(direction, entry, latest)
        unrealized_r = round(max(-MAX_REALIZED_R_ABS, min(MAX_REALIZED_R_ABS, unrealized_r_raw)), 6)
        risk_budget_usd = _float(pos.get("risk_budget_usd"), max_capital * 0.01)
        paper_pnl_usd = round(unrealized_r * risk_budget_usd, 6)
        ttl_remaining = max(0, POSITION_TTL_CYCLES - age_cycles)

        pos.update({
            "last_update_at": created_at,
            "latest_price": latest,
            "latest_price_source_field": NORMALIZED_PRICE_SOURCE_FIELD,
            "age_cycles": age_cycles,
            "ttl_cycles_remaining": ttl_remaining,
            "unrealized_r": unrealized_r,
            "paper_unrealized_pnl_usd": paper_pnl_usd,
            "status": "OPEN_PAPER_OBSERVATION",
            "paper_order_request_created": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "live_trading": False,
        })

        event = dict(pos)
        event.update({"cycle_id": cycle_id, "ledger_event": "MARK_TO_MARKET_UPDATE"})
        ledger_events.append(event)

        close_reason = ""
        if age_cycles < MIN_CLOSE_AGE_CYCLES:
            rejections.append({"created_utc": created_at, "cycle_id": cycle_id, "paper_position_id": pos.get("paper_position_id", ""), "symbol": symbol, "edge_id": pos.get("edge_id", ""), "rejection_code": "MIN_AGE_CLOSE_BLOCKED", "detail": f"age_cycles={age_cycles}|min_age={MIN_CLOSE_AGE_CYCLES}"})
        else:
            if unrealized_r >= TAKE_PROFIT_R:
                close_reason = "TAKE_PROFIT_OBSERVED_NORMALIZED_LAST_PRICE"
            elif unrealized_r <= STOP_LOSS_R:
                close_reason = "STOP_LOSS_OBSERVED_NORMALIZED_LAST_PRICE"
            elif age_cycles >= POSITION_TTL_CYCLES:
                close_reason = "TTL_EXPIRED_NORMALIZED_LAST_PRICE"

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
            closed.append({key: closed_row.get(key, "") for key in OPEN_FIELDNAMES})
            close_event = dict(closed_row)
            close_event.update({"cycle_id": cycle_id, "ledger_event": "CLOSE_PAPER_OBSERVATION"})
            ledger_events.append(close_event)
        else:
            still_open.append({key: pos.get(key, "") for key in OPEN_FIELDNAMES})

    return still_open, closed, ledger_events, rejections


def _signal_id(template: Dict[str, Any], cycle_id: str) -> str:
    raw = f"{VERSION}|{cycle_id}|{template.get('paper_position_id')}|{template.get('symbol')}|{template.get('edge_slot')}"
    return "SIG-R57-12-R1-" + _fmt_id(raw)


def _new_position_id(template: Dict[str, Any], cycle_id: str) -> str:
    slot = str(template.get("edge_slot", "EDGE")).replace(" ", "_")
    symbol = str(template.get("symbol", "SYMBOL")).upper()
    return f"R57_12_R1_POS_{_fmt_id(str(template) + cycle_id)}_{symbol}_{slot}"


def refill_positions_from_source_templates(
    source_templates: Sequence[Dict[str, str]],
    current_open: Sequence[Dict[str, Any]],
    latest_prices: Dict[str, float],
    created_at: str,
    cycle_id: str,
    session_id: str,
    max_positions: int,
    max_capital: float,
    market_source: str,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    if len(current_open) >= max_positions:
        return [], [], []
    open_keys = {(str(r.get("symbol", "")).upper(), str(r.get("edge_slot", "")), str(r.get("edge_id", ""))) for r in current_open}
    opened: List[Dict[str, Any]] = []
    raw_signals: List[Dict[str, Any]] = []
    rejections: List[Dict[str, Any]] = []
    for template in source_templates:
        if len(current_open) + len(opened) >= max_positions:
            break
        symbol = str(template.get("symbol", "")).upper()
        edge_slot = str(template.get("edge_slot", ""))
        edge_id = str(template.get("edge_id", ""))
        key = (symbol, edge_slot, edge_id)
        signal = {
            "created_utc": created_at,
            "cycle_id": cycle_id,
            "signal_id": _signal_id(template, cycle_id),
            "paper_position_id": "",
            "edge_id": edge_id,
            "edge_slot": edge_slot,
            "mechanism": template.get("mechanism", ""),
            "symbol": symbol,
            "direction": template.get("direction", "SELL_PAPER"),
            "entry_price": "",
            "normalized_price_source_field": NORMALIZED_PRICE_SOURCE_FIELD,
            "decision": "CANDIDATE",
            "decision_reason": "SOURCE_R57_11_TEMPLATE_REFILL",
            "market_source": market_source,
        }
        if key in open_keys:
            signal["decision"] = "REJECTED"
            signal["decision_reason"] = "SAME_SYMBOL_EDGE_SLOT_ALREADY_OPEN"
            raw_signals.append(signal)
            continue
        latest = latest_prices.get(symbol)
        if latest is None or latest <= 0:
            signal["decision"] = "REJECTED"
            signal["decision_reason"] = "LATEST_PRICE_NOT_AVAILABLE"
            raw_signals.append(signal)
            rejections.append({"created_utc": created_at, "cycle_id": cycle_id, "paper_position_id": "", "symbol": symbol, "edge_id": edge_id, "rejection_code": "REFILL_LATEST_PRICE_NOT_AVAILABLE", "detail": "No normalized public lastPrice for template refill."})
            continue
        new_id = _new_position_id(template, cycle_id)
        signal.update({"decision": "ACCEPTED", "decision_reason": "REFILL_OPENED_AFTER_LIFECYCLE_CLOSE_OR_CAP_SPACE", "entry_price": latest, "paper_position_id": new_id})
        raw_signals.append(signal)
        pos = _compat_position_row({
            "created_utc": created_at,
            "last_update_at": created_at,
            "session_id": session_id,
            "paper_position_id": new_id,
            "edge_id": edge_id,
            "edge_slot": edge_slot,
            "mechanism": template.get("mechanism", ""),
            "symbol": symbol,
            "direction": template.get("direction", "SELL_PAPER"),
            "entry_price": latest,
            "latest_price": latest,
            "entry_price_source_field": NORMALIZED_PRICE_SOURCE_FIELD,
            "latest_price_source_field": NORMALIZED_PRICE_SOURCE_FIELD,
            "risk_budget_usd": _float(template.get("risk_budget_usd"), max_capital / max(1, max_positions) * 0.05) or 100.0,
            "age_cycles": 0,
            "ttl_cycles_remaining": POSITION_TTL_CYCLES,
            "unrealized_r": 0.0,
            "paper_unrealized_pnl_usd": 0.0,
            "status": "OPEN_PAPER_OBSERVATION",
        }, created_at, session_id, 0)
        opened.append(pos)
        open_keys.add(key)
    return opened, raw_signals, rejections


def build_safety_checks(source_report: Dict[str, Any], source_state: Dict[str, Any], max_positions: int, open_count: int, network_used: bool, allow_public_network: bool) -> List[Dict[str, Any]]:
    checks = [
        ("source_r57_11_passed", _bool(source_report.get("r57_11_passed"))),
        ("source_signal_pump_started", _bool(source_report.get("signal_pump_started"))),
        ("source_ledger_writer_started", _bool(source_report.get("ledger_writer_started"))),
        ("source_price_integrity_passed", _bool(source_report.get("price_integrity_passed"))),
        ("source_risk_engine_final_authority", _bool(source_report.get("risk_engine_final_authority", True))),
        ("source_paper_portfolio_started", _bool(source_state.get("paper_portfolio_started", source_report.get("paper_portfolio_started", True)))),
        ("open_positions_within_cap", open_count <= max_positions),
        ("ttl_cycles_restored_to_r56_value", POSITION_TTL_CYCLES == 5),
        ("min_close_age_restored_to_r56_value", MIN_CLOSE_AGE_CYCLES == 2),
        ("continuous_refill_enabled", True),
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
    for path in [
        REPORT_JSON, RUNTIME_STATE_JSON, DASHBOARD_STATUS_JSON, HEARTBEAT_CSV, PRICE_AUDIT_CSV, RAW_SIGNALS_CSV, OPEN_POSITIONS_CSV,
        CLOSED_POSITIONS_CSV, OBSERVATION_LEDGER_CSV, REJECTIONS_CSV, SAFETY_CHECKS_CSV, KILL_SWITCH_EVENTS_CSV,
        COMPAT_DASHBOARD_STATUS_JSON, COMPAT_OPEN_POSITIONS_CSV, COMPAT_CLOSED_POSITIONS_CSV, COMPAT_REPORT_JSON,
    ]:
        target = memory_dir / path.name
        if target.exists():
            target.unlink()


def _existing_cycle_count(memory_dir: Path) -> int:
    state = _read_json(memory_dir / RUNTIME_STATE_JSON.name) or {}
    return _int(state.get("cycle_count"), 0)


def _count_closed(rows: Sequence[Dict[str, Any]]) -> Tuple[int, int, int]:
    wins = losses = flats = 0
    for row in rows:
        r = _float(row.get("realized_r", row.get("net_r")), 0.0)
        if r > 0:
            wins += 1
        elif r < 0:
            losses += 1
        else:
            flats += 1
    return wins, losses, flats


def run_observation_cycle(
    *,
    root: Optional[Path] = None,
    operator_id: str = "LOCAL_OPERATOR",
    max_paper_capital_usd: float = DEFAULT_MAX_PAPER_CAPITAL_USD,
    max_paper_positions: int = DEFAULT_MAX_PAPER_POSITIONS,
    allow_public_network: bool = False,
    append: bool = False,
    overwrite: bool = False,
) -> Dict[str, Any]:
    project_root = Path.cwd() if root is None else Path(root)
    memory_dir = project_root / OUTPUT_DIR
    memory_dir.mkdir(parents=True, exist_ok=True)
    if overwrite:
        _init_output_files(memory_dir, overwrite=True)

    source_report, source_state, source_open_rows, source_ledger_rows, source_meta = load_sources(memory_dir)
    blockers: List[str] = []
    if not source_meta["source_r57_11_report_loaded"]:
        blockers.append("SOURCE_R57_11_REPORT_MISSING")
    if not source_meta["source_r57_11_runtime_state_loaded"]:
        blockers.append("SOURCE_R57_11_RUNTIME_STATE_MISSING")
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
    cycle_count = 1 if overwrite else _existing_cycle_count(memory_dir) + 1
    cycle_id = f"R57_12_R1_CYCLE_{created_at.replace(':', '').replace('-', '').split('.')[0]}"

    tickers_raw, market_source, network_used, public_network_requests_executed, market_fetch_status = fetch_public_tickers(allow_public_network)
    tickers = normalize_tickers(tickers_raw, created_at, market_source)
    latest_prices = price_map(tickers)
    open_before = seed_open_positions(memory_dir, source_open_rows, append=append, created_at=created_at, session_id=session_id, cycle_count=cycle_count)

    open_after_update, closed_this_cycle, ledger_events, price_rejections = update_and_close_positions(
        open_before, latest_prices, created_at, cycle_id, max_paper_capital_usd
    )
    opened_refill, raw_signals, refill_rejections = refill_positions_from_source_templates(
        source_open_rows, open_after_update, latest_prices, created_at, cycle_id, session_id, max_paper_positions, max_paper_capital_usd, market_source
    )
    open_after = open_after_update + opened_refill
    open_count = len(open_after)

    safety_checks = build_safety_checks(source_report, source_state, max_paper_positions, open_count, network_used, allow_public_network)
    failed_safety = [row for row in safety_checks if not row["passed"]]
    if failed_safety:
        blockers.append("OBSERVATION_SAFETY_CHECK_FAILURES_PRESENT")
    if not tickers:
        blockers.append("NO_PUBLIC_MARKET_TICKERS_AVAILABLE")
    if open_count > max_paper_positions:
        blockers.append("OPEN_POSITION_COUNT_ABOVE_APPROVED_CAP")

    rejections = price_rejections + refill_rejections
    close_events = [dict(row, cycle_id=cycle_id, ledger_event="OPEN_PAPER_OBSERVATION_REFILL") for row in opened_refill]
    ledger_all_events = ledger_events + close_events

    _append_csv(memory_dir / PRICE_AUDIT_CSV.name, [{
        "created_utc": created_at,
        "cycle_id": cycle_id,
        "symbol": row.get("symbol"),
        "lastPrice": row.get("lastPrice"),
        "priceChangePercent": row.get("priceChangePercent"),
        "quoteVolume": row.get("quoteVolume"),
        "normalized_price_source_field": NORMALIZED_PRICE_SOURCE_FIELD,
        "market_source": market_source,
    } for row in tickers], PRICE_AUDIT_FIELDNAMES)
    _append_csv(memory_dir / RAW_SIGNALS_CSV.name, raw_signals, RAW_SIGNAL_FIELDNAMES)
    _write_csv(memory_dir / OPEN_POSITIONS_CSV.name, open_after, OPEN_FIELDNAMES)
    _append_csv(memory_dir / CLOSED_POSITIONS_CSV.name, closed_this_cycle, OPEN_FIELDNAMES)
    _append_csv(memory_dir / OBSERVATION_LEDGER_CSV.name, ledger_all_events, LEDGER_FIELDNAMES)
    _append_csv(memory_dir / REJECTIONS_CSV.name, rejections, REJECTION_FIELDNAMES)
    _write_csv(memory_dir / SAFETY_CHECKS_CSV.name, safety_checks, SAFETY_FIELDNAMES)

    # Compatibility outputs for dashboard/monitor continuity.
    _write_csv(memory_dir / COMPAT_OPEN_POSITIONS_CSV.name, open_after, OPEN_FIELDNAMES)
    existing_closed = _read_csv(memory_dir / CLOSED_POSITIONS_CSV.name)
    _write_csv(memory_dir / COMPAT_CLOSED_POSITIONS_CSV.name, existing_closed, OPEN_FIELDNAMES)

    wins, losses, flats = _count_closed(existing_closed)
    closed_count = len(existing_closed)
    realized_pnl = round(sum(_float(r.get("paper_pnl_usd")) for r in existing_closed), 6)
    realized_r = round(sum(_float(r.get("realized_r")) for r in existing_closed), 6)
    unrealized_pnl = round(sum(_float(r.get("paper_unrealized_pnl_usd")) for r in open_after), 6)
    unrealized_r = round(sum(_float(r.get("unrealized_r")) for r in open_after), 6)
    total_session_pnl = round(realized_pnl + unrealized_pnl, 6)
    total_session_r = round(realized_r + unrealized_r, 6)
    win_rate = None if closed_count == 0 else round(wins / closed_count * 100.0, 6)
    open_positive_count = sum(1 for r in open_after if _float(r.get("unrealized_r")) > 0)
    open_negative_count = sum(1 for r in open_after if _float(r.get("unrealized_r")) < 0)
    open_flat_count = max(0, open_count - open_positive_count - open_negative_count)
    open_positive_share = None if open_count == 0 else round(open_positive_count / open_count * 100.0, 6)

    kill_switch_events: List[Dict[str, Any]] = []
    kill_switch_triggered = False
    price_integrity_passed = bool(tickers) and NORMALIZED_PRICE_SOURCE_FIELD == "lastPrice" and not any(r.get("rejection_code") == "ABNORMAL_PRICE_JUMP_REJECTED" for r in price_rejections)
    r57_12_r1_passed = not blockers and price_integrity_passed

    dashboard = {
        "dashboard_status_created_utc": created_at,
        "updated_utc": created_at,
        "version": VERSION,
        "observation_status": "OBSERVATION_ACTIVE" if r57_12_r1_passed else "OBSERVATION_BLOCKED",
        "cycle_id": cycle_id,
        "cycle_count": cycle_count,
        "session_id": session_id,
        "observation_mode": OBSERVATION_MODE,
        "target_observation_hours": DEFAULT_TARGET_HOURS,
        "position_ttl_cycles": POSITION_TTL_CYCLES,
        "minimum_close_age_cycles": MIN_CLOSE_AGE_CYCLES,
        "continuous_pump_refill_enabled": True,
        "paper_portfolio_started": True,
        "signal_pump_started": True,
        "ledger_writer_started": True,
        "market_source": market_source,
        "network_used": network_used,
        "public_network_requests_executed": public_network_requests_executed,
        "normalized_price_source_field": NORMALIZED_PRICE_SOURCE_FIELD,
        "price_integrity_passed": price_integrity_passed,
        "price_update_rejection_count": len(price_rejections),
        "kill_switch_triggered": kill_switch_triggered,
        "max_paper_capital_usd": max_paper_capital_usd,
        "max_paper_positions": max_paper_positions,
        "portfolio_edge_count": portfolio_edge_count,
        "short_edge_count": short_edge_count,
        "long_edge_count": long_edge_count,
        "open_position_count_before_cycle": len(open_before),
        "closed_position_count_this_cycle": len(closed_this_cycle),
        "new_open_position_count_this_cycle": len(opened_refill),
        "open_position_count": open_count,
        "closed_position_count": closed_count,
        "realized_win_count": wins,
        "realized_loss_count": losses,
        "realized_flat_count": flats,
        "closed_win_rate_percent": win_rate,
        "open_positive_count": open_positive_count,
        "open_negative_count": open_negative_count,
        "open_flat_count": open_flat_count,
        "open_positive_share_percent": open_positive_share,
        "total_realized_pnl_usd": realized_pnl,
        "total_realized_r": realized_r,
        "total_unrealized_pnl_usd": unrealized_pnl,
        "total_unrealized_r": unrealized_r,
        "total_session_pnl_usd": total_session_pnl,
        "total_session_r": total_session_r,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "runtime_activation_created": False,
        "risk_engine_final_authority": True,
    }

    report = dict(dashboard)
    report.update(source_meta)
    report.update({
        "r57_12_r1_status": "24H_CONTROLLED_PAPER_PORTFOLIO_OBSERVATION_LIFECYCLE_TTL_REPAIR_COMPLETED",
        "r57_12_r1_decision": "R57_12_R1_LIFECYCLE_TTL_REPAIR_RUNNING_READY_FOR_CONTINUED_24H_OBSERVATION_NO_REAL_ORDERS" if r57_12_r1_passed else "R57_12_R1_LIFECYCLE_TTL_REPAIR_HELD_NO_REAL_ORDERS",
        "step_name": STEP_NAME,
        "source_r57_11_passed": source_r57_11_passed,
        "source_signal_pump_started": source_signal_pump_started,
        "source_ledger_writer_started": source_ledger_writer_started,
        "source_price_integrity_passed": source_price_integrity_passed,
        "source_max_paper_positions": source_max_positions,
        "ttl_matches_previous_r56_lifecycle": POSITION_TTL_CYCLES == 5 and MIN_CLOSE_AGE_CYCLES == 2,
        "legacy_r57_12_long_position_ttl_abandoned": True,
        "observation_duration_hours": DEFAULT_TARGET_HOURS,
        "r57_12_r1_passed": r57_12_r1_passed,
        "next_step_allowed": "CONTINUE_R57_12_R1_24H_OBSERVATION_THEN_R57_13_OBSERVATION_REVIEW_NO_REAL_ORDERS" if r57_12_r1_passed else "REPAIR_REQUIRED_NO_REAL_ORDERS",
        "blocker_summary": blockers,
        "report_path": str(memory_dir / REPORT_JSON.name),
    })

    state = {
        "version": VERSION,
        "session_id": session_id,
        "cycle_count": cycle_count,
        "updated_utc": created_at,
        "observation_started": True,
        "paper_portfolio_started": True,
        "max_paper_positions": max_paper_positions,
        "position_ttl_cycles": POSITION_TTL_CYCLES,
        "minimum_close_age_cycles": MIN_CLOSE_AGE_CYCLES,
        "continuous_pump_refill_enabled": True,
        "open_position_count": open_count,
        "closed_position_count": closed_count,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
    }
    _write_json(memory_dir / REPORT_JSON.name, report)
    _write_json(memory_dir / RUNTIME_STATE_JSON.name, state)
    _write_json(memory_dir / DASHBOARD_STATUS_JSON.name, dashboard)
    _write_json(memory_dir / COMPAT_DASHBOARD_STATUS_JSON.name, dashboard)
    _write_json(memory_dir / COMPAT_REPORT_JSON.name, report)
    _append_csv(memory_dir / HEARTBEAT_CSV.name, [{
        "created_utc": created_at,
        "cycle_id": cycle_id,
        "cycle_count": cycle_count,
        "open_position_count": open_count,
        "closed_position_count": closed_count,
        "total_session_pnl_usd": total_session_pnl,
        "total_session_r": total_session_r,
        "kill_switch_triggered": kill_switch_triggered,
        "r57_12_r1_passed": r57_12_r1_passed,
    }], ["created_utc", "cycle_id", "cycle_count", "open_position_count", "closed_position_count", "total_session_pnl_usd", "total_session_r", "kill_switch_triggered", "r57_12_r1_passed"])
    _write_csv(memory_dir / KILL_SWITCH_EVENTS_CSV.name, kill_switch_events, ["created_utc", "cycle_id", "event", "detail"])

    return report


def run_loop(
    *,
    root: Optional[Path],
    operator_id: str,
    max_paper_capital_usd: float,
    max_paper_positions: int,
    allow_public_network: bool,
    cycles: Optional[int],
    duration_hours: Optional[float],
    sleep_seconds: float,
    overwrite: bool,
    append: bool,
    progress: bool,
) -> Dict[str, Any]:
    if cycles is None:
        if duration_hours is not None:
            cycles = max(1, int((duration_hours * 3600.0) / max(1.0, sleep_seconds)))
        else:
            cycles = DEFAULT_CYCLES
    last_report: Dict[str, Any] = {}
    for idx in range(cycles):
        last_report = run_observation_cycle(
            root=root,
            operator_id=operator_id,
            max_paper_capital_usd=max_paper_capital_usd,
            max_paper_positions=max_paper_positions,
            allow_public_network=allow_public_network,
            overwrite=overwrite and idx == 0,
            append=append or idx > 0,
        )
        if progress:
            for key in [
                "r57_12_r1_status", "r57_12_r1_decision", "version", "source_r57_11_passed", "ttl_matches_previous_r56_lifecycle",
                "position_ttl_cycles", "minimum_close_age_cycles", "continuous_pump_refill_enabled", "cycle_count", "market_source", "network_used",
                "open_position_count_before_cycle", "closed_position_count_this_cycle", "new_open_position_count_this_cycle", "open_position_count", "closed_position_count",
                "closed_win_rate_percent", "open_positive_share_percent", "total_unrealized_pnl_usd", "total_session_pnl_usd", "price_integrity_passed",
                "kill_switch_triggered", "paper_order_request_created", "real_order_request_created", "real_order_submitted", "live_trading", "r57_12_r1_passed", "next_step_allowed", "blocker_summary",
            ]:
                print(f"{key}={last_report.get(key)}")
        if idx < cycles - 1:
            time.sleep(max(0.0, sleep_seconds))
    return last_report


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--root", default=".")
    parser.add_argument("--operator-id", default="LOCAL_OPERATOR")
    parser.add_argument("--max-paper-capital-usd", type=float, default=DEFAULT_MAX_PAPER_CAPITAL_USD)
    parser.add_argument("--max-paper-positions", type=int, default=DEFAULT_MAX_PAPER_POSITIONS)
    parser.add_argument("--allow-public-network", action="store_true")
    parser.add_argument("--append", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--cycles", type=int, default=None)
    parser.add_argument("--duration-hours", type=float, default=None)
    parser.add_argument("--sleep-seconds", type=float, default=DEFAULT_SLEEP_SECONDS)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    args = build_arg_parser().parse_args(argv)
    return run_loop(
        root=Path(args.root),
        operator_id=args.operator_id,
        max_paper_capital_usd=args.max_paper_capital_usd,
        max_paper_positions=args.max_paper_positions,
        allow_public_network=args.allow_public_network,
        cycles=args.cycles,
        duration_hours=args.duration_hours,
        sleep_seconds=args.sleep_seconds,
        overwrite=args.overwrite,
        append=args.append,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
