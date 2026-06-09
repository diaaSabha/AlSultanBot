AlSultanBot r56.4-r1 + r56.5-r1 Directional Net-R Repair Package
====================================================================

Purpose
-------
This package invalidates the earlier best_net_r-based r56.5 measurement and repairs the metric source.

Root cause
----------
best_net_r is a best-direction outcome field. It is not a valid per-candidate directional outcome.
Using best_net_r makes both LONG and SHORT candidate evaluations inherit the same positive baseline and can produce an artificial ~84% win-rate baseline.

Repair
------
r56.4-r1 and r56.5-r1 now evaluate each candidate by condition direction:

- LONG  candidate -> long_net_r
- SHORT candidate -> short_net_r

best_net_r is retained only as diagnostic baseline evidence and is not used for Train gates, OOS gates, candidate locks, or signal policies.

Run order
---------
Run r56.4-r1 first to rebuild locked candidates with directional metrics. Then run r56.5-r1.

PowerShell commands
-------------------
python tools/audit_r56_4_train_candidate_builder.py
python -m unittest tests.test_train_candidate_builder_r56_4
python -u -m data.train_candidate_builder_r56_4 --overwrite-output --progress

python tools/audit_r56_5_oos_edge_validator.py
python -m unittest tests.test_oos_edge_validator_r56_5
python -u -m data.oos_edge_validator_r56_5 --overwrite-output --progress

python -m unittest discover -s tests

Expected r56.4-r1 markers
-------------------------
directional_net_r_applied=True
best_net_r_used_for_train_metrics=False
label_source=directional_long_short_net_r_SIGN_WIN_LOSS
net_r_source=long_net_r_OR_short_net_r_BY_CONDITION_DIRECTION

Expected r56.5-r1 markers
-------------------------
directional_net_r_applied=True
best_net_r_used_for_oos_metrics=False
label_source=directional_long_short_net_r_SIGN_WIN_LOSS
net_r_source=long_net_r_OR_short_net_r_BY_CONDITION_DIRECTION

Approval rule
-------------
Do not approve the earlier r56.5 result based on best_net_r.
Approve only after r56.4-r1 and r56.5-r1 pass local audit, tests, runtime, and full suite.
