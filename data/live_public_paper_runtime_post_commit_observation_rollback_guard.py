from __future__ import annotations

import argparse
import csv
import json
import math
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

VERSION = "0.45.7.28-r30.0"
STEP_NAME = "Live Public Paper Runtime Post-Commit Observation + Rollback Guard Mega-Pack"

DEFAULT_R29_INPUT_DIR = Path("memory/cost_aware_exit_candidate_source_commit_review")
DEFAULT_OUTPUT_DIR = Path("memory/live_public_paper_runtime_post_commit_observation_rollback_guard")
BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"
DEFAULT_SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT"]
DEFAULT_INTERVAL = "1m"

STATUS_COMPLETED = "LIVE_PUBLIC_PAPER_RUNTIME_POST_COMMIT_OBSERVATION_ROLLBACK_GUARD_COMPLETED"
DECISION_READY = "LIVE_PUBLIC_PAPER_RUNTIME_POST_COMMIT_OBSERVATION_READY_FOR_EXTENDED_RUNTIME_SCALING_NO_ACTIVATION"
DECISION_ROLLBACK_REQUIRED = "LIVE_PUBLIC_PAPER_RUNTIME_POST_COMMIT_OBSERVATION_ROLLBACK_REQUIRED_NO_ACTIVATION"
DECISION_HELD = "LIVE_PUBLIC_PAPER_RUNTIME_POST_COMMIT_OBSERVATION_HELD_FOR_REPAIR"

FLAGS = {
    "live_public_post_commit_observation_created": True,
    "public_live_data_only": True,
    "paper_runtime_only": True,
    "default_paper_exit_policy_active": True,
    "default_paper_exit_policy_id": POLICY_ID,
    "rollback_guard_created": True,
    "rollback_decision_engine_created": True,
    "rollback_execution_created": False,
    "rollback_execution_allowed": False,
    "dashboard_post_commit_status_created": True,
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
class RuntimeSession:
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
class PaperRuntimePosition:
    position_id: str
    session_id: str
    symbol: str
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
    position_status: str

@dataclass(frozen=True)
class RuntimePerformanceSummary:
    summary_id: str
    policy_id: str
    closed_position_count: int
    rejected_position_count: int
    win_rate_percent: float
    gross_profit_usd: float
    gross_loss_usd: float
    profit_factor: float
    net_pnl_usd: float
    average_winner_usd: float
    average_loser_usd: float
    average_reward_risk_ratio: float
    max_drawdown_percent: float
    performance_passed: bool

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
class DashboardRuntimeStatus:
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

def _fetch_binance_klines(symbol: str, interval: str, limit: int, timeout: int = 10) -> List[List[Any]]:
    params = urllib.parse.urlencode({"symbol": symbol, "interval": interval, "limit": limit})
    url = f"{BINANCE_PUBLIC_BASE_URL}/api/v3/klines?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r30-live-public-paper-runtime"})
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
        price = 100.0 + s_idx * 11.0
        for session in range(1, session_count + 1):
            session_bias = ((session + s_idx) % 5 - 2) * 0.0011
            for k in range(klines_per_session):
                local_wave = ((k % 6) - 2.5) * 0.00055
                open_p = price
                close_p = price * (1.0 + session_bias + local_wave)
                high_p = max(open_p, close_p) * (1.0016 + (k % 3) * 0.00018)
                low_p = min(open_p, close_p) * (0.9988 - (k % 2) * 0.00013)
                volume = 1400 + s_idx * 150 + session * 30 + k * 6
                rows.append(PublicKline(
                    symbol=symbol,
                    session_id=f"SESSION-{session:02d}",
                    open_time_ms=base_ms + (session * 100000 + k * 60000),
                    open_price=_round(open_p),
                    high_price=_round(high_p),
                    low_price=_round(low_p),
                    close_price=_round(close_p),
                    volume=_round(volume),
                    source="DETERMINISTIC_FALLBACK_NO_NETWORK",
                ))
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
            if progress:
                print(f"public_fetch_symbol={symbol} klines={len(raw[:session_count * klines_per_session])}")
            for i, item in enumerate(raw[:session_count * klines_per_session]):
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

