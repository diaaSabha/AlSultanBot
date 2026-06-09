# AlSultanBot Mega Step r43.0-r1-r1 patch1

Patch target: legacy r43 full-suite stabilization.

This package fixes the two observed failing assertions in:

```text
tests/test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate.py
```

Install by copying/extracting the package contents into the project root with overwrite.

Run:

```powershell
python -m tools.audit_r43_0_r1_r1_patch1
python -m unittest tests.test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate_r1_r1_patch
python -m unittest tests.test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate
python -m unittest discover -s tests
```

Safety boundaries remain locked:

```text
Paper Runtime Only
Public Live Data Evidence accounting only
No Real Credentials
No Private Endpoint Execution
No Signed Requests
No Orders
No Live Trading
No candidate activation
No runtime/config publish
```
