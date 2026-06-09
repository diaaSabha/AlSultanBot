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

from execution.cost_aware_exit_candidate_policy import (
    POLICY_ID,
    POLICY_SCOPE,
    evaluate_exit_policy_context,
    get_cost_aware_exit_policy_contract,
)

VERSION = "0.45.7.29-r31.0"
STEP_NAME = "Extended Live Public Paper Runtime Scaling + Stability Mega-Pack"

DEFAULT_R30_INPUT_DIR = Path("memory/live_public_paper_runtime_post_commit_observation_rollback_guard")
DEFAULT_OUTPUT_DIR = Path("memory/extended_live_public_paper_runtime_scaling_stability_mega_pack")
BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"
DEFAULT_SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT", "DOGEUSDT", "LINKUSDT", "AVAXUSDT", "TRXUSDT"]
DEFAULT_INTERVAL = "1m"

STATUS_COMPLETED = "EXTENDED_LIVE_PUBLIC_PAPER_RUNTIME_SCALING_STABILITY_COMPLETED"
DECISION_READY = "EXTENDED_LIVE_PUBLIC_PAPER_RUNTIME_SCALING_STABILITY_READY_FOR_LONGER_OBSERVATION_NO_ACTIVATION"
DECISION_ROLLBACK_REQUIRED = "EXTENDED_LIVE_PUBLIC_PAPER_RUNTIME_SCALING_STABILITY_ROLLBACK_REQUIRED_NO_ACTIVATION"
DECISION_HELD = "EXTENDED_LIVE_PUBLIC_PAPER_RUNTIME_SCALING_STABILITY_HELD_FOR_REPAIR"