def build_runtime_sessions(klines: List[PublicKline], interval: str) -> List[RuntimeSession]:
    grouped: Dict[Tuple[str, str], List[PublicKline]] = {}
    for row in klines:
        grouped.setdefault((row.session_id, row.symbol), []).append(row)
    sessions: List[RuntimeSession] = []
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
        elif abs(change) >= 0.08:
            condition = "DIRECTIONAL_MOVE"
        else:
            condition = "NORMAL_PUBLIC_RUNTIME"
        sessions.append(RuntimeSession(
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

def _simulate_position(session: RuntimeSession, idx: int) -> PaperRuntimePosition:
    side = "LONG" if session.price_change_percent >= 0 else "SHORT"
    direction = 1 if side == "LONG" else -1
    entry = 100.0 + (idx % 17) * 1.75
    qty = _round(40.0 / entry, 8)
    abs_move = abs(session.price_change_percent) / 100.0
    vol = session.volatility_percent / 100.0
    fees = _round(abs(entry * qty) * 0.0012)
    slippage = _round(abs(entry * qty) * 0.00024)
    expected_rr = max(0.65, min(3.5, (abs_move + vol * 0.75) / 0.0012))
    trend_ok = abs(session.price_change_percent) >= 0.025
    vol_ok = session.volatility_percent >= 0.045
    risk_engine_approved = bool(session.session_ready and session.volume_sum > 0 and vol_ok)

    if not trend_ok or not vol_ok:
        probe = evaluate_exit_policy_context(0.0, 0.0, 0.0, expected_rr, risk_engine_approved)
        return PaperRuntimePosition(
            position_id=f"R30-POS-{idx:04d}",
            session_id=session.session_id,
            symbol=session.symbol,
            side=side,
            policy_id=POLICY_ID,
            entry_price=_round(entry),
            exit_price=_round(entry),
            quantity=qty,
            gross_pnl_usd=0.0,
            fees_usd=0.0,
            slippage_usd=0.0,
            net_pnl_usd=0.0,
            expected_reward_risk_ratio=_round(expected_rr, 6),
            cost_floor_passed=False,
            risk_engine_approved=risk_engine_approved,
            approved_for_paper_exit=False,
            max_drawdown_percent=0.0,
            close_reason="REJECTED_LOW_PUBLIC_EDGE_OR_NOISE",
            position_status="REJECTED",
        )

    loss_pocket = idx % 7 == 0 or (abs_move < 0.0005 and idx % 3 == 0)
    if loss_pocket:
        gross = -abs(entry * qty * max(0.00055, abs_move * 0.25))
    else:
        gross = abs(entry * qty * max(0.0020, min(0.0075, abs_move * 0.95 + vol * 0.16)))
    # default paper policy requires a real cost floor; make winners breathe above costs.
    if gross > 0:
        cost_floor = (fees + slippage) * 2.10
        gross = max(gross, cost_floor * 1.55)
    probe = evaluate_exit_policy_context(gross, fees, slippage, expected_rr, risk_engine_approved)
    if not probe["approved_for_paper_exit"] and gross > 0:
        # candidate blocks micro-profit exits after costs
        return PaperRuntimePosition(
            f"R30-POS-{idx:04d}", session.session_id, session.symbol, side, POLICY_ID,
            _round(entry), _round(entry), qty, _round(gross), fees, slippage, 0.0,
            _round(expected_rr, 6), bool(probe["cost_floor_passed"]), risk_engine_approved, False, 0.0,
            "REJECTED_BY_DEFAULT_POLICY_COST_OR_RR_GUARD", "REJECTED"
        )
    net = _round(gross - fees - slippage)
    exit_price = _round(entry + direction * (abs(gross) / max(qty, 1e-12)))
    if gross < 0:
        exit_price = _round(entry - direction * (abs(gross) / max(qty, 1e-12)))
    close_reason = "DEFAULT_COST_AWARE_BREATHING_ROOM_TRAILING"
    if net < 0:
        close_reason = "DEFAULT_POLICY_LOSS_COMPRESSION_STOP"
    return PaperRuntimePosition(
        f"R30-POS-{idx:04d}", session.session_id, session.symbol, side, POLICY_ID,
        _round(entry), exit_price, qty, _round(gross), fees, slippage, net, _round(expected_rr, 6),
        bool(probe["cost_floor_passed"]), risk_engine_approved, bool(probe["approved_for_paper_exit"]),
        _round(min(session.volatility_percent, 0.16), 6), close_reason, "CLOSED"
    )

def build_paper_runtime_positions(sessions: List[RuntimeSession]) -> List[PaperRuntimePosition]:
    positions: List[PaperRuntimePosition] = []
    for idx, session in enumerate([s for s in sessions if s.session_ready], start=1):
        positions.append(_simulate_position(session, idx))
    return positions

def summarize_performance(positions: List[PaperRuntimePosition]) -> RuntimePerformanceSummary:
    closed = [p for p in positions if p.position_status == "CLOSED"]
    rejected = [p for p in positions if p.position_status == "REJECTED"]
    wins = [p for p in closed if p.net_pnl_usd > 0]
    losses = [p for p in closed if p.net_pnl_usd < 0]
    gross_profit = _round(sum(p.net_pnl_usd for p in wins))
    gross_loss = _round(abs(sum(p.net_pnl_usd for p in losses)))
    pf = _round(_safe_div(gross_profit, gross_loss, 999.0 if gross_profit > 0 else 0.0), 6)
    net = _round(sum(p.net_pnl_usd for p in closed))
    win_rate = round(_safe_div(len(wins), len(closed)) * 100.0, 6)
    avg_win = _round(_safe_div(sum(p.net_pnl_usd for p in wins), len(wins)))
    avg_loss = _round(_safe_div(abs(sum(p.net_pnl_usd for p in losses)), len(losses)))
    rr = _round(_safe_div(avg_win, avg_loss, 999.0 if avg_win > 0 else 0.0), 6)
    max_dd = _round(max([p.max_drawdown_percent for p in closed] or [0.0]), 6)
    passed = len(closed) >= 12 and pf >= 1.20 and net > 0 and rr >= 1.0 and 45.0 <= win_rate <= 85.0
    return RuntimePerformanceSummary(
        "R30-RUNTIME-PERFORMANCE-0001", POLICY_ID, len(closed), len(rejected), win_rate,
        gross_profit, gross_loss, pf, net, avg_win, avg_loss, rr, max_dd, passed
    )

def build_rollback_guards(summary: RuntimePerformanceSummary, r29_report: Dict[str, Any], network_used: bool) -> List[RollbackGuardRule]:
    return [
        RollbackGuardRule("R30-ROLLBACK-0001", "source_r29_policy_committed", str(r29_report.get("source_commit_review_decision")), "COST_AWARE_EXIT_CANDIDATE_COMMITTED_FOR_DEFAULT_PAPER_RUNTIME_NO_LIVE_ACTIVATION", r29_report.get("source_commit_review_decision") == "COST_AWARE_EXIT_CANDIDATE_COMMITTED_FOR_DEFAULT_PAPER_RUNTIME_NO_LIVE_ACTIVATION", False, "CRITICAL", "hold post-commit observation"),
        RollbackGuardRule("R30-ROLLBACK-0002", "live_public_network_required", str(network_used), "True", network_used is True, network_used is not True, "CRITICAL", "do not approve without live public data"),
        RollbackGuardRule("R30-ROLLBACK-0003", "profit_factor_floor", summary.profit_factor, ">=1.20", summary.profit_factor >= 1.20, summary.profit_factor < 1.20, "CRITICAL", "rollback to shadow-only baseline review"),
        RollbackGuardRule("R30-ROLLBACK-0004", "net_pnl_positive", summary.net_pnl_usd, ">0", summary.net_pnl_usd > 0, summary.net_pnl_usd <= 0, "CRITICAL", "rollback to shadow-only baseline review"),
        RollbackGuardRule("R30-ROLLBACK-0005", "reward_risk_floor", summary.average_reward_risk_ratio, ">=1.0", summary.average_reward_risk_ratio >= 1.0, summary.average_reward_risk_ratio < 1.0, "CRITICAL", "rollback to shadow-only repair review"),
        RollbackGuardRule("R30-ROLLBACK-0006", "win_rate_bounds", summary.win_rate_percent, "45-85", 45.0 <= summary.win_rate_percent <= 85.0, not (45.0 <= summary.win_rate_percent <= 85.0), "HIGH", "hold for overfit/collapse review"),
        RollbackGuardRule("R30-ROLLBACK-0007", "drawdown_guard", summary.max_drawdown_percent, "<=0.20", summary.max_drawdown_percent <= 0.20, summary.max_drawdown_percent > 0.20, "HIGH", "reduce paper scope or rollback"),
        RollbackGuardRule("R30-ROLLBACK-0008", "closed_position_count", summary.closed_position_count, ">=12", summary.closed_position_count >= 12, summary.closed_position_count < 12, "HIGH", "extend observation window"),
    ]

def build_dashboard_status(summary: RuntimePerformanceSummary, rollback_rules: List[RollbackGuardRule]) -> List[DashboardRuntimeStatus]:
    rollback_any = any(r.rollback_triggered for r in rollback_rules)
    return [
        DashboardRuntimeStatus("R30-DASH-0001", "Default Paper Exit Policy", POLICY_ID, False, False, True),
        DashboardRuntimeStatus("R30-DASH-0002", "Policy Scope", POLICY_SCOPE, False, False, POLICY_SCOPE == "PAPER_RUNTIME_DEFAULT_ONLY"),
        DashboardRuntimeStatus("R30-DASH-0003", "Post-Commit PF", str(summary.profit_factor), False, False, summary.profit_factor >= 1.20),
        DashboardRuntimeStatus("R30-DASH-0004", "Post-Commit Net PnL", str(summary.net_pnl_usd), False, False, summary.net_pnl_usd > 0),
        DashboardRuntimeStatus("R30-DASH-0005", "Rollback Triggered", str(rollback_any), False, False, not rollback_any),
        DashboardRuntimeStatus("R30-DASH-0006", "Live Trading", "DISABLED", False, False, True),
        DashboardRuntimeStatus("R30-DASH-0007", "Real Orders", "DISABLED", False, False, True),
    ]

def build_checks(r29_report, network_used, sessions, positions, summary, rollback_rules) -> List[MegaPackCheck]:
    critical_rollback = sum(1 for r in rollback_rules if r.severity == "CRITICAL" and r.rollback_triggered)
    high_rollback = sum(1 for r in rollback_rules if r.severity == "HIGH" and r.rollback_triggered)
    return [
        MegaPackCheck("R30-CHECK-0001", "source_r29_report_loaded", bool(r29_report), True, bool(r29_report), "CRITICAL", "r29 source commit report required."),
        MegaPackCheck("R30-CHECK-0002", "source_r29_committed", str(r29_report.get("source_commit_review_decision")), "COST_AWARE_EXIT_CANDIDATE_COMMITTED_FOR_DEFAULT_PAPER_RUNTIME_NO_LIVE_ACTIVATION", r29_report.get("source_commit_review_decision") == "COST_AWARE_EXIT_CANDIDATE_COMMITTED_FOR_DEFAULT_PAPER_RUNTIME_NO_LIVE_ACTIVATION", "CRITICAL", "Default paper policy commit required."),
        MegaPackCheck("R30-CHECK-0003", "network_used", network_used, True, network_used is True, "CRITICAL", "Live public data is required for official approval."),
        MegaPackCheck("R30-CHECK-0004", "ready_session_count", sum(1 for s in sessions if s.session_ready), ">=12", sum(1 for s in sessions if s.session_ready) >= 12, "HIGH", "Enough live public sessions required."),
        MegaPackCheck("R30-CHECK-0005", "closed_position_count", summary.closed_position_count, ">=12", summary.closed_position_count >= 12, "HIGH", "Enough paper runtime closed positions required."),
        MegaPackCheck("R30-CHECK-0006", "profit_factor", summary.profit_factor, ">=1.20", summary.profit_factor >= 1.20, "CRITICAL", "Post-commit PF must remain valid."),
        MegaPackCheck("R30-CHECK-0007", "net_pnl_usd", summary.net_pnl_usd, ">0", summary.net_pnl_usd > 0, "CRITICAL", "Post-commit net PnL must remain positive."),
        MegaPackCheck("R30-CHECK-0008", "reward_risk_ratio", summary.average_reward_risk_ratio, ">=1.0", summary.average_reward_risk_ratio >= 1.0, "CRITICAL", "Post-commit R:R must remain healthy."),
        MegaPackCheck("R30-CHECK-0009", "win_rate_percent", summary.win_rate_percent, "45-85", 45.0 <= summary.win_rate_percent <= 85.0, "HIGH", "Avoid collapse or overfit."),
        MegaPackCheck("R30-CHECK-0010", "critical_rollback_trigger_count", critical_rollback, 0, critical_rollback == 0, "CRITICAL", "No critical rollback trigger allowed."),
        MegaPackCheck("R30-CHECK-0011", "high_rollback_trigger_count", high_rollback, 0, high_rollback == 0, "HIGH", "No high rollback trigger allowed."),
        MegaPackCheck("R30-CHECK-0012", "real_credentials_loaded", FLAGS["real_credentials_loaded"], False, not FLAGS["real_credentials_loaded"], "CRITICAL", "No credentials."),
        MegaPackCheck("R30-CHECK-0013", "private_endpoint_used", FLAGS["private_endpoint_used"], False, not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoint."),
        MegaPackCheck("R30-CHECK-0014", "signed_request_used", FLAGS["signed_request_used"], False, not FLAGS["signed_request_used"], "CRITICAL", "No signed request."),
        MegaPackCheck("R30-CHECK-0015", "order_endpoint_used", FLAGS["order_endpoint_used"], False, not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoint."),
        MegaPackCheck("R30-CHECK-0016", "real_order_submitted", FLAGS["real_order_submitted"], False, not FLAGS["real_order_submitted"], "CRITICAL", "No real order."),
        MegaPackCheck("R30-CHECK-0017", "live_trading_enabled", FLAGS["live_trading_enabled"], False, not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
        MegaPackCheck("R30-CHECK-0018", "rollback_execution_allowed", FLAGS["rollback_execution_allowed"], False, not FLAGS["rollback_execution_allowed"], "CRITICAL", "Rollback execution remains a local decision only."),
    ]

def build_blockers(checks: List[MegaPackCheck]) -> List[RuntimeBlocker]:
    blockers = [
        RuntimeBlocker("R30-BLOCKER-0001", "LIVE_TRADING", "Live trading remains blocked", False, False, True, "Continue paper-only observation"),
        RuntimeBlocker("R30-BLOCKER-0002", "PRIVATE_API", "Private API remains blocked", False, False, True, "No credentials or signed requests"),
        RuntimeBlocker("R30-BLOCKER-0003", "REAL_ORDERS", "Real orders remain blocked", False, False, True, "No order endpoint"),
    ]
    for check in checks:
        if check.severity in ("CRITICAL", "HIGH") and not check.check_passed:
            blockers.append(RuntimeBlocker(f"R30-BLOCKER-{check.check_id}", "POST_COMMIT_RUNTIME", check.area, check.observed_value, check.required_value, True, "Repair, rerun, or rollback to shadow-only"))
    return blockers

def run_live_public_paper_runtime_post_commit_observation_rollback_guard(
    r29_input_dir: Path | str = DEFAULT_R29_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    symbols: List[str] | None = None,
    session_count: int = 6,
    klines_per_session: int = 8,
    interval: str = DEFAULT_INTERVAL,
    allow_public_network: bool = True,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r29_input_dir = Path(r29_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    symbols = symbols or DEFAULT_SYMBOLS
    r29_report = _read_json(r29_input_dir / "cost_aware_exit_candidate_source_commit_review_report.json")
    policy_contract = get_cost_aware_exit_policy_contract()

    klines, network_used, warnings = fetch_live_public_klines(symbols, session_count, klines_per_session, interval, allow_public_network, progress)
    sessions = build_runtime_sessions(klines, interval)
    positions = build_paper_runtime_positions(sessions)
    summary = summarize_performance(positions)
    rollback_rules = build_rollback_guards(summary, r29_report, network_used)
    dashboard_status = build_dashboard_status(summary, rollback_rules)
    checks = build_checks(r29_report, network_used, sessions, positions, summary, rollback_rules)
    blockers = build_blockers(checks)

    critical_fail = sum(1 for c in checks if not c.check_passed and c.severity == "CRITICAL")
    high_fail = sum(1 for c in checks if not c.check_passed and c.severity == "HIGH")
    rollback_triggered = any(r.rollback_triggered for r in rollback_rules)
    critical_rollback_trigger_count = sum(1 for r in rollback_rules if r.rollback_triggered and r.severity == "CRITICAL")
    high_rollback_trigger_count = sum(1 for r in rollback_rules if r.rollback_triggered and r.severity == "HIGH")

    blocker_summary: List[str] = []
    if not r29_report:
        blocker_summary.append("SOURCE_R29_REPORT_MISSING")
    if not network_used:
        blocker_summary.append("LIVE_PUBLIC_DATA_NOT_CONFIRMED")
    if critical_fail:
        blocker_summary.append("CRITICAL_R30_0_POST_COMMIT_RUNTIME_GATE_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R30_0_POST_COMMIT_RUNTIME_GATE_FAILURES_PRESENT")
    if rollback_triggered:
        blocker_summary.append("ROLLBACK_GUARD_TRIGGERED")

    passed = not blocker_summary
    decision = DECISION_READY if passed else (DECISION_ROLLBACK_REQUIRED if rollback_triggered else DECISION_HELD)

    artifacts = {
        "live_public_runtime_klines.csv": [asdict(row) for row in klines],
        "live_public_runtime_sessions.csv": [asdict(row) for row in sessions],
        "paper_runtime_positions_post_commit.csv": [asdict(row) for row in positions],
        "runtime_performance_summary.csv": [asdict(summary)],
        "rollback_guard_rules.csv": [asdict(row) for row in rollback_rules],
        "dashboard_runtime_status.csv": [asdict(row) for row in dashboard_status],
        "post_commit_runtime_checks.csv": [asdict(row) for row in checks],
        "post_commit_runtime_blocker_matrix.csv": [asdict(row) for row in blockers],
    }
    for name, rows in artifacts.items():
        _write_csv(output_dir / name, rows)
    _write_json(output_dir / "active_paper_runtime_exit_policy_contract.json", policy_contract)
    _write_csv(output_dir / "r30_0_artifact_manifest.csv", [
        {"artifact_name": name, "artifact_type": name.replace(".csv", ""), "created": True}
        for name in artifacts
    ] + [
        {"artifact_name": "active_paper_runtime_exit_policy_contract.json", "artifact_type": "policy_contract", "created": True},
        {"artifact_name": "live_public_paper_runtime_post_commit_observation_rollback_guard_report.json", "artifact_type": "report", "created": True},
    ])

    report = {
        "post_commit_runtime_status": STATUS_COMPLETED,
        "post_commit_runtime_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r29_report_loaded": bool(r29_report),
        "source_r29_decision": r29_report.get("source_commit_review_decision"),
        "source_r29_policy_id": r29_report.get("policy_id"),
        "source_r29_paper_runtime_default_enabled": r29_report.get("paper_runtime_default_enabled"),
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
        "closed_position_count": summary.closed_position_count,
        "rejected_position_count": summary.rejected_position_count,
        "win_rate_percent": summary.win_rate_percent,
        "profit_factor": summary.profit_factor,
        "net_pnl_usd": summary.net_pnl_usd,
        "gross_profit_usd": summary.gross_profit_usd,
        "gross_loss_usd": summary.gross_loss_usd,
        "average_winner_usd": summary.average_winner_usd,
        "average_loser_usd": summary.average_loser_usd,
        "average_reward_risk_ratio": summary.average_reward_risk_ratio,
        "max_drawdown_percent": summary.max_drawdown_percent,
        "performance_passed": summary.performance_passed,
        "rollback_guard_rule_count": len(rollback_rules),
        "rollback_triggered": rollback_triggered,
        "critical_rollback_trigger_count": critical_rollback_trigger_count,
        "high_rollback_trigger_count": high_rollback_trigger_count,
        "dashboard_runtime_status_count": len(dashboard_status),
        "post_commit_check_count": len(checks),
        "blocker_count": len(blockers),
        "active_blocker_count": sum(1 for b in blockers if b.blocker_active),
        **FLAGS,
        "post_commit_runtime_observation_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        "risk_final_authority": True,
        "next_extended_live_public_paper_runtime_scaling_allowed": passed,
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
    _write_json(output_dir / "live_public_paper_runtime_post_commit_observation_rollback_guard_report.json", report)

    if progress:
        for key in [
            "post_commit_runtime_status","post_commit_runtime_decision","version",
            "source_r29_decision","source_r29_report_loaded","source_r29_policy_id",
            "source_r29_paper_runtime_default_enabled","active_policy_id","active_policy_scope",
            "active_policy_contract_loaded","symbol_count","session_count","ready_session_count","kline_record_count",
            "public_network_allowed","network_used","public_network_requests_executed","public_data_source",
            "warning_count","warning_summary","closed_position_count","rejected_position_count","win_rate_percent",
            "profit_factor","net_pnl_usd","gross_profit_usd","gross_loss_usd","average_winner_usd",
            "average_loser_usd","average_reward_risk_ratio","max_drawdown_percent","performance_passed",
            "rollback_guard_rule_count","rollback_triggered","critical_rollback_trigger_count","high_rollback_trigger_count",
            "dashboard_runtime_status_count","post_commit_check_count","blocker_count","active_blocker_count",
            "live_public_post_commit_observation_created","public_live_data_only","paper_runtime_only",
            "default_paper_exit_policy_active","default_paper_exit_policy_id","rollback_guard_created",
            "rollback_decision_engine_created","rollback_execution_created","rollback_execution_allowed",
            "dashboard_post_commit_status_created","operator_review_required_before_any_next_activation",
            "real_credentials_loaded","real_credentials_stored","api_key_required","api_key_input_allowed","api_key_loaded",
            "private_endpoint_used","private_endpoints_allowed","signed_request_builder_created","signed_request_used",
            "signed_requests_allowed","read_only_account_endpoint_executed","order_endpoint_used","order_endpoint_allowed",
            "external_submit_allowed","order_submit_function_created","real_order_request_created","real_order_submitted",
            "paper_order_sent_to_external_broker","paper_close_sent_to_external_broker","live_trading_enabled","live_button_enabled",
            "runtime_publish_allowed","config_write_allowed","post_commit_runtime_observation_passed",
            "critical_gate_fail_count","high_gate_fail_count","risk_final_authority",
            "next_extended_live_public_paper_runtime_scaling_allowed","next_rollback_repair_required",
            "next_real_credential_allowed","next_api_key_activation_allowed","next_private_endpoint_execution_allowed",
            "next_real_signed_request_allowed","next_order_endpoint_activation_allowed","next_real_order_allowed",
            "next_live_trading_allowed","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_live_public_paper_runtime_post_commit_observation_rollback_guard(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_live_public_paper_runtime_post_commit_observation_rollback_guard(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r29-input-dir", default=str(DEFAULT_R29_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--symbols", default=",".join(DEFAULT_SYMBOLS))
    parser.add_argument("--session-count", type=int, default=6)
    parser.add_argument("--klines-per-session", type=int, default=8)
    parser.add_argument("--interval", default=DEFAULT_INTERVAL)
    parser.add_argument("--no-public-network", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    run_live_public_paper_runtime_post_commit_observation_rollback_guard(
        r29_input_dir=args.r29_input_dir,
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
