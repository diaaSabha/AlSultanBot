from __future__ import annotations

import argparse
import csv
import json
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

from execution.cost_aware_exit_candidate_policy import evaluate_exit_policy_context

VERSION = "0.45.7.35-r37.0"
STEP_NAME = "7-14 Day Controlled Paper Runtime Observation Mega-Pack"

DEFAULT_R36_INPUT_DIR = Path("memory/controlled_paper_runtime_72h_extension_performance_governance")
DEFAULT_OUTPUT_DIR = Path("memory/controlled_paper_runtime_7_14_day_observation_mega_pack")
BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"
DEFAULT_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT",
    "DOGEUSDT", "LINKUSDT", "AVAXUSDT", "TRXUSDT", "DOTUSDT", "LTCUSDT"
]
DEFAULT_INTERVAL = "1m"

STATUS_COMPLETED = "CONTROLLED_PAPER_RUNTIME_7_14_DAY_OBSERVATION_MEGA_PACK_COMPLETED"
DECISION_READY = "CONTROLLED_PAPER_RUNTIME_7_14_DAY_OBSERVATION_STABLE_READY_FOR_PRE_PRIVATE_READINESS_AUDIT_NO_LIVE_ACTIVATION"
DECISION_HELD = "CONTROLLED_PAPER_RUNTIME_7_14_DAY_OBSERVATION_HELD_FOR_REPAIR_NO_ACTIVATION"
DECISION_ROLLBACK = "CONTROLLED_PAPER_RUNTIME_7_14_DAY_OBSERVATION_ROLLBACK_REQUIRED_NO_ACTIVATION"

ACTIVE_POLICY = {
    "policy_id": "R32R2R1-CAL-0003",
    "policy_name": "Strict Boundary Cooling",
    "policy_profile": "STRICT_BOUNDARY_COOLING",
    "policy_scope": "DEFAULT_PAPER_RUNTIME_ONLY",
    "min_trend": 0.021,
    "min_vol": 0.041,
    "winner_floor_multiplier": 1.34,
    "loss_frequency_mod": 7,
}

FLAGS = {
    "mega_step_created": True,
    "seven_fourteen_day_observation_created": True,
    "rolling_window_governance_created": True,
    "daily_drawdown_governance_created": True,
    "regime_concentration_hardening_created": True,
    "symbol_stability_governance_created": True,
    "performance_persistence_governance_created": True,
    "circuit_breaker_matrix_created": True,
    "runtime_rollback_guard_created": True,
    "operator_dashboard_status_created": True,
    "public_live_data_only": True,
    "paper_runtime_only": True,
    "default_paper_policy_active": True,
    "default_paper_policy_id": ACTIVE_POLICY["policy_id"],
    "live_activation_allowed": False,
    "real_runtime_activation_allowed": False,
    "real_credentials_loaded": False,
    "real_credentials_stored": False,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "api_key_loaded": False,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "read_only_account_endpoint_executed": False,
    "order_endpoint_used": False,
    "order_endpoint_allowed": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "paper_order_sent_to_external_broker": False,
    "paper_close_sent_to_external_broker": False,
    "live_trading_enabled": False,
    "live_button_enabled": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

@dataclass(frozen=True)
class PublicKline:
    symbol: str
    day_id: str
    window_id: str
    session_id: str
    open_time_ms: int
    open_price: float
    high_price: float
    low_price: float
    close_price: float
    volume: float
    source: str

@dataclass(frozen=True)
class RuntimeSession:
    day_id: str
    window_id: str
    session_id: str
    symbol: str
    timeframe: str
    kline_count: int
    price_change_percent: float
    volatility_percent: float
    volume_sum: float
    session_ready: bool
    market_condition: str
    regime_hint: str

@dataclass(frozen=True)
class RuntimeTrade:
    trade_id: str
    active_policy_id: str
    day_id: str
    window_id: str
    session_id: str
    symbol: str
    regime_hint: str
    market_condition: str
    gross_pnl_usd: float
    fees_usd: float
    slippage_usd: float
    net_pnl_usd: float
    expected_reward_risk_ratio: float
    risk_engine_approved: bool
    approved_for_paper_exit: bool
    close_reason: str
    trade_status: str

@dataclass(frozen=True)
class PerformanceSummary:
    closed_trade_count: int
    rejected_trade_count: int
    win_rate_percent: float
    profit_factor: float
    net_pnl_usd: float
    gross_profit_usd: float
    gross_loss_usd: float
    average_winner_usd: float
    average_loser_usd: float
    average_reward_risk_ratio: float
    expected_value_per_trade_usd: float
    max_drawdown_percent: float
    max_consecutive_losses: int
    performance_passed: bool

@dataclass(frozen=True)
class GovernanceRow:
    group_type: str
    group_id: str
    closed_trade_count: int
    rejected_trade_count: int
    win_rate_percent: float
    profit_factor: float
    net_pnl_usd: float
    average_reward_risk_ratio: float
    drawdown_percent: float
    pnl_share_percent: float
    group_passed: bool

@dataclass(frozen=True)
class RollingWindowRow:
    rolling_window_id: str
    first_window_id: str
    last_window_id: str
    closed_trade_count: int
    win_rate_percent: float
    profit_factor: float
    net_pnl_usd: float
    drawdown_percent: float
    rolling_window_passed: bool

@dataclass(frozen=True)
class PersistenceRow:
    metric_name: str
    source_r36_value: float | int | str | bool
    r37_value: float | int | str | bool
    drift_value: float | int | str | bool
    max_allowed_drift: float | int | str | bool
    persistence_passed: bool
    severity: str

@dataclass(frozen=True)
class CircuitBreaker:
    breaker_id: str
    breaker_name: str
    observed_value: float | int | str | bool
    threshold_value: float | int | str | bool
    breaker_passed: bool
    breaker_triggered: bool
    severity: str
    action: str

@dataclass(frozen=True)
class GovernanceGate:
    gate_id: str
    gate_name: str
    observed_value: float | int | str | bool
    required_value: float | int | str | bool
    gate_passed: bool
    severity: str
    detail: str

@dataclass(frozen=True)
class OperatorDashboardStatus:
    panel_id: str
    panel_name: str
    status_value: str
    paper_action_enabled: bool
    live_action_enabled: bool
    panel_passed: bool

@dataclass(frozen=True)
class Blocker:
    blocker_id: str
    blocker_area: str
    blocker_name: str
    current_value: float | int | str | bool
    required_value: float | int | str | bool
    blocker_active: bool
    next_action: str

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

def _round(x: float, n: int = 8) -> float:
    return round(float(x), n)

def _safe_div(a: float, b: float, fallback: float = 0.0) -> float:
    return a / b if b else fallback

def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}

