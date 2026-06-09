
from __future__ import annotations

"""
r60.11 — 1H Controlled Public Paper Observation + Legacy Dashboard Monitor

No Real Orders

Purpose:
- Run a bounded 1H public-paper observation using the r60.10 refresh infrastructure.
- Refresh public market data each cycle:
  public price, true ATR15m/NATR15m, depth20/depth50, aggTrades 5m taker ratio, EMA-stack warning.
- Track a synthetic paper observation for BTCUSDT only; no exchange order, no PaperOrderRequest.
- Persist state for loss/cooldown tracking across restarts.
- Write r60.11 artifacts and also update the legacy dashboard status path:
  memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest/latest_runtime_status.json

Strict boundaries:
- Public data only.
- Paper observation only.
- No API keys.
- No private endpoints.
- No signed requests.
- No account/order/withdrawal endpoints.
- No paper order request.
- No real orders.
- No live trading.
"""

import argparse
import csv
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple
from urllib.parse import urlencode
from urllib.request import urlopen

VERSION = "0.45.7.60-r60.11"
STEP_NAME = "1H Controlled Public Paper Observation + Legacy Dashboard Monitor"

R60_ROOT = Path("memory/institutional_runner_v2")
R60_10_SOURCE_PATH = R60_ROOT / "r60_10_runtime_cycle_refresh_prep_latest.json"
R60_10_STATE_PATH = R60_ROOT / "r60_10_persistent_runtime_state.json"
R60_9_SMOKE_PATH = R60_ROOT / "r60_9_controlled_runtime_smoke_5_public_cycles_latest.json"
TRUE_INDICATORS_PATH = R60_ROOT / "r60_8_r1_true_indicator_snapshot_latest.json"

R60_11_JSON_PATH = R60_ROOT / "r60_11_1h_public_paper_observation_latest.json"
R60_11_CYCLES_CSV_PATH = R60_ROOT / "r60_11_1h_public_paper_observation_cycles.csv"
R60_11_HISTORY_CSV_PATH = R60_ROOT / "r60_11_1h_public_paper_observation_history.csv"
R60_11_STATE_PATH = R60_ROOT / "r60_11_persistent_runtime_state.json"
R60_11_DASHBOARD_PATH = R60_ROOT / "r60_11_latest_runtime_status_observation.json"
SOURCE_OF_TRUTH_PATH = R60_ROOT / "r60_11_source_of_truth.json"

LEGACY_DASHBOARD_DIR = Path("memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest")
LEGACY_DASHBOARD_PATH = LEGACY_DASHBOARD_DIR / "latest_runtime_status.json"

BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"
DEFAULT_SYMBOL = "BTCUSDT"
DEFAULT_CYCLES = 60
DEFAULT_SLEEP_SECONDS = 60
MAX_CYCLES = 60
ATR15_INTERVAL = "15m"
ATR15_LIMIT = 80
AGG_TRADE_WINDOW_MS = 5 * 60 * 1000

DEFAULT_ALLOCATION_USD = 29.4
DEFAULT_RISK_HEAT_USD = 0.3264
DEFAULT_DIRECTION = "LONG"
DEFAULT_EDGE_TYPE = "TREND_BULL_LONG"

PROFIT_LOCK_USD = 0.25
STOP_REVIEW_HEAT_MULTIPLE = 1.0
COOLDOWN_LOSS_STREAK_LIMIT = 4


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def epoch_ms() -> int:
    return int(time.time() * 1000)


def governance_locks(network_used: bool = False, runner_execution_started: bool = False, paper_runtime_started: bool = False) -> Dict[str, object]:
    return {
        "public_data_only": True,
        "paper_only": True,
        "api_key_required": False,
        "api_key_used": False,
        "real_credentials_loaded": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "account_endpoint_used": False,
        "order_endpoint_used": False,
        "withdrawal_endpoint_used": False,
        "paper_order_request_created": False,
        "paper_position_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "budget_expansion_allowed_now": False,
        "leverage_enabled": False,
        "runtime_publish_allowed": False,
        "paper_smoke_auto_started": False,
        "auto_start_enabled": False,
        "position_opening_enabled": False,
        "network_used": bool(network_used),
        "runner_execution_started": bool(runner_execution_started),
        "paper_runtime_started": bool(paper_runtime_started),
    }


