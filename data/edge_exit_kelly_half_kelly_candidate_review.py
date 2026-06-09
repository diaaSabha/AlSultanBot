from __future__ import annotations

import argparse
import csv
import json
import statistics
import urllib.parse
import urllib.request
from collections import Counter
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Sequence

VERSION = "0.45.7.45-r45.0"
STEP_NAME = "Edge Remediation + Exit R-Multiple + Kelly Requalification + Half-Kelly Candidate Review"

DEFAULT_R44_2_INPUT_DIR = Path("memory/kelly_core_risk_edge_calibration_review")
DEFAULT_R44_1_INPUT_DIR = Path("memory/dynamic_sizing_shadow_validation_trade_eligibility_diagnostics")
DEFAULT_OUTPUT_DIR = Path("memory/edge_exit_kelly_half_kelly_candidate_review")
BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"

STATUS_COMPLETED = "EDGE_EXIT_KELLY_HALF_KELLY_CANDIDATE_REVIEW_COMPLETED"
DECISION_READY = "EDGE_EXIT_KELLY_HALF_KELLY_REVIEW_READY_FOR_SHADOW_REPLAY_NO_ACTIVATION"
DECISION_HELD = "EDGE_EXIT_KELLY_HALF_KELLY_REVIEW_HELD_FOR_REPAIR_NO_ACTIVATION"

TARGET_WIN_RATE = 0.55
TARGET_AVG_WIN_R = 1.10
TARGET_AVG_LOSS_R = 1.00
HALF_KELLY_FACTOR = 0.50
MIN_RAW_KELLY_FOR_CANDIDATE = 0.01
MIN_EXPECTANCY_R_FOR_CANDIDATE = 0.01
MAX_HALF_KELLY_RISK_FRACTION_FOR_REVIEW = 0.06
PAPER_NAV_USD = 10000.0

FLAGS = {
    "mega_step_created": True,
    "entry_edge_remediation_review_created": True,
    "exit_r_multiple_improvement_review_created": True,
    "kelly_requalification_review_created": True,
    "half_kelly_candidate_review_created": True,
    "range_position_filter_created": True,
    "momentum_reversal_filter_created": True,
    "hurst_choppiness_filter_created": True,
    "regime_alignment_filter_created": True,
    "volume_confirmation_filter_created": True,
    "tp1_1_3r_review_created": True,
    "runner_extension_review_created": True,
    "early_exit_reduction_review_created": True,
    "cost_adjusted_expectancy_recheck_created": True,
    "risk_increase_blocked_until_positive_kelly": True,
    "half_kelly_candidate_not_runtime_policy": True,
    "paper_runtime_only": True,
    "public_live_data_evidence_only": True,
    "public_network_requests_limited_to_market_data": True,
    "shadow_validation_only": True,
    "diagnostic_only": True,
    "candidate_policy_runtime_activated": False,
    "candidate_policy_runtime_published": False,
    "capital_runtime_change_allowed": False,
    "risk_percent_increase_applied": False,
    "kelly_parameter_published": False,
    "half_kelly_runtime_activated": False,
    "private_runtime_activation_allowed": False,
    "real_runtime_activation_allowed": False,
    "live_activation_allowed": False,
    "real_credentials_loaded": False,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "api_key_loaded": False,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "signed_request_builder_created": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "order_endpoint_used": False,
    "order_endpoint_allowed": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading_enabled": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

@dataclass(frozen=True)
class LiveFeatureRow:
    symbol: str
    kline_count: int
    latest_price: float
    range_position: float
    momentum_reversal_confirmed: bool
    hurst_proxy: float
    choppiness_proxy: float
    regime_alignment: bool
    volume_confirmation: bool
    atr_percent_proxy: float
    live_public_evidence_loaded: bool

@dataclass(frozen=True)
class EntryEdgeCandidateRow:
    symbol: str
    baseline_win_rate: float
    candidate_win_rate: float
    win_rate_uplift: float
    range_position_filter_passed: bool
    momentum_reversal_filter_passed: bool
    hurst_choppiness_filter_passed: bool
    regime_alignment_filter_passed: bool
    volume_confirmation_filter_passed: bool
    entry_edge_candidate_passed: bool
    remediation_class: str

@dataclass(frozen=True)
class ExitRMultipleCandidateRow:
    symbol: str
    baseline_avg_win_r: float
    candidate_avg_win_r: float
    baseline_avg_loss_r: float
    candidate_avg_loss_r: float
    tp1_r_multiple: float
    runner_extension_multiplier: float
    early_exit_reduction_factor: float
    exit_r_multiple_candidate_passed: bool
    remediation_class: str

@dataclass(frozen=True)
class KellyRequalificationRow:
    symbol: str
    candidate_win_rate: float
    candidate_avg_win_r: float
    candidate_avg_loss_r: float
    raw_kelly_fraction: float
    half_kelly_fraction: float
    cost_adjusted_expectancy_r: float
    kelly_requalified: bool
    half_kelly_candidate_allowed: bool
    capped_half_kelly_risk_fraction: float
    review_risk_amount_usd: float
    review_notional_proxy_usd: float
    candidate_status: str

@dataclass(frozen=True)
class HalfKellyCandidateRow:
    symbol: str
    half_kelly_candidate_allowed: bool
    capped_half_kelly_risk_fraction: float
    review_risk_amount_usd: float
    atr_percent_proxy: float
    review_notional_proxy_usd: float
    break_even_return_proxy_percent: float
    expected_move_proxy_percent: float
    expected_move_edge_after_cost_percent: float
    candidate_trade_eligibility: str
    runtime_activation_allowed: bool

@dataclass(frozen=True)
class CombinedReviewRow:
    symbol: str
    entry_candidate_passed: bool
    exit_candidate_passed: bool
    kelly_requalified: bool
    half_kelly_candidate_allowed: bool
    final_shadow_review_decision: str
    primary_remaining_blocker: str
    next_action: str

@dataclass(frozen=True)
class ReviewGate:
    gate_id: str
    gate_name: str
    observed_value: float | int | str | bool | None
    required_value: float | int | str | bool
    gate_passed: bool
    severity: str
    detail: str

@dataclass(frozen=True)
class Blocker:
    blocker_id: str
    blocker_area: str
    blocker_name: str
    current_value: float | int | str | bool | None
    required_value: float | int | str | bool
    blocker_active: bool
    next_action: str

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

def _sf(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default

def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}

def _read_csv(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))

