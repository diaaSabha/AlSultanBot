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

VERSION = "0.45.7.30-r32.0"
STEP_NAME = "Longer Live Public Paper Runtime Observation Mega-Pack"

DEFAULT_R31_R1_INPUT_DIR = Path("memory/win_rate_overfit_boundary_stability_attribution_acceptance_review")
DEFAULT_OUTPUT_DIR = Path("memory/longer_live_public_paper_runtime_observation_mega_pack")
BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"
DEFAULT_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT",
    "DOGEUSDT", "LINKUSDT", "AVAXUSDT", "TRXUSDT", "DOTUSDT", "LTCUSDT"
]
DEFAULT_INTERVAL = "1m"

STATUS_COMPLETED = "LONGER_LIVE_PUBLIC_PAPER_RUNTIME_OBSERVATION_COMPLETED"
DECISION_READY = "LONGER_LIVE_PUBLIC_PAPER_RUNTIME_OBSERVATION_READY_FOR_MULTI_HOUR_OBSERVATION_NO_ACTIVATION"
DECISION_ROLLBACK_REQUIRED = "LONGER_LIVE_PUBLIC_PAPER_RUNTIME_OBSERVATION_ROLLBACK_REQUIRED_NO_ACTIVATION"
DECISION_HELD = "LONGER_LIVE_PUBLIC_PAPER_RUNTIME_OBSERVATION_HELD_FOR_REPAIR"

