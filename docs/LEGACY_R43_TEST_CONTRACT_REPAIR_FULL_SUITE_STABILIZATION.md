# Mega Step r43.0-r1-r1 — Legacy r43 Test Contract Repair + Full Suite Stabilization

## Scope

This step repairs the test contract around the r43 family after `r43.0-r1` and prepares the project for a full-suite stabilization run.

It is a contract and test-suite stabilization layer only. It does not introduce a new strategy, does not activate controlled MICRO sizing, does not promote a candidate, and does not enable live trading.

## Permanent boundaries

- Paper Runtime Only
- Public Live Data Evidence may exist
- No real credentials
- No API key activation
- No private endpoint execution
- No signed requests
- No account endpoints
- No order endpoints
- No real order request creation
- No real order submission
- No live trading
- No runtime/config publishing
- RiskEngine remains final authority

## Why this repair exists

Legacy r43 tests may still assert older one-step contracts too strictly. The most common failure mode is treating `network_used=True` as a blanket failure even when the run only used public live data evidence. The corrected contract is stricter where it matters:

- public network evidence can be true;
- private/authenticated/order/live surfaces must remain false;
- candidate activation must remain false;
- old and repaired r43 decision strings must be accepted only when they remain no-activation decisions.

## New files

- `research/legacy_r43_test_contract_repair_full_suite_stabilization.py`
- `tests/test_legacy_r43_test_contract_repair_full_suite_stabilization.py`
- `tools/audit_legacy_r43_test_contract_repair.py`
- `tools/run_r43_full_suite_stabilization_check.py`
- `docs/LEGACY_R43_TEST_CONTRACT_REPAIR_FULL_SUITE_STABILIZATION.md`

The runner also installs this helper when executed:

- `tests/r43_contract_compat.py`

## Execution commands — PowerShell

Run from the project root.

```powershell
python -m tools.audit_legacy_r43_test_contract_repair
python -u -m research.legacy_r43_test_contract_repair_full_suite_stabilization --overwrite --progress
python -m unittest tests.test_legacy_r43_test_contract_repair_full_suite_stabilization
python -m unittest discover -s tests
```

## Expected stabilization output

The step runner writes artifacts to:

```text
memory/legacy_r43_test_contract_repair_full_suite_stabilization/
```

Expected key fields:

```text
legacy_r43_contract_repair_status=LEGACY_R43_TEST_CONTRACT_REPAIR_FULL_SUITE_STABILIZATION_COMPLETED
version=0.43.0-r1-r1
compatibility_helper_installed=True
activation_allowed=False
real_order_request_created=False
real_order_submitted=False
live_trading_enabled=False
full_suite_run_required=True
```

The final decision depends on the local scan:

```text
LEGACY_R43_TEST_CONTRACT_REPAIR_READY_FOR_LOCAL_FULL_SUITE_STABILIZATION_NO_ACTIVATION
```

or, if no legacy findings remain:

```text
LEGACY_R43_TEST_CONTRACT_REPAIR_FULL_SUITE_STABILIZED_READY_FOR_REVIEW_NO_ACTIVATION
```

If a private/auth/order/live surface is detected, the decision must be blocked:

```text
LEGACY_R43_TEST_CONTRACT_REPAIR_BLOCKED_BY_SAFETY_OR_CONTRACT_ISSUE_NO_ACTIVATION
```

## Interpretation

This step is not approved by generation alone. It becomes locally reviewable only after the user runs the audit, the step runner, the focused test, and the full suite, then sends the local output.
