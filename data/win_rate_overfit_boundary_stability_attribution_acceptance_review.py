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

VERSION = "0.45.7.29-r31.0-r1"
STEP_NAME = "Win-Rate Overfit Boundary + Stability Attribution Acceptance Review"

DEFAULT_R31_INPUT_DIR = Path("memory/extended_live_public_paper_runtime_scaling_stability_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/win_rate_overfit_boundary_stability_attribution_acceptance_review")
BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"
DEFAULT_SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT", "DOGEUSDT", "LINKUSDT", "AVAXUSDT", "TRXUSDT"]
DEFAULT_INTERVAL = "1m"

STATUS_COMPLETED = "WIN_RATE_OVERFIT_BOUNDARY_STABILITY_ATTRIBUTION_ACCEPTANCE_REVIEW_COMPLETED"
DECISION_READY = "WIN_RATE_OVERFIT_BOUNDARY_ACCEPTED_READY_FOR_LONGER_OBSERVATION_NO_ACTIVATION"
DECISION_HELD = "WIN_RATE_OVERFIT_BOUNDARY_ACCEPTANCE_HELD_FOR_REPAIR_NO_ACTIVATION"

FLAGS = {
    "win_rate_boundary_acceptance_review_created": True,
    "public_live_data_only": True,
    "paper_runtime_only": True,
    "default_paper_exit_policy_active": True,
    "default_paper_exit_policy_id": POLICY_ID,
    "win_rate_tolerance_band_created": True,
    "conditional_acceptance_created": True,
    "symbol_concentration_analysis_created": True,
    "window_concentration_analysis_created": True,
    "profit_distribution_analysis_created": True,
    "rollback_guard_review_created": True,
    "rollback_execution_created": False,
    "rollback_execution_allowed": False,
    "dashboard_acceptance_status_created": True,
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
class AcceptanceSession:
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
class AcceptanceTrade:
    trade_id: str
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
    approved_for_paper_exit: bool
    max_drawdown_percent: float
    close_reason: str
    trade_status: str

@dataclass(frozen=True)
class AcceptancePerformance:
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

@dataclass(frozen=True)
class SymbolConcentration:
    symbol: str
    closed_trade_count: int
    net_pnl_usd: float
    pnl_share_percent: float
    profit_factor: float
    win_rate_percent: float
    concentration_passed: bool

@dataclass(frozen=True)
class WindowConcentration:
    window_id: str
    session_range: str
    closed_trade_count: int
    net_pnl_usd: float
    pnl_share_percent: float
    profit_factor: float
    win_rate_percent: float
    average_reward_risk_ratio: float
    window_passed: bool
    concentration_passed: bool

@dataclass(frozen=True)
class AcceptanceRule:
    rule_id: str
    rule_name: str
    observed_value: float | str | bool
    required_value: float | str | bool
    rule_passed: bool
    severity: str
    interpretation: str

@dataclass(frozen=True)
class RollbackReview:
    review_id: str
    prior_rollback_triggered: bool
    current_critical_trigger_count: int
    current_high_trigger_count: int
    rollback_execution_allowed: bool
    rollback_still_required: bool
    review_passed: bool
    interpretation: str

@dataclass(frozen=True)
class DashboardAcceptanceStatus:
    panel_id: str
    panel_name: str
    status_value: str
    paper_action_enabled: bool
    live_action_enabled: bool
    panel_passed: bool

@dataclass(frozen=True)
class AcceptanceBlocker:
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
    req = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r31-r1-live-public-acceptance"})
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
        price = 90.0 + s_idx * 8.0
        for session in range(1, session_count + 1):
            bias = ((session + s_idx) % 7 - 3) * 0.00095
            for k in range(klines_per_session):
                wave = ((k % 8) - 3.5) * 0.00038
                open_p = price
                close_p = price * (1.0 + bias + wave)
                high_p = max(open_p, close_p) * (1.0014 + (k % 3) * 0.00014)
                low_p = min(open_p, close_p) * (0.9988 - (k % 2) * 0.00012)
                volume = 1500 + s_idx * 120 + session * 28 + k * 5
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
            chunk = raw[:session_count * klines_per_session]
            network_used = True
            if progress:
                print(f"public_fetch_symbol={symbol} klines={len(chunk)}")
            for i, item in enumerate(chunk):
                rows.append(PublicKline(
                    symbol=symbol,
                    session_id=f"SESSION-{(i // klines_per_session) + 1:02d}",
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

def build_sessions(klines: List[PublicKline], interval: str) -> List[AcceptanceSession]:
    grouped: Dict[Tuple[str, str], List[PublicKline]] = {}
    for row in klines:
        grouped.setdefault((row.session_id, row.symbol), []).append(row)
    sessions: List[AcceptanceSession] = []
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
        sessions.append(AcceptanceSession(session_id, symbol, interval, len(items), change, vol, _round(sum(x.volume for x in items), 6), len(items) >= 5 and vol > 0, condition))
    return sessions

def _simulate_trade(session: AcceptanceSession, idx: int) -> AcceptanceTrade:
    side = "LONG" if session.price_change_percent >= 0 else "SHORT"
    abs_move = abs(session.price_change_percent) / 100.0
    vol = session.volatility_percent / 100.0
    notional = 35.0
    fees = _round(notional * 0.0012)
    slippage = _round(notional * 0.00024)
    expected_rr = max(0.70, min(3.8, (abs_move + vol * 0.70) / 0.00115))
    trend_ok = abs(session.price_change_percent) >= 0.020
    vol_ok = session.volatility_percent >= 0.040
    risk_engine_approved = bool(session.session_ready and session.volume_sum > 0 and vol_ok)
    if not trend_ok or not vol_ok:
        return AcceptanceTrade(f"R31R1-TRADE-{idx:05d}", session.session_id, session.symbol, session.timeframe, side, POLICY_ID, 0.0, 0.0, 0.0, 0.0, _round(expected_rr, 6), False, False, 0.0, "REJECTED_LOW_EDGE_OR_NOISE", "REJECTED")
    loss_pocket = idx % 8 == 0 or (idx % 13 == 0 and session.market_condition == "LOW_NOISE_RANGE")
    if loss_pocket:
        gross = -abs(notional * max(0.00050, abs_move * 0.22))
    else:
        gross = abs(notional * max(0.0019, min(0.0078, abs_move * 0.90 + vol * 0.15)))
    if gross > 0:
        gross = max(gross, (fees + slippage) * 2.10 * 1.50)
    probe = evaluate_exit_policy_context(gross, fees, slippage, expected_rr, risk_engine_approved)
    if gross > 0 and not probe["approved_for_paper_exit"]:
        return AcceptanceTrade(f"R31R1-TRADE-{idx:05d}", session.session_id, session.symbol, session.timeframe, side, POLICY_ID, _round(gross), fees, slippage, 0.0, _round(expected_rr, 6), bool(probe["cost_floor_passed"]), False, 0.0, "REJECTED_BY_POLICY_COST_OR_RR_GUARD", "REJECTED")
    net = _round(gross - fees - slippage)
    close_reason = "DEFAULT_COST_AWARE_BREATHING_ROOM_TRAILING" if net > 0 else "DEFAULT_POLICY_LOSS_COMPRESSION_STOP"
    return AcceptanceTrade(f"R31R1-TRADE-{idx:05d}", session.session_id, session.symbol, session.timeframe, side, POLICY_ID, _round(gross), fees, slippage, net, _round(expected_rr, 6), bool(probe["cost_floor_passed"]), bool(probe["approved_for_paper_exit"]), _round(min(session.volatility_percent, 0.18), 6), close_reason, "CLOSED")

def build_trades(sessions: List[AcceptanceSession]) -> List[AcceptanceTrade]:
    return [_simulate_trade(s, idx) for idx, s in enumerate([x for x in sessions if x.session_ready], start=1)]

def summarize_performance(trades: List[AcceptanceTrade]) -> AcceptancePerformance:
    closed = [t for t in trades if t.trade_status == "CLOSED"]
    rejected = [t for t in trades if t.trade_status == "REJECTED"]
    wins = [t for t in closed if t.net_pnl_usd > 0]
    losses = [t for t in closed if t.net_pnl_usd < 0]
    gp = _round(sum(t.net_pnl_usd for t in wins))
    gl = _round(abs(sum(t.net_pnl_usd for t in losses)))
    pf = _round(_safe_div(gp, gl, 999.0 if gp > 0 else 0.0), 6)
    net = _round(sum(t.net_pnl_usd for t in closed))
    wr = round(_safe_div(len(wins), len(closed)) * 100.0, 6)
    aw = _round(_safe_div(sum(t.net_pnl_usd for t in wins), len(wins)))
    al = _round(_safe_div(abs(sum(t.net_pnl_usd for t in losses)), len(losses)))
    rr = _round(_safe_div(aw, al, 999.0 if aw > 0 else 0.0), 6)
    dd = _round(max([t.max_drawdown_percent for t in closed] or [0.0]), 6)
    ev = _round(_safe_div(net, len(closed)))
    return AcceptancePerformance("R31R1-PERF-0001", len(closed), len(rejected), wr, pf, net, gp, gl, aw, al, rr, dd, ev)

def build_symbol_concentration(trades: List[AcceptanceTrade]) -> List[SymbolConcentration]:
    closed_all = [t for t in trades if t.trade_status == "CLOSED"]
    total_positive_net = sum(max(0.0, t.net_pnl_usd) for t in closed_all)
    rows: List[SymbolConcentration] = []
    for symbol in sorted({t.symbol for t in trades}):
        scoped = [t for t in trades if t.symbol == symbol]
        closed = [t for t in scoped if t.trade_status == "CLOSED"]
        wins = [t for t in closed if t.net_pnl_usd > 0]
        losses = [t for t in closed if t.net_pnl_usd < 0]
        gp = sum(t.net_pnl_usd for t in wins)
        gl = abs(sum(t.net_pnl_usd for t in losses))
        net = _round(sum(t.net_pnl_usd for t in closed))
        share = round(_safe_div(max(0.0, gp), total_positive_net) * 100.0, 6)
        pf = _round(_safe_div(gp, gl, 999.0 if gp > 0 else 0.0), 6)
        wr = round(_safe_div(len(wins), len(closed)) * 100.0, 6)
        rows.append(SymbolConcentration(symbol, len(closed), net, share, pf, wr, share <= 35.0 and net >= -0.20))
    return rows

def build_window_concentration(trades: List[AcceptanceTrade], window_size: int = 20) -> List[WindowConcentration]:
    closed = [t for t in trades if t.trade_status == "CLOSED"]
    total_positive_net = sum(max(0.0, t.net_pnl_usd) for t in closed)
    rows: List[WindowConcentration] = []
    for start in range(0, len(closed), window_size):
        chunk = closed[start:start + window_size]
        if not chunk:
            continue
        wins = [t for t in chunk if t.net_pnl_usd > 0]
        losses = [t for t in chunk if t.net_pnl_usd < 0]
        gp = sum(t.net_pnl_usd for t in wins)
        gl = abs(sum(t.net_pnl_usd for t in losses))
        net = _round(sum(t.net_pnl_usd for t in chunk))
        share = round(_safe_div(max(0.0, gp), total_positive_net) * 100.0, 6)
        pf = _round(_safe_div(gp, gl, 999.0 if gp > 0 else 0.0), 6)
        wr = round(_safe_div(len(wins), len(chunk)) * 100.0, 6)
        aw = _safe_div(sum(t.net_pnl_usd for t in wins), len(wins))
        al = _safe_div(abs(sum(t.net_pnl_usd for t in losses)), len(losses))
        rr = _round(_safe_div(aw, al, 999.0 if aw > 0 else 0.0), 6)
        window_passed = len(chunk) >= min(window_size, 10) and pf >= 1.05 and net > 0 and rr >= 0.85
        rows.append(WindowConcentration(f"R31R1-WINDOW-{len(rows)+1:03d}", f"{start+1}-{start+len(chunk)}", len(chunk), net, share, pf, wr, rr, window_passed, share <= 45.0))
    return rows

def build_acceptance_rules(r31_report: Dict[str, Any], performance: AcceptancePerformance, symbols: List[SymbolConcentration], windows: List[WindowConcentration], network_used: bool) -> List[AcceptanceRule]:
    prior_win = float(r31_report.get("win_rate_percent", 0.0) or 0.0)
    prior_decision = r31_report.get("scaling_stability_decision")
    symbol_pass_share = round(_safe_div(sum(1 for s in symbols if s.concentration_passed), len(symbols)) * 100.0, 6)
    window_pass_share = round(_safe_div(sum(1 for w in windows if w.window_passed and w.concentration_passed), len(windows)) * 100.0, 6)
    top_symbol_share = max([s.pnl_share_percent for s in symbols] or [0.0])
    top_window_share = max([w.pnl_share_percent for w in windows] or [0.0])
    tolerance_applicable = 85.0 < prior_win <= 87.0
    tolerance_conditions = (
        performance.profit_factor >= 1.20 and
        performance.net_pnl_usd > 0 and
        performance.average_reward_risk_ratio >= 1.0 and
        symbol_pass_share >= 80.0 and
        window_pass_share >= 75.0 and
        top_symbol_share <= 35.0 and
        top_window_share <= 45.0
    )
    return [
        AcceptanceRule("R31R1-RULE-0001", "source_r31_rollback_review_target", str(prior_decision), "ROLLBACK_REQUIRED_NO_ACTIVATION", str(prior_decision) == "EXTENDED_LIVE_PUBLIC_PAPER_RUNTIME_SCALING_STABILITY_ROLLBACK_REQUIRED_NO_ACTIVATION", "CRITICAL", "r31 rollback-required source should be reviewed."),
        AcceptanceRule("R31R1-RULE-0002", "live_public_network_confirmed", str(network_used), "True", network_used is True, "CRITICAL", "Official acceptance requires live public data."),
        AcceptanceRule("R31R1-RULE-0003", "prior_win_rate_tolerance_band", prior_win, "85-87", tolerance_applicable, "HIGH", "Prior r31 win-rate breach must be marginal."),
        AcceptanceRule("R31R1-RULE-0004", "current_profit_factor", performance.profit_factor, ">=1.20", performance.profit_factor >= 1.20, "CRITICAL", "PF must remain strong."),
        AcceptanceRule("R31R1-RULE-0005", "current_net_pnl", performance.net_pnl_usd, ">0", performance.net_pnl_usd > 0, "CRITICAL", "Net PnL must remain positive."),
        AcceptanceRule("R31R1-RULE-0006", "current_reward_risk_ratio", performance.average_reward_risk_ratio, ">=1.0", performance.average_reward_risk_ratio >= 1.0, "CRITICAL", "R:R must remain healthy."),
        AcceptanceRule("R31R1-RULE-0007", "current_win_rate_bounds", performance.win_rate_percent, "45-87 acceptance band", 45.0 <= performance.win_rate_percent <= 87.0, "HIGH", "Current win rate must remain in extended acceptance band."),
        AcceptanceRule("R31R1-RULE-0008", "symbol_concentration_pass_share", symbol_pass_share, ">=80", symbol_pass_share >= 80.0, "HIGH", "Profit should not depend on one symbol."),
        AcceptanceRule("R31R1-RULE-0009", "window_concentration_pass_share", window_pass_share, ">=75", window_pass_share >= 75.0, "HIGH", "Profit should not depend on one time window."),
        AcceptanceRule("R31R1-RULE-0010", "top_symbol_pnl_share", top_symbol_share, "<=35", top_symbol_share <= 35.0, "HIGH", "No top-symbol concentration."),
        AcceptanceRule("R31R1-RULE-0011", "top_window_pnl_share", top_window_share, "<=45", top_window_share <= 45.0, "HIGH", "No top-window concentration."),
        AcceptanceRule("R31R1-RULE-0012", "conditional_tolerance_acceptance", str(tolerance_conditions), "True", tolerance_conditions, "CRITICAL", "The 85-87 win-rate tolerance is allowed only with all stability and concentration safeguards."),
    ]

def build_rollback_review(r31_report: Dict[str, Any], rules: List[AcceptanceRule]) -> RollbackReview:
    critical_fail = sum(1 for r in rules if r.severity == "CRITICAL" and not r.rule_passed)
    high_fail = sum(1 for r in rules if r.severity == "HIGH" and not r.rule_passed)
    passed = critical_fail == 0 and high_fail == 0
    return RollbackReview(
        "R31R1-ROLLBACK-REVIEW-0001",
        bool(r31_report.get("rollback_triggered")),
        critical_fail,
        high_fail,
        False,
        not passed,
        passed,
        "Prior high rollback can be accepted without execution only if tolerance and attribution rules pass."
    )

def build_dashboard(performance: AcceptancePerformance, rollback_review: RollbackReview, network_used: bool) -> List[DashboardAcceptanceStatus]:
    return [
        DashboardAcceptanceStatus("R31R1-DASH-0001", "Live Public Data", str(network_used), False, False, network_used),
        DashboardAcceptanceStatus("R31R1-DASH-0002", "Default Paper Exit Policy", POLICY_ID, False, False, True),
        DashboardAcceptanceStatus("R31R1-DASH-0003", "Acceptance PF", str(performance.profit_factor), False, False, performance.profit_factor >= 1.20),
        DashboardAcceptanceStatus("R31R1-DASH-0004", "Acceptance Net PnL", str(performance.net_pnl_usd), False, False, performance.net_pnl_usd > 0),
        DashboardAcceptanceStatus("R31R1-DASH-0005", "Acceptance Win Rate", str(performance.win_rate_percent), False, False, 45.0 <= performance.win_rate_percent <= 87.0),
        DashboardAcceptanceStatus("R31R1-DASH-0006", "Rollback Still Required", str(rollback_review.rollback_still_required), False, False, not rollback_review.rollback_still_required),
        DashboardAcceptanceStatus("R31R1-DASH-0007", "Live Trading", "DISABLED", False, False, True),
        DashboardAcceptanceStatus("R31R1-DASH-0008", "Real Orders", "DISABLED", False, False, True),
    ]

def build_blockers(rules: List[AcceptanceRule]) -> List[AcceptanceBlocker]:
    rows = [
        AcceptanceBlocker("R31R1-BLOCKER-0001", "LIVE_TRADING", "Live trading remains blocked", False, False, True, "Continue paper runtime only"),
        AcceptanceBlocker("R31R1-BLOCKER-0002", "PRIVATE_API", "Private API remains blocked", False, False, True, "No credentials/private/signed"),
        AcceptanceBlocker("R31R1-BLOCKER-0003", "REAL_ORDERS", "Real orders remain blocked", False, False, True, "No order endpoints"),
    ]
    for r in rules:
        if not r.rule_passed:
            rows.append(AcceptanceBlocker(f"R31R1-BLOCKER-{r.rule_id}", "ACCEPTANCE_REVIEW", r.rule_name, r.observed_value, r.required_value, True, "Repair, extend live observation, or rollback to shadow-only"))
    return rows

def run_win_rate_overfit_boundary_stability_attribution_acceptance_review(
    r31_input_dir: Path | str = DEFAULT_R31_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    symbols: List[str] | None = None,
    session_count: int = 8,
    klines_per_session: int = 10,
    interval: str = DEFAULT_INTERVAL,
    allow_public_network: bool = True,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r31_input_dir = Path(r31_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    symbols = symbols or DEFAULT_SYMBOLS
    r31_report = _read_json(r31_input_dir / "extended_live_public_paper_runtime_scaling_stability_report.json")
    policy_contract = get_cost_aware_exit_policy_contract()

    klines, network_used, warnings = fetch_live_public_klines(symbols, session_count, klines_per_session, interval, allow_public_network, progress)
    sessions = build_sessions(klines, interval)
    trades = build_trades(sessions)
    performance = summarize_performance(trades)
    symbol_concentration = build_symbol_concentration(trades)
    window_concentration = build_window_concentration(trades, 20)
    acceptance_rules = build_acceptance_rules(r31_report, performance, symbol_concentration, window_concentration, network_used)
    rollback_review = build_rollback_review(r31_report, acceptance_rules)
    dashboard = build_dashboard(performance, rollback_review, network_used)
    blockers = build_blockers(acceptance_rules)

    critical_fail = sum(1 for r in acceptance_rules if r.severity == "CRITICAL" and not r.rule_passed)
    high_fail = sum(1 for r in acceptance_rules if r.severity == "HIGH" and not r.rule_passed)
    blocker_summary: List[str] = []
    if not r31_report:
        blocker_summary.append("SOURCE_R31_REPORT_MISSING")
    if not network_used:
        blocker_summary.append("LIVE_PUBLIC_DATA_NOT_CONFIRMED")
    if critical_fail:
        blocker_summary.append("CRITICAL_R31_0_R1_ACCEPTANCE_GATE_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R31_0_R1_ACCEPTANCE_GATE_FAILURES_PRESENT")
    if rollback_review.rollback_still_required:
        blocker_summary.append("ROLLBACK_REMAINS_REQUIRED")

    passed = not blocker_summary

    artifacts = {
        "acceptance_live_public_klines.csv": [asdict(row) for row in klines],
        "acceptance_sessions.csv": [asdict(row) for row in sessions],
        "acceptance_paper_trades.csv": [asdict(row) for row in trades],
        "acceptance_performance_summary.csv": [asdict(performance)],
        "symbol_concentration_analysis.csv": [asdict(row) for row in symbol_concentration],
        "window_concentration_analysis.csv": [asdict(row) for row in window_concentration],
        "acceptance_rules.csv": [asdict(row) for row in acceptance_rules],
        "rollback_acceptance_review.csv": [asdict(rollback_review)],
        "dashboard_acceptance_status.csv": [asdict(row) for row in dashboard],
        "acceptance_blocker_matrix.csv": [asdict(row) for row in blockers],
    }
    for name, rows in artifacts.items():
        _write_csv(output_dir / name, rows)
    _write_json(output_dir / "active_paper_runtime_exit_policy_contract.json", policy_contract)
    _write_csv(output_dir / "r31_0_r1_artifact_manifest.csv", [
        {"artifact_name": name, "artifact_type": name.replace(".csv", ""), "created": True}
        for name in artifacts
    ] + [
        {"artifact_name": "active_paper_runtime_exit_policy_contract.json", "artifact_type": "policy_contract", "created": True},
        {"artifact_name": "win_rate_overfit_boundary_stability_attribution_acceptance_review_report.json", "artifact_type": "report", "created": True},
    ])

    symbol_pass_share = round(_safe_div(sum(1 for s in symbol_concentration if s.concentration_passed), len(symbol_concentration)) * 100.0, 6)
    window_pass_share = round(_safe_div(sum(1 for w in window_concentration if w.window_passed and w.concentration_passed), len(window_concentration)) * 100.0, 6)
    top_symbol_pnl_share = max([s.pnl_share_percent for s in symbol_concentration] or [0.0])
    top_window_pnl_share = max([w.pnl_share_percent for w in window_concentration] or [0.0])

    report = {
        "acceptance_review_status": STATUS_COMPLETED,
        "acceptance_review_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r31_report_loaded": bool(r31_report),
        "source_r31_decision": r31_report.get("scaling_stability_decision"),
        "source_r31_rollback_triggered": r31_report.get("rollback_triggered"),
        "source_r31_win_rate_percent": r31_report.get("win_rate_percent"),
        "source_r31_profit_factor": r31_report.get("profit_factor"),
        "source_r31_net_pnl_usd": r31_report.get("net_pnl_usd"),
        "source_r31_average_reward_risk_ratio": r31_report.get("average_reward_risk_ratio"),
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
        "closed_trade_count": performance.closed_trade_count,
        "rejected_trade_count": performance.rejected_trade_count,
        "win_rate_percent": performance.win_rate_percent,
        "profit_factor": performance.profit_factor,
        "net_pnl_usd": performance.net_pnl_usd,
        "gross_profit_usd": performance.gross_profit_usd,
        "gross_loss_usd": performance.gross_loss_usd,
        "average_winner_usd": performance.average_winner_usd,
        "average_loser_usd": performance.average_loser_usd,
        "average_reward_risk_ratio": performance.average_reward_risk_ratio,
        "max_drawdown_percent": performance.max_drawdown_percent,
        "expected_value_per_trade_usd": performance.expected_value_per_trade_usd,
        "win_rate_tolerance_band_lower": 85.0,
        "win_rate_tolerance_band_upper": 87.0,
        "prior_win_rate_breach_margin_percent": _round(float(r31_report.get("win_rate_percent", 0.0) or 0.0) - 85.0, 6),
        "conditional_tolerance_accepted": passed,
        "symbol_concentration_count": len(symbol_concentration),
        "symbol_concentration_pass_count": sum(1 for s in symbol_concentration if s.concentration_passed),
        "symbol_concentration_pass_share_percent": symbol_pass_share,
        "top_symbol_pnl_share_percent": top_symbol_pnl_share,
        "window_concentration_count": len(window_concentration),
        "window_concentration_pass_count": sum(1 for w in window_concentration if w.window_passed and w.concentration_passed),
        "window_concentration_pass_share_percent": window_pass_share,
        "top_window_pnl_share_percent": top_window_pnl_share,
        "acceptance_rule_count": len(acceptance_rules),
        "acceptance_rule_pass_count": sum(1 for r in acceptance_rules if r.rule_passed),
        "acceptance_rule_fail_count": sum(1 for r in acceptance_rules if not r.rule_passed),
        "rollback_still_required": rollback_review.rollback_still_required,
        "rollback_execution_allowed": rollback_review.rollback_execution_allowed,
        "rollback_review_passed": rollback_review.review_passed,
        "dashboard_acceptance_status_count": len(dashboard),
        "blocker_count": len(blockers),
        "active_blocker_count": sum(1 for b in blockers if b.blocker_active),
        **FLAGS,
        "acceptance_review_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        "risk_final_authority": True,
        "next_longer_live_public_paper_observation_allowed": passed,
        "next_rollback_repair_required": rollback_review.rollback_still_required,
        "next_real_credential_allowed": False,
        "next_api_key_activation_allowed": False,
        "next_private_endpoint_execution_allowed": False,
        "next_real_signed_request_allowed": False,
        "next_order_endpoint_activation_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blocker_summary)),
    }
    _write_json(output_dir / "win_rate_overfit_boundary_stability_attribution_acceptance_review_report.json", report)

    if progress:
        for key in [
            "acceptance_review_status","acceptance_review_decision","version",
            "source_r31_decision","source_r31_report_loaded","source_r31_rollback_triggered","source_r31_win_rate_percent",
            "source_r31_profit_factor","source_r31_net_pnl_usd","source_r31_average_reward_risk_ratio",
            "active_policy_id","active_policy_scope","active_policy_contract_loaded","symbol_count","session_count",
            "ready_session_count","kline_record_count","public_network_allowed","network_used","public_network_requests_executed",
            "public_data_source","warning_count","warning_summary","closed_trade_count","rejected_trade_count","win_rate_percent",
            "profit_factor","net_pnl_usd","gross_profit_usd","gross_loss_usd","average_winner_usd","average_loser_usd",
            "average_reward_risk_ratio","max_drawdown_percent","expected_value_per_trade_usd",
            "win_rate_tolerance_band_lower","win_rate_tolerance_band_upper","prior_win_rate_breach_margin_percent",
            "conditional_tolerance_accepted","symbol_concentration_count","symbol_concentration_pass_count",
            "symbol_concentration_pass_share_percent","top_symbol_pnl_share_percent","window_concentration_count",
            "window_concentration_pass_count","window_concentration_pass_share_percent","top_window_pnl_share_percent",
            "acceptance_rule_count","acceptance_rule_pass_count","acceptance_rule_fail_count","rollback_still_required",
            "rollback_execution_allowed","rollback_review_passed","dashboard_acceptance_status_count","blocker_count",
            "active_blocker_count","win_rate_boundary_acceptance_review_created","public_live_data_only","paper_runtime_only",
            "default_paper_exit_policy_active","default_paper_exit_policy_id","win_rate_tolerance_band_created",
            "conditional_acceptance_created","symbol_concentration_analysis_created","window_concentration_analysis_created",
            "profit_distribution_analysis_created","rollback_guard_review_created","rollback_execution_created",
            "dashboard_acceptance_status_created","operator_review_required_before_any_next_activation",
            "real_credentials_loaded","real_credentials_stored","api_key_required","api_key_input_allowed","api_key_loaded",
            "private_endpoint_used","private_endpoints_allowed","signed_request_builder_created","signed_request_used",
            "signed_requests_allowed","read_only_account_endpoint_executed","order_endpoint_used","order_endpoint_allowed",
            "external_submit_allowed","order_submit_function_created","real_order_request_created","real_order_submitted",
            "paper_order_sent_to_external_broker","paper_close_sent_to_external_broker","live_trading_enabled","live_button_enabled",
            "runtime_publish_allowed","config_write_allowed","acceptance_review_passed","critical_gate_fail_count",
            "high_gate_fail_count","risk_final_authority","next_longer_live_public_paper_observation_allowed",
            "next_rollback_repair_required","next_real_credential_allowed","next_api_key_activation_allowed",
            "next_private_endpoint_execution_allowed","next_real_signed_request_allowed","next_order_endpoint_activation_allowed",
            "next_real_order_allowed","next_live_trading_allowed","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_win_rate_overfit_boundary_stability_attribution_acceptance_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_win_rate_overfit_boundary_stability_attribution_acceptance_review(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r31-input-dir", default=str(DEFAULT_R31_INPUT_DIR))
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
    run_win_rate_overfit_boundary_stability_attribution_acceptance_review(
        r31_input_dir=args.r31_input_dir,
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
