# AlSultanBot r53.0 Patch

## Step

`r53.0 — Label-First Signal Quality Rebuild / 1h Public Klines / No Activation`

## What changed

This patch adds a new standalone label-first dataset builder. It does not patch r50/r51/r52 replay logic and does not start paper trading.

New files:

- `research/label_first_signal_quality_rebuild_r53.py`
- `data/label_first_signal_quality_rebuild_r53.py`
- `tools/audit_r53_label_first_signal_quality_rebuild.py`
- `tests/test_label_first_signal_quality_rebuild_r53.py`
- `docs/LABEL_FIRST_SIGNAL_QUALITY_REBUILD_R53.md`

## Commands

```powershell
python tools/audit_r53_label_first_signal_quality_rebuild.py
python -m unittest tests.test_label_first_signal_quality_rebuild_r53
python -u -m data.label_first_signal_quality_rebuild_r53 --overwrite-output --progress --smoke
python -u -m data.label_first_signal_quality_rebuild_r53 --overwrite-output --progress --target-klines-per-symbol 10000
```

## Expected decision

A clean full run should end with:

`LABEL_FIRST_SIGNAL_QUALITY_DATASET_READY_FOR_FEATURE_ATTRIBUTION_NO_ACTIVATION`

The next step is:

`R53_1_LABEL_FIRST_FEATURE_ATTRIBUTION_NO_ACTIVATION`
