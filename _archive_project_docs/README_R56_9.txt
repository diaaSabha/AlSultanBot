AlSultanBot r56.9 — Operator Approval Artifact Issuance + Paper Runtime Manual Start Readiness
Paper Only / No Real Credentials / No Real Orders / No Auto-Start

Apply this package from project root:
C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

Validation without issuing approval artifact:
python tools/audit_r56_9_operator_approval_artifact.py
python -m unittest tests.test_operator_approval_artifact_r56_9
python -u -m data.operator_approval_artifact_r56_9 --overwrite-output --progress
python -m unittest discover -s tests

Expected default state:
operator_approval_artifact_loaded=False
operator_approval_valid=False
paper_runtime_manual_start_allowed=False
paper_runtime_started=False
next_step_allowed=AWAIT_OPERATOR_APPROVAL_ARTIFACT

Optional explicit operator approval issuance, only when approved by operator:
python -u -m data.operator_approval_artifact_r56_9 --overwrite-output --progress --issue-operator-approval --operator-name "Diaa Sabha"

Even with approval issued:
paper_runtime_started=False
paper_runtime_autostart_enabled=False
real_credentials_loaded=False
paper_order_request_created=False
real_order_request_created=False
live_trading=False
