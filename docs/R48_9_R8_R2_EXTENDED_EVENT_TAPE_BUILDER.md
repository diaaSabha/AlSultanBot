# r48.9-r8-r2 — Extended Institutional Event Tape Builder

Version: `0.45.7.48-r48.9-r8-r2`

## Purpose

This Mega Step expands the institutional event-time source layer from shallow `aggTrades` samples into a paginated public trade-level event tape.

It exists because r48.9-r9 correctly refused ATR/risk geometry on only 112 information bars and zero warmup geometry rows. The fix is not replay and not tuning. The fix is a deeper event tape.

## Scope

Allowed:

- Binance public `/api/v3/aggTrades` only.
- Paginated recent aggregate-trade collection.
- Trade-level CSV evidence.
- Strict rejection of kline/timeframe/candle source columns.
- Information bars rebuilt from the extended tape.
- Coverage and r9-readiness contracts.
- Output separation from r8-r1 sample/final-mile outputs.

Forbidden:

- Replay validation.
- Runtime parameter publish.
- Paper start.
- Paper or real orders.
- Private endpoints.
- Signed requests.
- API keys.
- Account/order/withdrawal endpoints.
- Entry/exit/XGB/sizing/symbol filtering changes.

## Default production diagnostic size

```text
symbols = 9
target_agg_trades_per_symbol = 25,000
total target rows ≈ 225,000
page_limit = 1,000
max_pages_per_symbol ≈ 30
```

## Smoke mode

Smoke mode exists only to test pagination and file contracts:

```powershell
python -u -m data.institutional_extended_event_tape_builder_r48 --smoke --overwrite-output --progress
```

Smoke output must not be used to approve r9 geometry.

## Acceptance gates

r8-r2 is ready for r9-r1 only if:

- Source quality contract passes.
- No kline/timeframe/candle columns are detected.
- Public aggTrades pagination succeeds.
- Required information bar types are created.
- Per-symbol/bar-type coverage passes.
- Fractional-diff warmup has at least one ready row.
- No replay/orders/runtime/paper flags are opened.

## Outputs

Output directory:

```text
memory/institutional_event_tape_extended_public
```

Key files:

```text
r48_9_r8_r2_extended_event_tape_report.json
r48_9_r8_r2_extended_public_agg_trades.csv
r48_9_r8_r2_extended_information_bars.csv
r48_9_r8_r2_extended_information_bar_summary.csv
r48_9_r8_r2_extended_fractional_diff_features.csv
r48_9_r8_r2_extended_fractional_diff_diagnostics.csv
r48_9_r8_r2_extended_imbalance_bar_diagnostics.csv
r48_9_r8_r2_pagination_manifest.csv
r48_9_r8_r2_information_bar_coverage.csv
r48_9_r8_r2_r9_readiness_contract.csv
```

## Next step only if ready

```text
r48.9-r9-r1 — Institutional ATR + Risk Geometry on Extended Information Bars
No Replay / No Runtime Publish / No Orders / No Paper Start / No Parameter Tuning
```
