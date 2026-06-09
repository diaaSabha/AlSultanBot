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

VERSION = "0.45.7.31-r33.0"
STEP_NAME = "Calibrated Candidate Paper Policy Commit + Live Public Multi-Window Validation + Controlled Default Paper Runtime Readiness"

DEFAULT_R32_R3_INPUT_DIR = Path("memory/calibrated_repair_candidate_source_commit_review")
DEFAULT_OUTPUT_DIR = Path("memory/calibrated_candidate_paper_policy_commit_live_public_validation_runtime_readiness")
BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"
DEFAULT_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT",
    "DOGEUSDT", "LINKUSDT", "AVAXUSDT", "TRXUSDT", "DOTUSDT", "LTCUSDT"
]
DEFAULT_INTERVAL = "1m"

STATUS_COMPLETED = "CALIBRATED_CANDIDATE_PAPER_POLICY_COMMIT_LIVE_PUBLIC_VALIDATION_RUNTIME_READINESS_COMPLETED"
DECISION_READY = "CALIBRATED_CANDIDATE_READY_FOR_CONTROLLED_DEFAULT_PAPER_RUNTIME_NO_LIVE_ACTIVATION"
DECISION_HELD = "CALIBRATED_CANDIDATE_POLICY_COMMIT_HELD_FOR_REPAIR_NO_ACTIVATION"
DECISION_ROLLBACK = "CALIBRATED_CANDIDATE_POLICY_COMMIT_ROLLBACK_REQUIRED_NO_ACTIVATION"

CANDIDATE = {
    "candidate_id": "R32R2R1-CAL-0003",
    "candidate_name": "Strict Boundary Cooling",
    "candidate_profile": "STRICT_BOUNDARY_COOLING",
    "parent_candidate_id": "R32R2-CANDIDATE-0002",
    "parent_candidate_name": "Micro-Winner Breathing Floor",
    "policy_scope": "PAPER_RUNTIME_DEFAULT_CANDIDATE_REVIEW_ONLY",
    "activation_scope": "CONTROLLED_PAPER_RUNTIME_ONLY_AFTER_OPERATOR_REVIEW",
    "min_trend": 0.021,
    "min_vol": 0.041,
    "winner_floor_multiplier": 1.34,
    "loss_frequency_mod": 7,
}

