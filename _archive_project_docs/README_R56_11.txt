AlSultanBot r56.11 — Local Read-Only Paper Runner Dry-Run Review
Paper Only / Local Inputs First / Optional Public Market Data Later / No Real Credentials / No Real Orders / No Auto-Start

Install by copying the package folders into the project root:
C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

Run:
python tools/audit_r56_11_local_read_only_paper_runner_dry_run.py
python -m unittest tests.test_local_read_only_paper_runner_dry_run_r56_11
python -u -m data.local_read_only_paper_runner_dry_run_r56_11 --overwrite-output --progress
python -m unittest discover -s tests

Expected module PASS:
r56_11_status=LOCAL_READ_ONLY_PAPER_RUNNER_DRY_RUN_REVIEW_COMPLETED
r56_11_decision=LOCAL_READ_ONLY_PAPER_RUNNER_DRY_RUN_REVIEW_PASSED_NO_ORDERS_NO_AUTO_START
source_r56_10_passed=True
operator_approval_valid=True
paper_runtime_manual_start_allowed=True
local_read_only_paper_runner_bootstrap_ready=True
dry_run_review_executed=True
dry_run_review_passed=True
paper_runtime_started=False
paper_runtime_autostart_enabled=False
runner_execution_started=False
real_credentials_loaded=False
paper_order_request_created=False
real_order_request_created=False
live_trading=False
network_used=False
r56_11_passed=True
next_step_allowed=CONTROLLED_PAPER_RUNTIME_START_REVIEW_NO_REAL_ORDERS
