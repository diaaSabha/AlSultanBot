# Step r13.15-r1 — Candidate State Attribution Repair

## Purpose

This step repairs `UNKNOWN_STATE` for final calibrated lifecycle candidates by recovering market state from upstream review sources.

## Sources

Priority order:

1. r13.13 calibrated lifecycle replay records
2. r13.10 runtime component telemetry records
3. r13.11-r2 runtime source patch validation records
4. base virtual trader full lifecycle replay records

## Outputs

- `candidate_state_repaired_lifecycle_records.csv`
- `candidate_state_recovery_sources.csv`
- `candidate_state_distribution_after_repair.csv`
- `candidate_state_repair_gates.csv`
- `candidate_state_attribution_repair_report.json`

## Governance

- Real Data Only
- Virtual Trader Only
- No Paper Execution
- No Orders
- No Market Close
- No API key
- No Private endpoints
- No Signed requests
- No Live trading
- No runtime publish
- No config write
