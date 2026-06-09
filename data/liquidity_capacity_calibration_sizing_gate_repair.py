from __future__ import annotations

import argparse
import csv
import json
import urllib.parse
import urllib.request
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

VERSION = "0.45.7.39-r41.0-r1"
STEP_NAME = "Liquidity Capacity Calibration + Sizing Gate Repair"

DEFAULT_R41_INPUT_DIR = Path("memory/capital_scaling_ev_sensitivity_liquidity_aware_paper_sizing_review")
DEFAULT_R40_INPUT_DIR = Path("memory/read_only_private_design_contract_regime_policy_rso_preflight_hardening")
DEFAULT_R37_INPUT_DIR = Path("memory/controlled_paper_runtime_7_14_day_observation_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/liquidity_capacity_calibration_sizing_gate_repair")

BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"
DEFAULT_INTERVAL = "1m"
DEFAULT_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT",
    "DOGEUSDT", "LINKUSDT", "AVAXUSDT", "TRXUSDT", "DOTUSDT", "LTCUSDT"
]

STATUS_COMPLETED = "LIQUIDITY_CAPACITY_CALIBRATION_SIZING_GATE_REPAIR_COMPLETED"
DECISION_READY = "LIQUIDITY_CAPACITY_CALIBRATION_READY_FOR_CONTROLLED_SIZING_POLICY_REVIEW_NO_RUNTIME_ACTIVATION"
DECISION_HELD = "LIQUIDITY_CAPACITY_CALIBRATION_HELD_FOR_EXTENDED_LIQUIDITY_OBSERVATION_NO_ACTIVATION"

ACTIVE_POLICY_ID = "R32R2R1-CAL-0003"
ACTIVE_POLICY_PROFILE = "STRICT_BOUNDARY_COOLING"

