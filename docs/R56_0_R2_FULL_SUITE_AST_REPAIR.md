# r56.0-r2 Full Suite AST Root-Cause Repair

The latest project-wide audit identified one concrete blocker:

`AST_PARSE_PROJECT_ONLY:tools\\audit_r53_1_label_first_feature_attribution.py`

This repair is deliberately narrow. It does not alter the r56.0 design contract,
does not implement AutoEdge discovery stages, and does not allow paper/live
activation. It restores project-wide audit parseability by replacing the broken
legacy audit file with a deterministic project-only AST audit wrapper.

## Why this fixes the 5 failing tests

The failing tests call broader audits that parse project files. A single syntax
failure inside `tools/audit_r53_1_label_first_feature_attribution.py` causes
those audits to return `overall_status=FAIL`, even when r56 targeted tests pass.

## Verification

Run:

```powershell
python tools/audit_r53_1_label_first_feature_attribution.py
python tools/audit_walk_forward_failure_attribution_diagnostics.py
python tools/audit_clean_full_project.py
python -m unittest tests.test_r56_0_r2_full_suite_ast_repair
python -m unittest discover -s tests
```
