"""r49.0-r1 Institutional Cost-Drag Engine Strict Completion.

Review-only implementation. It never sends orders, never reads private account data,
and never substitutes missing L2/OFI, TCA, or dynamic-sizing inputs with proxy values.
"""
from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple


REQUIRED_CANDIDATE_COLUMNS = {
    "symbol",
    "bar_type",
    "median_effective_risk_pct",
    "median_break_even_win_rate_percent",
}
REQUIRED_L2_OFI_COLUMNS = {
    "symbol",
    "available_liquidity_usd",
    "ofi_score",
    "spread_bps",
}
REQUIRED_TCA_COLUMNS = {
    "symbol",
    "expected_slippage_bps",
    "realized_slippage_bps_ema",
    "tca_confidence_score",
}
REQUIRED_SIZING_COLUMNS = {
    "symbol",
    "bar_type",
    "proposed_notional_usd",
    "reward_gross_bps",
    "risk_gross_bps",
    "holding_period_hours",
    "funding_rate_bps_per_hour",
}


@dataclass(frozen=True)
class StrictCostDragConfig:
    fee_bps_per_side: float = 10.0
    market_impact_gamma_bps: float = 45.0
    safety_cost_buffer_bps: float = 0.0
    mve_warning_ratio: float = 0.15
    mve_reject_ratio: float = 0.20
    minimum_net_r_multiple: float = 1.10
    max_ofi_adverse_score: float = -0.35
    max_spread_bps: float = 20.0
    max_funding_cost_bps: float = 15.0
    minimum_tca_confidence_score: float = 0.55


def read_csv_rows(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            return []
        return [dict(row) for row in reader]


def write_csv_rows(path: Path, rows: Sequence[Mapping[str, object]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fieldnames})


def _float(value: object, default: Optional[float] = None) -> float:
    try:
        if value is None or value == "":
            if default is None:
                raise ValueError("missing numeric value")
            return float(default)
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"invalid numeric value: {value!r}") from exc


def validate_required_columns(rows: Sequence[Mapping[str, object]], required: Iterable[str], label: str) -> List[str]:
    failures: List[str] = []
    if not rows:
        failures.append(f"{label}_EMPTY")
        return failures
    observed = set(rows[0].keys())
    missing = sorted(set(required) - observed)
    if missing:
        failures.append(f"{label}_MISSING_COLUMNS:{','.join(missing)}")
    return failures


def validate_required_artifacts(paths: Mapping[str, Path]) -> List[str]:
    failures: List[str] = []
    for name, path in paths.items():
        if not path.exists():
            failures.append(f"REQUIRED_ARTIFACT_MISSING:{name}:{path}")
        elif path.stat().st_size == 0:
            failures.append(f"REQUIRED_ARTIFACT_EMPTY:{name}:{path}")
    return failures


def index_latest_by_symbol(rows: Sequence[Mapping[str, object]], label: str) -> Dict[str, Mapping[str, object]]:
    indexed: Dict[str, Mapping[str, object]] = {}
    for row in rows:
        symbol = str(row.get("symbol", "")).strip().upper()
        if not symbol:
            raise ValueError(f"{label}_ROW_WITHOUT_SYMBOL")
        indexed[symbol] = row
    return indexed


def index_sizing(rows: Sequence[Mapping[str, object]]) -> Dict[Tuple[str, str], Mapping[str, object]]:
    indexed: Dict[Tuple[str, str], Mapping[str, object]] = {}
    for row in rows:
        symbol = str(row.get("symbol", "")).strip().upper()
        bar_type = str(row.get("bar_type", "")).strip()
        if not symbol or not bar_type:
            raise ValueError("SIZING_ROW_WITHOUT_SYMBOL_OR_BAR_TYPE")
        indexed[(symbol, bar_type)] = row
    return indexed


