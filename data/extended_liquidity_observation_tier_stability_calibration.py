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

VERSION = "0.45.7.39-r41.0-r2"
STEP_NAME = "Extended Liquidity Observation + Tier Stability Calibration"

DEFAULT_R41_R1_INPUT_DIR = Path("memory/liquidity_capacity_calibration_sizing_gate_repair")
DEFAULT_R37_INPUT_DIR = Path("memory/controlled_paper_runtime_7_14_day_observation_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/extended_liquidity_observation_tier_stability_calibration")

BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"
DEFAULT_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT",
    "DOGEUSDT", "LINKUSDT", "AVAXUSDT", "TRXUSDT", "DOTUSDT", "LTCUSDT"
]
INTERVAL_PLAN = {
    "1m": 720,
    "5m": 576,
    "15m": 384,
}

STATUS_COMPLETED = "EXTENDED_LIQUIDITY_OBSERVATION_TIER_STABILITY_CALIBRATION_COMPLETED"
DECISION_READY = "EXTENDED_LIQUIDITY_OBSERVATION_READY_FOR_CONTROLLED_MICRO_SIZING_POLICY_REVIEW_NO_RUNTIME_ACTIVATION"
DECISION_HELD = "EXTENDED_LIQUIDITY_OBSERVATION_HELD_FOR_LONGER_OBSERVATION_OR_SYMBOL_UNIVERSE_REPAIR_NO_ACTIVATION"

ACTIVE_POLICY_ID = "R32R2R1-CAL-0003"
ACTIVE_POLICY_PROFILE = "STRICT_BOUNDARY_COOLING"

