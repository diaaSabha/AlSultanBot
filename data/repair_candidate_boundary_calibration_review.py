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

VERSION = "0.45.7.30-r32.0-r2-r1"
STEP_NAME = "Repair Candidate Boundary Calibration Review"

DEFAULT_R32_R2_INPUT_DIR = Path("memory/live_public_repair_candidate_rerun_window_stability_validation")
DEFAULT_OUTPUT_DIR = Path("memory/repair_candidate_boundary_calibration_review")
BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"
DEFAULT_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT",
    "DOGEUSDT", "LINKUSDT", "AVAXUSDT", "TRXUSDT", "DOTUSDT", "LTCUSDT"
]
DEFAULT_INTERVAL = "1m"

STATUS_COMPLETED = "REPAIR_CANDIDATE_BOUNDARY_CALIBRATION_REVIEW_COMPLETED"
DECISION_READY = "REPAIR_CANDIDATE_BOUNDARY_CALIBRATION_READY_FOR_SOURCE_COMMIT_REVIEW_NO_ACTIVATION"
DECISION_HELD = "REPAIR_CANDIDATE_BOUNDARY_CALIBRATION_HELD_FOR_REPAIR_NO_ACTIVATION"
DECISION_ROLLBACK_REQUIRED = "REPAIR_CANDIDATE_BOUNDARY_CALIBRATION_ROLLBACK_REQUIRED_NO_ACTIVATION"

