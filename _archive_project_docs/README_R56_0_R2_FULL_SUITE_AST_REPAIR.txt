AlSultanBot r56.0-r2 — Full Suite AST Root-Cause Repair / No Route Change

Root cause shown in the user's latest audit output:
  blocker_summary=['AST_PARSE_PROJECT_ONLY:tools\\audit_r53_1_label_first_feature_attribution.py']

This package replaces only:
  tools/audit_r53_1_label_first_feature_attribution.py

Optional verification test:
  tests/test_r56_0_r2_full_suite_ast_repair.py

Purpose:
  - Make the broken r53.1 audit file parseable.
  - Keep audit scope project-only.
  - Exclude .venv, site-packages, memory, cache, and generated output folders.
  - Preserve no-activation boundaries.
  - Do not change r56 search-space contract.
  - Do not start r56.1.

Commands:
  python tools/audit_r53_1_label_first_feature_attribution.py
  python tools/audit_walk_forward_failure_attribution_diagnostics.py
  python tools/audit_clean_full_project.py
  python -m unittest tests.test_r56_0_r2_full_suite_ast_repair
  python -m unittest discover -s tests

Approval rule:
  r56.0 remains HOLD until full unittest discover returns OK.
