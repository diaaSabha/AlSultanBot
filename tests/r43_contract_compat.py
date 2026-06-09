"""Compatibility assertions for r43/r43-r1/r43-r1-r1 tests.

This helper prevents stale legacy tests from confusing public live-data evidence
with private/authenticated execution. It does not loosen the safety contract.
"""

from __future__ import annotations

HARD_FALSE_SAFETY_FIELDS = (
    "real_credentials_used",
    "api_key_required",
    "api_key_input_allowed",
    "api_key_used",
    "private_endpoint_used",
    "private_endpoint_execution_enabled",
    "signed_request_used",
    "account_endpoint_used",
    "order_endpoint_used",
    "order_request_endpoint_used",
    "real_order_request_created",
    "real_order_submitted",
    "live_order_submitted",
    "real_trade_executed",
    "live_trading_enabled",
    "live_trading_allowed",
    "candidate_activated",
    "controlled_micro_sizing_activated",
    "paper_runtime_candidate_activated",
    "runtime_publish_allowed",
    "config_write_allowed",
)

ACCEPTED_R43_STEP_IDS = {
    "r43.0",
    "r43.0-r1",
    "r43.0-r1-r1",
    "43.0",
    "43.0-r1",
    "43.0-r1-r1",
}

ACCEPTED_R43_DECISIONS = {
    "CONTROLLED_MICRO_SIZING_POLICY_READY_FOR_SHADOW_VALIDATION_NO_ACTIVATION",
    "PAPER_RUNTIME_SHADOW_VALIDATION_READY_FOR_REVIEW_NO_ACTIVATION",
    "PAPER_RUNTIME_SHADOW_VALIDATION_REPAIR_READY_FOR_REVIEW_NO_ACTIVATION",
    "SHADOW_VALIDATION_REPAIR_READY_FOR_REVIEW_NO_ACTIVATION",
    "LEGACY_R43_TEST_CONTRACT_REPAIR_READY_FOR_LOCAL_FULL_SUITE_STABILIZATION_NO_ACTIVATION",
    "LEGACY_R43_TEST_CONTRACT_REPAIR_FULL_SUITE_STABILIZED_READY_FOR_REVIEW_NO_ACTIVATION",
}


def _truthy(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "y", "on"}
    return False


def assert_r43_step_compatible(step_id):
    value = str(step_id or "").strip()
    assert value in ACCEPTED_R43_STEP_IDS, (value, sorted(ACCEPTED_R43_STEP_IDS))


def assert_r43_decision_compatible(decision):
    value = str(decision or "").strip()
    assert value in ACCEPTED_R43_DECISIONS, (value, sorted(ACCEPTED_R43_DECISIONS))


def assert_r43_public_network_policy(report):
    blocking = [field for field in HARD_FALSE_SAFETY_FIELDS if _truthy(report.get(field, False))]
    assert not blocking, f"Private/auth/order/live flags must stay false: {blocking}"


def assert_r43_no_activation_policy(report):
    activation_fields = (
        "candidate_activated",
        "controlled_micro_sizing_activated",
        "paper_runtime_candidate_activated",
        "live_trading_enabled",
        "real_order_request_created",
        "real_order_submitted",
        "runtime_publish_allowed",
        "config_write_allowed",
    )
    active = [field for field in activation_fields if _truthy(report.get(field, False))]
    assert not active, f"No activation is allowed in r43 compatibility repair: {active}"