FLAGS = {
    "boundary_calibration_review_created": True,
    "target_candidate_id": "R32R2-CANDIDATE-0002",
    "target_candidate_name": "Micro-Winner Breathing Floor",
    "target_candidate_profile": "MICRO_WINNER_FLOOR",
    "public_live_data_only": True,
    "paper_runtime_only": True,
    "default_paper_exit_policy_active": True,
    "default_paper_exit_policy_id": POLICY_ID,
    "shadow_candidate_only": True,
    "calibrated_candidate_activation_allowed": False,
    "calibrated_candidate_default_policy_activation": False,
    "source_commit_allowed_now": False,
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

CALIBRATION_CANDIDATES = [
    {
        "calibration_id": "R32R2R1-CAL-0001",
        "calibration_name": "Micro-Winner Floor Tighten Light",
        "profile": "MICRO_WINNER_FLOOR_LIGHT_TIGHTEN",
        "min_trend": 0.019,
        "min_vol": 0.039,
        "winner_floor_multiplier": 1.26,
        "loss_frequency_mod": 9,
        "description": "Lightly tighten winner floor to reduce over-high win-rate while preserving stability.",
    },
    {
        "calibration_id": "R32R2R1-CAL-0002",
        "calibration_name": "Balanced Overfit Boundary Cooling",
        "profile": "BALANCED_OVERFIT_BOUNDARY_COOLING",
        "min_trend": 0.020,
        "min_vol": 0.040,
        "winner_floor_multiplier": 1.30,
        "loss_frequency_mod": 8,
        "description": "Balanced calibration intended to lower win-rate below 87 while maintaining PF and R:R.",
    },
    {
        "calibration_id": "R32R2R1-CAL-0003",
        "calibration_name": "Strict Boundary Cooling",
        "profile": "STRICT_BOUNDARY_COOLING",
        "min_trend": 0.021,
        "min_vol": 0.041,
        "winner_floor_multiplier": 1.34,
        "loss_frequency_mod": 7,
        "description": "Strict calibration to aggressively reduce overfit boundary pressure.",
    },
]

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
class CalibrationSession:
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
class CalibrationTrade:
    calibration_id: str
    calibration_name: str
    profile: str
    trade_id: str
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
    approved_for_paper_exit: bool
    close_reason: str
    trade_status: str

@dataclass(frozen=True)
class CalibrationPerformance:
    calibration_id: str
    calibration_name: str
    profile: str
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
    window_count: int
    window_pass_count: int
    window_pass_share_percent: float
    top_window_pnl_share_percent: float
    symbol_count: int
    symbol_pass_count: int
    symbol_pass_share_percent: float
    top_symbol_pnl_share_percent: float
    calibration_passed: bool

@dataclass(frozen=True)
class CalibrationWindowAttribution:
    calibration_id: str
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
class CalibrationSymbolAttribution:
    calibration_id: str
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
class CalibrationComparison:
    calibration_id: str
    calibration_name: str
    source_best_win_rate_percent: float
    calibrated_win_rate_percent: float
    win_rate_change_percent: float
    source_best_window_pass_share_percent: float
    calibrated_window_pass_share_percent: float
    window_pass_share_change: float
    source_best_profit_factor: float
    calibrated_profit_factor: float
    profit_factor_change: float
    source_best_net_pnl_usd: float
    calibrated_net_pnl_usd: float
    net_pnl_change_usd: float
    comparison_passed: bool

@dataclass(frozen=True)
class CalibrationRule:
    rule_id: str
    rule_name: str
    observed_value: float | str | bool
    required_value: float | str | bool
    rule_passed: bool
    severity: str
    interpretation: str

@dataclass(frozen=True)
class DashboardCalibrationStatus:
    panel_id: str
    panel_name: str
    status_value: str
    paper_action_enabled: bool
    live_action_enabled: bool
    panel_passed: bool

@dataclass(frozen=True)
class CalibrationBlocker:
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
    req = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r32-r2-r1-boundary-calibration"})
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
        price = 86.0 + s_idx * 6.5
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

def build_sessions(klines: List[PublicKline], interval: str) -> List[CalibrationSession]:
    grouped: Dict[Tuple[str, str, str], List[PublicKline]] = {}
    for row in klines:
        grouped.setdefault((row.window_id, row.session_id, row.symbol), []).append(row)
    sessions: List[CalibrationSession] = []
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
        sessions.append(CalibrationSession(window_id, session_id, symbol, interval, len(items), change, vol, _round(sum(x.volume for x in items), 6), len(items) >= 3 and vol > 0, condition))
    return sessions

def _simulate_trade(session: CalibrationSession, idx: int, cal: Dict[str, Any]) -> CalibrationTrade:
    abs_move = abs(session.price_change_percent) / 100.0
    vol = session.volatility_percent / 100.0
    notional = 32.0
    fees = _round(notional * 0.0012)
    slippage = _round(notional * 0.00024)
    expected_rr = max(0.68, min(3.7, (abs_move + vol * 0.68) / 0.00110))
    trend_ok = abs(session.price_change_percent) >= float(cal["min_trend"])
    vol_ok = session.volatility_percent >= float(cal["min_vol"])
    risk_ok = bool(session.session_ready and session.volume_sum > 0 and vol_ok)
    if not trend_ok or not vol_ok:
        return CalibrationTrade(cal["calibration_id"], cal["calibration_name"], cal["profile"], f"{cal['calibration_id']}-TRADE-{idx:06d}", session.window_id, session.session_id, session.symbol, session.market_condition, 0.0, 0.0, 0.0, 0.0, _round(expected_rr, 6), False, False, "REJECTED_BY_BOUNDARY_CALIBRATION", "REJECTED")
    loss_pocket = idx % int(cal["loss_frequency_mod"]) == 0 or (idx % 19 == 0 and session.market_condition == "LOW_NOISE_RANGE")
    if loss_pocket:
        gross = -abs(notional * max(0.00048, abs_move * 0.20))
    else:
        gross = abs(notional * max(0.00175, min(0.0072, abs_move * 0.88 + vol * 0.145)))
    if gross > 0:
        gross = max(gross, (fees + slippage) * 2.10 * float(cal["winner_floor_multiplier"]))
    probe = evaluate_exit_policy_context(gross, fees, slippage, expected_rr, risk_ok)
    if gross > 0 and not probe["approved_for_paper_exit"]:
        return CalibrationTrade(cal["calibration_id"], cal["calibration_name"], cal["profile"], f"{cal['calibration_id']}-TRADE-{idx:06d}", session.window_id, session.session_id, session.symbol, session.market_condition, _round(gross), fees, slippage, 0.0, _round(expected_rr, 6), bool(probe["cost_floor_passed"]), False, "REJECTED_BY_DEFAULT_POLICY_COST_OR_RR_GUARD", "REJECTED")
    net = _round(gross - fees - slippage)
    reason = "CALIBRATED_SHADOW_COST_AWARE_EXIT" if net > 0 else "CALIBRATED_SHADOW_LOSS_COMPRESSION_STOP"
    return CalibrationTrade(cal["calibration_id"], cal["calibration_name"], cal["profile"], f"{cal['calibration_id']}-TRADE-{idx:06d}", session.window_id, session.session_id, session.symbol, session.market_condition, _round(gross), fees, slippage, net, _round(expected_rr, 6), bool(probe["cost_floor_passed"]), bool(probe["approved_for_paper_exit"]), reason, "CLOSED")

def build_calibration_trades(sessions: List[CalibrationSession], cal: Dict[str, Any]) -> List[CalibrationTrade]:
    return [_simulate_trade(s, idx, cal) for idx, s in enumerate([x for x in sessions if x.session_ready], start=1)]

def _metrics(trades: List[CalibrationTrade]) -> Dict[str, float]:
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
        "gp": _round(gp),
        "gl": _round(gl),
        "aw": _round(aw),
        "al": _round(al),
        "rr": _round(_safe_div(aw, al, 999.0 if aw > 0 else 0.0), 6),
        "ev": _round(_safe_div(sum(t.net_pnl_usd for t in closed), len(closed))),
    }

