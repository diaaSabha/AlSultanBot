# AlSultanBot r52.0 — One-Hour Kline Replay Validation

## Purpose

This step tests the correction that should have happened before the information-bar path: preserve the original r48.9-r1 signal and change only the replay interval from `5m` to `1h`.

The original signal is intentionally preserved:

- EMA fast/slow regime logic
- range position
- short momentum and longer momentum
- volume ratio
- ATR filter
- ATR stop/target from the original replay

The step does **not** use information bars and does **not** use price-extension alpha.

## Why this exists

r48.9-r5 already reported that 1h klines improved risk geometry versus 5m:

- 5m current median cost_r was high because the 0.25% stop floor dominated.
- 1h current median cost_r improved substantially.
- The original r48.9 signal was never directly validated on 1h before the project moved into information bars.

r52 corrects that sequencing issue.

## Required boundaries

- Public Binance klines only
- No API key
- No private endpoints
- No signed requests
- No account/order routes
- No paper start
- No real orders
- No runtime parameter publishing

## Commands

```powershell
python tools/audit_r52_one_hour_kline_replay_validation.py
python -m unittest tests.test_one_hour_kline_replay_validation_r52
python -u -m data.one_hour_kline_replay_validation_r52 --overwrite-output --progress
```

## Decision interpretation

If gross edge is positive but net edge is not, the next step is cost/drawdown remediation on the original 1h signal.

If gross edge is not positive, the original 1h signal is not enough and the next step must be feature attribution or alpha rebuild.

Even if net edge passes, this step only allows expanded forward confirmation. It does not allow paper start or activation.
