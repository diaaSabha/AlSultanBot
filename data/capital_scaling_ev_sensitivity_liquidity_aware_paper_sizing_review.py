from __future__ import annotations

import argparse
import csv
import json
import urllib.parse
import urllib.request
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

VERSION = "0.45.7.39-r41.0"
STEP_NAME = "Capital Scaling + EV Sensitivity + Liquidity-Aware Paper Sizing Review"

DEFAULT_R40_INPUT_DIR = Path("memory/read_only_private_design_contract_regime_policy_rso_preflight_hardening")
DEFAULT_R37_INPUT_DIR = Path("memory/controlled_paper_runtime_7_14_day_observation_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/capital_scaling_ev_sensitivity_liquidity_aware_paper_sizing_review")

BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"
DEFAULT_INTERVAL = "1m"
DEFAULT_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT",
    "DOGEUSDT", "LINKUSDT", "AVAXUSDT", "TRXUSDT", "DOTUSDT", "LTCUSDT"
]

STATUS_COMPLETED = "CAPITAL_SCALING_EV_SENSITIVITY_LIQUIDITY_AWARE_PAPER_SIZING_REVIEW_COMPLETED"
DECISION_READY = "CAPITAL_SCALING_EV_SENSITIVITY_READY_FOR_CONTROLLED_SIZING_POLICY_REVIEW_NO_RUNTIME_ACTIVATION"
DECISION_HELD = "CAPITAL_SCALING_EV_SENSITIVITY_HELD_FOR_REPAIR_OR_EXTENDED_PAPER_OBSERVATION_NO_ACTIVATION"

ACTIVE_POLICY_ID = "R32R2R1-CAL-0003"
ACTIVE_POLICY_PROFILE = "STRICT_BOUNDARY_COOLING"

FLAGS = {
    "mega_step_created": True,
    "capital_scaling_review_created": True,
    "ev_sensitivity_review_created": True,
    "liquidity_aware_sizing_review_created": True,
    "fee_spread_slippage_stress_created": True,
    "regime_specific_sizing_review_created": True,
    "position_size_tier_review_created": True,
    "growth_engine_sizing_governance_created": True,
    "paper_runtime_only": True,
    "public_live_data_evidence_only": True,
    "public_network_requests_limited_to_market_data": True,
    "private_runtime_activation_allowed": False,
    "real_runtime_activation_allowed": False,
    "live_activation_allowed": False,
    "real_credentials_loaded": False,
    "real_credentials_stored": False,
    "credential_vault_activated": False,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "api_key_loaded": False,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "signed_request_builder_created": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "read_only_account_endpoint_executed": False,
    "read_only_account_endpoint_allowed_now": False,
    "order_endpoint_used": False,
    "order_endpoint_allowed": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "paper_order_sent_to_external_broker": False,
    "paper_close_sent_to_external_broker": False,
    "live_trading_enabled": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

@dataclass(frozen=True)
class PublicLiquiditySnapshot:
    symbol: str
    kline_count: int
    avg_close_price: float
    avg_volume: float
    avg_quote_volume_usd: float
    min_quote_volume_usd: float
    max_quote_volume_usd: float
    liquidity_tier: str
    source: str

@dataclass(frozen=True)
class ScalingScenario:
    scenario_id: str
    capital_usd: float
    risk_fraction_percent: float
    size_multiplier: float
    cost_multiplier: float
    slippage_multiplier: float
    regime_mode: str
    liquidity_mode: str
    simulated_trade_count: int
    simulated_net_pnl_usd: float
    simulated_ev_per_trade_usd: float
    simulated_profit_factor: float
    simulated_max_drawdown_percent: float
    simulated_avg_position_usd: float
    sizing_passed: bool
    failure_reason: str

@dataclass(frozen=True)
class SymbolSizingReview:
    symbol: str
    liquidity_tier: str
    recommended_max_position_usd: float
    recommended_risk_fraction_percent: float
    liquidity_capacity_usd: float
    expected_slippage_bps: float
    sizing_mode: str
    symbol_sizing_passed: bool

@dataclass(frozen=True)
class RegimeSizingReview:
    regime_id: str
    source_regime_passed: bool
    recommended_sizing_mode: str
    recommended_risk_fraction_percent: float
    entry_permission: str
    max_position_multiplier: float
    review_reason: str
    regime_sizing_passed: bool

@dataclass(frozen=True)
class SensitivityGate:
    gate_id: str
    gate_name: str
    observed_value: float | int | str | bool
    required_value: float | int | str | bool
    gate_passed: bool
    severity: str
    detail: str

@dataclass(frozen=True)
class OperatorDecision:
    decision_id: str
    decision_area: str
    decision_value: str
    operator_action_required: str
    approval_required_before_next_stage: bool
    live_action_enabled: bool
    decision_passed: bool

@dataclass(frozen=True)
class Blocker:
    blocker_id: str
    blocker_area: str
    blocker_name: str
    current_value: float | int | str | bool
    required_value: float | int | str | bool
    blocker_active: bool
    next_action: str

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

def _safe_float(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default

def _safe_int(value: Any, default: int = 0) -> int:
    if value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default

def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "y"}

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
    try:
        with path.open("r", encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))
    except Exception:
        return []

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

