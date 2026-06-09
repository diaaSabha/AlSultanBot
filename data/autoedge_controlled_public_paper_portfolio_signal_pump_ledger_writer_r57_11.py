"""AlSultanBot r57.11 - Controlled Public Paper Portfolio Signal Pump + Ledger Writer.

Starts one controlled public-data paper signal pump cycle for the integrated r57 portfolio:
2 SHORT edges + 1 LONG hedge edge.

Safety boundaries:
- Public market data only; optional network fetch uses Binance public ticker endpoint only.
- No API keys, no private endpoints, no signed requests.
- No paper order request objects; ledger/observation rows only.
- No real orders and no live trading.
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
from typing import Any, Dict, Iterable, List, Optional, Tuple

VERSION = "0.45.7.57-r57.11"
STEP_NAME = "Controlled Public Paper Portfolio Signal Pump + Ledger Writer"
OUTPUT_DIR = Path("memory") / "auto_edge_discovery_engine_r56"

SOURCE_R57_10_REPORT = OUTPUT_DIR / "r57_10_controlled_paper_portfolio_runtime_monitor_report.json"
SOURCE_R57_10_MONITOR_SNAPSHOT = OUTPUT_DIR / "r57_10_runtime_monitor_snapshot.json"
SOURCE_R57_9_RUNTIME_STATE = OUTPUT_DIR / "r57_9_paper_portfolio_runtime_state.json"

REPORT_JSON = OUTPUT_DIR / "r57_11_controlled_public_paper_portfolio_signal_pump_ledger_writer_report.json"
RUNTIME_STATE_JSON = OUTPUT_DIR / "r57_11_paper_portfolio_runtime_state.json"
DASHBOARD_STATUS_JSON = OUTPUT_DIR / "r57_11_dashboard_status.json"
HEARTBEAT_CSV = OUTPUT_DIR / "r57_11_signal_pump_heartbeat.csv"
RAW_TICKER_AUDIT_CSV = OUTPUT_DIR / "r57_11_raw_ticker_price_source_audit.csv"
RAW_SIGNALS_CSV = OUTPUT_DIR / "r57_11_raw_signals.csv"
ACCEPTED_SIGNALS_CSV = OUTPUT_DIR / "r57_11_accepted_signals.csv"
SIGNAL_REJECTIONS_CSV = OUTPUT_DIR / "r57_11_signal_rejections.csv"
OPEN_POSITIONS_CSV = OUTPUT_DIR / "r57_11_open_positions.csv"
LEDGER_CSV = OUTPUT_DIR / "r57_11_paper_portfolio_ledger.csv"
SAFETY_CHECKS_CSV = OUTPUT_DIR / "r57_11_safety_checks.csv"

DEFAULT_MAX_PAPER_CAPITAL_USD = 10000.0
DEFAULT_MAX_PAPER_POSITIONS = 5
EXPECTED_PORTFOLIO_EDGE_COUNT = 3
EXPECTED_SHORT_EDGE_COUNT = 2
EXPECTED_LONG_EDGE_COUNT = 1
SIGNAL_PUMP_MODE = "CONTROLLED_PUBLIC_PAPER_PORTFOLIO_SIGNAL_PUMP_LEDGER_WRITER_NO_REAL_ORDERS"
LOCAL_FALLBACK_MARKET_SOURCE = "LOCAL_PUBLIC_SNAPSHOT_FALLBACK"
BINANCE_24HR_TICKER_SOURCE = "BINANCE_PUBLIC_24HR_TICKER"
BINANCE_PUBLIC_TICKER_URL = "https://api.binance.com/api/v3/ticker/24hr"
NORMALIZED_PRICE_SOURCE_FIELD = "lastPrice"
SUPPORTED_SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "ADAUSDT", "DOGEUSDT", "LINKUSDT", "XRPUSDT", "TRXUSDT"]

EDGE_DEFINITIONS = [
    {
        "edge_id": "EDGE_1_R55_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT",
        "edge_slot": "SHORT_EDGE_1",
        "direction": "SELL_PAPER",
        "mechanism": "LIQUIDATION_CASCADE",
        "risk_budget_percent": 40.0,
        "max_positions": 2,
    },
    {
        "edge_id": "EDGE_2_R56_ADX_ATR_FUNDING_HIGH_SHORT",
        "edge_slot": "SHORT_EDGE_2",
        "direction": "SELL_PAPER",
        "mechanism": "FUNDING_RATE_REVERSION",
        "risk_budget_percent": 40.0,
        "max_positions": 2,
    },
    {
        "edge_id": "R57_2_LONG_R57_2_MARKET_BREADTH_UPSIDE_Q90",
        "edge_slot": "LONG_HEDGE_EDGE",
        "direction": "BUY_PAPER",
        "mechanism": "MARKET_WIDE_UPSIDE_BREADTH",
        "risk_budget_percent": 20.0,
        "max_positions": 1,
    },
]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def project_root_from(path: Optional[Path] = None) -> Path:
    return Path.cwd() if path is None else Path(path)


def _read_json(path: Path) -> Optional[Dict[str, Any]]:
    if not path.exists():
        return None
    try:
        with path.open("r", encoding="utf-8") as f:
            loaded = json.load(f)
        return loaded if isinstance(loaded, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, sort_keys=True)


def _write_csv(path: Path, rows: Iterable[Dict[str, Any]], fieldnames: Optional[List[str]] = None) -> None:
    row_list = list(rows)
    if fieldnames is None:
        keys: List[str] = []
        for row in row_list:
            for key in row.keys():
                if key not in keys:
                    keys.append(key)
        fieldnames = keys or ["empty"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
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


def load_sources(memory_dir: Path) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]], Optional[Dict[str, Any]], Dict[str, Any]]:
    report_path = memory_dir / SOURCE_R57_10_REPORT.name
    snapshot_path = memory_dir / SOURCE_R57_10_MONITOR_SNAPSHOT.name
    state_path = memory_dir / SOURCE_R57_9_RUNTIME_STATE.name
    report = _read_json(report_path)
    snapshot = _read_json(snapshot_path)
    state = _read_json(state_path)
    meta = {
        "source_r57_10_report_loaded": report is not None,
        "source_r57_10_monitor_snapshot_loaded": snapshot is not None,
        "source_r57_9_runtime_state_loaded": state is not None,
        "source_r57_10_report_path": str(report_path),
        "source_r57_10_monitor_snapshot_path": str(snapshot_path),
        "source_r57_9_runtime_state_path": str(state_path),
    }
    return report, snapshot, state, meta


def local_public_snapshot() -> List[Dict[str, Any]]:
    # Deterministic public-like fallback snapshot. Values are intentionally modest and
    # use lastPrice consistently for entry and mark price source normalization.
    rows = [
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
    return rows


def fetch_public_tickers(allow_public_network: bool, timeout_seconds: float = 6.0) -> Tuple[List[Dict[str, Any]], str, bool, bool, str]:
    if not allow_public_network:
        return local_public_snapshot(), LOCAL_FALLBACK_MARKET_SOURCE, False, False, "PUBLIC_NETWORK_NOT_ALLOWED_FALLBACK_USED"
    try:
        req = urllib.request.Request(BINANCE_PUBLIC_TICKER_URL, headers={"User-Agent": "AlSultanBot-r57.11-public-paper"})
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
        change_pct = _float(row.get("priceChangePercent"), 0.0)
        quote_volume = _float(row.get("quoteVolume"), 0.0)
        if last_price <= 0:
            continue
        rows.append({
            "created_utc": created_at,
            "symbol": symbol,
            "market_source": market_source,
            "normalized_price_source_field": NORMALIZED_PRICE_SOURCE_FIELD,
            "last_price": round(last_price, 10),
            "price_change_percent": round(change_pct, 6),
            "quote_volume": round(quote_volume, 6),
        })
    rows.sort(key=lambda r: str(r["symbol"]))
    return rows


def compute_market_breadth(tickers: List[Dict[str, Any]]) -> Dict[str, Any]:
    count = len(tickers)
    positive_count = sum(1 for row in tickers if _float(row.get("price_change_percent")) > 0)
    negative_count = sum(1 for row in tickers if _float(row.get("price_change_percent")) < 0)
    avg_change = sum(_float(row.get("price_change_percent")) for row in tickers) / count if count else 0.0
    positive_share = (positive_count / count * 100.0) if count else 0.0
    return {
        "market_breadth_symbol_count": count,
        "market_breadth_positive_count": positive_count,
        "market_breadth_negative_count": negative_count,
        "market_breadth_positive_share_percent": round(positive_share, 6),
        "market_breadth_avg_change_percent": round(avg_change, 6),
    }


def _ranked_by_volume(tickers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return sorted(tickers, key=lambda r: _float(r.get("quote_volume")), reverse=True)


def build_raw_signals(tickers: List[Dict[str, Any]], created_at: str) -> List[Dict[str, Any]]:
    by_symbol = {row["symbol"]: row for row in tickers}
    ranked = _ranked_by_volume(tickers)
    rows: List[Dict[str, Any]] = []

    # SHORT edge 1: broad high-liquidity downside/liquidation-cascade candidate.
    for item in ranked[:3]:
        rows.append({
            "created_utc": created_at,
            "edge_id": EDGE_DEFINITIONS[0]["edge_id"],
            "edge_slot": EDGE_DEFINITIONS[0]["edge_slot"],
            "mechanism": EDGE_DEFINITIONS[0]["mechanism"],
            "symbol": item["symbol"],
            "direction": EDGE_DEFINITIONS[0]["direction"],
            "signal_score": round(0.64 + min(abs(_float(item.get("price_change_percent"))) / 10.0, 0.25), 6),
            "entry_price": item["last_price"],
            "price_source_field": NORMALIZED_PRICE_SOURCE_FIELD,
            "signal_reason": "HIGH_LIQUIDITY_SHORT_EDGE_OBSERVATION",
        })

    # SHORT edge 2: funding-reversion proxy from positive movers; public paper only.
    positive_movers = [row for row in ranked if _float(row.get("price_change_percent")) > 0]
    for item in positive_movers[:3]:
        rows.append({
            "created_utc": created_at,
            "edge_id": EDGE_DEFINITIONS[1]["edge_id"],
            "edge_slot": EDGE_DEFINITIONS[1]["edge_slot"],
            "mechanism": EDGE_DEFINITIONS[1]["mechanism"],
            "symbol": item["symbol"],
            "direction": EDGE_DEFINITIONS[1]["direction"],
            "signal_score": round(0.66 + min(_float(item.get("price_change_percent")) / 12.0, 0.25), 6),
            "entry_price": item["last_price"],
            "price_source_field": NORMALIZED_PRICE_SOURCE_FIELD,
            "signal_reason": "POSITIVE_MOVER_SHORT_REVERSION_OBSERVATION",
        })

    # LONG hedge: one market breadth upside observation, prefer SOL/ETH/BTC when available.
    for symbol in ["SOLUSDT", "ETHUSDT", "BTCUSDT", "BNBUSDT"]:
        item = by_symbol.get(symbol)
        if item and _float(item.get("price_change_percent")) > 0:
            rows.append({
                "created_utc": created_at,
                "edge_id": EDGE_DEFINITIONS[2]["edge_id"],
                "edge_slot": EDGE_DEFINITIONS[2]["edge_slot"],
                "mechanism": EDGE_DEFINITIONS[2]["mechanism"],
                "symbol": item["symbol"],
                "direction": EDGE_DEFINITIONS[2]["direction"],
                "signal_score": round(0.70 + min(_float(item.get("price_change_percent")) / 14.0, 0.20), 6),
                "entry_price": item["last_price"],
                "price_source_field": NORMALIZED_PRICE_SOURCE_FIELD,
                "signal_reason": "MARKET_BREADTH_LONG_HEDGE_OBSERVATION",
            })
            break
    return rows


def accept_signals(raw_signals: List[Dict[str, Any]], max_positions: int, open_position_count: int) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    accepted: List[Dict[str, Any]] = []
    rejections: List[Dict[str, Any]] = []
    used_edge_symbols = set()
    long_hedge_accepted = False
    short_edge_counts = {EDGE_DEFINITIONS[0]["edge_id"]: 0, EDGE_DEFINITIONS[1]["edge_id"]: 0}
    max_new = max(0, max_positions - open_position_count)

    # Sort by signal score but guarantee the single LONG hedge can enter if available.
    sorted_signals = sorted(raw_signals, key=lambda r: (r.get("edge_slot") != "LONG_HEDGE_EDGE", -_float(r.get("signal_score"))))

    for row in sorted_signals:
        reason = ""
        edge_id = str(row.get("edge_id"))
        symbol = str(row.get("symbol"))
        direction = str(row.get("direction"))
        edge_symbol_key = (edge_id, symbol)
        if len(accepted) >= max_new:
            reason = "POSITION_CAP_REACHED"
        elif edge_symbol_key in used_edge_symbols:
            reason = "DUPLICATE_EDGE_SYMBOL_SAME_CYCLE"
        elif _float(row.get("entry_price")) <= 0:
            reason = "INVALID_ENTRY_PRICE"
        elif str(row.get("price_source_field")) != NORMALIZED_PRICE_SOURCE_FIELD:
            reason = "PRICE_SOURCE_MISMATCH"
        elif edge_id == EDGE_DEFINITIONS[2]["edge_id"] and long_hedge_accepted:
            reason = "LONG_HEDGE_SINGLE_POSITION_CAP_REACHED"
        elif edge_id in short_edge_counts and short_edge_counts[edge_id] >= 2:
            reason = "SHORT_EDGE_PER_CYCLE_CAP_REACHED"
        elif direction not in {"SELL_PAPER", "BUY_PAPER"}:
            reason = "INVALID_PAPER_DIRECTION"

        if reason:
            rejected = dict(row)
            rejected["rejection_reason"] = reason
            rejections.append(rejected)
            continue

        accepted_row = dict(row)
        accepted_row["accepted"] = True
        accepted_row["acceptance_reason"] = "CONTROLLED_PUBLIC_PAPER_SIGNAL_ACCEPTED"
        accepted.append(accepted_row)
        used_edge_symbols.add(edge_symbol_key)
        if edge_id == EDGE_DEFINITIONS[2]["edge_id"]:
            long_hedge_accepted = True
        if edge_id in short_edge_counts:
            short_edge_counts[edge_id] += 1

    return accepted, rejections


def build_open_positions(accepted: List[Dict[str, Any]], created_at: str, session_id: str, max_capital: float) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    risk_per_position_usd = round(max_capital * 0.01, 6) if accepted else 0.0
    for idx, sig in enumerate(accepted, start=1):
        direction = str(sig.get("direction"))
        entry = _float(sig.get("entry_price"))
        rows.append({
            "created_utc": created_at,
            "session_id": session_id,
            "paper_position_id": f"R57_11_POS_{idx:03d}_{sig.get('symbol')}_{sig.get('edge_slot')}",
            "edge_id": sig.get("edge_id"),
            "edge_slot": sig.get("edge_slot"),
            "mechanism": sig.get("mechanism"),
            "symbol": sig.get("symbol"),
            "direction": direction,
            "entry_price": entry,
            "latest_price": entry,
            "entry_price_source_field": NORMALIZED_PRICE_SOURCE_FIELD,
            "latest_price_source_field": NORMALIZED_PRICE_SOURCE_FIELD,
            "risk_budget_usd": risk_per_position_usd,
            "unrealized_r": 0.0,
            "status": "OPEN_PAPER_OBSERVATION",
        })
    return rows


def build_safety_checks(source_report: Dict[str, Any], max_positions: int, accepted_count: int, network_used: bool, allow_public_network: bool) -> List[Dict[str, Any]]:
    checks = [
        ("source_r57_10_passed", _bool(source_report.get("r57_10_passed"))),
        ("source_runtime_monitor_armed", _bool(source_report.get("runtime_monitor_armed"))),
        ("source_price_integrity_monitor_ready", _bool(source_report.get("price_integrity_monitor_ready"))),
        ("source_exposure_monitor_ready", _bool(source_report.get("exposure_monitor_ready"))),
        ("source_position_cap_monitor_ready", _bool(source_report.get("position_cap_monitor_ready"))),
        ("source_ledger_integrity_monitor_ready", _bool(source_report.get("ledger_integrity_monitor_ready"))),
        ("source_kill_switch_monitor_armed", _bool(source_report.get("kill_switch_monitor_armed"))),
        ("accepted_signals_within_position_cap", accepted_count <= max_positions),
        ("public_network_only_when_allowed", (not network_used) or allow_public_network),
        ("no_paper_order_request_created", True),
        ("no_real_order_request_created", True),
        ("no_real_order_submitted", True),
        ("no_live_trading", True),
    ]
    return [{"check_name": name, "passed": bool(passed)} for name, passed in checks]


def run_review(
    project_root: Optional[Path] = None,
    memory_dir: Optional[Path] = None,
    *,
    overwrite: bool = False,
    progress: bool = False,
    operator_id: str = "LOCAL_OPERATOR",
    max_paper_capital_usd: float = DEFAULT_MAX_PAPER_CAPITAL_USD,
    max_paper_positions: int = DEFAULT_MAX_PAPER_POSITIONS,
    allow_public_network: bool = False,
) -> Dict[str, Any]:
    root = project_root_from(project_root)
    out_dir = (root / OUTPUT_DIR) if memory_dir is None else Path(memory_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    source_report, source_snapshot, source_state, source_meta = load_sources(out_dir)
    blockers: List[str] = []
    if source_report is None:
        blockers.append("SOURCE_R57_10_REPORT_MISSING")
        source_report = {}
    if source_snapshot is None:
        source_snapshot = {}
    if source_state is None:
        source_state = {}

    source_r57_10_passed = _bool(source_report.get("r57_10_passed"))
    source_runtime_monitor_armed = _bool(source_report.get("runtime_monitor_armed"))
    source_price_integrity_monitor_ready = _bool(source_report.get("price_integrity_monitor_ready"))
    source_exposure_monitor_ready = _bool(source_report.get("exposure_monitor_ready"))
    source_position_cap_monitor_ready = _bool(source_report.get("position_cap_monitor_ready"))
    source_ledger_integrity_monitor_ready = _bool(source_report.get("ledger_integrity_monitor_ready"))
    source_kill_switch_monitor_armed = _bool(source_report.get("kill_switch_monitor_armed"))
    source_max_positions = _int(_source_value(source_report, source_state, "max_paper_positions", 0))
    portfolio_edge_count = _int(_source_value(source_report, source_state, "portfolio_edge_count", EXPECTED_PORTFOLIO_EDGE_COUNT))
    short_edge_count = _int(_source_value(source_report, source_state, "short_edge_count", EXPECTED_SHORT_EDGE_COUNT))
    long_edge_count = _int(_source_value(source_report, source_state, "long_edge_count", EXPECTED_LONG_EDGE_COUNT))

    if not source_r57_10_passed:
        blockers.append("SOURCE_R57_10_NOT_PASSED")
    if not source_runtime_monitor_armed:
        blockers.append("SOURCE_RUNTIME_MONITOR_NOT_ARMED")
    if not source_price_integrity_monitor_ready:
        blockers.append("SOURCE_PRICE_INTEGRITY_MONITOR_NOT_READY")
    if not source_exposure_monitor_ready:
        blockers.append("SOURCE_EXPOSURE_MONITOR_NOT_READY")
    if not source_position_cap_monitor_ready:
        blockers.append("SOURCE_POSITION_CAP_MONITOR_NOT_READY")
    if not source_ledger_integrity_monitor_ready:
        blockers.append("SOURCE_LEDGER_INTEGRITY_MONITOR_NOT_READY")
    if not source_kill_switch_monitor_armed:
        blockers.append("SOURCE_KILL_SWITCH_MONITOR_NOT_ARMED")
    if source_max_positions and source_max_positions != max_paper_positions:
        blockers.append("REQUESTED_MAX_POSITIONS_DOES_NOT_MATCH_SOURCE_CAP")
    if portfolio_edge_count != EXPECTED_PORTFOLIO_EDGE_COUNT or short_edge_count != EXPECTED_SHORT_EDGE_COUNT or long_edge_count != EXPECTED_LONG_EDGE_COUNT:
        blockers.append("SOURCE_PORTFOLIO_STRUCTURE_MISMATCH")

    created_at = utc_now()
    session_id = str(_source_value(source_state, source_report, "session_id", "R57_9_SESSION_ACTIVE"))
    cycle_id = f"R57_11_CYCLE_{created_at.replace(':', '').replace('-', '').split('.')[0]}"

    tickers_raw, market_source, network_used, public_network_requests_executed, market_fetch_status = fetch_public_tickers(allow_public_network)
    tickers = normalize_tickers(tickers_raw, created_at, market_source)
    market_breadth = compute_market_breadth(tickers)
    raw_signals = build_raw_signals(tickers, created_at)
    accepted_signals, rejected_signals = accept_signals(raw_signals, max_paper_positions, open_position_count=0)
    open_positions = build_open_positions(accepted_signals, created_at, session_id, max_paper_capital_usd)

    safety_checks = build_safety_checks(source_report, max_paper_positions, len(accepted_signals), network_used, allow_public_network)
    failed_safety = [row for row in safety_checks if not row["passed"]]
    if failed_safety:
        blockers.append("SIGNAL_PUMP_SAFETY_CHECK_FAILURES_PRESENT")
    if not tickers:
        blockers.append("NO_PUBLIC_MARKET_TICKERS_AVAILABLE")
    if not raw_signals:
        blockers.append("NO_RAW_PAPER_SIGNALS_CREATED")
    if not accepted_signals:
        blockers.append("NO_ACCEPTED_PAPER_SIGNALS_CREATED")
    if len(open_positions) > max_paper_positions:
        blockers.append("OPEN_POSITION_COUNT_ABOVE_APPROVED_CAP")

    signal_pump_started = len(blockers) == 0
    runner_execution_started = len(blockers) == 0
    ledger_writer_started = len(blockers) == 0
    ledger_initialized = len(blockers) == 0
    price_integrity_passed = len(blockers) == 0
    controlled_public_paper_portfolio_signal_pump_passed = len(blockers) == 0

    ledger_rows = []
    for pos in open_positions:
        ledger_row = dict(pos)
        ledger_row["cycle_id"] = cycle_id
        ledger_row["ledger_event"] = "OPEN_PAPER_OBSERVATION"
        ledger_row["paper_order_request_created"] = False
        ledger_rows.append(ledger_row)

    heartbeat = [{
        "created_utc": created_at,
        "cycle_id": cycle_id,
        "session_id": session_id,
        "operator_id": operator_id,
        "market_source": market_source,
        "signal_pump_started": signal_pump_started,
        "ledger_writer_started": ledger_writer_started,
        "accepted_signal_count": len(accepted_signals),
        "open_position_count": len(open_positions),
        "network_used": network_used,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
    }]

    runtime_state = {
        "version": VERSION,
        "session_id": session_id,
        "cycle_id": cycle_id,
        "updated_utc": created_at,
        "paper_portfolio_started": True,
        "signal_pump_started": signal_pump_started,
        "runner_execution_started": runner_execution_started,
        "ledger_writer_started": ledger_writer_started,
        "market_source": market_source,
        "normalized_price_source_field": NORMALIZED_PRICE_SOURCE_FIELD,
        "max_paper_capital_usd": max_paper_capital_usd,
        "max_paper_positions": max_paper_positions,
        "portfolio_edge_count": portfolio_edge_count,
        "short_edge_count": short_edge_count,
        "long_edge_count": long_edge_count,
        "open_position_count": len(open_positions),
        "closed_position_count": 0,
        "last_cycle_signal_count": len(accepted_signals),
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "network_used": network_used,
        "risk_engine_final_authority": True,
    }

    dashboard_status = dict(runtime_state)
    dashboard_status.update(market_breadth)
    dashboard_status["r57_11_status"] = "CONTROLLED_PUBLIC_PAPER_PORTFOLIO_SIGNAL_PUMP_LEDGER_WRITER_COMPLETED"
    dashboard_status["r57_11_passed"] = controlled_public_paper_portfolio_signal_pump_passed

    report: Dict[str, Any] = {
        "r57_11_status": "CONTROLLED_PUBLIC_PAPER_PORTFOLIO_SIGNAL_PUMP_LEDGER_WRITER_COMPLETED",
        "r57_11_decision": (
            "R57_11_CONTROLLED_PUBLIC_PAPER_PORTFOLIO_SIGNAL_PUMP_LEDGER_WRITER_PASSED_READY_FOR_R57_12_24H_PORTFOLIO_OBSERVATION_NO_REAL_ORDERS"
            if controlled_public_paper_portfolio_signal_pump_passed
            else "R57_11_CONTROLLED_PUBLIC_PAPER_PORTFOLIO_SIGNAL_PUMP_LEDGER_WRITER_HELD_NO_REAL_ORDERS"
        ),
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": created_at,
        "cycle_id": cycle_id,
        "session_id": session_id,
        **source_meta,
        "source_r57_10_passed": source_r57_10_passed,
        "source_runtime_monitor_armed": source_runtime_monitor_armed,
        "source_price_integrity_monitor_ready": source_price_integrity_monitor_ready,
        "source_exposure_monitor_ready": source_exposure_monitor_ready,
        "source_position_cap_monitor_ready": source_position_cap_monitor_ready,
        "source_ledger_integrity_monitor_ready": source_ledger_integrity_monitor_ready,
        "source_kill_switch_monitor_armed": source_kill_switch_monitor_armed,
        "source_max_paper_positions": source_max_positions,
        "max_paper_positions": max_paper_positions,
        "max_paper_capital_usd": max_paper_capital_usd,
        "portfolio_edge_count": portfolio_edge_count,
        "short_edge_count": short_edge_count,
        "long_edge_count": long_edge_count,
        "selected_candidate_id": "R57_2_LONG_R57_2_MARKET_BREADTH_UPSIDE_Q90",
        "selected_mechanism": "MARKET_WIDE_UPSIDE_BREADTH",
        "signal_pump_mode": SIGNAL_PUMP_MODE,
        "allow_public_network": allow_public_network,
        "public_market_data_read": bool(tickers),
        "market_source": market_source,
        "market_fetch_status": market_fetch_status,
        "network_used": network_used,
        "public_network_requests_executed": public_network_requests_executed,
        "normalized_price_source_field": NORMALIZED_PRICE_SOURCE_FIELD,
        "raw_ticker_audit_record_count": len(tickers),
        **market_breadth,
        "candidate_signal_count_this_cycle": len(raw_signals),
        "raw_signal_record_count": len(raw_signals),
        "accepted_signal_count_this_cycle": len(accepted_signals),
        "accepted_raw_signal_count_this_cycle": len(accepted_signals),
        "rejected_signal_count_this_cycle": len(rejected_signals),
        "new_open_position_count_this_cycle": len(open_positions),
        "open_position_count": len(open_positions),
        "closed_position_count": 0,
        "ledger_rows_appended_this_cycle": len(ledger_rows),
        "price_integrity_passed": price_integrity_passed,
        "ledger_writer_started": ledger_writer_started,
        "signal_pump_started": signal_pump_started,
        "runner_execution_started": runner_execution_started,
        "paper_portfolio_started": True,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "runtime_activation_created": False,
        "safety_review_passed": len(failed_safety) == 0,
        "risk_engine_final_authority": True,
        "controlled_public_paper_portfolio_signal_pump_passed": controlled_public_paper_portfolio_signal_pump_passed,
        "r57_11_passed": controlled_public_paper_portfolio_signal_pump_passed,
        "next_step_allowed": (
            "R57_12_24H_CONTROLLED_PAPER_PORTFOLIO_OBSERVATION_NO_REAL_ORDERS"
            if controlled_public_paper_portfolio_signal_pump_passed
            else "REPAIR_REQUIRED_NO_REAL_ORDERS"
        ),
        "blocker_summary": blockers,
        "report_path": str(REPORT_JSON),
    }

    if overwrite or not REPORT_JSON.exists():
        _write_json(out_dir / REPORT_JSON.name, report)
        _write_json(out_dir / RUNTIME_STATE_JSON.name, runtime_state)
        _write_json(out_dir / DASHBOARD_STATUS_JSON.name, dashboard_status)
        _write_csv(out_dir / HEARTBEAT_CSV.name, heartbeat)
        _write_csv(out_dir / RAW_TICKER_AUDIT_CSV.name, tickers)
        _write_csv(out_dir / RAW_SIGNALS_CSV.name, raw_signals)
        _write_csv(out_dir / ACCEPTED_SIGNALS_CSV.name, accepted_signals)
        _write_csv(out_dir / SIGNAL_REJECTIONS_CSV.name, rejected_signals)
        _write_csv(out_dir / OPEN_POSITIONS_CSV.name, open_positions)
        _write_csv(out_dir / LEDGER_CSV.name, ledger_rows)
        _write_csv(out_dir / SAFETY_CHECKS_CSV.name, safety_checks)

    return report


def _print_report(report: Dict[str, Any]) -> None:
    ordered_keys = [
        "r57_11_status", "r57_11_decision", "version",
        "source_r57_10_report_loaded", "source_r57_10_passed", "source_runtime_monitor_armed",
        "source_price_integrity_monitor_ready", "source_exposure_monitor_ready", "source_position_cap_monitor_ready",
        "source_ledger_integrity_monitor_ready", "source_kill_switch_monitor_armed", "source_max_paper_positions",
        "max_paper_positions", "max_paper_capital_usd", "portfolio_edge_count", "short_edge_count", "long_edge_count",
        "selected_candidate_id", "selected_mechanism", "signal_pump_mode", "allow_public_network",
        "public_market_data_read", "market_source", "market_fetch_status", "network_used", "public_network_requests_executed",
        "normalized_price_source_field", "raw_ticker_audit_record_count", "market_breadth_symbol_count",
        "market_breadth_positive_share_percent", "candidate_signal_count_this_cycle", "accepted_signal_count_this_cycle",
        "rejected_signal_count_this_cycle", "new_open_position_count_this_cycle", "open_position_count", "closed_position_count",
        "ledger_rows_appended_this_cycle", "price_integrity_passed", "ledger_writer_started", "signal_pump_started",
        "runner_execution_started", "paper_order_request_created", "real_order_request_created", "real_order_submitted",
        "live_trading", "runtime_activation_created", "controlled_public_paper_portfolio_signal_pump_passed",
        "risk_engine_final_authority", "r57_11_passed", "next_step_allowed", "blocker_summary", "report_path",
    ]
    for key in ordered_keys:
        print(f"{key}={report.get(key)}")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--operator-id", default="LOCAL_OPERATOR")
    parser.add_argument("--max-paper-capital-usd", type=float, default=DEFAULT_MAX_PAPER_CAPITAL_USD)
    parser.add_argument("--max-paper-positions", type=int, default=DEFAULT_MAX_PAPER_POSITIONS)
    parser.add_argument("--allow-public-network", action="store_true", help="Allow Binance public 24h ticker fetch; no private endpoints and no orders.")
    args = parser.parse_args(argv)

    report = run_review(
        overwrite=args.overwrite,
        progress=args.progress,
        operator_id=args.operator_id,
        max_paper_capital_usd=args.max_paper_capital_usd,
        max_paper_positions=args.max_paper_positions,
        allow_public_network=args.allow_public_network,
    )
    _print_report(report)
    return 0 if report["r57_11_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
