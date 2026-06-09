# r55.7A-r1 Patch — Historical Observation Backfill Replay

## Run

```powershell
python tools/audit_r55_7a_bybit_derivatives_historical_observation_backfill_replay.py
python -m unittest tests.test_bybit_derivatives_historical_observation_backfill_replay_r55_7a
python -u -m data.bybit_derivatives_historical_observation_backfill_replay_r55_7a --overwrite-output --progress --target-observations 500
```

This step uses the frozen r55.4 signal and creates a separate historical observation backfill ledger. It does not replace r55.7 live observation.


## r55.7A-r1 hotfix

Adds a resolver for r55.3 candidate_id vs rulebook candidate_name mismatch. It can resolve the approved r55.4 signal from the candidate CSV/rulebook without changing the frozen signal rule.