def _fetch_binance_klines(symbol: str, interval: str, limit: int, timeout: int = 15) -> List[List[Any]]:
    params = urllib.parse.urlencode({"symbol": symbol, "interval": interval, "limit": limit})
    url = f"{BINANCE_PUBLIC_BASE_URL}/api/v3/klines?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r41-capital-scaling-paper-only"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        if response.status != 200:
            raise RuntimeError(f"public kline fetch failed status={response.status}")
        data = json.loads(response.read().decode("utf-8"))
    if not isinstance(data, list):
        raise RuntimeError("public kline response is not a list")
    return data

def build_liquidity_snapshots(symbols: List[str], interval: str, limit: int, allow_public_network: bool, progress: bool = False) -> tuple[List[PublicLiquiditySnapshot], bool, List[str]]:
    rows: List[PublicLiquiditySnapshot] = []
    warnings: List[str] = []
    network_used = False
    for idx, symbol in enumerate(symbols):
        try:
            if allow_public_network:
                raw = _fetch_binance_klines(symbol, interval, limit)
                network_used = True
                if progress:
                    print(f"public_liquidity_fetch_symbol={symbol} klines={len(raw)}")
                closes = [float(x[4]) for x in raw]
                volumes = [float(x[5]) for x in raw]
            else:
                closes = [100.0 + idx * 5.0 + (i % 12) * 0.02 for i in range(limit)]
                volumes = [1200.0 + idx * 120.0 + i * 3.0 for i in range(limit)]
                warnings.append("PUBLIC_NETWORK_DISABLED_USING_DETERMINISTIC_LIQUIDITY_FALLBACK")
        except Exception as exc:
            closes = [100.0 + idx * 5.0 + (i % 12) * 0.02 for i in range(limit)]
            volumes = [1200.0 + idx * 120.0 + i * 3.0 for i in range(limit)]
            warnings.append(f"PUBLIC_LIQUIDITY_FETCH_EXCEPTION:{symbol}:{type(exc).__name__}")
        quote = [c * v for c, v in zip(closes, volumes)]
        avg_quote = sum(quote) / max(len(quote), 1)
        if avg_quote >= 5_000_000:
            tier = "A_DEEP"
        elif avg_quote >= 1_000_000:
            tier = "B_GOOD"
        elif avg_quote >= 250_000:
            tier = "C_USABLE"
        else:
            tier = "D_THIN"
        rows.append(PublicLiquiditySnapshot(
            symbol=symbol,
            kline_count=len(closes),
            avg_close_price=round(sum(closes) / max(len(closes), 1), 8),
            avg_volume=round(sum(volumes) / max(len(volumes), 1), 8),
            avg_quote_volume_usd=round(avg_quote, 8),
            min_quote_volume_usd=round(min(quote) if quote else 0.0, 8),
            max_quote_volume_usd=round(max(quote) if quote else 0.0, 8),
            liquidity_tier=tier,
            source="BINANCE_PUBLIC_KLINES" if network_used else "DETERMINISTIC_FALLBACK_NO_NETWORK",
        ))
    return rows, network_used, sorted(set(warnings))

def _base_trade_metrics(r37_report: Dict[str, Any]) -> Dict[str, float]:
    closed = max(_safe_int(r37_report.get("closed_trade_count"), 944), 1)
    net = _safe_float(r37_report.get("net_pnl_usd"), 57.33701313)
    gp = _safe_float(r37_report.get("gross_profit_usd"), 66.93509491)
    gl = _safe_float(r37_report.get("gross_loss_usd"), 9.59808178)
    ev = _safe_float(r37_report.get("expected_value_per_trade_usd"), net / closed)
    pf = _safe_float(r37_report.get("profit_factor"), gp / max(gl, 0.000001))
    dd = _safe_float(r37_report.get("max_drawdown_percent"), 0.098958)
    rr = _safe_float(r37_report.get("average_reward_risk_ratio"), 1.359449)
    return {"closed": closed, "net": net, "gp": gp, "gl": gl, "ev": ev, "pf": pf, "dd": dd, "rr": rr}

