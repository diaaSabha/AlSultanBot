AlSultanBot r56.10-r1 — Paper Runtime Manual Start Review + Local Read-Only Paper Runner Bootstrap
Paper Only / Public or Local Inputs Only / No Real Credentials / No Real Orders / No Auto-Start

Install:
  Extract this ZIP into:
  C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

Run:
  python tools/audit_r56_10_paper_runtime_manual_start_review.py
  python -m unittest tests.test_paper_runtime_manual_start_review_r56_10
  python -u -m data.paper_runtime_manual_start_review_r56_10 --overwrite-output --progress
  python -m unittest discover -s tests

Expected if r56.9 operator approval artifact is valid:
  r56_10_status=PAPER_RUNTIME_MANUAL_START_REVIEW_COMPLETED
  r56_10_decision=PAPER_RUNTIME_MANUAL_START_REVIEW_PASSED_LOCAL_READ_ONLY_BOOTSTRAP_READY_NO_AUTO_START
  operator_approval_valid=True
  paper_runtime_manual_start_allowed=True
  manual_start_review_passed=True
  local_read_only_paper_runner_bootstrap_ready=True
  paper_runtime_started=False
  paper_runtime_autostart_enabled=False
  runner_execution_started=False
  real_credentials_loaded=False
  private_endpoint_used=False
  signed_request_used=False
  order_endpoint_used=False
  paper_order_request_created=False
  real_order_request_created=False
  live_trading=False
  network_used=False
  r56_10_passed=True
  next_step_allowed=LOCAL_READ_ONLY_PAPER_RUNNER_DRY_RUN_REVIEW_NO_ORDERS

This package does not start paper runtime. It only creates a reviewed local read-only bootstrap contract.


r56.10-r1 repair note:
- Accepts r56.9-validated r56.7/r56.8 source evidence when direct legacy r56_7_report.json or r56_8_report.json files are not present.
- This is a source-bridge repair only; it does not start runtime and does not change order/network boundaries.