def total_friction_bps(
    *,
    proposed_notional_usd: float,
    available_liquidity_usd: float,
    fee_bps_per_side: float,
    expected_slippage_bps: float,
    funding_rate_bps_per_hour: float,
    holding_period_hours: float,
    market_impact_gamma_bps: float,
    safety_cost_buffer_bps: float,
) -> Dict[str, float]:
    if proposed_notional_usd <= 0:
        raise ValueError("proposed_notional_usd must be positive")
    if available_liquidity_usd <= 0:
        raise ValueError("available_liquidity_usd must be positive")
    if holding_period_hours < 0:
        raise ValueError("holding_period_hours must be non-negative")

    fee_round_trip_bps = 2.0 * fee_bps_per_side
    q_over_v = proposed_notional_usd / available_liquidity_usd
    market_impact_bps = market_impact_gamma_bps * math.sqrt(max(q_over_v, 0.0))
    funding_time_decay_bps = funding_rate_bps_per_hour * holding_period_hours
    total_bps = (
        fee_round_trip_bps
        + expected_slippage_bps
        + market_impact_bps
        + funding_time_decay_bps
        + safety_cost_buffer_bps
    )
    return {
        "fee_round_trip_bps": fee_round_trip_bps,
        "expected_slippage_bps": expected_slippage_bps,
        "market_impact_bps": market_impact_bps,
        "funding_time_decay_bps": funding_time_decay_bps,
        "safety_cost_buffer_bps": safety_cost_buffer_bps,
        "total_friction_bps": total_bps,
        "q_over_v": q_over_v,
    }


def calculate_cost_drag_metrics(
    *,
    reward_gross_bps: float,
    risk_gross_bps: float,
    total_friction_bps_value: float,
) -> Dict[str, float]:
    if reward_gross_bps <= 0:
        raise ValueError("reward_gross_bps must be positive")
    if risk_gross_bps <= 0:
        raise ValueError("risk_gross_bps must be positive")
    rho_cost = total_friction_bps_value / reward_gross_bps
    net_r_multiple = (reward_gross_bps - total_friction_bps_value) / (risk_gross_bps + total_friction_bps_value)
    cost_r = total_friction_bps_value / risk_gross_bps
    return {
        "rho_cost": rho_cost,
        "net_r_multiple": net_r_multiple,
        "cost_r": cost_r,
    }


def preflight_gate(
    *,
    rho_cost: float,
    net_r_multiple: float,
    ofi_score: float,
    spread_bps: float,
    funding_time_decay_bps: float,
    tca_confidence_score: float,
    config: StrictCostDragConfig,
) -> Tuple[str, List[str]]:
    reasons: List[str] = []
    if rho_cost > config.mve_reject_ratio:
        reasons.append("RED_LIGHT_MARGINAL_EDGE_COST_DRAG_ABOVE_20_PERCENT")
    elif rho_cost > config.mve_warning_ratio:
        reasons.append("AMBER_COST_DRAG_ABOVE_15_PERCENT")
    if net_r_multiple < config.minimum_net_r_multiple:
        reasons.append("NET_R_MULTIPLE_BELOW_MINIMUM")
    if ofi_score < config.max_ofi_adverse_score:
        reasons.append("ADVERSE_L2_OFI_SCORE")
    if spread_bps > config.max_spread_bps:
        reasons.append("SPREAD_ABOVE_MAXIMUM")
    if funding_time_decay_bps > config.max_funding_cost_bps:
        reasons.append("FUNDING_TIME_DECAY_ABOVE_MAXIMUM")
    if tca_confidence_score < config.minimum_tca_confidence_score:
        reasons.append("TCA_CONFIDENCE_BELOW_MINIMUM")

    if any(reason.startswith("RED_LIGHT") for reason in reasons):
        return "RED_LIGHT_MARGINAL_EDGE", reasons
    if reasons:
        return "AMBER_LIGHT_REVIEW_ONLY", reasons
    return "GREEN_LIGHT_REVIEW_ONLY", ["MVE_AND_NET_R_AND_L2_TCA_CHECKS_PASSED"]


