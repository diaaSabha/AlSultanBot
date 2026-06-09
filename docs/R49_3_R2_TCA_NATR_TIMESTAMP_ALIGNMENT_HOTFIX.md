# AlSultanBot r49.3-r2 — TCA + NATR Timestamp Source Alignment Hotfix

## Scope
This Mega-Step combines two required timestamp hotfixes into one strict alignment step:

1. Add `tca_event_time_ms` to:

```text
memory\institutional_tca_review\r49_tca_cost_model.csv
```

2. Add `natr_source_event_time_ms` to:

```text
memory\institutional_atr_geometry_on_extended_information_bars\r48_9_r9_r1_extended_information_bar_geometry_candidates.csv
```

This step does **not** change TCA math, cost model values, ATR geometry, candidate ranking, stop/risk logic, alpha, sizing, execution, or runtime parameters.

## Timestamp Lineage Rules

### TCA timestamp
`tca_event_time_ms` is sourced only from real r49.1 L2/OFI lineage:

```text
r49_l2_ofi_liquidity_snapshot.latest_event_time_ms_by_symbol
```

No wall-clock timestamp, file modified time, default value, or proxy timestamp is allowed.

### NATR timestamp
`natr_source_event_time_ms` is sourced only from real information-bar geometry lineage:

```text
r48_9_r9_r1_atr_extended_information_bar_geometry_rows.latest_warmup_end_time_ms_by_symbol_bar_type
```

The source row must be warmup-complete and must contain a valid `natr_adaptive_percent`.

## No Proxy Pass
The step blocks if:

- L2 rows use `proxy_used=True`
- TCA rows use `proxy_used=True`
- L2 source is missing
- Geometry rows source is missing
- No symbol/bar_type match exists for NATR lineage
- Any required schema is missing

## Canonical Output Behavior
When run with:

```powershell
--overwrite-output
```

it writes the aligned timestamp columns into the canonical files expected by r49.3-r1.

It also creates one-time backups:

```text
*.pre_r49_3_r2_timestamp_alignment_backup.csv
```

## Safety Boundaries

```text
No Runtime Publish
No Orders
No Paper Start
No Live Trading
No Private Endpoints
No Signed Requests
No Dynamic Sizing Calculation
```

## Next Step After PASS
After this passes, rerun:

```powershell
python -u -m data.dynamic_sizing_input_contract_builder_r49_r1 --overwrite-output --progress
```

It may still block until Alpha Trigger and Portfolio State artifacts are built.