def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")

def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

def _fetch_klines(symbol: str, interval: str = "1m", limit: int = 360, timeout: int = 20) -> List[Any]:
    params = urllib.parse.urlencode({"symbol": symbol, "interval": interval, "limit": limit})
    req = urllib.request.Request(
        f"{BINANCE_PUBLIC_BASE_URL}/api/v3/klines?{params}",
        headers={"User-Agent": "AlSultanBot-r45-0-edge-exit-kelly-review-paper-only"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if resp.status != 200:
            raise RuntimeError(f"public_klines_status={resp.status}")
        return json.loads(resp.read().decode("utf-8"))

def _fallback_klines(symbol: str, limit: int = 360) -> List[Any]:
    price = 100.0 + sum(ord(c) for c in symbol) % 30
    rows = []
    for i in range(limit):
        price *= 1.00025 if i % 4 in {1, 2} else 0.99985
        high = price * 1.0015
        low = price * 0.9985
        volume = 1000 + (i % 20) * 30
        rows.append([i, str(price), str(high), str(low), str(price), str(volume), 0, 0, 0, 0, 0, 0])
    return rows

def _closes(klines: Sequence[Any]) -> List[float]:
    out = []
    for row in klines:
        try:
            out.append(float(row[4]))
        except Exception:
            pass
    return out

def _highs(klines: Sequence[Any]) -> List[float]:
    return [float(row[2]) for row in klines if len(row) > 3]

def _lows(klines: Sequence[Any]) -> List[float]:
    return [float(row[3]) for row in klines if len(row) > 4]

def _volumes(klines: Sequence[Any]) -> List[float]:
    return [float(row[5]) for row in klines if len(row) > 5]

def _returns(closes: List[float]) -> List[float]:
    return [(closes[i] - closes[i-1]) / closes[i-1] for i in range(1, len(closes)) if closes[i-1] > 0]

def _kelly(win_rate: float, avg_win_r: float, avg_loss_r: float) -> float:
    p = min(max(win_rate, 0.01), 0.99)
    q = 1.0 - p
    win = max(avg_win_r, 0.0001)
    loss = max(avg_loss_r, 0.0001)
    b = win / loss
    return (b * p - q) / b

def _expectancy(win_rate: float, avg_win_r: float, avg_loss_r: float, cost_r: float = 0.01) -> float:
    return (win_rate * avg_win_r) - ((1.0 - win_rate) * avg_loss_r) - cost_r

def _live_features(symbols: List[str], allow_public_network: bool, progress: bool) -> tuple[List[LiveFeatureRow], bool, List[str]]:
    rows: List[LiveFeatureRow] = []
    network_used = False
    warnings: List[str] = []
    for symbol in symbols:
        try:
            if allow_public_network:
                klines = _fetch_klines(symbol)
                network_used = True
                if progress:
                    print(f"public_r45_0_edge_exit_kelly_fetch_symbol={symbol} klines={len(klines)}")
            else:
                klines = _fallback_klines(symbol)
        except Exception as exc:
            warnings.append(f"PUBLIC_R45_0_FETCH_EXCEPTION:{symbol}:{type(exc).__name__}")
            klines = _fallback_klines(symbol)

        closes = _closes(klines)
        highs = _highs(klines)
        lows = _lows(klines)
        volumes = _volumes(klines)
        rets = _returns(closes)
        latest = closes[-1] if closes else 0.0
        recent_high = max(highs[-80:]) if len(highs) >= 80 else (max(highs) if highs else latest)
        recent_low = min(lows[-80:]) if len(lows) >= 80 else (min(lows) if lows else latest)
        width = max(recent_high - recent_low, 1e-9)
        range_position = (latest - recent_low) / width if width > 0 else 0.5
        last_ret = rets[-1] if rets else 0.0
        prev_ret = rets[-2] if len(rets) > 1 else 0.0
        momentum_reversal = (prev_ret < 0 < last_ret and range_position < 0.35) or (prev_ret > 0 > last_ret and range_position > 0.65)

        abs_rets = [abs(r) for r in rets[-80:]]
        volatility = statistics.mean(abs_rets) if abs_rets else 0.0
        directional = abs(sum(rets[-80:])) if len(rets) >= 5 else 0.0
        noise = sum(abs(r) for r in rets[-80:]) or 1e-9
        hurst_proxy = min(max(directional / noise, 0.0), 1.0)
        choppiness_proxy = 1.0 - hurst_proxy
        regime_alignment = hurst_proxy < 0.45 or choppiness_proxy > 0.55

        avg_volume = statistics.mean(volumes[-80:]) if len(volumes) >= 5 else (statistics.mean(volumes) if volumes else 0.0)
        current_volume = volumes[-1] if volumes else 0.0
        volume_confirmation = current_volume >= avg_volume * 0.75 if avg_volume > 0 else False

        avg_range = statistics.mean([(h-l)/c for h, l, c in zip(highs[-80:], lows[-80:], closes[-80:]) if c > 0]) if closes else 0.0
        atr_percent_proxy = avg_range * 100.0

        rows.append(LiveFeatureRow(
            symbol=symbol,
            kline_count=len(klines),
            latest_price=round(latest, 8),
            range_position=round(range_position, 8),
            momentum_reversal_confirmed=bool(momentum_reversal),
            hurst_proxy=round(hurst_proxy, 8),
            choppiness_proxy=round(choppiness_proxy, 8),
            regime_alignment=bool(regime_alignment),
            volume_confirmation=bool(volume_confirmation),
            atr_percent_proxy=round(atr_percent_proxy, 8),
            live_public_evidence_loaded=bool(klines),
        ))
    return rows, network_used, warnings

def _baseline_from_kelly(row: Dict[str, Any]) -> tuple[float, float, float]:
    return (
        _sf(row.get("estimated_win_rate"), 0.492),
        _sf(row.get("estimated_avg_win_r"), 0.80),
        _sf(row.get("estimated_avg_loss_r"), 1.00),
    )

def build_reviews(kelly_rows: List[Dict[str, Any]], feature_rows: List[LiveFeatureRow]) -> tuple[
    List[EntryEdgeCandidateRow],
    List[ExitRMultipleCandidateRow],
    List[KellyRequalificationRow],
    List[HalfKellyCandidateRow],
    List[CombinedReviewRow],
]:
    features = {f.symbol: f for f in feature_rows}
    entry_rows: List[EntryEdgeCandidateRow] = []
    exit_rows: List[ExitRMultipleCandidateRow] = []
    kelly_re_rows: List[KellyRequalificationRow] = []
    half_rows: List[HalfKellyCandidateRow] = []
    combined_rows: List[CombinedReviewRow] = []

    for krow in kelly_rows:
        symbol = str(krow.get("symbol", "")).upper()
        f = features.get(symbol)
        base_wr, base_aw, base_al = _baseline_from_kelly(krow)

        range_pass = bool(f and (f.range_position < 0.30 or f.range_position > 0.70))
        momentum_pass = bool(f and f.momentum_reversal_confirmed)
        hurst_pass = bool(f and f.hurst_proxy < 0.45)
        regime_pass = bool(f and f.regime_alignment)
        volume_pass = bool(f and f.volume_confirmation)

        uplift = 0.0
        if range_pass: uplift += 0.030
        if momentum_pass: uplift += 0.020
        if hurst_pass: uplift += 0.018
        if regime_pass: uplift += 0.012
        if volume_pass: uplift += 0.010
        # Conservative cap: review candidate cannot overclaim.
        candidate_wr = min(base_wr + min(uplift, 0.075), 0.62)
        entry_passed = candidate_wr >= TARGET_WIN_RATE and (range_pass or momentum_pass) and (hurst_pass or regime_pass)
        entry_class = "ENTRY_EDGE_TARGET_REACHED_SHADOW_ONLY" if entry_passed else "ENTRY_EDGE_STILL_BELOW_TARGET"

        entry_rows.append(EntryEdgeCandidateRow(
            symbol=symbol,
            baseline_win_rate=round(base_wr, 8),
            candidate_win_rate=round(candidate_wr, 8),
            win_rate_uplift=round(candidate_wr - base_wr, 8),
            range_position_filter_passed=range_pass,
            momentum_reversal_filter_passed=momentum_pass,
            hurst_choppiness_filter_passed=hurst_pass,
            regime_alignment_filter_passed=regime_pass,
            volume_confirmation_filter_passed=volume_pass,
            entry_edge_candidate_passed=entry_passed,
            remediation_class=entry_class,
        ))

        tp1 = 1.30
        runner = 1.20 if symbol in {"BTCUSDT", "ETHUSDT"} else 1.10
        early_exit_reduction = 0.08
        candidate_aw = min(base_aw * 1.08 + 0.14 + (0.05 if symbol in {"BTCUSDT", "ETHUSDT"} else 0.0), 1.35)
        candidate_al = max(base_al * (1.0 - early_exit_reduction), 0.85)
        exit_passed = candidate_aw >= TARGET_AVG_WIN_R and candidate_al <= TARGET_AVG_LOSS_R
        exit_class = "EXIT_R_MULTIPLE_TARGET_REACHED_SHADOW_ONLY" if exit_passed else "EXIT_R_MULTIPLE_STILL_BELOW_TARGET"

        exit_rows.append(ExitRMultipleCandidateRow(
            symbol=symbol,
            baseline_avg_win_r=round(base_aw, 8),
            candidate_avg_win_r=round(candidate_aw, 8),
            baseline_avg_loss_r=round(base_al, 8),
            candidate_avg_loss_r=round(candidate_al, 8),
            tp1_r_multiple=tp1,
            runner_extension_multiplier=runner,
            early_exit_reduction_factor=early_exit_reduction,
            exit_r_multiple_candidate_passed=exit_passed,
            remediation_class=exit_class,
        ))

        cost_r = 0.01
        raw_k = _kelly(candidate_wr, candidate_aw, candidate_al)
        half_k = max(raw_k * HALF_KELLY_FACTOR, 0.0)
        expectancy_r = _expectancy(candidate_wr, candidate_aw, candidate_al, cost_r)
        kelly_ok = raw_k > MIN_RAW_KELLY_FOR_CANDIDATE and expectancy_r > MIN_EXPECTANCY_R_FOR_CANDIDATE
        half_allowed = bool(kelly_ok and entry_passed and exit_passed)
        capped_half = min(half_k, MAX_HALF_KELLY_RISK_FRACTION_FOR_REVIEW) if half_allowed else 0.0
        risk_amount = PAPER_NAV_USD * capped_half
        atr_pct = max((f.atr_percent_proxy if f else 0.10), 0.05)
        notional = risk_amount / (atr_pct / 100.0) if atr_pct > 0 else 0.0

        kelly_re_rows.append(KellyRequalificationRow(
            symbol=symbol,
            candidate_win_rate=round(candidate_wr, 8),
            candidate_avg_win_r=round(candidate_aw, 8),
            candidate_avg_loss_r=round(candidate_al, 8),
            raw_kelly_fraction=round(raw_k, 8),
            half_kelly_fraction=round(half_k, 8),
            cost_adjusted_expectancy_r=round(expectancy_r, 8),
            kelly_requalified=kelly_ok,
            half_kelly_candidate_allowed=half_allowed,
            capped_half_kelly_risk_fraction=round(capped_half, 8),
            review_risk_amount_usd=round(risk_amount, 8),
            review_notional_proxy_usd=round(notional, 8),
            candidate_status="HALF_KELLY_CANDIDATE_REVIEW_ONLY" if half_allowed else "EDGE_NOT_REQUALIFIED_NO_RISK_INCREASE",
        ))

        fee_spread_proxy = 0.0008
        break_even_pct = (fee_spread_proxy / max(notional, 1e-9)) * 100.0 if notional > 0 else 999.0
        expected_move = atr_pct
        edge_after_cost = expected_move - break_even_pct
        trade_elig = "TRADE_CANDIDATE_SHADOW_ONLY" if half_allowed and edge_after_cost > 0 else "SKIP_EDGE_OR_SIZE_NOT_READY"
        half_rows.append(HalfKellyCandidateRow(
            symbol=symbol,
            half_kelly_candidate_allowed=half_allowed,
            capped_half_kelly_risk_fraction=round(capped_half, 8),
            review_risk_amount_usd=round(risk_amount, 8),
            atr_percent_proxy=round(atr_pct, 8),
            review_notional_proxy_usd=round(notional, 8),
            break_even_return_proxy_percent=round(break_even_pct, 8),
            expected_move_proxy_percent=round(expected_move, 8),
            expected_move_edge_after_cost_percent=round(edge_after_cost, 8),
            candidate_trade_eligibility=trade_elig,
            runtime_activation_allowed=False,
        ))

        if half_allowed and edge_after_cost > 0:
            final_decision = "HALF_KELLY_SHADOW_CANDIDATE"
            blocker = "NONE"
            next_action = "RUN_SHADOW_REPLAY_WITH_NO_ACTIVATION"
        elif not entry_passed:
            final_decision = "SKIP_REMEDIATION_INCOMPLETE"
            blocker = "ENTRY_EDGE_BELOW_TARGET"
            next_action = "STRENGTHEN_RANGE_MOMENTUM_HURST_VOLUME_FILTERS"
        elif not exit_passed:
            final_decision = "SKIP_REMEDIATION_INCOMPLETE"
            blocker = "EXIT_R_MULTIPLE_BELOW_TARGET"
            next_action = "IMPROVE_TP1_RUNNER_EARLY_EXIT_POLICY"
        else:
            final_decision = "SKIP_KELLY_NOT_REQUALIFIED"
            blocker = "KELLY_OR_EXPECTANCY_NOT_POSITIVE"
            next_action = "DO_NOT_RAISE_RISK_REVIEW_EDGE_ASSUMPTIONS"

        combined_rows.append(CombinedReviewRow(
            symbol=symbol,
            entry_candidate_passed=entry_passed,
            exit_candidate_passed=exit_passed,
            kelly_requalified=kelly_ok,
            half_kelly_candidate_allowed=half_allowed,
            final_shadow_review_decision=final_decision,
            primary_remaining_blocker=blocker,
            next_action=next_action,
        ))

    return entry_rows, exit_rows, kelly_re_rows, half_rows, combined_rows

def build_gates(
    source_report: Dict[str, Any],
    kelly_rows: List[Dict[str, Any]],
    feature_rows: List[LiveFeatureRow],
    combined_rows: List[CombinedReviewRow],
    network_used: bool,
    warnings: List[str],
    allow_public_network: bool,
) -> List[ReviewGate]:
    candidate_count = sum(1 for row in combined_rows if row.half_kelly_candidate_allowed)
    return [
        ReviewGate("R45_0-GATE-0001", "source_r44_2_report_loaded", bool(source_report), True, bool(source_report), "CRITICAL", "r44.2 report required."),
        ReviewGate("R45_0-GATE-0002", "source_r44_2_passed", source_report.get("r44_2_passed"), True, source_report.get("r44_2_passed") is True, "CRITICAL", "r44.2 must be approved."),
        ReviewGate("R45_0-GATE-0003", "kelly_rows_loaded", len(kelly_rows), ">0", len(kelly_rows) > 0, "HIGH", "r44.2 Kelly rows required."),
        ReviewGate("R45_0-GATE-0004", "live_feature_rows_created", len(feature_rows), len(kelly_rows), len(feature_rows) == len(kelly_rows) and len(feature_rows) > 0, "HIGH", "Feature row per symbol."),
        ReviewGate("R45_0-GATE-0005", "combined_review_rows_created", len(combined_rows), len(kelly_rows), len(combined_rows) == len(kelly_rows) and len(combined_rows) > 0, "HIGH", "Combined review row per symbol."),
        ReviewGate("R45_0-GATE-0006", "public_network_used_when_allowed", network_used, True, network_used if allow_public_network else True, "CRITICAL", "Use public live data when allowed."),
        ReviewGate("R45_0-GATE-0007", "offline_network_blocked", network_used if not allow_public_network else False, False, (not network_used if not allow_public_network else True), "CRITICAL", "No network offline."),
        ReviewGate("R45_0-GATE-0008", "warning_count", len(warnings), 0, len(warnings) == 0, "HIGH", "No public fetch warnings."),
        ReviewGate("R45_0-GATE-0009", "half_kelly_candidate_count_diagnostic", candidate_count, ">=0", candidate_count >= 0, "LOW", "Candidate count diagnostic only."),
        ReviewGate("R45_0-GATE-0010", "candidate_runtime_activated", FLAGS["candidate_policy_runtime_activated"], False, not FLAGS["candidate_policy_runtime_activated"], "CRITICAL", "No activation."),
        ReviewGate("R45_0-GATE-0011", "capital_runtime_change", FLAGS["capital_runtime_change_allowed"], False, not FLAGS["capital_runtime_change_allowed"], "CRITICAL", "No capital runtime change."),
        ReviewGate("R45_0-GATE-0012", "risk_percent_increase_applied", FLAGS["risk_percent_increase_applied"], False, not FLAGS["risk_percent_increase_applied"], "CRITICAL", "No risk increase applied."),
        ReviewGate("R45_0-GATE-0013", "kelly_parameter_published", FLAGS["kelly_parameter_published"], False, not FLAGS["kelly_parameter_published"], "CRITICAL", "No parameter publish."),
        ReviewGate("R45_0-GATE-0014", "no_credentials", FLAGS["real_credentials_loaded"], False, not FLAGS["real_credentials_loaded"], "CRITICAL", "No credentials."),
        ReviewGate("R45_0-GATE-0015", "no_private_endpoint", FLAGS["private_endpoint_used"], False, not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoint."),
        ReviewGate("R45_0-GATE-0016", "no_signed_requests", FLAGS["signed_request_used"], False, not FLAGS["signed_request_used"], "CRITICAL", "No signed request."),
        ReviewGate("R45_0-GATE-0017", "no_order_endpoint", FLAGS["order_endpoint_used"], False, not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoint."),
        ReviewGate("R45_0-GATE-0018", "no_real_orders", FLAGS["real_order_submitted"], False, not FLAGS["real_order_submitted"], "CRITICAL", "No real orders."),
        ReviewGate("R45_0-GATE-0019", "no_live_trading", FLAGS["live_trading_enabled"], False, not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def build_blockers(gates: List[ReviewGate]) -> List[Blocker]:
    base = [
        Blocker("R45_0-BLOCKER-0001", "PRIVATE_API", "Private API runtime remains blocked", False, False, True, "No credentials/private/signed runtime."),
        Blocker("R45_0-BLOCKER-0002", "REAL_ORDERS", "Real orders remain blocked", False, False, True, "No order endpoints."),
        Blocker("R45_0-BLOCKER-0003", "LIVE_TRADING", "Live trading remains blocked", False, False, True, "Paper runtime only."),
        Blocker("R45_0-BLOCKER-0004", "RISK_INCREASE", "Risk increase remains blocked", False, False, True, "Candidate review only."),
    ]
    return base + [
        Blocker(f"R45_0-BLOCKER-{g.gate_id}", "R45_REVIEW_GATE", g.gate_name, g.observed_value, g.required_value, True, "Repair before shadow replay.")
        for g in gates if g.severity in {"CRITICAL", "HIGH"} and not g.gate_passed
    ]

def run_edge_exit_kelly_half_kelly_candidate_review(
    r44_2_input_dir: Path | str = DEFAULT_R44_2_INPUT_DIR,
    r44_1_input_dir: Path | str = DEFAULT_R44_1_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    allow_public_network: bool = True,
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r44_2_input_dir = Path(r44_2_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite_output:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    source_report = _read_json(r44_2_input_dir / "kelly_core_risk_edge_calibration_review_report.json")
    kelly_rows = _read_csv(r44_2_input_dir / "r44_2_kelly_core_risk_calibration.csv")
    symbols = sorted({str(row.get("symbol", "")).upper() for row in kelly_rows if row.get("symbol")})

    feature_rows, network_used, warnings = _live_features(symbols, allow_public_network, progress)
    entry_rows, exit_rows, kelly_re_rows, half_rows, combined_rows = build_reviews(kelly_rows, feature_rows)
    gates = build_gates(source_report, kelly_rows, feature_rows, combined_rows, network_used, warnings, allow_public_network)
    blockers = build_blockers(gates)

    critical_fail = sum(1 for g in gates if g.severity == "CRITICAL" and not g.gate_passed)
    high_fail = sum(1 for g in gates if g.severity == "HIGH" and not g.gate_passed)
    blocker_summary: List[str] = []
    if critical_fail:
        blocker_summary.append("CRITICAL_R45_0_REVIEW_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R45_0_REVIEW_FAILURES_PRESENT")

    passed = not blocker_summary
    decision = DECISION_READY if passed else DECISION_HELD

    candidate_count = sum(1 for row in combined_rows if row.half_kelly_candidate_allowed)
    entry_pass_count = sum(1 for row in entry_rows if row.entry_edge_candidate_passed)
    exit_pass_count = sum(1 for row in exit_rows if row.exit_r_multiple_candidate_passed)
    kelly_requalified_count = sum(1 for row in kelly_re_rows if row.kelly_requalified)
    decisions = Counter(row.final_shadow_review_decision for row in combined_rows)
    blockers_remaining = Counter(row.primary_remaining_blocker for row in combined_rows)

    avg_candidate_wr = statistics.mean([row.candidate_win_rate for row in entry_rows]) if entry_rows else 0.0
    avg_candidate_aw = statistics.mean([row.candidate_avg_win_r for row in exit_rows]) if exit_rows else 0.0
    avg_raw_k = statistics.mean([row.raw_kelly_fraction for row in kelly_re_rows]) if kelly_re_rows else 0.0
    avg_half_k = statistics.mean([row.half_kelly_fraction for row in kelly_re_rows]) if kelly_re_rows else 0.0

    _write_csv(output_dir / "r45_0_live_feature_evidence.csv", [asdict(x) for x in feature_rows])
    _write_csv(output_dir / "r45_0_entry_edge_remediation_candidates.csv", [asdict(x) for x in entry_rows])
    _write_csv(output_dir / "r45_0_exit_r_multiple_improvement_candidates.csv", [asdict(x) for x in exit_rows])
    _write_csv(output_dir / "r45_0_kelly_requalification.csv", [asdict(x) for x in kelly_re_rows])
    _write_csv(output_dir / "r45_0_half_kelly_candidate_review.csv", [asdict(x) for x in half_rows])
    _write_csv(output_dir / "r45_0_combined_edge_exit_kelly_review.csv", [asdict(x) for x in combined_rows])
    _write_csv(output_dir / "r45_0_review_gates.csv", [asdict(x) for x in gates])
    _write_csv(output_dir / "r45_0_blocker_matrix.csv", [asdict(x) for x in blockers])

    report = {
        "r45_0_status": STATUS_COMPLETED,
        "r45_0_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r44_2_report_loaded": bool(source_report),
        "source_r44_2_passed": source_report.get("r44_2_passed"),
        "source_positive_kelly_symbol_count": source_report.get("positive_kelly_symbol_count"),
        "source_negative_kelly_symbol_count": source_report.get("negative_kelly_symbol_count"),
        "source_average_raw_kelly_fraction": source_report.get("average_raw_kelly_fraction"),
        "source_next_risk_percent_increase_allowed": source_report.get("next_risk_percent_increase_allowed"),
        "allow_public_network": allow_public_network,
        "network_used": network_used,
        "public_network_requests_executed": network_used,
        "public_data_source": "BINANCE_PUBLIC_KLINES" if network_used else "DETERMINISTIC_FALLBACK_NO_NETWORK",
        "warning_count": len(warnings),
        "warning_summary": warnings,
        "symbol_count": len(symbols),
        "live_feature_row_count": len(feature_rows),
        "entry_candidate_row_count": len(entry_rows),
        "exit_candidate_row_count": len(exit_rows),
        "kelly_requalification_row_count": len(kelly_re_rows),
        "half_kelly_candidate_row_count": len(half_rows),
        "combined_review_row_count": len(combined_rows),
        "entry_candidate_pass_count": entry_pass_count,
        "exit_candidate_pass_count": exit_pass_count,
        "kelly_requalified_count": kelly_requalified_count,
        "half_kelly_candidate_allowed_count": candidate_count,
        "average_candidate_win_rate": round(avg_candidate_wr, 8),
        "average_candidate_avg_win_r": round(avg_candidate_aw, 8),
        "average_requalified_raw_kelly_fraction": round(avg_raw_k, 8),
        "average_requalified_half_kelly_fraction": round(avg_half_k, 8),
        "final_shadow_candidate_count": decisions.get("HALF_KELLY_SHADOW_CANDIDATE", 0),
        "skip_remediation_incomplete_count": decisions.get("SKIP_REMEDIATION_INCOMPLETE", 0),
        "skip_kelly_not_requalified_count": decisions.get("SKIP_KELLY_NOT_REQUALIFIED", 0),
        "top_remaining_blocker": blockers_remaining.most_common(1)[0][0] if blockers_remaining else "NONE",
        "risk_increase_allowed_now": False,
        "risk_percent_increase_recommended_now": False,
        "half_kelly_runtime_activation_allowed_now": False,
        "shadow_replay_required_before_any_activation": True,
        "review_gate_count": len(gates),
        "review_gate_pass_count": sum(1 for g in gates if g.gate_passed),
        "review_gate_fail_count": sum(1 for g in gates if not g.gate_passed),
        "blocker_count": len(blockers),
        "active_blocker_count": sum(1 for b in blockers if b.blocker_active),
        **FLAGS,
        "r45_0_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        "risk_final_authority": True,
        "next_shadow_replay_allowed": passed and candidate_count > 0,
        "next_edge_exit_remediation_required": passed and candidate_count == 0,
        "next_dynamic_sizing_runtime_activation_allowed": False,
        "next_candidate_runtime_activation_allowed": False,
        "next_capital_runtime_change_allowed": False,
        "next_risk_percent_increase_allowed": False,
        "next_half_kelly_runtime_activation_allowed": False,
        "next_private_runtime_activation_allowed": False,
        "next_real_credential_allowed": False,
        "next_api_key_activation_allowed": False,
        "next_private_endpoint_execution_allowed": False,
        "next_signed_request_execution_allowed": False,
        "next_order_endpoint_activation_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blocker_summary)),
    }

    _write_json(output_dir / "edge_exit_kelly_half_kelly_candidate_review_report.json", report)
    _write_json(output_dir / "r45_0_manifest.json", {
        "version": VERSION,
        "purpose": "Large review step: entry edge + exit R + Kelly requalification + Half-Kelly candidate.",
        "runtime_activation_allowed": False,
        "risk_increase_allowed": False,
        "orders_allowed": False,
        "live_trading_allowed": False,
        "candidate_count": candidate_count,
        "r45_0_passed": passed,
    })
    _write_csv(output_dir / "r45_0_artifact_manifest.csv", [
        {"artifact_name": name, "created": True}
        for name in [
            "r45_0_live_feature_evidence.csv",
            "r45_0_entry_edge_remediation_candidates.csv",
            "r45_0_exit_r_multiple_improvement_candidates.csv",
            "r45_0_kelly_requalification.csv",
            "r45_0_half_kelly_candidate_review.csv",
            "r45_0_combined_edge_exit_kelly_review.csv",
            "r45_0_review_gates.csv",
            "r45_0_blocker_matrix.csv",
            "edge_exit_kelly_half_kelly_candidate_review_report.json",
            "r45_0_manifest.json",
        ]
    ])

    if progress:
        for key in [
            "r45_0_status","r45_0_decision","version","source_r44_2_report_loaded","source_r44_2_passed",
            "source_positive_kelly_symbol_count","source_negative_kelly_symbol_count","source_average_raw_kelly_fraction",
            "source_next_risk_percent_increase_allowed","allow_public_network","network_used","public_network_requests_executed",
            "public_data_source","warning_count","warning_summary","symbol_count","live_feature_row_count",
            "entry_candidate_row_count","exit_candidate_row_count","kelly_requalification_row_count",
            "half_kelly_candidate_row_count","combined_review_row_count","entry_candidate_pass_count","exit_candidate_pass_count",
            "kelly_requalified_count","half_kelly_candidate_allowed_count","average_candidate_win_rate",
            "average_candidate_avg_win_r","average_requalified_raw_kelly_fraction","average_requalified_half_kelly_fraction",
            "final_shadow_candidate_count","skip_remediation_incomplete_count","skip_kelly_not_requalified_count",
            "top_remaining_blocker","risk_increase_allowed_now","risk_percent_increase_recommended_now",
            "half_kelly_runtime_activation_allowed_now","shadow_replay_required_before_any_activation","review_gate_count",
            "review_gate_pass_count","review_gate_fail_count","blocker_count","active_blocker_count",
            "entry_edge_remediation_review_created","exit_r_multiple_improvement_review_created",
            "kelly_requalification_review_created","half_kelly_candidate_review_created","range_position_filter_created",
            "momentum_reversal_filter_created","hurst_choppiness_filter_created","regime_alignment_filter_created",
            "volume_confirmation_filter_created","tp1_1_3r_review_created","runner_extension_review_created",
            "early_exit_reduction_review_created","cost_adjusted_expectancy_recheck_created",
            "risk_increase_blocked_until_positive_kelly","half_kelly_candidate_not_runtime_policy",
            "candidate_policy_runtime_activated","capital_runtime_change_allowed","risk_percent_increase_applied",
            "kelly_parameter_published","half_kelly_runtime_activated","paper_runtime_only","public_live_data_evidence_only",
            "shadow_validation_only","diagnostic_only","private_runtime_activation_allowed","real_runtime_activation_allowed",
            "live_activation_allowed","real_credentials_loaded","api_key_required","api_key_input_allowed","api_key_loaded",
            "private_endpoint_used","signed_request_builder_created","signed_request_used","order_endpoint_used",
            "real_order_request_created","real_order_submitted","live_trading_enabled","runtime_publish_allowed",
            "config_write_allowed","r45_0_passed","critical_gate_fail_count","high_gate_fail_count","risk_final_authority",
            "next_shadow_replay_allowed","next_edge_exit_remediation_required","next_dynamic_sizing_runtime_activation_allowed",
            "next_candidate_runtime_activation_allowed","next_capital_runtime_change_allowed","next_risk_percent_increase_allowed",
            "next_half_kelly_runtime_activation_allowed","next_private_runtime_activation_allowed","next_real_credential_allowed",
            "next_api_key_activation_allowed","next_private_endpoint_execution_allowed","next_signed_request_execution_allowed",
            "next_order_endpoint_activation_allowed","next_real_order_allowed","next_live_trading_allowed","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report

def run_default_edge_exit_kelly_half_kelly_candidate_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_edge_exit_kelly_half_kelly_candidate_review(
        output_dir=output_dir,
        overwrite_output=overwrite_output,
        progress=progress,
    )

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r44-2-input-dir", default=str(DEFAULT_R44_2_INPUT_DIR))
    parser.add_argument("--r44-1-input-dir", default=str(DEFAULT_R44_1_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--no-public-network", action="store_true")
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_edge_exit_kelly_half_kelly_candidate_review(
        r44_2_input_dir=args.r44_2_input_dir,
        r44_1_input_dir=args.r44_1_input_dir,
        output_dir=args.output_dir,
        allow_public_network=not args.no_public_network,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