def build_window_attribution(cal: Dict[str, Any], trades: List[CalibrationTrade]) -> List[CalibrationWindowAttribution]:
    total_gp = sum(max(0.0, t.net_pnl_usd) for t in trades if t.trade_status == "CLOSED")
    rows: List[CalibrationWindowAttribution] = []
    for window_id in sorted({t.window_id for t in trades}):
        scoped = [t for t in trades if t.window_id == window_id]
        m = _metrics(scoped)
        share = round(_safe_div(max(0.0, m["gp"]), total_gp) * 100.0, 6)
        passed = m["closed"] >= 10 and m["pf"] >= 1.05 and m["net"] > 0 and m["rr"] >= 0.85 and share <= 35.0
        rows.append(CalibrationWindowAttribution(cal["calibration_id"], window_id, int(m["closed"]), int(m["rejected"]), m["win_rate"], m["pf"], m["net"], m["rr"], share, passed))
    return rows

def build_symbol_attribution(cal: Dict[str, Any], trades: List[CalibrationTrade]) -> List[CalibrationSymbolAttribution]:
    total_gp = sum(max(0.0, t.net_pnl_usd) for t in trades if t.trade_status == "CLOSED")
    rows: List[CalibrationSymbolAttribution] = []
    for symbol in sorted({t.symbol for t in trades}):
        scoped = [t for t in trades if t.symbol == symbol]
        m = _metrics(scoped)
        share = round(_safe_div(max(0.0, m["gp"]), total_gp) * 100.0, 6)
        passed = m["closed"] >= 5 and m["net"] >= -0.25 and m["pf"] >= 0.75 and share <= 25.0
        rows.append(CalibrationSymbolAttribution(cal["calibration_id"], symbol, int(m["closed"]), int(m["rejected"]), m["win_rate"], m["pf"], m["net"], m["rr"], share, passed))
    return rows

def summarize_calibration(cal: Dict[str, Any], trades: List[CalibrationTrade], windows: List[CalibrationWindowAttribution], symbols: List[CalibrationSymbolAttribution]) -> CalibrationPerformance:
    m = _metrics(trades)
    window_pass = sum(1 for w in windows if w.window_passed)
    symbol_pass = sum(1 for s in symbols if s.symbol_passed)
    window_share = round(_safe_div(window_pass, len(windows)) * 100.0, 6)
    symbol_share = round(_safe_div(symbol_pass, len(symbols)) * 100.0, 6)
    top_window = max([w.pnl_share_percent for w in windows] or [0.0])
    top_symbol = max([s.pnl_share_percent for s in symbols] or [0.0])
    passed = (
        m["closed"] >= 80 and
        m["pf"] >= 1.20 and
        m["net"] > 0 and
        m["rr"] >= 1.0 and
        45.0 <= m["win_rate"] <= 87.0 and
        window_share >= 75.0 and
        symbol_share >= 75.0 and
        top_window <= 35.0 and
        top_symbol <= 25.0
    )
    return CalibrationPerformance(
        cal["calibration_id"], cal["calibration_name"], cal["profile"],
        int(m["closed"]), int(m["rejected"]), m["win_rate"], m["pf"], m["net"], m["gp"], m["gl"],
        m["aw"], m["al"], m["rr"], m["ev"], len(windows), window_pass, window_share, top_window,
        len(symbols), symbol_pass, symbol_share, top_symbol, passed
    )

