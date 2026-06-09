
# AlSultanBot r53.1 — Label-First Feature Attribution / No Activation

## Purpose
r53.1 reads the r53.0 1h public-kline label-first dataset and performs feature attribution to identify which market conditions separate positive labels from negative labels.

This step is diagnostic only. It does not select a trading strategy, publish runtime parameters, start paper trading, or create any order route.

## Inputs

- `memory/label_first_signal_quality_rebuild_r53_0/r53_0_label_first_signal_quality_rebuild_report.json`
- `memory/label_first_signal_quality_rebuild_r53_0/r53_0_label_first_feature_dataset.csv`

The source report must confirm:

- `version=0.45.7.53-r53.0`
- `requested_interval=1h`
- `dataset_contract_passed=True`
- `information_bars_used=False`
- `price_extension_signal_used=False`
- `paper_start_allowed=False`

## Outputs

- `memory/label_first_feature_attribution_r53_1/r53_1_label_first_feature_attribution_report.json`
- `memory/label_first_feature_attribution_r53_1/r53_1_feature_attribution.csv`
- `memory/label_first_feature_attribution_r53_1/r53_1_top_diagnostic_conditions.csv`
- `memory/label_first_feature_attribution_r53_1/r53_1_directional_label_samples.csv`
- `memory/label_first_feature_attribution_r53_1/r53_1_feature_attribution_dictionary.json`

## What it measures

Each r53.0 feature row is expanded into two labeled samples:

- LONG outcome
- SHORT outcome

The module attributes label quality by:

- symbol
- direction
- regime
- ADX bucket
- ATR% bucket
- RSI bucket
- range position bucket
- range width bucket
- volume ratio bucket
- cost-r bucket
- 4h alignment proxy
- original r48 reference direction match
- fixed diagnostic gates such as ADX + volume + MTF alignment

## No-activation boundaries

r53.1 keeps all of the following false:

- `strategy_selected`
- `signal_candidate_selected`
- `fixed_rule_selected`
- `walk_forward_validation_used`
- `oos_acceptance_gate_used`
- `parameter_tuning_on_oos`
- `information_bars_used`
- `price_extension_signal_used`
- `paper_start_allowed`
- `runtime_parameters_published`
- `real_order_created`
- `live_trading`

## Commands

```powershell
python tools/audit_r53_1_label_first_feature_attribution.py
python -m unittest tests.test_label_first_feature_attribution_r53_1
python -u -m data.label_first_feature_attribution_r53_1 --overwrite-output --progress
```

## Next step
If r53.1 completes its attribution contract, the only allowed next step is:

`R53_2_FIXED_SIGNAL_CANDIDATE_CONSTRUCTION_TRAIN_ONLY_NO_ACTIVATION`
