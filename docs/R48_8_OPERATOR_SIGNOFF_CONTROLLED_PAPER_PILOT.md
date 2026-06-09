
# r48.8-r3 — Operator Sign-Off / Controlled Paper Pilot Approval

This step is the human approval package after r48.7 integration readiness.

It reads `memory/shadow_integration_readiness/r48_7_integration_advisory_report.json`, checks that r48.7 passed with no blockers, creates an operator sign-off template, records controlled paper-pilot limits, and writes a review checklist.

## Outputs

- `r48_8_operator_signoff_template.json`
- `r48_8_operator_signoff_decision.json`
- `r48_8_paper_pilot_limits.csv`
- `r48_8_operator_review_checklist.csv`
- `r48_8_approval_gates.csv`
- `r48_8_operator_approval_report.json`

## Default mode

Default mode is pending. It does not approve the pilot and does not open any runtime gate.

## Explicit approval mode

The module supports explicit local operator approval by passing an operator id, decision, acknowledgements, and limits. Even then, r48.8-r3 does not start paper trading. It only allows a later controlled start package.

## Non-actions

No real credentials, no private endpoints, no signed requests, no order endpoint, no order creation, no automatic approval, no paper runtime start, no live trading.


SOURCE_READINESS_DERIVATION_REPAIR: r48.8-r3 derives r48.7 readiness from readiness_level, readiness_level, integration_score, blocker_count, operator recommendation, and optional check fields when r48_7_passed is not persisted in the advisory JSON. paper_trading_gate_open=False remains expected before operator sign-off.