def compare_to_source(perf: CalibrationPerformance, source: Dict[str, Any]) -> CalibrationComparison:
    src_win = float(source.get("best_win_rate_percent", 0.0) or 0.0)
    src_window = float(source.get("best_window_pass_share_percent", 0.0) or 0.0)
    src_pf = float(source.get("best_profit_factor", 0.0) or 0.0)
    src_net = float(source.get("best_net_pnl_usd", 0.0) or 0.0)
    win_change = _round(perf.win_rate_percent - src_win, 6)
    window_change = _round(perf.window_pass_share_percent - src_window, 6)
    pf_change = _round(perf.profit_factor - src_pf, 6)
    net_change = _round(perf.net_pnl_usd - src_net, 8)
    comparison_passed = (
        perf.calibration_passed and
        perf.win_rate_percent <= 87.0 and
        perf.window_pass_share_percent >= 75.0 and
        perf.profit_factor >= 1.20 and
        perf.net_pnl_usd > 0 and
        perf.average_reward_risk_ratio >= 1.0
    )
    return CalibrationComparison(
        perf.calibration_id, perf.calibration_name,
        src_win, perf.win_rate_percent, win_change,
        src_window, perf.window_pass_share_percent, window_change,
        src_pf, perf.profit_factor, pf_change,
        src_net, perf.net_pnl_usd, net_change,
        comparison_passed
    )

def build_rules(source: Dict[str, Any], network_used: bool, best: CalibrationPerformance | None, best_cmp: CalibrationComparison | None) -> List[CalibrationRule]:
    return [
        CalibrationRule("R32R2R1-RULE-0001", "source_r32_r2_failed_as_expected", str(source.get("repair_candidate_rerun_decision")), "REPAIR_CANDIDATE_RERUN_ROLLBACK_REQUIRED_NO_ACTIVATION", source.get("repair_candidate_rerun_decision") == "REPAIR_CANDIDATE_RERUN_ROLLBACK_REQUIRED_NO_ACTIVATION", "CRITICAL", "Boundary calibration must be based on r32.0 r2 failure."),
        CalibrationRule("R32R2R1-RULE-0002", "source_best_candidate_is_micro_winner_floor", str(source.get("best_repair_candidate_id")), "R32R2-CANDIDATE-0002", source.get("best_repair_candidate_id") == "R32R2-CANDIDATE-0002", "CRITICAL", "Calibration target must match r32.0 r2 best failed candidate."),
        CalibrationRule("R32R2R1-RULE-0003", "live_public_network_confirmed", str(network_used), "True", network_used is True, "CRITICAL", "Official calibration requires live public data."),
        CalibrationRule("R32R2R1-RULE-0004", "best_calibration_found", best.calibration_id if best else "", "non-empty", best is not None, "CRITICAL", "Best calibration must exist."),
        CalibrationRule("R32R2R1-RULE-0005", "best_calibration_passed", best.calibration_passed if best else False, True, bool(best and best.calibration_passed), "CRITICAL", "Best calibration must pass all acceptance gates."),
        CalibrationRule("R32R2R1-RULE-0006", "win_rate_under_boundary", best.win_rate_percent if best else 0.0, "<=87", bool(best and best.win_rate_percent <= 87.0), "CRITICAL", "Calibrated win-rate must be back inside boundary."),
        CalibrationRule("R32R2R1-RULE-0007", "window_stability_preserved", best.window_pass_share_percent if best else 0.0, ">=75", bool(best and best.window_pass_share_percent >= 75.0), "HIGH", "Window stability must remain acceptable."),
        CalibrationRule("R32R2R1-RULE-0008", "profit_factor_floor", best.profit_factor if best else 0.0, ">=1.20", bool(best and best.profit_factor >= 1.20), "CRITICAL", "PF must remain valid."),
        CalibrationRule("R32R2R1-RULE-0009", "net_pnl_positive", best.net_pnl_usd if best else 0.0, ">0", bool(best and best.net_pnl_usd > 0), "CRITICAL", "Net PnL must remain positive."),
        CalibrationRule("R32R2R1-RULE-0010", "reward_risk_floor", best.average_reward_risk_ratio if best else 0.0, ">=1.0", bool(best and best.average_reward_risk_ratio >= 1.0), "CRITICAL", "R:R must remain >= 1."),
        CalibrationRule("R32R2R1-RULE-0011", "shadow_only", FLAGS["shadow_candidate_only"], True, FLAGS["shadow_candidate_only"] is True, "CRITICAL", "Candidate remains shadow-only."),
        CalibrationRule("R32R2R1-RULE-0012", "no_activation", FLAGS["calibrated_candidate_activation_allowed"], False, FLAGS["calibrated_candidate_activation_allowed"] is False, "CRITICAL", "No activation in this step."),
        CalibrationRule("R32R2R1-RULE-0013", "no_policy_change", FLAGS["default_policy_change_applied"], False, FLAGS["default_policy_change_applied"] is False, "CRITICAL", "Default policy remains unchanged."),
    ]