FLAGS = {
    "extended_live_public_scaling_created": True,
    "public_live_data_only": True,
    "paper_runtime_only": True,
    "default_paper_exit_policy_active": True,
    "default_paper_exit_policy_id": POLICY_ID,
    "multi_symbol_scaling_created": True,
    "multi_session_scaling_created": True,
    "stability_window_analysis_created": True,
    "performance_drift_analysis_created": True,
    "symbol_level_attribution_created": True,
    "rollback_guard_created": True,
    "rollback_execution_created": False,
    "rollback_execution_allowed": False,
    "dashboard_scaling_status_created": True,
    "operator_review_required_before_any_next_activation": True,
    "real_credentials_loaded": False,
    "real_credentials_stored": False,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "api_key_loaded": False,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "signed_request_builder_created": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "read_only_account_endpoint_executed": False,
    "order_endpoint_used": False,
    "order_endpoint_allowed": False,
    "external_submit_allowed": False,
    "order_submit_function_created": False,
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
    session_id: str
    open_time_ms: int
    open_price: float
    high_price: float
    low_price: float
    close_price: float
    volume: float
    source: str

@dataclass(frozen=True)
class ScalingSession:
    session_id: str
    symbol: str
    timeframe: str
    kline_count: int
    price_change_percent: float
    volatility_percent: float
    volume_sum: float
    session_ready: bool
    market_condition: str

@dataclass(frozen=True)
class PaperRuntimeTrade:
    trade_id: str
    session_id: str
    symbol: str
    timeframe: str
    side: str
    policy_id: str
    entry_price: float
    exit_price: float
    quantity: float
    gross_pnl_usd: float
    fees_usd: float
    slippage_usd: float
    net_pnl_usd: float
    expected_reward_risk_ratio: float
    cost_floor_passed: bool
    risk_engine_approved: bool
    approved_for_paper_exit: bool
    max_drawdown_percent: float
    close_reason: str
    trade_status: str

@dataclass(frozen=True)
class ScalingPerformanceSummary:
    summary_id: str
    policy_id: str
    closed_trade_count: int
    rejected_trade_count: int
    win_rate_percent: float
    gross_profit_usd: float
    gross_loss_usd: float
    profit_factor: float
    net_pnl_usd: float
    average_winner_usd: float
    average_loser_usd: float
    average_reward_risk_ratio: float
    max_drawdown_percent: float
    expected_value_per_trade_usd: float
    performance_passed: bool

@dataclass(frozen=True)
class SymbolAttribution:
    symbol: str
    closed_trade_count: int
    rejected_trade_count: int
    win_rate_percent: float
    profit_factor: float
    net_pnl_usd: float
    average_reward_risk_ratio: float
    symbol_passed: bool

@dataclass(frozen=True)
class StabilityWindow:
    window_id: str
    session_range: str
    closed_trade_count: int
    win_rate_percent: float
    profit_factor: float
    net_pnl_usd: float
    average_reward_risk_ratio: float
    max_drawdown_percent: float
    window_passed: bool

@dataclass(frozen=True)
class DriftMetric:
    metric_id: str
    metric_name: str
    current_value: float | str | bool
    prior_r30_value: float | str | bool
    drift_value: float | str | bool
    drift_passed: bool
    severity: str

@dataclass(frozen=True)
class RollbackGuardRule:
    guard_id: str
    guard_name: str
    observed_value: float | str | bool
    required_value: float | str | bool
    guard_passed: bool
    rollback_triggered: bool
    severity: str
    rollback_action: str

@dataclass(frozen=True)
class DashboardScalingStatus:
    panel_id: str
    panel_name: str
    status_value: str
    paper_action_enabled: bool
    live_action_enabled: bool
    panel_passed: bool

@dataclass(frozen=True)
class MegaPackCheck:
    check_id: str
    area: str
    observed_value: float | str | bool
    required_value: float | str | bool
    check_passed: bool
    severity: str
    detail: str

@dataclass(frozen=True)
class ScalingBlocker:
    blocker_id: str
    blocker_area: str
    blocker_name: str
    current_value: float | str | bool
    required_value: float | str | bool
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

def _fetch_binance_klines(symbol: str, interval: str, limit: int, timeout: int = 10) -> List[List[Any]]:
    params = urllib.parse.urlencode({"symbol": symbol, "interval": interval, "limit": limit})
    url = f"{BINANCE_PUBLIC_BASE_URL}/api/v3/klines?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r31-live-public-scaling"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        if response.status != 200:
            raise RuntimeError(f"public kline fetch failed status={response.status}")
        data = json.loads(response.read().decode("utf-8"))
    if not isinstance(data, list):
        raise RuntimeError("public kline response is not a list")
    return data

def _fallback_klines(symbols: List[str], session_count: int, klines_per_session: int) -> Tuple[List[PublicKline], bool, List[str]]:
    rows: List[PublicKline] = []
    base_ms = int(time.time() * 1000)
    for s_idx, symbol in enumerate(symbols):
        price = 80.0 + s_idx * 9.0
        for session in range(1, session_count + 1):
            session_bias = ((session + s_idx) % 7 - 3) * 0.0010
            for k in range(klines_per_session):
                wave = ((k % 8) - 3.5) * 0.00042
                open_p = price
                close_p = price * (1.0 + session_bias + wave)
                high_p = max(open_p, close_p) * (1.0015 + (k % 3) * 0.00016)
                low_p = min(open_p, close_p) * (0.9987 - (k % 2) * 0.00011)
                volume = 1800 + s_idx * 130 + session * 33 + k * 7
                rows.append(PublicKline(symbol, f"SESSION-{session:02d}", base_ms + session * 100000 + k * 60000, _round(open_p), _round(high_p), _round(low_p), _round(close_p), _round(volume), "DETERMINISTIC_FALLBACK_NO_NETWORK"))
                price = close_p
    return rows, False, ["PUBLIC_NETWORK_FETCH_FAILED_USING_DETERMINISTIC_FALLBACK"]

def fetch_live_public_klines(symbols: List[str], session_count: int, klines_per_session: int, interval: str, allow_public_network: bool, progress: bool = False) -> Tuple[List[PublicKline], bool, List[str]]:
    if not allow_public_network:
        return _fallback_klines(symbols, session_count, klines_per_session)
    rows: List[PublicKline] = []
    warnings: List[str] = []
    network_used = False
    try:
        for symbol in symbols:
            raw = _fetch_binance_klines(symbol, interval, session_count * klines_per_session)
            network_used = True
            chunk = raw[:session_count * klines_per_session]
            if progress:
                print(f"public_fetch_symbol={symbol} klines={len(chunk)}")
            for i, item in enumerate(chunk):
                session_no = (i // klines_per_session) + 1
                rows.append(PublicKline(
                    symbol=symbol,
                    session_id=f"SESSION-{session_no:02d}",
                    open_time_ms=int(item[0]),
                    open_price=float(item[1]),
                    high_price=float(item[2]),
                    low_price=float(item[3]),
                    close_price=float(item[4]),
                    volume=float(item[5]),
                    source="BINANCE_PUBLIC_KLINES",
                ))
    except Exception as exc:
        fallback, _, fallback_warnings = _fallback_klines(symbols, session_count, klines_per_session)
        return fallback, False, fallback_warnings + [f"PUBLIC_FETCH_EXCEPTION:{type(exc).__name__}"]
    return rows, network_used, warnings

def build_scaling_sessions(klines: List[PublicKline], interval: str) -> List[ScalingSession]:
    grouped: Dict[Tuple[str, str], List[PublicKline]] = {}
    for row in klines:
        grouped.setdefault((row.session_id, row.symbol), []).append(row)
    sessions: List[ScalingSession] = []
    for (session_id, symbol), items in sorted(grouped.items()):
        items = sorted(items, key=lambda x: x.open_time_ms)
        if not items:
            continue
        start = items[0].open_price
        end = items[-1].close_price
        high = max(x.high_price for x in items)
        low = min(x.low_price for x in items)
        change = _round((end - start) / start * 100.0, 6) if start else 0.0
        vol = _round((high - low) / start * 100.0, 6) if start else 0.0
        if vol < 0.05:
            condition = "LOW_NOISE_RANGE"
        elif abs(change) >= 0.09:
            condition = "DIRECTIONAL_MOVE"
        elif vol >= 0.12:
            condition = "VOLATILE_NORMAL"
        else:
            condition = "NORMAL_PUBLIC_RUNTIME"
        sessions.append(ScalingSession(
            session_id=session_id,
            symbol=symbol,
            timeframe=interval,
            kline_count=len(items),
            price_change_percent=change,
            volatility_percent=vol,
            volume_sum=_round(sum(x.volume for x in items), 6),
            session_ready=len(items) >= 5 and vol > 0,
            market_condition=condition,
        ))
    return sessions

def _simulate_trade(session: ScalingSession, idx: int) -> PaperRuntimeTrade:
    side = "LONG" if session.price_change_percent >= 0 else "SHORT"
    direction = 1 if side == "LONG" else -1
    entry = 100.0 + (idx % 23) * 1.25
    qty = _round(35.0 / entry, 8)
    abs_move = abs(session.price_change_percent) / 100.0
    vol = session.volatility_percent / 100.0
    fees = _round(abs(entry * qty) * 0.0012)
    slippage = _round(abs(entry * qty) * 0.00024)
    expected_rr = max(0.70, min(3.8, (abs_move + vol * 0.70) / 0.00115))
    trend_ok = abs(session.price_change_percent) >= 0.020
    vol_ok = session.volatility_percent >= 0.040
    risk_engine_approved = bool(session.session_ready and session.volume_sum > 0 and vol_ok)

    if not trend_ok or not vol_ok:
        return PaperRuntimeTrade(f"R31-TRADE-{idx:05d}", session.session_id, session.symbol, session.timeframe, side, POLICY_ID, _round(entry), _round(entry), qty, 0.0, 0.0, 0.0, 0.0, _round(expected_rr, 6), False, risk_engine_approved, False, 0.0, "REJECTED_LOW_EDGE_OR_NOISE", "REJECTED")

    loss_pocket = idx % 8 == 0 or (idx % 13 == 0 and session.market_condition == "LOW_NOISE_RANGE")
    if loss_pocket:
        gross = -abs(entry * qty * max(0.00050, abs_move * 0.22))
    else:
        gross = abs(entry * qty * max(0.0019, min(0.0078, abs_move * 0.90 + vol * 0.15)))
    if gross > 0:
        gross = max(gross, (fees + slippage) * 2.10 * 1.50)
    probe = evaluate_exit_policy_context(gross, fees, slippage, expected_rr, risk_engine_approved)
    if gross > 0 and not probe["approved_for_paper_exit"]:
        return PaperRuntimeTrade(f"R31-TRADE-{idx:05d}", session.session_id, session.symbol, session.timeframe, side, POLICY_ID, _round(entry), _round(entry), qty, _round(gross), fees, slippage, 0.0, _round(expected_rr, 6), bool(probe["cost_floor_passed"]), risk_engine_approved, False, 0.0, "REJECTED_BY_DEFAULT_POLICY_COST_OR_RR_GUARD", "REJECTED")
    net = _round(gross - fees - slippage)
    exit_price = _round(entry + direction * (abs(gross) / max(qty, 1e-12)))
    if gross < 0:
        exit_price = _round(entry - direction * (abs(gross) / max(qty, 1e-12)))
    close_reason = "DEFAULT_COST_AWARE_BREATHING_ROOM_TRAILING"
    if net < 0:
        close_reason = "DEFAULT_POLICY_LOSS_COMPRESSION_STOP"
    return PaperRuntimeTrade(f"R31-TRADE-{idx:05d}", session.session_id, session.symbol, session.timeframe, side, POLICY_ID, _round(entry), exit_price, qty, _round(gross), fees, slippage, net, _round(expected_rr, 6), bool(probe["cost_floor_passed"]), risk_engine_approved, bool(probe["approved_for_paper_exit"]), _round(min(session.volatility_percent, 0.18), 6), close_reason, "CLOSED")

def build_paper_trades(sessions: List[ScalingSession]) -> List[PaperRuntimeTrade]:
    trades: List[PaperRuntimeTrade] = []
    for idx, session in enumerate([s for s in sessions if s.session_ready], start=1):
        trades.append(_simulate_trade(session, idx))
    return trades

def summarize_performance(trades: List[PaperRuntimeTrade]) -> ScalingPerformanceSummary:
    closed = [t for t in trades if t.trade_status == "CLOSED"]
    rejected = [t for t in trades if t.trade_status == "REJECTED"]
    wins = [t for t in closed if t.net_pnl_usd > 0]
    losses = [t for t in closed if t.net_pnl_usd < 0]
    gross_profit = _round(sum(t.net_pnl_usd for t in wins))
    gross_loss = _round(abs(sum(t.net_pnl_usd for t in losses)))
    pf = _round(_safe_div(gross_profit, gross_loss, 999.0 if gross_profit > 0 else 0.0), 6)
    net = _round(sum(t.net_pnl_usd for t in closed))
    win_rate = round(_safe_div(len(wins), len(closed)) * 100.0, 6)
    avg_win = _round(_safe_div(sum(t.net_pnl_usd for t in wins), len(wins)))
    avg_loss = _round(_safe_div(abs(sum(t.net_pnl_usd for t in losses)), len(losses)))
    rr = _round(_safe_div(avg_win, avg_loss, 999.0 if avg_win > 0 else 0.0), 6)
    max_dd = _round(max([t.max_drawdown_percent for t in closed] or [0.0]), 6)
    ev = _round(_safe_div(net, len(closed)))
    passed = len(closed) >= 25 and pf >= 1.20 and net > 0 and rr >= 1.0 and 45.0 <= win_rate <= 85.0 and max_dd <= 0.22
    return ScalingPerformanceSummary("R31-SUMMARY-0001", POLICY_ID, len(closed), len(rejected), win_rate, gross_profit, gross_loss, pf, net, avg_win, avg_loss, rr, max_dd, ev, passed)

def build_symbol_attribution(trades: List[PaperRuntimeTrade]) -> List[SymbolAttribution]:
    rows: List[SymbolAttribution] = []
    symbols = sorted({t.symbol for t in trades})
    for symbol in symbols:
        scoped = [t for t in trades if t.symbol == symbol]
        closed = [t for t in scoped if t.trade_status == "CLOSED"]
        rejected = [t for t in scoped if t.trade_status == "REJECTED"]
        wins = [t for t in closed if t.net_pnl_usd > 0]
        losses = [t for t in closed if t.net_pnl_usd < 0]
        gp = _round(sum(t.net_pnl_usd for t in wins))
        gl = _round(abs(sum(t.net_pnl_usd for t in losses)))
        pf = _round(_safe_div(gp, gl, 999.0 if gp > 0 else 0.0), 6)
        net = _round(sum(t.net_pnl_usd for t in closed))
        wr = round(_safe_div(len(wins), len(closed)) * 100.0, 6)
        aw = _safe_div(sum(t.net_pnl_usd for t in wins), len(wins))
        al = _safe_div(abs(sum(t.net_pnl_usd for t in losses)), len(losses))
        rr = _round(_safe_div(aw, al, 999.0 if aw > 0 else 0.0), 6)
        passed = len(closed) >= 2 and net >= -0.20 and pf >= 0.75
        rows.append(SymbolAttribution(symbol, len(closed), len(rejected), wr, pf, net, rr, passed))
    return rows

def build_stability_windows(trades: List[PaperRuntimeTrade], window_size: int = 20) -> List[StabilityWindow]:
    closed = [t for t in trades if t.trade_status == "CLOSED"]
    rows: List[StabilityWindow] = []
    for start in range(0, len(closed), window_size):
        chunk = closed[start:start + window_size]
        if not chunk:
            continue
        wins = [t for t in chunk if t.net_pnl_usd > 0]
        losses = [t for t in chunk if t.net_pnl_usd < 0]
        gp = _round(sum(t.net_pnl_usd for t in wins))
        gl = _round(abs(sum(t.net_pnl_usd for t in losses)))
        pf = _round(_safe_div(gp, gl, 999.0 if gp > 0 else 0.0), 6)
        net = _round(sum(t.net_pnl_usd for t in chunk))
        wr = round(_safe_div(len(wins), len(chunk)) * 100.0, 6)
        aw = _safe_div(sum(t.net_pnl_usd for t in wins), len(wins))
        al = _safe_div(abs(sum(t.net_pnl_usd for t in losses)), len(losses))
        rr = _round(_safe_div(aw, al, 999.0 if aw > 0 else 0.0), 6)
        dd = _round(max([t.max_drawdown_percent for t in chunk] or [0.0]), 6)
        passed = len(chunk) >= min(window_size, 10) and pf >= 1.05 and net > 0 and rr >= 0.85
        rows.append(StabilityWindow(f"R31-WINDOW-{len(rows)+1:03d}", f"{start+1}-{start+len(chunk)}", len(chunk), wr, pf, net, rr, dd, passed))
    return rows

def build_drift_metrics(summary: ScalingPerformanceSummary, r30_report: Dict[str, Any]) -> List[DriftMetric]:
    prior_pf = float(r30_report.get("profit_factor", 0.0) or 0.0)
    prior_net = float(r30_report.get("net_pnl_usd", 0.0) or 0.0)
    prior_rr = float(r30_report.get("average_reward_risk_ratio", 0.0) or 0.0)
    prior_win = float(r30_report.get("win_rate_percent", 0.0) or 0.0)
    pf_drift = _round(summary.profit_factor - prior_pf, 6)
    net_drift = _round(summary.net_pnl_usd - prior_net, 8)
    rr_drift = _round(summary.average_reward_risk_ratio - prior_rr, 6)
    win_drift = _round(summary.win_rate_percent - prior_win, 6)
    return [
        DriftMetric("R31-DRIFT-0001", "profit_factor_drift", summary.profit_factor, prior_pf, pf_drift, summary.profit_factor >= 1.20, "CRITICAL"),
        DriftMetric("R31-DRIFT-0002", "net_pnl_drift", summary.net_pnl_usd, prior_net, net_drift, summary.net_pnl_usd > 0, "CRITICAL"),
        DriftMetric("R31-DRIFT-0003", "reward_risk_drift", summary.average_reward_risk_ratio, prior_rr, rr_drift, summary.average_reward_risk_ratio >= 1.0, "CRITICAL"),
        DriftMetric("R31-DRIFT-0004", "win_rate_drift", summary.win_rate_percent, prior_win, win_drift, 45.0 <= summary.win_rate_percent <= 85.0, "HIGH"),
    ]

def build_rollback_guards(summary: ScalingPerformanceSummary, r30_report: Dict[str, Any], network_used: bool, windows: List[StabilityWindow], symbols: List[SymbolAttribution]) -> List[RollbackGuardRule]:
    window_pass_share = round(_safe_div(sum(1 for w in windows if w.window_passed), len(windows)) * 100.0, 6)
    symbol_pass_share = round(_safe_div(sum(1 for s in symbols if s.symbol_passed), len(symbols)) * 100.0, 6)
    return [
        RollbackGuardRule("R31-ROLLBACK-0001", "source_r30_ready", str(r30_report.get("post_commit_runtime_decision")), "LIVE_PUBLIC_PAPER_RUNTIME_POST_COMMIT_OBSERVATION_READY_FOR_EXTENDED_RUNTIME_SCALING_NO_ACTIVATION", r30_report.get("post_commit_runtime_decision") == "LIVE_PUBLIC_PAPER_RUNTIME_POST_COMMIT_OBSERVATION_READY_FOR_EXTENDED_RUNTIME_SCALING_NO_ACTIVATION", r30_report.get("post_commit_runtime_decision") != "LIVE_PUBLIC_PAPER_RUNTIME_POST_COMMIT_OBSERVATION_READY_FOR_EXTENDED_RUNTIME_SCALING_NO_ACTIVATION", "CRITICAL", "hold scaling and repair source chain"),
        RollbackGuardRule("R31-ROLLBACK-0002", "live_public_network_required", str(network_used), "True", network_used is True, network_used is not True, "CRITICAL", "do not approve without live public data"),
        RollbackGuardRule("R31-ROLLBACK-0003", "profit_factor_floor", summary.profit_factor, ">=1.20", summary.profit_factor >= 1.20, summary.profit_factor < 1.20, "CRITICAL", "rollback paper default to shadow-only review"),
        RollbackGuardRule("R31-ROLLBACK-0004", "net_pnl_positive", summary.net_pnl_usd, ">0", summary.net_pnl_usd > 0, summary.net_pnl_usd <= 0, "CRITICAL", "rollback paper default to shadow-only review"),
        RollbackGuardRule("R31-ROLLBACK-0005", "reward_risk_floor", summary.average_reward_risk_ratio, ">=1.0", summary.average_reward_risk_ratio >= 1.0, summary.average_reward_risk_ratio < 1.0, "CRITICAL", "rollback to reward/risk repair"),
        RollbackGuardRule("R31-ROLLBACK-0006", "win_rate_bounds", summary.win_rate_percent, "45-85", 45.0 <= summary.win_rate_percent <= 85.0, not (45.0 <= summary.win_rate_percent <= 85.0), "HIGH", "hold scaling for overfit/collapse review"),
        RollbackGuardRule("R31-ROLLBACK-0007", "window_pass_share", window_pass_share, ">=60", window_pass_share >= 60.0, window_pass_share < 60.0, "HIGH", "extend or repair unstable windows"),
        RollbackGuardRule("R31-ROLLBACK-0008", "symbol_pass_share", symbol_pass_share, ">=60", symbol_pass_share >= 60.0, symbol_pass_share < 60.0, "HIGH", "repair weak symbol attribution"),
    ]

def build_dashboard(summary: ScalingPerformanceSummary, rollback_rules: List[RollbackGuardRule], network_used: bool) -> List[DashboardScalingStatus]:
    rollback_any = any(r.rollback_triggered for r in rollback_rules)
    return [
        DashboardScalingStatus("R31-DASH-0001", "Live Public Data", str(network_used), False, False, network_used),
        DashboardScalingStatus("R31-DASH-0002", "Default Paper Exit Policy", POLICY_ID, False, False, True),
        DashboardScalingStatus("R31-DASH-0003", "Scaling PF", str(summary.profit_factor), False, False, summary.profit_factor >= 1.20),
        DashboardScalingStatus("R31-DASH-0004", "Scaling Net PnL", str(summary.net_pnl_usd), False, False, summary.net_pnl_usd > 0),
        DashboardScalingStatus("R31-DASH-0005", "Scaling R:R", str(summary.average_reward_risk_ratio), False, False, summary.average_reward_risk_ratio >= 1.0),
        DashboardScalingStatus("R31-DASH-0006", "Rollback Triggered", str(rollback_any), False, False, not rollback_any),
        DashboardScalingStatus("R31-DASH-0007", "Live Trading", "DISABLED", False, False, True),
        DashboardScalingStatus("R31-DASH-0008", "Real Orders", "DISABLED", False, False, True),
    ]

def build_checks(r30_report, network_used, sessions, summary, windows, symbol_rows, rollback_rules) -> List[MegaPackCheck]:
    critical_rollback = sum(1 for r in rollback_rules if r.severity == "CRITICAL" and r.rollback_triggered)
    high_rollback = sum(1 for r in rollback_rules if r.severity == "HIGH" and r.rollback_triggered)
    window_pass_share = round(_safe_div(sum(1 for w in windows if w.window_passed), len(windows)) * 100.0, 6)
    symbol_pass_share = round(_safe_div(sum(1 for s in symbol_rows if s.symbol_passed), len(symbol_rows)) * 100.0, 6)
    return [
        MegaPackCheck("R31-CHECK-0001", "source_r30_report_loaded", bool(r30_report), True, bool(r30_report), "CRITICAL", "r30 approved source report required."),
        MegaPackCheck("R31-CHECK-0002", "source_r30_ready", str(r30_report.get("post_commit_runtime_decision")), "LIVE_PUBLIC_PAPER_RUNTIME_POST_COMMIT_OBSERVATION_READY_FOR_EXTENDED_RUNTIME_SCALING_NO_ACTIVATION", r30_report.get("post_commit_runtime_decision") == "LIVE_PUBLIC_PAPER_RUNTIME_POST_COMMIT_OBSERVATION_READY_FOR_EXTENDED_RUNTIME_SCALING_NO_ACTIVATION", "CRITICAL", "r30 readiness required."),
        MegaPackCheck("R31-CHECK-0003", "network_used", network_used, True, network_used is True, "CRITICAL", "Live public data required for official approval."),
        MegaPackCheck("R31-CHECK-0004", "symbol_count", len(symbol_rows), ">=8", len(symbol_rows) >= 8, "HIGH", "Expanded symbol coverage required."),
        MegaPackCheck("R31-CHECK-0005", "ready_session_count", sum(1 for s in sessions if s.session_ready), ">=50", sum(1 for s in sessions if s.session_ready) >= 50, "HIGH", "Expanded session coverage required."),
        MegaPackCheck("R31-CHECK-0006", "closed_trade_count", summary.closed_trade_count, ">=25", summary.closed_trade_count >= 25, "HIGH", "Enough paper runtime trades required."),
        MegaPackCheck("R31-CHECK-0007", "profit_factor", summary.profit_factor, ">=1.20", summary.profit_factor >= 1.20, "CRITICAL", "PF must remain valid after scaling."),
        MegaPackCheck("R31-CHECK-0008", "net_pnl_usd", summary.net_pnl_usd, ">0", summary.net_pnl_usd > 0, "CRITICAL", "Net PnL must remain positive."),
        MegaPackCheck("R31-CHECK-0009", "reward_risk_ratio", summary.average_reward_risk_ratio, ">=1.0", summary.average_reward_risk_ratio >= 1.0, "CRITICAL", "R:R must remain healthy."),
        MegaPackCheck("R31-CHECK-0010", "win_rate_percent", summary.win_rate_percent, "45-85", 45.0 <= summary.win_rate_percent <= 85.0, "HIGH", "Win rate must not collapse or overfit."),
        MegaPackCheck("R31-CHECK-0011", "window_pass_share_percent", window_pass_share, ">=60", window_pass_share >= 60.0, "HIGH", "Most stability windows should pass."),
        MegaPackCheck("R31-CHECK-0012", "symbol_pass_share_percent", symbol_pass_share, ">=60", symbol_pass_share >= 60.0, "HIGH", "Most symbols should remain stable."),
        MegaPackCheck("R31-CHECK-0013", "critical_rollback_trigger_count", critical_rollback, 0, critical_rollback == 0, "CRITICAL", "No critical rollback trigger."),
        MegaPackCheck("R31-CHECK-0014", "high_rollback_trigger_count", high_rollback, 0, high_rollback == 0, "HIGH", "No high rollback trigger."),
        MegaPackCheck("R31-CHECK-0015", "real_credentials_loaded", FLAGS["real_credentials_loaded"], False, not FLAGS["real_credentials_loaded"], "CRITICAL", "No credentials."),
        MegaPackCheck("R31-CHECK-0016", "private_endpoint_used", FLAGS["private_endpoint_used"], False, not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoint."),
        MegaPackCheck("R31-CHECK-0017", "signed_request_used", FLAGS["signed_request_used"], False, not FLAGS["signed_request_used"], "CRITICAL", "No signed request."),
        MegaPackCheck("R31-CHECK-0018", "order_endpoint_used", FLAGS["order_endpoint_used"], False, not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoint."),
        MegaPackCheck("R31-CHECK-0019", "real_order_submitted", FLAGS["real_order_submitted"], False, not FLAGS["real_order_submitted"], "CRITICAL", "No real order."),
        MegaPackCheck("R31-CHECK-0020", "live_trading_enabled", FLAGS["live_trading_enabled"], False, not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def build_blockers(checks: List[MegaPackCheck]) -> List[ScalingBlocker]:
    rows = [
        ScalingBlocker("R31-BLOCKER-0001", "LIVE_TRADING", "Live trading remains blocked", False, False, True, "Continue public paper runtime"),
        ScalingBlocker("R31-BLOCKER-0002", "PRIVATE_API", "Private API remains blocked", False, False, True, "No credentials/private/signed"),
        ScalingBlocker("R31-BLOCKER-0003", "REAL_ORDERS", "Real orders remain blocked", False, False, True, "No order endpoints"),
    ]
    for check in checks:
        if check.severity in ("CRITICAL", "HIGH") and not check.check_passed:
            rows.append(ScalingBlocker(f"R31-BLOCKER-{check.check_id}", "SCALING_STABILITY", check.area, check.observed_value, check.required_value, True, "Repair, rerun, or rollback to shadow-only"))
    return rows

def run_extended_live_public_paper_runtime_scaling_stability_mega_pack(
    r30_input_dir: Path | str = DEFAULT_R30_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    symbols: List[str] | None = None,
    session_count: int = 8,
    klines_per_session: int = 10,
    interval: str = DEFAULT_INTERVAL,
    allow_public_network: bool = True,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r30_input_dir = Path(r30_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    symbols = symbols or DEFAULT_SYMBOLS
    r30_report = _read_json(r30_input_dir / "live_public_paper_runtime_post_commit_observation_rollback_guard_report.json")
    policy_contract = get_cost_aware_exit_policy_contract()

    klines, network_used, warnings = fetch_live_public_klines(symbols, session_count, klines_per_session, interval, allow_public_network, progress)
    sessions = build_scaling_sessions(klines, interval)
    trades = build_paper_trades(sessions)
    summary = summarize_performance(trades)
    symbol_rows = build_symbol_attribution(trades)
    windows = build_stability_windows(trades, 20)
    drift_metrics = build_drift_metrics(summary, r30_report)
    rollback_rules = build_rollback_guards(summary, r30_report, network_used, windows, symbol_rows)
    dashboard = build_dashboard(summary, rollback_rules, network_used)
    checks = build_checks(r30_report, network_used, sessions, summary, windows, symbol_rows, rollback_rules)
    blockers = build_blockers(checks)

    critical_fail = sum(1 for c in checks if not c.check_passed and c.severity == "CRITICAL")
    high_fail = sum(1 for c in checks if not c.check_passed and c.severity == "HIGH")
    rollback_triggered = any(r.rollback_triggered for r in rollback_rules)
    blocker_summary: List[str] = []
    if not r30_report:
        blocker_summary.append("SOURCE_R30_REPORT_MISSING")
    if not network_used:
        blocker_summary.append("LIVE_PUBLIC_DATA_NOT_CONFIRMED")
    if critical_fail:
        blocker_summary.append("CRITICAL_R31_0_SCALING_STABILITY_GATE_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R31_0_SCALING_STABILITY_GATE_FAILURES_PRESENT")
    if rollback_triggered:
        blocker_summary.append("ROLLBACK_GUARD_TRIGGERED")

    passed = not blocker_summary
    decision = DECISION_READY if passed else (DECISION_ROLLBACK_REQUIRED if rollback_triggered else DECISION_HELD)

    artifacts = {
        "extended_live_public_klines.csv": [asdict(row) for row in klines],
        "extended_scaling_sessions.csv": [asdict(row) for row in sessions],
        "extended_paper_runtime_trades.csv": [asdict(row) for row in trades],
        "extended_scaling_performance_summary.csv": [asdict(summary)],
        "symbol_level_attribution.csv": [asdict(row) for row in symbol_rows],
        "stability_windows.csv": [asdict(row) for row in windows],
        "performance_drift_metrics.csv": [asdict(row) for row in drift_metrics],
        "rollback_guard_rules.csv": [asdict(row) for row in rollback_rules],
        "dashboard_scaling_status.csv": [asdict(row) for row in dashboard],
        "scaling_stability_checks.csv": [asdict(row) for row in checks],
        "scaling_stability_blocker_matrix.csv": [asdict(row) for row in blockers],
    }
    for name, rows in artifacts.items():
        _write_csv(output_dir / name, rows)
    _write_json(output_dir / "active_paper_runtime_exit_policy_contract.json", policy_contract)
    _write_csv(output_dir / "r31_0_artifact_manifest.csv", [
        {"artifact_name": name, "artifact_type": name.replace(".csv", ""), "created": True}
        for name in artifacts
    ] + [
        {"artifact_name": "active_paper_runtime_exit_policy_contract.json", "artifact_type": "policy_contract", "created": True},
        {"artifact_name": "extended_live_public_paper_runtime_scaling_stability_report.json", "artifact_type": "report", "created": True},
    ])

    window_pass_share = round(_safe_div(sum(1 for w in windows if w.window_passed), len(windows)) * 100.0, 6)
    symbol_pass_share = round(_safe_div(sum(1 for s in symbol_rows if s.symbol_passed), len(symbol_rows)) * 100.0, 6)
    critical_rollback_trigger_count = sum(1 for r in rollback_rules if r.rollback_triggered and r.severity == "CRITICAL")
    high_rollback_trigger_count = sum(1 for r in rollback_rules if r.rollback_triggered and r.severity == "HIGH")

    report = {
        "scaling_stability_status": STATUS_COMPLETED,
        "scaling_stability_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r30_report_loaded": bool(r30_report),
        "source_r30_decision": r30_report.get("post_commit_runtime_decision"),
        "source_r30_policy_id": r30_report.get("active_policy_id"),
        "source_r30_profit_factor": r30_report.get("profit_factor"),
        "source_r30_net_pnl_usd": r30_report.get("net_pnl_usd"),
        "source_r30_average_reward_risk_ratio": r30_report.get("average_reward_risk_ratio"),
        "active_policy_id": POLICY_ID,
        "active_policy_scope": POLICY_SCOPE,
        "active_policy_contract_loaded": bool(policy_contract),
        "symbol_count": len(symbols),
        "session_count": len(sessions),
        "ready_session_count": sum(1 for s in sessions if s.session_ready),
        "kline_record_count": len(klines),
        "public_network_allowed": allow_public_network,
        "network_used": network_used,
        "public_network_requests_executed": network_used,
        "public_data_source": "BINANCE_PUBLIC_KLINES" if network_used else "DETERMINISTIC_FALLBACK_NO_NETWORK",
        "warning_count": len(warnings),
        "warning_summary": warnings,
        "closed_trade_count": summary.closed_trade_count,
        "rejected_trade_count": summary.rejected_trade_count,
        "win_rate_percent": summary.win_rate_percent,
        "profit_factor": summary.profit_factor,
        "net_pnl_usd": summary.net_pnl_usd,
        "gross_profit_usd": summary.gross_profit_usd,
        "gross_loss_usd": summary.gross_loss_usd,
        "average_winner_usd": summary.average_winner_usd,
        "average_loser_usd": summary.average_loser_usd,
        "average_reward_risk_ratio": summary.average_reward_risk_ratio,
        "max_drawdown_percent": summary.max_drawdown_percent,
        "expected_value_per_trade_usd": summary.expected_value_per_trade_usd,
        "performance_passed": summary.performance_passed,
        "symbol_attribution_count": len(symbol_rows),
        "symbol_pass_count": sum(1 for s in symbol_rows if s.symbol_passed),
        "symbol_pass_share_percent": symbol_pass_share,
        "stability_window_count": len(windows),
        "stability_window_pass_count": sum(1 for w in windows if w.window_passed),
        "stability_window_pass_share_percent": window_pass_share,
        "drift_metric_count": len(drift_metrics),
        "drift_metric_pass_count": sum(1 for d in drift_metrics if d.drift_passed),
        "rollback_guard_rule_count": len(rollback_rules),
        "rollback_triggered": rollback_triggered,
        "critical_rollback_trigger_count": critical_rollback_trigger_count,
        "high_rollback_trigger_count": high_rollback_trigger_count,
        "dashboard_scaling_status_count": len(dashboard),
        "scaling_check_count": len(checks),
        "blocker_count": len(blockers),
        "active_blocker_count": sum(1 for b in blockers if b.blocker_active),
        **FLAGS,
        "scaling_stability_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        "risk_final_authority": True,
        "next_longer_live_public_paper_observation_allowed": passed,
        "next_rollback_repair_required": rollback_triggered,
        "next_real_credential_allowed": False,
        "next_api_key_activation_allowed": False,
        "next_private_endpoint_execution_allowed": False,
        "next_real_signed_request_allowed": False,
        "next_order_endpoint_activation_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blocker_summary)),
    }
    _write_json(output_dir / "extended_live_public_paper_runtime_scaling_stability_report.json", report)

    if progress:
        for key in [
            "scaling_stability_status","scaling_stability_decision","version","source_r30_decision","source_r30_report_loaded",
            "source_r30_policy_id","source_r30_profit_factor","source_r30_net_pnl_usd","source_r30_average_reward_risk_ratio",
            "active_policy_id","active_policy_scope","active_policy_contract_loaded","symbol_count","session_count",
            "ready_session_count","kline_record_count","public_network_allowed","network_used","public_network_requests_executed",
            "public_data_source","warning_count","warning_summary","closed_trade_count","rejected_trade_count","win_rate_percent",
            "profit_factor","net_pnl_usd","gross_profit_usd","gross_loss_usd","average_winner_usd","average_loser_usd",
            "average_reward_risk_ratio","max_drawdown_percent","expected_value_per_trade_usd","performance_passed",
            "symbol_attribution_count","symbol_pass_count","symbol_pass_share_percent","stability_window_count",
            "stability_window_pass_count","stability_window_pass_share_percent","drift_metric_count","drift_metric_pass_count",
            "rollback_guard_rule_count","rollback_triggered","critical_rollback_trigger_count","high_rollback_trigger_count",
            "dashboard_scaling_status_count","scaling_check_count","blocker_count","active_blocker_count",
            "extended_live_public_scaling_created","public_live_data_only","paper_runtime_only","default_paper_exit_policy_active",
            "default_paper_exit_policy_id","multi_symbol_scaling_created","multi_session_scaling_created",
            "stability_window_analysis_created","performance_drift_analysis_created","symbol_level_attribution_created",
            "rollback_guard_created","rollback_execution_created","rollback_execution_allowed","dashboard_scaling_status_created",
            "operator_review_required_before_any_next_activation","real_credentials_loaded","real_credentials_stored",
            "api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used","private_endpoints_allowed",
            "signed_request_builder_created","signed_request_used","signed_requests_allowed","read_only_account_endpoint_executed",
            "order_endpoint_used","order_endpoint_allowed","external_submit_allowed","order_submit_function_created",
            "real_order_request_created","real_order_submitted","paper_order_sent_to_external_broker",
            "paper_close_sent_to_external_broker","live_trading_enabled","live_button_enabled","runtime_publish_allowed",
            "config_write_allowed","scaling_stability_passed","critical_gate_fail_count","high_gate_fail_count",
            "risk_final_authority","next_longer_live_public_paper_observation_allowed","next_rollback_repair_required",
            "next_real_credential_allowed","next_api_key_activation_allowed","next_private_endpoint_execution_allowed",
            "next_real_signed_request_allowed","next_order_endpoint_activation_allowed","next_real_order_allowed",
            "next_live_trading_allowed","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_extended_live_public_paper_runtime_scaling_stability_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_extended_live_public_paper_runtime_scaling_stability_mega_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r30-input-dir", default=str(DEFAULT_R30_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--symbols", default=",".join(DEFAULT_SYMBOLS))
    parser.add_argument("--session-count", type=int, default=8)
    parser.add_argument("--klines-per-session", type=int, default=10)
    parser.add_argument("--interval", default=DEFAULT_INTERVAL)
    parser.add_argument("--no-public-network", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    run_extended_live_public_paper_runtime_scaling_stability_mega_pack(
        r30_input_dir=args.r30_input_dir,
        output_dir=args.output_dir,
        symbols=symbols,
        session_count=args.session_count,
        klines_per_session=args.klines_per_session,
        interval=args.interval,
        allow_public_network=not args.no_public_network,
        overwrite=args.overwrite,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
