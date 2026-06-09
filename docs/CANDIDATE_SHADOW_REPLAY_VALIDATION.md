# Mega Step r47.0 — Candidate Shadow Replay Validation

**Version:** `0.45.7.47-r47.0`  
**Scope:** Paper Runtime Only / Public Live Data Evidence Preferred / No Activation

## Purpose

r47.0 consumes the r46.0 `Edge/Exit Candidate Hardening + Shadow Replay Eligibility` outputs and validates only the r46-approved shadow replay candidates. It does not activate a strategy, does not publish Kelly or risk parameters, and does not alter runtime configuration.

The expected r46.0 continuation state is:

- `r46_0_passed=True`
- `next_candidate_shadow_replay_allowed=True`
- `shadow_replay_eligible_count=2`
- `blocker_summary=[]`

## Inputs

Default source directory:

```text
memory/edge_exit_candidate_hardening_shadow_replay_eligibility
```

The module searches for an r46.0 JSON or key-value report and candidate contract CSV files such as:

- `candidate_replay_contract.csv`
- `*candidate_replay_contract*.csv`
- `*shadow_replay_eligibility*.csv`
- `*half_kelly_shadow_candidate*.csv`

If the source report or source candidate contract is missing, r47.0 will block approval and keep all activation flags false.

## Outputs

Default output directory:

```text
memory/candidate_shadow_replay_validation
```

Generated artifacts:

- `candidate_shadow_replay_validation_report.json`
- `candidate_shadow_replay_candidate_summary.csv`
- `candidate_shadow_replay_observations.csv`
- `candidate_shadow_replay_governance_report.csv`
- `candidate_shadow_replay_replay_instructions.txt`

## Public market data policy

The default module run may call only Binance public klines:

```text
https://api.binance.com/api/v3/klines
```

No API key is required, no credential is read, no private endpoint is used, no request is signed, and no order endpoint is called.

For tests or offline diagnostics, use:

```powershell
python -u -m data.candidate_shadow_replay_validation --overwrite-output --progress --offline --no-public-network
```

## Governance locks

The following must remain false:

```text
candidate_policy_runtime_activated=False
capital_runtime_change_allowed=False
risk_percent_increase_applied=False
kelly_parameter_published=False
half_kelly_runtime_activated=False
shadow_replay_runtime_activated=False
real_credentials_loaded=False
api_key_required=False
api_key_loaded=False
private_endpoint_used=False
signed_request_used=False
order_endpoint_used=False
real_order_request_created=False
real_order_submitted=False
live_trading_enabled=False
runtime_publish_allowed=False
config_write_allowed=False
```

The following must remain true:

```text
paper_runtime_only=True
shadow_validation_only=True
diagnostic_only=True
risk_final_authority=True
```

## Approval gates

r47.0 can only pass if:

1. r46.0 source report is loaded and passed.
2. r46.0 explicitly allows candidate shadow replay.
3. r46.0 candidate replay contract is loaded.
4. Exactly the r46.0 shadow replay candidates are selected, capped at two.
5. Shadow replay completes.
6. At least one candidate survives conservative shadow replay gates.
7. Governance locks remain safe.

Passing r47.0 does **not** allow live trading, real orders, private runtime, risk increase, capital change, half-Kelly activation, or candidate runtime activation.

## Required local commands

Run from project root in Windows PowerShell:

```powershell
python tools/audit_r47_0_candidate_shadow_replay_validation.py
python -m unittest tests.test_candidate_shadow_replay_validation
python -u -m data.candidate_shadow_replay_validation --overwrite-output --progress
python -m unittest discover -s tests
```

If public network is unavailable, use this diagnostic command and report that the run used fallback data:

```powershell
python -u -m data.candidate_shadow_replay_validation --overwrite-output --progress --offline --no-public-network
```

## Next step policy

If r47.0 passes, the next allowed step is an observation-review style Mega Step only. Runtime activation remains blocked.

If r47.0 fails, the next step must be a repair/remediation step scoped to the exact blocker in r47.0. Do not change the route and do not introduce live/private/API/order behavior.
