AlSultanBot Mega Step r47.1-r1
Walk-Forward Hardening + OOS Stability Gate / Window Accounting Repair / No Activation
version=0.45.7.47-r47.1-r1

Apply this ZIP over the project root.

Run in Windows PowerShell:

python tools/audit_r47_1_walk_forward_hardening_oos_stability_gate.py
python -m unittest tests.test_walk_forward_hardening_oos_stability_gate
python -u -m data.walk_forward_hardening_oos_stability_gate --overwrite-output --progress
python -m unittest discover -s tests

This is a repair step after r47.1 failed with:
- NO_CANDIDATE_PASSED_WALK_FORWARD_OOS_STABILITY
- WALK_FORWARD_PARAMETER_VARIANCE_ABOVE_GATE

This step repairs window pass accounting and parameter variance precision diagnostics.
It does not relax the 0.05 stability gate and does not allow any activation.