FLAGS = {
    "mega_step_created": True,
    "extended_liquidity_observation_created": True,
    "multi_interval_liquidity_created": True,
    "tier_stability_calibration_created": True,
    "symbol_universe_liquidity_review_created": True,
    "micro_tier_stability_review_created": True,
    "mini_tier_stability_review_created": True,
    "normal_tier_stability_review_created": True,
    "tier_transition_matrix_created": True,
    "controlled_micro_sizing_policy_candidate_created": True,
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
class IntervalLiquidity:
    symbol: str
    interval: str
    kline_count: int
    avg_close_price: float
    quote_volume_p10_usd: float
    quote_volume_p50_usd: float
    quote_volume_p90_usd: float
    calibrated_tier: str
    micro_capacity_usd: float
    mini_capacity_usd: float
    normal_capacity_usd: float
    source: str

@dataclass(frozen=True)
class TierStability:
    symbol: str
    interval_count: int
    stable_micro_count: int
    stable_mini_count: int
    stable_normal_count: int
    weakest_tier: str
    strongest_tier: str
    stable_default_tier: str
    tier_stability_score_percent: float
    eligible_for_micro_policy: bool
    eligible_for_mini_policy: bool
    eligible_for_normal_policy: bool
    stability_passed: bool
    stability_note: str

@dataclass(frozen=True)
class TierTransitionRow:
    symbol: str
    interval: str
    calibrated_tier: str
    stable_default_tier: str
    transition_type: str
    transition_risk: str

@dataclass(frozen=True)
class ControlledMicroSizingCandidate:
    symbol: str
    stable_default_tier: str
    recommended_micro_position_usd: float
    recommended_mini_position_usd: float
    recommended_normal_position_usd: float
    recommended_risk_fraction_percent: float
    allowed_policy_scope: str
    policy_candidate_passed: bool
    reason: str

@dataclass(frozen=True)
class StabilityGate:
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

def _percentile(values: List[float], pct: float) -> float:
    if not values:
        return 0.0
    vals = sorted(values)
    k = (len(vals) - 1) * pct
    lo = int(k)
    hi = min(lo + 1, len(vals) - 1)
    frac = k - lo
    return vals[lo] * (1 - frac) + vals[hi] * frac

def _fetch_binance_klines(symbol: str, interval: str, limit: int, timeout: int = 20) -> List[List[Any]]:
    params = urllib.parse.urlencode({"symbol": symbol, "interval": interval, "limit": limit})
    url = f"{BINANCE_PUBLIC_BASE_URL}/api/v3/klines?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r41-r2-extended-liquidity-paper-only"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        if response.status != 200:
            raise RuntimeError(f"public kline fetch failed status={response.status}")
        data = json.loads(response.read().decode("utf-8"))
    if not isinstance(data, list):
        raise RuntimeError("public kline response is not a list")
    return data

def _calibrated_tier(p10: float, p50: float, p90: float) -> str:
    stable_depth = min(p50, p90 * 0.55)
    if stable_depth >= 2_000_000 and p10 >= 250_000:
        return "A_DEEP"
    if stable_depth >= 650_000 and p10 >= 100_000:
        return "B_GOOD"
    if stable_depth >= 120_000 and p10 >= 25_000:
        return "C_USABLE"
    if stable_depth >= 25_000:
        return "D_THIN_MICRO"
    return "E_WATCH_ONLY"

def _capacities(tier: str, p10: float, p50: float) -> tuple[float, float, float]:
    if tier == "A_DEEP":
        return (
            max(20.0, min(250.0, p10 * 0.00020)),
            max(50.0, min(900.0, p50 * 0.00030)),
            max(150.0, min(2500.0, p50 * 0.00045)),
        )
    if tier == "B_GOOD":
        return (
            max(15.0, min(180.0, p10 * 0.00018)),
            max(35.0, min(600.0, p50 * 0.00024)),
            max(90.0, min(1200.0, p50 * 0.00030)),
        )
    if tier == "C_USABLE":
        return (
            max(8.0, min(90.0, p10 * 0.00014)),
            max(20.0, min(250.0, p50 * 0.00018)),
            0.0,
        )
    if tier == "D_THIN_MICRO":
        return (max(3.0, min(35.0, p50 * 0.00010)), 0.0, 0.0)
    return (0.0, 0.0, 0.0)

def _tier_rank(tier: str) -> int:
    return {"E_WATCH_ONLY": 0, "D_THIN_MICRO": 1, "C_USABLE": 2, "B_GOOD": 3, "A_DEEP": 4}.get(tier, 0)

def _tier_from_rank(rank: int) -> str:
    return {0: "WATCH", 1: "MICRO", 2: "MICRO", 3: "MINI", 4: "NORMAL"}.get(rank, "WATCH")

def build_extended_liquidity_observation(
    symbols: List[str],
    interval_plan: Dict[str, int],
    allow_public_network: bool,
    progress: bool = False,
) -> tuple[List[IntervalLiquidity], bool, List[str]]:
    rows: List[IntervalLiquidity] = []
    warnings: List[str] = []
    network_used = False
    for symbol_idx, symbol in enumerate(symbols):
        for interval, limit in interval_plan.items():
            try:
                if allow_public_network:
                    raw = _fetch_binance_klines(symbol, interval, limit)
                    network_used = True
                    source = "BINANCE_PUBLIC_KLINES"
                    if progress:
                        print(f"public_extended_liquidity_fetch_symbol={symbol} interval={interval} klines={len(raw)}")
                    closes = [float(x[4]) for x in raw]
                    volumes = [float(x[5]) for x in raw]
                else:
                    source = "DETERMINISTIC_FALLBACK_NO_NETWORK"
                    closes = [100.0 + symbol_idx * 5.0 for _ in range(limit)]
                    volumes = [2000.0 + symbol_idx * 500.0 for _ in range(limit)]
                    warnings.append("PUBLIC_NETWORK_DISABLED_USING_DETERMINISTIC_LIQUIDITY_FALLBACK")
            except Exception as exc:
                source = "DETERMINISTIC_FALLBACK_AFTER_EXCEPTION"
                closes = [100.0 + symbol_idx * 5.0 for _ in range(limit)]
                volumes = [2000.0 + symbol_idx * 500.0 for _ in range(limit)]
                warnings.append(f"PUBLIC_LIQUIDITY_FETCH_EXCEPTION:{symbol}:{interval}:{type(exc).__name__}")
            quote = [c * v for c, v in zip(closes, volumes)]
            p10 = _percentile(quote, 0.10)
            p50 = _percentile(quote, 0.50)
            p90 = _percentile(quote, 0.90)
            tier = _calibrated_tier(p10, p50, p90)
            micro, mini, normal = _capacities(tier, p10, p50)
            rows.append(IntervalLiquidity(
                symbol=symbol,
                interval=interval,
                kline_count=len(closes),
                avg_close_price=round(sum(closes) / max(len(closes), 1), 8),
                quote_volume_p10_usd=round(p10, 8),
                quote_volume_p50_usd=round(p50, 8),
                quote_volume_p90_usd=round(p90, 8),
                calibrated_tier=tier,
                micro_capacity_usd=round(micro, 6),
                mini_capacity_usd=round(mini, 6),
                normal_capacity_usd=round(normal, 6),
                source=source,
            ))
    return rows, network_used, sorted(set(warnings))

def build_tier_stability(rows: List[IntervalLiquidity]) -> List[TierStability]:
    grouped: Dict[str, List[IntervalLiquidity]] = {}
    for row in rows:
        grouped.setdefault(row.symbol, []).append(row)
    result: List[TierStability] = []
    for symbol, items in sorted(grouped.items()):
        ranks = [_tier_rank(x.calibrated_tier) for x in items]
        weakest = min(ranks) if ranks else 0
        strongest = max(ranks) if ranks else 0
        stable_micro = sum(1 for x in items if x.micro_capacity_usd >= 3.0)
        stable_mini = sum(1 for x in items if x.mini_capacity_usd >= 20.0)
        stable_normal = sum(1 for x in items if x.normal_capacity_usd >= 90.0)
        interval_count = len(items)
        if stable_normal == interval_count and interval_count:
            default_tier = "NORMAL"
        elif stable_mini >= max(2, interval_count - 1):
            default_tier = "MINI"
        elif stable_micro >= max(2, interval_count - 1):
            default_tier = "MICRO"
        else:
            default_tier = "WATCH"
        score = 0.0
        if interval_count:
            score = 100.0 * max(stable_micro, stable_mini, stable_normal) / interval_count
        eligible_micro = stable_micro >= max(2, interval_count - 1)
        eligible_mini = stable_mini >= max(2, interval_count - 1)
        eligible_normal = stable_normal == interval_count and interval_count > 0
        passed = eligible_micro or eligible_mini or eligible_normal
        note = "STABLE" if passed else "WATCH_ONLY_UNSTABLE_LIQUIDITY"
        result.append(TierStability(
            symbol=symbol,
            interval_count=interval_count,
            stable_micro_count=stable_micro,
            stable_mini_count=stable_mini,
            stable_normal_count=stable_normal,
            weakest_tier=_tier_from_rank(weakest),
            strongest_tier=_tier_from_rank(strongest),
            stable_default_tier=default_tier,
            tier_stability_score_percent=round(score, 6),
            eligible_for_micro_policy=eligible_micro,
            eligible_for_mini_policy=eligible_mini,
            eligible_for_normal_policy=eligible_normal,
            stability_passed=passed,
            stability_note=note,
        ))
    return result

def build_transition_matrix(rows: List[IntervalLiquidity], stability: List[TierStability]) -> List[TierTransitionRow]:
    stable_map = {x.symbol: x.stable_default_tier for x in stability}
    result: List[TierTransitionRow] = []
    for row in rows:
        default = stable_map.get(row.symbol, "WATCH")
        interval_tier = _tier_from_rank(_tier_rank(row.calibrated_tier))
        if interval_tier == default:
            transition = "STABLE_MATCH"
            risk = "LOW"
        elif _tier_rank(row.calibrated_tier) > {"WATCH":0,"MICRO":1,"MINI":3,"NORMAL":4}.get(default,0):
            transition = "INTERVAL_STRONGER_THAN_DEFAULT"
            risk = "LOW"
        else:
            transition = "INTERVAL_WEAKER_THAN_DEFAULT"
            risk = "MEDIUM"
        result.append(TierTransitionRow(
            symbol=row.symbol,
            interval=row.interval,
            calibrated_tier=row.calibrated_tier,
            stable_default_tier=default,
            transition_type=transition,
            transition_risk=risk,
        ))
    return result

def build_micro_policy_candidates(stability: List[TierStability], rows: List[IntervalLiquidity]) -> List[ControlledMicroSizingCandidate]:
    grouped: Dict[str, List[IntervalLiquidity]] = {}
    for row in rows:
        grouped.setdefault(row.symbol, []).append(row)
    result: List[ControlledMicroSizingCandidate] = []
    for st in stability:
        items = grouped.get(st.symbol, [])
        micro_cap = min([x.micro_capacity_usd for x in items if x.micro_capacity_usd > 0] or [0.0])
        mini_cap = min([x.mini_capacity_usd for x in items if x.mini_capacity_usd > 0] or [0.0])
        normal_cap = min([x.normal_capacity_usd for x in items if x.normal_capacity_usd > 0] or [0.0])
        if st.eligible_for_normal_policy:
            scope = "NORMAL_WITH_CAP"
            risk = 0.18
            passed = True
            reason = "NORMAL_STABLE_ACROSS_INTERVALS"
        elif st.eligible_for_mini_policy:
            scope = "MINI_WITH_CAP"
            risk = 0.10
            passed = True
            reason = "MINI_STABLE_ACROSS_INTERVALS"
        elif st.eligible_for_micro_policy:
            scope = "MICRO_ONLY"
            risk = 0.04
            passed = True
            reason = "MICRO_STABLE_ACROSS_INTERVALS"
        else:
            scope = "WATCH_ONLY"
            risk = 0.0
            passed = False
            reason = "UNSTABLE_OR_TOO_THIN"
        result.append(ControlledMicroSizingCandidate(
            symbol=st.symbol,
            stable_default_tier=st.stable_default_tier,
            recommended_micro_position_usd=round(micro_cap, 6),
            recommended_mini_position_usd=round(mini_cap, 6),
            recommended_normal_position_usd=round(normal_cap, 6),
            recommended_risk_fraction_percent=risk,
            allowed_policy_scope=scope,
            policy_candidate_passed=passed,
            reason=reason,
        ))
    return result

def build_gates(
    r41_r1_report: Dict[str, Any],
    r37_report: Dict[str, Any],
    network_used: bool,
    warnings: List[str],
    interval_rows: List[IntervalLiquidity],
    stability: List[TierStability],
    candidates: List[ControlledMicroSizingCandidate],
    transitions: List[TierTransitionRow],
) -> List[StabilityGate]:
    micro_count = sum(1 for x in stability if x.eligible_for_micro_policy)
    mini_count = sum(1 for x in stability if x.eligible_for_mini_policy)
    normal_count = sum(1 for x in stability if x.eligible_for_normal_policy)
    policy_count = sum(1 for x in candidates if x.policy_candidate_passed)
    weak_transition_count = sum(1 for x in transitions if x.transition_type == "INTERVAL_WEAKER_THAN_DEFAULT")
    return [
        StabilityGate("R41R2-GATE-0001", "source_r41_r1_hold_or_pass_loaded", bool(r41_r1_report), True, bool(r41_r1_report), "CRITICAL", "r41-r1 source report required."),
        StabilityGate("R41R2-GATE-0002", "source_r37_loaded", bool(r37_report), True, bool(r37_report), "CRITICAL", "r37 evidence required."),
        StabilityGate("R41R2-GATE-0003", "public_live_liquidity_data", network_used, True, network_used is True, "CRITICAL", "live public liquidity evidence required."),
        StabilityGate("R41R2-GATE-0004", "liquidity_warnings", len(warnings), 0, len(warnings) == 0, "HIGH", "no public liquidity warnings."),
        StabilityGate("R41R2-GATE-0005", "multi_interval_coverage", len(interval_rows), ">=36", len(interval_rows) >= 36, "HIGH", "12 symbols x 3 intervals required."),
        StabilityGate("R41R2-GATE-0006", "tier_stability_symbol_count", len(stability), ">=12", len(stability) >= 12, "HIGH", "tier stability for all symbols."),
        StabilityGate("R41R2-GATE-0007", "micro_stable_symbol_count", micro_count, ">=3", micro_count >= 3, "HIGH", "micro stability must at least match or improve r41-r1 eligible count."),
        StabilityGate("R41R2-GATE-0008", "mini_stable_symbol_count", mini_count, ">=1", mini_count >= 1, "HIGH", "mini stability must at least match r41-r1."),
        StabilityGate("R41R2-GATE-0009", "normal_stable_symbol_count_diagnostic", normal_count, ">=0", normal_count >= 0, "LOW", "normal tier is diagnostic only."),
        StabilityGate("R41R2-GATE-0010", "policy_candidate_count", policy_count, ">=3", policy_count >= 3, "HIGH", "at least 3 symbols must be eligible for controlled micro policy review."),
        StabilityGate("R41R2-GATE-0011", "weak_transition_count", weak_transition_count, "<=12", weak_transition_count <= 12, "HIGH", "too many interval weaknesses implies tier instability."),
        StabilityGate("R41R2-GATE-0012", "base_ev_still_positive", _safe_float(r37_report.get("expected_value_per_trade_usd"), 0.0), ">0", _safe_float(r37_report.get("expected_value_per_trade_usd"), 0.0) > 0, "HIGH", "base EV required."),
        StabilityGate("R41R2-GATE-0013", "no_credentials", FLAGS["real_credentials_loaded"], False, not FLAGS["real_credentials_loaded"], "CRITICAL", "no credentials."),
        StabilityGate("R41R2-GATE-0014", "no_private_endpoint_execution", FLAGS["private_endpoint_used"], False, not FLAGS["private_endpoint_used"], "CRITICAL", "no private endpoints."),
        StabilityGate("R41R2-GATE-0015", "no_signed_requests", FLAGS["signed_request_used"], False, not FLAGS["signed_request_used"], "CRITICAL", "no signed requests."),
        StabilityGate("R41R2-GATE-0016", "no_orders", FLAGS["real_order_submitted"], False, not FLAGS["real_order_submitted"], "CRITICAL", "no orders."),
        StabilityGate("R41R2-GATE-0017", "no_live_trading", FLAGS["live_trading_enabled"], False, not FLAGS["live_trading_enabled"], "CRITICAL", "no live trading."),
    ]

def build_operator_decisions(gates: List[StabilityGate], candidates: List[ControlledMicroSizingCandidate]) -> List[OperatorDecision]:
    passed = all(g.gate_passed for g in gates if g.severity in {"CRITICAL", "HIGH"})
    policy_count = sum(1 for c in candidates if c.policy_candidate_passed)
    return [
        OperatorDecision("R41R2-OP-0001", "NEXT_STAGE", "CONTROLLED_MICRO_SIZING_POLICY_REVIEW_ALLOWED" if passed else "HOLD_OR_EXTEND_LIQUIDITY_OBSERVATION", "Operator must review micro-only sizing policy before any paper runtime change.", True, False, passed),
        OperatorDecision("R41R2-OP-0002", "SYMBOL_UNIVERSE", f"POLICY_ELIGIBLE_SYMBOLS={policy_count}", "Limit future policy to eligible symbols only.", True, False, True),
        OperatorDecision("R41R2-OP-0003", "CAPITAL_RUNTIME", "NO_CAPITAL_RUNTIME_CHANGE", "No runtime sizing change in this step.", True, False, True),
        OperatorDecision("R41R2-OP-0004", "PRIVATE_RUNTIME", "NO_PRIVATE_RUNTIME_ACTIVATION", "No API key loading or endpoint execution.", True, False, True),
        OperatorDecision("R41R2-OP-0005", "ORDERS", "ORDERS_BLOCKED", "No order-capable path.", True, False, True),
    ]

def build_blockers(gates: List[StabilityGate]) -> List[Blocker]:
    rows = [
        Blocker("R41R2-BLOCKER-0001", "PRIVATE_API", "Private API runtime remains blocked", False, False, True, "No credentials/private/signed runtime"),
        Blocker("R41R2-BLOCKER-0002", "REAL_ORDERS", "Real orders remain blocked", False, False, True, "No order endpoints"),
        Blocker("R41R2-BLOCKER-0003", "LIVE_TRADING", "Live trading remains blocked", False, False, True, "Paper runtime only"),
    ]
    for gate in gates:
        if gate.severity in ("CRITICAL", "HIGH") and not gate.gate_passed:
            rows.append(Blocker(f"R41R2-BLOCKER-{gate.gate_id}", "STABILITY_GATE", gate.gate_name, gate.observed_value, gate.required_value, True, "Extend liquidity observation or repair symbol universe"))
    return rows

def run_extended_liquidity_observation_tier_stability_calibration(
    r41_r1_input_dir: Path | str = DEFAULT_R41_R1_INPUT_DIR,
    r37_input_dir: Path | str = DEFAULT_R37_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    symbols: List[str] | None = None,
    allow_public_network: bool = True,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r41_r1_input_dir = Path(r41_r1_input_dir)
    r37_input_dir = Path(r37_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)
    symbols = symbols or DEFAULT_SYMBOLS

    r41_r1_report = _read_json(r41_r1_input_dir / "liquidity_capacity_calibration_sizing_gate_repair_report.json")
    r37_report = _read_json(r37_input_dir / "controlled_paper_runtime_7_14_day_observation_mega_pack_report.json")

    interval_rows, network_used, warnings = build_extended_liquidity_observation(symbols, INTERVAL_PLAN, allow_public_network, progress)
    stability = build_tier_stability(interval_rows)
    transitions = build_transition_matrix(interval_rows, stability)
    candidates = build_micro_policy_candidates(stability, interval_rows)
    gates = build_gates(r41_r1_report, r37_report, network_used, warnings, interval_rows, stability, candidates, transitions)
    operators = build_operator_decisions(gates, candidates)
    blockers = build_blockers(gates)

    critical_fail = sum(1 for g in gates if g.severity == "CRITICAL" and not g.gate_passed)
    high_fail = sum(1 for g in gates if g.severity == "HIGH" and not g.gate_passed)
    blocker_summary: List[str] = []
    if critical_fail:
        blocker_summary.append("CRITICAL_R41_0_R2_STABILITY_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R41_0_R2_STABILITY_FAILURES_PRESENT")
    passed = not blocker_summary
    decision = DECISION_READY if passed else DECISION_HELD

    artifacts = {
        "r41_r2_interval_liquidity_observation.csv": [asdict(x) for x in interval_rows],
        "r41_r2_tier_stability_calibration.csv": [asdict(x) for x in stability],
        "r41_r2_tier_transition_matrix.csv": [asdict(x) for x in transitions],
        "r41_r2_controlled_micro_sizing_candidates.csv": [asdict(x) for x in candidates],
        "r41_r2_stability_gates.csv": [asdict(x) for x in gates],
        "r41_r2_operator_decisions.csv": [asdict(x) for x in operators],
        "r41_r2_blocker_matrix.csv": [asdict(x) for x in blockers],
    }
    for name, rows in artifacts.items():
        _write_csv(output_dir / name, rows)

    micro_count = sum(1 for x in stability if x.eligible_for_micro_policy)
    mini_count = sum(1 for x in stability if x.eligible_for_mini_policy)
    normal_count = sum(1 for x in stability if x.eligible_for_normal_policy)
    policy_count = sum(1 for x in candidates if x.policy_candidate_passed)
    weak_transition_count = sum(1 for x in transitions if x.transition_type == "INTERVAL_WEAKER_THAN_DEFAULT")

    _write_json(output_dir / "r41_r2_extended_liquidity_manifest.json", {
        "version": VERSION,
        "created_utc": _now(),
        "paper_runtime_only": True,
        "public_live_data_evidence_only": True,
        "interval_plan": INTERVAL_PLAN,
        "policy_candidate_symbol_count": policy_count,
        "ready_for_controlled_micro_sizing_policy_review": passed,
        "capital_runtime_change_allowed": False,
        "credentials_allowed": False,
        "private_endpoint_execution_allowed": False,
        "signed_requests_allowed": False,
        "orders_allowed": False,
        "live_trading_allowed": False,
    })
    _write_csv(output_dir / "r41_0_r2_artifact_manifest.csv", [
        {"artifact_name": name, "artifact_type": name.replace(".csv", ""), "created": True}
        for name in artifacts
    ] + [
        {"artifact_name": "r41_r2_extended_liquidity_manifest.json", "artifact_type": "extended_liquidity_manifest", "created": True},
        {"artifact_name": "extended_liquidity_observation_tier_stability_calibration_report.json", "artifact_type": "report", "created": True},
    ])

    report = {
        "r41_r2_status": STATUS_COMPLETED,
        "r41_r2_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r41_r1_report_loaded": bool(r41_r1_report),
        "source_r41_r1_decision": r41_r1_report.get("r41_r1_decision"),
        "source_r41_r1_passed": r41_r1_report.get("r41_r1_passed"),
        "source_r41_r1_micro_eligible_symbol_count": r41_r1_report.get("micro_eligible_symbol_count"),
        "source_r41_r1_mini_eligible_symbol_count": r41_r1_report.get("mini_eligible_symbol_count"),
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
        "symbol_count": len(symbols),
        "interval_count": len(INTERVAL_PLAN),
        "interval_observation_count": len(interval_rows),
        "tier_stability_symbol_count": len(stability),
        "micro_stable_symbol_count": micro_count,
        "mini_stable_symbol_count": mini_count,
        "normal_stable_symbol_count": normal_count,
        "policy_candidate_symbol_count": policy_count,
        "tier_transition_count": len(transitions),
        "weak_transition_count": weak_transition_count,
        "controlled_micro_candidate_created": True,
        "stability_gate_count": len(gates),
        "stability_gate_pass_count": sum(1 for x in gates if x.gate_passed),
        "stability_gate_fail_count": sum(1 for x in gates if not x.gate_passed),
        "operator_decision_count": len(operators),
        "operator_decision_pass_count": sum(1 for x in operators if x.decision_passed),
        "blocker_count": len(blockers),
        "active_blocker_count": sum(1 for x in blockers if x.blocker_active),
        **FLAGS,
        "r41_r2_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        "risk_final_authority": True,
        "next_controlled_micro_sizing_policy_review_allowed": passed,
        "next_extended_liquidity_observation_allowed": not passed,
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
    _write_json(output_dir / "extended_liquidity_observation_tier_stability_calibration_report.json", report)

    if progress:
        keys = [
            "r41_r2_status","r41_r2_decision","version","source_r41_r1_report_loaded","source_r41_r1_decision",
            "source_r41_r1_passed","source_r41_r1_micro_eligible_symbol_count","source_r41_r1_mini_eligible_symbol_count",
            "source_r37_report_loaded","source_r37_expected_value_per_trade_usd","active_paper_policy_id",
            "active_paper_policy_profile","public_network_allowed","network_used","public_network_requests_executed",
            "public_data_source","warning_count","warning_summary","symbol_count","interval_count","interval_observation_count",
            "tier_stability_symbol_count","micro_stable_symbol_count","mini_stable_symbol_count","normal_stable_symbol_count",
            "policy_candidate_symbol_count","tier_transition_count","weak_transition_count","controlled_micro_candidate_created",
            "stability_gate_count","stability_gate_pass_count","stability_gate_fail_count","operator_decision_count",
            "operator_decision_pass_count","blocker_count","active_blocker_count","mega_step_created",
            "extended_liquidity_observation_created","multi_interval_liquidity_created","tier_stability_calibration_created",
            "symbol_universe_liquidity_review_created","micro_tier_stability_review_created","mini_tier_stability_review_created",
            "normal_tier_stability_review_created","tier_transition_matrix_created","controlled_micro_sizing_policy_candidate_created",
            "capital_runtime_change_allowed","paper_runtime_only","public_live_data_evidence_only",
            "public_network_requests_limited_to_market_data","private_runtime_activation_allowed","real_runtime_activation_allowed",
            "live_activation_allowed","real_credentials_loaded","api_key_required","api_key_input_allowed","api_key_loaded",
            "private_endpoint_used","private_endpoints_allowed","signed_request_builder_created","signed_request_used",
            "signed_requests_allowed","read_only_account_endpoint_executed","order_endpoint_used","order_endpoint_allowed",
            "real_order_request_created","real_order_submitted","live_trading_enabled","runtime_publish_allowed","config_write_allowed",
            "r41_r2_passed","critical_gate_fail_count","high_gate_fail_count","risk_final_authority",
            "next_controlled_micro_sizing_policy_review_allowed","next_extended_liquidity_observation_allowed",
            "next_capital_runtime_change_allowed","next_private_runtime_activation_allowed","next_real_credential_allowed",
            "next_api_key_activation_allowed","next_private_endpoint_execution_allowed","next_signed_request_execution_allowed",
            "next_order_endpoint_activation_allowed","next_real_order_allowed","next_live_trading_allowed","blocker_summary",
        ]
        for key in keys:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_extended_liquidity_observation_tier_stability_calibration(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_extended_liquidity_observation_tier_stability_calibration(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r41-r1-input-dir", default=str(DEFAULT_R41_R1_INPUT_DIR))
    parser.add_argument("--r37-input-dir", default=str(DEFAULT_R37_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--symbols", default=",".join(DEFAULT_SYMBOLS))
    parser.add_argument("--no-public-network", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    run_extended_liquidity_observation_tier_stability_calibration(
        r41_r1_input_dir=args.r41_r1_input_dir,
        r37_input_dir=args.r37_input_dir,
        output_dir=args.output_dir,
        symbols=symbols,
        allow_public_network=not args.no_public_network,
        overwrite=args.overwrite,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
