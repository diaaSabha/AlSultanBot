# r55.7 — Bybit Derivatives Controlled Public Paper Observation Runner / No Real Orders

This step runs the operator-approved r55.4 rare-edge signal in controlled public paper observation mode.

Approved signal: `VOLATILE_TRANSITION + FUNDING_EXTREME -> SHORT`.

The runner uses Bybit public endpoints only and writes a local ledger of virtual observations. It does not create paper broker orders, real orders, private endpoint requests, signed requests, account requests, or runtime parameter publishing.

Outputs are written under:

`memory/bybit_derivatives_controlled_public_paper_observation_runner_r55_7/`

Main files:

- `r55_7_controlled_public_paper_observation_runner_report.json`
- `r55_7_public_signal_snapshot.csv`
- `r55_7_signal_decisions.csv`
- `r55_7_controlled_paper_observation_ledger.csv`
- `r55_7_fetch_manifest.csv`
