# r57.8-r1 — Operator Approval Position Cap Correction

## Scope

This step corrects the r57.8 operator approval manual-start artifact position cap from `3` to `5`.

It does not start the runner, does not create paper orders, does not create real orders, does not use network, and does not enable live trading.

## Reason

r57.8 was approved with:

- `max_paper_capital_usd = 10000.0`
- `max_paper_positions = 3`

The operator requested restoring the prior paper-position cap to:

- `max_paper_positions = 5`

This step creates corrected r57.8-r1 artifacts while preserving no-auto-start boundaries.

## Inputs

```text
memory/auto_edge_discovery_engine_r56/r57_8_operator_approval_manual_start_package_report.json
```

## Outputs

```text
memory/auto_edge_discovery_engine_r56/r57_8_r1_operator_approval_position_cap_correction_report.json
memory/auto_edge_discovery_engine_r56/r57_8_r1_corrected_operator_approval_artifact.json
memory/auto_edge_discovery_engine_r56/r57_8_r1_corrected_manual_start_package.json
memory/auto_edge_discovery_engine_r56/r57_8_r1_position_cap_correction_audit.csv
memory/auto_edge_discovery_engine_r56/r57_8_r1_safety_review.csv
```

## Required command

```powershell
python -u -m data.autoedge_operator_approval_position_cap_correction_r57_8_r1 --overwrite --progress --operator-id LOCAL_OPERATOR --decision APPROVED --acknowledge-position-cap-correction --max-paper-capital-usd 10000 --max-paper-positions 5
```

## Expected decision

```text
R57_8_R1_OPERATOR_APPROVAL_POSITION_CAP_CORRECTION_PASSED_READY_FOR_R57_9_MANUAL_START_NO_AUTO_START
```

## Safety boundaries

- No auto-start
- No runner execution
- No runtime activation
- No paper order request
- No real order request
- No real order submission
- No live trading
- No network