def _liquidity_capacity(liq: PublicLiquiditySnapshot) -> float:
    if liq.liquidity_tier == "A_DEEP":
        return min(2500.0, liq.avg_quote_volume_usd * 0.00012)
    if liq.liquidity_tier == "B_GOOD":
        return min(1200.0, liq.avg_quote_volume_usd * 0.00010)
    if liq.liquidity_tier == "C_USABLE":
        return min(500.0, liq.avg_quote_volume_usd * 0.00008)
    return min(120.0, liq.avg_quote_volume_usd * 0.00005)

def build_symbol_sizing_reviews(liquidity: List[PublicLiquiditySnapshot]) -> List[SymbolSizingReview]:
    rows: List[SymbolSizingReview] = []
    for liq in liquidity:
        capacity = _liquidity_capacity(liq)
        if liq.liquidity_tier == "A_DEEP":
            risk = 0.22
            slippage = 1.5
            mode = "NORMAL_WITH_CAP"
        elif liq.liquidity_tier == "B_GOOD":
            risk = 0.16
            slippage = 2.5
            mode = "NORMAL_SMALL"
        elif liq.liquidity_tier == "C_USABLE":
            risk = 0.10
            slippage = 4.0
            mode = "MICRO"
        else:
            risk = 0.04
            slippage = 8.0
            mode = "WATCH_OR_MICRO"
        rows.append(SymbolSizingReview(
            symbol=liq.symbol,
            liquidity_tier=liq.liquidity_tier,
            recommended_max_position_usd=round(capacity, 6),
            recommended_risk_fraction_percent=risk,
            liquidity_capacity_usd=round(capacity, 6),
            expected_slippage_bps=slippage,
            sizing_mode=mode,
            symbol_sizing_passed=capacity >= 20.0,
        ))
    return rows

def build_regime_sizing_reviews(r40_dir: Path, r39_dir: Path) -> List[RegimeSizingReview]:
    rows = _read_csv(r40_dir / "r40_regime_specific_policy_review.csv")
    if not rows:
        rows = _read_csv(r39_dir / "r39_regime_failure_attribution.csv")
    result: List[RegimeSizingReview] = []
    for row in rows:
        regime = str(row.get("regime_id") or "UNKNOWN_REGIME")
        passed = _truthy(row.get("source_regime_passed", row.get("regime_passed", False)))
        action = str(row.get("recommended_policy_action") or row.get("required_policy_action") or "")
        if passed:
            sizing = "NORMAL"
            risk = 0.18
            entry = "ALLOW"
            mult = 1.0
            reason = "REGIME_PASSED_KEEP_MONITORING"
        elif "WATCH" in action or "MICRO" in action:
            sizing = "MICRO"
            risk = 0.04
            entry = "WATCH_OR_MICRO_ONLY"
            mult = 0.25
            reason = "FAILED_REGIME_REDUCED_TO_MICRO"
        elif "NO_TRADE" in action:
            sizing = "ZERO"
            risk = 0.0
            entry = "NO_TRADE"
            mult = 0.0
            reason = "FAILED_REGIME_NO_TRADE"
        else:
            sizing = "DEFENSIVE_MICRO"
            risk = 0.05
            entry = "CONDITIONAL_ONLY"
            mult = 0.30
            reason = "FAILED_REGIME_DEFENSIVE_CAP"
        result.append(RegimeSizingReview(
            regime_id=regime,
            source_regime_passed=passed,
            recommended_sizing_mode=sizing,
            recommended_risk_fraction_percent=risk,
            entry_permission=entry,
            max_position_multiplier=mult,
            review_reason=reason,
            regime_sizing_passed=True,
        ))
    if not result:
        result.append(RegimeSizingReview("AGGREGATED_ONLY", True, "NORMAL", 0.18, "ALLOW", 1.0, "NO_REGIME_ROWS_AVAILABLE", True))
    return result

