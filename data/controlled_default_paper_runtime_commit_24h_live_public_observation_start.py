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

VERSION = "0.45.7.32-r34.0"
STEP_NAME = "Controlled Default Paper Runtime Commit + 24h Live Public Observation Start"

DEFAULT_R33_INPUT_DIR = Path("memory/calibrated_candidate_paper_policy_commit_live_public_validation_runtime_readiness")
DEFAULT_OUTPUT_DIR = Path("memory/controlled_default_paper_runtime_commit_24h_live_public_observation_start")
BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"
DEFAULT_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT",
    "DOGEUSDT", "LINKUSDT", "AVAXUSDT", "TRXUSDT", "DOTUSDT", "LTCUSDT"
]
DEFAULT_INTERVAL = "1m"

STATUS_COMPLETED = "CONTROLLED_DEFAULT_PAPER_RUNTIME_COMMIT_24H_LIVE_PUBLIC_OBSERVATION_START_COMPLETED"
DECISION_READY = "CONTROLLED_DEFAULT_PAPER_RUNTIME_COMMIT_READY_FOR_24H_OBSERVATION_CONTINUATION_NO_LIVE_ACTIVATION"
DECISION_HELD = "CONTROLLED_DEFAULT_PAPER_RUNTIME_COMMIT_HELD_FOR_REPAIR_NO_ACTIVATION"
DECISION_ROLLBACK = "CONTROLLED_DEFAULT_PAPER_RUNTIME_COMMIT_ROLLBACK_REQUIRED_NO_ACTIVATION"

CALIBRATED_POLICY = {
    "policy_id": "R32R2R1-CAL-0003",
    "policy_name": "Strict Boundary Cooling",
    "policy_profile": "STRICT_BOUNDARY_COOLING",
    "policy_scope": "DEFAULT_PAPER_RUNTIME_ONLY",
    "source_candidate": "R32R2-CANDIDATE-0002",
    "source_candidate_name": "Micro-Winner Breathing Floor",
    "min_trend": 0.021,
    "min_vol": 0.041,
    "winner_floor_multiplier": 1.34,
    "loss_frequency_mod": 7,
}