def build_preflight_rows(
    *,
    candidate_rows: Sequence[Mapping[str, object]],
    l2_rows: Sequence[Mapping[str, object]],
    tca_rows: Sequence[Mapping[str, object]],
    sizing_rows: Sequence[Mapping[str, object]],
    config: StrictCostDragConfig,
) -> List[Dict[str, object]]:
    l2_by_symbol = index_latest_by_symbol(l2_rows, "L2_OFI")
    tca_by_symbol = index_latest_by_symbol(tca_rows, "TCA")
    sizing_by_symbol_bar = index_sizing(sizing_rows)
    output: List[Dict[str, object]] = []

    for candidate in candidate_rows:
        symbol = str(candidate.get("symbol", "")).strip().upper()
        bar_type = str(candidate.get("bar_type", "")).strip()
        if not symbol or not bar_type:
            continue
        source_status: List[str] = []
        l2 = l2_by_symbol.get(symbol)
        tca = tca_by_symbol.get(symbol)
        sizing = sizing_by_symbol_bar.get((symbol, bar_type))
        if l2 is None:
            source_status.append("MISSING_L2_OFI_FOR_SYMBOL")
        if tca is None:
            source_status.append("MISSING_TCA_FOR_SYMBOL")
        if sizing is None:
            source_status.append("MISSING_DYNAMIC_SIZING_FOR_SYMBOL_BAR_TYPE")
        if source_status:
            output.append({
                "symbol": symbol,
                "bar_type": bar_type,
                "preflight_gate": "BLOCKED_REQUIRED_SOURCE_MISSING",
                "gate_reasons": source_status,
                "proxy_used": False,
                "green_light_allowed": False,
            })
            continue

        proposed_notional_usd = _float(sizing.get("proposed_notional_usd"))
        available_liquidity_usd = _float(l2.get("available_liquidity_usd"))
        expected_slippage_bps = _float(tca.get("expected_slippage_bps"))
        holding_period_hours = _float(sizing.get("holding_period_hours"))
        funding_rate_bps_per_hour = _float(sizing.get("funding_rate_bps_per_hour"))
        reward_gross_bps = _float(sizing.get("reward_gross_bps"))
        risk_gross_bps = _float(sizing.get("risk_gross_bps"))
        spread_bps = _float(l2.get("spread_bps"))
        ofi_score = _float(l2.get("ofi_score"))
        tca_confidence_score = _float(tca.get("tca_confidence_score"))

        friction = total_friction_bps(
            proposed_notional_usd=proposed_notional_usd,
            available_liquidity_usd=available_liquidity_usd,
            fee_bps_per_side=config.fee_bps_per_side,
            expected_slippage_bps=expected_slippage_bps,
            funding_rate_bps_per_hour=funding_rate_bps_per_hour,
            holding_period_hours=holding_period_hours,
            market_impact_gamma_bps=config.market_impact_gamma_bps,
            safety_cost_buffer_bps=config.safety_cost_buffer_bps,
        )
        metrics = calculate_cost_drag_metrics(
            reward_gross_bps=reward_gross_bps,
            risk_gross_bps=risk_gross_bps,
            total_friction_bps_value=friction["total_friction_bps"],
        )
        gate, reasons = preflight_gate(
            rho_cost=metrics["rho_cost"],
            net_r_multiple=metrics["net_r_multiple"],
            ofi_score=ofi_score,
            spread_bps=spread_bps,
            funding_time_decay_bps=friction["funding_time_decay_bps"],
            tca_confidence_score=tca_confidence_score,
            config=config,
        )
        output.append({
            "symbol": symbol,
            "bar_type": bar_type,
            "proposed_notional_usd": round(proposed_notional_usd, 8),
            "available_liquidity_usd": round(available_liquidity_usd, 8),
            "q_over_v": round(friction["q_over_v"], 12),
            "fee_round_trip_bps": round(friction["fee_round_trip_bps"], 8),
            "expected_slippage_bps": round(friction["expected_slippage_bps"], 8),
            "market_impact_bps": round(friction["market_impact_bps"], 8),
            "funding_time_decay_bps": round(friction["funding_time_decay_bps"], 8),
            "safety_cost_buffer_bps": round(friction["safety_cost_buffer_bps"], 8),
            "total_friction_bps": round(friction["total_friction_bps"], 8),
            "reward_gross_bps": round(reward_gross_bps, 8),
            "risk_gross_bps": round(risk_gross_bps, 8),
            "rho_cost": round(metrics["rho_cost"], 12),
            "net_r_multiple": round(metrics["net_r_multiple"], 12),
            "cost_r": round(metrics["cost_r"], 12),
            "ofi_score": round(ofi_score, 8),
            "spread_bps": round(spread_bps, 8),
            "tca_confidence_score": round(tca_confidence_score, 8),
            "preflight_gate": gate,
            "gate_reasons": reasons,
            "proxy_used": False,
            "green_light_allowed": gate == "GREEN_LIGHT_REVIEW_ONLY",
        })
    return output