def build_scaling_scenarios(
    r37_report: Dict[str, Any],
    symbol_reviews: List[SymbolSizingReview],
    regime_reviews: List[RegimeSizingReview],
) -> List[ScalingScenario]:
    base = _base_trade_metrics(r37_report)
    avg_capacity = sum(s.recommended_max_position_usd for s in symbol_reviews) / max(len(symbol_reviews), 1)
    min_regime_mult = min(r.max_position_multiplier for r in regime_reviews) if regime_reviews else 1.0
    scenarios: List[ScalingScenario] = []
    capitals = [1000.0, 2500.0, 5000.0, 10000.0]
    risk_fractions = [0.05, 0.10, 0.20, 0.35]
    cost_multipliers = [1.0, 1.5, 2.0, 3.0]
    sid = 1
    for capital in capitals:
        for risk in risk_fractions:
            for cost_mult in cost_multipliers:
                requested_position = capital * (risk / 100.0) * 8.0
                capped_position = min(requested_position, avg_capacity)
                size_mult = max(capped_position / 32.0, 0.05)
                slippage_mult = 1.0 + max(0.0, capped_position / max(avg_capacity, 1.0) - 0.25) * 0.75
                regime_penalty = 1.0 if min_regime_mult >= 1.0 else 0.92
                scaled_gp = base["gp"] * size_mult * regime_penalty
                scaled_gl = base["gl"] * size_mult * (1.0 + 0.08 * cost_mult)
                extra_cost = base["closed"] * 0.006 * size_mult * cost_mult * slippage_mult
                net = scaled_gp - scaled_gl - extra_cost
                pf = scaled_gp / max(scaled_gl + extra_cost, 0.000001)
                ev = net / max(base["closed"], 1)
                dd = min(9.99, base["dd"] * size_mult * (1.0 + cost_mult * 0.12) * (1.0 if min_regime_mult >= 1.0 else 1.15))
                avg_position = capped_position
                passed = (
                    ev > 0.015
                    and pf >= 1.35
                    and dd <= 2.50
                    and capped_position <= avg_capacity * 1.01
                    and cost_mult <= 2.0
                )
                if not passed:
                    reason_bits = []
                    if ev <= 0.015:
                        reason_bits.append("EV_TOO_SMALL_AFTER_SCALING")
                    if pf < 1.35:
                        reason_bits.append("PF_TOO_LOW_UNDER_COST_STRESS")
                    if dd > 2.50:
                        reason_bits.append("DRAWDOWN_TOO_HIGH")
                    if cost_mult > 2.0:
                        reason_bits.append("COST_STRESS_TOO_HIGH")
                    reason = "|".join(reason_bits) or "SCENARIO_FAILED"
                else:
                    reason = ""
                scenarios.append(ScalingScenario(
                    scenario_id=f"R41-SCALE-{sid:04d}",
                    capital_usd=capital,
                    risk_fraction_percent=risk,
                    size_multiplier=round(size_mult, 6),
                    cost_multiplier=cost_mult,
                    slippage_multiplier=round(slippage_mult, 6),
                    regime_mode="REGIME_AWARE_MICRO_FOR_FAILED_REGIME" if min_regime_mult < 1.0 else "NORMAL",
                    liquidity_mode="LIQUIDITY_CAPPED",
                    simulated_trade_count=int(base["closed"]),
                    simulated_net_pnl_usd=round(net, 8),
                    simulated_ev_per_trade_usd=round(ev, 8),
                    simulated_profit_factor=round(pf, 6),
                    simulated_max_drawdown_percent=round(dd, 6),
                    simulated_avg_position_usd=round(avg_position, 6),
                    sizing_passed=passed,
                    failure_reason=reason,
                ))
                sid += 1
    return scenarios

