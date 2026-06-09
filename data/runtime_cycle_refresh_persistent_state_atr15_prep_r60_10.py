
from __future__ import annotations

"""
r60.10 — Runtime Cycle Refresh + Persistent State + True ATR15m Prep

Public Paper Only / No Real Orders

Purpose:
- Prepare the runner for longer public-paper observation after r60.9 smoke success.
- Refresh public market data per cycle instead of relying on stale r60.1 artifacts.
- Add persistent paper observation state for loss/cooldown tracking across restarts.
- Fetch true 15m klines and compute true ATR15m/NATR15m.
- Fetch aggTrades over a time window for 5m taker pressure, not fixed trade count.
- Compare order book depth 20 vs 50 for imbalance stability.
- Add EMA-stack regime warning from true indicator artifacts.
- No private endpoints, no signed requests, no account/order endpoints, no API keys, no real orders.
- This step is prep/diagnostic; it does not open or close positions.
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

VERSION = "0.45.7.60-r60.10"
STEP_NAME = "Runtime Cycle Refresh + Persistent State + True ATR15m Prep"

R60_ROOT = Path("memory/institutional_runner_v2")
R60_9_SMOKE_PATH = R60_ROOT / "r60_9_controlled_runtime_smoke_5_public_cycles_latest.json"
R60_8_R1_TRUE_INDICATORS_PATH = R60_ROOT / "r60_8_r1_true_indicator_snapshot_latest.json"

RUNTIME_STATE_PATH = R60_ROOT / "r60_10_persistent_runtime_state.json"
RUNTIME_REFRESH_JSON_PATH = R60_ROOT / "r60_10_runtime_cycle_refresh_prep_latest.json"
RUNTIME_REFRESH_CYCLES_CSV_PATH = R60_ROOT / "r60_10_runtime_cycle_refresh_prep_cycles.csv"
RUNTIME_REFRESH_HISTORY_CSV_PATH = R60_ROOT / "r60_10_runtime_cycle_refresh_prep_history.csv"
DASHBOARD_STATUS_PATH = R60_ROOT / "r60_10_latest_runtime_status_prep.json"
SOURCE_OF_TRUTH_PATH = R60_ROOT / "r60_10_source_of_truth.json"

BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"

DEFAULT_SYMBOL = "BTCUSDT"
DEFAULT_CYCLES = 3
DEFAULT_SLEEP_SECONDS = 60
MAX_CYCLES = 5
ATR15_INTERVAL = "15m"
ATR15_LIMIT = 80
AGG_TRADE_WINDOW_MS = 5 * 60 * 1000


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
    # Binance aggTrades: m=True means buyer is maker -> sell/taker sell.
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
        "persistent_state_enabled": True,
    }


def load_or_init_state() -> Dict[str, object]:
    state = _read_json(RUNTIME_STATE_PATH)
    if not state:
        state = default_state()
    state["updated_utc"] = utc_now()
    state["persistent_state_enabled"] = True
    return state


def update_state_with_simulated_observation(state: Dict[str, object], cycle_id: str, final_pnl_usd: float | None = None) -> Dict[str, object]:
    # r60.10 does not close trades. This only proves persistent state schema survives restart.
    state["last_cycle_id"] = cycle_id
    state["updated_utc"] = utc_now()
    state["cooldown_active"] = bool(state.get("loss_streak", 0) >= 4)
    if state["cooldown_active"]:
        state["cooldown_reason"] = "LOSS_STREAK_GE_4"
    return state


def fetch_cycle_snapshot(symbol: str, cycle_index: int, allow_public_network: bool) -> Dict[str, object]:
    if not allow_public_network:
        return {
            "cycle_index": cycle_index,
            "cycle_status": "HELD_PUBLIC_NETWORK_NOT_ALLOWED",
            "symbol": symbol,
            "cycle_blockers": ["PUBLIC_NETWORK_NOT_ALLOWED"],
        }

    cycle_blockers: List[str] = []
    price = None
    atr15_abs = 0.0
    natr15_percent = 0.0
    close15 = 0.0
    depth20_imbalance = 0.0
    depth50_imbalance = 0.0
    depth_imbalance_delta = 0.0
    taker_buy_ratio_5m = 0.0
    taker_buy_count = 0
    taker_sell_count = 0

    try:
        ticker = public_get("/api/v3/ticker/price", {"symbol": symbol})
        price = float(ticker["price"])
    except Exception as exc:
        cycle_blockers.append(f"PRICE_FETCH_FAILED:{exc}")

    try:
        klines15 = public_get("/api/v3/klines", {"symbol": symbol, "interval": ATR15_INTERVAL, "limit": ATR15_LIMIT})
        atr15_abs, natr15_percent, close15 = simple_atr_from_klines(klines15)
    except Exception as exc:
        cycle_blockers.append(f"TRUE_ATR15_FETCH_OR_COMPUTE_FAILED:{exc}")

    try:
        depth20 = public_get("/api/v3/depth", {"symbol": symbol, "limit": 20})
        depth50 = public_get("/api/v3/depth", {"symbol": symbol, "limit": 50})
        depth20_imbalance = orderbook_imbalance(depth20)
        depth50_imbalance = orderbook_imbalance(depth50)
        depth_imbalance_delta = round(depth50_imbalance - depth20_imbalance, 8)
    except Exception as exc:
        cycle_blockers.append(f"DEPTH_20_50_FETCH_FAILED:{exc}")

    try:
        end_ms = epoch_ms()
        start_ms = end_ms - AGG_TRADE_WINDOW_MS
        trades = public_get("/api/v3/aggTrades", {"symbol": symbol, "startTime": start_ms, "endTime": end_ms, "limit": 1000})
        taker_buy_ratio_5m, taker_buy_count, taker_sell_count = taker_ratio_from_aggtrades(trades)
    except Exception as exc:
        cycle_blockers.append(f"AGGTRADES_5M_FETCH_FAILED:{exc}")

    return {
        "cycle_index": cycle_index,
        "cycle_timestamp_utc": utc_now(),
        "cycle_status": "RUNTIME_CYCLE_REFRESH_PREP_COMPLETED" if not cycle_blockers else "RUNTIME_CYCLE_REFRESH_PREP_PARTIAL",
        "symbol": symbol,
        "public_price": price,
        "true_atr15_abs": atr15_abs,
        "true_natr15_percent": natr15_percent,
        "atr15_close_reference": close15,
        "depth20_imbalance": depth20_imbalance,
        "depth50_imbalance": depth50_imbalance,
        "depth_imbalance_delta_50_minus_20": depth_imbalance_delta,
        "aggtrades_window_ms": AGG_TRADE_WINDOW_MS,
        "taker_buy_ratio_5m_time_window": taker_buy_ratio_5m,
        "taker_buy_count_5m": taker_buy_count,
        "taker_sell_count_5m": taker_sell_count,
        "paper_position_created": False,
        "paper_order_request_created": False,
        "real_order_submitted": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "cycle_blockers": cycle_blockers,
    }


def build_runtime_refresh_prep(
    symbol: str,
    cycles: int,
    sleep_seconds: int,
    allow_public_network: bool,
    progress: bool = False,
) -> Dict[str, object]:
    r60_9 = _read_json(R60_9_SMOKE_PATH)
    true_ind = _read_json(R60_8_R1_TRUE_INDICATORS_PATH)
    state = load_or_init_state()

    blockers: List[str] = []
    if not r60_9:
        blockers.append("SOURCE_R60_9_SMOKE_MISSING")
    if not r60_9.get("r60_9_passed"):
        blockers.append("SOURCE_R60_9_NOT_PASSED")
    if not true_ind:
        blockers.append("SOURCE_TRUE_INDICATORS_MISSING")
    if not true_ind.get("true_indicator_engine_passed"):
        blockers.append("SOURCE_TRUE_INDICATORS_NOT_PASSED")
    if cycles <= 0 or cycles > MAX_CYCLES:
        blockers.append("CYCLES_OUTSIDE_ALLOWED_RANGE_1_TO_5")
    if sleep_seconds < 0:
        blockers.append("SLEEP_SECONDS_INVALID")
    if not allow_public_network:
        blockers.append("PUBLIC_NETWORK_PERMISSION_REQUIRED")

    cycle_rows: List[Dict[str, object]] = []
    if not blockers:
        for idx in range(1, cycles + 1):
            cycle = fetch_cycle_snapshot(symbol=symbol, cycle_index=idx, allow_public_network=allow_public_network)
            cycle.update(ema_stack_warning(symbol, true_ind))
            cycle_id = f"r60.10-{symbol}-{idx}-{int(time.time())}"
            state = update_state_with_simulated_observation(state, cycle_id=cycle_id)
            cycle["persistent_state_updated"] = True
            cycle["loss_streak_after_cycle"] = state.get("loss_streak", 0)
            cycle["cooldown_active_after_cycle"] = state.get("cooldown_active", False)
            cycle_rows.append(cycle)
            if progress:
                print(
                    f"r60.10 cycle={idx}/{cycles} symbol={symbol} price={cycle.get('public_price')} "
                    f"natr15={cycle.get('true_natr15_percent')} taker5m={cycle.get('taker_buy_ratio_5m_time_window')} "
                    f"depth20={cycle.get('depth20_imbalance')} depth50={cycle.get('depth50_imbalance')} blockers={cycle.get('cycle_blockers')}",
                    flush=True,
                )
            if idx < cycles and sleep_seconds > 0:
                time.sleep(sleep_seconds)

    _write_json(RUNTIME_STATE_PATH, state)

    successful = sum(1 for r in cycle_rows if r.get("cycle_status") == "RUNTIME_CYCLE_REFRESH_PREP_COMPLETED")
    partial = sum(1 for r in cycle_rows if r.get("cycle_status") == "RUNTIME_CYCLE_REFRESH_PREP_PARTIAL")
    if not blockers and successful == 0:
        blockers.append("NO_SUCCESSFUL_REFRESH_CYCLES")
    if not blockers and partial > 0:
        blockers.append("ONE_OR_MORE_REFRESH_CYCLES_PARTIAL")

    latest_cycle = cycle_rows[-1] if cycle_rows else {}
    payload = {
        "step_name": STEP_NAME,
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "runtime_refresh_status": "RUNTIME_CYCLE_REFRESH_PERSISTENT_STATE_ATR15_PREP_COMPLETED" if not blockers else "RUNTIME_CYCLE_REFRESH_PERSISTENT_STATE_ATR15_PREP_HELD",
        "runtime_refresh_decision": "READY_FOR_R60_11_1H_CONTROLLED_PUBLIC_PAPER_OBSERVATION_NO_REAL_ORDERS" if not blockers else "HELD_FOR_REFRESH_PREP_REPAIR",
        "source_r60_9_smoke_loaded": bool(r60_9),
        "source_r60_9_passed": bool(r60_9.get("r60_9_passed")),
        "source_true_indicators_loaded": bool(true_ind),
        "source_true_indicators_passed": bool(true_ind.get("true_indicator_engine_passed")),
        "symbol": symbol,
        "configured_cycles": cycles,
        "successful_refresh_cycle_count": successful,
        "partial_refresh_cycle_count": partial,
        "cycle_rows": cycle_rows,
        "persistent_state_path": str(RUNTIME_STATE_PATH),
        "persistent_state_enabled": True,
        "persistent_loss_streak": state.get("loss_streak", 0),
        "persistent_cooldown_active": state.get("cooldown_active", False),
        "latest_true_natr15_percent": latest_cycle.get("true_natr15_percent"),
        "latest_depth20_imbalance": latest_cycle.get("depth20_imbalance"),
        "latest_depth50_imbalance": latest_cycle.get("depth50_imbalance"),
        "latest_depth_imbalance_delta_50_minus_20": latest_cycle.get("depth_imbalance_delta_50_minus_20"),
        "latest_taker_buy_ratio_5m_time_window": latest_cycle.get("taker_buy_ratio_5m_time_window"),
        "latest_regime_ema_stack_warning": latest_cycle.get("regime_ema_stack_warning"),
        "latest_regime_ema_stack_warning_codes": latest_cycle.get("regime_ema_stack_warning_codes", []),
        "true_atr15_ready": bool(latest_cycle.get("true_natr15_percent")),
        "aggtrades_5m_taker_window_ready": bool(latest_cycle.get("taker_buy_count_5m") is not None and latest_cycle.get("taker_sell_count_5m") is not None),
        "depth20_depth50_comparison_ready": bool(latest_cycle.get("depth50_imbalance") is not None),
        "regime_ema_stack_warning_ready": bool(latest_cycle.get("ema_stack_source_available")),
        "paper_observation_only": True,
        "paper_position_created": False,
        "paper_order_request_created": False,
        "real_order_submitted": False,
        "next_step_allowed": "r60.11_1H_CONTROLLED_PUBLIC_PAPER_OBSERVATION_NO_REAL_ORDERS",
        "blocker_summary": blockers,
        "r60_10_passed": len(blockers) == 0,
        **governance_locks(network_used=bool(cycle_rows), runner_execution_started=bool(cycle_rows), paper_runtime_started=bool(cycle_rows)),
    }
    payload["position_opening_enabled"] = False
    return payload


def dashboard_payload(payload: Dict[str, object]) -> Dict[str, object]:
    return {
        "version": VERSION,
        "mode": "R60_RUNTIME_CYCLE_REFRESH_PREP_PUBLIC_PAPER_ONLY",
        "runtime_refresh_status": payload.get("runtime_refresh_status"),
        "runtime_refresh_decision": payload.get("runtime_refresh_decision"),
        "symbol": payload.get("symbol"),
        "configured_cycles": payload.get("configured_cycles"),
        "successful_refresh_cycle_count": payload.get("successful_refresh_cycle_count"),
        "latest_true_natr15_percent": payload.get("latest_true_natr15_percent"),
        "latest_depth20_imbalance": payload.get("latest_depth20_imbalance"),
        "latest_depth50_imbalance": payload.get("latest_depth50_imbalance"),
        "latest_taker_buy_ratio_5m_time_window": payload.get("latest_taker_buy_ratio_5m_time_window"),
        "persistent_loss_streak": payload.get("persistent_loss_streak"),
        "persistent_cooldown_active": payload.get("persistent_cooldown_active"),
        "paper_position_created": False,
        "paper_order_request_created": False,
        "real_order_submitted": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "live_trading": False,
        "network_used": payload.get("network_used"),
        "r60_10_passed": payload.get("r60_10_passed"),
        "blocker_summary": payload.get("blocker_summary", []),
    }


def write_outputs(payload: Dict[str, object]) -> None:
    R60_ROOT.mkdir(parents=True, exist_ok=True)
    _write_json(RUNTIME_REFRESH_JSON_PATH, payload)
    _write_json(DASHBOARD_STATUS_PATH, dashboard_payload(payload))
    _write_json(SOURCE_OF_TRUTH_PATH, {
        "step_name": "r60.10 Source of Truth",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "official_runtime_family": "r60_institutional_runner_v2",
        "official_runtime_status": "RUNTIME_CYCLE_REFRESH_PERSISTENT_STATE_TRUE_ATR15_PREP_ONLY",
        "runtime_refresh_path": str(RUNTIME_REFRESH_JSON_PATH),
        "runtime_refresh_cycles_csv_path": str(RUNTIME_REFRESH_CYCLES_CSV_PATH),
        "runtime_state_path": str(RUNTIME_STATE_PATH),
        "dashboard_status_path": str(DASHBOARD_STATUS_PATH),
        "source_r60_9_smoke_path": str(R60_9_SMOKE_PATH),
        "next_implementation_step": "r60.11 1H Controlled Public Paper Observation / No Real Orders",
        "true_atr15_ready": payload.get("true_atr15_ready"),
        "aggtrades_5m_taker_window_ready": payload.get("aggtrades_5m_taker_window_ready"),
        "depth20_depth50_comparison_ready": payload.get("depth20_depth50_comparison_ready"),
        "persistent_state_enabled": payload.get("persistent_state_enabled"),
        "r60_10_passed": payload.get("r60_10_passed"),
        **governance_locks(network_used=payload.get("network_used"), runner_execution_started=payload.get("runner_execution_started"), paper_runtime_started=payload.get("paper_runtime_started")),
    })

    fields = [
        "cycle_index", "cycle_timestamp_utc", "cycle_status", "symbol", "public_price",
        "true_atr15_abs", "true_natr15_percent", "atr15_close_reference",
        "depth20_imbalance", "depth50_imbalance", "depth_imbalance_delta_50_minus_20",
        "aggtrades_window_ms", "taker_buy_ratio_5m_time_window", "taker_buy_count_5m", "taker_sell_count_5m",
        "ema_stack_source_available", "ema_9_gt_21", "ema_21_gt_50", "macd_hist",
        "regime_ema_stack_warning", "regime_ema_stack_warning_codes",
        "persistent_state_updated", "loss_streak_after_cycle", "cooldown_active_after_cycle",
        "paper_position_created", "paper_order_request_created", "real_order_submitted",
        "private_endpoint_used", "signed_request_used", "order_endpoint_used", "cycle_blockers",
    ]
    with RUNTIME_REFRESH_CYCLES_CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in payload.get("cycle_rows", []):
            out = {k: row.get(k) for k in fields}
            out["regime_ema_stack_warning_codes"] = "|".join(row.get("regime_ema_stack_warning_codes", []))
            out["cycle_blockers"] = "|".join(row.get("cycle_blockers", []))
            writer.writerow(out)

    hist_exists = RUNTIME_REFRESH_HISTORY_CSV_PATH.exists()
    with RUNTIME_REFRESH_HISTORY_CSV_PATH.open("a", encoding="utf-8", newline="") as f:
        fields = [
            "timestamp_utc", "symbol", "configured_cycles", "successful_refresh_cycle_count",
            "latest_true_natr15_percent", "latest_taker_buy_ratio_5m_time_window",
            "latest_depth20_imbalance", "latest_depth50_imbalance",
            "persistent_loss_streak", "persistent_cooldown_active", "r60_10_passed",
        ]
        writer = csv.DictWriter(f, fieldnames=fields)
        if not hist_exists:
            writer.writeheader()
        writer.writerow({
            "timestamp_utc": payload.get("timestamp_utc"),
            "symbol": payload.get("symbol"),
            "configured_cycles": payload.get("configured_cycles"),
            "successful_refresh_cycle_count": payload.get("successful_refresh_cycle_count"),
            "latest_true_natr15_percent": payload.get("latest_true_natr15_percent"),
            "latest_taker_buy_ratio_5m_time_window": payload.get("latest_taker_buy_ratio_5m_time_window"),
            "latest_depth20_imbalance": payload.get("latest_depth20_imbalance"),
            "latest_depth50_imbalance": payload.get("latest_depth50_imbalance"),
            "persistent_loss_streak": payload.get("persistent_loss_streak"),
            "persistent_cooldown_active": payload.get("persistent_cooldown_active"),
            "r60_10_passed": payload.get("r60_10_passed"),
        })


def run_runtime_refresh_prep(
    symbol: str = DEFAULT_SYMBOL,
    cycles: int = DEFAULT_CYCLES,
    sleep_seconds: int = DEFAULT_SLEEP_SECONDS,
    allow_public_network: bool = False,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, object]:
    payload = build_runtime_refresh_prep(
        symbol=symbol,
        cycles=cycles,
        sleep_seconds=sleep_seconds,
        allow_public_network=allow_public_network,
        progress=progress,
    )
    write_outputs(payload)
    if progress:
        print(f"r60.10 status={payload['runtime_refresh_status']}")
        print(f"r60.10 symbol={payload['symbol']} successful_cycles={payload['successful_refresh_cycle_count']} natr15={payload['latest_true_natr15_percent']}")
        print(f"r60.10 persistent_loss_streak={payload['persistent_loss_streak']} cooldown={payload['persistent_cooldown_active']}")
        print(f"r60.10 next_step_allowed={payload['next_step_allowed']}")
    return payload


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--progress", action="store_true")
    p.add_argument("--allow-public-network", action="store_true")
    p.add_argument("--symbol", default=DEFAULT_SYMBOL)
    p.add_argument("--cycles", type=int, default=DEFAULT_CYCLES)
    p.add_argument("--sleep-seconds", type=int, default=DEFAULT_SLEEP_SECONDS)
    args = p.parse_args(argv)

    payload = run_runtime_refresh_prep(
        symbol=args.symbol,
        cycles=args.cycles,
        sleep_seconds=args.sleep_seconds,
        allow_public_network=args.allow_public_network,
        overwrite=args.overwrite,
        progress=args.progress,
    )
    for key in [
        "runtime_refresh_status",
        "runtime_refresh_decision",
        "version",
        "source_r60_9_smoke_loaded",
        "source_r60_9_passed",
        "source_true_indicators_loaded",
        "source_true_indicators_passed",
        "symbol",
        "configured_cycles",
        "successful_refresh_cycle_count",
        "partial_refresh_cycle_count",
        "persistent_state_enabled",
        "persistent_loss_streak",
        "persistent_cooldown_active",
        "latest_true_natr15_percent",
        "latest_depth20_imbalance",
        "latest_depth50_imbalance",
        "latest_depth_imbalance_delta_50_minus_20",
        "latest_taker_buy_ratio_5m_time_window",
        "latest_regime_ema_stack_warning",
        "true_atr15_ready",
        "aggtrades_5m_taker_window_ready",
        "depth20_depth50_comparison_ready",
        "regime_ema_stack_warning_ready",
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
        "r60_10_passed",
        "next_step_allowed",
        "blocker_summary",
    ]:
        print(f"{key}={payload[key]}")
    return 0 if payload.get("r60_10_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
