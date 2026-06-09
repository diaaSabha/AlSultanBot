AlSultanBot Mega Step r48.9-r2 — Live Public Failure Attribution + Component Contribution Breakdown

Install by extracting over project root with Replace files.

Run:
  python tools/audit_r48_9_r2_live_public_failure_attribution_component_breakdown.py
  python -m unittest tests.test_live_public_failure_attribution_component_breakdown
  python -u -m data.live_public_failure_attribution_component_breakdown_r48_smoke --overwrite-output --progress
  python tools/audit_clean_full_project.py
  python -m unittest discover -s tests

Expected if r48.9-r1 output exists:
  r48_9_r2_status=LIVE_PUBLIC_FAILURE_ATTRIBUTION_COMPONENT_BREAKDOWN_COMPLETED
  r48_9_r2_decision=LIVE_PUBLIC_FAILURE_ATTRIBUTION_READY_FOR_REMEDIATION_PLANNING
  next_controlled_paper_pilot_start_package_allowed=False
  r48_9_r2_passed=True

This is not a trading approval. It only ranks the failure source before repair.