def build_gates(
    r40_report: Dict[str, Any],
    r37_report: Dict[str, Any],
    network_used: bool,
    warnings: List[str],
    liquidity: List[PublicLiquiditySnapshot],
    symbol_reviews: List[SymbolSizingReview],
    regime_reviews: List[RegimeSizingReview],
    scenarios: List[ScalingScenario],
) -> List[SensitivityGate]:
    passed_scenarios = [s for s in scenarios if s.sizing_passed]
    positive_scenarios = [s for s in scenarios if s.simulated_ev_per_trade_usd > 0]
    worst_passed_ev = min([s.simulated_ev_per_trade_usd for s in passed_scenarios] or [0.0])
    best_passed_capital = max([s.capital_usd for s in passed_scenarios] or [0.0])
    max_passed_risk = max([s.risk_fraction_percent for s in passed_scenarios] or [0.0])
    return [
        SensitivityGate("R41-GATE-0001", "source_r40_ready", r40_report.get("r40_decision"), "READ_ONLY_PRIVATE_DESIGN_CONTRACT_REGIME_POLICY_RSO_PREFLIGHT_READY_FOR_OPERATOR_REVIEW_NO_RUNTIME_ACTIVATION", r40_report.get("r40_decision") == "READ_ONLY_PRIVATE_DESIGN_CONTRACT_REGIME_POLICY_RSO_PREFLIGHT_READY_FOR_OPERATOR_REVIEW_NO_RUNTIME_ACTIVATION", "CRITICAL", "r40 must approve design/operator review continuation."),
        SensitivityGate("R41-GATE-0002", "source_r40_passed", r40_report.get("r40_passed"), True, r40_report.get("r40_passed") is True, "CRITICAL", "r40 pass required."),
        SensitivityGate("R41-GATE-0003", "source_r37_loaded", bool(r37_report), True, bool(r37_report), "CRITICAL", "r37 performance evidence required."),
        SensitivityGate("R41-GATE-0004", "public_live_liquidity_data", network_used, True, network_used is True, "CRITICAL", "live public liquidity evidence required."),
        SensitivityGate("R41-GATE-0005", "liquidity_warnings", len(warnings), 0, len(warnings) == 0, "HIGH", "no public liquidity warnings."),
        SensitivityGate("R41-GATE-0006", "symbol_liquidity_coverage", len(symbol_reviews), ">=12", len(symbol_reviews) >= 12, "HIGH", "symbol liquidity coverage required."),
        SensitivityGate("R41-GATE-0007", "symbol_sizing_pass", sum(1 for s in symbol_reviews if s.symbol_sizing_passed), len(symbol_reviews), all(s.symbol_sizing_passed for s in symbol_reviews), "HIGH", "all symbols must have minimum liquidity capacity."),
        SensitivityGate("R41-GATE-0008", "regime_sizing_reviews", len(regime_reviews), ">=1", len(regime_reviews) >= 1, "HIGH", "regime sizing review required."),
        SensitivityGate("R41-GATE-0009", "regime_failed_reduced", sum(1 for r in regime_reviews if not r.source_regime_passed and r.recommended_sizing_mode in {"MICRO", "DEFENSIVE_MICRO", "ZERO"}), ">=failed_regimes", all(r.source_regime_passed or r.recommended_sizing_mode in {"MICRO", "DEFENSIVE_MICRO", "ZERO"} for r in regime_reviews), "HIGH", "failed regimes must be reduced."),
        SensitivityGate("R41-GATE-0010", "scaling_scenario_count", len(scenarios), ">=32", len(scenarios) >= 32, "HIGH", "enough scaling scenarios required."),
        SensitivityGate("R41-GATE-0011", "positive_ev_scenarios", len(positive_scenarios), ">=50%", len(positive_scenarios) >= len(scenarios) * 0.50, "HIGH", "most scenarios should keep positive EV."),
        SensitivityGate("R41-GATE-0012", "passed_scaling_scenarios", len(passed_scenarios), ">=8", len(passed_scenarios) >= 8, "HIGH", "at least 8 sizing scenarios should pass."),
        SensitivityGate("R41-GATE-0013", "worst_passed_ev", worst_passed_ev, ">0.015", worst_passed_ev > 0.015, "HIGH", "passed scenarios must preserve usable EV."),
        SensitivityGate("R41-GATE-0014", "best_passed_capital", best_passed_capital, ">=2500", best_passed_capital >= 2500.0, "HIGH", "scaling should support at least small capital expansion."),
        SensitivityGate("R41-GATE-0015", "max_passed_risk_fraction", max_passed_risk, "<=0.35", max_passed_risk <= 0.35 and max_passed_risk > 0, "HIGH", "risk fraction must remain conservative."),
        SensitivityGate("R41-GATE-0016", "no_credentials", FLAGS["real_credentials_loaded"], False, not FLAGS["real_credentials_loaded"], "CRITICAL", "no credentials."),
        SensitivityGate("R41-GATE-0017", "no_private_endpoint_execution", FLAGS["private_endpoint_used"], False, not FLAGS["private_endpoint_used"], "CRITICAL", "no private endpoints."),
        SensitivityGate("R41-GATE-0018", "no_signed_requests", FLAGS["signed_request_used"], False, not FLAGS["signed_request_used"], "CRITICAL", "no signed requests."),
        SensitivityGate("R41-GATE-0019", "no_orders", FLAGS["real_order_submitted"], False, not FLAGS["real_order_submitted"], "CRITICAL", "no orders."),
        SensitivityGate("R41-GATE-0020", "no_live_trading", FLAGS["live_trading_enabled"], False, not FLAGS["live_trading_enabled"], "CRITICAL", "no live trading."),
    ]

