"""r49.0-r1 OESM review-only state machine contracts.

The module models institutional execution-hand behaviour without creating orders or
querying private account data. It produces review contracts for partial fills,
unknown order states, rate-limit prioritisation, and margin/funding health.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Mapping, Sequence, Tuple


OESM_STATES = [
    "PREFLIGHT_BLOCKED",
    "PREFLIGHT_GREEN_REVIEW_ONLY",
    "ORDER_INTENT_CREATED_REVIEW_ONLY",
    "SUBMITTED_REVIEW_ONLY",
    "ACKED_REVIEW_ONLY",
    "PARTIALLY_FILLED_REVIEW_ONLY",
    "CANCEL_REST_REVIEW_ONLY",
    "RECONCILE_REVIEW_ONLY",
    "FILLED_REVIEW_ONLY",
    "EXPIRED_REVIEW_ONLY",
    "FAILED_REVIEW_ONLY",
    "RISK_REDUCE_REVIEW_ONLY",
    "CLOSED_REVIEW_ONLY",
]


@dataclass(frozen=True)
class OESMConfig:
    max_edge_drift_bps_after_partial_fill: float = 8.0
    min_partial_fill_ratio_to_keep_working: float = 0.75
    rate_limit_watch_threshold_pct: float = 70.0
    rate_limit_throttle_threshold_pct: float = 85.0
    rate_limit_exit_only_threshold_pct: float = 95.0
    max_margin_ratio_pct: float = 55.0
    max_liquidation_proximity_pct: float = 65.0
    max_funding_bps_for_new_position: float = 15.0


def build_state_transition_table() -> List[Dict[str, object]]:
    return [
        {
            "from_state": "PREFLIGHT_BLOCKED",
            "event": "preflight_gate_not_green",
            "to_state": "CLOSED_REVIEW_ONLY",
            "action": "do_not_create_order_intent",
            "private_endpoint_required_now": False,
            "order_created": False,
        },
        {
            "from_state": "PREFLIGHT_GREEN_REVIEW_ONLY",
            "event": "cost_drag_and_l2_tca_passed",
            "to_state": "ORDER_INTENT_CREATED_REVIEW_ONLY",
            "action": "create_review_only_order_intent",
            "private_endpoint_required_now": False,
            "order_created": False,
        },
        {
            "from_state": "ORDER_INTENT_CREATED_REVIEW_ONLY",
            "event": "review_submission_simulated",
            "to_state": "SUBMITTED_REVIEW_ONLY",
            "action": "simulate_submission_no_exchange_call",
            "private_endpoint_required_now": False,
            "order_created": False,
        },
        {
            "from_state": "SUBMITTED_REVIEW_ONLY",
            "event": "exchange_ack_simulated",
            "to_state": "ACKED_REVIEW_ONLY",
            "action": "record_ack_state",
            "private_endpoint_required_now": False,
            "order_created": False,
        },
        {
            "from_state": "ACKED_REVIEW_ONLY",
            "event": "partial_fill_detected_simulated",
            "to_state": "PARTIALLY_FILLED_REVIEW_ONLY",
            "action": "update_realized_size_and_recompute_stop_review_only",
            "private_endpoint_required_now": False,
            "order_created": False,
        },
        {
            "from_state": "PARTIALLY_FILLED_REVIEW_ONLY",
            "event": "remaining_order_edge_invalidated",
            "to_state": "CANCEL_REST_REVIEW_ONLY",
            "action": "cancel_rest_review_decision_only",
            "private_endpoint_required_now": False,
            "order_created": False,
        },
        {
            "from_state": "PARTIALLY_FILLED_REVIEW_ONLY",
            "event": "edge_still_valid_and_fill_ratio_sufficient",
            "to_state": "ACKED_REVIEW_ONLY",
            "action": "continue_working_remainder_review_only",
            "private_endpoint_required_now": False,
            "order_created": False,
        },
        {
            "from_state": "SUBMITTED_REVIEW_ONLY",
            "event": "http_502_504_or_disconnect_unknown_state",
            "to_state": "RECONCILE_REVIEW_ONLY",
            "action": "freeze_intent_until_ledger_reconciliation_review_only",
            "private_endpoint_required_now": False,
            "order_created": False,
        },
        {
            "from_state": "RECONCILE_REVIEW_ONLY",
            "event": "ledger_changed_after_disconnect_simulated",
            "to_state": "FILLED_REVIEW_ONLY",
            "action": "adopt_realized_position_and_recompute_risk_review_only",
            "private_endpoint_required_now": False,
            "order_created": False,
        },
        {
            "from_state": "RECONCILE_REVIEW_ONLY",
            "event": "ledger_unchanged_after_disconnect_simulated",
            "to_state": "CLOSED_REVIEW_ONLY",
            "action": "discard_stale_intent_and_re_evaluate_edge_review_only",
            "private_endpoint_required_now": False,
            "order_created": False,
        },
        {
            "from_state": "ACKED_REVIEW_ONLY",
            "event": "order_expired_before_fill_simulated",
            "to_state": "EXPIRED_REVIEW_ONLY",
            "action": "expire_intent_and_re_evaluate_review_only",
            "private_endpoint_required_now": False,
            "order_created": False,
        },
        {
            "from_state": "ACKED_REVIEW_ONLY",
            "event": "risk_exit_required_simulated",
            "to_state": "RISK_REDUCE_REVIEW_ONLY",
            "action": "prioritise_exit_path_review_only",
            "private_endpoint_required_now": False,
            "order_created": False,
        },
        {
            "from_state": "RISK_REDUCE_REVIEW_ONLY",
            "event": "risk_reduced_simulated",
            "to_state": "CLOSED_REVIEW_ONLY",
            "action": "close_lifecycle_review_only",
            "private_endpoint_required_now": False,
            "order_created": False,
        },
        {
            "from_state": "SUBMITTED_REVIEW_ONLY",
            "event": "hard_failure_simulated",
            "to_state": "FAILED_REVIEW_ONLY",
            "action": "mark_failed_and_reconcile_review_only",
            "private_endpoint_required_now": False,
            "order_created": False,
        },
    ]


def build_partial_fill_contract(preflight_rows: Sequence[Mapping[str, object]], config: OESMConfig = OESMConfig()) -> List[Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    for row in preflight_rows:
        if row.get("preflight_gate") != "GREEN_LIGHT_REVIEW_ONLY":
            rows.append({
                "symbol": row.get("symbol"),
                "bar_type": row.get("bar_type"),
                "scenario": "preflight_not_green",
                "start_state": "PREFLIGHT_BLOCKED",
                "end_state": "CLOSED_REVIEW_ONLY",
                "decision": "NO_ORDER_INTENT_CREATED",
                "realized_size_recomputed": False,
                "stop_recomputed_on_realized_size": False,
                "order_created": False,
            })
            continue
        for partial_ratio, edge_drift_bps in ((0.30, 12.0), (0.80, 4.0)):
            cancel_rest = partial_ratio < config.min_partial_fill_ratio_to_keep_working or edge_drift_bps > config.max_edge_drift_bps_after_partial_fill
            rows.append({
                "symbol": row.get("symbol"),
                "bar_type": row.get("bar_type"),
                "scenario": f"partial_fill_ratio_{partial_ratio}",
                "start_state": "PARTIALLY_FILLED_REVIEW_ONLY",
                "partial_fill_ratio": partial_ratio,
                "edge_drift_bps": edge_drift_bps,
                "end_state": "CANCEL_REST_REVIEW_ONLY" if cancel_rest else "ACKED_REVIEW_ONLY",
                "decision": "CANCEL_REST_AND_RECOMPUTE_STOP" if cancel_rest else "KEEP_WORKING_REMAINDER_REVIEW_ONLY",
                "realized_size_recomputed": True,
                "stop_recomputed_on_realized_size": True,
                "order_created": False,
            })
    return rows


def build_ledger_reconciliation_contract(preflight_rows: Sequence[Mapping[str, object]]) -> List[Dict[str, object]]:
    symbols = [(row.get("symbol"), row.get("bar_type")) for row in preflight_rows[:5]] or [("NONE", "NONE")]
    rows: List[Dict[str, object]] = []
    scenarios = [
        ("disconnect_after_submit_balance_changed", True, "ADOPT_REALIZED_POSITION_REVIEW_ONLY"),
        ("disconnect_after_submit_balance_unchanged", False, "DISCARD_STALE_INTENT_REEVALUATE_EDGE"),
        ("http_502_unknown_ack", None, "FREEZE_INTENT_AND_RECONCILE_BEFORE_ANY_NEW_INTENT"),
    ]
    for symbol, bar_type in symbols:
        for scenario, balance_changed, decision in scenarios:
            rows.append({
                "symbol": symbol,
                "bar_type": bar_type,
                "scenario": scenario,
                "listen_key_or_user_stream_future_adapter_required": True,
                "private_call_executed_now": False,
                "ledger_balance_changed_simulated": balance_changed,
                "decision": decision,
                "new_order_allowed_before_reconciliation": False,
                "order_created": False,
            })
    return rows


def rate_limit_severity(used_weight_pct: float, config: OESMConfig = OESMConfig()) -> Tuple[str, str]:
    if used_weight_pct >= config.rate_limit_exit_only_threshold_pct:
        return "EXIT_ONLY", "suspend_non_critical_requests_prioritise_exit_and_reconciliation"
    if used_weight_pct >= config.rate_limit_throttle_threshold_pct:
        return "THROTTLE", "defer_historical_refresh_and_noncritical_diagnostics"
    if used_weight_pct >= config.rate_limit_watch_threshold_pct:
        return "WATCH", "slow_noncritical_request_cadence"
    return "NORMAL", "normal_review_only_request_budget"


def build_rate_limit_priority_contract(config: OESMConfig = OESMConfig()) -> List[Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    for used_weight_pct in (25.0, 72.0, 88.0, 96.0):
        severity, action = rate_limit_severity(used_weight_pct, config)
        rows.append({
            "used_weight_pct": used_weight_pct,
            "severity": severity,
            "action": action,
            "exit_orders_priority": severity in {"EXIT_ONLY", "THROTTLE", "WATCH"},
            "historical_refresh_allowed": severity in {"NORMAL", "WATCH"},
            "new_entry_intents_allowed": severity in {"NORMAL", "WATCH"},
            "private_call_executed_now": False,
            "order_created": False,
        })
    return rows


def build_margin_funding_health_contract(preflight_rows: Sequence[Mapping[str, object]], config: OESMConfig = OESMConfig()) -> List[Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    base_symbols = [(row.get("symbol"), row.get("bar_type"), row.get("funding_time_decay_bps", 0.0)) for row in preflight_rows[:5]] or [("NONE", "NONE", 0.0)]
    scenario_matrix = [
        ("healthy_margin", 20.0, 25.0),
        ("maintenance_margin_warning", 58.0, 50.0),
        ("liquidation_proximity_warning", 45.0, 70.0),
    ]
    for symbol, bar_type, funding in base_symbols:
        for scenario, margin_ratio_pct, liquidation_proximity_pct in scenario_matrix:
            funding_cost = float(funding or 0.0)
            reasons: List[str] = []
            if margin_ratio_pct > config.max_margin_ratio_pct:
                reasons.append("MARGIN_RATIO_ABOVE_LIMIT")
            if liquidation_proximity_pct > config.max_liquidation_proximity_pct:
                reasons.append("LIQUIDATION_PROXIMITY_ABOVE_LIMIT")
            if funding_cost > config.max_funding_bps_for_new_position:
                reasons.append("FUNDING_COST_ABOVE_LIMIT")
            rows.append({
                "symbol": symbol,
                "bar_type": bar_type,
                "scenario": scenario,
                "margin_ratio_pct": margin_ratio_pct,
                "liquidation_proximity_pct": liquidation_proximity_pct,
                "funding_time_decay_bps": funding_cost,
                "new_position_allowed_review_only": not reasons,
                "failure_summary": reasons,
                "private_call_executed_now": False,
                "order_created": False,
            })
    return rows