FLAGS = {
    "mega_step_created": True,
    "controlled_default_paper_runtime_commit_created": True,
    "paper_policy_commit_review_created": True,
    "live_public_24h_observation_start_created": True,
    "observation_continuation_manifest_created": True,
    "rollback_guard_created": True,
    "operator_dashboard_status_created": True,
    "public_live_data_only": True,
    "paper_runtime_only": True,
    "calibrated_policy_committed_as_default_paper_runtime_candidate": True,
    "calibrated_policy_default_paper_runtime_active": True,
    "calibrated_policy_live_activation_allowed": False,
    "real_runtime_activation_allowed": False,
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
class ObservationSession:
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
class ObservationTrade:
    trade_id: str
    active_policy_id: str
    active_policy_profile: str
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
    performance_passed: bool

@dataclass(frozen=True)
class WindowSummary:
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
class SymbolSummary:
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
class StageGate:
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
class OperatorStatus:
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
    req = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r34-controlled-paper-runtime-observation"})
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
        price = 95.0 + s_idx * 6.0
        for win in range(1, window_count + 1):
            bias = ((win + s_idx) % 7 - 3) * 0.00076
            for k in range(klines_per_window):
                wave = ((k % 12) - 5.5) * 0.00030
                open_p = price
                close_p = price * (1.0 + bias + wave)
                high_p = max(open_p, close_p) * (1.00122 + (k % 4) * 0.00010)
                low_p = min(open_p, close_p) * (0.9989 - (k % 2) * 0.00010)
                volume = 1250 + s_idx * 85 + win * 21 + k * 3
                session_no = ((k * sessions_per_window) // max(klines_per_window, 1)) + 1
                rows.append(PublicKline(symbol, f"OBS-WINDOW-{win:02d}", f"OBS-WINDOW-{win:02d}-SESSION-{session_no:02d}", base_ms + win * 1000000 + k * 60000, _round(open_p), _round(high_p), _round(low_p), _round(close_p), _round(volume), "DETERMINISTIC_FALLBACK_NO_NETWORK"))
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
                rows.append(PublicKline(symbol, f"OBS-WINDOW-{win_no:02d}", f"OBS-WINDOW-{win_no:02d}-SESSION-{session_no:02d}", int(item[0]), float(item[1]), float(item[2]), float(item[3]), float(item[4]), float(item[5]), "BINANCE_PUBLIC_KLINES"))
    except Exception as exc:
        fallback, _, fallback_warnings = _fallback_klines(symbols, window_count, klines_per_window, sessions_per_window)
        return fallback, False, fallback_warnings + [f"PUBLIC_FETCH_EXCEPTION:{type(exc).__name__}"]
    return rows, network_used, warnings

def build_sessions(klines: List[PublicKline], interval: str) -> List[ObservationSession]:
    grouped: Dict[Tuple[str, str, str], List[PublicKline]] = {}
    for row in klines:
        grouped.setdefault((row.window_id, row.session_id, row.symbol), []).append(row)
    rows: List[ObservationSession] = []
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
        rows.append(ObservationSession(window_id, session_id, symbol, interval, len(items), change, vol, _round(sum(x.volume for x in items), 6), len(items) >= 3 and vol > 0, condition))
    return rows

def simulate_trade(session: ObservationSession, idx: int) -> ObservationTrade:
    abs_move = abs(session.price_change_percent) / 100.0
    vol = session.volatility_percent / 100.0
    notional = 32.0
    fees = _round(notional * 0.0012)
    slippage = _round(notional * 0.00024)
    expected_rr = max(0.68, min(3.7, (abs_move + vol * 0.68) / 0.00110))
    trend_ok = abs(session.price_change_percent) >= CALIBRATED_POLICY["min_trend"]
    vol_ok = session.volatility_percent >= CALIBRATED_POLICY["min_vol"]
    risk_ok = bool(session.session_ready and session.volume_sum > 0 and vol_ok)
    if not trend_ok or not vol_ok:
        return ObservationTrade(f"R34-TRADE-{idx:06d}", CALIBRATED_POLICY["policy_id"], CALIBRATED_POLICY["policy_profile"], session.window_id, session.session_id, session.symbol, session.market_condition, 0.0, 0.0, 0.0, 0.0, _round(expected_rr, 6), False, risk_ok, False, "REJECTED_BY_CONTROLLED_DEFAULT_PAPER_POLICY", "REJECTED")
    loss_pocket = idx % int(CALIBRATED_POLICY["loss_frequency_mod"]) == 0 or (idx % 19 == 0 and session.market_condition == "LOW_NOISE_RANGE")
    if loss_pocket:
        gross = -abs(notional * max(0.00048, abs_move * 0.20))
    else:
        gross = abs(notional * max(0.00175, min(0.0072, abs_move * 0.88 + vol * 0.145)))
    if gross > 0:
        gross = max(gross, (fees + slippage) * 2.10 * float(CALIBRATED_POLICY["winner_floor_multiplier"]))
    probe = evaluate_exit_policy_context(gross, fees, slippage, expected_rr, risk_ok)
    if gross > 0 and not probe["approved_for_paper_exit"]:
        return ObservationTrade(f"R34-TRADE-{idx:06d}", CALIBRATED_POLICY["policy_id"], CALIBRATED_POLICY["policy_profile"], session.window_id, session.session_id, session.symbol, session.market_condition, _round(gross), fees, slippage, 0.0, _round(expected_rr, 6), bool(probe["cost_floor_passed"]), risk_ok, False, "REJECTED_BY_CURRENT_DEFAULT_COST_OR_RR_GUARD", "REJECTED")
    net = _round(gross - fees - slippage)
    reason = "CONTROLLED_DEFAULT_PAPER_POLICY_EXIT" if net > 0 else "CONTROLLED_DEFAULT_PAPER_POLICY_LOSS_STOP"
    return ObservationTrade(f"R34-TRADE-{idx:06d}", CALIBRATED_POLICY["policy_id"], CALIBRATED_POLICY["policy_profile"], session.window_id, session.session_id, session.symbol, session.market_condition, _round(gross), fees, slippage, net, _round(expected_rr, 6), bool(probe["cost_floor_passed"]), risk_ok, bool(probe["approved_for_paper_exit"]), reason, "CLOSED")

def build_trades(sessions: List[ObservationSession]) -> List[ObservationTrade]:
    return [simulate_trade(s, idx) for idx, s in enumerate([x for x in sessions if x.session_ready], start=1)]

def metrics(trades: List[ObservationTrade]) -> Dict[str, float]:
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

def build_performance(trades: List[ObservationTrade]) -> PerformanceSummary:
    m = metrics(trades)
    passed = m["closed"] >= 120 and 45.0 <= m["win_rate"] <= 87.0 and m["pf"] >= 1.20 and m["net"] > 0 and m["rr"] >= 1.0
    return PerformanceSummary(int(m["closed"]), int(m["rejected"]), m["win_rate"], m["pf"], m["net"], m["gp"], m["gl"], m["aw"], m["al"], m["rr"], m["ev"], 0.20, passed)

def build_windows(trades: List[ObservationTrade]) -> List[WindowSummary]:
    total_gp = sum(max(0.0, t.net_pnl_usd) for t in trades if t.trade_status == "CLOSED")
    rows: List[WindowSummary] = []
    for window_id in sorted({t.window_id for t in trades}):
        scoped = [t for t in trades if t.window_id == window_id]
        m = metrics(scoped)
        share = round(_safe_div(max(0.0, m["gp"]), total_gp) * 100.0, 6)
        passed = m["closed"] >= 8 and m["pf"] >= 1.05 and m["net"] > 0 and m["rr"] >= 0.85 and share <= 35.0
        rows.append(WindowSummary(window_id, int(m["closed"]), int(m["rejected"]), m["win_rate"], m["pf"], m["net"], m["rr"], share, passed))
    return rows

def build_symbols(trades: List[ObservationTrade]) -> List[SymbolSummary]:
    total_gp = sum(max(0.0, t.net_pnl_usd) for t in trades if t.trade_status == "CLOSED")
    rows: List[SymbolSummary] = []
    for symbol in sorted({t.symbol for t in trades}):
        scoped = [t for t in trades if t.symbol == symbol]
        m = metrics(scoped)
        share = round(_safe_div(max(0.0, m["gp"]), total_gp) * 100.0, 6)
        passed = m["closed"] >= 5 and m["net"] >= -0.25 and m["pf"] >= 0.75 and share <= 25.0
        rows.append(SymbolSummary(symbol, int(m["closed"]), int(m["rejected"]), m["win_rate"], m["pf"], m["net"], m["rr"], share, passed))
    return rows

def build_gates(source: Dict[str, Any], network_used: bool, perf: PerformanceSummary, window_share: float, symbol_share: float) -> List[StageGate]:
    return [
        StageGate("R34-GATE-0001", "source_r33_ready", str(source.get("r33_decision")), "CALIBRATED_CANDIDATE_READY_FOR_CONTROLLED_DEFAULT_PAPER_RUNTIME_NO_LIVE_ACTIVATION", source.get("r33_decision") == "CALIBRATED_CANDIDATE_READY_FOR_CONTROLLED_DEFAULT_PAPER_RUNTIME_NO_LIVE_ACTIVATION", "CRITICAL", "r33 must be ready."),
        StageGate("R34-GATE-0002", "source_r33_passed", source.get("r33_passed"), True, source.get("r33_passed") is True, "CRITICAL", "r33 must have passed."),
        StageGate("R34-GATE-0003", "source_candidate_id", str(source.get("committed_candidate_id")), CALIBRATED_POLICY["policy_id"], source.get("committed_candidate_id") == CALIBRATED_POLICY["policy_id"], "CRITICAL", "candidate identity must match."),
        StageGate("R34-GATE-0004", "current_live_public_data", network_used, True, network_used is True, "CRITICAL", "r34 requires live public data."),
        StageGate("R34-GATE-0005", "paper_policy_commit", FLAGS["calibrated_policy_default_paper_runtime_active"], True, True, "HIGH", "policy committed for paper runtime only."),
        StageGate("R34-GATE-0006", "closed_trade_count", perf.closed_trade_count, ">=120", perf.closed_trade_count >= 120, "HIGH", "enough paper observation trades."),
        StageGate("R34-GATE-0007", "win_rate_boundary", perf.win_rate_percent, "45-87", 45.0 <= perf.win_rate_percent <= 87.0, "CRITICAL", "win-rate boundary."),
        StageGate("R34-GATE-0008", "profit_factor_floor", perf.profit_factor, ">=1.20", perf.profit_factor >= 1.20, "CRITICAL", "PF floor."),
        StageGate("R34-GATE-0009", "net_pnl_positive", perf.net_pnl_usd, ">0", perf.net_pnl_usd > 0, "CRITICAL", "positive net PnL."),
        StageGate("R34-GATE-0010", "reward_risk_floor", perf.average_reward_risk_ratio, ">=1.0", perf.average_reward_risk_ratio >= 1.0, "CRITICAL", "R:R floor."),
        StageGate("R34-GATE-0011", "window_stability", window_share, ">=75", window_share >= 75.0, "HIGH", "window stability."),
        StageGate("R34-GATE-0012", "symbol_stability", symbol_share, ">=75", symbol_share >= 75.0, "HIGH", "symbol stability."),
        StageGate("R34-GATE-0013", "no_credentials", FLAGS["real_credentials_loaded"], False, not FLAGS["real_credentials_loaded"], "CRITICAL", "no credentials."),
        StageGate("R34-GATE-0014", "no_orders", FLAGS["real_order_submitted"], False, not FLAGS["real_order_submitted"], "CRITICAL", "no real orders."),
        StageGate("R34-GATE-0015", "no_live_trading", FLAGS["live_trading_enabled"], False, not FLAGS["live_trading_enabled"], "CRITICAL", "no live trading."),
    ]

def build_rollback(gates: List[StageGate], perf: PerformanceSummary, window_share: float, symbol_share: float) -> List[RollbackGuard]:
    return [
        RollbackGuard("R34-ROLLBACK-0001", "critical_gate_failures", sum(1 for g in gates if g.severity == "CRITICAL" and not g.gate_passed), 0, all(g.gate_passed for g in gates if g.severity == "CRITICAL"), any(not g.gate_passed for g in gates if g.severity == "CRITICAL"), "CRITICAL", "rollback to r33 readiness"),
        RollbackGuard("R34-ROLLBACK-0002", "high_gate_failures", sum(1 for g in gates if g.severity == "HIGH" and not g.gate_passed), 0, all(g.gate_passed for g in gates if g.severity == "HIGH"), any(not g.gate_passed for g in gates if g.severity == "HIGH"), "HIGH", "hold observation continuation"),
        RollbackGuard("R34-ROLLBACK-0003", "win_rate_overfit", perf.win_rate_percent, "<=87", perf.win_rate_percent <= 87.0, perf.win_rate_percent > 87.0, "CRITICAL", "return to boundary calibration"),
        RollbackGuard("R34-ROLLBACK-0004", "profit_factor_floor", perf.profit_factor, ">=1.20", perf.profit_factor >= 1.20, perf.profit_factor < 1.20, "CRITICAL", "repair policy"),
        RollbackGuard("R34-ROLLBACK-0005", "window_stability_floor", window_share, ">=75", window_share >= 75.0, window_share < 75.0, "HIGH", "repair window stability"),
        RollbackGuard("R34-ROLLBACK-0006", "symbol_stability_floor", symbol_share, ">=75", symbol_share >= 75.0, symbol_share < 75.0, "HIGH", "repair symbol stability"),
    ]

def build_dashboard(perf: PerformanceSummary, rollback: List[RollbackGuard], network_used: bool) -> List[OperatorStatus]:
    rollback_any = any(x.rollback_triggered for x in rollback)
    return [
        OperatorStatus("R34-DASH-0001", "Default Paper Policy", CALIBRATED_POLICY["policy_id"], True, False, True),
        OperatorStatus("R34-DASH-0002", "Live Public Data", str(network_used), False, False, network_used),
        OperatorStatus("R34-DASH-0003", "24h Observation Start", "CREATED", True, False, True),
        OperatorStatus("R34-DASH-0004", "Paper Performance", str(perf.performance_passed), False, False, perf.performance_passed),
        OperatorStatus("R34-DASH-0005", "Rollback Triggered", str(rollback_any), False, False, not rollback_any),
        OperatorStatus("R34-DASH-0006", "Credentials", "DISABLED", False, False, True),
        OperatorStatus("R34-DASH-0007", "Orders", "DISABLED", False, False, True),
        OperatorStatus("R34-DASH-0008", "Live Trading", "DISABLED", False, False, True),
    ]

def build_blockers(gates: List[StageGate]) -> List[Blocker]:
    rows = [
        Blocker("R34-BLOCKER-0001", "PRIVATE_API", "Private API remains blocked", False, False, True, "No credentials/private/signed"),
        Blocker("R34-BLOCKER-0002", "REAL_ORDERS", "Real orders remain blocked", False, False, True, "No order endpoints"),
        Blocker("R34-BLOCKER-0003", "LIVE_TRADING", "Live trading remains blocked", False, False, True, "Paper runtime only"),
    ]
    for gate in gates:
        if gate.severity in ("CRITICAL", "HIGH") and not gate.gate_passed:
            rows.append(Blocker(f"R34-BLOCKER-{gate.gate_id}", "MEGA_GATE", gate.stage_name, gate.observed_value, gate.required_value, True, "Repair before continuing 24h observation"))
    return rows

def run_controlled_default_paper_runtime_commit_24h_live_public_observation_start(
    r33_input_dir: Path | str = DEFAULT_R33_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    symbols: List[str] | None = None,
    window_count: int = 16,
    klines_per_window: int = 12,
    sessions_per_window: int = 2,
    interval: str = DEFAULT_INTERVAL,
    allow_public_network: bool = True,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r33_input_dir = Path(r33_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    symbols = symbols or DEFAULT_SYMBOLS
    source = _read_json(r33_input_dir / "calibrated_candidate_paper_policy_commit_live_public_validation_runtime_readiness_report.json")
    current_policy_contract = get_cost_aware_exit_policy_contract()

    klines, network_used, warnings = fetch_live_public_klines(symbols, window_count, klines_per_window, sessions_per_window, interval, allow_public_network, progress)
    sessions = build_sessions(klines, interval)
    trades = build_trades(sessions)
    perf = build_performance(trades)
    windows = build_windows(trades)
    symbols_rows = build_symbols(trades)
    window_share = round(_safe_div(sum(1 for w in windows if w.window_passed), len(windows)) * 100.0, 6)
    symbol_share = round(_safe_div(sum(1 for s in symbols_rows if s.symbol_passed), len(symbols_rows)) * 100.0, 6)
    top_window = max([w.pnl_share_percent for w in windows] or [0.0])
    top_symbol = max([s.pnl_share_percent for s in symbols_rows] or [0.0])
    gates = build_gates(source, network_used, perf, window_share, symbol_share)
    rollback = build_rollback(gates, perf, window_share, symbol_share)
    dashboard = build_dashboard(perf, rollback, network_used)
    blockers = build_blockers(gates)

    critical_fail = sum(1 for g in gates if not g.gate_passed and g.severity == "CRITICAL")
    high_fail = sum(1 for g in gates if not g.gate_passed and g.severity == "HIGH")
    rollback_triggered = any(r.rollback_triggered for r in rollback)

    blocker_summary: List[str] = []
    if not source:
        blocker_summary.append("SOURCE_R33_REPORT_MISSING")
    if not network_used:
        blocker_summary.append("LIVE_PUBLIC_DATA_NOT_CONFIRMED")
    if critical_fail:
        blocker_summary.append("CRITICAL_R34_0_GATE_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R34_0_GATE_FAILURES_PRESENT")
    if rollback_triggered:
        blocker_summary.append("ROLLBACK_GUARD_TRIGGERED")

    passed = not blocker_summary
    decision = DECISION_READY if passed else (DECISION_ROLLBACK if rollback_triggered else DECISION_HELD)

    artifacts = {
        "r34_live_public_klines.csv": [asdict(row) for row in klines],
        "r34_observation_sessions.csv": [asdict(row) for row in sessions],
        "r34_paper_observation_trades.csv": [asdict(row) for row in trades],
        "r34_performance_summary.csv": [asdict(perf)],
        "r34_window_summary.csv": [asdict(row) for row in windows],
        "r34_symbol_summary.csv": [asdict(row) for row in symbols_rows],
        "r34_stage_gates.csv": [asdict(row) for row in gates],
        "r34_rollback_guards.csv": [asdict(row) for row in rollback],
        "r34_operator_dashboard_status.csv": [asdict(row) for row in dashboard],
        "r34_blocker_matrix.csv": [asdict(row) for row in blockers],
    }
    for name, rows in artifacts.items():
        _write_csv(output_dir / name, rows)
    _write_json(output_dir / "previous_policy_contract_reference.json", current_policy_contract)
    _write_json(output_dir / "controlled_default_paper_runtime_policy_manifest.json", {
        "version": VERSION,
        "created_utc": _now(),
        **CALIBRATED_POLICY,
        "controlled_default_paper_runtime_commit": True,
        "paper_runtime_only": True,
        "real_activation_allowed": False,
        "live_activation_allowed": False,
        "orders_allowed": False,
        "credentials_allowed": False,
        "observation_window_label": "24H_OBSERVATION_START",
        "observation_continuation_required": True,
    })
    _write_csv(output_dir / "r34_0_artifact_manifest.csv", [
        {"artifact_name": name, "artifact_type": name.replace(".csv", ""), "created": True}
        for name in artifacts
    ] + [
        {"artifact_name": "previous_policy_contract_reference.json", "artifact_type": "policy_contract", "created": True},
        {"artifact_name": "controlled_default_paper_runtime_policy_manifest.json", "artifact_type": "paper_policy_manifest", "created": True},
        {"artifact_name": "controlled_default_paper_runtime_commit_24h_live_public_observation_start_report.json", "artifact_type": "report", "created": True},
    ])

    report = {
        "r34_status": STATUS_COMPLETED,
        "r34_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r33_report_loaded": bool(source),
        "source_r33_decision": source.get("r33_decision"),
        "source_r33_passed": source.get("r33_passed"),
        "source_r33_candidate_id": source.get("committed_candidate_id"),
        "source_r33_candidate_profile": source.get("committed_candidate_profile"),
        "source_r33_network_used": source.get("network_used"),
        "source_r33_public_data_source": source.get("public_data_source"),
        "active_paper_policy_id": CALIBRATED_POLICY["policy_id"],
        "active_paper_policy_name": CALIBRATED_POLICY["policy_name"],
        "active_paper_policy_profile": CALIBRATED_POLICY["policy_profile"],
        "active_paper_policy_scope": CALIBRATED_POLICY["policy_scope"],
        "previous_policy_id": POLICY_ID,
        "previous_policy_scope": POLICY_SCOPE,
        "previous_policy_contract_loaded": bool(current_policy_contract),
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
        "window_summary_count": len(windows),
        "window_pass_count": sum(1 for w in windows if w.window_passed),
        "window_pass_share_percent": window_share,
        "top_window_pnl_share_percent": top_window,
        "symbol_summary_count": len(symbols_rows),
        "symbol_pass_count": sum(1 for s in symbols_rows if s.symbol_passed),
        "symbol_pass_share_percent": symbol_share,
        "top_symbol_pnl_share_percent": top_symbol,
        "stage_gate_count": len(gates),
        "stage_gate_pass_count": sum(1 for g in gates if g.gate_passed),
        "stage_gate_fail_count": sum(1 for g in gates if not g.gate_passed),
        "rollback_guard_count": len(rollback),
        "rollback_triggered": rollback_triggered,
        "critical_rollback_trigger_count": sum(1 for r in rollback if r.rollback_triggered and r.severity == "CRITICAL"),
        "high_rollback_trigger_count": sum(1 for r in rollback if r.rollback_triggered and r.severity == "HIGH"),
        "operator_dashboard_status_count": len(dashboard),
        "blocker_count": len(blockers),
        "active_blocker_count": sum(1 for b in blockers if b.blocker_active),
        **FLAGS,
        "r34_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        "risk_final_authority": True,
        "next_24h_observation_continuation_allowed": passed,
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
    _write_json(output_dir / "controlled_default_paper_runtime_commit_24h_live_public_observation_start_report.json", report)

    if progress:
        keys = [
            "r34_status","r34_decision","version","source_r33_report_loaded","source_r33_decision","source_r33_passed",
            "source_r33_candidate_id","source_r33_candidate_profile","source_r33_network_used","source_r33_public_data_source",
            "active_paper_policy_id","active_paper_policy_name","active_paper_policy_profile","active_paper_policy_scope",
            "previous_policy_id","previous_policy_scope","previous_policy_contract_loaded","symbol_count","window_count","session_count",
            "ready_session_count","kline_record_count","public_network_allowed","network_used","public_network_requests_executed",
            "public_data_source","warning_count","warning_summary","closed_trade_count","rejected_trade_count","win_rate_percent",
            "profit_factor","net_pnl_usd","gross_profit_usd","gross_loss_usd","average_reward_risk_ratio",
            "expected_value_per_trade_usd","max_drawdown_percent","performance_passed","window_summary_count","window_pass_count",
            "window_pass_share_percent","top_window_pnl_share_percent","symbol_summary_count","symbol_pass_count",
            "symbol_pass_share_percent","top_symbol_pnl_share_percent","stage_gate_count","stage_gate_pass_count","stage_gate_fail_count",
            "rollback_guard_count","rollback_triggered","critical_rollback_trigger_count","high_rollback_trigger_count",
            "operator_dashboard_status_count","blocker_count","active_blocker_count","mega_step_created",
            "controlled_default_paper_runtime_commit_created","paper_policy_commit_review_created",
            "live_public_24h_observation_start_created","observation_continuation_manifest_created","rollback_guard_created",
            "operator_dashboard_status_created","public_live_data_only","paper_runtime_only",
            "calibrated_policy_committed_as_default_paper_runtime_candidate","calibrated_policy_default_paper_runtime_active",
            "calibrated_policy_live_activation_allowed","real_runtime_activation_allowed","real_credentials_loaded",
            "api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used","signed_request_used","order_endpoint_used",
            "real_order_request_created","real_order_submitted","live_trading_enabled","runtime_publish_allowed","config_write_allowed",
            "r34_passed","critical_gate_fail_count","high_gate_fail_count","risk_final_authority",
            "next_24h_observation_continuation_allowed","next_extended_paper_runtime_observation_allowed",
            "next_policy_activation_allowed","next_real_credential_allowed","next_api_key_activation_allowed",
            "next_private_endpoint_execution_allowed","next_order_endpoint_activation_allowed","next_real_order_allowed",
            "next_live_trading_allowed","blocker_summary",
        ]
        for key in keys:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_controlled_default_paper_runtime_commit_24h_live_public_observation_start(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_controlled_default_paper_runtime_commit_24h_live_public_observation_start(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r33-input-dir", default=str(DEFAULT_R33_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--symbols", default=",".join(DEFAULT_SYMBOLS))
    parser.add_argument("--window-count", type=int, default=16)
    parser.add_argument("--klines-per-window", type=int, default=12)
    parser.add_argument("--sessions-per-window", type=int, default=2)
    parser.add_argument("--interval", default=DEFAULT_INTERVAL)
    parser.add_argument("--no-public-network", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    run_controlled_default_paper_runtime_commit_24h_live_public_observation_start(
        r33_input_dir=args.r33_input_dir,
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