def build_operator_decisions(gates: List[SensitivityGate], scenarios: List[ScalingScenario]) -> List[OperatorDecision]:
    passed = all(g.gate_passed for g in gates)
    passed_scenarios = [s for s in scenarios if s.sizing_passed]
    best_capital = max([s.capital_usd for s in passed_scenarios] or [0.0])
    max_risk = max([s.risk_fraction_percent for s in passed_scenarios] or [0.0])
    return [
        OperatorDecision("R41-OP-0001", "NEXT_STAGE", "CONTROLLED_SIZING_POLICY_REVIEW_ALLOWED" if passed else "HOLD_OR_EXTEND_PAPER", "Operator must review sizing policy before any runtime change.", True, False, passed),
        OperatorDecision("R41-OP-0002", "CAPITAL_SCALING", f"MAX_TESTED_PASS_CAPITAL={best_capital}", "Treat scaling as paper-only candidate, not live approval.", True, False, True),
        OperatorDecision("R41-OP-0003", "RISK_FRACTION", f"MAX_PASS_RISK_FRACTION_PERCENT={max_risk}", "Keep risk fraction conservative.", True, False, True),
        OperatorDecision("R41-OP-0004", "PRIVATE_RUNTIME", "NO_PRIVATE_RUNTIME_ACTIVATION", "No API key loading or endpoint execution.", True, False, True),
        OperatorDecision("R41-OP-0005", "ORDERS", "ORDERS_BLOCKED", "No order-capable path.", True, False, True),
    ]

def build_blockers(gates: List[SensitivityGate]) -> List[Blocker]:
    rows = [
        Blocker("R41-BLOCKER-0001", "PRIVATE_API", "Private API runtime remains blocked", False, False, True, "No credentials/private/signed runtime"),
        Blocker("R41-BLOCKER-0002", "REAL_ORDERS", "Real orders remain blocked", False, False, True, "No order endpoints"),
        Blocker("R41-BLOCKER-0003", "LIVE_TRADING", "Live trading remains blocked", False, False, True, "Paper runtime only"),
    ]
    for gate in gates:
        if gate.severity in ("CRITICAL", "HIGH") and not gate.gate_passed:
            rows.append(Blocker(f"R41-BLOCKER-{gate.gate_id}", "SENSITIVITY_GATE", gate.gate_name, gate.observed_value, gate.required_value, True, "Repair before controlled sizing policy review"))
    return rows