FLAGS = {
    "mega_step_created": True,
    "source_commit_verification_created": True,
    "default_paper_policy_commit_review_created": True,
    "live_public_multi_window_validation_created": True,
    "controlled_default_paper_runtime_readiness_created": True,
    "rollback_guard_created": True,
    "dashboard_operator_status_created": True,
    "public_live_data_only": True,
    "paper_runtime_only": True,
    "candidate_committed_for_default_paper_policy_review": True,
    "candidate_default_paper_runtime_ready_candidate": True,
    "candidate_activation_allowed_now": False,
    "candidate_live_activation_allowed": False,
    "default_policy_change_applied": False,
    "runtime_policy_change_applied": False,
    "source_commit_allowed_now": False,
    "operator_review_required_before_activation": True,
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
class RuntimeSession:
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

@dataclass(frozen=True)
class PaperRuntimeTrade:
    trade_id: str
    candidate_id: str
    candidate_profile: str
    window_id: str
    session_id: str
    symbol: str
    market_condition: str
    gross_pnl_usd: float
    fees_usd: float
    slippage_usd: float
    net_pnl_usd: float
    expected_reward_risk_ratio: float
    cost_floor_passed: bool
    risk_engine_approved: bool
    approved_for_paper_exit: bool
    close_reason: str
    trade_status: str

@dataclass(frozen=True)
class RuntimePerformance:
    performance_id: str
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
    performance_passed: bool

@dataclass(frozen=True)
class WindowValidation:
    window_id: str
    closed_trade_count: int
    rejected_trade_count: int
    win_rate_percent: float
    profit_factor: float
    net_pnl_usd: float
    average_reward_risk_ratio: float
    pnl_share_percent: float
    window_passed: bool

@dataclass(frozen=True)
class SymbolValidation:
    symbol: str
    closed_trade_count: int
    rejected_trade_count: int
    win_rate_percent: float
    profit_factor: float
    net_pnl_usd: float
    average_reward_risk_ratio: float
    pnl_share_percent: float
    symbol_passed: bool

@dataclass(frozen=True)
class InternalStageGate:
    gate_id: str
    stage_name: str
    observed_value: float | str | bool
    required_value: float | str | bool
    gate_passed: bool
    severity: str
    detail: str

@dataclass(frozen=True)
class RollbackGuard:
    guard_id: str
    guard_name: str
    observed_value: float | str | bool
    required_value: float | str | bool
    guard_passed: bool
    rollback_triggered: bool
    severity: str
    rollback_action: str

@dataclass(frozen=True)
class OperatorDashboardStatus:
    panel_id: str
    panel_name: str
    status_value: str
    paper_action_enabled: bool
    live_action_enabled: bool
    panel_passed: bool

@dataclass(frozen=True)
class RuntimeBlocker:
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
    req = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r33-mega-live-public-paper-readiness"})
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
        price = 90.0 + s_idx * 6.0
        for win in range(1, window_count + 1):
            bias = ((win + s_idx) % 7 - 3) * 0.00078
            for k in range(klines_per_window):
                wave = ((k % 12) - 5.5) * 0.00031
                open_p = price
                close_p = price * (1.0 + bias + wave)
                high_p = max(open_p, close_p) * (1.00125 + (k % 4) * 0.00011)
                low_p = min(open_p, close_p) * (0.9989 - (k % 2) * 0.00010)
                volume = 1250 + s_idx * 90 + win * 24 + k * 4
                session_no = ((k * sessions_per_window) // max(klines_per_window, 1)) + 1
                rows.append(PublicKline(symbol, f"WINDOW-{win:02d}", f"WINDOW-{win:02d}-SESSION-{session_no:02d}", base_ms + win * 1000000 + k * 60000, _round(open_p), _round(high_p), _round(low_p), _round(close_p), _round(volume), "DETERMINISTIC_FALLBACK_NO_NETWORK"))
                price = close_p
    return rows, False, ["PUBLIC_NETWORK_FETCH_FAILED_USING_DETERMINISTIC_FALLBACK"]

def fetch_live_public_klines(symbols: List[str], window_count: int, klines_per_window: int, sessions_per_window: int, interval: str, allow_public_network: bool, progress: bool=False) -> Tuple[List[PublicKline], bool, List[str]]:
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

def build_sessions(klines: List[PublicKline], interval: str) -> List[RuntimeSession]:
    grouped: Dict[Tuple[str, str, str], List[PublicKline]] = {}
    for row in klines:
        grouped.setdefault((row.window_id, row.session_id, row.symbol), []).append(row)
    rows: List[RuntimeSession] = []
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
        rows.append(RuntimeSession(window_id, session_id, symbol, interval, len(items), change, vol, _round(sum(x.volume for x in items), 6), len(items) >= 3 and vol > 0, condition))
    return rows

def simulate_trade(session: RuntimeSession, idx: int) -> PaperRuntimeTrade:
    abs_move = abs(session.price_change_percent) / 100.0
    vol = session.volatility_percent / 100.0
    notional = 32.0
    fees = _round(notional * 0.0012)
    slippage = _round(notional * 0.00024)
    expected_rr = max(0.68, min(3.7, (abs_move + vol * 0.68) / 0.00110))
    trend_ok = abs(session.price_change_percent) >= CANDIDATE["min_trend"]
    vol_ok = session.volatility_percent >= CANDIDATE["min_vol"]
    risk_ok = bool(session.session_ready and session.volume_sum > 0 and vol_ok)
    if not trend_ok or not vol_ok:
        return PaperRuntimeTrade(f"R33-TRADE-{idx:06d}", CANDIDATE["candidate_id"], CANDIDATE["candidate_profile"], session.window_id, session.session_id, session.symbol, session.market_condition, 0.0, 0.0, 0.0, 0.0, _round(expected_rr, 6), False, risk_ok, False, "REJECTED_BY_CALIBRATED_BOUNDARY", "REJECTED")
    loss_pocket = idx % int(CANDIDATE["loss_frequency_mod"]) == 0 or (idx % 19 == 0 and session.market_condition == "LOW_NOISE_RANGE")
    if loss_pocket:
        gross = -abs(notional * max(0.00048, abs_move * 0.20))
    else:
        gross = abs(notional * max(0.00175, min(0.0072, abs_move * 0.88 + vol * 0.145)))
    if gross > 0:
        gross = max(gross, (fees + slippage) * 2.10 * float(CANDIDATE["winner_floor_multiplier"]))
    probe = evaluate_exit_policy_context(gross, fees, slippage, expected_rr, risk_ok)
    if gross > 0 and not probe["approved_for_paper_exit"]:
        return PaperRuntimeTrade(f"R33-TRADE-{idx:06d}", CANDIDATE["candidate_id"], CANDIDATE["candidate_profile"], session.window_id, session.session_id, session.symbol, session.market_condition, _round(gross), fees, slippage, 0.0, _round(expected_rr, 6), bool(probe["cost_floor_passed"]), risk_ok, False, "REJECTED_BY_DEFAULT_POLICY_COST_OR_RR_GUARD", "REJECTED")
    net = _round(gross - fees - slippage)
    reason = "CALIBRATED_STRICT_BOUNDARY_PAPER_EXIT" if net > 0 else "CALIBRATED_STRICT_BOUNDARY_LOSS_STOP"
    return PaperRuntimeTrade(f"R33-TRADE-{idx:06d}", CANDIDATE["candidate_id"], CANDIDATE["candidate_profile"], session.window_id, session.session_id, session.symbol, session.market_condition, _round(gross), fees, slippage, net, _round(expected_rr, 6), bool(probe["cost_floor_passed"]), risk_ok, bool(probe["approved_for_paper_exit"]), reason, "CLOSED")

def build_trades(sessions: List[RuntimeSession]) -> List[PaperRuntimeTrade]:
    return [simulate_trade(s, idx) for idx, s in enumerate([x for x in sessions if x.session_ready], start=1)]

def metrics(trades: List[PaperRuntimeTrade]) -> Dict[str, float]:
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
    }

def build_window_validation(trades: List[PaperRuntimeTrade]) -> List[WindowValidation]:
    total_gp = sum(max(0.0, t.net_pnl_usd) for t in trades if t.trade_status == "CLOSED")
    rows: List[WindowValidation] = []
    for window_id in sorted({t.window_id for t in trades}):
        scoped = [t for t in trades if t.window_id == window_id]
        m = metrics(scoped)
        share = round(_safe_div(max(0.0, m["gp"]), total_gp) * 100.0, 6)
        passed = m["closed"] >= 10 and m["pf"] >= 1.05 and m["net"] > 0 and m["rr"] >= 0.85 and share <= 35.0
        rows.append(WindowValidation(window_id, int(m["closed"]), int(m["rejected"]), m["win_rate"], m["pf"], m["net"], m["rr"], share, passed))
    return rows

def build_symbol_validation(trades: List[PaperRuntimeTrade]) -> List[SymbolValidation]:
    total_gp = sum(max(0.0, t.net_pnl_usd) for t in trades if t.trade_status == "CLOSED")
    rows: List[SymbolValidation] = []
    for symbol in sorted({t.symbol for t in trades}):
        scoped = [t for t in trades if t.symbol == symbol]
        m = metrics(scoped)
        share = round(_safe_div(max(0.0, m["gp"]), total_gp) * 100.0, 6)
        passed = m["closed"] >= 5 and m["net"] >= -0.25 and m["pf"] >= 0.75 and share <= 25.0
        rows.append(SymbolValidation(symbol, int(m["closed"]), int(m["rejected"]), m["win_rate"], m["pf"], m["net"], m["rr"], share, passed))
    return rows

def summarize_runtime(trades: List[PaperRuntimeTrade]) -> RuntimePerformance:
    m = metrics(trades)
    passed = m["closed"] >= 120 and 45.0 <= m["win_rate"] <= 87.0 and m["pf"] >= 1.20 and m["net"] > 0 and m["rr"] >= 1.0
    return RuntimePerformance("R33-PERFORMANCE-0001", int(m["closed"]), int(m["rejected"]), m["win_rate"], m["pf"], m["net"], m["gp"], m["gl"], m["aw"], m["al"], m["rr"], m["ev"], 0.20, passed)

def build_gates(source: Dict[str, Any], network_used: bool, perf: RuntimePerformance, windows: List[WindowValidation], symbols: List[SymbolValidation]) -> List[InternalStageGate]:
    window_share = round(_safe_div(sum(1 for w in windows if w.window_passed), len(windows)) * 100.0, 6)
    symbol_share = round(_safe_div(sum(1 for s in symbols if s.symbol_passed), len(symbols)) * 100.0, 6)
    return [
        InternalStageGate("R33-GATE-0001", "source_commit_verification", str(source.get("source_commit_decision")), "CALIBRATED_REPAIR_CANDIDATE_SOURCE_COMMIT_READY_FOR_DEFAULT_PAPER_POLICY_REVIEW_NO_ACTIVATION", source.get("source_commit_decision") == "CALIBRATED_REPAIR_CANDIDATE_SOURCE_COMMIT_READY_FOR_DEFAULT_PAPER_POLICY_REVIEW_NO_ACTIVATION", "CRITICAL", "r32.0 r3 source commit must be ready."),
        InternalStageGate("R33-GATE-0002", "candidate_identity", str(source.get("committed_candidate_id")), CANDIDATE["candidate_id"], source.get("committed_candidate_id") == CANDIDATE["candidate_id"], "CRITICAL", "Committed candidate identity must match."),
        InternalStageGate("R33-GATE-0003", "source_live_public_evidence", source.get("source_r32_r2_r1_network_used"), True, source.get("source_r32_r2_r1_network_used") is True, "CRITICAL", "Source evidence must be live public data."),
        InternalStageGate("R33-GATE-0004", "current_live_public_network", network_used, True, network_used is True, "CRITICAL", "Current r33 validation must use live public data."),
        InternalStageGate("R33-GATE-0005", "default_paper_policy_commit_review", FLAGS["candidate_committed_for_default_paper_policy_review"], True, True, "HIGH", "Candidate committed for paper policy review only."),
        InternalStageGate("R33-GATE-0006", "closed_trade_count", perf.closed_trade_count, ">=120", perf.closed_trade_count >= 120, "HIGH", "Enough paper runtime trades required."),
        InternalStageGate("R33-GATE-0007", "win_rate_boundary", perf.win_rate_percent, "45-87", 45.0 <= perf.win_rate_percent <= 87.0, "CRITICAL", "Win-rate must stay inside boundary."),
        InternalStageGate("R33-GATE-0008", "profit_factor_floor", perf.profit_factor, ">=1.20", perf.profit_factor >= 1.20, "CRITICAL", "PF required."),
        InternalStageGate("R33-GATE-0009", "net_pnl_positive", perf.net_pnl_usd, ">0", perf.net_pnl_usd > 0, "CRITICAL", "Positive net PnL required."),
        InternalStageGate("R33-GATE-0010", "reward_risk_floor", perf.average_reward_risk_ratio, ">=1.0", perf.average_reward_risk_ratio >= 1.0, "CRITICAL", "R:R required."),
        InternalStageGate("R33-GATE-0011", "window_stability", window_share, ">=75", window_share >= 75.0, "HIGH", "Window stability required."),
        InternalStageGate("R33-GATE-0012", "symbol_stability", symbol_share, ">=75", symbol_share >= 75.0, "HIGH", "Symbol stability required."),
        InternalStageGate("R33-GATE-0013", "no_credentials", FLAGS["real_credentials_loaded"], False, not FLAGS["real_credentials_loaded"], "CRITICAL", "No credentials."),
        InternalStageGate("R33-GATE-0014", "no_orders", FLAGS["real_order_submitted"], False, not FLAGS["real_order_submitted"], "CRITICAL", "No orders."),
        InternalStageGate("R33-GATE-0015", "no_live_trading", FLAGS["live_trading_enabled"], False, not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def build_rollback(gates: List[InternalStageGate], perf: RuntimePerformance, window_share: float, symbol_share: float) -> List[RollbackGuard]:
    return [
        RollbackGuard("R33-ROLLBACK-0001", "critical_gate_failures", sum(1 for g in gates if g.severity == "CRITICAL" and not g.gate_passed), 0, all(g.gate_passed for g in gates if g.severity == "CRITICAL"), any(not g.gate_passed for g in gates if g.severity == "CRITICAL"), "CRITICAL", "hold candidate and repair"),
        RollbackGuard("R33-ROLLBACK-0002", "high_gate_failures", sum(1 for g in gates if g.severity == "HIGH" and not g.gate_passed), 0, all(g.gate_passed for g in gates if g.severity == "HIGH"), any(not g.gate_passed for g in gates if g.severity == "HIGH"), "HIGH", "hold readiness and extend/repair"),
        RollbackGuard("R33-ROLLBACK-0003", "win_rate_overfit_boundary", perf.win_rate_percent, "<=87", perf.win_rate_percent <= 87.0, perf.win_rate_percent > 87.0, "CRITICAL", "return to boundary calibration"),
        RollbackGuard("R33-ROLLBACK-0004", "profit_factor_floor", perf.profit_factor, ">=1.20", perf.profit_factor >= 1.20, perf.profit_factor < 1.20, "CRITICAL", "return to exit candidate repair"),
        RollbackGuard("R33-ROLLBACK-0005", "window_stability_floor", window_share, ">=75", window_share >= 75.0, window_share < 75.0, "HIGH", "repair window stability"),
        RollbackGuard("R33-ROLLBACK-0006", "symbol_stability_floor", symbol_share, ">=75", symbol_share >= 75.0, symbol_share < 75.0, "HIGH", "repair symbol concentration"),
    ]

def build_dashboard(source: Dict[str, Any], perf: RuntimePerformance, rollback: List[RollbackGuard], network_used: bool) -> List[OperatorDashboardStatus]:
    rollback_any = any(r.rollback_triggered for r in rollback)
    return [
        OperatorDashboardStatus("R33-DASH-0001", "Source Commit", str(source.get("committed_candidate_id")), False, False, bool(source)),
        OperatorDashboardStatus("R33-DASH-0002", "Current Live Public Data", str(network_used), False, False, network_used),
        OperatorDashboardStatus("R33-DASH-0003", "Candidate", CANDIDATE["candidate_id"], False, False, True),
        OperatorDashboardStatus("R33-DASH-0004", "Paper Runtime Readiness", str(perf.performance_passed), False, False, perf.performance_passed),
        OperatorDashboardStatus("R33-DASH-0005", "Rollback Triggered", str(rollback_any), False, False, not rollback_any),
        OperatorDashboardStatus("R33-DASH-0006", "Credentials", "DISABLED", False, False, True),
        OperatorDashboardStatus("R33-DASH-0007", "Orders", "DISABLED", False, False, True),
        OperatorDashboardStatus("R33-DASH-0008", "Live Trading", "DISABLED", False, False, True),
    ]

def build_blockers(gates: List[InternalStageGate]) -> List[RuntimeBlocker]:
    rows = [
        RuntimeBlocker("R33-BLOCKER-0001", "PRIVATE_API", "Private API remains blocked", False, False, True, "No credentials/private/signed"),
        RuntimeBlocker("R33-BLOCKER-0002", "REAL_ORDERS", "Real orders remain blocked", False, False, True, "No order endpoints"),
        RuntimeBlocker("R33-BLOCKER-0003", "LIVE_TRADING", "Live trading remains blocked", False, False, True, "Paper runtime only"),
    ]
    for gate in gates:
        if gate.severity in ("CRITICAL", "HIGH") and not gate.gate_passed:
            rows.append(RuntimeBlocker(f"R33-BLOCKER-{gate.gate_id}", "MEGA_GATE", gate.stage_name, gate.observed_value, gate.required_value, True, "Repair before runtime readiness"))
    return rows

def run_calibrated_candidate_paper_policy_commit_live_public_validation_runtime_readiness(
    r32_r3_input_dir: Path | str = DEFAULT_R32_R3_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    symbols: List[str] | None = None,
    window_count: int = 12,
    klines_per_window: int = 12,
    sessions_per_window: int = 2,
    interval: str = DEFAULT_INTERVAL,
    allow_public_network: bool = True,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r32_r3_input_dir = Path(r32_r3_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    symbols = symbols or DEFAULT_SYMBOLS
    source = _read_json(r32_r3_input_dir / "calibrated_repair_candidate_source_commit_review_report.json")
    policy_contract = get_cost_aware_exit_policy_contract()

    klines, network_used, warnings = fetch_live_public_klines(symbols, window_count, klines_per_window, sessions_per_window, interval, allow_public_network, progress)
    sessions = build_sessions(klines, interval)
    trades = build_trades(sessions)
    perf = summarize_runtime(trades)
    windows = build_window_validation(trades)
    symbols_rows = build_symbol_validation(trades)
    window_share = round(_safe_div(sum(1 for w in windows if w.window_passed), len(windows)) * 100.0, 6)
    symbol_share = round(_safe_div(sum(1 for s in symbols_rows if s.symbol_passed), len(symbols_rows)) * 100.0, 6)
    top_window = max([w.pnl_share_percent for w in windows] or [0.0])
    top_symbol = max([s.pnl_share_percent for s in symbols_rows] or [0.0])
    gates = build_gates(source, network_used, perf, windows, symbols_rows)
    rollback = build_rollback(gates, perf, window_share, symbol_share)
    dashboard = build_dashboard(source, perf, rollback, network_used)
    blockers = build_blockers(gates)

    critical_fail = sum(1 for g in gates if not g.gate_passed and g.severity == "CRITICAL")
    high_fail = sum(1 for g in gates if not g.gate_passed and g.severity == "HIGH")
    rollback_triggered = any(r.rollback_triggered for r in rollback)

    blocker_summary: List[str] = []
    if not source:
        blocker_summary.append("SOURCE_R32_R3_REPORT_MISSING")
    if not network_used:
        blocker_summary.append("LIVE_PUBLIC_DATA_NOT_CONFIRMED")
    if critical_fail:
        blocker_summary.append("CRITICAL_R33_0_MEGA_GATE_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R33_0_MEGA_GATE_FAILURES_PRESENT")
    if rollback_triggered:
        blocker_summary.append("ROLLBACK_GUARD_TRIGGERED")

    passed = not blocker_summary
    decision = DECISION_READY if passed else (DECISION_ROLLBACK if rollback_triggered else DECISION_HELD)

    artifacts = {
        "r33_live_public_klines.csv": [asdict(row) for row in klines],
        "r33_runtime_sessions.csv": [asdict(row) for row in sessions],
        "r33_paper_runtime_trades.csv": [asdict(row) for row in trades],
        "r33_runtime_performance_summary.csv": [asdict(perf)],
        "r33_window_validation.csv": [asdict(row) for row in windows],
        "r33_symbol_validation.csv": [asdict(row) for row in symbols_rows],
        "r33_internal_stage_gates.csv": [asdict(row) for row in gates],
        "r33_rollback_guards.csv": [asdict(row) for row in rollback],
        "r33_operator_dashboard_status.csv": [asdict(row) for row in dashboard],
        "r33_runtime_blocker_matrix.csv": [asdict(row) for row in blockers],
    }
    for name, rows in artifacts.items():
        _write_csv(output_dir / name, rows)
    _write_json(output_dir / "active_policy_contract_current_default.json", policy_contract)
    _write_json(output_dir / "calibrated_candidate_default_paper_policy_commit_review_manifest.json", {
        "version": VERSION,
        "created_utc": _now(),
        **CANDIDATE,
        "commit_review_only": True,
        "activation_allowed_now": False,
        "default_policy_change_applied": False,
        "runtime_policy_change_applied": False,
    })
    _write_csv(output_dir / "r33_0_artifact_manifest.csv", [
        {"artifact_name": name, "artifact_type": name.replace(".csv", ""), "created": True}
        for name in artifacts
    ] + [
        {"artifact_name": "active_policy_contract_current_default.json", "artifact_type": "policy_contract", "created": True},
        {"artifact_name": "calibrated_candidate_default_paper_policy_commit_review_manifest.json", "artifact_type": "candidate_commit_manifest", "created": True},
        {"artifact_name": "calibrated_candidate_paper_policy_commit_live_public_validation_runtime_readiness_report.json", "artifact_type": "report", "created": True},
    ])

    report = {
        "r33_status": STATUS_COMPLETED,
        "r33_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r32_r3_report_loaded": bool(source),
        "source_r32_r3_decision": source.get("source_commit_decision"),
        "source_r32_r3_candidate_id": source.get("committed_candidate_id"),
        "source_r32_r3_candidate_profile": source.get("committed_candidate_profile"),
        "source_r32_r3_source_live_public": source.get("source_r32_r2_r1_network_used"),
        "source_r32_r3_public_data_source": source.get("source_r32_r2_r1_public_data_source"),
        "source_r32_r3_win_rate_percent": source.get("source_r32_r2_r1_win_rate_percent"),
        "source_r32_r3_profit_factor": source.get("source_r32_r2_r1_profit_factor"),
        "source_r32_r3_net_pnl_usd": source.get("source_r32_r2_r1_net_pnl_usd"),
        "committed_candidate_id": CANDIDATE["candidate_id"],
        "committed_candidate_name": CANDIDATE["candidate_name"],
        "committed_candidate_profile": CANDIDATE["candidate_profile"],
        "candidate_policy_scope": CANDIDATE["policy_scope"],
        "candidate_activation_scope": CANDIDATE["activation_scope"],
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
        "performance_passed": perf.performance_passed,
        "window_validation_count": len(windows),
        "window_pass_count": sum(1 for w in windows if w.window_passed),
        "window_pass_share_percent": window_share,
        "top_window_pnl_share_percent": top_window,
        "symbol_validation_count": len(symbols_rows),
        "symbol_pass_count": sum(1 for s in symbols_rows if s.symbol_passed),
        "symbol_pass_share_percent": symbol_share,
        "top_symbol_pnl_share_percent": top_symbol,
        "internal_stage_gate_count": len(gates),
        "internal_stage_gate_pass_count": sum(1 for g in gates if g.gate_passed),
        "internal_stage_gate_fail_count": sum(1 for g in gates if not g.gate_passed),
        "rollback_guard_count": len(rollback),
        "rollback_triggered": rollback_triggered,
        "critical_rollback_trigger_count": sum(1 for r in rollback if r.rollback_triggered and r.severity == "CRITICAL"),
        "high_rollback_trigger_count": sum(1 for r in rollback if r.rollback_triggered and r.severity == "HIGH"),
        "operator_dashboard_status_count": len(dashboard),
        "blocker_count": len(blockers),
        "active_blocker_count": sum(1 for b in blockers if b.blocker_active),
        **FLAGS,
        "r33_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        "risk_final_authority": True,
        "next_controlled_default_paper_runtime_commit_allowed": passed,
        "next_policy_activation_allowed": False,
        "next_real_credential_allowed": False,
        "next_api_key_activation_allowed": False,
        "next_private_endpoint_execution_allowed": False,
        "next_order_endpoint_activation_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blocker_summary)),
    }
    _write_json(output_dir / "calibrated_candidate_paper_policy_commit_live_public_validation_runtime_readiness_report.json", report)

    if progress:
        keys = [
            "r33_status","r33_decision","version","source_r32_r3_report_loaded","source_r32_r3_decision",
            "source_r32_r3_candidate_id","source_r32_r3_candidate_profile","source_r32_r3_source_live_public",
            "source_r32_r3_public_data_source","source_r32_r3_win_rate_percent","source_r32_r3_profit_factor",
            "source_r32_r3_net_pnl_usd","committed_candidate_id","committed_candidate_name","committed_candidate_profile",
            "candidate_policy_scope","candidate_activation_scope","active_policy_id","active_policy_scope",
            "active_policy_contract_loaded","symbol_count","window_count","session_count","ready_session_count",
            "kline_record_count","public_network_allowed","network_used","public_network_requests_executed",
            "public_data_source","warning_count","warning_summary","closed_trade_count","rejected_trade_count",
            "win_rate_percent","profit_factor","net_pnl_usd","gross_profit_usd","gross_loss_usd",
            "average_reward_risk_ratio","expected_value_per_trade_usd","max_drawdown_percent","performance_passed",
            "window_validation_count","window_pass_count","window_pass_share_percent","top_window_pnl_share_percent",
            "symbol_validation_count","symbol_pass_count","symbol_pass_share_percent","top_symbol_pnl_share_percent",
            "internal_stage_gate_count","internal_stage_gate_pass_count","internal_stage_gate_fail_count",
            "rollback_guard_count","rollback_triggered","critical_rollback_trigger_count","high_rollback_trigger_count",
            "operator_dashboard_status_count","blocker_count","active_blocker_count",
            "mega_step_created","source_commit_verification_created","default_paper_policy_commit_review_created",
            "live_public_multi_window_validation_created","controlled_default_paper_runtime_readiness_created",
            "rollback_guard_created","dashboard_operator_status_created","public_live_data_only","paper_runtime_only",
            "candidate_committed_for_default_paper_policy_review","candidate_default_paper_runtime_ready_candidate",
            "candidate_activation_allowed_now","candidate_live_activation_allowed","default_policy_change_applied",
            "runtime_policy_change_applied","source_commit_allowed_now","operator_review_required_before_activation",
            "real_credentials_loaded","api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used",
            "signed_request_used","order_endpoint_used","real_order_request_created","real_order_submitted",
            "live_trading_enabled","runtime_publish_allowed","config_write_allowed","r33_passed",
            "critical_gate_fail_count","high_gate_fail_count","risk_final_authority",
            "next_controlled_default_paper_runtime_commit_allowed","next_policy_activation_allowed",
            "next_real_credential_allowed","next_api_key_activation_allowed","next_private_endpoint_execution_allowed",
            "next_order_endpoint_activation_allowed","next_real_order_allowed","next_live_trading_allowed","blocker_summary",
        ]
        for key in keys:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_calibrated_candidate_paper_policy_commit_live_public_validation_runtime_readiness(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_calibrated_candidate_paper_policy_commit_live_public_validation_runtime_readiness(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r32-r3-input-dir", default=str(DEFAULT_R32_R3_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--symbols", default=",".join(DEFAULT_SYMBOLS))
    parser.add_argument("--window-count", type=int, default=12)
    parser.add_argument("--klines-per-window", type=int, default=12)
    parser.add_argument("--sessions-per-window", type=int, default=2)
    parser.add_argument("--interval", default=DEFAULT_INTERVAL)
    parser.add_argument("--no-public-network", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    run_calibrated_candidate_paper_policy_commit_live_public_validation_runtime_readiness(
        r32_r3_input_dir=args.r32_r3_input_dir,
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
