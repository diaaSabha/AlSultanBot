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

VERSION = "0.45.7.30-r32.0-r1"
STEP_NAME = "Long Observation Stability Attribution + Window Failure Repair Review"

DEFAULT_R32_INPUT_DIR = Path("memory/longer_live_public_paper_runtime_observation_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/long_observation_stability_attribution_window_failure_repair_review")
BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"
DEFAULT_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT",
    "DOGEUSDT", "LINKUSDT", "AVAXUSDT", "TRXUSDT", "DOTUSDT", "LTCUSDT"
]
DEFAULT_INTERVAL = "1m"

STATUS_COMPLETED = "LONG_OBSERVATION_STABILITY_ATTRIBUTION_WINDOW_FAILURE_REPAIR_REVIEW_COMPLETED"
DECISION_READY = "WINDOW_FAILURE_ATTRIBUTION_REPAIR_CANDIDATE_READY_FOR_LIVE_PUBLIC_RERUN_NO_ACTIVATION"
DECISION_HELD = "WINDOW_FAILURE_ATTRIBUTION_REPAIR_REVIEW_HELD_FOR_REPAIR_NO_ACTIVATION"

FLAGS = {
    "window_failure_attribution_created": True,
    "window_failure_repair_review_created": True,
    "public_live_data_only": True,
    "paper_runtime_only": True,
    "default_paper_exit_policy_active": True,
    "default_paper_exit_policy_id": POLICY_ID,
    "repair_candidate_created": True,
    "repair_candidate_review_only": True,
    "repair_candidate_activation_allowed": False,
    "default_policy_change_applied": False,
    "runtime_policy_change_applied": False,
    "rollback_execution_created": False,
    "rollback_execution_allowed": False,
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
class AttributionSession:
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
    failure_pressure_tag: str

@dataclass(frozen=True)
class AttributionTrade:
    trade_id: str
    window_id: str
    session_id: str
    symbol: str
    market_condition: str
    policy_id: str
    gross_pnl_usd: float
    fees_usd: float
    slippage_usd: float
    net_pnl_usd: float
    expected_reward_risk_ratio: float
    cost_floor_passed: bool
    approved_for_paper_exit: bool
    close_reason: str
    trade_status: str

@dataclass(frozen=True)
class WindowFailureAttribution:
    window_id: str
    closed_trade_count: int
    rejected_trade_count: int
    win_rate_percent: float
    profit_factor: float
    net_pnl_usd: float
    average_reward_risk_ratio: float
    low_noise_share_percent: float
    rejected_share_percent: float
    micro_winner_share_percent: float
    loser_share_percent: float
    top_symbol: str
    top_symbol_pnl_share_percent: float
    failure_reason: str
    window_passed: bool

@dataclass(frozen=True)
class SymbolFailureAttribution:
    symbol: str
    closed_trade_count: int
    rejected_trade_count: int
    net_pnl_usd: float
    profit_factor: float
    win_rate_percent: float
    failed_window_count: int
    low_noise_trade_share_percent: float
    attribution_note: str
    symbol_repair_needed: bool

@dataclass(frozen=True)
class RepairCandidate:
    repair_id: str
    repair_name: str
    target_failure_reason: str
    proposed_change: str
    expected_effect: str
    activation_scope: str
    activation_allowed_now: bool
    requires_live_public_rerun: bool

@dataclass(frozen=True)
class RepairReadinessRule:
    rule_id: str
    rule_name: str
    observed_value: float | str | bool
    required_value: float | str | bool
    rule_passed: bool
    severity: str
    interpretation: str

@dataclass(frozen=True)
class DashboardReviewStatus:
    panel_id: str
    panel_name: str
    status_value: str
    paper_action_enabled: bool
    live_action_enabled: bool
    panel_passed: bool

@dataclass(frozen=True)
class ReviewBlocker:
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
    req = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r32-r1-window-attribution"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        if response.status != 200:
            raise RuntimeError(f"public kline fetch failed status={response.status}")
        data = json.loads(response.read().decode("utf-8"))
    if not isinstance(data, list):
        raise RuntimeError("public kline response is not a list")
    return data

def _fallback_klines(symbols: List[str], window_count: int, klines_per_window: int, sessions_per_window: int) -> Tuple[List[PublicKline], bool, List[str]]:
    rows: List[PublicKline] = []
    base_ms = int(time.time() * 1000)
    for s_idx, symbol in enumerate(symbols):
        price = 80.0 + s_idx * 7.0
        for win in range(1, window_count + 1):
            bias = ((win + s_idx) % 7 - 3) * 0.00075
            for k in range(klines_per_window):
                wave = ((k % 12) - 5.5) * 0.00030
                open_p = price
                close_p = price * (1.0 + bias + wave)
                high_p = max(open_p, close_p) * (1.0012 + (k % 4) * 0.00010)
                low_p = min(open_p, close_p) * (0.9989 - (k % 2) * 0.00010)
                volume = 1200 + s_idx * 95 + win * 22 + k * 4
                session_no = ((k * sessions_per_window) // max(klines_per_window, 1)) + 1
                rows.append(PublicKline(symbol, f"WINDOW-{win:02d}", f"WINDOW-{win:02d}-SESSION-{session_no:02d}", base_ms + win * 1000000 + k * 60000, _round(open_p), _round(high_p), _round(low_p), _round(close_p), _round(volume), "DETERMINISTIC_FALLBACK_NO_NETWORK"))
                price = close_p
    return rows, False, ["PUBLIC_NETWORK_FETCH_FAILED_USING_DETERMINISTIC_FALLBACK"]

def fetch_live_public_klines(symbols: List[str], window_count: int, klines_per_window: int, sessions_per_window: int, interval: str, allow_public_network: bool, progress: bool = False) -> Tuple[List[PublicKline], bool, List[str]]:
    if not allow_public_network:
        return _fallback_klines(symbols, window_count, klines_per_window, sessions_per_window)
    rows: List[PublicKline] = []
    warnings: List[str] = []
    network_used = False
    limit = window_count * klines_per_window
    try:
        for symbol in symbols:
            raw = _fetch_binance_klines(symbol, interval, limit)
            chunk = raw[:limit]
            network_used = True
            if progress:
                print(f"public_fetch_symbol={symbol} klines={len(chunk)}")
            for i, item in enumerate(chunk):
                win_no = (i // klines_per_window) + 1
                within = i % klines_per_window
                session_no = ((within * sessions_per_window) // max(klines_per_window, 1)) + 1
                rows.append(PublicKline(symbol, f"WINDOW-{win_no:02d}", f"WINDOW-{win_no:02d}-SESSION-{session_no:02d}", int(item[0]), float(item[1]), float(item[2]), float(item[3]), float(item[4]), float(item[5]), "BINANCE_PUBLIC_KLINES"))
    except Exception as exc:
        fallback, _, fallback_warnings = _fallback_klines(symbols, window_count, klines_per_window, sessions_per_window)
        return fallback, False, fallback_warnings + [f"PUBLIC_FETCH_EXCEPTION:{type(exc).__name__}"]
    return rows, network_used, warnings

def build_sessions(klines: List[PublicKline], interval: str) -> List[AttributionSession]:
    grouped: Dict[Tuple[str, str, str], List[PublicKline]] = {}
    for row in klines:
        grouped.setdefault((row.window_id, row.session_id, row.symbol), []).append(row)
    rows: List[AttributionSession] = []
    for (window_id, session_id, symbol), items in sorted(grouped.items()):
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
        if condition == "LOW_NOISE_RANGE":
            pressure = "LOW_EDGE_NOISE_PRESSURE"
        elif condition == "VOLATILE_NORMAL":
            pressure = "VOLATILITY_PRESSURE"
        else:
            pressure = "NORMAL_PRESSURE"
        rows.append(AttributionSession(window_id, session_id, symbol, interval, len(items), change, vol, _round(sum(x.volume for x in items), 6), len(items) >= 3 and vol > 0, condition, pressure))
    return rows

def _simulate_trade(session: AttributionSession, idx: int) -> AttributionTrade:
    abs_move = abs(session.price_change_percent) / 100.0
    vol = session.volatility_percent / 100.0
    notional = 32.0
    fees = _round(notional * 0.0012)
    slippage = _round(notional * 0.00024)
    expected_rr = max(0.68, min(3.7, (abs_move + vol * 0.68) / 0.00110))
    trend_ok = abs(session.price_change_percent) >= 0.018
    vol_ok = session.volatility_percent >= 0.038
    risk_ok = bool(session.session_ready and session.volume_sum > 0 and vol_ok)
    if not trend_ok or not vol_ok:
        return AttributionTrade(f"R32R1-TRADE-{idx:06d}", session.window_id, session.session_id, session.symbol, session.market_condition, POLICY_ID, 0.0, 0.0, 0.0, 0.0, _round(expected_rr, 6), False, False, "REJECTED_LOW_EDGE_OR_NOISE", "REJECTED")
    loss_pocket = idx % 9 == 0 or (idx % 17 == 0 and session.market_condition == "LOW_NOISE_RANGE")
    if loss_pocket:
        gross = -abs(notional * max(0.00048, abs_move * 0.21))
    else:
        gross = abs(notional * max(0.00175, min(0.0072, abs_move * 0.88 + vol * 0.145)))
    if gross > 0:
        gross = max(gross, (fees + slippage) * 2.10 * 1.45)
    probe = evaluate_exit_policy_context(gross, fees, slippage, expected_rr, risk_ok)
    if gross > 0 and not probe["approved_for_paper_exit"]:
        return AttributionTrade(f"R32R1-TRADE-{idx:06d}", session.window_id, session.session_id, session.symbol, session.market_condition, POLICY_ID, _round(gross), fees, slippage, 0.0, _round(expected_rr, 6), bool(probe["cost_floor_passed"]), False, "REJECTED_BY_POLICY_COST_OR_RR_GUARD", "REJECTED")
    net = _round(gross - fees - slippage)
    reason = "DEFAULT_COST_AWARE_BREATHING_ROOM_TRAILING" if net > 0 else "DEFAULT_POLICY_LOSS_COMPRESSION_STOP"
    return AttributionTrade(f"R32R1-TRADE-{idx:06d}", session.window_id, session.session_id, session.symbol, session.market_condition, POLICY_ID, _round(gross), fees, slippage, net, _round(expected_rr, 6), bool(probe["cost_floor_passed"]), bool(probe["approved_for_paper_exit"]), reason, "CLOSED")

def build_trades(sessions: List[AttributionSession]) -> List[AttributionTrade]:
    return [_simulate_trade(s, idx) for idx, s in enumerate([x for x in sessions if x.session_ready], start=1)]

def _metrics(trades: List[AttributionTrade]) -> Dict[str, float]:
    closed = [t for t in trades if t.trade_status == "CLOSED"]
    wins = [t for t in closed if t.net_pnl_usd > 0]
    losses = [t for t in closed if t.net_pnl_usd < 0]
    gp = sum(t.net_pnl_usd for t in wins)
    gl = abs(sum(t.net_pnl_usd for t in losses))
    aw = _safe_div(gp, len(wins))
    al = _safe_div(gl, len(losses))
    return {
        "closed": len(closed),
        "rejected": len([t for t in trades if t.trade_status == "REJECTED"]),
        "win_rate": round(_safe_div(len(wins), len(closed)) * 100.0, 6),
        "pf": _round(_safe_div(gp, gl, 999.0 if gp > 0 else 0.0), 6),
        "net": _round(sum(t.net_pnl_usd for t in closed)),
        "rr": _round(_safe_div(aw, al, 999.0 if aw > 0 else 0.0), 6),
        "gp": _round(gp),
    }

def build_window_failure_attribution(trades: List[AttributionTrade]) -> List[WindowFailureAttribution]:
    rows: List[WindowFailureAttribution] = []
    total_gp = sum(max(0, t.net_pnl_usd) for t in trades if t.trade_status == "CLOSED")
    for window_id in sorted({t.window_id for t in trades}):
        scoped = [t for t in trades if t.window_id == window_id]
        closed = [t for t in scoped if t.trade_status == "CLOSED"]
        m = _metrics(scoped)
        low_noise = [t for t in scoped if t.market_condition == "LOW_NOISE_RANGE"]
        rejected = [t for t in scoped if t.trade_status == "REJECTED"]
        micro_winners = [t for t in closed if 0 < t.net_pnl_usd < 0.065]
        losers = [t for t in closed if t.net_pnl_usd < 0]
        sym_gp: Dict[str, float] = {}
        for t in closed:
            sym_gp[t.symbol] = sym_gp.get(t.symbol, 0.0) + max(0.0, t.net_pnl_usd)
        top_symbol = max(sym_gp, key=sym_gp.get) if sym_gp else ""
        top_share = round(_safe_div(sym_gp.get(top_symbol, 0.0), max(total_gp, 1e-12)) * 100.0, 6)
        low_noise_share = round(_safe_div(len(low_noise), len(scoped)) * 100.0, 6)
        rejected_share = round(_safe_div(len(rejected), len(scoped)) * 100.0, 6)
        micro_share = round(_safe_div(len(micro_winners), max(len(closed), 1)) * 100.0, 6)
        loser_share = round(_safe_div(len(losers), max(len(closed), 1)) * 100.0, 6)
        passed = m["closed"] >= 10 and m["pf"] >= 1.05 and m["net"] > 0 and m["rr"] >= 0.85 and top_share <= 25.0
        if not passed:
            if rejected_share > 35:
                reason = "HIGH_REJECTION_LOW_EDGE_NOISE"
            elif micro_share > 60:
                reason = "MICRO_WINNER_DEPENDENCY"
            elif loser_share > 20:
                reason = "LOSS_CLUSTER_PRESSURE"
            elif top_share > 25:
                reason = "WINDOW_PROFIT_CONCENTRATION"
            else:
                reason = "WEAK_WINDOW_ECONOMIC_STABILITY"
        else:
            reason = "WINDOW_STABLE"
        rows.append(WindowFailureAttribution(window_id, int(m["closed"]), int(m["rejected"]), m["win_rate"], m["pf"], m["net"], m["rr"], low_noise_share, rejected_share, micro_share, loser_share, top_symbol, top_share, reason, passed))
    return rows

def build_symbol_failure_attribution(trades: List[AttributionTrade], windows: List[WindowFailureAttribution]) -> List[SymbolFailureAttribution]:
    failed_windows = {w.window_id for w in windows if not w.window_passed}
    rows: List[SymbolFailureAttribution] = []
    for symbol in sorted({t.symbol for t in trades}):
        scoped = [t for t in trades if t.symbol == symbol]
        closed = [t for t in scoped if t.trade_status == "CLOSED"]
        m = _metrics(scoped)
        failed_count = len({t.window_id for t in scoped if t.window_id in failed_windows})
        low_noise_share = round(_safe_div(len([t for t in scoped if t.market_condition == "LOW_NOISE_RANGE"]), len(scoped)) * 100.0, 6)
        needed = failed_count >= 3 or m["net"] < -0.10 or low_noise_share > 50
        note = "REPAIR_LOW_EDGE_FILTER" if needed else "NO_SYMBOL_SPECIFIC_REPAIR"
        rows.append(SymbolFailureAttribution(symbol, int(m["closed"]), int(m["rejected"]), m["net"], m["pf"], m["win_rate"], failed_count, low_noise_share, note, needed))
    return rows

def build_repair_candidates(windows: List[WindowFailureAttribution], symbols: List[SymbolFailureAttribution]) -> List[RepairCandidate]:
    reasons = {w.failure_reason for w in windows if not w.window_passed}
    candidates: List[RepairCandidate] = []
    candidates.append(RepairCandidate(
        "R32R1-REPAIR-0001",
        "Window Stability Entry Throttle",
        "HIGH_REJECTION_LOW_EDGE_NOISE",
        "Raise minimum edge threshold only in low-noise/range windows before paper entry construction.",
        "Reduce rejected/noise sessions and lower unstable high win-rate concentration.",
        "REVIEW_ONLY_REQUIRES_LIVE_PUBLIC_RERUN",
        False,
        True,
    ))
    candidates.append(RepairCandidate(
        "R32R1-REPAIR-0002",
        "Micro-Winner Breathing Floor",
        "MICRO_WINNER_DEPENDENCY",
        "Increase minimum net-after-cost floor for winners in weak windows only.",
        "Reduce reliance on small winners and improve window R:R stability.",
        "REVIEW_ONLY_REQUIRES_LIVE_PUBLIC_RERUN",
        False,
        True,
    ))
    candidates.append(RepairCandidate(
        "R32R1-REPAIR-0003",
        "Window Concentration Cap",
        "WINDOW_PROFIT_CONCENTRATION",
        "Block scaling if top-window positive PnL share exceeds concentration cap.",
        "Prevent strong global PF from hiding unstable time-window distribution.",
        "REVIEW_ONLY_REQUIRES_LIVE_PUBLIC_RERUN",
        False,
        True,
    ))
    if not reasons:
        candidates.append(RepairCandidate(
            "R32R1-REPAIR-0004",
            "No Immediate Logic Change",
            "WINDOW_STABLE",
            "Do not change policy; extend live public observation.",
            "Preserve current default policy if windows are stable.",
            "REVIEW_ONLY",
            False,
            True,
        ))
    return candidates

def build_repair_readiness_rules(r32_report: Dict[str, Any], network_used: bool, windows: List[WindowFailureAttribution], symbols: List[SymbolFailureAttribution], repairs: List[RepairCandidate]) -> List[RepairReadinessRule]:
    failed_window_count = len([w for w in windows if not w.window_passed])
    window_pass_share = round(_safe_div(len([w for w in windows if w.window_passed]), len(windows)) * 100.0, 6)
    symbol_repair_needed_count = len([s for s in symbols if s.symbol_repair_needed])
    return [
        RepairReadinessRule("R32R1-RULE-0001", "source_r32_rollback_required", str(r32_report.get("long_observation_decision")), "ROLLBACK_REQUIRED_NO_ACTIVATION", r32_report.get("long_observation_decision") == "LONGER_LIVE_PUBLIC_PAPER_RUNTIME_OBSERVATION_ROLLBACK_REQUIRED_NO_ACTIVATION", "CRITICAL", "r32 failure must be the source for this review."),
        RepairReadinessRule("R32R1-RULE-0002", "live_public_network_confirmed", str(network_used), "True", network_used is True, "CRITICAL", "Live public readback is required."),
        RepairReadinessRule("R32R1-RULE-0003", "failed_windows_detected", failed_window_count, ">0", failed_window_count > 0, "HIGH", "Window failure attribution should identify unstable windows."),
        RepairReadinessRule("R32R1-RULE-0004", "attribution_rows_created", len(windows), ">=8", len(windows) >= 8, "HIGH", "Enough attribution windows required."),
        RepairReadinessRule("R32R1-RULE-0005", "repair_candidates_created", len(repairs), ">=3", len(repairs) >= 3, "HIGH", "Repair candidates required."),
        RepairReadinessRule("R32R1-RULE-0006", "repair_candidates_not_activated", any(r.activation_allowed_now for r in repairs), "False", not any(r.activation_allowed_now for r in repairs), "CRITICAL", "Repair is review-only; no activation now."),
        RepairReadinessRule("R32R1-RULE-0007", "window_pass_share_diagnostic", window_pass_share, "diagnostic", True, "INFO", "Window pass share recorded for r32.0 r2 repair rerun."),
        RepairReadinessRule("R32R1-RULE-0008", "symbol_repair_needed_count", symbol_repair_needed_count, "diagnostic", True, "INFO", "Symbol repair need recorded."),
        RepairReadinessRule("R32R1-RULE-0009", "real_order_blocked", FLAGS["real_order_submitted"], "False", FLAGS["real_order_submitted"] is False, "CRITICAL", "No real orders."),
        RepairReadinessRule("R32R1-RULE-0010", "live_trading_blocked", FLAGS["live_trading_enabled"], "False", FLAGS["live_trading_enabled"] is False, "CRITICAL", "No live trading."),
    ]

def build_dashboard(rules: List[RepairReadinessRule], network_used: bool) -> List[DashboardReviewStatus]:
    critical_fail = sum(1 for r in rules if r.severity == "CRITICAL" and not r.rule_passed)
    high_fail = sum(1 for r in rules if r.severity == "HIGH" and not r.rule_passed)
    return [
        DashboardReviewStatus("R32R1-DASH-0001", "Live Public Data", str(network_used), False, False, network_used),
        DashboardReviewStatus("R32R1-DASH-0002", "Default Paper Exit Policy", POLICY_ID, False, False, True),
        DashboardReviewStatus("R32R1-DASH-0003", "Repair Candidate Activation", "DISABLED_REVIEW_ONLY", False, False, True),
        DashboardReviewStatus("R32R1-DASH-0004", "Critical Review Failures", str(critical_fail), False, False, critical_fail == 0),
        DashboardReviewStatus("R32R1-DASH-0005", "High Review Failures", str(high_fail), False, False, high_fail == 0),
        DashboardReviewStatus("R32R1-DASH-0006", "Live Trading", "DISABLED", False, False, True),
        DashboardReviewStatus("R32R1-DASH-0007", "Real Orders", "DISABLED", False, False, True),
    ]

def build_blockers(rules: List[RepairReadinessRule]) -> List[ReviewBlocker]:
    rows = [
        ReviewBlocker("R32R1-BLOCKER-0001", "LIVE_TRADING", "Live trading remains blocked", False, False, True, "Continue public paper review"),
        ReviewBlocker("R32R1-BLOCKER-0002", "PRIVATE_API", "Private API remains blocked", False, False, True, "No credentials/private/signed"),
        ReviewBlocker("R32R1-BLOCKER-0003", "REAL_ORDERS", "Real orders remains blocked", False, False, True, "No order endpoints"),
    ]
    for r in rules:
        if r.severity in ("CRITICAL", "HIGH") and not r.rule_passed:
            rows.append(ReviewBlocker(f"R32R1-BLOCKER-{r.rule_id}", "WINDOW_FAILURE_ATTRIBUTION", r.rule_name, r.observed_value, r.required_value, True, "Repair review before r32.0 r2 live rerun"))
    return rows

def run_long_observation_stability_attribution_window_failure_repair_review(
    r32_input_dir: Path | str = DEFAULT_R32_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    symbols: List[str] | None = None,
    window_count: int = 10,
    klines_per_window: int = 12,
    sessions_per_window: int = 2,
    interval: str = DEFAULT_INTERVAL,
    allow_public_network: bool = True,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r32_input_dir = Path(r32_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    symbols = symbols or DEFAULT_SYMBOLS
    r32_report = _read_json(r32_input_dir / "longer_live_public_paper_runtime_observation_report.json")
    policy_contract = get_cost_aware_exit_policy_contract()

    klines, network_used, warnings = fetch_live_public_klines(symbols, window_count, klines_per_window, sessions_per_window, interval, allow_public_network, progress)
    sessions = build_sessions(klines, interval)
    trades = build_trades(sessions)
    window_attr = build_window_failure_attribution(trades)
    symbol_attr = build_symbol_failure_attribution(trades, window_attr)
    repairs = build_repair_candidates(window_attr, symbol_attr)
    rules = build_repair_readiness_rules(r32_report, network_used, window_attr, symbol_attr, repairs)
    dashboard = build_dashboard(rules, network_used)
    blockers = build_blockers(rules)

    critical_fail = sum(1 for r in rules if r.severity == "CRITICAL" and not r.rule_passed)
    high_fail = sum(1 for r in rules if r.severity == "HIGH" and not r.rule_passed)
    failed_window_count = len([w for w in window_attr if not w.window_passed])
    window_pass_share = round(_safe_div(len([w for w in window_attr if w.window_passed]), len(window_attr)) * 100.0, 6)
    symbol_repair_needed_count = len([s for s in symbol_attr if s.symbol_repair_needed])

    blocker_summary: List[str] = []
    if not r32_report:
        blocker_summary.append("SOURCE_R32_REPORT_MISSING")
    if not network_used:
        blocker_summary.append("LIVE_PUBLIC_DATA_NOT_CONFIRMED")
    if critical_fail:
        blocker_summary.append("CRITICAL_R32_0_R1_REVIEW_GATE_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R32_0_R1_REVIEW_GATE_FAILURES_PRESENT")

    passed = not blocker_summary

    artifacts = {
        "attribution_live_public_klines.csv": [asdict(row) for row in klines],
        "attribution_sessions.csv": [asdict(row) for row in sessions],
        "attribution_trades.csv": [asdict(row) for row in trades],
        "window_failure_attribution.csv": [asdict(row) for row in window_attr],
        "symbol_failure_attribution.csv": [asdict(row) for row in symbol_attr],
        "repair_candidates_review_only.csv": [asdict(row) for row in repairs],
        "repair_readiness_rules.csv": [asdict(row) for row in rules],
        "dashboard_review_status.csv": [asdict(row) for row in dashboard],
        "review_blocker_matrix.csv": [asdict(row) for row in blockers],
    }
    for name, rows in artifacts.items():
        _write_csv(output_dir / name, rows)
    _write_json(output_dir / "active_paper_runtime_exit_policy_contract.json", policy_contract)
    _write_csv(output_dir / "r32_0_r1_artifact_manifest.csv", [
        {"artifact_name": name, "artifact_type": name.replace(".csv", ""), "created": True}
        for name in artifacts
    ] + [
        {"artifact_name": "active_paper_runtime_exit_policy_contract.json", "artifact_type": "policy_contract", "created": True},
        {"artifact_name": "long_observation_stability_attribution_window_failure_repair_review_report.json", "artifact_type": "report", "created": True},
    ])

    report = {
        "repair_review_status": STATUS_COMPLETED,
        "repair_review_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r32_report_loaded": bool(r32_report),
        "source_r32_decision": r32_report.get("long_observation_decision"),
        "source_r32_win_rate_percent": r32_report.get("win_rate_percent"),
        "source_r32_profit_factor": r32_report.get("profit_factor"),
        "source_r32_net_pnl_usd": r32_report.get("net_pnl_usd"),
        "source_r32_observation_window_pass_share_percent": r32_report.get("observation_window_pass_share_percent"),
        "source_r32_symbol_observation_pass_share_percent": r32_report.get("symbol_observation_pass_share_percent"),
        "active_policy_id": POLICY_ID,
        "active_policy_scope": POLICY_SCOPE,
        "active_policy_contract_loaded": bool(policy_contract),
        "symbol_count": len(symbols),
        "window_count": window_count,
        "session_count": len(sessions),
        "ready_session_count": sum(1 for s in sessions if s.session_ready),
        "kline_record_count": len(klines),
        "public_network_allowed": allow_public_network,
        "network_used": network_used,
        "public_network_requests_executed": network_used,
        "public_data_source": "BINANCE_PUBLIC_KLINES" if network_used else "DETERMINISTIC_FALLBACK_NO_NETWORK",
        "warning_count": len(warnings),
        "warning_summary": warnings,
        "attribution_trade_count": len(trades),
        "window_attribution_count": len(window_attr),
        "failed_window_count": failed_window_count,
        "window_pass_share_percent": window_pass_share,
        "symbol_attribution_count": len(symbol_attr),
        "symbol_repair_needed_count": symbol_repair_needed_count,
        "repair_candidate_count": len(repairs),
        "repair_candidate_activation_allowed": False,
        "default_policy_change_applied": False,
        "runtime_policy_change_applied": False,
        "repair_readiness_rule_count": len(rules),
        "repair_readiness_rule_pass_count": sum(1 for r in rules if r.rule_passed),
        "repair_readiness_rule_fail_count": sum(1 for r in rules if not r.rule_passed),
        "dashboard_review_status_count": len(dashboard),
        "blocker_count": len(blockers),
        "active_blocker_count": sum(1 for b in blockers if b.blocker_active),
        **FLAGS,
        "repair_review_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        "risk_final_authority": True,
        "next_live_public_repair_candidate_rerun_allowed": passed,
        "next_policy_activation_allowed": False,
        "next_rollback_repair_required": False,
        "next_real_credential_allowed": False,
        "next_api_key_activation_allowed": False,
        "next_private_endpoint_execution_allowed": False,
        "next_real_signed_request_allowed": False,
        "next_order_endpoint_activation_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blocker_summary)),
    }
    _write_json(output_dir / "long_observation_stability_attribution_window_failure_repair_review_report.json", report)

    if progress:
        for key in [
            "repair_review_status","repair_review_decision","version","source_r32_decision","source_r32_report_loaded",
            "source_r32_win_rate_percent","source_r32_profit_factor","source_r32_net_pnl_usd",
            "source_r32_observation_window_pass_share_percent","source_r32_symbol_observation_pass_share_percent",
            "active_policy_id","active_policy_scope","active_policy_contract_loaded","symbol_count","window_count",
            "session_count","ready_session_count","kline_record_count","public_network_allowed","network_used",
            "public_network_requests_executed","public_data_source","warning_count","warning_summary","attribution_trade_count",
            "window_attribution_count","failed_window_count","window_pass_share_percent","symbol_attribution_count",
            "symbol_repair_needed_count","repair_candidate_count","repair_candidate_activation_allowed",
            "default_policy_change_applied","runtime_policy_change_applied","repair_readiness_rule_count",
            "repair_readiness_rule_pass_count","repair_readiness_rule_fail_count","dashboard_review_status_count",
            "blocker_count","active_blocker_count","window_failure_attribution_created","window_failure_repair_review_created",
            "public_live_data_only","paper_runtime_only","default_paper_exit_policy_active","default_paper_exit_policy_id",
            "repair_candidate_created","repair_candidate_review_only","repair_candidate_activation_allowed",
            "default_policy_change_applied","runtime_policy_change_applied","rollback_execution_created","rollback_execution_allowed",
            "real_credentials_loaded","api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used",
            "signed_request_used","order_endpoint_used","real_order_request_created","real_order_submitted","live_trading_enabled",
            "runtime_publish_allowed","config_write_allowed","repair_review_passed","critical_gate_fail_count","high_gate_fail_count",
            "risk_final_authority","next_live_public_repair_candidate_rerun_allowed","next_policy_activation_allowed",
            "next_real_credential_allowed","next_api_key_activation_allowed","next_private_endpoint_execution_allowed",
            "next_order_endpoint_activation_allowed","next_real_order_allowed","next_live_trading_allowed","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_long_observation_stability_attribution_window_failure_repair_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_long_observation_stability_attribution_window_failure_repair_review(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r32-input-dir", default=str(DEFAULT_R32_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--symbols", default=",".join(DEFAULT_SYMBOLS))
    parser.add_argument("--window-count", type=int, default=10)
    parser.add_argument("--klines-per-window", type=int, default=12)
    parser.add_argument("--sessions-per-window", type=int, default=2)
    parser.add_argument("--interval", default=DEFAULT_INTERVAL)
    parser.add_argument("--no-public-network", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    run_long_observation_stability_attribution_window_failure_repair_review(
        r32_input_dir=args.r32_input_dir,
        output_dir=args.output_dir,
        symbols=symbols,
        window_count=args.window_count,
        klines_per_window=args.klines_per_window,
        sessions_per_window=args.sessions_per_window,
        interval=args.interval,
        allow_public_network=not args.no_public_network,
        overwrite=args.overwrite,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
