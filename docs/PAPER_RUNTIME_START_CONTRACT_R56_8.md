# r56.8 — Operator Approval Gate + Paper Runtime Start Contract

Purpose: create a paper-only manual runtime start contract from the approved r56.7 activation review.

This step does **not** start paper trading automatically. It does not load real credentials, does not use network, does not touch private endpoints, does not sign requests, and does not create paper or real orders.

## Inputs

- `memory/auto_edge_discovery_engine_r56/r56_7_report.json` or `r56_7_paper_trading_portfolio_activation_review_report.json`
- `memory/auto_edge_discovery_engine_r56/r56_6_portfolio_manifest.json`
- Optional approval artifact: `memory/auto_edge_discovery_engine_r56/r56_8_operator_approval.json`

## Approval Artifact Required Fields

All must be true, and `operator_name` must be non-empty:

- operator_approval_granted
- paper_only_confirmed
- no_real_credentials_confirmed
- no_private_endpoints_confirmed
- no_signed_requests_confirmed
- no_real_orders_confirmed
- no_live_trading_confirmed
- no_autostart_confirmed
- portfolio_review_accepted

## Outputs

- `r56_8_paper_runtime_start_contract.json`
- `r56_8_operator_approval_checklist.json`
- `r56_8_operator_approval_template.json`
- `r56_8_report.json`
- `r56_8_artifact_manifest.json`

## Decisions

Without a valid approval artifact, the contract is held with:

`OPERATOR_APPROVAL_REQUIRED_BEFORE_PAPER_RUNTIME_START`

With a valid approval artifact, the contract becomes:

`PAPER_RUNTIME_START_CONTRACT_READY_FOR_MANUAL_START_NO_AUTO_START`

Even then, this step does not start a runtime and does not create orders.
