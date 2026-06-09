# Exit Repair Contract Freeze Replay Instructions

Candidate: `COMBINED_BALANCED_BREATHING_ROOM`

This freeze allows only shadow replay contract validation.

## Required previous step

```powershell
python -u -m research.exit_repair_limited_monte_carlo_walk_forward_review --overwrite --progress
```

## Contract freeze replay

```powershell
python -u -m research.exit_repair_contract_freeze_review --overwrite --progress
```

## Safety

No runtime change.
No parameter change.
No close order.
No real order.
No live trading.
No config write.