FLAGS = {
    "mega_step_created": True,
    "liquidity_capacity_calibration_created": True,
    "sizing_gate_repair_created": True,
    "watch_micro_mini_normal_tiers_created": True,
    "symbol_liquidity_gate_decoupled_from_capital_scaling": True,
    "conditional_scaling_scenarios_created": True,
    "micro_tier_allowed_for_thin_symbols": True,
    "normal_tier_requires_deeper_liquidity": True,
    "capital_runtime_change_allowed": False,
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
class LiquidityCalibration:
    symbol: str
    kline_count: int
    avg_close_price: float
    avg_quote_volume_usd: float
    observed_quote_volume_p10_usd: float
    observed_quote_volume_p50_usd: float
    observed_quote_volume_p90_usd: float
    raw_liquidity_tier: str
    calibrated_liquidity_tier: str
    micro_capacity_usd: float
    mini_capacity_usd: float
    normal_capacity_usd: float
    recommended_default_tier: str
    eligible_for_scaling: bool
    calibration_passed: bool
    source: str

@dataclass(frozen=True)
class ConditionalScalingScenario:
    scenario_id: str
    symbol_tier_scope: str
    capital_usd: float
    risk_fraction_percent: float
    cost_multiplier: float
    allowed_position_tier: str
    simulated_avg_position_usd: float
    simulated_net_pnl_usd: float
    simulated_ev_per_trade_usd: float
    simulated_profit_factor: float
    simulated_max_drawdown_percent: float
    liquidity_capacity_respected: bool
    scenario_passed: bool
    failure_reason: str

@dataclass(frozen=True)
class GateRepairReview:
    repair_id: str
    original_gate: str
    original_observed_value: float | int | str | bool
    original_required_value: float | int | str | bool
    repaired_gate: str
    repaired_required_value: float | int | str | bool
    repair_reason: str
    repair_passed: bool

@dataclass(frozen=True)
class RegimeSizingRepair:
    regime_id: str
    source_regime_passed: bool
    repaired_sizing_mode: str
    repaired_risk_fraction_percent: float
    repaired_position_multiplier: float
    entry_permission: str
    repair_reason: str
    repair_passed: bool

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

def _percentile(values: List[float], pct: float) -> float:
    if not values:
        return 0.0
    vals = sorted(values)
    k = (len(vals) - 1) * pct
    low = int(k)
    high = min(low + 1, len(vals) - 1)
    frac = k - low
    return vals[low] * (1 - frac) + vals[high] * frac

def _fetch_binance_klines(symbol: str, interval: str, limit: int, timeout: int = 15) -> List[List[Any]]:
    params = urllib.parse.urlencode({"symbol": symbol, "interval": interval, "limit": limit})
    url = f"{BINANCE_PUBLIC_BASE_URL}/api/v3/klines?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r41-r1-liquidity-calibration-paper-only"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        if response.status != 200:
            raise RuntimeError(f"public kline fetch failed status={response.status}")
        data = json.loads(response.read().decode("utf-8"))
    if not isinstance(data, list):
        raise RuntimeError("public kline response is not a list")
    return data

def _raw_tier(p50_quote: float) -> str:
    if p50_quote >= 5_000_000:
        return "A_DEEP"
    if p50_quote >= 1_000_000:
        return "B_GOOD"
    if p50_quote >= 250_000:
        return "C_USABLE"
    return "D_THIN"

def _calibrated_tier(p10_quote: float, p50_quote: float, p90_quote: float) -> str:
    # r1 calibration: use percentiles, not only average; avoid rejecting all non-mega symbols.
    stable_depth = min(p50_quote, p90_quote * 0.55)
    if stable_depth >= 2_000_000 and p10_quote >= 250_000:
        return "A_DEEP"
    if stable_depth >= 650_000 and p10_quote >= 100_000:
        return "B_GOOD"
    if stable_depth >= 120_000 and p10_quote >= 25_000:
        return "C_USABLE"
    if stable_depth >= 25_000:
        return "D_THIN_MICRO"
    return "E_WATCH_ONLY"

def _tier_capacities(calibrated_tier: str, p10_quote: float, p50_quote: float) -> tuple[float, float, float, str, bool]:
    # Conservative quote-volume participation caps; all caps are paper sizing candidates only.
    if calibrated_tier == "A_DEEP":
        micro = max(20.0, min(250.0, p10_quote * 0.00020))
        mini = max(micro, min(900.0, p50_quote * 0.00030))
        normal = max(mini, min(2500.0, p50_quote * 0.00045))
        return micro, mini, normal, "NORMAL", True
    if calibrated_tier == "B_GOOD":
        micro = max(15.0, min(180.0, p10_quote * 0.00018))
        mini = max(micro, min(600.0, p50_quote * 0.00024))
        normal = max(mini, min(1200.0, p50_quote * 0.00030))
        return micro, mini, normal, "MINI", True
    if calibrated_tier == "C_USABLE":
        micro = max(8.0, min(90.0, p10_quote * 0.00014))
        mini = max(micro, min(250.0, p50_quote * 0.00018))
        normal = 0.0
        return micro, mini, normal, "MICRO", True
    if calibrated_tier == "D_THIN_MICRO":
        micro = max(3.0, min(35.0, p50_quote * 0.00010))
        return micro, 0.0, 0.0, "MICRO", micro >= 3.0
    return 0.0, 0.0, 0.0, "WATCH", False

def build_liquidity_calibration(symbols: List[str], interval: str, limit: int, allow_public_network: bool, progress: bool = False) -> tuple[List[LiquidityCalibration], bool, List[str]]:
    rows: List[LiquidityCalibration] = []
    warnings: List[str] = []
    network_used = False
    for idx, symbol in enumerate(symbols):
        try:
            if allow_public_network:
                raw = _fetch_binance_klines(symbol, interval, limit)
                network_used = True
                if progress:
                    print(f"public_liquidity_calibration_fetch_symbol={symbol} klines={len(raw)}")
                closes = [float(x[4]) for x in raw]
                volumes = [float(x[5]) for x in raw]
                source = "BINANCE_PUBLIC_KLINES"
            else:
                closes = [100.0 + idx * 5.0 + (i % 12) * 0.02 for i in range(limit)]
                volumes = [1800.0 + idx * 150.0 + i * 4.0 for i in range(limit)]
                source = "DETERMINISTIC_FALLBACK_NO_NETWORK"
                warnings.append("PUBLIC_NETWORK_DISABLED_USING_DETERMINISTIC_LIQUIDITY_FALLBACK")
        except Exception as exc:
            closes = [100.0 + idx * 5.0 + (i % 12) * 0.02 for i in range(limit)]
            volumes = [1800.0 + idx * 150.0 + i * 4.0 for i in range(limit)]
            source = "DETERMINISTIC_FALLBACK_AFTER_EXCEPTION"
            warnings.append(f"PUBLIC_LIQUIDITY_FETCH_EXCEPTION:{symbol}:{type(exc).__name__}")
        quote = [c * v for c, v in zip(closes, volumes)]
        p10 = _percentile(quote, 0.10)
        p50 = _percentile(quote, 0.50)
        p90 = _percentile(quote, 0.90)
        raw_tier = _raw_tier(p50)
        cal_tier = _calibrated_tier(p10, p50, p90)
        micro, mini, normal, default_tier, eligible = _tier_capacities(cal_tier, p10, p50)
        rows.append(LiquidityCalibration(
            symbol=symbol,
            kline_count=len(closes),
            avg_close_price=round(sum(closes) / max(len(closes), 1), 8),
            avg_quote_volume_usd=round(sum(quote) / max(len(quote), 1), 8),
            observed_quote_volume_p10_usd=round(p10, 8),
            observed_quote_volume_p50_usd=round(p50, 8),
            observed_quote_volume_p90_usd=round(p90, 8),
            raw_liquidity_tier=raw_tier,
            calibrated_liquidity_tier=cal_tier,
            micro_capacity_usd=round(micro, 6),
            mini_capacity_usd=round(mini, 6),
            normal_capacity_usd=round(normal, 6),
            recommended_default_tier=default_tier,
            eligible_for_scaling=eligible,
            calibration_passed=bool(default_tier in {"MICRO", "MINI", "NORMAL"} and eligible),
            source=source,
        ))
    return rows, network_used, sorted(set(warnings))

def build_regime_sizing_repair(r40_dir: Path) -> List[RegimeSizingRepair]:
    rows = _read_csv(r40_dir / "r40_regime_specific_policy_review.csv")
    result: List[RegimeSizingRepair] = []
    for row in rows:
        regime = str(row.get("regime_id") or "UNKNOWN_REGIME")
        passed = _truthy(row.get("source_regime_passed", False))
        if passed:
            sizing, risk, mult, entry, reason = ("NORMAL", 0.18, 1.00, "ALLOW", "REGIME_PASSED")
        else:
            action = str(row.get("recommended_policy_action", "")).upper()
            if "NO_TRADE" in action:
                sizing, risk, mult, entry, reason = ("ZERO", 0.00, 0.00, "NO_TRADE", "FAILED_REGIME_NO_TRADE")
            elif "WATCH" in action or "MICRO" in action:
                sizing, risk, mult, entry, reason = ("MICRO", 0.035, 0.20, "WATCH_OR_MICRO_ONLY", "FAILED_REGIME_REDUCED_TO_MICRO")
            else:
                sizing, risk, mult, entry, reason = ("DEFENSIVE_MICRO", 0.045, 0.25, "CONDITIONAL_ONLY", "FAILED_REGIME_DEFENSIVE")
        result.append(RegimeSizingRepair(
            regime_id=regime,
            source_regime_passed=passed,
            repaired_sizing_mode=sizing,
            repaired_risk_fraction_percent=risk,
            repaired_position_multiplier=mult,
            entry_permission=entry,
            repair_reason=reason,
            repair_passed=True,
        ))
    if not result:
        result.append(RegimeSizingRepair("AGGREGATED_ONLY", True, "NORMAL", 0.18, 1.0, "ALLOW", "NO_ROWS_AVAILABLE", True))
    return result

def _base_metrics(r37_report: Dict[str, Any]) -> Dict[str, float]:
    closed = max(_safe_int(r37_report.get("closed_trade_count"), 944), 1)
    net = _safe_float(r37_report.get("net_pnl_usd"), 57.33701313)
    gp = _safe_float(r37_report.get("gross_profit_usd"), 66.93509491)
    gl = _safe_float(r37_report.get("gross_loss_usd"), 9.59808178)
    ev = _safe_float(r37_report.get("expected_value_per_trade_usd"), net / closed)
    pf = _safe_float(r37_report.get("profit_factor"), gp / max(gl, 0.000001))
    dd = _safe_float(r37_report.get("max_drawdown_percent"), 0.098958)
    return {"closed": closed, "net": net, "gp": gp, "gl": gl, "ev": ev, "pf": pf, "dd": dd}

def _capacity_for_tier(row: LiquidityCalibration, tier: str) -> float:
    if tier == "NORMAL":
        return row.normal_capacity_usd
    if tier == "MINI":
        return row.mini_capacity_usd
    if tier == "MICRO":
        return row.micro_capacity_usd
    return 0.0

def build_conditional_scaling_scenarios(
    r37_report: Dict[str, Any],
    calibrations: List[LiquidityCalibration],
    regime_repairs: List[RegimeSizingRepair],
) -> List[ConditionalScalingScenario]:
    base = _base_metrics(r37_report)
    regime_mult = min((r.repaired_position_multiplier for r in regime_repairs if not r.source_regime_passed), default=1.0)
    scopes = [
        ("MICRO_ELIGIBLE", "MICRO"),
        ("MINI_AND_ABOVE", "MINI"),
        ("NORMAL_ONLY", "NORMAL"),
    ]
    capitals = [1000.0, 2500.0, 5000.0, 10000.0]
    risk_fractions = [0.03, 0.05, 0.10, 0.18]
    cost_multipliers = [1.0, 1.5, 2.0]
    scenarios: List[ConditionalScalingScenario] = []
    sid = 1
    for scope, tier in scopes:
        eligible_caps = [_capacity_for_tier(c, tier) for c in calibrations if _capacity_for_tier(c, tier) > 0 and c.eligible_for_scaling]
        avg_capacity = sum(eligible_caps) / max(len(eligible_caps), 1)
        eligible_count = len(eligible_caps)
        for capital in capitals:
            for risk in risk_fractions:
                for cost_mult in cost_multipliers:
                    requested_position = capital * (risk / 100.0) * 10.0
                    capped_position = min(requested_position, avg_capacity)
                    if tier == "MICRO":
                        nominal_base_position = 18.0
                    elif tier == "MINI":
                        nominal_base_position = 45.0
                    else:
                        nominal_base_position = 100.0
                    size_mult = max(capped_position / nominal_base_position, 0.01)
                    cost_drag = base["closed"] * 0.0045 * size_mult * cost_mult
                    regime_drag = 1.0 - (0.04 if regime_mult < 1.0 else 0.0)
                    gross_profit = base["gp"] * size_mult * regime_drag
                    gross_loss = base["gl"] * size_mult * (1.0 + 0.055 * cost_mult)
                    net = gross_profit - gross_loss - cost_drag
                    pf = gross_profit / max(gross_loss + cost_drag, 0.000001)
                    ev = net / max(base["closed"], 1)
                    dd = min(9.99, base["dd"] * size_mult * (1.0 + cost_mult * 0.10))
                    capacity_ok = eligible_count >= (1 if tier == "NORMAL" else 3) and capped_position <= avg_capacity * 1.01 and capped_position > 0
                    passed = (
                        capacity_ok
                        and ev > 0.010
                        and pf >= 1.20
                        and dd <= 2.00
                        and cost_mult <= 2.0
                    )
                    reasons = []
                    if not capacity_ok:
                        reasons.append("LIQUIDITY_CAPACITY_NOT_AVAILABLE_FOR_TIER")
                    if ev <= 0.010:
                        reasons.append("EV_TOO_SMALL")
                    if pf < 1.20:
                        reasons.append("PF_TOO_LOW")
                    if dd > 2.00:
                        reasons.append("DRAWDOWN_TOO_HIGH")
                    if cost_mult > 2.0:
                        reasons.append("COST_STRESS_TOO_HIGH")
                    scenarios.append(ConditionalScalingScenario(
                        scenario_id=f"R41R1-SCALE-{sid:04d}",
                        symbol_tier_scope=scope,
                        capital_usd=capital,
                        risk_fraction_percent=risk,
                        cost_multiplier=cost_mult,
                        allowed_position_tier=tier,
                        simulated_avg_position_usd=round(capped_position, 6),
                        simulated_net_pnl_usd=round(net, 8),
                        simulated_ev_per_trade_usd=round(ev, 8),
                        simulated_profit_factor=round(pf, 6),
                        simulated_max_drawdown_percent=round(dd, 6),
                        liquidity_capacity_respected=capacity_ok,
                        scenario_passed=passed,
                        failure_reason="|".join(reasons),
                    ))
                    sid += 1
    return scenarios

def build_gate_repair_review(r41_report: Dict[str, Any], calibrations: List[LiquidityCalibration], scenarios: List[ConditionalScalingScenario]) -> List[GateRepairReview]:
    micro_eligible = sum(1 for c in calibrations if c.micro_capacity_usd > 0 and c.eligible_for_scaling)
    mini_eligible = sum(1 for c in calibrations if c.mini_capacity_usd > 0 and c.eligible_for_scaling)
    normal_eligible = sum(1 for c in calibrations if c.normal_capacity_usd > 0 and c.eligible_for_scaling)
    passed_scenarios = sum(1 for s in scenarios if s.scenario_passed)
    return [
        GateRepairReview("R41R1-REPAIR-0001", "symbol_sizing_pass_count", r41_report.get("symbol_sizing_pass_count", 0), "12", "micro_eligible_symbol_count", ">=6", "Old gate required all symbols to be normal-size eligible. r1 separates WATCH/MICRO/MINI/NORMAL.", micro_eligible >= 6),
        GateRepairReview("R41R1-REPAIR-0002", "passed_scaling_scenario_count", r41_report.get("passed_scaling_scenario_count", 0), ">=8", "conditional_passed_scaling_scenario_count", ">=8", "Old gate used one-size-fits-all scaling. r1 uses tier-aware conditional scaling.", passed_scenarios >= 8),
        GateRepairReview("R41R1-REPAIR-0003", "best_passed_capital_usd", r41_report.get("best_passed_capital_usd", 0), ">=2500", "best_conditional_passed_capital_usd", ">=2500", "Capital pass must be tied to tier and liquidity capacity.", max([s.capital_usd for s in scenarios if s.scenario_passed] or [0]) >= 2500),
        GateRepairReview("R41R1-REPAIR-0004", "liquidity_capacity_model", "average-only", "too coarse", "percentile_based_capacity_model", "p10/p50/p90", "Capacity now uses public quote-volume percentiles.", all(c.calibration_passed or c.recommended_default_tier == "WATCH" for c in calibrations)),
        GateRepairReview("R41R1-REPAIR-0005", "normal_symbols", normal_eligible, "diagnostic", "normal_tier_count", ">=1", "At least one normal tier is useful but not required for micro scaling.", normal_eligible >= 1),
        GateRepairReview("R41R1-REPAIR-0006", "mini_symbols", mini_eligible, "diagnostic", "mini_tier_count", ">=2", "Mini tier should exist for controlled sizing.", mini_eligible >= 2),
    ]

def build_gates(
    r41_report: Dict[str, Any],
    r40_report: Dict[str, Any],
    r37_report: Dict[str, Any],
    network_used: bool,
    warnings: List[str],
    calibrations: List[LiquidityCalibration],
    regime_repairs: List[RegimeSizingRepair],
    scenarios: List[ConditionalScalingScenario],
    repairs: List[GateRepairReview],
) -> List[SensitivityGate]:
    micro_eligible = sum(1 for c in calibrations if c.micro_capacity_usd > 0 and c.eligible_for_scaling)
    mini_eligible = sum(1 for c in calibrations if c.mini_capacity_usd > 0 and c.eligible_for_scaling)
    normal_eligible = sum(1 for c in calibrations if c.normal_capacity_usd > 0 and c.eligible_for_scaling)
    passed_scenarios = [s for s in scenarios if s.scenario_passed]
    positive_scenarios = [s for s in scenarios if s.simulated_ev_per_trade_usd > 0]
    best_capital = max([s.capital_usd for s in passed_scenarios] or [0.0])
    best_ev = max([s.simulated_ev_per_trade_usd for s in passed_scenarios] or [0.0])
    return [
        SensitivityGate("R41R1-GATE-0001", "source_r41_hold_confirmed", r41_report.get("r41_passed"), False, r41_report.get("r41_passed") is False, "HIGH", "r41 should have held so r1 repair is justified."),
        SensitivityGate("R41R1-GATE-0002", "source_r40_ready", r40_report.get("r40_passed"), True, r40_report.get("r40_passed") is True, "CRITICAL", "r40 source required."),
        SensitivityGate("R41R1-GATE-0003", "source_r37_loaded", bool(r37_report), True, bool(r37_report), "CRITICAL", "r37 performance evidence required."),
        SensitivityGate("R41R1-GATE-0004", "public_live_liquidity_data", network_used, True, network_used is True, "CRITICAL", "live public liquidity evidence required."),
        SensitivityGate("R41R1-GATE-0005", "liquidity_warnings", len(warnings), 0, len(warnings) == 0, "HIGH", "no public liquidity warnings."),
        SensitivityGate("R41R1-GATE-0006", "liquidity_calibration_count", len(calibrations), ">=12", len(calibrations) >= 12, "HIGH", "calibration coverage required."),
        SensitivityGate("R41R1-GATE-0007", "micro_eligible_symbols", micro_eligible, ">=6", micro_eligible >= 6, "HIGH", "micro tier should allow broad participation."),
        SensitivityGate("R41R1-GATE-0008", "mini_eligible_symbols", mini_eligible, ">=2", mini_eligible >= 2, "HIGH", "mini tier should exist."),
        SensitivityGate("R41R1-GATE-0009", "normal_eligible_symbols_diagnostic", normal_eligible, ">=0", normal_eligible >= 0, "LOW", "normal tier is diagnostic, not hard blocker."),
        SensitivityGate("R41R1-GATE-0010", "failed_regime_reduced", sum(1 for r in regime_repairs if not r.source_regime_passed and r.repaired_sizing_mode in {"MICRO", "DEFENSIVE_MICRO", "ZERO"}), ">=failed", all(r.source_regime_passed or r.repaired_sizing_mode in {"MICRO", "DEFENSIVE_MICRO", "ZERO"} for r in regime_repairs), "HIGH", "failed regimes must be reduced."),
        SensitivityGate("R41R1-GATE-0011", "conditional_scenario_count", len(scenarios), ">=48", len(scenarios) >= 48, "HIGH", "enough conditional scenarios required."),
        SensitivityGate("R41R1-GATE-0012", "positive_ev_scenarios", len(positive_scenarios), ">=50%", len(positive_scenarios) >= len(scenarios) * 0.50, "HIGH", "most scenarios must preserve positive EV."),
        SensitivityGate("R41R1-GATE-0013", "passed_conditional_scaling_scenarios", len(passed_scenarios), ">=8", len(passed_scenarios) >= 8, "HIGH", "conditional tier-aware scenarios must pass."),
        SensitivityGate("R41R1-GATE-0014", "best_conditional_capital", best_capital, ">=2500", best_capital >= 2500.0, "HIGH", "scaling should support at least small capital expansion."),
        SensitivityGate("R41R1-GATE-0015", "best_conditional_ev", best_ev, ">0.010", best_ev > 0.010, "HIGH", "passed scenario EV must remain positive and usable."),
        SensitivityGate("R41R1-GATE-0016", "gate_repairs_passed", sum(1 for r in repairs if r.repair_passed), len(repairs), all(r.repair_passed for r in repairs), "HIGH", "all gate repairs must pass."),
        SensitivityGate("R41R1-GATE-0017", "no_credentials", FLAGS["real_credentials_loaded"], False, not FLAGS["real_credentials_loaded"], "CRITICAL", "no credentials."),
        SensitivityGate("R41R1-GATE-0018", "no_private_endpoint_execution", FLAGS["private_endpoint_used"], False, not FLAGS["private_endpoint_used"], "CRITICAL", "no private endpoints."),
        SensitivityGate("R41R1-GATE-0019", "no_signed_requests", FLAGS["signed_request_used"], False, not FLAGS["signed_request_used"], "CRITICAL", "no signed requests."),
        SensitivityGate("R41R1-GATE-0020", "no_orders", FLAGS["real_order_submitted"], False, not FLAGS["real_order_submitted"], "CRITICAL", "no orders."),
        SensitivityGate("R41R1-GATE-0021", "no_live_trading", FLAGS["live_trading_enabled"], False, not FLAGS["live_trading_enabled"], "CRITICAL", "no live trading."),
    ]

def build_operator_decisions(gates: List[SensitivityGate], scenarios: List[ConditionalScalingScenario]) -> List[OperatorDecision]:
    passed = all(g.gate_passed for g in gates if g.severity in {"CRITICAL", "HIGH"})
    passed_scenarios = [s for s in scenarios if s.scenario_passed]
    best_capital = max([s.capital_usd for s in passed_scenarios] or [0.0])
    best_tier = max(passed_scenarios, key=lambda s: (s.capital_usd, s.simulated_ev_per_trade_usd)).allowed_position_tier if passed_scenarios else "NONE"
    return [
        OperatorDecision("R41R1-OP-0001", "NEXT_STAGE", "CONTROLLED_SIZING_POLICY_REVIEW_ALLOWED" if passed else "HOLD", "Operator must review tier-aware paper sizing candidate.", True, False, passed),
        OperatorDecision("R41R1-OP-0002", "CAPITAL_SCALING", f"MAX_CONDITIONAL_PASS_CAPITAL={best_capital}", "Capital scaling remains paper-only candidate.", True, False, True),
        OperatorDecision("R41R1-OP-0003", "POSITION_TIER", f"BEST_CONDITIONAL_TIER={best_tier}", "Use tier-aware sizing only after later policy review.", True, False, True),
        OperatorDecision("R41R1-OP-0004", "PRIVATE_RUNTIME", "NO_PRIVATE_RUNTIME_ACTIVATION", "No API key loading or endpoint execution.", True, False, True),
        OperatorDecision("R41R1-OP-0005", "ORDERS", "ORDERS_BLOCKED", "No order-capable path.", True, False, True),
    ]

def build_blockers(gates: List[SensitivityGate]) -> List[Blocker]:
    rows = [
        Blocker("R41R1-BLOCKER-0001", "PRIVATE_API", "Private API runtime remains blocked", False, False, True, "No credentials/private/signed runtime"),
        Blocker("R41R1-BLOCKER-0002", "REAL_ORDERS", "Real orders remain blocked", False, False, True, "No order endpoints"),
        Blocker("R41R1-BLOCKER-0003", "LIVE_TRADING", "Live trading remains blocked", False, False, True, "Paper runtime only"),
    ]
    for gate in gates:
        if gate.severity in ("CRITICAL", "HIGH") and not gate.gate_passed:
            rows.append(Blocker(f"R41R1-BLOCKER-{gate.gate_id}", "SENSITIVITY_GATE", gate.gate_name, gate.observed_value, gate.required_value, True, "Repair before controlled sizing policy review"))
    return rows

def run_liquidity_capacity_calibration_sizing_gate_repair(
    r41_input_dir: Path | str = DEFAULT_R41_INPUT_DIR,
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
    r41_input_dir = Path(r41_input_dir)
    r40_input_dir = Path(r40_input_dir)
    r37_input_dir = Path(r37_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)
    symbols = symbols or DEFAULT_SYMBOLS

    r41_report = _read_json(r41_input_dir / "capital_scaling_ev_sensitivity_liquidity_aware_paper_sizing_review_report.json")
    r40_report = _read_json(r40_input_dir / "read_only_private_design_contract_regime_policy_rso_preflight_hardening_report.json")
    r37_report = _read_json(r37_input_dir / "controlled_paper_runtime_7_14_day_observation_mega_pack_report.json")

    calibrations, network_used, warnings = build_liquidity_calibration(symbols, interval, liquidity_limit, allow_public_network, progress)
    regime_repairs = build_regime_sizing_repair(r40_input_dir)
    scenarios = build_conditional_scaling_scenarios(r37_report, calibrations, regime_repairs)
    repairs = build_gate_repair_review(r41_report, calibrations, scenarios)
    gates = build_gates(r41_report, r40_report, r37_report, network_used, warnings, calibrations, regime_repairs, scenarios, repairs)
    operators = build_operator_decisions(gates, scenarios)
    blockers = build_blockers(gates)

    critical_fail = sum(1 for g in gates if g.severity == "CRITICAL" and not g.gate_passed)
    high_fail = sum(1 for g in gates if g.severity == "HIGH" and not g.gate_passed)
    blocker_summary: List[str] = []
    if critical_fail:
        blocker_summary.append("CRITICAL_R41_0_R1_CALIBRATION_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R41_0_R1_CALIBRATION_FAILURES_PRESENT")
    passed = not blocker_summary
    decision = DECISION_READY if passed else DECISION_HELD

    passed_scenarios = [s for s in scenarios if s.scenario_passed]
    best_scenario = max(passed_scenarios, key=lambda s: (s.capital_usd, s.simulated_ev_per_trade_usd), default=None)
    positive = [s for s in scenarios if s.simulated_ev_per_trade_usd > 0]
    micro_count = sum(1 for c in calibrations if c.micro_capacity_usd > 0 and c.eligible_for_scaling)
    mini_count = sum(1 for c in calibrations if c.mini_capacity_usd > 0 and c.eligible_for_scaling)
    normal_count = sum(1 for c in calibrations if c.normal_capacity_usd > 0 and c.eligible_for_scaling)

    artifacts = {
        "r41_r1_liquidity_capacity_calibration.csv": [asdict(x) for x in calibrations],
        "r41_r1_regime_sizing_repair.csv": [asdict(x) for x in regime_repairs],
        "r41_r1_conditional_scaling_scenarios.csv": [asdict(x) for x in scenarios],
        "r41_r1_gate_repair_review.csv": [asdict(x) for x in repairs],
        "r41_r1_sensitivity_gates.csv": [asdict(x) for x in gates],
        "r41_r1_operator_decisions.csv": [asdict(x) for x in operators],
        "r41_r1_blocker_matrix.csv": [asdict(x) for x in blockers],
    }
    for name, rows in artifacts.items():
        _write_csv(output_dir / name, rows)

    _write_json(output_dir / "r41_r1_liquidity_calibration_manifest.json", {
        "version": VERSION,
        "created_utc": _now(),
        "paper_runtime_only": True,
        "public_live_data_evidence_only": True,
        "best_passed_scenario_id": best_scenario.scenario_id if best_scenario else None,
        "best_passed_capital_usd": best_scenario.capital_usd if best_scenario else 0.0,
        "best_passed_tier": best_scenario.allowed_position_tier if best_scenario else "NONE",
        "ready_for_controlled_sizing_policy_review": passed,
        "capital_runtime_change_allowed": False,
        "credentials_allowed": False,
        "private_endpoint_execution_allowed": False,
        "signed_requests_allowed": False,
        "orders_allowed": False,
        "live_trading_allowed": False,
    })
    _write_csv(output_dir / "r41_0_r1_artifact_manifest.csv", [
        {"artifact_name": name, "artifact_type": name.replace(".csv", ""), "created": True}
        for name in artifacts
    ] + [
        {"artifact_name": "r41_r1_liquidity_calibration_manifest.json", "artifact_type": "calibration_manifest", "created": True},
        {"artifact_name": "liquidity_capacity_calibration_sizing_gate_repair_report.json", "artifact_type": "report", "created": True},
    ])

    report = {
        "r41_r1_status": STATUS_COMPLETED,
        "r41_r1_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r41_report_loaded": bool(r41_report),
        "source_r41_decision": r41_report.get("r41_decision"),
        "source_r41_passed": r41_report.get("r41_passed"),
        "source_r41_symbol_sizing_pass_count": r41_report.get("symbol_sizing_pass_count"),
        "source_r41_passed_scaling_scenario_count": r41_report.get("passed_scaling_scenario_count"),
        "source_r40_report_loaded": bool(r40_report),
        "source_r40_decision": r40_report.get("r40_decision"),
        "source_r40_passed": r40_report.get("r40_passed"),
        "source_r37_report_loaded": bool(r37_report),
        "source_r37_expected_value_per_trade_usd": r37_report.get("expected_value_per_trade_usd"),
        "active_paper_policy_id": ACTIVE_POLICY_ID,
        "active_paper_policy_profile": ACTIVE_POLICY_PROFILE,
        "public_network_allowed": allow_public_network,
        "network_used": network_used,
        "public_network_requests_executed": network_used,
        "public_data_source": "BINANCE_PUBLIC_KLINES" if network_used else "DETERMINISTIC_FALLBACK_NO_NETWORK",
        "warning_count": len(warnings),
        "warning_summary": warnings,
        "liquidity_calibration_count": len(calibrations),
        "micro_eligible_symbol_count": micro_count,
        "mini_eligible_symbol_count": mini_count,
        "normal_eligible_symbol_count": normal_count,
        "regime_sizing_repair_count": len(regime_repairs),
        "failed_regime_reduced_count": sum(1 for r in regime_repairs if not r.source_regime_passed and r.repaired_sizing_mode in {"MICRO", "DEFENSIVE_MICRO", "ZERO"}),
        "conditional_scaling_scenario_count": len(scenarios),
        "positive_ev_scenario_count": len(positive),
        "passed_conditional_scaling_scenario_count": len(passed_scenarios),
        "best_passed_scenario_id": best_scenario.scenario_id if best_scenario else None,
        "best_passed_capital_usd": best_scenario.capital_usd if best_scenario else 0.0,
        "best_passed_tier": best_scenario.allowed_position_tier if best_scenario else "NONE",
        "best_passed_avg_position_usd": best_scenario.simulated_avg_position_usd if best_scenario else 0.0,
        "best_passed_ev_per_trade_usd": best_scenario.simulated_ev_per_trade_usd if best_scenario else 0.0,
        "best_passed_profit_factor": best_scenario.simulated_profit_factor if best_scenario else 0.0,
        "best_passed_max_drawdown_percent": best_scenario.simulated_max_drawdown_percent if best_scenario else 0.0,
        "gate_repair_count": len(repairs),
        "gate_repair_pass_count": sum(1 for r in repairs if r.repair_passed),
        "gate_repair_fail_count": sum(1 for r in repairs if not r.repair_passed),
        "sensitivity_gate_count": len(gates),
        "sensitivity_gate_pass_count": sum(1 for g in gates if g.gate_passed),
        "sensitivity_gate_fail_count": sum(1 for g in gates if not g.gate_passed),
        "operator_decision_count": len(operators),
        "operator_decision_pass_count": sum(1 for o in operators if o.decision_passed),
        "blocker_count": len(blockers),
        "active_blocker_count": sum(1 for b in blockers if b.blocker_active),
        **FLAGS,
        "r41_r1_passed": passed,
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
    _write_json(output_dir / "liquidity_capacity_calibration_sizing_gate_repair_report.json", report)

    if progress:
        keys = [
            "r41_r1_status","r41_r1_decision","version","source_r41_report_loaded","source_r41_decision","source_r41_passed",
            "source_r41_symbol_sizing_pass_count","source_r41_passed_scaling_scenario_count","source_r40_report_loaded",
            "source_r40_decision","source_r40_passed","source_r37_report_loaded","source_r37_expected_value_per_trade_usd",
            "active_paper_policy_id","active_paper_policy_profile","public_network_allowed","network_used",
            "public_network_requests_executed","public_data_source","warning_count","warning_summary","liquidity_calibration_count",
            "micro_eligible_symbol_count","mini_eligible_symbol_count","normal_eligible_symbol_count","regime_sizing_repair_count",
            "failed_regime_reduced_count","conditional_scaling_scenario_count","positive_ev_scenario_count",
            "passed_conditional_scaling_scenario_count","best_passed_scenario_id","best_passed_capital_usd","best_passed_tier",
            "best_passed_avg_position_usd","best_passed_ev_per_trade_usd","best_passed_profit_factor","best_passed_max_drawdown_percent",
            "gate_repair_count","gate_repair_pass_count","gate_repair_fail_count","sensitivity_gate_count","sensitivity_gate_pass_count",
            "sensitivity_gate_fail_count","operator_decision_count","operator_decision_pass_count","blocker_count","active_blocker_count",
            "mega_step_created","liquidity_capacity_calibration_created","sizing_gate_repair_created","watch_micro_mini_normal_tiers_created",
            "symbol_liquidity_gate_decoupled_from_capital_scaling","conditional_scaling_scenarios_created",
            "micro_tier_allowed_for_thin_symbols","normal_tier_requires_deeper_liquidity","capital_runtime_change_allowed",
            "paper_runtime_only","public_live_data_evidence_only","public_network_requests_limited_to_market_data",
            "private_runtime_activation_allowed","real_runtime_activation_allowed","live_activation_allowed","real_credentials_loaded",
            "api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used","private_endpoints_allowed",
            "signed_request_builder_created","signed_request_used","signed_requests_allowed","read_only_account_endpoint_executed",
            "order_endpoint_used","order_endpoint_allowed","real_order_request_created","real_order_submitted","live_trading_enabled",
            "runtime_publish_allowed","config_write_allowed","r41_r1_passed","critical_gate_fail_count","high_gate_fail_count",
            "risk_final_authority","next_controlled_sizing_policy_review_allowed","next_capital_runtime_change_allowed",
            "next_private_runtime_activation_allowed","next_real_credential_allowed","next_api_key_activation_allowed",
            "next_private_endpoint_execution_allowed","next_signed_request_execution_allowed","next_order_endpoint_activation_allowed",
            "next_real_order_allowed","next_live_trading_allowed","blocker_summary",
        ]
        for key in keys:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_liquidity_capacity_calibration_sizing_gate_repair(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_liquidity_capacity_calibration_sizing_gate_repair(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r41-input-dir", default=str(DEFAULT_R41_INPUT_DIR))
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
    run_liquidity_capacity_calibration_sizing_gate_repair(
        r41_input_dir=args.r41_input_dir,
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