def build_edge_decay_rows(
    *,
    base_preflight_rows: Sequence[Mapping[str, object]],
    multipliers: Sequence[float] = (0.25, 0.5, 1.0, 2.0, 5.0),
    config: StrictCostDragConfig,
) -> List[Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    for base in base_preflight_rows:
        if str(base.get("preflight_gate")) == "BLOCKED_REQUIRED_SOURCE_MISSING":
            continue
        proposed = _float(base.get("proposed_notional_usd"))
        liquidity = _float(base.get("available_liquidity_usd"))
        slippage = _float(base.get("expected_slippage_bps"))
        funding = _float(base.get("funding_time_decay_bps"))
        reward = _float(base.get("reward_gross_bps"))
        risk = _float(base.get("risk_gross_bps"))
        for multiplier in multipliers:
            q = proposed * multiplier
            friction = total_friction_bps(
                proposed_notional_usd=q,
                available_liquidity_usd=liquidity,
                fee_bps_per_side=config.fee_bps_per_side,
                expected_slippage_bps=slippage,
                funding_rate_bps_per_hour=0.0,
                holding_period_hours=0.0,
                market_impact_gamma_bps=config.market_impact_gamma_bps,
                safety_cost_buffer_bps=funding + config.safety_cost_buffer_bps,
            )
            metrics = calculate_cost_drag_metrics(
                reward_gross_bps=reward,
                risk_gross_bps=risk,
                total_friction_bps_value=friction["total_friction_bps"],
            )
            rows.append({
                "symbol": base.get("symbol"),
                "bar_type": base.get("bar_type"),
                "size_multiplier": multiplier,
                "simulated_notional_usd": round(q, 8),
                "q_over_v": round(friction["q_over_v"], 12),
                "total_friction_bps": round(friction["total_friction_bps"], 8),
                "rho_cost": round(metrics["rho_cost"], 12),
                "net_r_multiple": round(metrics["net_r_multiple"], 12),
                "cost_r": round(metrics["cost_r"], 12),
                "edge_decay_reject": metrics["rho_cost"] > config.mve_reject_ratio,
            })
    return rows


def build_stop_risk_cost_contract_rows(preflight_rows: Sequence[Mapping[str, object]]) -> List[Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    for row in preflight_rows:
        if row.get("preflight_gate") == "BLOCKED_REQUIRED_SOURCE_MISSING":
            rows.append({
                "symbol": row.get("symbol"),
                "bar_type": row.get("bar_type"),
                "contract_status": "BLOCKED_REQUIRED_SOURCE_MISSING",
                "effective_risk_source": "dynamic_sizing_required",
                "cost_source_attribution_complete": False,
                "stop_validity_contract_passed": False,
                "failure_summary": row.get("gate_reasons"),
            })
            continue
        rho = _float(row.get("rho_cost"))
        cost_r = _float(row.get("cost_r"))
        net_r = _float(row.get("net_r_multiple"))
        rows.append({
            "symbol": row.get("symbol"),
            "bar_type": row.get("bar_type"),
            "contract_status": "PASSED" if row.get("preflight_gate") == "GREEN_LIGHT_REVIEW_ONLY" else "REVIEW_OR_REJECT",
            "effective_risk_source": "dynamic_sizing_input_risk_gross_bps",
            "cost_source_attribution_complete": True,
            "fee_component_present": True,
            "tca_slippage_component_present": True,
            "l2_market_impact_component_present": True,
            "funding_component_present": True,
            "rho_cost": rho,
            "cost_r": cost_r,
            "net_r_multiple": net_r,
            "stop_validity_contract_passed": bool(cost_r <= 0.65 and net_r >= 1.10),
            "failure_summary": row.get("gate_reasons"),
        })
    return rows
