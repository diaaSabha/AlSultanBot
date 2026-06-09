# r51.2 — Direction + r48 Brain Gate Reconstruction Diagnostic / No Activation

## Purpose

r51.1 proved that the r51.0 replay sample is statistically sufficient but that edge still failed after ATR SL/TP. r51.2 therefore stops treating data quantity, ATR, timeframe, or fixed 3-bar exit as the main blocker and tests the remaining structural hypothesis:

- the active direction logic may be wrong;
- r48 brain layers may be useful only after true event-bar alignment;
- any profitable result must remain diagnostic until shadow replay confirms it.

## What r51.2 does

1. Reads the r51.1 post-replay triage report.
2. Confirms the required precondition: sufficient replay sample + failed edge after ATR SL/TP.
3. Reads r51/r48 event-bar evidence.
4. Replays four direction variants:
   - `ORIGINAL_MEAN_REVERSION`
   - `FLIPPED_MOMENTUM`
   - `BRAIN_FILTERED_MEAN_REVERSION`
   - `BRAIN_ALIGNED_DIRECTION`
5. Produces attribution by execution mode, direction source, and gate rejection reason.
6. Audits r48 source alignment before allowing any brain-gate conclusion.

## Strict exclusions

r51.2 does not activate trading. It does not publish runtime parameters. It does not create paper or real orders. It does not use private endpoints, signed requests, account endpoints, order endpoints, API keys, or live trading. It does not retrain XGBoost or persist model weights. It does not perform grid search or threshold tuning.

## Outputs

Default output directory:

```text
memory/direction_brain_gate_reconstruction_r51_2
```

Primary artifacts:

```text
r51_2_direction_brain_gate_reconstruction_report.json
r51_2_direction_variant_replay_summary.csv
r51_2_direction_variant_replay_trades.csv
r51_2_direction_variant_blocked_or_cancelled.csv
r51_2_brain_source_alignment_audit.csv
r51_2_gate_rejection_attribution.csv
r51_2_direction_source_attribution.csv
r51_2_integrity_audit.csv
r51_2_console_summary.txt
```

## Decision interpretation

Possible outcomes:

- `DIRECTION_BRAIN_GATE_RECONSTRUCTION_HELD_MISSING_INPUTS_NO_ACTIVATION`
- `DIRECTION_BRAIN_GATE_RECONSTRUCTION_HELD_PRECONDITION_NOT_MET_NO_ACTIVATION`
- `DIRECTION_BRAIN_GATE_RECONSTRUCTION_HELD_NO_EDGE_VARIANT_NO_ACTIVATION`
- `DIRECTION_BRAIN_GATE_RECONSTRUCTION_DIAGNOSTIC_CANDIDATE_HELD_FOR_BRAIN_ALIGNMENT_NO_ACTIVATION`
- `DIRECTION_BRAIN_GATE_RECONSTRUCTION_DIAGNOSTIC_CANDIDATE_READY_FOR_SHADOW_REPLAY_NO_ACTIVATION`

Even when a diagnostic candidate is found, r51.2 keeps:

```text
paper_start_allowed=False
runtime_parameters_published=False
real_order_created=False
edge_evidence_approved_for_activation=False
```

## Run commands

```powershell
python tools/audit_r51_2_direction_brain_gate_reconstruction.py
python -m unittest tests.test_direction_brain_gate_reconstruction_r51_2
python -u -m data.direction_brain_gate_reconstruction_r51_2 --overwrite-output --progress
```

Optional bounded diagnostic run for fast review on large evidence:

```powershell
python -u -m data.direction_brain_gate_reconstruction_r51_2 --overwrite-output --progress --max-replay-rows-per-symbol-family 5000
```

The bounded command is diagnostic-only and must not be used as final edge approval.
