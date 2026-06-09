# r43.0-r1-r1 patch3 install

Unzip this package directly into the project root:

`C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2`

Then run:

```powershell
python .\VERIFY_R43_PATCH3_VERSION.py
python -m tools.audit_r43_0_r1_r1_patch3
python -m unittest tests.test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate_r1_r1_patch3
python -m unittest tests.test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate
python -m unittest discover -s tests
```

Expected version output:

```text
0.43.0-r1-r1-patch3
```