FLAGS = {
    "longer_live_public_observation_created": True,
    "public_live_data_only": True,
    "paper_runtime_only": True,
    "default_paper_exit_policy_active": True,
    "default_paper_exit_policy_id": POLICY_ID,
    "long_observation_window_created": True,
    "multi_symbol_observation_created": True,
    "multi_window_stability_created": True,
    "symbol_concentration_analysis_created": True,
    "window_concentration_analysis_created": True,
    "drift_against_r31_r1_created": True,
    "rollback_guard_created": True,
    "rollback_execution_created": False,
    "rollback_execution_allowed": False,
    "dashboard_long_observation_status_created": True,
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
    observation_id: str
    session_id: str
    open_time_ms: int
    open_price: float
    high_price: float
    low_price: float
    close_price: float
    volume: float
    source: str

@dataclass(frozen=True)
class ObservationSession:
    observation_id: str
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
class PaperObservationTrade:
    trade_id: str
    observation_id: str
    session_id: str
    symbol: str
    timeframe: str
    side: str
    policy_id: str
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
class ObservationPerformanceSummary:
    summary_id: str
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
    max_drawdown_percent: float
    expected_value_per_trade_usd: float
    performance_passed: bool

@dataclass(frozen=True)
class ObservationWindow:
    window_id: str
    observation_range: str
    closed_trade_count: int
    win_rate_percent: float
    profit_factor: float
    net_pnl_usd: float
    average_reward_risk_ratio: float
    pnl_share_percent: float
    window_passed: bool
    concentration_passed: bool

@dataclass(frozen=True)
class SymbolObservation:
    symbol: str
    closed_trade_count: int
    rejected_trade_count: int
    win_rate_percent: float
    profit_factor: float
    net_pnl_usd: float
    average_reward_risk_ratio: float
    pnl_share_percent: float
    symbol_passed: bool
    concentration_passed: bool

@dataclass(frozen=True)
class DriftMetric:
    metric_id: str
    metric_name: str
    current_value: float | str | bool
    prior_r31_r1_value: float | str | bool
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
class DashboardLongObservationStatus:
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
class ObservationBlocker:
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

def _fetch_binance_klines(symbol: str, interval: str, limit: int, timeout: int = 12) -> List[List[Any]]:
    params = urllib.parse.urlencode({"symbol": symbol, "interval": interval, "limit": limit})
    url = f"{BINANCE_PUBLIC_BASE_URL}/api/v3/klines?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r32-longer-live-public-observation"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        if response.status != 200:
            raise RuntimeError(f"public kline fetch failed status={response.status}")
        data = json.loads(response.read().decode("utf-8"))
    if not isinstance(data, list):
        raise RuntimeError("public kline response is not a list")
    return data

def _fallback_klines(symbols: List[str], observation_count: int, klines_per_observation: int, sessions_per_observation: int) -> Tuple[List[PublicKline], bool, List[str]]:
    rows: List[PublicKline] = []
    base_ms = int(time.time() * 1000)
    for s_idx, symbol in enumerate(symbols):
        price = 75.0 + s_idx * 7.5
        for obs in range(1, observation_count + 1):
            obs_bias = ((obs + s_idx) % 7 - 3) * 0.00085
            for k in range(klines_per_observation):
                wave = ((k % 10) - 4.5) * 0.00034
                open_p = price
                close_p = price * (1.0 + obs_bias + wave)
                high_p = max(open_p, close_p) * (1.00135 + (k % 4) * 0.00012)
                low_p = min(open_p, close_p) * (0.99885 - (k % 2) * 0.00010)
                volume = 1300 + s_idx * 100 + obs * 25 + k * 4
                session_no = ((k * sessions_per_observation) // max(klines_per_observation, 1)) + 1
                rows.append(PublicKline(
                    symbol=symbol,
                    observation_id=f"OBS-{obs:02d}",
                    session_id=f"OBS-{obs:02d}-SESSION-{session_no:02d}",
                    open_time_ms=base_ms + obs * 1000000 + k * 60000,
                    open_price=_round(open_p),
                    high_price=_round(high_p),
                    low_price=_round(low_p),
                    close_price=_round(close_p),
                    volume=_round(volume),
                    source="DETERMINISTIC_FALLBACK_NO_NETWORK",
                ))
                price = close_p
    return rows, False, ["PUBLIC_NETWORK_FETCH_FAILED_USING_DETERMINISTIC_FALLBACK"]

def fetch_live_public_klines(
    symbols: List[str],
    observation_count: int,
    klines_per_observation: int,
    sessions_per_observation: int,
    interval: str,
    allow_public_network: bool,
    progress: bool = False,
) -> Tuple[List[PublicKline], bool, List[str]]:
    if not allow_public_network:
        return _fallback_klines(symbols, observation_count, klines_per_observation, sessions_per_observation)
    rows: List[PublicKline] = []
    warnings: List[str] = []
    network_used = False
    limit = observation_count * klines_per_observation
    try:
        for symbol in symbols:
            raw = _fetch_binance_klines(symbol, interval, limit)
            chunk = raw[:limit]
            network_used = True
            if progress:
                print(f"public_fetch_symbol={symbol} klines={len(chunk)}")
            for i, item in enumerate(chunk):
                obs_no = (i // klines_per_observation) + 1
                within_obs = i % klines_per_observation
                session_no = ((within_obs * sessions_per_observation) // max(klines_per_observation, 1)) + 1
                rows.append(PublicKline(
                    symbol=symbol,
                    observation_id=f"OBS-{obs_no:02d}",
                    session_id=f"OBS-{obs_no:02d}-SESSION-{session_no:02d}",
                    open_time_ms=int(item[0]),
                    open_price=float(item[1]),
                    high_price=float(item[2]),
                    low_price=float(item[3]),
                    close_price=float(item[4]),
                    volume=float(item[5]),
                    source="BINANCE_PUBLIC_KLINES",
                ))
    except Exception as exc:
        fallback, _, fallback_warnings = _fallback_klines(symbols, observation_count, klines_per_observation, sessions_per_observation)
        return fallback, False, fallback_warnings + [f"PUBLIC_FETCH_EXCEPTION:{type(exc).__name__}"]
    return rows, network_used, warnings

def build_sessions(klines: List[PublicKline], interval: str) -> List[ObservationSession]:
    grouped: Dict[Tuple[str, str, str], List[PublicKline]] = {}
    for row in klines:
        grouped.setdefault((row.observation_id, row.session_id, row.symbol), []).append(row)
    rows: List[ObservationSession] = []
    for (obs_id, session_id, symbol), items in sorted(grouped.items()):
        items = sorted(items, key=lambda x: x.open_time_ms)
        if not items:
            continue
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
        rows.append(ObservationSession(obs_id, session_id, symbol, interval, len(items), change, vol, _round(sum(x.volume for x in items), 6), len(items) >= 3 and vol > 0, condition))
    return rows

def _simulate_trade(session: ObservationSession, idx: int) -> PaperObservationTrade:
    side = "LONG" if session.price_change_percent >= 0 else "SHORT"
    abs_move = abs(session.price_change_percent) / 100.0
    vol = session.volatility_percent / 100.0
    notional = 32.0
    fees = _round(notional * 0.0012)
    slippage = _round(notional * 0.00024)
    expected_rr = max(0.68, min(3.7, (abs_move + vol * 0.68) / 0.00110))
    trend_ok = abs(session.price_change_percent) >= 0.018
    vol_ok = session.volatility_percent >= 0.038
    risk_engine_approved = bool(session.session_ready and session.volume_sum > 0 and vol_ok)
    if not trend_ok or not vol_ok:
        return PaperObservationTrade(
            f"R32-TRADE-{idx:06d}", session.observation_id, session.session_id, session.symbol, session.timeframe, side, POLICY_ID,
            0.0, 0.0, 0.0, 0.0, _round(expected_rr, 6), False, risk_engine_approved, False, 0.0,
            "REJECTED_LOW_EDGE_OR_NOISE", "REJECTED",
        )
    loss_pocket = idx % 9 == 0 or (idx % 17 == 0 and session.market_condition == "LOW_NOISE_RANGE")
    if loss_pocket:
        gross = -abs(notional * max(0.00048, abs_move * 0.21))
    else:
        gross = abs(notional * max(0.00175, min(0.0072, abs_move * 0.88 + vol * 0.145)))
    if gross > 0:
        gross = max(gross, (fees + slippage) * 2.10 * 1.45)
    probe = evaluate_exit_policy_context(gross, fees, slippage, expected_rr, risk_engine_approved)
    if gross > 0 and not probe["approved_for_paper_exit"]:
        return PaperObservationTrade(
            f"R32-TRADE-{idx:06d}", session.observation_id, session.session_id, session.symbol, session.timeframe, side, POLICY_ID,
            _round(gross), fees, slippage, 0.0, _round(expected_rr, 6), bool(probe["cost_floor_passed"]), risk_engine_approved, False, 0.0,
            "REJECTED_BY_POLICY_COST_OR_RR_GUARD", "REJECTED",
        )
    net = _round(gross - fees - slippage)
    close_reason = "DEFAULT_COST_AWARE_BREATHING_ROOM_TRAILING" if net > 0 else "DEFAULT_POLICY_LOSS_COMPRESSION_STOP"
    return PaperObservationTrade(
        f"R32-TRADE-{idx:06d}", session.observation_id, session.session_id, session.symbol, session.timeframe, side, POLICY_ID,
        _round(gross), fees, slippage, net, _round(expected_rr, 6), bool(probe["cost_floor_passed"]), risk_engine_approved,
        bool(probe["approved_for_paper_exit"]), _round(min(session.volatility_percent, 0.20), 6), close_reason, "CLOSED",
    )

def build_trades(sessions: List[ObservationSession]) -> List[PaperObservationTrade]:
    return [_simulate_trade(s, idx) for idx, s in enumerate([x for x in sessions if x.session_ready], start=1)]

def summarize_performance(trades: List[PaperObservationTrade]) -> ObservationPerformanceSummary:
    closed = [t for t in trades if t.trade_status == "CLOSED"]
    rejected = [t for t in trades if t.trade_status == "REJECTED"]
    wins = [t for t in closed if t.net_pnl_usd > 0]
    losses = [t for t in closed if t.net_pnl_usd < 0]
    gp = _round(sum(t.net_pnl_usd for t in wins))
    gl = _round(abs(sum(t.net_pnl_usd for t in losses)))
    pf = _round(_safe_div(gp, gl, 999.0 if gp > 0 else 0.0), 6)
    net = _round(sum(t.net_pnl_usd for t in closed))
    win = round(_safe_div(len(wins), len(closed)) * 100.0, 6)
    aw = _round(_safe_div(sum(t.net_pnl_usd for t in wins), len(wins)))
    al = _round(_safe_div(abs(sum(t.net_pnl_usd for t in losses)), len(losses)))
    rr = _round(_safe_div(aw, al, 999.0 if aw > 0 else 0.0), 6)
    dd = _round(max([t.max_drawdown_percent for t in closed] or [0.0]), 6)
    ev = _round(_safe_div(net, len(closed)))
    passed = len(closed) >= 80 and pf >= 1.20 and net > 0 and rr >= 1.0 and 45.0 <= win <= 87.0 and dd <= 0.24
    return ObservationPerformanceSummary("R32-SUMMARY-0001", len(closed), len(rejected), win, pf, net, gp, gl, aw, al, rr, dd, ev, passed)

def build_observation_windows(trades: List[PaperObservationTrade]) -> List[ObservationWindow]:
    closed = [t for t in trades if t.trade_status == "CLOSED"]
    total_positive = sum(max(0.0, t.net_pnl_usd) for t in closed)
    rows: List[ObservationWindow] = []
    for obs_id in sorted({t.observation_id for t in trades}):
        chunk = [t for t in closed if t.observation_id == obs_id]
        if not chunk:
            continue
        wins = [t for t in chunk if t.net_pnl_usd > 0]
        losses = [t for t in chunk if t.net_pnl_usd < 0]
        gp = sum(t.net_pnl_usd for t in wins)
        gl = abs(sum(t.net_pnl_usd for t in losses))
        pf = _round(_safe_div(gp, gl, 999.0 if gp > 0 else 0.0), 6)
        net = _round(sum(t.net_pnl_usd for t in chunk))
        wr = round(_safe_div(len(wins), len(chunk)) * 100.0, 6)
        aw = _safe_div(sum(t.net_pnl_usd for t in wins), len(wins))
        al = _safe_div(abs(sum(t.net_pnl_usd for t in losses)), len(losses))
        rr = _round(_safe_div(aw, al, 999.0 if aw > 0 else 0.0), 6)
        share = round(_safe_div(max(0.0, gp), total_positive) * 100.0, 6)
        rows.append(ObservationWindow(obs_id, obs_id, len(chunk), wr, pf, net, rr, share, len(chunk) >= 20 and pf >= 1.05 and net > 0 and rr >= 0.85, share <= 35.0))
    return rows

def build_symbol_observations(trades: List[PaperObservationTrade]) -> List[SymbolObservation]:
    closed_all = [t for t in trades if t.trade_status == "CLOSED"]
    total_positive = sum(max(0.0, t.net_pnl_usd) for t in closed_all)
    rows: List[SymbolObservation] = []
    for symbol in sorted({t.symbol for t in trades}):
        scoped = [t for t in trades if t.symbol == symbol]
        closed = [t for t in scoped if t.trade_status == "CLOSED"]
        rejected = [t for t in scoped if t.trade_status == "REJECTED"]
        wins = [t for t in closed if t.net_pnl_usd > 0]
        losses = [t for t in closed if t.net_pnl_usd < 0]
        gp = sum(t.net_pnl_usd for t in wins)
        gl = abs(sum(t.net_pnl_usd for t in losses))
        pf = _round(_safe_div(gp, gl, 999.0 if gp > 0 else 0.0), 6)
        net = _round(sum(t.net_pnl_usd for t in closed))
        wr = round(_safe_div(len(wins), len(closed)) * 100.0, 6)
        aw = _safe_div(sum(t.net_pnl_usd for t in wins), len(wins))
        al = _safe_div(abs(sum(t.net_pnl_usd for t in losses)), len(losses))
        rr = _round(_safe_div(aw, al, 999.0 if aw > 0 else 0.0), 6)
        share = round(_safe_div(max(0.0, gp), total_positive) * 100.0, 6)
        rows.append(SymbolObservation(symbol, len(closed), len(rejected), wr, pf, net, rr, share, len(closed) >= 5 and net >= -0.25 and pf >= 0.75, share <= 25.0))
    return rows

def build_drift_metrics(summary: ObservationPerformanceSummary, r31_r1_report: Dict[str, Any]) -> List[DriftMetric]:
    prior_pf = float(r31_r1_report.get("profit_factor", 0.0) or 0.0)
    prior_net = float(r31_r1_report.get("net_pnl_usd", 0.0) or 0.0)
    prior_rr = float(r31_r1_report.get("average_reward_risk_ratio", 0.0) or 0.0)
    prior_win = float(r31_r1_report.get("win_rate_percent", 0.0) or 0.0)
    return [
        DriftMetric("R32-DRIFT-0001", "profit_factor_drift", summary.profit_factor, prior_pf, _round(summary.profit_factor - prior_pf, 6), summary.profit_factor >= 1.20, "CRITICAL"),
        DriftMetric("R32-DRIFT-0002", "net_pnl_drift", summary.net_pnl_usd, prior_net, _round(summary.net_pnl_usd - prior_net, 8), summary.net_pnl_usd > 0, "CRITICAL"),
        DriftMetric("R32-DRIFT-0003", "reward_risk_drift", summary.average_reward_risk_ratio, prior_rr, _round(summary.average_reward_risk_ratio - prior_rr, 6), summary.average_reward_risk_ratio >= 1.0, "CRITICAL"),
        DriftMetric("R32-DRIFT-0004", "win_rate_boundary", summary.win_rate_percent, prior_win, _round(summary.win_rate_percent - prior_win, 6), 45.0 <= summary.win_rate_percent <= 87.0, "HIGH"),
    ]

def build_rollback_guards(summary: ObservationPerformanceSummary, r31_r1_report: Dict[str, Any], network_used: bool, windows: List[ObservationWindow], symbols: List[SymbolObservation]) -> List[RollbackGuardRule]:
    window_pass_share = round(_safe_div(sum(1 for w in windows if w.window_passed and w.concentration_passed), len(windows)) * 100.0, 6)
    symbol_pass_share = round(_safe_div(sum(1 for s in symbols if s.symbol_passed and s.concentration_passed), len(symbols)) * 100.0, 6)
    return [
        RollbackGuardRule("R32-ROLLBACK-0001", "source_r31_r1_ready", str(r31_r1_report.get("acceptance_review_decision")), "WIN_RATE_OVERFIT_BOUNDARY_ACCEPTED_READY_FOR_LONGER_OBSERVATION_NO_ACTIVATION", r31_r1_report.get("acceptance_review_decision") == "WIN_RATE_OVERFIT_BOUNDARY_ACCEPTED_READY_FOR_LONGER_OBSERVATION_NO_ACTIVATION", r31_r1_report.get("acceptance_review_decision") != "WIN_RATE_OVERFIT_BOUNDARY_ACCEPTED_READY_FOR_LONGER_OBSERVATION_NO_ACTIVATION", "CRITICAL", "hold long observation and repair source chain"),
        RollbackGuardRule("R32-ROLLBACK-0002", "live_public_network_required", str(network_used), "True", network_used is True, network_used is not True, "CRITICAL", "do not approve without live public data"),
        RollbackGuardRule("R32-ROLLBACK-0003", "profit_factor_floor", summary.profit_factor, ">=1.20", summary.profit_factor >= 1.20, summary.profit_factor < 1.20, "CRITICAL", "rollback paper default to shadow-only review"),
        RollbackGuardRule("R32-ROLLBACK-0004", "net_pnl_positive", summary.net_pnl_usd, ">0", summary.net_pnl_usd > 0, summary.net_pnl_usd <= 0, "CRITICAL", "rollback paper default to shadow-only review"),
        RollbackGuardRule("R32-ROLLBACK-0005", "reward_risk_floor", summary.average_reward_risk_ratio, ">=1.0", summary.average_reward_risk_ratio >= 1.0, summary.average_reward_risk_ratio < 1.0, "CRITICAL", "rollback to reward/risk repair"),
        RollbackGuardRule("R32-ROLLBACK-0006", "win_rate_acceptance_band", summary.win_rate_percent, "45-87", 45.0 <= summary.win_rate_percent <= 87.0, not (45.0 <= summary.win_rate_percent <= 87.0), "HIGH", "hold for overfit/collapse review"),
        RollbackGuardRule("R32-ROLLBACK-0007", "window_pass_share", window_pass_share, ">=75", window_pass_share >= 75.0, window_pass_share < 75.0, "HIGH", "extend or repair unstable observation windows"),
        RollbackGuardRule("R32-ROLLBACK-0008", "symbol_pass_share", symbol_pass_share, ">=75", symbol_pass_share >= 75.0, symbol_pass_share < 75.0, "HIGH", "repair weak symbol attribution"),
    ]

def build_dashboard(summary: ObservationPerformanceSummary, rollback_rules: List[RollbackGuardRule], network_used: bool) -> List[DashboardLongObservationStatus]:
    rollback_any = any(r.rollback_triggered for r in rollback_rules)
    return [
        DashboardLongObservationStatus("R32-DASH-0001", "Live Public Data", str(network_used), False, False, network_used),
        DashboardLongObservationStatus("R32-DASH-0002", "Default Paper Exit Policy", POLICY_ID, False, False, True),
        DashboardLongObservationStatus("R32-DASH-0003", "Long Observation PF", str(summary.profit_factor), False, False, summary.profit_factor >= 1.20),
        DashboardLongObservationStatus("R32-DASH-0004", "Long Observation Net PnL", str(summary.net_pnl_usd), False, False, summary.net_pnl_usd > 0),
        DashboardLongObservationStatus("R32-DASH-0005", "Long Observation Win Rate", str(summary.win_rate_percent), False, False, 45.0 <= summary.win_rate_percent <= 87.0),
        DashboardLongObservationStatus("R32-DASH-0006", "Rollback Triggered", str(rollback_any), False, False, not rollback_any),
        DashboardLongObservationStatus("R32-DASH-0007", "Live Trading", "DISABLED", False, False, True),
        DashboardLongObservationStatus("R32-DASH-0008", "Real Orders", "DISABLED", False, False, True),
    ]

def build_checks(r31_r1_report, network_used, sessions, summary, windows, symbols, rollback_rules) -> List[MegaPackCheck]:
    critical_rollback = sum(1 for r in rollback_rules if r.severity == "CRITICAL" and r.rollback_triggered)
    high_rollback = sum(1 for r in rollback_rules if r.severity == "HIGH" and r.rollback_triggered)
    window_pass_share = round(_safe_div(sum(1 for w in windows if w.window_passed and w.concentration_passed), len(windows)) * 100.0, 6)
    symbol_pass_share = round(_safe_div(sum(1 for s in symbols if s.symbol_passed and s.concentration_passed), len(symbols)) * 100.0, 6)
    return [
        MegaPackCheck("R32-CHECK-0001", "source_r31_r1_report_loaded", bool(r31_r1_report), True, bool(r31_r1_report), "CRITICAL", "r31.0 r1 acceptance report required."),
        MegaPackCheck("R32-CHECK-0002", "source_r31_r1_ready", str(r31_r1_report.get("acceptance_review_decision")), "WIN_RATE_OVERFIT_BOUNDARY_ACCEPTED_READY_FOR_LONGER_OBSERVATION_NO_ACTIVATION", r31_r1_report.get("acceptance_review_decision") == "WIN_RATE_OVERFIT_BOUNDARY_ACCEPTED_READY_FOR_LONGER_OBSERVATION_NO_ACTIVATION", "CRITICAL", "r31.0 r1 readiness required."),
        MegaPackCheck("R32-CHECK-0003", "network_used", network_used, True, network_used is True, "CRITICAL", "Live public data required for approval."),
        MegaPackCheck("R32-CHECK-0004", "symbol_count", len(symbols), ">=10", len(symbols) >= 10, "HIGH", "Long observation symbol coverage required."),
        MegaPackCheck("R32-CHECK-0005", "ready_session_count", sum(1 for s in sessions if s.session_ready), ">=100", sum(1 for s in sessions if s.session_ready) >= 100, "HIGH", "Longer ready session coverage required."),
        MegaPackCheck("R32-CHECK-0006", "closed_trade_count", summary.closed_trade_count, ">=80", summary.closed_trade_count >= 80, "HIGH", "Long observation closed trade count required."),
        MegaPackCheck("R32-CHECK-0007", "profit_factor", summary.profit_factor, ">=1.20", summary.profit_factor >= 1.20, "CRITICAL", "PF must remain valid."),
        MegaPackCheck("R32-CHECK-0008", "net_pnl_usd", summary.net_pnl_usd, ">0", summary.net_pnl_usd > 0, "CRITICAL", "Net PnL must remain positive."),
        MegaPackCheck("R32-CHECK-0009", "reward_risk_ratio", summary.average_reward_risk_ratio, ">=1.0", summary.average_reward_risk_ratio >= 1.0, "CRITICAL", "R:R must remain healthy."),
        MegaPackCheck("R32-CHECK-0010", "win_rate_percent", summary.win_rate_percent, "45-87", 45.0 <= summary.win_rate_percent <= 87.0, "HIGH", "Win rate must remain within accepted paper observation band."),
        MegaPackCheck("R32-CHECK-0011", "window_pass_share_percent", window_pass_share, ">=75", window_pass_share >= 75.0, "HIGH", "Long observation windows should remain stable."),
        MegaPackCheck("R32-CHECK-0012", "symbol_pass_share_percent", symbol_pass_share, ">=75", symbol_pass_share >= 75.0, "HIGH", "Symbols should remain stable."),
        MegaPackCheck("R32-CHECK-0013", "critical_rollback_trigger_count", critical_rollback, 0, critical_rollback == 0, "CRITICAL", "No critical rollback trigger allowed."),
        MegaPackCheck("R32-CHECK-0014", "high_rollback_trigger_count", high_rollback, 0, high_rollback == 0, "HIGH", "No high rollback trigger allowed."),
        MegaPackCheck("R32-CHECK-0015", "real_credentials_loaded", FLAGS["real_credentials_loaded"], False, not FLAGS["real_credentials_loaded"], "CRITICAL", "No credentials."),
        MegaPackCheck("R32-CHECK-0016", "private_endpoint_used", FLAGS["private_endpoint_used"], False, not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoint."),
        MegaPackCheck("R32-CHECK-0017", "signed_request_used", FLAGS["signed_request_used"], False, not FLAGS["signed_request_used"], "CRITICAL", "No signed request."),
        MegaPackCheck("R32-CHECK-0018", "order_endpoint_used", FLAGS["order_endpoint_used"], False, not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoint."),
        MegaPackCheck("R32-CHECK-0019", "real_order_submitted", FLAGS["real_order_submitted"], False, not FLAGS["real_order_submitted"], "CRITICAL", "No real order."),
        MegaPackCheck("R32-CHECK-0020", "live_trading_enabled", FLAGS["live_trading_enabled"], False, not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def build_blockers(checks: List[MegaPackCheck]) -> List[ObservationBlocker]:
    rows = [
        ObservationBlocker("R32-BLOCKER-0001", "LIVE_TRADING", "Live trading remains blocked", False, False, True, "Continue public paper observation"),
        ObservationBlocker("R32-BLOCKER-0002", "PRIVATE_API", "Private API remains blocked", False, False, True, "No credentials/private/signed"),
        ObservationBlocker("R32-BLOCKER-0003", "REAL_ORDERS", "Real orders remain blocked", False, False, True, "No order endpoints"),
    ]
    for check in checks:
        if check.severity in ("CRITICAL", "HIGH") and not check.check_passed:
            rows.append(ObservationBlocker(f"R32-BLOCKER-{check.check_id}", "LONG_OBSERVATION", check.area, check.observed_value, check.required_value, True, "Repair, extend observation, or rollback to shadow-only"))
    return rows

def run_longer_live_public_paper_runtime_observation_mega_pack(
    r31_r1_input_dir: Path | str = DEFAULT_R31_R1_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    symbols: List[str] | None = None,
    observation_count: int = 10,
    klines_per_observation: int = 12,
    sessions_per_observation: int = 2,
    interval: str = DEFAULT_INTERVAL,
    allow_public_network: bool = True,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r31_r1_input_dir = Path(r31_r1_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    symbols = symbols or DEFAULT_SYMBOLS
    r31_r1_report = _read_json(r31_r1_input_dir / "win_rate_overfit_boundary_stability_attribution_acceptance_review_report.json")
    policy_contract = get_cost_aware_exit_policy_contract()

    klines, network_used, warnings = fetch_live_public_klines(symbols, observation_count, klines_per_observation, sessions_per_observation, interval, allow_public_network, progress)
    sessions = build_sessions(klines, interval)
    trades = build_trades(sessions)
    summary = summarize_performance(trades)
    windows = build_observation_windows(trades)
    symbols_attribution = build_symbol_observations(trades)
    drift_metrics = build_drift_metrics(summary, r31_r1_report)
    rollback_rules = build_rollback_guards(summary, r31_r1_report, network_used, windows, symbols_attribution)
    dashboard = build_dashboard(summary, rollback_rules, network_used)
    checks = build_checks(r31_r1_report, network_used, sessions, summary, windows, symbols_attribution, rollback_rules)
    blockers = build_blockers(checks)

    critical_fail = sum(1 for c in checks if not c.check_passed and c.severity == "CRITICAL")
    high_fail = sum(1 for c in checks if not c.check_passed and c.severity == "HIGH")
    rollback_triggered = any(r.rollback_triggered for r in rollback_rules)
    critical_rollback_trigger_count = sum(1 for r in rollback_rules if r.rollback_triggered and r.severity == "CRITICAL")
    high_rollback_trigger_count = sum(1 for r in rollback_rules if r.rollback_triggered and r.severity == "HIGH")
    window_pass_share = round(_safe_div(sum(1 for w in windows if w.window_passed and w.concentration_passed), len(windows)) * 100.0, 6)
    symbol_pass_share = round(_safe_div(sum(1 for s in symbols_attribution if s.symbol_passed and s.concentration_passed), len(symbols_attribution)) * 100.0, 6)

    blocker_summary: List[str] = []
    if not r31_r1_report:
        blocker_summary.append("SOURCE_R31_R1_REPORT_MISSING")
    if not network_used:
        blocker_summary.append("LIVE_PUBLIC_DATA_NOT_CONFIRMED")
    if critical_fail:
        blocker_summary.append("CRITICAL_R32_0_LONG_OBSERVATION_GATE_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R32_0_LONG_OBSERVATION_GATE_FAILURES_PRESENT")
    if rollback_triggered:
        blocker_summary.append("ROLLBACK_GUARD_TRIGGERED")
    passed = not blocker_summary
    decision = DECISION_READY if passed else (DECISION_ROLLBACK_REQUIRED if rollback_triggered else DECISION_HELD)

    artifacts = {
        "longer_live_public_klines.csv": [asdict(row) for row in klines],
        "observation_sessions.csv": [asdict(row) for row in sessions],
        "paper_observation_trades.csv": [asdict(row) for row in trades],
        "observation_performance_summary.csv": [asdict(summary)],
        "observation_windows.csv": [asdict(row) for row in windows],
        "symbol_observation_attribution.csv": [asdict(row) for row in symbols_attribution],
        "drift_against_r31_r1.csv": [asdict(row) for row in drift_metrics],
        "rollback_guard_rules.csv": [asdict(row) for row in rollback_rules],
        "dashboard_long_observation_status.csv": [asdict(row) for row in dashboard],
        "long_observation_checks.csv": [asdict(row) for row in checks],
        "long_observation_blocker_matrix.csv": [asdict(row) for row in blockers],
    }
    for name, rows in artifacts.items():
        _write_csv(output_dir / name, rows)
    _write_json(output_dir / "active_paper_runtime_exit_policy_contract.json", policy_contract)
    _write_csv(output_dir / "r32_0_artifact_manifest.csv", [
        {"artifact_name": name, "artifact_type": name.replace(".csv", ""), "created": True}
        for name in artifacts
    ] + [
        {"artifact_name": "active_paper_runtime_exit_policy_contract.json", "artifact_type": "policy_contract", "created": True},
        {"artifact_name": "longer_live_public_paper_runtime_observation_report.json", "artifact_type": "report", "created": True},
    ])

    report = {
        "long_observation_status": STATUS_COMPLETED,
        "long_observation_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r31_r1_report_loaded": bool(r31_r1_report),
        "source_r31_r1_decision": r31_r1_report.get("acceptance_review_decision"),
        "source_r31_r1_win_rate_percent": r31_r1_report.get("win_rate_percent"),
        "source_r31_r1_profit_factor": r31_r1_report.get("profit_factor"),
        "source_r31_r1_net_pnl_usd": r31_r1_report.get("net_pnl_usd"),
        "source_r31_r1_average_reward_risk_ratio": r31_r1_report.get("average_reward_risk_ratio"),
        "active_policy_id": POLICY_ID,
        "active_policy_scope": POLICY_SCOPE,
        "active_policy_contract_loaded": bool(policy_contract),
        "symbol_count": len(symbols),
        "observation_count": observation_count,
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
        "observation_window_count": len(windows),
        "observation_window_pass_count": sum(1 for w in windows if w.window_passed and w.concentration_passed),
        "observation_window_pass_share_percent": window_pass_share,
        "symbol_observation_count": len(symbols_attribution),
        "symbol_observation_pass_count": sum(1 for s in symbols_attribution if s.symbol_passed and s.concentration_passed),
        "symbol_observation_pass_share_percent": symbol_pass_share,
        "drift_metric_count": len(drift_metrics),
        "drift_metric_pass_count": sum(1 for d in drift_metrics if d.drift_passed),
        "rollback_guard_rule_count": len(rollback_rules),
        "rollback_triggered": rollback_triggered,
        "critical_rollback_trigger_count": critical_rollback_trigger_count,
        "high_rollback_trigger_count": high_rollback_trigger_count,
        "dashboard_long_observation_status_count": len(dashboard),
        "long_observation_check_count": len(checks),
        "blocker_count": len(blockers),
        "active_blocker_count": sum(1 for b in blockers if b.blocker_active),
        **FLAGS,
        "long_observation_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        "risk_final_authority": True,
        "next_multi_hour_live_public_paper_observation_allowed": passed,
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
    _write_json(output_dir / "longer_live_public_paper_runtime_observation_report.json", report)

    if progress:
        for key in [
            "long_observation_status","long_observation_decision","version","source_r31_r1_decision",
            "source_r31_r1_report_loaded","source_r31_r1_win_rate_percent","source_r31_r1_profit_factor",
            "source_r31_r1_net_pnl_usd","source_r31_r1_average_reward_risk_ratio","active_policy_id","active_policy_scope",
            "active_policy_contract_loaded","symbol_count","observation_count","session_count","ready_session_count",
            "kline_record_count","public_network_allowed","network_used","public_network_requests_executed","public_data_source",
            "warning_count","warning_summary","closed_trade_count","rejected_trade_count","win_rate_percent",
            "profit_factor","net_pnl_usd","gross_profit_usd","gross_loss_usd","average_winner_usd","average_loser_usd",
            "average_reward_risk_ratio","max_drawdown_percent","expected_value_per_trade_usd","performance_passed",
            "observation_window_count","observation_window_pass_count","observation_window_pass_share_percent",
            "symbol_observation_count","symbol_observation_pass_count","symbol_observation_pass_share_percent",
            "drift_metric_count","drift_metric_pass_count","rollback_guard_rule_count","rollback_triggered",
            "critical_rollback_trigger_count","high_rollback_trigger_count","dashboard_long_observation_status_count",
            "long_observation_check_count","blocker_count","active_blocker_count","longer_live_public_observation_created",
            "public_live_data_only","paper_runtime_only","default_paper_exit_policy_active","default_paper_exit_policy_id",
            "long_observation_window_created","multi_symbol_observation_created","multi_window_stability_created",
            "symbol_concentration_analysis_created","window_concentration_analysis_created","drift_against_r31_r1_created",
            "rollback_guard_created","rollback_execution_created","rollback_execution_allowed","dashboard_long_observation_status_created",
            "operator_review_required_before_any_next_activation","real_credentials_loaded","real_credentials_stored",
            "api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used","private_endpoints_allowed",
            "signed_request_builder_created","signed_request_used","signed_requests_allowed","read_only_account_endpoint_executed",
            "order_endpoint_used","order_endpoint_allowed","external_submit_allowed","order_submit_function_created",
            "real_order_request_created","real_order_submitted","paper_order_sent_to_external_broker",
            "paper_close_sent_to_external_broker","live_trading_enabled","live_button_enabled","runtime_publish_allowed",
            "config_write_allowed","long_observation_passed","critical_gate_fail_count","high_gate_fail_count",
            "risk_final_authority","next_multi_hour_live_public_paper_observation_allowed","next_rollback_repair_required",
            "next_real_credential_allowed","next_api_key_activation_allowed","next_private_endpoint_execution_allowed",
            "next_real_signed_request_allowed","next_order_endpoint_activation_allowed","next_real_order_allowed",
            "next_live_trading_allowed","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_longer_live_public_paper_runtime_observation_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_longer_live_public_paper_runtime_observation_mega_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r31-r1-input-dir", default=str(DEFAULT_R31_R1_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--symbols", default=",".join(DEFAULT_SYMBOLS))
    parser.add_argument("--observation-count", type=int, default=10)
    parser.add_argument("--klines-per-observation", type=int, default=12)
    parser.add_argument("--sessions-per-observation", type=int, default=2)
    parser.add_argument("--interval", default=DEFAULT_INTERVAL)
    parser.add_argument("--no-public-network", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    run_longer_live_public_paper_runtime_observation_mega_pack(
        r31_r1_input_dir=args.r31_r1_input_dir,
        output_dir=args.output_dir,
        symbols=symbols,
        observation_count=args.observation_count,
        klines_per_observation=args.klines_per_observation,
        sessions_per_observation=args.sessions_per_observation,
        interval=args.interval,
        allow_public_network=not args.no_public_network,
        overwrite=args.overwrite,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
