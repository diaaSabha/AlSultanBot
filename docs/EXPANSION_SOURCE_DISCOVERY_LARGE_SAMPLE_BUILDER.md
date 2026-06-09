# Step r13.16-r2 — Expansion Source Discovery & Large Sample Builder

## Purpose

This step fixes the failed sample expansion by discovering suitable record-level CSV files and excluding portfolio, summary, report, manifest, audit, gate, and checkpoint files.

## What it fixes

- Avoids portfolio summary sources.
- Avoids report/manifest/gate files.
- Uses path+row dedupe instead of lifecycle-id dedupe.
- Builds a large sample from record-level rows.
- Keeps threshold and weights unchanged.

## Outputs

- `large_sample_source_discovery_manifest.csv`
- `large_sample_records.csv`
- `large_sample_candidates.csv`
- `large_sample_distribution.csv`
- `large_sample_builder_gates.csv`
- `large_sample_builder_report.json`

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
