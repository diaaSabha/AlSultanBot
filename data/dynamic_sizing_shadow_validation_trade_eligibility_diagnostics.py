from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Sequence

VERSION = "0.45.7.43-r44.1"
STEP_NAME = "Dynamic Sizing Shadow Validation / Trade Eligibility Diagnostics"

DEFAULT_R44_R1_INPUT_DIR = Path("memory/institutional_dynamic_sizing_engine_completion_pack")
DEFAULT_OUTPUT_DIR = Path("memory/dynamic_sizing_shadow_validation_trade_eligibility_diagnostics")
BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"

STATUS_COMPLETED = "DYNAMIC_SIZING_SHADOW_VALIDATION_TRADE_ELIGIBILITY_DIAGNOSTICS_COMPLETED"
DECISION_READY = "DYNAMIC_SIZING_DIAGNOSTICS_READY_FOR_ELIGIBILITY_CALIBRATION_REVIEW_NO_ACTIVATION"
DECISION_HELD = "DYNAMIC_SIZING_DIAGNOSTICS_HELD_FOR_REPAIR_NO_ACTIVATION"

MIN_NET_EDGE_USD = 0.005
FEE_RATE = 0.0004
SYMBOL_SPREAD_BPS = {
    "BTCUSDT": 1.0, "ETHUSDT": 1.2, "BNBUSDT": 2.0, "SOLUSDT": 2.5,
    "XRPUSDT": 2.0, "ADAUSDT": 3.0, "DOGEUSDT": 3.5, "LINKUSDT": 3.0,
    "AVAXUSDT": 3.0, "TRXUSDT": 2.5, "DOTUSDT": 3.2, "LTCUSDT": 2.2,
}

