# r53.0 — Label-First Signal Quality Rebuild / 1h Public Klines / No Activation

## Purpose

r53.0 stops patching weak replay signals and builds a clean label-first research dataset on 1h Binance public klines. It is a dataset and labeling foundation only. It does not select a strategy, approve edge, publish parameters, start paper trading, or create orders.

## Why this step exists

r52.0 showed that moving the original r48.9 signal to 1h improved cost geometry, but the gross edge remained too weak to use as a foundation. r53.0 therefore rebuilds from market labels and causal features instead of filtering a weak signal after the fact.

## Data contract

- Symbols: BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT, XRPUSDT, DOGEUSDT, ADAUSDT, TRXUSDT, LINKUSDT.
- Interval: 1h only.
- Default target: 10,000 klines per symbol.
- Endpoint: Binance public `/api/v3/klines` only.
- No API keys, no private endpoints, no signed requests, no account/order routes.

## Feature contract

r53.0 creates a feature dataset with:

- EMA fast/slow, EMA gap, EMA 50, EMA 200.
- Range position and rolling range width.
- Momentum 3 and 12 bars.
- ATR-14 and ATR percentage.
- ADX-14, +DI, -DI.
- RSI-14.
- Volume and quote-volume ratios.
- 4h alignment proxy from causal 1h data.
- Regime label.
- Cost R estimate.
- Original r48 reference direction/score for attribution only.

## Label contract

Labels are created using a conservative triple-barrier method:

- Entry: next 1h bar open after the label candle closes.
- Stop distance: `max(ATR_14 * 1.10, close * 0.25%)`.
- Target reward: 1.35R.
- Horizon: 12 bars.
- Cost included in net labels: 20 bps fee + 2 bps slippage per side.
- Ambiguous touch policy: stop-first.
- Both long and short labels are produced for each feature row.

## Outputs

`memory/label_first_signal_quality_rebuild_r53_0/`

- `r53_0_label_first_signal_quality_rebuild_report.json`
- `r53_0_1h_public_klines.csv`
- `r53_0_label_first_feature_dataset.csv`
- `r53_0_label_summary_by_symbol.csv`
- `r53_0_fetch_manifest.csv`
- `r53_0_feature_dictionary.json`

## Acceptance for this step

r53.0 is complete only if it creates a clean dataset contract. It does not prove trading edge. The next allowed step after a clean dataset is:

`R53_1_LABEL_FIRST_FEATURE_ATTRIBUTION_NO_ACTIVATION`

## Commands

```powershell
python tools/audit_r53_label_first_signal_quality_rebuild.py
python -m unittest tests.test_label_first_signal_quality_rebuild_r53
python -u -m data.label_first_signal_quality_rebuild_r53 --overwrite-output --progress --smoke
python -u -m data.label_first_signal_quality_rebuild_r53 --overwrite-output --progress --target-klines-per-symbol 10000
```