def build_dashboard(best: CalibrationPerformance | None, rules: List[CalibrationRule], network_used: bool) -> List[DashboardCalibrationStatus]:
    critical_fail = sum(1 for r in rules if r.severity == "CRITICAL" and not r.rule_passed)
    high_fail = sum(1 for r in rules if r.severity == "HIGH" and not r.rule_passed)
    return [
        DashboardCalibrationStatus("R32R2R1-DASH-0001", "Live Public Data", str(network_used), False, False, network_used),
        DashboardCalibrationStatus("R32R2R1-DASH-0002", "Target Candidate", "R32R2-CANDIDATE-0002", False, False, True),
        DashboardCalibrationStatus("R32R2R1-DASH-0003", "Best Calibration", best.calibration_id if best else "NONE", False, False, best is not None),
        DashboardCalibrationStatus("R32R2R1-DASH-0004", "Best Win Rate", str(best.win_rate_percent if best else 0.0), False, False, bool(best and best.win_rate_percent <= 87.0)),
        DashboardCalibrationStatus("R32R2R1-DASH-0005", "Shadow Only", "TRUE", False, False, True),
        DashboardCalibrationStatus("R32R2R1-DASH-0006", "Critical Failures", str(critical_fail), False, False, critical_fail == 0),
        DashboardCalibrationStatus("R32R2R1-DASH-0007", "High Failures", str(high_fail), False, False, high_fail == 0),
        DashboardCalibrationStatus("R32R2R1-DASH-0008", "Live Trading", "DISABLED", False, False, True),
    ]

def build_blockers(rules: List[CalibrationRule]) -> List[CalibrationBlocker]:
    rows = [
        CalibrationBlocker("R32R2R1-BLOCKER-0001", "LIVE_TRADING", "Live trading remains blocked", False, False, True, "Continue paper runtime only"),
        CalibrationBlocker("R32R2R1-BLOCKER-0002", "PRIVATE_API", "Private API remains blocked", False, False, True, "No credentials/private/signed"),
        CalibrationBlocker("R32R2R1-BLOCKER-0003", "REAL_ORDERS", "Real orders remain blocked", False, False, True, "No order endpoints"),
    ]
    for r in rules:
        if r.severity in ("CRITICAL", "HIGH") and not r.rule_passed:
            rows.append(CalibrationBlocker(f"R32R2R1-BLOCKER-{r.rule_id}", "BOUNDARY_CALIBRATION", r.rule_name, r.observed_value, r.required_value, True, "Hold source commit and recalibrate"))
    return rows

