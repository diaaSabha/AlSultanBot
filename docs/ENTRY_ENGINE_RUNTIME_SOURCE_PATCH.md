# Step r13.11 — Entry Engine Runtime Source Patch / Real Component Emission

## Purpose

This step creates a review-only runtime source patch preview that emits the 12 required real entry components directly from lifecycle runtime context and removes final-score-only records.

It also organizes root-level runbooks and requirement fragments into:

`docs/project_runbooks_archive`

without touching runtime files.

## Outputs

- `runtime_source_patched_lifecycle_records.csv`
- `runtime_source_component_coverage_validation.csv`
- `runtime_source_patch_plan_review.csv`
- `root_runbook_archive_manifest.csv`
- `entry_engine_runtime_source_patch_report.json`

## Root File Organization

The following non-runtime files are moved to `docs/project_runbooks_archive`:

- `STEP_*.md`
- `STEP_*.txt`
- `RUN_CLEANFULL_*.ps1`
- `requirements-*.txt`
- `requirements-*.md`

Protected files are not moved:

- `README.md`
- `pyproject.toml`
- `requirements.txt`
- `requirements-dev.txt`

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
