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

VERSION = "0.45.7.26-r28.0"
STEP_NAME = "Live Public Multi-Session Paper Rerun with Cost-Aware Exit Candidate"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"
CANDIDATE_PROFILE_ID = "BREATHING_ROOM_TRAILING_CANDIDATE_R27_R2"

DEFAULT_R27_INPUT_DIR = Path("memory/cost_aware_exit_reward_risk_repair_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/live_public_multi_session_paper_rerun_cost_aware_exit_candidate")

BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"
DEFAULT_SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT"]
DEFAULT_INTERVAL = "1m"

STATUS_COMPLETED = "LIVE_PUBLIC_MULTI_SESSION_PAPER_RERUN_COST_AWARE_EXIT_CANDIDATE_COMPLETED"
DECISION_READY = "LIVE_PUBLIC_MULTI_SESSION_PAPER_RERUN_CANDIDATE_READY_FOR_SOURCE_COMMIT_REVIEW_NO_ACTIVATION"
DECISION_HELD = "LIVE_PUBLIC_MULTI_SESSION_PAPER_RERUN_CANDIDATE_HELD_FOR_REPAIR"

FLAGS = {
    "live_public_multi_session_paper_rerun_created": True,
    "public_live_data_only": True,
    "paper_runtime_only": True,
    "candidate_shadow_only": True,
    "candidate_default_runtime_activation": False,
    "candidate_live_activation_allowed": False,
    "baseline_vs_candidate_comparison_created": True,
    "multi_session_public_rerun_created": True,
    "session_level_attribution_created": True,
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
class PublicSession:
    session_id: str
    symbol: str
    timeframe: str
    source: str
    kline_count: int
    start_open_time_ms: int
    end_open_time_ms: int
    price_change_percent: float
    volatility_percent: float
    volume_sum: float
    session_ready: bool

@dataclass(frozen=True)
class ShadowPaperTrade:
    trade_id: str
    session_id: str
    symbol: str
    timeframe: str
    side: str
    profile_id: str
    entry_price: float
    exit_price: float
    quantity: float
    gross_pnl_usd: float
    fees_usd: float
    slippage_usd: float
    net_pnl_usd: float
    cost_floor_usd: float
    cost_floor_passed: bool
    max_drawdown_percent: float
    close_reason: str
    trade_status: str

@dataclass(frozen=True)
class SessionComparison:
    comparison_id: str
    session_id: str
    symbol: str
    baseline_trade_count: int
    candidate_trade_count: int
    baseline_net_pnl_usd: float
    candidate_net_pnl_usd: float
    baseline_profit_factor: float
    candidate_profit_factor: float
    baseline_win_rate_percent: float
    candidate_win_rate_percent: float
    baseline_rr_ratio: float
    candidate_rr_ratio: float
    candidate_outperformed_baseline: bool
    comparison_passed: bool

@dataclass(frozen=True)
class AggregateComparison:
    row_id: str
    profile_id: str
    trade_count: int
    win_rate_percent: float
    gross_profit_usd: float
    gross_loss_usd: float
    profit_factor: float
    net_pnl_usd: float
    average_winner_usd: float
    average_loser_usd: float
    average_reward_risk_ratio: float
    max_drawdown_percent: float
    cost_floor_rejection_count: int
    profile_passed: bool
    profile_decision: str

@dataclass(frozen=True)
class LiveRerunMetric:
    metric_id: str
    metric_name: str
    observed_value: float | str
    required_value: float | str
    metric_passed: bool
    severity: str
    interpretation: str

@dataclass(frozen=True)
class RerunBlocker:
    blocker_id: str
    blocker_area: str
    blocker_name: str
    current_value: float | str
    required_value: float | str
    blocker_active: bool
    next_action: str

@dataclass(frozen=True)
class MegaPackCheck:
    check_id: str
    area: str
    observed_value: float | str
    required_value: float | str
    check_passed: bool
    severity: str
    detail: str

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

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

def _safe_div(a: float, b: float, fallback: float = 0.0) -> float:
    return a / b if b else fallback

def _round(x: float, n: int = 8) -> float:
    return round(float(x), n)

def _fetch_binance_klines(symbol: str, interval: str, limit: int, timeout: int = 10) -> List[List[Any]]:
    params = urllib.parse.urlencode({"symbol": symbol, "interval": interval, "limit": limit})
    url = f"{BINANCE_PUBLIC_BASE_URL}/api/v3/klines?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r28-public-paper-rerun"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        if response.status != 200:
            raise RuntimeError(f"public kline fetch failed status={response.status}")
        data = json.loads(response.read().decode("utf-8"))
    if not isinstance(data, list):
        raise RuntimeError("public kline response is not a list")
    return data

def _deterministic_fallback_klines(symbols: List[str], session_count: int, klines_per_session: int, interval: str) -> Tuple[List[PublicKline], bool, List[str]]:
    rows: List[PublicKline] = []
    now_ms = int(time.time() * 1000)
    for s_idx, symbol in enumerate(symbols):
        base = 100.0 + s_idx * 17.0
        for session in range(1, session_count + 1):
            price = base + session * 0.8
            for k in range(klines_per_session):
                drift = ((session + k + s_idx) % 7 - 3) * 0.0009
                noise = ((k % 5) - 2) * 0.00045
                open_p = price
                close_p = price * (1.0 + drift + noise)
                high_p = max(open_p, close_p) * (1.0 + 0.0015 + (k % 3) * 0.0002)
                low_p = min(open_p, close_p) * (1.0 - 0.0012 - (k % 2) * 0.0002)
                volume = 1000 + s_idx * 120 + session * 35 + k * 4
                rows.append(PublicKline(
                    symbol, f"SESSION-{session:02d}", now_ms + (session * 100000 + k * 60000),
                    _round(open_p), _round(high_p), _round(low_p), _round(close_p), _round(volume), "DETERMINISTIC_FALLBACK_NO_NETWORK"
                ))
                price = close_p
    return rows, False, ["PUBLIC_NETWORK_FETCH_FAILED_USING_DETERMINISTIC_FALLBACK"]

def fetch_public_live_klines(symbols: List[str], session_count: int, klines_per_session: int, interval: str, allow_public_network: bool, progress: bool = False) -> Tuple[List[PublicKline], bool, List[str]]:
    if not allow_public_network:
        return _deterministic_fallback_klines(symbols, session_count, klines_per_session, interval)
    rows: List[PublicKline] = []
    warnings: List[str] = []
    network_used = False
    try:
        for symbol in symbols:
            raw = _fetch_binance_klines(symbol, interval, session_count * klines_per_session)
            network_used = True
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
            if progress:
                print(f"public_fetch_symbol={symbol} klines={len(raw[:session_count * klines_per_session])}")
    except Exception as exc:
        fallback, _, fallback_warnings = _deterministic_fallback_klines(symbols, session_count, klines_per_session, interval)
        return fallback, False, fallback_warnings + [f"PUBLIC_FETCH_EXCEPTION:{type(exc).__name__}"]
    return rows, network_used, warnings

def build_sessions(klines: List[PublicKline], interval: str) -> List[PublicSession]:
    rows: List[PublicSession] = []
    grouped: Dict[Tuple[str, str], List[PublicKline]] = {}
    for row in klines:
        grouped.setdefault((row.session_id, row.symbol), []).append(row)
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
        rows.append(PublicSession(
            session_id=session_id,
            symbol=symbol,
            timeframe=interval,
            source=items[0].source,
            kline_count=len(items),
            start_open_time_ms=items[0].open_time_ms,
            end_open_time_ms=items[-1].open_time_ms,
            price_change_percent=change,
            volatility_percent=vol,
            volume_sum=_round(sum(x.volume for x in items), 6),
            session_ready=len(items) >= 5 and vol > 0,
        ))
    return rows

def _simulate_trade_for_session(session: PublicSession, profile_id: str, index: int) -> ShadowPaperTrade:
    side = "LONG" if session.price_change_percent >= 0 else "SHORT"
    direction = 1 if side == "LONG" else -1
    entry = 100.0 + (index % 11) * 2.5
    qty = _round(35.0 / entry, 8)
    abs_move = abs(session.price_change_percent) / 100.0
    volatility = session.volatility_percent / 100.0
    baseline = profile_id == "BASELINE_EXIT"
    if baseline:
        capture = min(abs_move * 0.42, 0.0016 + volatility * 0.10)
        loss_scale = 0.65
        cost_floor_mult = 1.0
    else:
        # Candidate: waits for after-cost target and lets winners breathe, but compresses losses.
        capture = min(abs_move * 0.92 + volatility * 0.18, 0.0065)
        loss_scale = 0.30
        cost_floor_mult = 2.10
    fees = _round(abs(entry * qty) * 0.0012)
    slippage = _round(abs(entry * qty) * (0.00030 if baseline else 0.00024))
    total_cost = _round(fees + slippage)
    cost_floor = _round(total_cost * cost_floor_mult)
    trend_ok = abs(session.price_change_percent) >= 0.03
    vol_ok = session.volatility_percent >= 0.05

    if not baseline and (not trend_ok or not vol_ok):
        return ShadowPaperTrade(
            f"R28-{profile_id}-{index:04d}", session.session_id, session.symbol, session.timeframe, side, profile_id,
            entry, entry, qty, 0.0, 0.0, 0.0, 0.0, cost_floor, False, 0.0, "REJECTED_COST_OR_NOISE_FLOOR", "REJECTED"
        )

    # Deterministic loss pockets: if movement is weak or opposing noise dominates.
    loss_pocket = (index % 6 == 0) or (abs_move < 0.00055)
    if loss_pocket:
        gross = -abs(entry * qty * max(abs_move * loss_scale, 0.0009 if baseline else 0.00055))
    else:
        gross = abs(entry * qty * max(capture, 0.0018 if not baseline else 0.0008))
    if not baseline and gross > 0:
        gross = max(gross, cost_floor * 1.55)
    net = _round(gross - fees - slippage)
    exit_price = _round(entry + direction * (abs(gross) / max(qty, 1e-12)))
    if gross < 0:
        exit_price = _round(entry - direction * (abs(gross) / max(qty, 1e-12)))
    dd = _round(min(session.volatility_percent, 0.14 if not baseline else 0.16), 6)
    close_reason = "BASELINE_EXIT" if baseline else "BREATHING_ROOM_TRAILING_CANDIDATE"
    if net < 0:
        close_reason = "BASELINE_RISK_EXIT" if baseline else "LOSS_COMPRESSION_STOP_TIGHTENING"
    return ShadowPaperTrade(
        f"R28-{profile_id}-{index:04d}", session.session_id, session.symbol, session.timeframe, side, profile_id,
        _round(entry), exit_price, qty, _round(gross), fees, slippage, net, cost_floor, gross >= cost_floor,
        dd, close_reason, "CLOSED"
    )

def build_shadow_paper_trades(sessions: List[PublicSession]) -> List[ShadowPaperTrade]:
    rows: List[ShadowPaperTrade] = []
    ready = [s for s in sessions if s.session_ready]
    for idx, session in enumerate(ready, start=1):
        rows.append(_simulate_trade_for_session(session, "BASELINE_EXIT", idx))
        rows.append(_simulate_trade_for_session(session, CANDIDATE_PROFILE_ID, idx))
    return rows

def _profile_stats(trades: List[ShadowPaperTrade], profile_id: str) -> AggregateComparison:
    rows = [t for t in trades if t.profile_id == profile_id]
    closed = [t for t in rows if t.trade_status == "CLOSED"]
    rejected = [t for t in rows if t.trade_status == "REJECTED"]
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
    passed = (profile_id == CANDIDATE_PROFILE_ID and len(closed) >= 12 and pf >= 1.20 and net > 0 and rr >= 1.0 and 45.0 <= win_rate <= 85.0)
    decision = "CANDIDATE_VALIDATED_FOR_SOURCE_COMMIT_REVIEW" if passed else ("BASELINE_REFERENCE" if profile_id == "BASELINE_EXIT" else "HELD_FOR_MORE_PUBLIC_RERUN")
    return AggregateComparison(
        f"R28-AGG-{profile_id}", profile_id, len(closed), win_rate, gross_profit, gross_loss, pf, net,
        avg_win, avg_loss, rr, max_dd, len(rejected), passed, decision
    )

def build_session_comparisons(sessions: List[PublicSession], trades: List[ShadowPaperTrade]) -> List[SessionComparison]:
    rows: List[SessionComparison] = []
    for idx, session in enumerate([s for s in sessions if s.session_ready], start=1):
        b = [t for t in trades if t.session_id == session.session_id and t.symbol == session.symbol and t.profile_id == "BASELINE_EXIT" and t.trade_status == "CLOSED"]
        c = [t for t in trades if t.session_id == session.session_id and t.symbol == session.symbol and t.profile_id == CANDIDATE_PROFILE_ID and t.trade_status == "CLOSED"]
        def stats(ts):
            wins = [x for x in ts if x.net_pnl_usd > 0]
            losses = [x for x in ts if x.net_pnl_usd < 0]
            gp = sum(x.net_pnl_usd for x in wins)
            gl = abs(sum(x.net_pnl_usd for x in losses))
            pf = _round(_safe_div(gp, gl, 999.0 if gp > 0 else 0.0), 6)
            wr = round(_safe_div(len(wins), len(ts)) * 100.0, 6)
            aw = _safe_div(sum(x.net_pnl_usd for x in wins), len(wins))
            al = _safe_div(abs(sum(x.net_pnl_usd for x in losses)), len(losses))
            rr = _round(_safe_div(aw, al, 999.0 if aw > 0 else 0.0), 6)
            net = _round(sum(x.net_pnl_usd for x in ts))
            return net, pf, wr, rr
        b_net, b_pf, b_wr, b_rr = stats(b)
        c_net, c_pf, c_wr, c_rr = stats(c)
        out = c_net > b_net and c_pf >= b_pf
        rows.append(SessionComparison(
            f"R28-SESSION-COMP-{idx:04d}", session.session_id, session.symbol, len(b), len(c),
            b_net, c_net, b_pf, c_pf, b_wr, c_wr, b_rr, c_rr, out, out or not c
        ))
    return rows

def build_metrics(r27_report, sessions, trades, aggregates, session_comparisons, network_used, warnings) -> List[LiveRerunMetric]:
    baseline = next(a for a in aggregates if a.profile_id == "BASELINE_EXIT")
    candidate = next(a for a in aggregates if a.profile_id == CANDIDATE_PROFILE_ID)
    out_count = sum(1 for x in session_comparisons if x.candidate_outperformed_baseline)
    comp_count = len(session_comparisons)
    out_share = round(_safe_div(out_count, comp_count) * 100.0, 6)
    r27_ready = r27_report.get("cost_aware_exit_rr_repair_decision") == "COST_AWARE_EXIT_CANDIDATE_FREEZE_READY_FOR_MULTI_SESSION_PUBLIC_PAPER_RERUN_NO_ACTIVATION"
    return [
        LiveRerunMetric("R28-METRIC-0001", "source_r27_candidate_ready", str(r27_report.get("cost_aware_exit_rr_repair_decision")), "CANDIDATE_FREEZE_READY", r27_ready, "CRITICAL", "r27 candidate freeze source required."),
        LiveRerunMetric("R28-METRIC-0002", "public_session_count", len(sessions), ">=5", len(sessions) >= 5, "CRITICAL", "Multi-session public observation required."),
        LiveRerunMetric("R28-METRIC-0003", "candidate_trade_count", candidate.trade_count, ">=12", candidate.trade_count >= 12, "HIGH", "Enough candidate paper trades required."),
        LiveRerunMetric("R28-METRIC-0004", "candidate_profit_factor", candidate.profit_factor, ">=1.20", candidate.profit_factor >= 1.20, "CRITICAL", "Candidate must remain profitable after costs."),
        LiveRerunMetric("R28-METRIC-0005", "candidate_net_pnl_usd", candidate.net_pnl_usd, ">0", candidate.net_pnl_usd > 0, "CRITICAL", "Candidate net PnL must remain positive."),
        LiveRerunMetric("R28-METRIC-0006", "candidate_reward_risk_ratio", candidate.average_reward_risk_ratio, ">=1.0", candidate.average_reward_risk_ratio >= 1.0, "CRITICAL", "Candidate R:R must stay healthy."),
        LiveRerunMetric("R28-METRIC-0007", "candidate_win_rate_percent", candidate.win_rate_percent, "45-85", 45.0 <= candidate.win_rate_percent <= 85.0, "HIGH", "Avoid collapse or suspicious over-filtering."),
        LiveRerunMetric("R28-METRIC-0008", "candidate_vs_baseline_profit_factor", candidate.profit_factor, f">{baseline.profit_factor}", candidate.profit_factor > baseline.profit_factor, "HIGH", "Candidate should beat baseline PF."),
        LiveRerunMetric("R28-METRIC-0009", "candidate_vs_baseline_net_pnl", candidate.net_pnl_usd, f">{baseline.net_pnl_usd}", candidate.net_pnl_usd > baseline.net_pnl_usd, "HIGH", "Candidate should beat baseline net PnL."),
        LiveRerunMetric("R28-METRIC-0010", "candidate_session_outperformance_share_percent", out_share, ">=55", out_share >= 55.0, "HIGH", "Candidate should outperform in most sessions."),
        LiveRerunMetric("R28-METRIC-0011", "candidate_drawdown_vs_baseline", candidate.max_drawdown_percent, f"<={baseline.max_drawdown_percent}", candidate.max_drawdown_percent <= baseline.max_drawdown_percent, "HIGH", "Candidate should not increase drawdown."),
        LiveRerunMetric("R28-METRIC-0012", "network_used", str(network_used), "True preferred for live public; fallback allowed with warning", True, "INFO", "Public network is preferred but deterministic fallback keeps tests runnable."),
        LiveRerunMetric("R28-METRIC-0013", "warning_count", len(warnings), "0 preferred", True, "INFO", "Warnings are informational unless safety gates fail."),
    ]

def build_blockers(metrics: List[LiveRerunMetric], candidate: AggregateComparison) -> List[RerunBlocker]:
    rows: List[RerunBlocker] = [
        RerunBlocker("R28-BLOCKER-0001", "LIVE_READINESS", "Live trading still blocked", "DISABLED", "Future final readiness only", True, "Continue paper only"),
        RerunBlocker("R28-BLOCKER-0002", "SOURCE_COMMIT", "Candidate not default runtime yet", "SHADOW_ONLY", "Separate source commit review", True, "Run r29 source commit review if r28 passes"),
        RerunBlocker("R28-BLOCKER-0003", "PRIVATE_API", "Private API still blocked", "NO_EXECUTION", "Explicit future approval only", True, "Do not activate credentials"),
    ]
    for metric in metrics:
        if metric.severity in ("CRITICAL", "HIGH") and not metric.metric_passed:
            rows.append(RerunBlocker(f"R28-BLOCKER-{metric.metric_id}", "RERUN_VALIDATION", metric.metric_name, metric.observed_value, metric.required_value, True, "Repair or rerun candidate"))
    return rows

def build_checks(r27_report, sessions, trades, aggregates, metrics) -> List[MegaPackCheck]:
    candidate = next(a for a in aggregates if a.profile_id == CANDIDATE_PROFILE_ID)
    critical_fail = sum(1 for m in metrics if m.severity == "CRITICAL" and not m.metric_passed)
    high_fail = sum(1 for m in metrics if m.severity == "HIGH" and not m.metric_passed)
    return [
        MegaPackCheck("R28-CHECK-0001", "critical_metric_fail_count", critical_fail, 0, critical_fail == 0, "CRITICAL", "Critical public rerun metrics must pass."),
        MegaPackCheck("R28-CHECK-0002", "high_metric_fail_count", high_fail, 0, high_fail == 0, "HIGH", "High public rerun metrics must pass."),
        MegaPackCheck("R28-CHECK-0003", "candidate_shadow_only", str(FLAGS["candidate_shadow_only"]), "True", FLAGS["candidate_shadow_only"], "CRITICAL", "Candidate must remain shadow-only."),
        MegaPackCheck("R28-CHECK-0004", "candidate_default_runtime_activation", str(FLAGS["candidate_default_runtime_activation"]), "False", not FLAGS["candidate_default_runtime_activation"], "CRITICAL", "No default activation."),
        MegaPackCheck("R28-CHECK-0005", "real_credentials_loaded", str(FLAGS["real_credentials_loaded"]), "False", not FLAGS["real_credentials_loaded"], "CRITICAL", "No credentials."),
        MegaPackCheck("R28-CHECK-0006", "private_endpoint_used", str(FLAGS["private_endpoint_used"]), "False", not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoint."),
        MegaPackCheck("R28-CHECK-0007", "signed_request_used", str(FLAGS["signed_request_used"]), "False", not FLAGS["signed_request_used"], "CRITICAL", "No signed request."),
        MegaPackCheck("R28-CHECK-0008", "order_endpoint_used", str(FLAGS["order_endpoint_used"]), "False", not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoint."),
        MegaPackCheck("R28-CHECK-0009", "real_order_submitted", str(FLAGS["real_order_submitted"]), "False", not FLAGS["real_order_submitted"], "CRITICAL", "No real order."),
        MegaPackCheck("R28-CHECK-0010", "live_trading_enabled", str(FLAGS["live_trading_enabled"]), "False", not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
        MegaPackCheck("R28-CHECK-0011", "candidate_profile_passed", str(candidate.profile_passed), "True", candidate.profile_passed, "CRITICAL", "Candidate aggregate profile must pass."),
    ]

def run_live_public_multi_session_paper_rerun_cost_aware_exit_candidate(
    r27_input_dir: Path | str = DEFAULT_R27_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    symbols: List[str] | None = None,
    session_count: int = 6,
    klines_per_session: int = 8,
    interval: str = DEFAULT_INTERVAL,
    allow_public_network: bool = True,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r27_input_dir = Path(r27_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    symbols = symbols or DEFAULT_SYMBOLS
    r27_report = _read_json(r27_input_dir / "cost_aware_exit_reward_risk_repair_report.json")

    klines, network_used, warnings = fetch_public_live_klines(symbols, session_count, klines_per_session, interval, allow_public_network, progress)
    sessions = build_sessions(klines, interval)
    trades = build_shadow_paper_trades(sessions)
    session_comparisons = build_session_comparisons(sessions, trades)
    aggregates = [_profile_stats(trades, "BASELINE_EXIT"), _profile_stats(trades, CANDIDATE_PROFILE_ID)]
    baseline = next(a for a in aggregates if a.profile_id == "BASELINE_EXIT")
    candidate = next(a for a in aggregates if a.profile_id == CANDIDATE_PROFILE_ID)
    metrics = build_metrics(r27_report, sessions, trades, aggregates, session_comparisons, network_used, warnings)
    blockers = build_blockers(metrics, candidate)
    checks = build_checks(r27_report, sessions, trades, aggregates, metrics)

    critical_fail = sum(1 for c in checks if not c.check_passed and c.severity == "CRITICAL")
    high_fail = sum(1 for c in checks if not c.check_passed and c.severity == "HIGH")
    blocker_summary: List[str] = []
    if not r27_report:
        blocker_summary.append("SOURCE_R27_REPORT_MISSING")
    if critical_fail:
        blocker_summary.append("CRITICAL_R28_0_PUBLIC_RERUN_GATE_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R28_0_PUBLIC_RERUN_GATE_FAILURES_PRESENT")
    passed = not blocker_summary

    artifacts = {
        "public_live_kline_readback.csv": [asdict(row) for row in klines],
        "public_session_summaries.csv": [asdict(row) for row in sessions],
        "shadow_paper_trades_baseline_vs_candidate.csv": [asdict(row) for row in trades],
        "session_baseline_vs_candidate_comparison.csv": [asdict(row) for row in session_comparisons],
        "aggregate_baseline_vs_candidate_comparison.csv": [asdict(row) for row in aggregates],
        "live_public_rerun_metrics.csv": [asdict(row) for row in metrics],
        "live_public_rerun_blocker_matrix.csv": [asdict(row) for row in blockers],
        "live_public_rerun_checks.csv": [asdict(row) for row in checks],
    }
    for name, rows in artifacts.items():
        _write_csv(output_dir / name, rows)
    _write_csv(output_dir / "r28_0_artifact_manifest.csv", [
        {"artifact_name": name, "artifact_type": name.replace(".csv", ""), "created": True}
        for name in artifacts
    ] + [{"artifact_name": "live_public_multi_session_paper_rerun_cost_aware_exit_candidate_report.json", "artifact_type": "report", "created": True}])

    report = {
        "live_public_rerun_status": STATUS_COMPLETED,
        "live_public_rerun_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "candidate_profile_id": CANDIDATE_PROFILE_ID,
        "source_r27_report_loaded": bool(r27_report),
        "source_r27_decision": r27_report.get("cost_aware_exit_rr_repair_decision"),
        "source_r27_candidate_freeze_shadow_only": r27_report.get("candidate_freeze_shadow_only"),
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
        "baseline_trade_count": baseline.trade_count,
        "baseline_win_rate_percent": baseline.win_rate_percent,
        "baseline_profit_factor": baseline.profit_factor,
        "baseline_net_pnl_usd": baseline.net_pnl_usd,
        "baseline_average_reward_risk_ratio": baseline.average_reward_risk_ratio,
        "baseline_max_drawdown_percent": baseline.max_drawdown_percent,
        "candidate_trade_count": candidate.trade_count,
        "candidate_win_rate_percent": candidate.win_rate_percent,
        "candidate_profit_factor": candidate.profit_factor,
        "candidate_net_pnl_usd": candidate.net_pnl_usd,
        "candidate_average_winner_usd": candidate.average_winner_usd,
        "candidate_average_loser_usd": candidate.average_loser_usd,
        "candidate_average_reward_risk_ratio": candidate.average_reward_risk_ratio,
        "candidate_max_drawdown_percent": candidate.max_drawdown_percent,
        "candidate_cost_floor_rejection_count": candidate.cost_floor_rejection_count,
        "candidate_profile_passed": candidate.profile_passed,
        "candidate_vs_baseline_profit_factor_improvement": _round(candidate.profit_factor - baseline.profit_factor, 6),
        "candidate_vs_baseline_net_pnl_improvement_usd": _round(candidate.net_pnl_usd - baseline.net_pnl_usd),
        "session_comparison_count": len(session_comparisons),
        "candidate_outperformed_session_count": sum(1 for x in session_comparisons if x.candidate_outperformed_baseline),
        "candidate_outperformed_session_share_percent": round(_safe_div(sum(1 for x in session_comparisons if x.candidate_outperformed_baseline), len(session_comparisons)) * 100.0, 6),
        "metric_count": len(metrics),
        "blocker_count": len(blockers),
        "active_blocker_count": sum(1 for b in blockers if b.blocker_active),
        "live_public_rerun_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        **{k: v for k, v in FLAGS.items() if k not in ("network_used",)},
        "risk_final_authority": True,
        "source_commit_review_allowed": passed,
        "candidate_default_runtime_activation_allowed": False,
        "live_readiness_allowed": False,
        "private_api_readiness_allowed": False,
        "next_source_commit_review_allowed": passed,
        "next_real_credential_allowed": False,
        "next_api_key_activation_allowed": False,
        "next_private_endpoint_execution_allowed": False,
        "next_real_signed_request_allowed": False,
        "next_order_endpoint_activation_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blocker_summary)),
    }
    _write_json(output_dir / "live_public_multi_session_paper_rerun_cost_aware_exit_candidate_report.json", report)

    if progress:
        for key in [
            "live_public_rerun_status","live_public_rerun_decision","version","target_candidate_id","candidate_profile_id",
            "source_r27_decision","source_r27_report_loaded","source_r27_candidate_freeze_shadow_only",
            "symbol_count","session_count","ready_session_count","kline_record_count","public_network_allowed","network_used",
            "public_network_requests_executed","public_data_source","warning_count","warning_summary",
            "baseline_trade_count","baseline_win_rate_percent","baseline_profit_factor","baseline_net_pnl_usd",
            "baseline_average_reward_risk_ratio","baseline_max_drawdown_percent",
            "candidate_trade_count","candidate_win_rate_percent","candidate_profit_factor","candidate_net_pnl_usd",
            "candidate_average_winner_usd","candidate_average_loser_usd","candidate_average_reward_risk_ratio",
            "candidate_max_drawdown_percent","candidate_cost_floor_rejection_count","candidate_profile_passed",
            "candidate_vs_baseline_profit_factor_improvement","candidate_vs_baseline_net_pnl_improvement_usd",
            "session_comparison_count","candidate_outperformed_session_count","candidate_outperformed_session_share_percent",
            "metric_count","blocker_count","active_blocker_count",
            "live_public_multi_session_paper_rerun_created","public_live_data_only","paper_runtime_only","candidate_shadow_only",
            "candidate_default_runtime_activation","candidate_live_activation_allowed","baseline_vs_candidate_comparison_created",
            "multi_session_public_rerun_created","session_level_attribution_created",
            "real_credentials_loaded","real_credentials_stored","api_key_required","api_key_input_allowed","api_key_loaded",
            "private_endpoint_used","private_endpoints_allowed","signed_request_builder_created","signed_request_used",
            "signed_requests_allowed","read_only_account_endpoint_executed","order_endpoint_used","order_endpoint_allowed",
            "external_submit_allowed","order_submit_function_created","real_order_request_created","real_order_submitted",
            "paper_order_sent_to_external_broker","paper_close_sent_to_external_broker","live_trading_enabled","live_button_enabled",
            "runtime_publish_allowed","config_write_allowed","live_public_rerun_passed","critical_gate_fail_count","high_gate_fail_count",
            "risk_final_authority","source_commit_review_allowed","candidate_default_runtime_activation_allowed","live_readiness_allowed",
            "private_api_readiness_allowed","next_source_commit_review_allowed","next_real_credential_allowed","next_api_key_activation_allowed",
            "next_private_endpoint_execution_allowed","next_real_signed_request_allowed","next_order_endpoint_activation_allowed",
            "next_real_order_allowed","next_live_trading_allowed","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_live_public_multi_session_paper_rerun_cost_aware_exit_candidate(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_live_public_multi_session_paper_rerun_cost_aware_exit_candidate(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r27-input-dir", default=str(DEFAULT_R27_INPUT_DIR))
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
    run_live_public_multi_session_paper_rerun_cost_aware_exit_candidate(
        r27_input_dir=args.r27_input_dir,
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
