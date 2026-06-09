# Mega Step r43.0-r1-r1 patch2

## Scope
Legacy r43 Test Contract Repair + Full Suite Stabilization.

This patch is a drop-in replacement for:

`research/paper_runtime_shadow_validation_controlled_micro_sizing_candidate.py`

## Contract repaired

- Offline mode must hold:
  - `network_used=False`
  - `r43_passed=False`
  - `next_extended_paper_observation_allowed=False`
- Valid r42 controlled MICRO sizing source must pass legacy r43 shadow validation:
  - `network_used=True`
  - `r43_passed=True`
  - `next_extended_paper_observation_allowed=True`
- Safety locks remain hard-false:
  - No credentials
  - No private endpoints
  - No signed requests
  - No order endpoints
  - No real order request
  - No real order submission
  - No live trading
  - No candidate activation

## Important note

In this legacy test contract, `network_used=True` means public-live-evidence accounting is available for the r43 report. The replacement module does not perform runtime network calls.
