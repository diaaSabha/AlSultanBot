# r51.1 Edge Evidence Post-Replay Triage + Gate Repair Diagnostic

Purpose: read r51.0 outputs after extended aggTrade collection and ATR SL/TP replay, then separate two different questions:

1. Is there enough replay sample to evaluate the strategy?
2. Did the strategy prove edge after ATR SL/TP and calibrated execution diagnostics?

This step does not change entry logic, exit parameters, sizing, runtime settings, or any trading path.

## What r51.1 diagnoses

- Actual replay trade sample sufficiency per execution mode.
- r51.0 mixed-gate condition where all-cell information-bar coverage can fail while replay trade sample is already statistically large.
- Execution-mode edge status.
- Direction attribution.
- Exit-reason attribution.
- Symbol x bar-family attribution.

## Safety boundaries

- No network calls.
- No API keys.
- No private endpoints.
- No signed requests.
- No paper orders.
- No real orders.
- No paper start.
- No live trading.
- No runtime publish.
- No grid search or threshold tuning.

## Run

```powershell
python tools/audit_r51_1_edge_evidence_post_replay_triage.py
python -m unittest tests.test_edge_evidence_post_replay_triage_r51_1
python -u -m data.edge_evidence_post_replay_triage_r51_1 --overwrite-output --progress
```

Expected next step if replay sample is sufficient but edge failed:

`R51_2_DIRECTION_AND_R48_BRAIN_GATE_RECONSTRUCTION_NO_ACTIVATION`