def _read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_json(path: Path, payload: Dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def _f(value, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except Exception:
        return default


def public_get(route: str, params: Dict[str, object], timeout: int = 15):
    url = BINANCE_PUBLIC_BASE_URL + route
    if params:
        url += "?" + urlencode(params)
    with urlopen(url, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def true_range(prev_close: float, high: float, low: float) -> float:
    return max(high - low, abs(high - prev_close), abs(low - prev_close))


def simple_atr_from_klines(klines: List[list], period: int = 14) -> Tuple[float, float, float]:
    if len(klines) < period + 1:
        return 0.0, 0.0, 0.0
    trs = []
    for i in range(1, len(klines)):
        prev_close = float(klines[i - 1][4])
        high = float(klines[i][2])
        low = float(klines[i][3])
        trs.append(true_range(prev_close, high, low))
    recent = trs[-period:]
    atr = sum(recent) / len(recent) if recent else 0.0
    last_close = float(klines[-1][4])
    natr_percent = (atr / last_close * 100.0) if last_close else 0.0
    return round(atr, 8), round(natr_percent, 8), round(last_close, 8)


def orderbook_imbalance(depth_payload: dict) -> float:
    bids = depth_payload.get("bids", [])
    asks = depth_payload.get("asks", [])
    bid_notional = sum(float(p) * float(q) for p, q in bids)
    ask_notional = sum(float(p) * float(q) for p, q in asks)
    denom = bid_notional + ask_notional
    if denom <= 0:
        return 0.0
    return round((bid_notional - ask_notional) / denom, 8)


def taker_ratio_from_aggtrades(trades: List[dict]) -> Tuple[float, int, int]:
    buy_taker_count = 0
    sell_taker_count = 0
    for t in trades:
        if bool(t.get("m")):
            sell_taker_count += 1
        else:
            buy_taker_count += 1
    total = buy_taker_count + sell_taker_count
    ratio = buy_taker_count / total if total else 0.0
    return round(ratio, 8), buy_taker_count, sell_taker_count


def indicator_rows_by_symbol(payload: dict) -> Dict[str, dict]:
    return {r.get("symbol"): r for r in payload.get("indicator_rows", []) if r.get("symbol")}


def ema_stack_warning(symbol: str, indicators: dict) -> Dict[str, object]:
    row = indicator_rows_by_symbol(indicators).get(symbol, {})
    ema_9_gt_21 = bool(row.get("ema_9_gt_21"))
    ema_21_gt_50 = bool(row.get("ema_21_gt_50"))
    macd_hist = _f(row.get("macd_hist"), 0.0)
    warning_codes = []
    if not row:
        warning_codes.append("TRUE_EMA_STACK_SOURCE_MISSING")
    elif not (ema_9_gt_21 and ema_21_gt_50):
        warning_codes.append("EMA_STACK_NOT_FULLY_BULLISH")
    if row and macd_hist <= 0:
        warning_codes.append("TRUE_MACD_NOT_BULLISH")
    return {
        "ema_stack_source_available": bool(row),
        "ema_9_gt_21": ema_9_gt_21,
        "ema_21_gt_50": ema_21_gt_50,
        "macd_hist": row.get("macd_hist"),
        "regime_ema_stack_warning_codes": warning_codes,
        "regime_ema_stack_warning": bool(warning_codes),
    }


def default_state() -> Dict[str, object]:
    return {
        "state_version": VERSION,
        "created_utc": utc_now(),
        "updated_utc": utc_now(),
        "closed_observation_count": 0,
        "loss_streak": 0,
        "recent_closed_outcomes": [],
        "cooldown_active": False,
        "cooldown_reason": None,
        "last_cycle_id": None,
        "session_hwm_pnl_usd": 0.0,
        "session_lwm_pnl_usd": 0.0,
        "persistent_state_enabled": True,
    }


def load_state() -> Dict[str, object]:
    state = _read_json(R60_11_STATE_PATH) or _read_json(R60_10_STATE_PATH)
    if not state:
        state = default_state()
    state["state_version"] = VERSION
    state["updated_utc"] = utc_now()
    state["persistent_state_enabled"] = True
    return state


def update_state(state: Dict[str, object], cycle_id: str, pnl_usd: float) -> Dict[str, object]:
    hwm = max(_f(state.get("session_hwm_pnl_usd")), pnl_usd)
    lwm = min(_f(state.get("session_lwm_pnl_usd")), pnl_usd)
    state["session_hwm_pnl_usd"] = round(hwm, 8)
    state["session_lwm_pnl_usd"] = round(lwm, 8)
    state["last_cycle_id"] = cycle_id
    state["updated_utc"] = utc_now()
    state["cooldown_active"] = bool(_f(state.get("loss_streak")) >= COOLDOWN_LOSS_STREAK_LIMIT)
    if state["cooldown_active"]:
        state["cooldown_reason"] = "LOSS_STREAK_GE_4"
    return state


def compute_pnl(direction: str, entry_price: float, current_price: float, allocation_usd: float) -> Dict[str, float]:
    if entry_price <= 0 or allocation_usd <= 0 or current_price <= 0:
        return {"pnl_usd": 0.0, "return_percent": 0.0}
    raw_return = (current_price - entry_price) / entry_price
    if direction == "SHORT":
        raw_return = -raw_return
    pnl = allocation_usd * raw_return
    return {"pnl_usd": round(pnl, 8), "return_percent": round(raw_return * 100.0, 8)}


def fetch_cycle_snapshot(symbol: str, cycle_index: int, allow_public_network: bool) -> Dict[str, object]:
    if not allow_public_network:
        return {
            "cycle_index": cycle_index,
            "cycle_status": "HELD_PUBLIC_NETWORK_NOT_ALLOWED",
            "symbol": symbol,
            "cycle_blockers": ["PUBLIC_NETWORK_NOT_ALLOWED"],
        }

    blockers: List[str] = []
    price = None
    atr15_abs = 0.0
    natr15_percent = 0.0
    close15 = 0.0
    depth20_imbalance = 0.0
    depth50_imbalance = 0.0
    depth_delta = 0.0
    taker_ratio = 0.0
    taker_buy_count = 0
    taker_sell_count = 0

    try:
        ticker = public_get("/api/v3/ticker/price", {"symbol": symbol})
        price = float(ticker["price"])
    except Exception as exc:
        blockers.append(f"PRICE_FETCH_FAILED:{exc}")

    try:
        klines15 = public_get("/api/v3/klines", {"symbol": symbol, "interval": ATR15_INTERVAL, "limit": ATR15_LIMIT})
        atr15_abs, natr15_percent, close15 = simple_atr_from_klines(klines15)
    except Exception as exc:
        blockers.append(f"TRUE_ATR15_FETCH_OR_COMPUTE_FAILED:{exc}")

    try:
        depth20 = public_get("/api/v3/depth", {"symbol": symbol, "limit": 20})
        depth50 = public_get("/api/v3/depth", {"symbol": symbol, "limit": 50})
        depth20_imbalance = orderbook_imbalance(depth20)
        depth50_imbalance = orderbook_imbalance(depth50)
        depth_delta = round(depth50_imbalance - depth20_imbalance, 8)
    except Exception as exc:
        blockers.append(f"DEPTH_20_50_FETCH_FAILED:{exc}")

    try:
        end_ms = epoch_ms()
        start_ms = end_ms - AGG_TRADE_WINDOW_MS
        trades = public_get("/api/v3/aggTrades", {"symbol": symbol, "startTime": start_ms, "endTime": end_ms, "limit": 1000})
        taker_ratio, taker_buy_count, taker_sell_count = taker_ratio_from_aggtrades(trades)
    except Exception as exc:
        blockers.append(f"AGGTRADES_5M_FETCH_FAILED:{exc}")

    return {
        "cycle_index": cycle_index,
        "cycle_timestamp_utc": utc_now(),
        "cycle_status": "PUBLIC_PAPER_OBSERVATION_CYCLE_COMPLETED" if not blockers else "PUBLIC_PAPER_OBSERVATION_CYCLE_PARTIAL",
        "symbol": symbol,
        "public_price": price,
        "true_atr15_abs": atr15_abs,
        "true_natr15_percent": natr15_percent,
        "atr15_close_reference": close15,
        "depth20_imbalance": depth20_imbalance,
        "depth50_imbalance": depth50_imbalance,
        "depth_imbalance_delta_50_minus_20": depth_delta,
        "aggtrades_window_ms": AGG_TRADE_WINDOW_MS,
        "taker_buy_ratio_5m_time_window": taker_ratio,
        "taker_buy_count_5m": taker_buy_count,
        "taker_sell_count_5m": taker_sell_count,
        "paper_position_created": False,
        "paper_order_request_created": False,
        "real_order_submitted": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "cycle_blockers": blockers,
    }


def build_observation(
    symbol: str,
    cycles: int,
    sleep_seconds: int,
    allow_public_network: bool,
    enable_legacy_dashboard: bool,
    progress: bool = False,
) -> Dict[str, object]:
    r60_10 = _read_json(R60_10_SOURCE_PATH)
    r60_9 = _read_json(R60_9_SMOKE_PATH)
    true_ind = _read_json(TRUE_INDICATORS_PATH)
    state = load_state()

    blockers: List[str] = []
    if not r60_10:
        blockers.append("SOURCE_R60_10_REFRESH_PREP_MISSING")
    if not r60_10.get("r60_10_passed"):
        blockers.append("SOURCE_R60_10_NOT_PASSED")
    if not r60_9:
        blockers.append("SOURCE_R60_9_SMOKE_MISSING")
    if not r60_9.get("r60_9_passed"):
        blockers.append("SOURCE_R60_9_NOT_PASSED")
    if not true_ind:
        blockers.append("SOURCE_TRUE_INDICATORS_MISSING")
    if not true_ind.get("true_indicator_engine_passed"):
        blockers.append("SOURCE_TRUE_INDICATORS_NOT_PASSED")
    if cycles <= 0 or cycles > MAX_CYCLES:
        blockers.append("CYCLES_OUTSIDE_ALLOWED_RANGE_1_TO_60")
    if sleep_seconds < 0:
        blockers.append("SLEEP_SECONDS_INVALID")
    if not allow_public_network:
        blockers.append("PUBLIC_NETWORK_PERMISSION_REQUIRED")
    if state.get("cooldown_active"):
        blockers.append("PERSISTENT_COOLDOWN_ACTIVE")

    direction = r60_9.get("candidate_direction", DEFAULT_DIRECTION)
    edge_type = r60_9.get("candidate_edge_type", DEFAULT_EDGE_TYPE)
    allocation_usd = _f(r60_9.get("candidate_allocation_usd"), DEFAULT_ALLOCATION_USD)
    risk_heat_usd = _f(r60_9.get("candidate_risk_heat_usd"), DEFAULT_RISK_HEAT_USD)

    cycle_rows: List[Dict[str, object]] = []
    entry_reference_price = None
    if not blockers:
        for idx in range(1, cycles + 1):
            cycle = fetch_cycle_snapshot(symbol, idx, allow_public_network)
            cycle.update(ema_stack_warning(symbol, true_ind))
            if entry_reference_price is None and cycle.get("public_price"):
                entry_reference_price = _f(cycle.get("public_price"))
            pnl = compute_pnl(direction, entry_reference_price or 0.0, _f(cycle.get("public_price")), allocation_usd)
            cycle.update({
                "edge_type": edge_type,
                "direction": direction,
                "paper_entry_reference_price": entry_reference_price,
                "allocation_usd": allocation_usd,
                "risk_heat_usd": risk_heat_usd,
                "unrealized_pnl_usd": pnl["pnl_usd"],
                "unrealized_return_percent": pnl["return_percent"],
                "profit_lock_triggered_review_only": pnl["pnl_usd"] >= PROFIT_LOCK_USD,
                "risk_heat_breached_review_only": pnl["pnl_usd"] <= -abs(risk_heat_usd) * STOP_REVIEW_HEAT_MULTIPLE,
                "paper_observation_created": cycle.get("cycle_status") == "PUBLIC_PAPER_OBSERVATION_CYCLE_COMPLETED",
            })
            state = update_state(state, f"r60.11-{symbol}-{idx}-{int(time.time())}", pnl["pnl_usd"])
            cycle["persistent_state_updated"] = True
            cycle["loss_streak_after_cycle"] = state.get("loss_streak", 0)
            cycle["cooldown_active_after_cycle"] = state.get("cooldown_active", False)
            cycle_rows.append(cycle)
            if progress:
                print(
                    f"r60.11 cycle={idx}/{cycles} symbol={symbol} price={cycle.get('public_price')} "
                    f"pnl_usd={pnl['pnl_usd']} natr15={cycle.get('true_natr15_percent')} "
                    f"taker5m={cycle.get('taker_buy_ratio_5m_time_window')} blockers={cycle.get('cycle_blockers')}",
                    flush=True,
                )
            if idx < cycles and sleep_seconds > 0:
                time.sleep(sleep_seconds)

    _write_json(R60_11_STATE_PATH, state)

    successful = sum(1 for r in cycle_rows if r.get("cycle_status") == "PUBLIC_PAPER_OBSERVATION_CYCLE_COMPLETED")
    partial = sum(1 for r in cycle_rows if r.get("cycle_status") == "PUBLIC_PAPER_OBSERVATION_CYCLE_PARTIAL")
    if not blockers and successful == 0:
        blockers.append("NO_SUCCESSFUL_OBSERVATION_CYCLES")
    if not blockers and partial > 0:
        blockers.append("ONE_OR_MORE_OBSERVATION_CYCLES_PARTIAL")

    final = cycle_rows[-1] if cycle_rows else {}
    pnl_values = [_f(r.get("unrealized_pnl_usd")) for r in cycle_rows]
    max_pnl = max(pnl_values) if pnl_values else 0.0
    min_pnl = min(pnl_values) if pnl_values else 0.0
    final_pnl = _f(final.get("unrealized_pnl_usd"))
    drawdown_from_hwm = round(final_pnl - max_pnl, 8)

    payload = {
        "step_name": STEP_NAME,
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "observation_status": "ONE_HOUR_PUBLIC_PAPER_OBSERVATION_COMPLETED" if not blockers else "ONE_HOUR_PUBLIC_PAPER_OBSERVATION_HELD",
        "observation_decision": "READY_FOR_R60_12_OPERATOR_REVIEW_BEFORE_24H_NO_REAL_ORDERS" if not blockers else "HELD_FOR_OBSERVATION_REPAIR",
        "source_r60_10_loaded": bool(r60_10),
        "source_r60_10_passed": bool(r60_10.get("r60_10_passed")),
        "source_r60_9_loaded": bool(r60_9),
        "source_r60_9_passed": bool(r60_9.get("r60_9_passed")),
        "source_true_indicators_loaded": bool(true_ind),
        "source_true_indicators_passed": bool(true_ind.get("true_indicator_engine_passed")),
        "symbol": symbol,
        "edge_type": edge_type,
        "direction": direction,
        "configured_observation_hours": round((cycles * sleep_seconds) / 3600.0, 6),
        "configured_cycles": cycles,
        "successful_observation_cycle_count": successful,
        "partial_observation_cycle_count": partial,
        "cycle_rows": cycle_rows,
        "allocation_usd": allocation_usd,
        "risk_heat_usd": risk_heat_usd,
        "entry_reference_price": entry_reference_price,
        "final_public_price": final.get("public_price"),
        "final_unrealized_pnl_usd": final_pnl,
        "final_unrealized_return_percent": final.get("unrealized_return_percent", 0.0),
        "max_unrealized_pnl_usd": round(max_pnl, 8),
        "min_unrealized_pnl_usd": round(min_pnl, 8),
        "drawdown_from_hwm_usd": drawdown_from_hwm,
        "profit_lock_triggered_review_only": any(bool(r.get("profit_lock_triggered_review_only")) for r in cycle_rows),
        "risk_heat_breached_review_only": any(bool(r.get("risk_heat_breached_review_only")) for r in cycle_rows),
        "latest_true_natr15_percent": final.get("true_natr15_percent"),
        "latest_taker_buy_ratio_5m_time_window": final.get("taker_buy_ratio_5m_time_window"),
        "latest_depth20_imbalance": final.get("depth20_imbalance"),
        "latest_depth50_imbalance": final.get("depth50_imbalance"),
        "latest_regime_ema_stack_warning": final.get("regime_ema_stack_warning"),
        "persistent_state_path": str(R60_11_STATE_PATH),
        "persistent_state_enabled": True,
        "persistent_loss_streak": state.get("loss_streak", 0),
        "persistent_cooldown_active": state.get("cooldown_active", False),
        "legacy_dashboard_enabled": bool(enable_legacy_dashboard),
        "legacy_dashboard_path": str(LEGACY_DASHBOARD_PATH),
        "paper_observation_only": True,
        "paper_position_created": False,
        "paper_order_request_created": False,
        "real_order_submitted": False,
        "next_step_allowed": "r60.12_OPERATOR_REVIEW_AFTER_1H_OBSERVATION_BEFORE_24H_NO_REAL_ORDERS",
        "blocker_summary": blockers,
        "r60_11_passed": len(blockers) == 0,
        **governance_locks(network_used=bool(cycle_rows), runner_execution_started=bool(cycle_rows), paper_runtime_started=bool(cycle_rows)),
    }
    payload["position_opening_enabled"] = False
    return payload


def dashboard_payload(payload: Dict[str, object]) -> Dict[str, object]:
    return {
        "version": VERSION,
        "mode": "R60_1H_PUBLIC_PAPER_OBSERVATION",
        "active_regime": "EXTREME_BULL",
        "symbol": payload.get("symbol"),
        "edge_type": payload.get("edge_type"),
        "direction": payload.get("direction"),
        "observation_status": payload.get("observation_status"),
        "observation_decision": payload.get("observation_decision"),
        "configured_observation_hours": payload.get("configured_observation_hours"),
        "configured_cycles": payload.get("configured_cycles"),
        "successful_observation_cycle_count": payload.get("successful_observation_cycle_count"),
        "allocation_usd": payload.get("allocation_usd"),
        "risk_heat_usd": payload.get("risk_heat_usd"),
        "entry_reference_price": payload.get("entry_reference_price"),
        "final_public_price": payload.get("final_public_price"),
        "final_unrealized_pnl_usd": payload.get("final_unrealized_pnl_usd"),
        "final_unrealized_return_percent": payload.get("final_unrealized_return_percent"),
        "max_unrealized_pnl_usd": payload.get("max_unrealized_pnl_usd"),
        "min_unrealized_pnl_usd": payload.get("min_unrealized_pnl_usd"),
        "drawdown_from_hwm_usd": payload.get("drawdown_from_hwm_usd"),
        "latest_true_natr15_percent": payload.get("latest_true_natr15_percent"),
        "latest_taker_buy_ratio_5m_time_window": payload.get("latest_taker_buy_ratio_5m_time_window"),
        "latest_depth20_imbalance": payload.get("latest_depth20_imbalance"),
        "latest_depth50_imbalance": payload.get("latest_depth50_imbalance"),
        "persistent_loss_streak": payload.get("persistent_loss_streak"),
        "persistent_cooldown_active": payload.get("persistent_cooldown_active"),
        "paper_observation_only": True,
        "paper_position_created": False,
        "paper_order_request_created": False,
        "real_order_submitted": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "live_trading": False,
        "network_used": payload.get("network_used"),
        "r60_11_passed": payload.get("r60_11_passed"),
        "blocker_summary": payload.get("blocker_summary", []),
    }


def legacy_dashboard_payload(payload: Dict[str, object]) -> Dict[str, object]:
    dash = dashboard_payload(payload)
    dash.update({
        "dashboard_family": "legacy_r58_1_compatible",
        "latest_runtime_status_source": "r60.11",
        "approval_ready": False,
        "budget_expansion_allowed_now": False,
        "close_reason_counts": {},
        "closed_observation_count": 0,
        "open_observation_count": 1 if payload.get("r60_11_passed") else 0,
        "paper_runtime_started": payload.get("paper_runtime_started"),
        "runner_execution_started": payload.get("runner_execution_started"),
        "runtime_publish_allowed": False,
        "paper_only": True,
        "public_data_only": True,
    })
    return dash


def write_outputs(payload: Dict[str, object]) -> None:
    R60_ROOT.mkdir(parents=True, exist_ok=True)
    _write_json(R60_11_JSON_PATH, payload)
    _write_json(R60_11_DASHBOARD_PATH, dashboard_payload(payload))
    if payload.get("legacy_dashboard_enabled"):
        _write_json(LEGACY_DASHBOARD_PATH, legacy_dashboard_payload(payload))
    _write_json(SOURCE_OF_TRUTH_PATH, {
        "step_name": "r60.11 Source of Truth",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "official_runtime_family": "r60_institutional_runner_v2",
        "official_runtime_status": "ONE_HOUR_PUBLIC_PAPER_OBSERVATION_NO_REAL_ORDERS",
        "observation_path": str(R60_11_JSON_PATH),
        "observation_cycles_csv_path": str(R60_11_CYCLES_CSV_PATH),
        "runtime_state_path": str(R60_11_STATE_PATH),
        "dashboard_status_path": str(R60_11_DASHBOARD_PATH),
        "legacy_dashboard_enabled": payload.get("legacy_dashboard_enabled"),
        "legacy_dashboard_path": payload.get("legacy_dashboard_path"),
        "next_implementation_step": "r60.12 Operator Review after 1H before 24H",
        "r60_11_passed": payload.get("r60_11_passed"),
        **governance_locks(network_used=payload.get("network_used"), runner_execution_started=payload.get("runner_execution_started"), paper_runtime_started=payload.get("paper_runtime_started")),
    })

    fields = [
        "cycle_index", "cycle_timestamp_utc", "cycle_status", "symbol", "edge_type", "direction",
        "public_price", "paper_entry_reference_price", "allocation_usd", "risk_heat_usd",
        "unrealized_pnl_usd", "unrealized_return_percent", "profit_lock_triggered_review_only",
        "risk_heat_breached_review_only", "true_atr15_abs", "true_natr15_percent",
        "depth20_imbalance", "depth50_imbalance", "depth_imbalance_delta_50_minus_20",
        "taker_buy_ratio_5m_time_window", "taker_buy_count_5m", "taker_sell_count_5m",
        "regime_ema_stack_warning", "regime_ema_stack_warning_codes",
        "loss_streak_after_cycle", "cooldown_active_after_cycle", "paper_observation_created",
        "paper_position_created", "paper_order_request_created", "real_order_submitted",
        "private_endpoint_used", "signed_request_used", "order_endpoint_used", "cycle_blockers",
    ]
    with R60_11_CYCLES_CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in payload.get("cycle_rows", []):
            out = {k: row.get(k) for k in fields}
            out["regime_ema_stack_warning_codes"] = "|".join(row.get("regime_ema_stack_warning_codes", []))
            out["cycle_blockers"] = "|".join(row.get("cycle_blockers", []))
            writer.writerow(out)

    hist_exists = R60_11_HISTORY_CSV_PATH.exists()
    with R60_11_HISTORY_CSV_PATH.open("a", encoding="utf-8", newline="") as f:
        fields = [
            "timestamp_utc", "symbol", "configured_cycles", "successful_observation_cycle_count",
            "allocation_usd", "final_unrealized_pnl_usd", "final_unrealized_return_percent",
            "max_unrealized_pnl_usd", "min_unrealized_pnl_usd", "drawdown_from_hwm_usd",
            "persistent_loss_streak", "persistent_cooldown_active", "r60_11_passed",
        ]
        writer = csv.DictWriter(f, fieldnames=fields)
        if not hist_exists:
            writer.writeheader()
        writer.writerow({
            "timestamp_utc": payload.get("timestamp_utc"),
            "symbol": payload.get("symbol"),
            "configured_cycles": payload.get("configured_cycles"),
            "successful_observation_cycle_count": payload.get("successful_observation_cycle_count"),
            "allocation_usd": payload.get("allocation_usd"),
            "final_unrealized_pnl_usd": payload.get("final_unrealized_pnl_usd"),
            "final_unrealized_return_percent": payload.get("final_unrealized_return_percent"),
            "max_unrealized_pnl_usd": payload.get("max_unrealized_pnl_usd"),
            "min_unrealized_pnl_usd": payload.get("min_unrealized_pnl_usd"),
            "drawdown_from_hwm_usd": payload.get("drawdown_from_hwm_usd"),
            "persistent_loss_streak": payload.get("persistent_loss_streak"),
            "persistent_cooldown_active": payload.get("persistent_cooldown_active"),
            "r60_11_passed": payload.get("r60_11_passed"),
        })


def run_observation(
    symbol: str = DEFAULT_SYMBOL,
    cycles: int = DEFAULT_CYCLES,
    sleep_seconds: int = DEFAULT_SLEEP_SECONDS,
    allow_public_network: bool = False,
    enable_legacy_dashboard: bool = False,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, object]:
    payload = build_observation(symbol, cycles, sleep_seconds, allow_public_network, enable_legacy_dashboard, progress)
    write_outputs(payload)
    if progress:
        print(f"r60.11 status={payload['observation_status']}")
        print(f"r60.11 symbol={payload['symbol']} cycles={payload['successful_observation_cycle_count']}/{payload['configured_cycles']} final_pnl_usd={payload['final_unrealized_pnl_usd']}")
        print(f"r60.11 legacy_dashboard_enabled={payload['legacy_dashboard_enabled']} path={payload['legacy_dashboard_path']}")
        print(f"r60.11 next_step_allowed={payload['next_step_allowed']}")
    return payload


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--progress", action="store_true")
    p.add_argument("--allow-public-network", action="store_true")
    p.add_argument("--enable-legacy-dashboard", action="store_true")
    p.add_argument("--symbol", default=DEFAULT_SYMBOL)
    p.add_argument("--cycles", type=int, default=DEFAULT_CYCLES)
    p.add_argument("--sleep-seconds", type=int, default=DEFAULT_SLEEP_SECONDS)
    args = p.parse_args(argv)

    payload = run_observation(
        symbol=args.symbol,
        cycles=args.cycles,
        sleep_seconds=args.sleep_seconds,
        allow_public_network=args.allow_public_network,
        enable_legacy_dashboard=args.enable_legacy_dashboard,
        overwrite=args.overwrite,
        progress=args.progress,
    )
    for key in [
        "observation_status",
        "observation_decision",
        "version",
        "source_r60_10_loaded",
        "source_r60_10_passed",
        "source_r60_9_loaded",
        "source_r60_9_passed",
        "symbol",
        "configured_observation_hours",
        "configured_cycles",
        "successful_observation_cycle_count",
        "partial_observation_cycle_count",
        "allocation_usd",
        "risk_heat_usd",
        "entry_reference_price",
        "final_public_price",
        "final_unrealized_pnl_usd",
        "final_unrealized_return_percent",
        "max_unrealized_pnl_usd",
        "min_unrealized_pnl_usd",
        "drawdown_from_hwm_usd",
        "latest_true_natr15_percent",
        "latest_taker_buy_ratio_5m_time_window",
        "latest_depth20_imbalance",
        "latest_depth50_imbalance",
        "persistent_state_enabled",
        "persistent_loss_streak",
        "persistent_cooldown_active",
        "legacy_dashboard_enabled",
        "legacy_dashboard_path",
        "paper_position_created",
        "paper_order_request_created",
        "real_order_submitted",
        "runner_execution_started",
        "paper_runtime_started",
        "private_endpoint_used",
        "signed_request_used",
        "order_endpoint_used",
        "live_trading",
        "network_used",
        "r60_11_passed",
        "next_step_allowed",
        "blocker_summary",
    ]:
        print(f"{key}={payload[key]}")
    return 0 if payload.get("r60_11_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
