# AlSultanBot r52.0 Patch

## Step

Mega Step r52.0 — One-Hour Kline Replay Validation / Original r48.9 Signal / No Activation

## Why this patch exists

r51.0-r51.2 proved that the information-bar / price-extension path did not prove edge with sufficient sample size. The corrected hypothesis is that r48.9-r1 had a kline signal that should have been retested on `1h` before replacing the signal with information bars.

This patch preserves the original r48.9-r1 kline signal and changes only the interval to `1h`.

## Files

- `research/one_hour_kline_replay_validation_r52.py`
- `data/one_hour_kline_replay_validation_r52.py`
- `tools/audit_r52_one_hour_kline_replay_validation.py`
- `tests/test_one_hour_kline_replay_validation_r52.py`
- `docs/ONE_HOUR_KLINE_REPLAY_VALIDATION_R52.md`

## Commands

```powershell
python tools/audit_r52_one_hour_kline_replay_validation.py
python -m unittest tests.test_one_hour_kline_replay_validation_r52
python -u -m data.one_hour_kline_replay_validation_r52 --overwrite-output --progress
```

## Boundaries

- Binance public klines only
- No API key
- No private endpoints
- No signed requests
- No account/order routes
- No paper start
- No real orders
- No runtime parameter publishing

## Interpretation

- If gross edge is positive but net edge is not, continue with cost/drawdown remediation on the original 1h signal.
- If gross edge is not positive, the original signal does not survive 1h replay and needs feature attribution/rebuild.
- Even if net edge passes, only expanded forward confirmation is allowed. No activation.
