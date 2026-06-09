"""
AlSultanBot r49.2 — Institutional TCA Cost Model Builder
Strict review-only implementation.

Scope:
- Pre-trade predictive TCA using L2/OFI liquidity and information-bar volatility.
- Post-trade implementation-shortfall decomposition when execution fills are available.
- Adaptive calibration learning loop in local review memory only.

Governance:
- No private endpoints, no signed requests, no account endpoints, no orders.
- No runtime publish, no paper start, no live trading.
- No proxy pass. Missing required source artifacts block full approval.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

VERSION = "0.45.7.49-r49.2"
STEP_NAME = "Institutional TCA Cost Model Builder"

DEFAULT_CANDIDATE_INPUT = Path(
    "memory/institutional_atr_geometry_on_extended_information_bars/"
    "r48_9_r9_r1_extended_information_bar_geometry_candidates.csv"
)
DEFAULT_L2_INPUT = Path("memory/institutional_l2_ofi_review/r49_l2_ofi_liquidity_snapshot.csv")
DEFAULT_TRADE_TAPE_INPUT = Path(
    "memory/institutional_event_tape_extended_imbalance_public/"
    "r48_9_r8_r3_extended_public_agg_trades.csv"
)
DEFAULT_FILLS_INPUT = Path("memory/institutional_oesm_review/r49_oesm_execution_fills.csv")
DEFAULT_OUTPUT_DIR = Path("memory/institutional_tca_review")

REQUIRED_TCA_MODEL_COLUMNS = [
    "symbol",
    "bar_type",
    "calibration_y",
    "calibration_source",
    "sigma_daily_bps",
    "v_adv_usd_public_tape_estimate",
    "l2_available_liquidity_usd",
    "ofi_score",
    "spread_bps",
    "reference_notional_usd",
    "q_over_v_reference",
    "pretrade_market_impact_bps",
    "pretrade_spread_cross_bps",
    "pretrade_ofi_adverse_selection_bps",
    "expected_slippage_bps",
    "tca_confidence_score",
    "post_trade_calibration_available",
    "proxy_used",
]

SAFETY_FLAGS = {
    "diagnostic_only": True,
    "public_data_only": True,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "account_endpoint_used": False,
    "order_endpoint_used": False,
    "api_key_required": False,
    "api_key_used": False,
    "paper_order_created": False,
    "real_order_created": False,
    "paper_trading_started": False,
    "live_trading": False,
    "runtime_parameters_published": False,
    "runtime_publish_allowed": False,
    "replay_validation_executed": False,
    "entry_logic_changed": False,
    "exit_logic_changed": False,
    "xgb_retrained": False,
    "sizing_modified": False,
    "symbol_filtering_changed": False,
}


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def read_csv_dicts(path: Path) -> List[Dict[str, str]]:
    with path.open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv_dicts(path: Path, rows: List[Dict[str, Any]], fieldnames: Optional[List[str]] = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        ordered: List[str] = []
        seen = set()
        for row in rows:
            for key in row.keys():
                if key not in seen:
                    ordered.append(key)
                    seen.add(key)
        fieldnames = ordered
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, sort_keys=True)


def median(values: Iterable[float], default: float = 0.0) -> float:
    xs = sorted(v for v in values if math.isfinite(v))
    if not xs:
        return default
    n = len(xs)
    mid = n // 2
    if n % 2:
        return xs[mid]
    return (xs[mid - 1] + xs[mid]) / 2.0


@dataclass
class SourceStatus:
    name: str
    path: str
    present: bool
    row_count: int = 0
    schema_passed: bool = False
    failure_summary: str = ""


@dataclass
class TCAConfig:
    initial_calibration_y: float = 1.0
    calibration_ewma_alpha: float = 0.20
    minimum_tca_confidence_score: float = 0.55
    ofi_adverse_selection_multiplier_bps: float = 6.0
    default_reference_notional_usd: float = 10_000.0
    maximum_reference_liquidity_fraction: float = 0.10
    spread_cross_fraction: float = 0.50
    minimum_adv_observation_seconds: float = 30.0
    minimum_l2_snapshot_rows_per_symbol: int = 3


def square_root_market_impact_bps(
    calibration_y: float,
    sigma_daily_bps: float,
    order_notional_usd: float,
    adv_usd: float,
) -> float:
    """Institutional square-root law: I = Y * sigma_daily * sqrt(Q / V_ADV)."""
    if calibration_y < 0 or sigma_daily_bps < 0 or order_notional_usd < 0 or adv_usd <= 0:
        return 0.0
    return calibration_y * sigma_daily_bps * math.sqrt(order_notional_usd / adv_usd)


def implementation_shortfall_long_bps(
    fills: List[Dict[str, Any]],
    requested_quantity: float,
    decision_price: float,
) -> float:
    """Long-side IS excluding explicit fees: (sum(q_i p_i)-Q*p_decision)/(Q*p_decision)*1e4."""
    if requested_quantity <= 0 or decision_price <= 0:
        return 0.0
    executed_notional = sum(_safe_float(row.get("fill_quantity")) * _safe_float(row.get("fill_price")) for row in fills)
    return ((executed_notional - requested_quantity * decision_price) / (requested_quantity * decision_price)) * 10_000.0


def delay_cost_long_bps(requested_quantity: float, decision_price: float, arrival_price: float) -> float:
    if requested_quantity <= 0 or decision_price <= 0:
        return 0.0
    return ((requested_quantity * (arrival_price - decision_price)) / (requested_quantity * decision_price)) * 10_000.0


def execution_slippage_long_bps(
    fills: List[Dict[str, Any]],
    requested_quantity: float,
    decision_price: float,
    arrival_price: float,
) -> float:
    if requested_quantity <= 0 or decision_price <= 0:
        return 0.0
    executed_notional = sum(_safe_float(row.get("fill_quantity")) * _safe_float(row.get("fill_price")) for row in fills)
    return ((executed_notional - requested_quantity * arrival_price) / (requested_quantity * decision_price)) * 10_000.0


def signed_for_side(value_bps: float, side: str) -> float:
    """Make cost positive when execution is worse than decision; supports BUY/LONG and SELL/SHORT review rows."""
    side_u = (side or "BUY").upper()
    if side_u in {"SELL", "SHORT"}:
        return -value_bps
    return value_bps


def validate_candidate_rows(rows: List[Dict[str, str]]) -> Tuple[bool, str]:
    required = {"symbol", "bar_type", "median_natr_adaptive_percent", "median_effective_risk_pct"}
    if not rows:
        return False, "candidate rows missing"
    missing = required.difference(rows[0].keys())
    if missing:
        return False, f"candidate schema missing {sorted(missing)}"
    return True, ""


def validate_l2_rows(rows: List[Dict[str, str]]) -> Tuple[bool, str]:
    required = {
        "symbol",
        "snapshot_sequence",
        "available_liquidity_usd",
        "ofi_score",
        "spread_bps",
        "micro_price",
        "proxy_used",
    }
    if not rows:
        return False, "L2/OFI rows missing"
    missing = required.difference(rows[0].keys())
    if missing:
        return False, f"L2/OFI schema missing {sorted(missing)}"
    if any(str(row.get("proxy_used", "")).lower() == "true" for row in rows):
        return False, "L2/OFI proxy rows present"
    return True, ""


def validate_trade_tape_rows(rows: List[Dict[str, str]]) -> Tuple[bool, str]:
    if not rows:
        return False, "public trade tape rows missing"
    keys = set(rows[0].keys())
    required_any = [
        {"symbol", "timestamp_ms", "price", "quantity"},
        {"symbol", "event_time_ms", "price", "quantity"},
        {"symbol", "timestamp_ms", "notional_usd"},
    ]
    if not any(req.issubset(keys) for req in required_any):
        return False, "trade tape schema missing symbol/timestamp/price/quantity or notional_usd"
    return True, ""


def latest_l2_by_symbol(rows: List[Dict[str, str]]) -> Dict[str, Dict[str, str]]:
    latest: Dict[str, Dict[str, str]] = {}
    for row in rows:
        symbol = row.get("symbol", "")
        if not symbol:
            continue
        current = latest.get(symbol)
        row_seq = _safe_int(row.get("snapshot_sequence"), 0)
        cur_seq = _safe_int(current.get("snapshot_sequence"), -1) if current else -1
        if current is None or row_seq >= cur_seq:
            latest[symbol] = row
    return latest


def adv_from_public_trade_tape(rows: List[Dict[str, str]]) -> Dict[str, Dict[str, float]]:
    per_symbol: Dict[str, Dict[str, float]] = {}
    for row in rows:
        symbol = row.get("symbol", "")
        if not symbol:
            continue
        ts = _safe_float(row.get("timestamp_ms", row.get("event_time_ms", 0.0)))
        if "notional_usd" in row and row.get("notional_usd") not in (None, ""):
            notional = _safe_float(row.get("notional_usd"))
        else:
            price = _safe_float(row.get("price"))
            qty = _safe_float(row.get("quantity", row.get("qty", 0.0)))
            notional = price * qty
        item = per_symbol.setdefault(
            symbol,
            {"notional_sum": 0.0, "min_ts": float("inf"), "max_ts": 0.0, "row_count": 0.0},
        )
        item["notional_sum"] += max(0.0, notional)
        if ts > 0:
            item["min_ts"] = min(item["min_ts"], ts)
            item["max_ts"] = max(item["max_ts"], ts)
        item["row_count"] += 1.0
    result: Dict[str, Dict[str, float]] = {}
    for symbol, data in per_symbol.items():
        if data["min_ts"] == float("inf") or data["max_ts"] <= data["min_ts"]:
            observed_seconds = 0.0
        else:
            observed_seconds = max(0.001, (data["max_ts"] - data["min_ts"]) / 1000.0)
        if observed_seconds > 0:
            adv = data["notional_sum"] * (86_400.0 / observed_seconds)
        else:
            adv = 0.0
        result[symbol] = {
            "v_adv_usd_public_tape_estimate": adv,
            "observed_trade_tape_notional_usd": data["notional_sum"],
            "observed_trade_tape_seconds": observed_seconds,
            "trade_tape_row_count": data["row_count"],
        }
    return result


def derive_sigma_daily_bps(candidate_row: Dict[str, str]) -> float:
    # NATR percent is already a percent value, so convert percent to bps by multiplying by 100.
    natr_percent = _safe_float(candidate_row.get("median_natr_adaptive_percent"))
    return max(0.0, natr_percent * 100.0)


def reference_notional_for_candidate(l2_row: Dict[str, str], config: TCAConfig) -> float:
    available = _safe_float(l2_row.get("available_liquidity_usd"))
    if available > 0:
        return min(config.default_reference_notional_usd, max(100.0, available * config.maximum_reference_liquidity_fraction))
    return config.default_reference_notional_usd


def pretrade_cost_model_rows(
    candidate_rows: List[Dict[str, str]],
    l2_latest: Dict[str, Dict[str, str]],
    adv_by_symbol: Dict[str, Dict[str, float]],
    calibration_y_by_symbol: Dict[str, float],
    config: TCAConfig,
) -> Tuple[List[Dict[str, Any]], List[str]]:
    rows: List[Dict[str, Any]] = []
    blockers: List[str] = []
    for candidate in candidate_rows:
        symbol = candidate.get("symbol", "")
        bar_type = candidate.get("bar_type", "")
        l2 = l2_latest.get(symbol)
        adv = adv_by_symbol.get(symbol)
        if l2 is None:
            blockers.append(f"MISSING_L2_FOR_CANDIDATE:{symbol}:{bar_type}")
            continue
        if adv is None or adv.get("v_adv_usd_public_tape_estimate", 0.0) <= 0:
            blockers.append(f"MISSING_ADV_FROM_PUBLIC_TAPE:{symbol}:{bar_type}")
            continue
        sigma_bps = derive_sigma_daily_bps(candidate)
        v_adv = adv["v_adv_usd_public_tape_estimate"]
        q_ref = reference_notional_for_candidate(l2, config)
        calibration_y = calibration_y_by_symbol.get(symbol, config.initial_calibration_y)
        market_impact = square_root_market_impact_bps(calibration_y, sigma_bps, q_ref, v_adv)
        spread_cross = max(0.0, _safe_float(l2.get("spread_bps")) * config.spread_cross_fraction)
        ofi_score = _safe_float(l2.get("ofi_score"))
        # Adverse selection: positive buy pressure is favorable for buy urgency but can raise adverse selection
        # for passive execution; absolute pressure is cost risk in the review model.
        ofi_adverse = abs(ofi_score) * config.ofi_adverse_selection_multiplier_bps
        expected_slippage = spread_cross + market_impact + ofi_adverse
        available_liquidity = _safe_float(l2.get("available_liquidity_usd"))
        tca_confidence = 1.0
        if adv.get("observed_trade_tape_seconds", 0.0) < config.minimum_adv_observation_seconds:
            tca_confidence -= 0.25
        if _safe_float(l2.get("snapshot_sequence")) < config.minimum_l2_snapshot_rows_per_symbol:
            tca_confidence -= 0.15
        if expected_slippage <= 0:
            tca_confidence -= 0.20
        rows.append(
            {
                "symbol": symbol,
                "bar_type": bar_type,
                "calibration_y": round(calibration_y, 10),
                "calibration_source": "ADAPTIVE_POST_TRADE_CALIBRATION" if symbol in calibration_y_by_symbol else "INITIAL_PRIOR_UNCALIBRATED_REVIEW_ONLY",
                "sigma_daily_bps": round(sigma_bps, 10),
                "v_adv_usd_public_tape_estimate": round(v_adv, 8),
                "observed_trade_tape_seconds": round(adv.get("observed_trade_tape_seconds", 0.0), 6),
                "observed_trade_tape_notional_usd": round(adv.get("observed_trade_tape_notional_usd", 0.0), 8),
                "l2_available_liquidity_usd": round(available_liquidity, 8),
                "ofi_score": round(ofi_score, 10),
                "spread_bps": round(_safe_float(l2.get("spread_bps")), 10),
                "micro_price": round(_safe_float(l2.get("micro_price")), 12),
                "reference_notional_usd": round(q_ref, 8),
                "q_over_v_reference": round(q_ref / v_adv if v_adv > 0 else 0.0, 12),
                "pretrade_market_impact_bps": round(market_impact, 10),
                "pretrade_spread_cross_bps": round(spread_cross, 10),
                "pretrade_ofi_adverse_selection_bps": round(ofi_adverse, 10),
                "expected_slippage_bps": round(expected_slippage, 10),
                "tca_confidence_score": round(max(0.0, min(1.0, tca_confidence)), 4),
                "post_trade_calibration_available": symbol in calibration_y_by_symbol,
                "proxy_used": False,
            }
        )
    return rows, blockers


def build_cost_curves(model_rows: List[Dict[str, Any]], multipliers: Iterable[float] = (0.25, 0.5, 1.0, 2.0, 5.0)) -> List[Dict[str, Any]]:
    curves: List[Dict[str, Any]] = []
    for row in model_rows:
        base_q = _safe_float(row.get("reference_notional_usd"))
        sigma = _safe_float(row.get("sigma_daily_bps"))
        adv = _safe_float(row.get("v_adv_usd_public_tape_estimate"))
        y = _safe_float(row.get("calibration_y"), 1.0)
        spread = _safe_float(row.get("pretrade_spread_cross_bps"))
        ofi = _safe_float(row.get("pretrade_ofi_adverse_selection_bps"))
        for m in multipliers:
            q = base_q * m
            impact = square_root_market_impact_bps(y, sigma, q, adv)
            expected = spread + ofi + impact
            curves.append(
                {
                    "symbol": row.get("symbol"),
                    "bar_type": row.get("bar_type"),
                    "size_multiplier": m,
                    "simulated_notional_usd": round(q, 8),
                    "q_over_v": round(q / adv if adv > 0 else 0.0, 12),
                    "pretrade_market_impact_bps": round(impact, 10),
                    "expected_slippage_bps": round(expected, 10),
                    "proxy_used": False,
                }
            )
    return curves


def group_fills(rows: List[Dict[str, str]]) -> Dict[Tuple[str, str, str], List[Dict[str, str]]]:
    groups: Dict[Tuple[str, str, str], List[Dict[str, str]]] = {}
    for row in rows:
        symbol = row.get("symbol", "")
        bar_type = row.get("bar_type", "")
        order_id = row.get("order_id", row.get("review_order_id", "ORDERLESS_REVIEW"))
        if not symbol or not bar_type:
            continue
        groups.setdefault((symbol, bar_type, order_id), []).append(row)
    return groups


def validate_fills_rows(rows: List[Dict[str, str]]) -> Tuple[bool, str]:
    if not rows:
        return False, "post-trade fills missing"
    required = {
        "symbol",
        "bar_type",
        "side",
        "decision_price",
        "arrival_price",
        "requested_quantity",
        "fill_quantity",
        "fill_price",
        "fee_bps",
    }
    missing = required.difference(rows[0].keys())
    if missing:
        return False, f"post-trade fills schema missing {sorted(missing)}"
    return True, ""


def post_trade_decomposition_rows(fill_rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for (symbol, bar_type, order_id), fills in group_fills(fill_rows).items():
        first = fills[0]
        side = first.get("side", "BUY")
        requested_quantity = _safe_float(first.get("requested_quantity"))
        decision_price = _safe_float(first.get("decision_price"))
        arrival_price = _safe_float(first.get("arrival_price"))
        raw_is = implementation_shortfall_long_bps(fills, requested_quantity, decision_price)
        raw_delay = delay_cost_long_bps(requested_quantity, decision_price, arrival_price)
        raw_slippage = execution_slippage_long_bps(fills, requested_quantity, decision_price, arrival_price)
        is_bps = signed_for_side(raw_is, side)
        delay_bps = signed_for_side(raw_delay, side)
        exec_slip_bps = signed_for_side(raw_slippage, side)
        explicit_fees_bps = sum(_safe_float(row.get("fee_bps")) * (_safe_float(row.get("fill_quantity")) / requested_quantity if requested_quantity > 0 else 0.0) for row in fills)
        rows.append(
            {
                "symbol": symbol,
                "bar_type": bar_type,
                "order_id": order_id,
                "side": side.upper(),
                "requested_quantity": requested_quantity,
                "executed_quantity": round(sum(_safe_float(row.get("fill_quantity")) for row in fills), 12),
                "decision_price": decision_price,
                "arrival_price": arrival_price,
                "fill_count": len(fills),
                "implementation_shortfall_ex_fee_bps": round(is_bps, 10),
                "delay_cost_bps": round(delay_bps, 10),
                "execution_slippage_bps": round(exec_slip_bps, 10),
                "explicit_fees_bps": round(explicit_fees_bps, 10),
                "implementation_shortfall_total_bps": round(is_bps + explicit_fees_bps, 10),
                "decomposition_identity_error_bps": round((delay_bps + exec_slip_bps) - is_bps, 10),
                "post_trade_decomposition_passed": abs((delay_bps + exec_slip_bps) - is_bps) < 1e-6,
                "proxy_used": False,
            }
        )
    return rows


def adaptive_calibration_rows(
    model_rows: List[Dict[str, Any]],
    post_rows: List[Dict[str, Any]],
    config: TCAConfig,
) -> Tuple[List[Dict[str, Any]], Dict[str, float]]:
    by_key = {(row["symbol"], row["bar_type"]): row for row in model_rows}
    calibrations: List[Dict[str, Any]] = []
    y_by_symbol_samples: Dict[str, List[float]] = {}
    for post in post_rows:
        key = (str(post.get("symbol")), str(post.get("bar_type")))
        pre = by_key.get(key)
        if not pre:
            continue
        predicted_impact = max(1e-9, _safe_float(pre.get("pretrade_market_impact_bps")))
        realized_implicit = max(0.0, _safe_float(post.get("delay_cost_bps")) + _safe_float(post.get("execution_slippage_bps")))
        prior_y = _safe_float(pre.get("calibration_y"), config.initial_calibration_y)
        raw_ratio = realized_implicit / predicted_impact if predicted_impact > 0 else 1.0
        clipped_ratio = min(3.0, max(0.25, raw_ratio))
        updated_y = (1.0 - config.calibration_ewma_alpha) * prior_y + config.calibration_ewma_alpha * prior_y * clipped_ratio
        y_by_symbol_samples.setdefault(key[0], []).append(updated_y)
        calibrations.append(
            {
                "symbol": key[0],
                "bar_type": key[1],
                "prior_y": round(prior_y, 10),
                "predicted_impact_bps": round(predicted_impact, 10),
                "realized_implicit_cost_bps": round(realized_implicit, 10),
                "prediction_error_bps": round(realized_implicit - predicted_impact, 10),
                "raw_calibration_ratio": round(raw_ratio, 10),
                "clipped_calibration_ratio": round(clipped_ratio, 10),
                "updated_y_review_only": round(updated_y, 10),
                "runtime_publish_allowed": False,
                "proxy_used": False,
            }
        )
    y_by_symbol = {symbol: median(samples, config.initial_calibration_y) for symbol, samples in y_by_symbol_samples.items()}
    return calibrations, y_by_symbol


def source_status_for(path: Path, name: str, validator) -> Tuple[SourceStatus, List[Dict[str, str]]]:
    if not path.exists():
        return SourceStatus(name=name, path=str(path), present=False, failure_summary=f"REQUIRED_ARTIFACT_MISSING:{name}:{path}"), []
    rows = read_csv_dicts(path)
    ok, failure = validator(rows)
    return SourceStatus(name=name, path=str(path), present=True, row_count=len(rows), schema_passed=ok, failure_summary=failure), rows


def write_blocked_contracts(output_dir: Path, source_blockers: List[str]) -> Dict[str, Path]:
    paths = {
        "cost_model_path": output_dir / "r49_tca_cost_model.csv",
        "pretrade_path": output_dir / "r49_2_pre_trade_predictive_costs.csv",
        "posttrade_path": output_dir / "r49_2_post_trade_is_decomposition.csv",
        "calibration_path": output_dir / "r49_2_adaptive_calibration_review.csv",
        "cost_curve_path": output_dir / "r49_2_pre_trade_cost_curves.csv",
        "feed_contract_path": output_dir / "r49_2_tca_feed_contract.csv",
        "contract_audit_path": output_dir / "r49_2_tca_contract_audit.csv",
    }
    write_csv_dicts(paths["cost_model_path"], [], REQUIRED_TCA_MODEL_COLUMNS)
    write_csv_dicts(paths["pretrade_path"], [], REQUIRED_TCA_MODEL_COLUMNS)
    write_csv_dicts(paths["posttrade_path"], [], [
        "symbol", "bar_type", "order_id", "side", "requested_quantity", "executed_quantity", "decision_price", "arrival_price", "fill_count", "implementation_shortfall_ex_fee_bps", "delay_cost_bps", "execution_slippage_bps", "explicit_fees_bps", "implementation_shortfall_total_bps", "decomposition_identity_error_bps", "post_trade_decomposition_passed", "proxy_used"
    ])
    write_csv_dicts(paths["calibration_path"], [], [
        "symbol", "bar_type", "prior_y", "predicted_impact_bps", "realized_implicit_cost_bps", "prediction_error_bps", "raw_calibration_ratio", "clipped_calibration_ratio", "updated_y_review_only", "runtime_publish_allowed", "proxy_used"
    ])
    write_csv_dicts(paths["cost_curve_path"], [], [
        "symbol", "bar_type", "size_multiplier", "simulated_notional_usd", "q_over_v", "pretrade_market_impact_bps", "expected_slippage_bps", "proxy_used"
    ])
    write_csv_dicts(paths["feed_contract_path"], [
        {
            "consumer": "CostDragEngine",
            "provided": False,
            "proxy_used": False,
            "runtime_publish_allowed": False,
            "order_creation_allowed": False,
            "failure_summary": source_blockers,
        },
        {
            "consumer": "DynamicSizing",
            "provided": False,
            "proxy_used": False,
            "runtime_publish_allowed": False,
            "order_creation_allowed": False,
            "failure_summary": source_blockers,
        },
        {
            "consumer": "OESMReview",
            "provided": False,
            "proxy_used": False,
            "runtime_publish_allowed": False,
            "order_creation_allowed": False,
            "failure_summary": source_blockers,
        },
    ])
    return paths


def build_contract_audit(
    source_statuses: List[SourceStatus],
    model_rows: List[Dict[str, Any]],
    post_rows: List[Dict[str, Any]],
    calibration_rows: List[Dict[str, Any]],
    pretrade_passed: bool,
    posttrade_ready: bool,
    full_passed: bool,
) -> List[Dict[str, Any]]:
    audit: List[Dict[str, Any]] = []
    status_by_name = {s.name: s for s in source_statuses}
    def add(name: str, passed: bool, failure: str = "") -> None:
        audit.append({"check_name": name, "passed": passed, "failure_summary": "" if passed else failure})
    for src in source_statuses:
        add(f"{src.name}_present", src.present, src.failure_summary)
        if src.present:
            add(f"{src.name}_schema_valid", src.schema_passed, src.failure_summary)
    add("pre_trade_predictive_cost_engine_created", len(model_rows) > 0, "no pre-trade TCA rows")
    add("square_root_market_impact_created", all(_safe_float(r.get("pretrade_market_impact_bps")) >= 0 for r in model_rows) and len(model_rows) > 0, "market impact unavailable")
    add("l2_ofi_liquidity_integrated", status_by_name.get("l2_ofi_liquidity_snapshot", SourceStatus("", "", False)).schema_passed, "L2/OFI not integrated")
    add("information_bar_volatility_integrated", len(model_rows) > 0 and all(_safe_float(r.get("sigma_daily_bps")) > 0 for r in model_rows), "sigma_daily_bps missing")
    add("post_trade_decomposition_engine_available", True, "")
    add("post_trade_fills_present_for_full_tca", posttrade_ready, "post-trade execution fills missing; full TCA calibration blocked")
    add("implementation_shortfall_decomposition_created_when_fills_present", (not posttrade_ready) or len(post_rows) > 0, "no IS decomposition rows")
    add("adaptive_calibration_loop_available", True, "")
    add("adaptive_calibration_executed_when_fills_present", (not posttrade_ready) or len(calibration_rows) > 0, "no adaptive calibration rows")
    add("no_proxy_used", not any(str(r.get("proxy_used", "False")).lower() == "true" for r in model_rows + post_rows + calibration_rows), "proxy row detected")
    add("tca_cost_model_artifact_created", len(model_rows) > 0, "r49_tca_cost_model.csv empty")
    add("pre_trade_tca_passed", pretrade_passed, "pre-trade TCA sources incomplete")
    add("full_tca_passed", full_passed, "full TCA requires post-trade fills and calibration")
    add("private_endpoint_not_used", True, "")
    add("orders_not_created", True, "")
    add("runtime_publish_not_allowed", True, "")
    return audit


def run_institutional_tca_cost_model_builder(
    candidate_input: Path = DEFAULT_CANDIDATE_INPUT,
    l2_input: Path = DEFAULT_L2_INPUT,
    trade_tape_input: Path = DEFAULT_TRADE_TAPE_INPUT,
    fills_input: Path = DEFAULT_FILLS_INPUT,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
    config: Optional[TCAConfig] = None,
) -> Dict[str, Any]:
    config = config or TCAConfig()
    output_dir.mkdir(parents=True, exist_ok=True)

    candidate_status, candidate_rows = source_status_for(candidate_input, "r9_geometry_candidates", validate_candidate_rows)
    l2_status, l2_rows = source_status_for(l2_input, "l2_ofi_liquidity_snapshot", validate_l2_rows)
    trade_status, trade_rows = source_status_for(trade_tape_input, "public_trade_tape_for_adv", validate_trade_tape_rows)

    fills_present = fills_input.exists()
    fills_rows: List[Dict[str, str]] = []
    fills_status = SourceStatus(name="post_trade_execution_fills", path=str(fills_input), present=fills_present)
    if fills_present:
        fills_rows = read_csv_dicts(fills_input)
        ok, failure = validate_fills_rows(fills_rows)
        fills_status.row_count = len(fills_rows)
        fills_status.schema_passed = ok
        fills_status.failure_summary = failure
    else:
        fills_status.failure_summary = f"OPTIONAL_FOR_PRETRADE_BUT_REQUIRED_FOR_FULL_TCA:{fills_input}"

    source_statuses = [candidate_status, l2_status, trade_status, fills_status]
    required_source_failures = [
        s.failure_summary for s in [candidate_status, l2_status, trade_status] if not (s.present and s.schema_passed)
    ]

    paths = {
        "report_path": output_dir / "r49_2_tca_cost_model_report.json",
        "cost_model_path": output_dir / "r49_tca_cost_model.csv",
        "pretrade_path": output_dir / "r49_2_pre_trade_predictive_costs.csv",
        "posttrade_path": output_dir / "r49_2_post_trade_is_decomposition.csv",
        "calibration_path": output_dir / "r49_2_adaptive_calibration_review.csv",
        "cost_curve_path": output_dir / "r49_2_pre_trade_cost_curves.csv",
        "feed_contract_path": output_dir / "r49_2_tca_feed_contract.csv",
        "contract_audit_path": output_dir / "r49_2_tca_contract_audit.csv",
        "calibration_state_path": output_dir / "r49_2_tca_calibration_state_review.json",
    }

    if required_source_failures:
        write_blocked_contracts(output_dir, required_source_failures)
        audit_rows = build_contract_audit(source_statuses, [], [], [], False, fills_status.present and fills_status.schema_passed, False)
        write_csv_dicts(paths["contract_audit_path"], audit_rows, ["check_name", "passed", "failure_summary"])
        failure_count = sum(1 for row in audit_rows if not row.get("passed"))
        report = {
            **SAFETY_FLAGS,
            "version": VERSION,
            "step_name": STEP_NAME,
            "r49_2_status": "INSTITUTIONAL_TCA_COST_MODEL_BUILDER_COMPLETED",
            "r49_2_decision": "INSTITUTIONAL_TCA_BLOCKED_REQUIRED_SOURCE_ARTIFACTS_NO_PROXY_PASS",
            "r49_2_pre_trade_passed": False,
            "r49_2_full_tca_passed": False,
            "source_ready": False,
            "required_source_failure_count": len(required_source_failures),
            "source_blockers": required_source_failures,
            "pretrade_row_count": 0,
            "posttrade_decomposition_row_count": 0,
            "adaptive_calibration_row_count": 0,
            "tca_cost_model_row_count": 0,
            "contract_audit_failure_count": failure_count,
            "proxy_used_count": 0,
            "output_dir": str(output_dir),
            **{k: str(v) for k, v in paths.items()},
        }
        write_json(paths["report_path"], report)
        if progress:
            print("r49_2_status=" + report["r49_2_status"])
            print("r49_2_decision=" + report["r49_2_decision"])
            print("source_blockers=" + str(required_source_failures))
        return report

    l2_latest = latest_l2_by_symbol(l2_rows)
    adv_by_symbol = adv_from_public_trade_tape(trade_rows)
    post_rows: List[Dict[str, Any]] = []
    calibration_rows: List[Dict[str, Any]] = []
    y_by_symbol: Dict[str, float] = {}
    posttrade_ready = fills_status.present and fills_status.schema_passed

    # First pass with initial Y. If fills exist, update calibration and rebuild pretrade rows with new review-only Y.
    initial_model_rows, model_blockers = pretrade_cost_model_rows(candidate_rows, l2_latest, adv_by_symbol, {}, config)
    if posttrade_ready:
        post_rows = post_trade_decomposition_rows(fills_rows)
        calibration_rows, y_by_symbol = adaptive_calibration_rows(initial_model_rows, post_rows, config)
        model_rows, model_blockers = pretrade_cost_model_rows(candidate_rows, l2_latest, adv_by_symbol, y_by_symbol, config)
    else:
        model_rows = initial_model_rows

    pretrade_passed = len(model_rows) > 0 and not model_blockers
    full_tca_passed = pretrade_passed and posttrade_ready and len(post_rows) > 0 and len(calibration_rows) > 0

    cost_curves = build_cost_curves(model_rows)
    write_csv_dicts(paths["cost_model_path"], model_rows, REQUIRED_TCA_MODEL_COLUMNS + [
        "observed_trade_tape_seconds", "observed_trade_tape_notional_usd", "micro_price"
    ])
    write_csv_dicts(paths["pretrade_path"], model_rows, REQUIRED_TCA_MODEL_COLUMNS + [
        "observed_trade_tape_seconds", "observed_trade_tape_notional_usd", "micro_price"
    ])
    write_csv_dicts(paths["posttrade_path"], post_rows, [
        "symbol", "bar_type", "order_id", "side", "requested_quantity", "executed_quantity", "decision_price", "arrival_price", "fill_count", "implementation_shortfall_ex_fee_bps", "delay_cost_bps", "execution_slippage_bps", "explicit_fees_bps", "implementation_shortfall_total_bps", "decomposition_identity_error_bps", "post_trade_decomposition_passed", "proxy_used"
    ])
    write_csv_dicts(paths["calibration_path"], calibration_rows, [
        "symbol", "bar_type", "prior_y", "predicted_impact_bps", "realized_implicit_cost_bps", "prediction_error_bps", "raw_calibration_ratio", "clipped_calibration_ratio", "updated_y_review_only", "runtime_publish_allowed", "proxy_used"
    ])
    write_csv_dicts(paths["cost_curve_path"], cost_curves, [
        "symbol", "bar_type", "size_multiplier", "simulated_notional_usd", "q_over_v", "pretrade_market_impact_bps", "expected_slippage_bps", "proxy_used"
    ])
    write_csv_dicts(paths["feed_contract_path"], [
        {
            "consumer": "CostDragEngine",
            "provided": pretrade_passed,
            "proxy_used": False,
            "runtime_publish_allowed": False,
            "order_creation_allowed": False,
            "failure_summary": model_blockers,
        },
        {
            "consumer": "DynamicSizing",
            "provided": pretrade_passed,
            "proxy_used": False,
            "runtime_publish_allowed": False,
            "order_creation_allowed": False,
            "failure_summary": model_blockers,
        },
        {
            "consumer": "OESMReview",
            "provided": pretrade_passed,
            "proxy_used": False,
            "runtime_publish_allowed": False,
            "order_creation_allowed": False,
            "failure_summary": model_blockers,
        },
    ], ["consumer", "provided", "proxy_used", "runtime_publish_allowed", "order_creation_allowed", "failure_summary"])

    calibration_state = {
        "version": VERSION,
        "runtime_publish_allowed": False,
        "adaptive_calibration_executed": bool(calibration_rows),
        "post_trade_fills_available": posttrade_ready,
        "calibration_y_by_symbol_review_only": {k: round(v, 10) for k, v in y_by_symbol.items()},
    }
    write_json(paths["calibration_state_path"], calibration_state)

    audit_rows = build_contract_audit(source_statuses, model_rows, post_rows, calibration_rows, pretrade_passed, posttrade_ready, full_tca_passed)
    if model_blockers:
        for blocker in model_blockers:
            audit_rows.append({"check_name": "candidate_model_blocker", "passed": False, "failure_summary": blocker})
    write_csv_dicts(paths["contract_audit_path"], audit_rows, ["check_name", "passed", "failure_summary"])
    failure_count = sum(1 for row in audit_rows if str(row.get("passed")) != "True" and row.get("passed") is not True)

    if not pretrade_passed:
        decision = "INSTITUTIONAL_TCA_BLOCKED_PRE_TRADE_MODEL_INCOMPLETE_NO_PROXY_PASS"
    elif not full_tca_passed:
        decision = "INSTITUTIONAL_TCA_PRE_TRADE_COST_MODEL_READY_POST_TRADE_CALIBRATION_BLOCKED_NO_FILLS"
    else:
        decision = "INSTITUTIONAL_TCA_FULL_COST_MODEL_READY_FOR_R49_STRICT_COST_DRAG_NO_RUNTIME_CHANGE"

    proxy_count = sum(1 for row in model_rows + post_rows + calibration_rows if str(row.get("proxy_used", "False")).lower() == "true")
    report = {
        **SAFETY_FLAGS,
        "version": VERSION,
        "step_name": STEP_NAME,
        "r49_2_status": "INSTITUTIONAL_TCA_COST_MODEL_BUILDER_COMPLETED",
        "r49_2_decision": decision,
        "r49_2_pre_trade_passed": pretrade_passed,
        "r49_2_full_tca_passed": full_tca_passed,
        "source_ready": pretrade_passed,
        "required_source_failure_count": 0,
        "source_blockers": [],
        "model_blocker_count": len(model_blockers),
        "model_blockers": model_blockers,
        "candidate_row_count": len(candidate_rows),
        "l2_row_count": len(l2_rows),
        "public_trade_tape_row_count": len(trade_rows),
        "post_trade_fill_row_count": len(fills_rows),
        "post_trade_fills_available": posttrade_ready,
        "pretrade_row_count": len(model_rows),
        "posttrade_decomposition_row_count": len(post_rows),
        "adaptive_calibration_row_count": len(calibration_rows),
        "tca_cost_model_row_count": len(model_rows),
        "edge_cost_curve_row_count": len(cost_curves),
        "contract_audit_failure_count": failure_count,
        "proxy_used_count": proxy_count,
        "pre_trade_predictive_cost_engine_created": len(model_rows) > 0,
        "square_root_market_impact_created": len(model_rows) > 0,
        "implementation_shortfall_decomposition_created": bool(post_rows),
        "adaptive_calibration_learning_loop_created": True,
        "adaptive_calibration_executed": bool(calibration_rows),
        "post_trade_decomposition_required_for_full_tca": True,
        "calibration_runtime_publish_allowed": False,
        "output_dir": str(output_dir),
        **{k: str(v) for k, v in paths.items()},
    }
    write_json(paths["report_path"], report)
    if progress:
        print("r49_2_status=" + report["r49_2_status"])
        print("r49_2_decision=" + report["r49_2_decision"])
        print("r49_2_pre_trade_passed=" + str(pretrade_passed))
        print("r49_2_full_tca_passed=" + str(full_tca_passed))
        print("pretrade_row_count=" + str(len(model_rows)))
        print("posttrade_decomposition_row_count=" + str(len(post_rows)))
        print("adaptive_calibration_row_count=" + str(len(calibration_rows)))
        print("proxy_used_count=" + str(proxy_count))
        print("report_path=" + str(paths["report_path"]))
    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="r49.2 Institutional TCA Cost Model Builder")
    parser.add_argument("--candidate-input", default=str(DEFAULT_CANDIDATE_INPUT))
    parser.add_argument("--l2-input", default=str(DEFAULT_L2_INPUT))
    parser.add_argument("--trade-tape-input", default=str(DEFAULT_TRADE_TAPE_INPUT))
    parser.add_argument("--fills-input", default=str(DEFAULT_FILLS_INPUT))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    run_institutional_tca_cost_model_builder(
        candidate_input=Path(args.candidate_input),
        l2_input=Path(args.l2_input),
        trade_tape_input=Path(args.trade_tape_input),
        fills_input=Path(args.fills_input),
        output_dir=Path(args.output_dir),
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