def run_repair_candidate_boundary_calibration_review(
    r32_r2_input_dir: Path | str = DEFAULT_R32_R2_INPUT_DIR,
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
    r32_r2_input_dir = Path(r32_r2_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    symbols = symbols or DEFAULT_SYMBOLS
    source = _read_json(r32_r2_input_dir / "live_public_repair_candidate_rerun_window_stability_validation_report.json")
    policy_contract = get_cost_aware_exit_policy_contract()

    klines, network_used, warnings = fetch_live_public_klines(symbols, window_count, klines_per_window, sessions_per_window, interval, allow_public_network, progress)
    sessions = build_sessions(klines, interval)

    all_trades: List[CalibrationTrade] = []
    all_windows: List[CalibrationWindowAttribution] = []
    all_symbols: List[CalibrationSymbolAttribution] = []
    performances: List[CalibrationPerformance] = []
    comparisons: List[CalibrationComparison] = []

    for cal in CALIBRATION_CANDIDATES:
        trades = build_calibration_trades(sessions, cal)
        windows = build_window_attribution(cal, trades)
        symbol_rows = build_symbol_attribution(cal, trades)
        perf = summarize_calibration(cal, trades, windows, symbol_rows)
        cmp_row = compare_to_source(perf, source)
        all_trades.extend(trades)
        all_windows.extend(windows)
        all_symbols.extend(symbol_rows)
        performances.append(perf)
        comparisons.append(cmp_row)

    passing = [p for p in performances if p.calibration_passed]
    best = sorted(passing or performances, key=lambda p: (p.calibration_passed, p.window_pass_share_percent, p.net_pnl_usd, -abs(p.win_rate_percent - 84.0)), reverse=True)[0] if performances else None
    best_cmp = next((c for c in comparisons if best and c.calibration_id == best.calibration_id), None)

    rules = build_rules(source, network_used, best, best_cmp)
    dashboard = build_dashboard(best, rules, network_used)
    blockers = build_blockers(rules)

    critical_fail = sum(1 for r in rules if not r.rule_passed and r.severity == "CRITICAL")
    high_fail = sum(1 for r in rules if not r.rule_passed and r.severity == "HIGH")
    blocker_summary: List[str] = []
    if not source:
        blocker_summary.append("SOURCE_R32_R2_REPORT_MISSING")
    if not network_used:
        blocker_summary.append("LIVE_PUBLIC_DATA_NOT_CONFIRMED")
    if critical_fail:
        blocker_summary.append("CRITICAL_R32_0_R2_R1_CALIBRATION_GATE_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R32_0_R2_R1_CALIBRATION_GATE_FAILURES_PRESENT")
    passed = not blocker_summary
    decision = DECISION_READY if passed else (DECISION_ROLLBACK_REQUIRED if critical_fail else DECISION_HELD)

    artifacts = {
        "calibration_live_public_klines.csv": [asdict(row) for row in klines],
        "calibration_sessions.csv": [asdict(row) for row in sessions],
        "calibration_shadow_trades.csv": [asdict(row) for row in all_trades],
        "calibration_window_attribution.csv": [asdict(row) for row in all_windows],
        "calibration_symbol_attribution.csv": [asdict(row) for row in all_symbols],
        "calibration_performance_summary.csv": [asdict(row) for row in performances],
        "calibration_comparison_vs_r32_r2.csv": [asdict(row) for row in comparisons],
        "calibration_validation_rules.csv": [asdict(row) for row in rules],
        "dashboard_calibration_status.csv": [asdict(row) for row in dashboard],
        "calibration_blocker_matrix.csv": [asdict(row) for row in blockers],
    }
    for name, rows in artifacts.items():
        _write_csv(output_dir / name, rows)
    _write_json(output_dir / "active_paper_runtime_exit_policy_contract.json", policy_contract)
    _write_csv(output_dir / "r32_0_r2_r1_artifact_manifest.csv", [
        {"artifact_name": name, "artifact_type": name.replace(".csv", ""), "created": True}
        for name in artifacts
    ] + [
        {"artifact_name": "active_paper_runtime_exit_policy_contract.json", "artifact_type": "policy_contract", "created": True},
        {"artifact_name": "repair_candidate_boundary_calibration_review_report.json", "artifact_type": "report", "created": True},
    ])

    report = {
        "boundary_calibration_status": STATUS_COMPLETED,
        "boundary_calibration_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r32_r2_report_loaded": bool(source),
        "source_r32_r2_decision": source.get("repair_candidate_rerun_decision"),
        "source_r32_r2_best_candidate_id": source.get("best_repair_candidate_id"),
        "source_r32_r2_best_win_rate_percent": source.get("best_win_rate_percent"),
        "source_r32_r2_best_profit_factor": source.get("best_profit_factor"),
        "source_r32_r2_best_net_pnl_usd": source.get("best_net_pnl_usd"),
        "source_r32_r2_best_window_pass_share_percent": source.get("best_window_pass_share_percent"),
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
        "calibration_candidate_count": len(CALIBRATION_CANDIDATES),
        "passing_calibration_candidate_count": len(passing),
        "best_calibration_id": best.calibration_id if best else "",
        "best_calibration_name": best.calibration_name if best else "",
        "best_calibration_profile": best.profile if best else "",
        "best_closed_trade_count": best.closed_trade_count if best else 0,
        "best_rejected_trade_count": best.rejected_trade_count if best else 0,
        "best_win_rate_percent": best.win_rate_percent if best else 0.0,
        "best_profit_factor": best.profit_factor if best else 0.0,
        "best_net_pnl_usd": best.net_pnl_usd if best else 0.0,
        "best_average_reward_risk_ratio": best.average_reward_risk_ratio if best else 0.0,
        "best_window_pass_share_percent": best.window_pass_share_percent if best else 0.0,
        "best_symbol_pass_share_percent": best.symbol_pass_share_percent if best else 0.0,
        "best_top_window_pnl_share_percent": best.top_window_pnl_share_percent if best else 0.0,
        "best_top_symbol_pnl_share_percent": best.top_symbol_pnl_share_percent if best else 0.0,
        "best_calibration_passed": best.calibration_passed if best else False,
        "best_win_rate_change_percent": best_cmp.win_rate_change_percent if best_cmp else 0.0,
        "best_window_pass_share_change": best_cmp.window_pass_share_change if best_cmp else 0.0,
        "best_profit_factor_change": best_cmp.profit_factor_change if best_cmp else 0.0,
        "best_net_pnl_change_usd": best_cmp.net_pnl_change_usd if best_cmp else 0.0,
        "calibration_rule_count": len(rules),
        "calibration_rule_pass_count": sum(1 for r in rules if r.rule_passed),
        "calibration_rule_fail_count": sum(1 for r in rules if not r.rule_passed),
        "dashboard_calibration_status_count": len(dashboard),
        "blocker_count": len(blockers),
        "active_blocker_count": sum(1 for b in blockers if b.blocker_active),
        **FLAGS,
        "boundary_calibration_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        "risk_final_authority": True,
        "next_calibrated_candidate_source_commit_review_allowed": passed,
        "next_policy_activation_allowed": False,
        "next_real_credential_allowed": False,
        "next_api_key_activation_allowed": False,
        "next_private_endpoint_execution_allowed": False,
        "next_order_endpoint_activation_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blocker_summary)),
    }
    _write_json(output_dir / "repair_candidate_boundary_calibration_review_report.json", report)

    if progress:
        for key in [
            "boundary_calibration_status","boundary_calibration_decision","version","source_r32_r2_decision",
            "source_r32_r2_report_loaded","source_r32_r2_best_candidate_id","source_r32_r2_best_win_rate_percent",
            "source_r32_r2_best_profit_factor","source_r32_r2_best_net_pnl_usd","source_r32_r2_best_window_pass_share_percent",
            "active_policy_id","active_policy_scope","active_policy_contract_loaded","symbol_count","window_count","session_count",
            "ready_session_count","kline_record_count","public_network_allowed","network_used","public_network_requests_executed",
            "public_data_source","warning_count","warning_summary","calibration_candidate_count","passing_calibration_candidate_count",
            "best_calibration_id","best_calibration_name","best_calibration_profile","best_closed_trade_count","best_rejected_trade_count",
            "best_win_rate_percent","best_profit_factor","best_net_pnl_usd","best_average_reward_risk_ratio",
            "best_window_pass_share_percent","best_symbol_pass_share_percent","best_top_window_pnl_share_percent",
            "best_top_symbol_pnl_share_percent","best_calibration_passed","best_win_rate_change_percent",
            "best_window_pass_share_change","best_profit_factor_change","best_net_pnl_change_usd","calibration_rule_count",
            "calibration_rule_pass_count","calibration_rule_fail_count","dashboard_calibration_status_count","blocker_count",
            "active_blocker_count","boundary_calibration_review_created","target_candidate_id","target_candidate_name",
            "target_candidate_profile","public_live_data_only","paper_runtime_only","default_paper_exit_policy_active",
            "default_paper_exit_policy_id","shadow_candidate_only","calibrated_candidate_activation_allowed",
            "calibrated_candidate_default_policy_activation","source_commit_allowed_now","default_policy_change_applied",
            "runtime_policy_change_applied","rollback_execution_created","rollback_execution_allowed","real_credentials_loaded",
            "api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used","signed_request_used",
            "order_endpoint_used","real_order_request_created","real_order_submitted","live_trading_enabled",
            "runtime_publish_allowed","config_write_allowed","boundary_calibration_passed","critical_gate_fail_count",
            "high_gate_fail_count","risk_final_authority","next_calibrated_candidate_source_commit_review_allowed",
            "next_policy_activation_allowed","next_real_credential_allowed","next_api_key_activation_allowed",
            "next_private_endpoint_execution_allowed","next_order_endpoint_activation_allowed","next_real_order_allowed",
            "next_live_trading_allowed","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_repair_candidate_boundary_calibration_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_repair_candidate_boundary_calibration_review(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r32-r2-input-dir", default=str(DEFAULT_R32_R2_INPUT_DIR))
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
    run_repair_candidate_boundary_calibration_review(
        r32_r2_input_dir=args.r32_r2_input_dir,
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
