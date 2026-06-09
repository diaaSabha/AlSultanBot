# CleanFull v0.45.4.2 — Context Filter Calibration / Threshold Sweep / No Strategy Runtime

## Purpose

This step calibrates the contextual filters created in v0.45.3.5 after v0.45.3.6 proved that accepted context events were not better than rejected events.

It consumes the existing `contextual_trigger_filtered_events.csv`, runs threshold sweeps per context family, and decides whether any calibrated threshold set is good enough for a later walk-forward preparation review.

## Scope

Included:

- Threshold sweep only.
- Context-family level calibration.
- Positive label share, expectancy, profit factor, and expectancy-over-drawdown scoring.
- Accepted baseline comparison.
- Family decision map.
- Retained event export only when a candidate passes quality gates.

Excluded:

- No strategy runtime.
- No backtest engine.
- No paper broker.
- No order path.
- No network.
- No API key.
- No live trading.
- No ML, EV, Kelly, or leverage.

## Candidate Families

- `WICK_LIQUIDITY_SWEEP`
- `BREAKOUT_VOLUME_CONFIRMATION`
- `COMPRESSION_BREAKOUT_SETUP`
- `CROSS_SECTIONAL_TOP_GAINER`
- `RANGE_MEAN_REVERSION_CONTEXT`

## Decision

The step may only allow walk-forward preparation if at least one context family has a calibrated threshold candidate with:

- sufficient sample size,
- positive expectancy,
- profit factor at or above 1.0,
- positive expectancy lift versus the previous accepted filter set,
- positive label-share lift versus the previous accepted filter set.

If no candidate passes, the result must remain held and the next action must be filter redesign rather than walk-forward.
