# r43.0-r1-r1 patch2 installation

Extract this ZIP directly into the project root:

`C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2`

The ZIP intentionally has no wrapper folder, so `research/`, `tests/`, and `tools/` overwrite directly.

Run:

```powershell
python .\VERIFY_R43_PATCH2_VERSION.py
python -m tools.audit_r43_0_r1_r1_patch2
python -m unittest tests.test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate_r1_r1_patch2
python -m unittest tests.test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate
python -m unittest discover -s tests
```

Expected version output:

```text
0.43.0-r1-r1-patch2
```

No trading risk level is opened.