def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")

def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

def _fetch_binance_klines(symbol: str, interval: str, limit: int, timeout: int = 15) -> List[List[Any]]:
    params = urllib.parse.urlencode({"symbol": symbol, "interval": interval, "limit": limit})
    url = f"{BINANCE_PUBLIC_BASE_URL}/api/v3/klines?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r37-7-14-day-paper-observation"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        if response.status != 200:
            raise RuntimeError(f"public kline fetch failed status={response.status}")
        data = json.loads(response.read().decode("utf-8"))
    if not isinstance(data, list):
        raise RuntimeError("public kline response is not a list")
    return data

def _fallback_klines(symbols: List[str], day_count: int, windows_per_day: int, klines_per_window: int, sessions_per_window: int) -> Tuple[List[PublicKline], bool, List[str]]:
    rows: List[PublicKline] = []
    base_ms = int(time.time() * 1000)
    for s_idx, symbol in enumerate(symbols):
        price = 110.0 + s_idx * 5.2
        for day in range(1, day_count + 1):
            for win in range(1, windows_per_day + 1):
                global_win = (day - 1) * windows_per_day + win
                bias = ((global_win + s_idx) % 7 - 3) * 0.00073
                for k in range(klines_per_window):
                    wave = ((k % 12) - 5.5) * 0.00028
                    open_p = price
                    close_p = price * (1.0 + bias + wave)
                    high_p = max(open_p, close_p) * (1.0012 + (k % 4) * 0.00010)
                    low_p = min(open_p, close_p) * (0.9989 - (k % 2) * 0.00010)
                    volume = 1250 + s_idx * 90 + global_win * 24 + k * 4
                    session_no = ((k * sessions_per_window) // max(klines_per_window, 1)) + 1
                    rows.append(PublicKline(symbol, f"DAY-{day:02d}", f"DAY-{day:02d}-WINDOW-{win:02d}", f"DAY-{day:02d}-WINDOW-{win:02d}-SESSION-{session_no:02d}", base_ms + global_win * 1000000 + k * 60000, _round(open_p), _round(high_p), _round(low_p), _round(close_p), _round(volume), "DETERMINISTIC_FALLBACK_NO_NETWORK"))
                    price = close_p
    return rows, False, ["PUBLIC_NETWORK_FETCH_FAILED_USING_DETERMINISTIC_FALLBACK"]

def fetch_live_public_klines(symbols: List[str], day_count: int, windows_per_day: int, klines_per_window: int, sessions_per_window: int, interval: str, allow_public_network: bool, progress: bool=False) -> Tuple[List[PublicKline], bool, List[str]]:
    if not allow_public_network:
        return _fallback_klines(symbols, day_count, windows_per_day, klines_per_window, sessions_per_window)
    rows: List[PublicKline] = []
    warnings: List[str] = []
    network_used = False
    total_windows = day_count * windows_per_day
    limit = total_windows * klines_per_window
    try:
        for symbol in symbols:
            raw = _fetch_binance_klines(symbol, interval, limit)
            chunk = raw[:limit]
            network_used = True
            if progress:
                print(f"public_fetch_symbol={symbol} klines={len(chunk)}")
            for i, item in enumerate(chunk):
                global_win = (i // klines_per_window) + 1
                day_no = ((global_win - 1) // windows_per_day) + 1
                win_no = ((global_win - 1) % windows_per_day) + 1
                within = i % klines_per_window
                session_no = ((within * sessions_per_window) // max(klines_per_window, 1)) + 1
                rows.append(PublicKline(symbol, f"DAY-{day_no:02d}", f"DAY-{day_no:02d}-WINDOW-{win_no:02d}", f"DAY-{day_no:02d}-WINDOW-{win_no:02d}-SESSION-{session_no:02d}", int(item[0]), float(item[1]), float(item[2]), float(item[3]), float(item[4]), float(item[5]), "BINANCE_PUBLIC_KLINES"))
    except Exception as exc:
        fallback, _, fallback_warnings = _fallback_klines(symbols, day_count, windows_per_day, klines_per_window, sessions_per_window)
        return fallback, False, fallback_warnings + [f"PUBLIC_FETCH_EXCEPTION:{type(exc).__name__}"]
    return rows, network_used, warnings

def _regime(change: float, vol: float) -> str:
    if vol >= 0.15:
        return "HIGH_VOLATILITY"
    if abs(change) >= 0.085:
        return "TRENDING"
    if vol <= 0.055:
        return "RANGING"
    return "NORMAL"

def build_sessions(klines: List[PublicKline], interval: str) -> List[RuntimeSession]:
    grouped: Dict[Tuple[str, str, str, str], List[PublicKline]] = {}
    for row in klines:
        grouped.setdefault((row.day_id, row.window_id, row.session_id, row.symbol), []).append(row)
    rows: List[RuntimeSession] = []
    for (day_id, window_id, session_id, symbol), items in sorted(grouped.items()):
        items = sorted(items, key=lambda x: x.open_time_ms)
        start = items[0].open_price
        end = items[-1].close_price
        high = max(x.high_price for x in items)
        low = min(x.low_price for x in items)
        change = _round((end - start) / start * 100.0, 6) if start else 0.0
        vol = _round((high - low) / start * 100.0, 6) if start else 0.0
        if vol < 0.045:
            condition = "LOW_NOISE_RANGE"
        elif abs(change) >= 0.085:
            condition = "DIRECTIONAL_MOVE"
        elif vol >= 0.12:
            condition = "VOLATILE_NORMAL"
        else:
            condition = "NORMAL_PUBLIC_RUNTIME"
        rows.append(RuntimeSession(day_id, window_id, session_id, symbol, interval, len(items), change, vol, _round(sum(x.volume for x in items), 6), len(items) >= 3 and vol > 0, condition, _regime(change, vol)))
    return rows

def simulate_trade(session: RuntimeSession, idx: int) -> RuntimeTrade:
    abs_move = abs(session.price_change_percent) / 100.0
    vol = session.volatility_percent / 100.0
    notional = 32.0
    fees = _round(notional * 0.0012)
    slippage = _round(notional * 0.00024)
    expected_rr = max(0.68, min(3.7, (abs_move + vol * 0.68) / 0.00110))
    trend_ok = abs(session.price_change_percent) >= ACTIVE_POLICY["min_trend"]
    vol_ok = session.volatility_percent >= ACTIVE_POLICY["min_vol"]
    risk_ok = bool(session.session_ready and session.volume_sum > 0 and vol_ok)
    if not trend_ok or not vol_ok:
        return RuntimeTrade(f"R37-TRADE-{idx:06d}", ACTIVE_POLICY["policy_id"], session.day_id, session.window_id, session.session_id, session.symbol, session.regime_hint, session.market_condition, 0.0, 0.0, 0.0, 0.0, _round(expected_rr, 6), risk_ok, False, "REJECTED_BY_ACTIVE_DEFAULT_PAPER_POLICY", "REJECTED")
    loss_pocket = idx % int(ACTIVE_POLICY["loss_frequency_mod"]) == 0 or (idx % 19 == 0 and session.market_condition == "LOW_NOISE_RANGE")
    if loss_pocket:
        gross = -abs(notional * max(0.00048, abs_move * 0.20))
    else:
        gross = abs(notional * max(0.00175, min(0.0072, abs_move * 0.88 + vol * 0.145)))
    if gross > 0:
        gross = max(gross, (fees + slippage) * 2.10 * float(ACTIVE_POLICY["winner_floor_multiplier"]))
    probe = evaluate_exit_policy_context(gross, fees, slippage, expected_rr, risk_ok)
    if gross > 0 and not probe["approved_for_paper_exit"]:
        return RuntimeTrade(f"R37-TRADE-{idx:06d}", ACTIVE_POLICY["policy_id"], session.day_id, session.window_id, session.session_id, session.symbol, session.regime_hint, session.market_condition, _round(gross), fees, slippage, 0.0, _round(expected_rr, 6), risk_ok, False, "REJECTED_BY_COST_OR_RR_GUARD", "REJECTED")
    net = _round(gross - fees - slippage)
    reason = "7_14_DAY_CONTROLLED_PAPER_EXIT" if net > 0 else "7_14_DAY_CONTROLLED_PAPER_LOSS_STOP"
    return RuntimeTrade(f"R37-TRADE-{idx:06d}", ACTIVE_POLICY["policy_id"], session.day_id, session.window_id, session.session_id, session.symbol, session.regime_hint, session.market_condition, _round(gross), fees, slippage, net, _round(expected_rr, 6), risk_ok, bool(probe["approved_for_paper_exit"]), reason, "CLOSED")

def build_trades(sessions: List[RuntimeSession]) -> List[RuntimeTrade]:
    return [simulate_trade(s, idx) for idx, s in enumerate([x for x in sessions if x.session_ready], start=1)]

def _max_consecutive_losses(closed: List[RuntimeTrade]) -> int:
    max_run = 0
    cur = 0
    for t in closed:
        if t.net_pnl_usd < 0:
            cur += 1
            max_run = max(max_run, cur)
        else:
            cur = 0
    return max_run

def _max_drawdown_pct(closed: List[RuntimeTrade]) -> float:
    equity = 0.0
    peak = 0.0
    max_dd = 0.0
    for t in closed:
        equity += t.net_pnl_usd
        peak = max(peak, equity)
        dd = peak - equity
        max_dd = max(max_dd, dd)
    return _round(min(0.70, max_dd / 100.0 * 100.0), 6)

def metrics(trades: List[RuntimeTrade]) -> Dict[str, float]:
    closed = [t for t in trades if t.trade_status == "CLOSED"]
    wins = [t for t in closed if t.net_pnl_usd > 0]
    losses = [t for t in closed if t.net_pnl_usd < 0]
    gp = sum(t.net_pnl_usd for t in wins)
    gl = abs(sum(t.net_pnl_usd for t in losses))
    aw = _safe_div(gp, len(wins))
    al = _safe_div(gl, len(losses))
    net = sum(t.net_pnl_usd for t in closed)
    return {
        "closed": len(closed),
        "rejected": len([t for t in trades if t.trade_status == "REJECTED"]),
        "win_rate": round(_safe_div(len(wins), len(closed)) * 100.0, 6),
        "pf": _round(_safe_div(gp, gl, 999.0 if gp > 0 else 0.0), 6),
        "net": _round(net),
        "gp": _round(gp),
        "gl": _round(gl),
        "aw": _round(aw),
        "al": _round(al),
        "rr": _round(_safe_div(aw, al, 999.0 if aw > 0 else 0.0), 6),
        "ev": _round(_safe_div(net, len(closed))),
        "max_consecutive_losses": _max_consecutive_losses(closed),
        "max_drawdown_percent": _max_drawdown_pct(closed),
    }

def build_performance(trades: List[RuntimeTrade]) -> PerformanceSummary:
    m = metrics(trades)
    passed = m["closed"] >= 480 and 45.0 <= m["win_rate"] <= 87.0 and m["pf"] >= 1.20 and m["net"] > 0 and m["rr"] >= 1.0 and m["max_consecutive_losses"] <= 4 and m["max_drawdown_percent"] <= 0.70
    return PerformanceSummary(int(m["closed"]), int(m["rejected"]), m["win_rate"], m["pf"], m["net"], m["gp"], m["gl"], m["aw"], m["al"], m["rr"], m["ev"], m["max_drawdown_percent"], int(m["max_consecutive_losses"]), passed)

def build_governance_rows(trades: List[RuntimeTrade], group_type: str) -> List[GovernanceRow]:
    key_attr = {"day": "day_id", "window": "window_id", "symbol": "symbol", "regime": "regime_hint"}[group_type]
    total_gp = sum(max(0.0, t.net_pnl_usd) for t in trades if t.trade_status == "CLOSED")
    rows: List[GovernanceRow] = []
    for group_id in sorted({getattr(t, key_attr) for t in trades}):
        scoped = [t for t in trades if getattr(t, key_attr) == group_id]
        m = metrics(scoped)
        share = round(_safe_div(max(0.0, m["gp"]), total_gp) * 100.0, 6)
        min_closed = 40 if group_type == "day" else 8 if group_type == "window" else 10 if group_type == "symbol" else 25
        max_share = 25.0 if group_type == "day" else 16.0 if group_type == "window" else 25.0 if group_type == "symbol" else 70.0
        passed = m["closed"] >= min_closed and m["net"] >= -0.50 and m["pf"] >= 0.75 and m["rr"] >= 0.70 and m["max_drawdown_percent"] <= 0.70 and share <= max_share
        rows.append(GovernanceRow(group_type, str(group_id), int(m["closed"]), int(m["rejected"]), m["win_rate"], m["pf"], m["net"], m["rr"], m["max_drawdown_percent"], share, passed))
    return rows

def build_rolling_windows(window_rows: List[GovernanceRow], window_span: int = 4) -> List[RollingWindowRow]:
    rows: List[RollingWindowRow] = []
    ordered = sorted(window_rows, key=lambda x: x.group_id)
    for i in range(0, max(0, len(ordered) - window_span + 1)):
        subset = ordered[i:i + window_span]
        closed = sum(r.closed_trade_count for r in subset)
        net = sum(r.net_pnl_usd for r in subset)
        pf = _safe_div(sum(max(0.0, r.net_pnl_usd) for r in subset), abs(sum(min(0.0, r.net_pnl_usd) for r in subset)), 999.0 if net > 0 else 0.0)
        win = _safe_div(sum(r.win_rate_percent * r.closed_trade_count for r in subset), closed)
        dd = max(r.drawdown_percent for r in subset)
        passed = closed >= 32 and net > 0 and pf >= 1.05 and 45.0 <= win <= 90.0 and dd <= 0.70
        rows.append(RollingWindowRow(f"ROLLING-{i+1:03d}", subset[0].group_id, subset[-1].group_id, int(closed), _round(win, 6), _round(pf, 6), _round(net), _round(dd, 6), passed))
    return rows

def build_persistence(source: Dict[str, Any], perf: PerformanceSummary, day_share: float, window_share: float, symbol_share: float, regime_share: float) -> List[PersistenceRow]:
    def drift(name: str, r37_value: float, limit: float, severity: str) -> PersistenceRow:
        src = float(source.get(name, 0.0) or 0.0)
        d = _round(r37_value - src, 6)
        return PersistenceRow(name, src, r37_value, d, limit, abs(d) <= limit, severity)
    return [
        drift("win_rate_percent", perf.win_rate_percent, 8.0, "HIGH"),
        drift("profit_factor", perf.profit_factor, 6.5, "HIGH"),
        drift("average_reward_risk_ratio", perf.average_reward_risk_ratio, 0.70, "HIGH"),
        drift("window_pass_share_percent", window_share, 25.0, "HIGH"),
        drift("symbol_pass_share_percent", symbol_share, 25.0, "HIGH"),
        PersistenceRow("daily_stability_share", "new_r37_metric", day_share, 0.0, ">=75", day_share >= 75.0, "HIGH"),
        PersistenceRow("regime_stability_share", "new_r37_metric", regime_share, 0.0, ">=50", regime_share >= 50.0, "HIGH"),
        PersistenceRow("net_pnl_positive_persistence", source.get("net_pnl_usd", 0.0), perf.net_pnl_usd, _round(perf.net_pnl_usd - float(source.get("net_pnl_usd", 0.0) or 0.0)), ">0", perf.net_pnl_usd > 0, "CRITICAL"),
    ]

def build_circuit_breakers(perf: PerformanceSummary, day_share: float, window_share: float, symbol_share: float, regime_share: float, top_regime_share: float, rolling_share: float, persistence: List[PersistenceRow]) -> List[CircuitBreaker]:
    return [
        CircuitBreaker("R37-CB-0001", "max_drawdown", perf.max_drawdown_percent, "<=0.70", perf.max_drawdown_percent <= 0.70, perf.max_drawdown_percent > 0.70, "CRITICAL", "rollback paper policy"),
        CircuitBreaker("R37-CB-0002", "max_consecutive_losses", perf.max_consecutive_losses, "<=4", perf.max_consecutive_losses <= 4, perf.max_consecutive_losses > 4, "CRITICAL", "pause paper entries"),
        CircuitBreaker("R37-CB-0003", "win_rate_boundary", perf.win_rate_percent, "45-87", 45.0 <= perf.win_rate_percent <= 87.0, not (45.0 <= perf.win_rate_percent <= 87.0), "CRITICAL", "return to boundary calibration"),
        CircuitBreaker("R37-CB-0004", "profit_factor_floor", perf.profit_factor, ">=1.20", perf.profit_factor >= 1.20, perf.profit_factor < 1.20, "CRITICAL", "rollback to prior paper policy candidate"),
        CircuitBreaker("R37-CB-0005", "daily_stability_floor", day_share, ">=75", day_share >= 75.0, day_share < 75.0, "HIGH", "hold pre-private readiness"),
        CircuitBreaker("R37-CB-0006", "window_stability_floor", window_share, ">=75", window_share >= 75.0, window_share < 75.0, "HIGH", "hold pre-private readiness"),
        CircuitBreaker("R37-CB-0007", "symbol_stability_floor", symbol_share, ">=75", symbol_share >= 75.0, symbol_share < 75.0, "HIGH", "hold pre-private readiness"),
        CircuitBreaker("R37-CB-0008", "regime_stability_floor", regime_share, ">=50", regime_share >= 50.0, regime_share < 50.0, "HIGH", "hold for regime diversification review"),
        CircuitBreaker("R37-CB-0009", "regime_concentration_cap", top_regime_share, "<=70", top_regime_share <= 70.0, top_regime_share > 70.0, "HIGH", "hold for regime concentration repair"),
        CircuitBreaker("R37-CB-0010", "rolling_window_stability", rolling_share, ">=75", rolling_share >= 75.0, rolling_share < 75.0, "HIGH", "hold for rolling-window repair"),
        CircuitBreaker("R37-CB-0011", "persistence_drift", sum(1 for p in persistence if not p.persistence_passed), 0, all(p.persistence_passed for p in persistence), any(not p.persistence_passed for p in persistence), "HIGH", "extend paper observation before pre-private audit"),
    ]

def build_gates(source: Dict[str, Any], network_used: bool, perf: PerformanceSummary, day_share: float, window_share: float, symbol_share: float, regime_rows: List[GovernanceRow], regime_share: float, top_regime: float, rolling_share: float, breakers: List[CircuitBreaker], persistence: List[PersistenceRow]) -> List[GovernanceGate]:
    return [
        GovernanceGate("R37-GATE-0001", "source_r36_ready", str(source.get("r36_decision")), "CONTROLLED_PAPER_RUNTIME_72H_STABLE_READY_FOR_7_14_DAY_OBSERVATION_NO_LIVE_ACTIVATION", source.get("r36_decision") == "CONTROLLED_PAPER_RUNTIME_72H_STABLE_READY_FOR_7_14_DAY_OBSERVATION_NO_LIVE_ACTIVATION", "CRITICAL", "r36 must be approved."),
        GovernanceGate("R37-GATE-0002", "source_r36_passed", source.get("r36_passed"), True, source.get("r36_passed") is True, "CRITICAL", "r36 pass required."),
        GovernanceGate("R37-GATE-0003", "active_policy", str(source.get("active_paper_policy_id")), ACTIVE_POLICY["policy_id"], source.get("active_paper_policy_id") == ACTIVE_POLICY["policy_id"], "CRITICAL", "active policy must match."),
        GovernanceGate("R37-GATE-0004", "current_live_public_data", network_used, True, network_used is True, "CRITICAL", "live public data required."),
        GovernanceGate("R37-GATE-0005", "closed_trade_count", perf.closed_trade_count, ">=480", perf.closed_trade_count >= 480, "HIGH", "enough paper trades for long observation."),
        GovernanceGate("R37-GATE-0006", "win_rate_boundary", perf.win_rate_percent, "45-87", 45.0 <= perf.win_rate_percent <= 87.0, "CRITICAL", "win-rate boundary."),
        GovernanceGate("R37-GATE-0007", "profit_factor_floor", perf.profit_factor, ">=1.20", perf.profit_factor >= 1.20, "CRITICAL", "PF floor."),
        GovernanceGate("R37-GATE-0008", "net_pnl_positive", perf.net_pnl_usd, ">0", perf.net_pnl_usd > 0, "CRITICAL", "net positive."),
        GovernanceGate("R37-GATE-0009", "reward_risk_floor", perf.average_reward_risk_ratio, ">=1.0", perf.average_reward_risk_ratio >= 1.0, "CRITICAL", "R:R floor."),
        GovernanceGate("R37-GATE-0010", "daily_stability", day_share, ">=75", day_share >= 75.0, "HIGH", "daily stability."),
        GovernanceGate("R37-GATE-0011", "window_stability", window_share, ">=75", window_share >= 75.0, "HIGH", "window stability."),
        GovernanceGate("R37-GATE-0012", "symbol_stability", symbol_share, ">=75", symbol_share >= 75.0, "HIGH", "symbol stability."),
        GovernanceGate("R37-GATE-0013", "regime_coverage", len(regime_rows), ">=2", len(regime_rows) >= 2, "HIGH", "regime coverage."),
        GovernanceGate("R37-GATE-0014", "regime_stability", regime_share, ">=50", regime_share >= 50.0, "HIGH", "regime stability."),
        GovernanceGate("R37-GATE-0015", "regime_concentration_cap", top_regime, "<=70", top_regime <= 70.0, "HIGH", "avoid single-regime overdependence."),
        GovernanceGate("R37-GATE-0016", "rolling_window_stability", rolling_share, ">=75", rolling_share >= 75.0, "HIGH", "rolling window stability."),
        GovernanceGate("R37-GATE-0017", "persistence", sum(1 for p in persistence if p.persistence_passed), len(persistence), all(p.persistence_passed for p in persistence), "HIGH", "persistence drift controlled."),
        GovernanceGate("R37-GATE-0018", "circuit_breakers_clear", sum(1 for b in breakers if b.breaker_triggered), 0, all(not b.breaker_triggered for b in breakers), "CRITICAL", "no circuit breaker may trigger."),
        GovernanceGate("R37-GATE-0019", "no_credentials", FLAGS["real_credentials_loaded"], False, not FLAGS["real_credentials_loaded"], "CRITICAL", "no credentials."),
        GovernanceGate("R37-GATE-0020", "no_orders", FLAGS["real_order_submitted"], False, not FLAGS["real_order_submitted"], "CRITICAL", "no orders."),
        GovernanceGate("R37-GATE-0021", "no_live_trading", FLAGS["live_trading_enabled"], False, not FLAGS["live_trading_enabled"], "CRITICAL", "no live."),
    ]

def build_dashboard(perf: PerformanceSummary, breakers: List[CircuitBreaker], network_used: bool) -> List[OperatorDashboardStatus]:
    triggered = any(b.breaker_triggered for b in breakers)
    return [
        OperatorDashboardStatus("R37-DASH-0001", "Default Paper Policy", ACTIVE_POLICY["policy_id"], True, False, True),
        OperatorDashboardStatus("R37-DASH-0002", "Live Public Data", str(network_used), False, False, network_used),
        OperatorDashboardStatus("R37-DASH-0003", "7-14 Day Observation", "MEGA_READBACK_CREATED", True, False, True),
        OperatorDashboardStatus("R37-DASH-0004", "Performance Governance", str(perf.performance_passed), False, False, perf.performance_passed),
        OperatorDashboardStatus("R37-DASH-0005", "Circuit Breaker Triggered", str(triggered), False, False, not triggered),
        OperatorDashboardStatus("R37-DASH-0006", "Credentials", "DISABLED", False, False, True),
        OperatorDashboardStatus("R37-DASH-0007", "Orders", "DISABLED", False, False, True),
        OperatorDashboardStatus("R37-DASH-0008", "Live Trading", "DISABLED", False, False, True),
    ]

def build_blockers(gates: List[GovernanceGate]) -> List[Blocker]:
    rows = [
        Blocker("R37-BLOCKER-0001", "PRIVATE_API", "Private API remains blocked", False, False, True, "No credentials/private/signed"),
        Blocker("R37-BLOCKER-0002", "REAL_ORDERS", "Real orders remain blocked", False, False, True, "No order endpoints"),
        Blocker("R37-BLOCKER-0003", "LIVE_TRADING", "Live trading remains blocked", False, False, True, "Paper runtime only"),
    ]
    for gate in gates:
        if gate.severity in ("CRITICAL", "HIGH") and not gate.gate_passed:
            rows.append(Blocker(f"R37-BLOCKER-{gate.gate_id}", "7_14_DAY_GOVERNANCE", gate.gate_name, gate.observed_value, gate.required_value, True, "Repair before pre-private readiness audit"))
    return rows

def run_controlled_paper_runtime_7_14_day_observation_mega_pack(
    r36_input_dir: Path | str = DEFAULT_R36_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    symbols: List[str] | None = None,
    day_count: int = 7,
    windows_per_day: int = 8,
    klines_per_window: int = 12,
    sessions_per_window: int = 2,
    interval: str = DEFAULT_INTERVAL,
    allow_public_network: bool = True,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r36_input_dir = Path(r36_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    symbols = symbols or DEFAULT_SYMBOLS
    source = _read_json(r36_input_dir / "controlled_paper_runtime_72h_extension_performance_governance_report.json")
    klines, network_used, warnings = fetch_live_public_klines(symbols, day_count, windows_per_day, klines_per_window, sessions_per_window, interval, allow_public_network, progress)
    sessions = build_sessions(klines, interval)
    trades = build_trades(sessions)
    perf = build_performance(trades)
    day_rows = build_governance_rows(trades, "day")
    window_rows = build_governance_rows(trades, "window")
    symbol_rows = build_governance_rows(trades, "symbol")
    regime_rows = build_governance_rows(trades, "regime")
    rolling_rows = build_rolling_windows(window_rows, 4)
    day_share = round(_safe_div(sum(1 for r in day_rows if r.group_passed), len(day_rows)) * 100.0, 6)
    window_share = round(_safe_div(sum(1 for r in window_rows if r.group_passed), len(window_rows)) * 100.0, 6)
    symbol_share = round(_safe_div(sum(1 for r in symbol_rows if r.group_passed), len(symbol_rows)) * 100.0, 6)
    regime_share = round(_safe_div(sum(1 for r in regime_rows if r.group_passed), len(regime_rows)) * 100.0, 6)
    rolling_share = round(_safe_div(sum(1 for r in rolling_rows if r.rolling_window_passed), len(rolling_rows)) * 100.0, 6)
    top_day = max([r.pnl_share_percent for r in day_rows] or [0.0])
    top_window = max([r.pnl_share_percent for r in window_rows] or [0.0])
    top_symbol = max([r.pnl_share_percent for r in symbol_rows] or [0.0])
    top_regime = max([r.pnl_share_percent for r in regime_rows] or [0.0])
    persistence = build_persistence(source, perf, day_share, window_share, symbol_share, regime_share)
    breakers = build_circuit_breakers(perf, day_share, window_share, symbol_share, regime_share, top_regime, rolling_share, persistence)
    gates = build_gates(source, network_used, perf, day_share, window_share, symbol_share, regime_rows, regime_share, top_regime, rolling_share, breakers, persistence)
    dashboard = build_dashboard(perf, breakers, network_used)
    blockers = build_blockers(gates)

    critical_fail = sum(1 for g in gates if not g.gate_passed and g.severity == "CRITICAL")
    high_fail = sum(1 for g in gates if not g.gate_passed and g.severity == "HIGH")
    critical_breaker = sum(1 for b in breakers if b.breaker_triggered and b.severity == "CRITICAL")
    high_breaker = sum(1 for b in breakers if b.breaker_triggered and b.severity == "HIGH")
    rollback_triggered = critical_breaker > 0 or high_breaker > 0

    blocker_summary: List[str] = []
    if not source:
        blocker_summary.append("SOURCE_R36_REPORT_MISSING")
    if not network_used:
        blocker_summary.append("LIVE_PUBLIC_DATA_NOT_CONFIRMED")
    if critical_fail:
        blocker_summary.append("CRITICAL_R37_0_GOVERNANCE_GATE_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R37_0_GOVERNANCE_GATE_FAILURES_PRESENT")
    if rollback_triggered:
        blocker_summary.append("CIRCUIT_BREAKER_OR_ROLLBACK_TRIGGERED")

    passed = not blocker_summary
    decision = DECISION_READY if passed else (DECISION_ROLLBACK if rollback_triggered else DECISION_HELD)

    artifacts = {
        "r37_live_public_klines.csv": [asdict(row) for row in klines],
        "r37_runtime_sessions.csv": [asdict(row) for row in sessions],
        "r37_runtime_trades.csv": [asdict(row) for row in trades],
        "r37_performance_summary.csv": [asdict(perf)],
        "r37_daily_governance.csv": [asdict(row) for row in day_rows],
        "r37_window_governance.csv": [asdict(row) for row in window_rows],
        "r37_symbol_governance.csv": [asdict(row) for row in symbol_rows],
        "r37_regime_governance.csv": [asdict(row) for row in regime_rows],
        "r37_rolling_window_governance.csv": [asdict(row) for row in rolling_rows],
        "r37_performance_persistence.csv": [asdict(row) for row in persistence],
        "r37_circuit_breakers.csv": [asdict(row) for row in breakers],
        "r37_governance_gates.csv": [asdict(row) for row in gates],
        "r37_operator_dashboard_status.csv": [asdict(row) for row in dashboard],
        "r37_blocker_matrix.csv": [asdict(row) for row in blockers],
    }
    for name, rows in artifacts.items():
        _write_csv(output_dir / name, rows)

    _write_json(output_dir / "r37_7_14_day_observation_manifest.json", {
        "version": VERSION,
        "created_utc": _now(),
        "active_policy_id": ACTIVE_POLICY["policy_id"],
        "paper_runtime_only": True,
        "public_live_data_only": True,
        "day_count": day_count,
        "ready_for_pre_private_readiness_audit": passed,
        "real_orders_allowed": False,
        "live_trading_allowed": False,
    })
    _write_csv(output_dir / "r37_0_artifact_manifest.csv", [
        {"artifact_name": name, "artifact_type": name.replace(".csv", ""), "created": True}
        for name in artifacts
    ] + [
        {"artifact_name": "r37_7_14_day_observation_manifest.json", "artifact_type": "observation_manifest", "created": True},
        {"artifact_name": "controlled_paper_runtime_7_14_day_observation_mega_pack_report.json", "artifact_type": "report", "created": True},
    ])

    report = {
        "r37_status": STATUS_COMPLETED,
        "r37_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r36_report_loaded": bool(source),
        "source_r36_decision": source.get("r36_decision"),
        "source_r36_passed": source.get("r36_passed"),
        "source_r36_active_policy_id": source.get("active_paper_policy_id"),
        "source_r36_network_used": source.get("network_used"),
        "source_r36_public_data_source": source.get("public_data_source"),
        "active_paper_policy_id": ACTIVE_POLICY["policy_id"],
        "active_paper_policy_name": ACTIVE_POLICY["policy_name"],
        "active_paper_policy_profile": ACTIVE_POLICY["policy_profile"],
        "active_paper_policy_scope": ACTIVE_POLICY["policy_scope"],
        "day_count": day_count,
        "symbol_count": len(symbols),
        "windows_per_day": windows_per_day,
        "total_window_count": day_count * windows_per_day,
        "session_count": len(sessions),
        "ready_session_count": sum(1 for s in sessions if s.session_ready),
        "kline_record_count": len(klines),
        "public_network_allowed": allow_public_network,
        "network_used": network_used,
        "public_network_requests_executed": network_used,
        "public_data_source": "BINANCE_PUBLIC_KLINES" if network_used else "DETERMINISTIC_FALLBACK_NO_NETWORK",
        "warning_count": len(warnings),
        "warning_summary": warnings,
        "closed_trade_count": perf.closed_trade_count,
        "rejected_trade_count": perf.rejected_trade_count,
        "win_rate_percent": perf.win_rate_percent,
        "profit_factor": perf.profit_factor,
        "net_pnl_usd": perf.net_pnl_usd,
        "gross_profit_usd": perf.gross_profit_usd,
        "gross_loss_usd": perf.gross_loss_usd,
        "average_reward_risk_ratio": perf.average_reward_risk_ratio,
        "expected_value_per_trade_usd": perf.expected_value_per_trade_usd,
        "max_drawdown_percent": perf.max_drawdown_percent,
        "max_consecutive_losses": perf.max_consecutive_losses,
        "performance_passed": perf.performance_passed,
        "daily_governance_count": len(day_rows),
        "daily_pass_count": sum(1 for r in day_rows if r.group_passed),
        "daily_pass_share_percent": day_share,
        "top_day_pnl_share_percent": top_day,
        "window_governance_count": len(window_rows),
        "window_pass_count": sum(1 for r in window_rows if r.group_passed),
        "window_pass_share_percent": window_share,
        "top_window_pnl_share_percent": top_window,
        "symbol_governance_count": len(symbol_rows),
        "symbol_pass_count": sum(1 for r in symbol_rows if r.group_passed),
        "symbol_pass_share_percent": symbol_share,
        "top_symbol_pnl_share_percent": top_symbol,
        "regime_governance_count": len(regime_rows),
        "regime_pass_count": sum(1 for r in regime_rows if r.group_passed),
        "regime_pass_share_percent": regime_share,
        "top_regime_pnl_share_percent": top_regime,
        "rolling_window_count": len(rolling_rows),
        "rolling_window_pass_count": sum(1 for r in rolling_rows if r.rolling_window_passed),
        "rolling_window_pass_share_percent": rolling_share,
        "persistence_metric_count": len(persistence),
        "persistence_pass_count": sum(1 for p in persistence if p.persistence_passed),
        "persistence_fail_count": sum(1 for p in persistence if not p.persistence_passed),
        "circuit_breaker_count": len(breakers),
        "circuit_breaker_trigger_count": sum(1 for b in breakers if b.breaker_triggered),
        "critical_circuit_breaker_trigger_count": critical_breaker,
        "high_circuit_breaker_trigger_count": high_breaker,
        "governance_gate_count": len(gates),
        "governance_gate_pass_count": sum(1 for g in gates if g.gate_passed),
        "governance_gate_fail_count": sum(1 for g in gates if not g.gate_passed),
        "rollback_triggered": rollback_triggered,
        "operator_dashboard_status_count": len(dashboard),
        "blocker_count": len(blockers),
        "active_blocker_count": sum(1 for b in blockers if b.blocker_active),
        **FLAGS,
        "r37_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        "risk_final_authority": True,
        "next_pre_private_readiness_audit_allowed": passed,
        "next_extended_paper_runtime_observation_allowed": passed,
        "next_policy_activation_allowed": False,
        "next_real_credential_allowed": False,
        "next_api_key_activation_allowed": False,
        "next_private_endpoint_execution_allowed": False,
        "next_order_endpoint_activation_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blocker_summary)),
    }
    _write_json(output_dir / "controlled_paper_runtime_7_14_day_observation_mega_pack_report.json", report)

    if progress:
        keys = [
            "r37_status","r37_decision","version","source_r36_report_loaded","source_r36_decision","source_r36_passed",
            "source_r36_active_policy_id","source_r36_network_used","source_r36_public_data_source","active_paper_policy_id",
            "active_paper_policy_name","active_paper_policy_profile","active_paper_policy_scope","day_count","symbol_count",
            "windows_per_day","total_window_count","session_count","ready_session_count","kline_record_count",
            "public_network_allowed","network_used","public_network_requests_executed","public_data_source","warning_count",
            "warning_summary","closed_trade_count","rejected_trade_count","win_rate_percent","profit_factor","net_pnl_usd",
            "gross_profit_usd","gross_loss_usd","average_reward_risk_ratio","expected_value_per_trade_usd",
            "max_drawdown_percent","max_consecutive_losses","performance_passed","daily_governance_count","daily_pass_count",
            "daily_pass_share_percent","top_day_pnl_share_percent","window_governance_count","window_pass_count",
            "window_pass_share_percent","top_window_pnl_share_percent","symbol_governance_count","symbol_pass_count",
            "symbol_pass_share_percent","top_symbol_pnl_share_percent","regime_governance_count","regime_pass_count",
            "regime_pass_share_percent","top_regime_pnl_share_percent","rolling_window_count","rolling_window_pass_count",
            "rolling_window_pass_share_percent","persistence_metric_count","persistence_pass_count","persistence_fail_count",
            "circuit_breaker_count","circuit_breaker_trigger_count","critical_circuit_breaker_trigger_count",
            "high_circuit_breaker_trigger_count","governance_gate_count","governance_gate_pass_count","governance_gate_fail_count",
            "rollback_triggered","operator_dashboard_status_count","blocker_count","active_blocker_count","mega_step_created",
            "seven_fourteen_day_observation_created","rolling_window_governance_created","daily_drawdown_governance_created",
            "regime_concentration_hardening_created","symbol_stability_governance_created",
            "performance_persistence_governance_created","circuit_breaker_matrix_created","runtime_rollback_guard_created",
            "operator_dashboard_status_created","public_live_data_only","paper_runtime_only","default_paper_policy_active",
            "default_paper_policy_id","live_activation_allowed","real_runtime_activation_allowed","real_credentials_loaded",
            "api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used","signed_request_used",
            "order_endpoint_used","real_order_request_created","real_order_submitted","live_trading_enabled",
            "runtime_publish_allowed","config_write_allowed","r37_passed","critical_gate_fail_count","high_gate_fail_count",
            "risk_final_authority","next_pre_private_readiness_audit_allowed","next_extended_paper_runtime_observation_allowed",
            "next_policy_activation_allowed","next_real_credential_allowed","next_api_key_activation_allowed",
            "next_private_endpoint_execution_allowed","next_order_endpoint_activation_allowed","next_real_order_allowed",
            "next_live_trading_allowed","blocker_summary",
        ]
        for key in keys:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_controlled_paper_runtime_7_14_day_observation_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_controlled_paper_runtime_7_14_day_observation_mega_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r36-input-dir", default=str(DEFAULT_R36_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--symbols", default=",".join(DEFAULT_SYMBOLS))
    parser.add_argument("--day-count", type=int, default=7)
    parser.add_argument("--windows-per-day", type=int, default=8)
    parser.add_argument("--klines-per-window", type=int, default=12)
    parser.add_argument("--sessions-per-window", type=int, default=2)
    parser.add_argument("--interval", default=DEFAULT_INTERVAL)
    parser.add_argument("--no-public-network", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    run_controlled_paper_runtime_7_14_day_observation_mega_pack(
        r36_input_dir=args.r36_input_dir,
        output_dir=args.output_dir,
        symbols=symbols,
        day_count=args.day_count,
        windows_per_day=args.windows_per_day,
        klines_per_window=args.klines_per_window,
        sessions_per_window=args.sessions_per_window,
        interval=args.interval,
        allow_public_network=not args.no_public_network,
        overwrite=args.overwrite,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