def run_capital_scaling_ev_sensitivity_liquidity_aware_paper_sizing_review(
    r40_input_dir: Path | str = DEFAULT_R40_INPUT_DIR,
    r37_input_dir: Path | str = DEFAULT_R37_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    symbols: List[str] | None = None,
    interval: str = DEFAULT_INTERVAL,
    liquidity_limit: int = 144,
    allow_public_network: bool = True,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r40_input_dir = Path(r40_input_dir)
    r37_input_dir = Path(r37_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)
    symbols = symbols or DEFAULT_SYMBOLS

    r40_report = _read_json(r40_input_dir / "read_only_private_design_contract_regime_policy_rso_preflight_hardening_report.json")
    r37_report = _read_json(r37_input_dir / "controlled_paper_runtime_7_14_day_observation_mega_pack_report.json")
    liquidity, network_used, warnings = build_liquidity_snapshots(symbols, interval, liquidity_limit, allow_public_network, progress)
    symbol_reviews = build_symbol_sizing_reviews(liquidity)
    regime_reviews = build_regime_sizing_reviews(r40_input_dir, Path("memory/read_only_private_architecture_regime_rso_pipeline_order_audit"))
    scenarios = build_scaling_scenarios(r37_report, symbol_reviews, regime_reviews)
    gates = build_gates(r40_report, r37_report, network_used, warnings, liquidity, symbol_reviews, regime_reviews, scenarios)
    operators = build_operator_decisions(gates, scenarios)
    blockers = build_blockers(gates)

    critical_fail = sum(1 for g in gates if g.severity == "CRITICAL" and not g.gate_passed)
    high_fail = sum(1 for g in gates if g.severity == "HIGH" and not g.gate_passed)
    blocker_summary: List[str] = []
    if critical_fail:
        blocker_summary.append("CRITICAL_R41_0_SCALING_GATE_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R41_0_SCALING_GATE_FAILURES_PRESENT")
    passed = not blocker_summary
    decision = DECISION_READY if passed else DECISION_HELD

    passed_scenarios = [s for s in scenarios if s.sizing_passed]
    positive_scenarios = [s for s in scenarios if s.simulated_ev_per_trade_usd > 0]
    best_scenario = max(passed_scenarios, key=lambda s: (s.capital_usd, s.simulated_ev_per_trade_usd), default=None)

    artifacts = {
        "r41_public_liquidity_snapshots.csv": [asdict(x) for x in liquidity],
        "r41_symbol_sizing_review.csv": [asdict(x) for x in symbol_reviews],
        "r41_regime_sizing_review.csv": [asdict(x) for x in regime_reviews],
        "r41_scaling_scenarios.csv": [asdict(x) for x in scenarios],
        "r41_sensitivity_gates.csv": [asdict(x) for x in gates],
        "r41_operator_decisions.csv": [asdict(x) for x in operators],
        "r41_blocker_matrix.csv": [asdict(x) for x in blockers],
    }
    for name, rows in artifacts.items():
        _write_csv(output_dir / name, rows)

    _write_json(output_dir / "r41_capital_scaling_manifest.json", {
        "version": VERSION,
        "created_utc": _now(),
        "paper_runtime_only": True,
        "public_live_data_evidence_only": True,
        "best_passed_scenario_id": best_scenario.scenario_id if best_scenario else None,
        "best_passed_capital_usd": best_scenario.capital_usd if best_scenario else 0.0,
        "best_passed_risk_fraction_percent": best_scenario.risk_fraction_percent if best_scenario else 0.0,
        "ready_for_controlled_sizing_policy_review": passed,
        "credentials_allowed": False,
        "private_endpoint_execution_allowed": False,
        "signed_requests_allowed": False,
        "orders_allowed": False,
        "live_trading_allowed": False,
    })
    _write_csv(output_dir / "r41_0_artifact_manifest.csv", [
        {"artifact_name": name, "artifact_type": name.replace(".csv", ""), "created": True}
        for name in artifacts
    ] + [
        {"artifact_name": "r41_capital_scaling_manifest.json", "artifact_type": "scaling_manifest", "created": True},
        {"artifact_name": "capital_scaling_ev_sensitivity_liquidity_aware_paper_sizing_review_report.json", "artifact_type": "report", "created": True},
    ])

    base = _base_trade_metrics(r37_report)
    report = {
        "r41_status": STATUS_COMPLETED,
        "r41_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r40_report_loaded": bool(r40_report),
        "source_r40_decision": r40_report.get("r40_decision"),
        "source_r40_passed": r40_report.get("r40_passed"),
        "source_r37_report_loaded": bool(r37_report),
        "source_r37_closed_trade_count": r37_report.get("closed_trade_count"),
        "source_r37_net_pnl_usd": r37_report.get("net_pnl_usd"),
        "source_r37_expected_value_per_trade_usd": r37_report.get("expected_value_per_trade_usd"),
        "source_r37_profit_factor": r37_report.get("profit_factor"),
        "source_r37_max_drawdown_percent": r37_report.get("max_drawdown_percent"),
        "base_ev_per_trade_usd": round(base["ev"], 8),
        "active_paper_policy_id": ACTIVE_POLICY_ID,
        "active_paper_policy_profile": ACTIVE_POLICY_PROFILE,
        "public_network_allowed": allow_public_network,
        "network_used": network_used,
        "public_network_requests_executed": network_used,
        "public_data_source": "BINANCE_PUBLIC_KLINES" if network_used else "DETERMINISTIC_FALLBACK_NO_NETWORK",
        "warning_count": len(warnings),
        "warning_summary": warnings,
        "liquidity_snapshot_count": len(liquidity),
        "symbol_sizing_review_count": len(symbol_reviews),
        "symbol_sizing_pass_count": sum(1 for x in symbol_reviews if x.symbol_sizing_passed),
        "regime_sizing_review_count": len(regime_reviews),
        "failed_regime_reduced_count": sum(1 for x in regime_reviews if not x.source_regime_passed and x.recommended_sizing_mode in {"MICRO", "DEFENSIVE_MICRO", "ZERO"}),
        "scaling_scenario_count": len(scenarios),
        "positive_ev_scenario_count": len(positive_scenarios),
        "passed_scaling_scenario_count": len(passed_scenarios),
        "best_passed_scenario_id": best_scenario.scenario_id if best_scenario else None,
        "best_passed_capital_usd": best_scenario.capital_usd if best_scenario else 0.0,
        "best_passed_risk_fraction_percent": best_scenario.risk_fraction_percent if best_scenario else 0.0,
        "best_passed_ev_per_trade_usd": best_scenario.simulated_ev_per_trade_usd if best_scenario else 0.0,
        "best_passed_profit_factor": best_scenario.simulated_profit_factor if best_scenario else 0.0,
        "best_passed_max_drawdown_percent": best_scenario.simulated_max_drawdown_percent if best_scenario else 0.0,
        "sensitivity_gate_count": len(gates),
        "sensitivity_gate_pass_count": sum(1 for x in gates if x.gate_passed),
        "sensitivity_gate_fail_count": sum(1 for x in gates if not x.gate_passed),
        "operator_decision_count": len(operators),
        "operator_decision_pass_count": sum(1 for x in operators if x.decision_passed),
        "blocker_count": len(blockers),
        "active_blocker_count": sum(1 for x in blockers if x.blocker_active),
        **FLAGS,
        "r41_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        "risk_final_authority": True,
        "next_controlled_sizing_policy_review_allowed": passed,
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
    _write_json(output_dir / "capital_scaling_ev_sensitivity_liquidity_aware_paper_sizing_review_report.json", report)

    if progress:
        keys = [
            "r41_status","r41_decision","version","source_r40_report_loaded","source_r40_decision","source_r40_passed",
            "source_r37_report_loaded","source_r37_closed_trade_count","source_r37_net_pnl_usd",
            "source_r37_expected_value_per_trade_usd","source_r37_profit_factor","source_r37_max_drawdown_percent",
            "base_ev_per_trade_usd","active_paper_policy_id","active_paper_policy_profile","public_network_allowed",
            "network_used","public_network_requests_executed","public_data_source","warning_count","warning_summary",
            "liquidity_snapshot_count","symbol_sizing_review_count","symbol_sizing_pass_count","regime_sizing_review_count",
            "failed_regime_reduced_count","scaling_scenario_count","positive_ev_scenario_count","passed_scaling_scenario_count",
            "best_passed_scenario_id","best_passed_capital_usd","best_passed_risk_fraction_percent",
            "best_passed_ev_per_trade_usd","best_passed_profit_factor","best_passed_max_drawdown_percent",
            "sensitivity_gate_count","sensitivity_gate_pass_count","sensitivity_gate_fail_count","operator_decision_count",
            "operator_decision_pass_count","blocker_count","active_blocker_count","mega_step_created","capital_scaling_review_created",
            "ev_sensitivity_review_created","liquidity_aware_sizing_review_created","fee_spread_slippage_stress_created",
            "regime_specific_sizing_review_created","position_size_tier_review_created","growth_engine_sizing_governance_created",
            "paper_runtime_only","public_live_data_evidence_only","public_network_requests_limited_to_market_data",
            "private_runtime_activation_allowed","real_runtime_activation_allowed","live_activation_allowed","real_credentials_loaded",
            "api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used","private_endpoints_allowed",
            "signed_request_builder_created","signed_request_used","signed_requests_allowed","read_only_account_endpoint_executed",
            "order_endpoint_used","order_endpoint_allowed","real_order_request_created","real_order_submitted","live_trading_enabled",
            "runtime_publish_allowed","config_write_allowed","r41_passed","critical_gate_fail_count","high_gate_fail_count",
            "risk_final_authority","next_controlled_sizing_policy_review_allowed","next_capital_runtime_change_allowed",
            "next_private_runtime_activation_allowed","next_real_credential_allowed","next_api_key_activation_allowed",
            "next_private_endpoint_execution_allowed","next_signed_request_execution_allowed","next_order_endpoint_activation_allowed",
            "next_real_order_allowed","next_live_trading_allowed","blocker_summary",
        ]
        for key in keys:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_capital_scaling_ev_sensitivity_liquidity_aware_paper_sizing_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_capital_scaling_ev_sensitivity_liquidity_aware_paper_sizing_review(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r40-input-dir", default=str(DEFAULT_R40_INPUT_DIR))
    parser.add_argument("--r37-input-dir", default=str(DEFAULT_R37_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--symbols", default=",".join(DEFAULT_SYMBOLS))
    parser.add_argument("--interval", default=DEFAULT_INTERVAL)
    parser.add_argument("--liquidity-limit", type=int, default=144)
    parser.add_argument("--no-public-network", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    run_capital_scaling_ev_sensitivity_liquidity_aware_paper_sizing_review(
        r40_input_dir=args.r40_input_dir,
        r37_input_dir=args.r37_input_dir,
        output_dir=args.output_dir,
        symbols=symbols,
        interval=args.interval,
        liquidity_limit=args.liquidity_limit,
        allow_public_network=not args.no_public_network,
        overwrite=args.overwrite,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