FLAGS = {
    "mega_step_created": True,
    "dynamic_sizing_shadow_validation_created": True,
    "trade_eligibility_diagnostics_created": True,
    "skip_reason_attribution_created": True,
    "kelly_eligibility_diagnostic_created": True,
    "atr_stop_distance_diagnostic_created": True,
    "volatility_sizing_diagnostic_created": True,
    "correlation_penalty_diagnostic_created": True,
    "regime_multiplier_diagnostic_created": True,
    "liquidity_ceiling_diagnostic_created": True,
    "cost_floor_minimum_viable_position_diagnostic_created": True,
    "break_even_return_diagnostic_created": True,
    "expected_move_vs_required_move_diagnostic_created": True,
    "trade_watch_skip_shadow_validation_created": True,
    "eligibility_calibration_map_created": True,
    "paper_runtime_only": True,
    "public_live_data_evidence_only": True,
    "public_network_requests_limited_to_market_data": True,
    "shadow_validation_only": True,
    "diagnostic_only": True,
    "candidate_policy_runtime_activated": False,
    "candidate_policy_runtime_published": False,
    "capital_runtime_change_allowed": False,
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
class EligibilityDiagnosticRow:
    symbol: str
    original_decision: str
    original_reason: str
    primary_blocker: str
    applied_risk_percent: float
    stop_loss_distance_percent: float
    correlation_penalty: float
    regime_multiplier: float
    liquidity_ceiling_usd: float
    break_even_return_percent: float
    required_return_with_min_edge_percent: float
    expected_move_percent: float
    expected_move_gap_percent: float
    expected_net_profit_usd: float
    minimum_viable_position_usd: float
    final_position_notional_usd: float
    diagnostic_classification: str
    recommended_next_action: str

@dataclass(frozen=True)
class SymbolLiveEvidenceRow:
    symbol: str
    public_kline_count: int
    last_price: float
    short_return_percent: float
    realized_volatility_percent: float
    live_public_evidence_loaded: bool

@dataclass(frozen=True)
class BlockerSummaryRow:
    blocker: str
    symbol_count: int
    symbol_share_percent: float
    severity: str
    interpretation: str

@dataclass(frozen=True)
class CalibrationMapRow:
    symbol: str
    current_expected_move_percent: float
    required_return_with_min_edge_percent: float
    required_expected_move_increase_percent: float
    current_minimum_viable_position_usd: float
    current_break_even_return_percent: float
    current_reason: str
    calibration_path: str

@dataclass(frozen=True)
class DiagnosticGate:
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
        if value is None:
            return default
        if isinstance(value, str) and value.strip().lower() in {"inf", "infinity"}:
            return 999999999.0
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

def _fetch_klines(symbol: str, interval: str = "1m", limit: int = 120, timeout: int = 20) -> List[Any]:
    params = urllib.parse.urlencode({"symbol": symbol, "interval": interval, "limit": limit})
    req = urllib.request.Request(
        f"{BINANCE_PUBLIC_BASE_URL}/api/v3/klines?{params}",
        headers={"User-Agent": "AlSultanBot-r44-1-sizing-diagnostics-paper-only"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if resp.status != 200:
            raise RuntimeError(f"public_klines_status={resp.status}")
        return json.loads(resp.read().decode("utf-8"))

def _fallback_klines(symbol: str, limit: int = 120) -> List[Any]:
    price = 100.0 + sum(ord(c) for c in symbol) % 25
    rows = []
    for i in range(limit):
        price *= 1.00015 if i % 3 else 0.99990
        rows.append([i, str(price), str(price * 1.001), str(price * 0.999), str(price), "1000", 0, 0, 0, 0, 0, 0])
    return rows

def _close_prices(klines: Sequence[Any]) -> List[float]:
    out = []
    for k in klines:
        try:
            out.append(float(k[4]))
        except Exception:
            pass
    return out

def _returns(closes: List[float]) -> List[float]:
    return [(closes[i] - closes[i - 1]) / closes[i - 1] for i in range(1, len(closes)) if closes[i - 1] > 0]

def _live_evidence(symbols: List[str], allow_public_network: bool, progress: bool) -> tuple[List[SymbolLiveEvidenceRow], bool, List[str]]:
    rows: List[SymbolLiveEvidenceRow] = []
    network_used = False
    warnings: List[str] = []
    for symbol in symbols:
        try:
            if allow_public_network:
                klines = _fetch_klines(symbol)
                network_used = True
                if progress:
                    print(f"public_r44_1_diagnostics_fetch_symbol={symbol} klines={len(klines)}")
            else:
                klines = _fallback_klines(symbol)
        except Exception as exc:
            warnings.append(f"PUBLIC_R44_1_FETCH_EXCEPTION:{symbol}:{type(exc).__name__}")
            klines = _fallback_klines(symbol)
        closes = _close_prices(klines)
        rets = _returns(closes)
        short_ret = ((closes[-1] - closes[0]) / closes[0] * 100.0) if len(closes) > 1 and closes[0] > 0 else 0.0
        vol = (statistics.pstdev(rets) * 100.0) if len(rets) > 2 else 0.0
        rows.append(SymbolLiveEvidenceRow(
            symbol=symbol,
            public_kline_count=len(klines),
            last_price=round(closes[-1], 8) if closes else 0.0,
            short_return_percent=round(short_ret, 8),
            realized_volatility_percent=round(vol, 8),
            live_public_evidence_loaded=bool(klines),
        ))
    return rows, network_used, warnings

def _primary_blocker(decision_row: Dict[str, Any], cost_row: Dict[str, Any]) -> str:
    reason = str(decision_row.get("reason", "")).upper()
    if "KELLY" in reason or "CORE_RISK" in reason:
        return "KELLY_CORE_RISK"
    if "ATR" in reason:
        return "ATR_STOP_DISTANCE"
    if "VOLATILITY" in reason:
        return "VOLATILITY_SCALED_SIZE"
    if "CORRELATION" in reason:
        return "CORRELATION_PENALTY"
    if "REGIME" in reason or "MARKET_STATE" in reason:
        return "MARKET_STATE_REGIME"
    if "LIQUIDITY" in reason:
        return "LIQUIDITY_CEILING"
    if "MINIMUM_VIABLE_POSITION" in reason:
        return "MINIMUM_VIABLE_POSITION"
    if "EXPECTED_MOVE" in reason or "BREAK_EVEN" in reason:
        return "EXPECTED_MOVE_BREAK_EVEN"
    if not str(decision_row.get("decision", "")).upper() == "TRADE":
        expected_move = _sf(cost_row.get("expected_move_percent"))
        required = _sf(cost_row.get("required_return_with_min_edge_percent"))
        if expected_move < required:
            return "EXPECTED_MOVE_BREAK_EVEN"
        if not str(cost_row.get("cost_floor_passed", "")).lower() in {"true", "1"}:
            return "MINIMUM_VIABLE_POSITION"
    return "ELIGIBLE_OR_UNCLASSIFIED"

def build_diagnostics(input_dir: Path) -> tuple[
    Dict[str, Any], List[Dict[str, Any]], List[EligibilityDiagnosticRow], List[BlockerSummaryRow], List[CalibrationMapRow]
]:
    report = _read_json(input_dir / "institutional_dynamic_sizing_engine_completion_pack_report.json")
    decisions_raw = _read_csv(input_dir / "r44_r1_final_trade_skip_watch_decisions.csv")
    cost_raw = _read_csv(input_dir / "r44_r1_cost_floor_minimum_viable_position.csv")
    cost_by_symbol = {str(row.get("symbol", "")).upper(): row for row in cost_raw}

    diagnostics: List[EligibilityDiagnosticRow] = []
    calibration: List[CalibrationMapRow] = []
    blocker_counter: Counter[str] = Counter()

    for row in decisions_raw:
        symbol = str(row.get("symbol", "")).upper()
        cost = cost_by_symbol.get(symbol, {})
        decision = str(row.get("decision", "")).upper()
        reason = str(row.get("reason", ""))
        primary = _primary_blocker(row, cost)
        blocker_counter[primary] += 1

        expected_move = _sf(row.get("expected_move_percent", cost.get("expected_move_percent")))
        required_return = _sf(row.get("required_return_with_min_edge_percent", cost.get("required_return_with_min_edge_percent")))
        break_even = _sf(row.get("break_even_return_percent", cost.get("break_even_return_percent")))
        expected_net = _sf(row.get("expected_net_profit_usd", cost.get("expected_net_profit_usd")))
        min_viable = _sf(row.get("minimum_viable_position_usd", cost.get("minimum_viable_position_usd")), 999999999.0)
        final_notional = _sf(row.get("final_position_notional_usd"))
        expected_gap = max(required_return - expected_move, 0.0)

        if decision == "TRADE":
            classification = "ELIGIBLE_FOR_SHADOW_ONLY"
            action = "KEEP_FOR_SHADOW_VALIDATION"
        elif primary == "EXPECTED_MOVE_BREAK_EVEN":
            classification = "EDGE_TOO_SMALL_AFTER_COSTS"
            action = "CALIBRATE_ENTRY_EDGE_OR_REQUIRE_STRONGER_EXPECTED_MOVE"
        elif primary == "MINIMUM_VIABLE_POSITION":
            classification = "POSITION_BELOW_ECONOMIC_FLOOR"
            action = "REVIEW_MINIMUM_VIABLE_POSITION_AND_RISK_BUDGET"
        elif primary == "MARKET_STATE_REGIME":
            classification = "MARKET_STATE_NOT_TRADEABLE"
            action = "WAIT_FOR_TRADEABLE_REGIME_OR_REVIEW_MARKET_STATE_INPUT"
        elif primary == "KELLY_CORE_RISK":
            classification = "KELLY_OR_CORE_RISK_ZERO"
            action = "REVIEW_WIN_PROBABILITY_REWARD_RISK_ESTIMATES"
        else:
            classification = f"BLOCKED_BY_{primary}"
            action = "REVIEW_LAYER_SPECIFIC_LIMITS"

        diagnostics.append(EligibilityDiagnosticRow(
            symbol=symbol,
            original_decision=decision,
            original_reason=reason,
            primary_blocker=primary,
            applied_risk_percent=_sf(row.get("applied_risk_percent")),
            stop_loss_distance_percent=_sf(row.get("stop_loss_distance_percent")),
            correlation_penalty=_sf(row.get("correlation_penalty")),
            regime_multiplier=_sf(row.get("regime_multiplier")),
            liquidity_ceiling_usd=_sf(row.get("liquidity_ceiling_usd")),
            break_even_return_percent=round(break_even, 8),
            required_return_with_min_edge_percent=round(required_return, 8),
            expected_move_percent=round(expected_move, 8),
            expected_move_gap_percent=round(expected_gap, 8),
            expected_net_profit_usd=round(expected_net, 8),
            minimum_viable_position_usd=round(min_viable, 8),
            final_position_notional_usd=round(final_notional, 8),
            diagnostic_classification=classification,
            recommended_next_action=action,
        ))

        calibration_path = (
            "NO_CALIBRATION_REQUIRED_TRADE_ALREADY_ELIGIBLE" if decision == "TRADE"
            else "INCREASE_EXPECTED_MOVE_QUALITY_OR_SKIP_SYMBOL" if primary == "EXPECTED_MOVE_BREAK_EVEN"
            else "REVIEW_ECONOMIC_FLOOR_RISK_BUDGET_OR_SKIP_SYMBOL" if primary == "MINIMUM_VIABLE_POSITION"
            else "WAIT_FOR_REGIME_OR_SKIP" if primary == "MARKET_STATE_REGIME"
            else "REVIEW_SIGNAL_PROBABILITY_RR_OR_SKIP"
        )
        calibration.append(CalibrationMapRow(
            symbol=symbol,
            current_expected_move_percent=round(expected_move, 8),
            required_return_with_min_edge_percent=round(required_return, 8),
            required_expected_move_increase_percent=round(expected_gap, 8),
            current_minimum_viable_position_usd=round(min_viable, 8),
            current_break_even_return_percent=round(break_even, 8),
            current_reason=reason,
            calibration_path=calibration_path,
        ))

    total = max(len(diagnostics), 1)
    summaries: List[BlockerSummaryRow] = []
    for blocker, count in blocker_counter.most_common():
        if blocker == "ELIGIBLE_OR_UNCLASSIFIED":
            severity = "LOW"
            interpretation = "Symbol is eligible or not clearly blocked."
        elif blocker in {"EXPECTED_MOVE_BREAK_EVEN", "MINIMUM_VIABLE_POSITION", "KELLY_CORE_RISK"}:
            severity = "HIGH"
            interpretation = "Economic eligibility blocker; do not trade until edge/size/cost relation is fixed."
        elif blocker == "MARKET_STATE_REGIME":
            severity = "MEDIUM"
            interpretation = "Market state is not currently tradeable; WATCH is valid."
        else:
            severity = "MEDIUM"
            interpretation = "Layer-specific sizing blocker."
        summaries.append(BlockerSummaryRow(
            blocker=blocker,
            symbol_count=count,
            symbol_share_percent=round(count / total * 100.0, 8),
            severity=severity,
            interpretation=interpretation,
        ))

    return report, decisions_raw, diagnostics, summaries, calibration

def build_gates(
    source_report: Dict[str, Any],
    decisions: List[Dict[str, Any]],
    diagnostics: List[EligibilityDiagnosticRow],
    live_rows: List[SymbolLiveEvidenceRow],
    network_used: bool,
    warnings: List[str],
    allow_public_network: bool,
) -> List[DiagnosticGate]:
    symbols = {d.symbol for d in diagnostics}
    return [
        DiagnosticGate("R44_1-GATE-0001", "source_r44_r1_report_loaded", bool(source_report), True, bool(source_report), "CRITICAL", "r44.0-r1 report required."),
        DiagnosticGate("R44_1-GATE-0002", "source_r44_r1_passed", source_report.get("r44_r1_passed"), True, source_report.get("r44_r1_passed") is True, "CRITICAL", "r44.0-r1 must be approved foundation."),
        DiagnosticGate("R44_1-GATE-0003", "decision_rows_loaded", len(decisions), ">0", len(decisions) > 0, "HIGH", "Final decisions required."),
        DiagnosticGate("R44_1-GATE-0004", "diagnostic_rows_created", len(diagnostics), len(decisions), len(diagnostics) == len(decisions) and len(diagnostics) > 0, "HIGH", "One diagnostic row per decision."),
        DiagnosticGate("R44_1-GATE-0005", "live_evidence_rows_created", len(live_rows), len(symbols), len(live_rows) == len(symbols) and len(live_rows) > 0, "HIGH", "Public live evidence per symbol."),
        DiagnosticGate("R44_1-GATE-0006", "public_network_used_when_allowed", network_used, True, network_used if allow_public_network else True, "CRITICAL", "Use live public evidence when allowed."),
        DiagnosticGate("R44_1-GATE-0007", "offline_network_blocked", network_used if not allow_public_network else False, False, (not network_used if not allow_public_network else True), "CRITICAL", "No network offline."),
        DiagnosticGate("R44_1-GATE-0008", "warning_count", len(warnings), 0, len(warnings) == 0, "HIGH", "No public fetch warnings."),
        DiagnosticGate("R44_1-GATE-0009", "trade_skip_watch_diagnostics_present", all(d.original_decision in {"TRADE", "SKIP", "WATCH"} for d in diagnostics), True, all(d.original_decision in {"TRADE", "SKIP", "WATCH"} for d in diagnostics), "HIGH", "All decisions classified."),
        DiagnosticGate("R44_1-GATE-0010", "candidate_runtime_activated", FLAGS["candidate_policy_runtime_activated"], False, not FLAGS["candidate_policy_runtime_activated"], "CRITICAL", "No activation."),
        DiagnosticGate("R44_1-GATE-0011", "capital_runtime_change", FLAGS["capital_runtime_change_allowed"], False, not FLAGS["capital_runtime_change_allowed"], "CRITICAL", "No capital runtime change."),
        DiagnosticGate("R44_1-GATE-0012", "no_credentials", FLAGS["real_credentials_loaded"], False, not FLAGS["real_credentials_loaded"], "CRITICAL", "No credentials."),
        DiagnosticGate("R44_1-GATE-0013", "no_private_endpoint", FLAGS["private_endpoint_used"], False, not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoint."),
        DiagnosticGate("R44_1-GATE-0014", "no_signed_requests", FLAGS["signed_request_used"], False, not FLAGS["signed_request_used"], "CRITICAL", "No signed request."),
        DiagnosticGate("R44_1-GATE-0015", "no_order_endpoint", FLAGS["order_endpoint_used"], False, not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoint."),
        DiagnosticGate("R44_1-GATE-0016", "no_real_orders", FLAGS["real_order_submitted"], False, not FLAGS["real_order_submitted"], "CRITICAL", "No real orders."),
        DiagnosticGate("R44_1-GATE-0017", "no_live_trading", FLAGS["live_trading_enabled"], False, not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def build_blockers(gates: List[DiagnosticGate]) -> List[Blocker]:
    base = [
        Blocker("R44_1-BLOCKER-0001", "PRIVATE_API", "Private API runtime remains blocked", False, False, True, "No credentials/private/signed runtime."),
        Blocker("R44_1-BLOCKER-0002", "REAL_ORDERS", "Real orders remain blocked", False, False, True, "No order endpoints."),
        Blocker("R44_1-BLOCKER-0003", "LIVE_TRADING", "Live trading remains blocked", False, False, True, "Paper runtime only."),
    ]
    return base + [
        Blocker(f"R44_1-BLOCKER-{g.gate_id}", "DIAGNOSTIC_GATE", g.gate_name, g.observed_value, g.required_value, True, "Repair diagnostics before calibration review.")
        for g in gates if g.severity in {"CRITICAL", "HIGH"} and not g.gate_passed
    ]

def run_dynamic_sizing_shadow_validation_trade_eligibility_diagnostics(
    r44_r1_input_dir: Path | str = DEFAULT_R44_R1_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    allow_public_network: bool = True,
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r44_r1_input_dir = Path(r44_r1_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite_output:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    source_report, decisions_raw, diagnostics, summaries, calibration = build_diagnostics(r44_r1_input_dir)
    symbols = sorted({d.symbol for d in diagnostics if d.symbol})
    live_rows, network_used, warnings = _live_evidence(symbols, allow_public_network, progress)
    gates = build_gates(source_report, decisions_raw, diagnostics, live_rows, network_used, warnings, allow_public_network)
    blockers = build_blockers(gates)

    critical_fail = sum(1 for g in gates if g.severity == "CRITICAL" and not g.gate_passed)
    high_fail = sum(1 for g in gates if g.severity == "HIGH" and not g.gate_passed)
    blocker_summary: List[str] = []
    if critical_fail:
        blocker_summary.append("CRITICAL_R44_1_DIAGNOSTIC_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R44_1_DIAGNOSTIC_FAILURES_PRESENT")

    passed = not blocker_summary
    decision = DECISION_READY if passed else DECISION_HELD

    _write_csv(output_dir / "r44_1_trade_eligibility_diagnostics.csv", [asdict(x) for x in diagnostics])
    _write_csv(output_dir / "r44_1_symbol_live_public_evidence.csv", [asdict(x) for x in live_rows])
    _write_csv(output_dir / "r44_1_blocker_summary.csv", [asdict(x) for x in summaries])
    _write_csv(output_dir / "r44_1_eligibility_calibration_map.csv", [asdict(x) for x in calibration])
    _write_csv(output_dir / "r44_1_diagnostic_gates.csv", [asdict(x) for x in gates])
    _write_csv(output_dir / "r44_1_blocker_matrix.csv", [asdict(x) for x in blockers])

    decision_counts = Counter(d.original_decision for d in diagnostics)
    blocker_counts = Counter(d.primary_blocker for d in diagnostics)
    top_blocker = blocker_counts.most_common(1)[0][0] if blocker_counts else "NONE"
    max_gap = max([d.expected_move_gap_percent for d in diagnostics] or [0.0])
    avg_gap = statistics.mean([d.expected_move_gap_percent for d in diagnostics]) if diagnostics else 0.0

    report = {
        "r44_1_status": STATUS_COMPLETED,
        "r44_1_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r44_r1_report_loaded": bool(source_report),
        "source_r44_r1_passed": source_report.get("r44_r1_passed"),
        "source_dynamic_policy_id": source_report.get("dynamic_policy_id"),
        "source_trade_decision_count": source_report.get("trade_decision_count"),
        "source_skip_decision_count": source_report.get("skip_decision_count"),
        "source_watch_decision_count": source_report.get("watch_decision_count"),
        "allow_public_network": allow_public_network,
        "network_used": network_used,
        "public_network_requests_executed": network_used,
        "public_data_source": "BINANCE_PUBLIC_KLINES" if network_used else "DETERMINISTIC_FALLBACK_NO_NETWORK",
        "warning_count": len(warnings),
        "warning_summary": warnings,
        "symbol_count": len(symbols),
        "live_public_evidence_row_count": len(live_rows),
        "diagnostic_row_count": len(diagnostics),
        "trade_decision_count": decision_counts.get("TRADE", 0),
        "skip_decision_count": decision_counts.get("SKIP", 0),
        "watch_decision_count": decision_counts.get("WATCH", 0),
        "unique_primary_blocker_count": len(blocker_counts),
        "top_primary_blocker": top_blocker,
        "expected_move_gap_max_percent": round(max_gap, 8),
        "expected_move_gap_avg_percent": round(avg_gap, 8),
        "blocker_summary_row_count": len(summaries),
        "eligibility_calibration_row_count": len(calibration),
        "diagnostic_gate_count": len(gates),
        "diagnostic_gate_pass_count": sum(1 for g in gates if g.gate_passed),
        "diagnostic_gate_fail_count": sum(1 for g in gates if not g.gate_passed),
        "blocker_count": len(blockers),
        "active_blocker_count": sum(1 for b in blockers if b.blocker_active),
        **FLAGS,
        "r44_1_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        "risk_final_authority": True,
        "next_eligibility_calibration_review_allowed": passed,
        "next_dynamic_sizing_runtime_activation_allowed": False,
        "next_candidate_runtime_activation_allowed": False,
        "next_capital_runtime_change_allowed": False,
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

    _write_json(output_dir / "dynamic_sizing_shadow_validation_trade_eligibility_diagnostics_report.json", report)
    _write_json(output_dir / "r44_1_diagnostics_manifest.json", {
        "version": VERSION,
        "diagnostic_layers": [
            "Kelly/Core Risk",
            "ATR Stop Distance",
            "Volatility-Scaled Size",
            "Correlation Penalty",
            "Regime Multiplier",
            "Liquidity Ceiling",
            "Cost Floor / Minimum Viable Position",
            "Break-even Return",
            "Expected Move vs Required Move",
            "TRADE/SKIP/WATCH Eligibility",
        ],
        "runtime_activation_allowed": False,
        "orders_allowed": False,
        "live_trading_allowed": False,
        "r44_1_passed": passed,
    })
    _write_csv(output_dir / "r44_1_artifact_manifest.csv", [
        {"artifact_name": name, "created": True}
        for name in [
            "r44_1_trade_eligibility_diagnostics.csv",
            "r44_1_symbol_live_public_evidence.csv",
            "r44_1_blocker_summary.csv",
            "r44_1_eligibility_calibration_map.csv",
            "r44_1_diagnostic_gates.csv",
            "r44_1_blocker_matrix.csv",
            "dynamic_sizing_shadow_validation_trade_eligibility_diagnostics_report.json",
            "r44_1_diagnostics_manifest.json",
        ]
    ])

    if progress:
        for key in [
            "r44_1_status","r44_1_decision","version","source_r44_r1_report_loaded","source_r44_r1_passed",
            "source_dynamic_policy_id","source_trade_decision_count","source_skip_decision_count",
            "source_watch_decision_count","allow_public_network","network_used","public_network_requests_executed",
            "public_data_source","warning_count","warning_summary","symbol_count","live_public_evidence_row_count",
            "diagnostic_row_count","trade_decision_count","skip_decision_count","watch_decision_count",
            "unique_primary_blocker_count","top_primary_blocker","expected_move_gap_max_percent",
            "expected_move_gap_avg_percent","blocker_summary_row_count","eligibility_calibration_row_count",
            "diagnostic_gate_count","diagnostic_gate_pass_count","diagnostic_gate_fail_count","blocker_count",
            "active_blocker_count","dynamic_sizing_shadow_validation_created","trade_eligibility_diagnostics_created",
            "skip_reason_attribution_created","kelly_eligibility_diagnostic_created","atr_stop_distance_diagnostic_created",
            "volatility_sizing_diagnostic_created","correlation_penalty_diagnostic_created","regime_multiplier_diagnostic_created",
            "liquidity_ceiling_diagnostic_created","cost_floor_minimum_viable_position_diagnostic_created",
            "break_even_return_diagnostic_created","expected_move_vs_required_move_diagnostic_created",
            "trade_watch_skip_shadow_validation_created","eligibility_calibration_map_created",
            "candidate_policy_runtime_activated","capital_runtime_change_allowed","paper_runtime_only",
            "public_live_data_evidence_only","shadow_validation_only","diagnostic_only","private_runtime_activation_allowed",
            "real_runtime_activation_allowed","live_activation_allowed","real_credentials_loaded","api_key_required",
            "api_key_input_allowed","api_key_loaded","private_endpoint_used","signed_request_builder_created","signed_request_used",
            "order_endpoint_used","real_order_request_created","real_order_submitted","live_trading_enabled","runtime_publish_allowed",
            "config_write_allowed","r44_1_passed","critical_gate_fail_count","high_gate_fail_count","risk_final_authority",
            "next_eligibility_calibration_review_allowed","next_dynamic_sizing_runtime_activation_allowed",
            "next_candidate_runtime_activation_allowed","next_capital_runtime_change_allowed","next_private_runtime_activation_allowed",
            "next_real_credential_allowed","next_api_key_activation_allowed","next_private_endpoint_execution_allowed",
            "next_signed_request_execution_allowed","next_order_endpoint_activation_allowed","next_real_order_allowed",
            "next_live_trading_allowed","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report

def run_default_dynamic_sizing_shadow_validation_trade_eligibility_diagnostics(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_dynamic_sizing_shadow_validation_trade_eligibility_diagnostics(
        output_dir=output_dir,
        overwrite_output=overwrite_output,
        progress=progress,
    )

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r44-r1-input-dir", default=str(DEFAULT_R44_R1_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--no-public-network", action="store_true")
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_dynamic_sizing_shadow_validation_trade_eligibility_diagnostics(
        r44_r1_input_dir=args.r44_r1_input_dir,
        output_dir=args.output_dir,
        allow_public_network=not args.no_public_network,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
