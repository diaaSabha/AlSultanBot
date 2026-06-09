# AlSultanBot r53.2 Patch

Mega Step:

```text
r53.2 — Fixed Signal Candidate Construction / Train Only / No Activation
```

## Apply

Copy the patch contents into the project root:

```text
C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2
```

## Run

```powershell
python tools/audit_r53_2_fixed_signal_candidate_construction.py
python -m unittest tests.test_fixed_signal_candidate_construction_r53_2
python -u -m data.fixed_signal_candidate_construction_r53_2 --overwrite-output --progress
```

## Output

```text
memory/fixed_signal_candidate_construction_r53_2/
```

## Safety Boundary

This is train-only candidate construction. It is not OOS validation, not paper start, not runtime publish, and not trading activation.
