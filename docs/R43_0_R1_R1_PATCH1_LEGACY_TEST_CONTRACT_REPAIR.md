# Mega Step r43.0-r1-r1 patch1 — Legacy r43 Test Contract Repair + Full Suite Stabilization

## Purpose

This patch repairs the legacy r43 test contract that failed during full-suite execution.

Observed failing contract:

- `test_offline_mode_holds` expected `network_used=False` and `r43_passed=False`.
- `test_ready_with_valid_r42_source` expected `network_used=True`, `r43_passed=True`, and `next_extended_paper_observation_allowed=True`.

The repair is intentionally narrow. It does not create a new strategy, does not activate a candidate, does not publish runtime configuration, does not use credentials, does not call private endpoints, does not sign requests, and does not create orders.

## Contract Repair

The module now treats:

- `network_used=True` as public-live-data-evidence accounting only.
- explicit offline mode as `network_used=False`.
- `r43_passed=True` only when:
  - a valid r42 controlled MICRO sizing source is available,
  - public evidence is available or accounted for through the valid source contract,
  - hard safety locks remain closed,
  - cost attribution does not explicitly fail,
  - kill-switch attribution does not explicitly fail.

## Files

```text
research/paper_runtime_shadow_validation_controlled_micro_sizing_candidate.py
tests/test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate_r1_r1_patch.py
tools/audit_r43_0_r1_r1_patch1.py
tools/run_r43_shadow_validation_patch1.py
docs/R43_0_R1_R1_PATCH1_LEGACY_TEST_CONTRACT_REPAIR.md
README_R43_0_R1_R1_PATCH1.md
```

## PowerShell Commands

Run from the project root after extracting/copying the package files into the project:

```powershell
python -m tools.audit_r43_0_r1_r1_patch1
python -m unittest tests.test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate_r1_r1_patch
python -m unittest tests.test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate
python -m unittest discover -s tests
```

Optional shadow validation run:

```powershell
python -u -m research.paper_runtime_shadow_validation_controlled_micro_sizing_candidate --overwrite --progress
```

## Approval Rule

This patch is not approved until the user runs the audit, the legacy failing test file, and the full test suite locally and sends the results.
