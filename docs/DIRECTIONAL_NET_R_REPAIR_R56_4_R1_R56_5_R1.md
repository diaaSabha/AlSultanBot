# r56.4-r1 + r56.5-r1 Directional Net-R Repair

## Decision
The previous `best_net_r`-based OOS result is invalid for candidate validation because `best_net_r` is a best-direction field, not a directional trade outcome.

## Correct measurement

```text
LONG  condition -> long_net_r
SHORT condition -> short_net_r
```

## Why this matters
`best_net_r > 0` can produce a positive baseline around 84% on Holdout. That means a random condition can appear to have a very high win rate without true edge.

## r56.4-r1
Rebuilds candidate locks using Train only, with directional net R:

```text
label_source=directional_long_short_net_r_SIGN_WIN_LOSS
net_r_source=long_net_r_OR_short_net_r_BY_CONDITION_DIRECTION
directional_net_r_applied=True
best_net_r_used_for_train_metrics=False
```

## r56.5-r1
Re-runs one-shot OOS validation on the corrected locked candidates:

```text
holdout_first_and_only_read=True
parameter_tuning_on_oos=False
holdout_used_for_selection=False
directional_net_r_applied=True
best_net_r_used_for_oos_metrics=False
```

No thresholds are changed.
No OOS tuning is allowed.
No activation is allowed.
