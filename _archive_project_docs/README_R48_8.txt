
AlSultanBot Mega Step r48.8-r3 — Operator Sign-Off / Controlled Paper Pilot Approval

Run from project root after r48.7 is approved:

python tools/audit_r48_8_operator_signoff_controlled_paper_pilot.py
python -m unittest tests.test_operator_signoff_controlled_paper_pilot_approval
python -u -m data.operator_signoff_controlled_paper_pilot_r48_smoke --overwrite-output --progress
python tools/audit_clean_full_project.py
python -m unittest discover -s tests

Expected default smoke outcome:

r48_8_status=OPERATOR_SIGNOFF_CONTROLLED_PAPER_PILOT_APPROVAL_PACKAGE_COMPLETED
r48_8_decision=OPERATOR_SIGNOFF_PACKAGE_READY_FOR_HUMAN_APPROVAL_NO_AUTO_START
version=0.45.7.48-r48.8-r3
source_r48_7_report_loaded=True
source_r48_7_passed=True
operator_signoff_required=True
operator_signoff_template_created=True
operator_signed_off=False
operator_decision=PENDING
paper_pilot_approved_now=False
paper_pilot_start_allowed=False
paper_trading_gate_open=False
next_controlled_paper_pilot_start_allowed=False
r48_8_passed=True
blocker_summary=[]

Optional explicit approval artifact command after human review:

python -u -m data.operator_signoff_controlled_paper_pilot_r48_smoke --overwrite-output --progress --operator-id LOCAL_OPERATOR --decision APPROVED --acknowledge-all --max-paper-capital-usd 10000 --max-paper-positions 4

Even explicit approval does not start paper trading. It only allows the next controlled start package.


SOURCE_READINESS_DERIVATION_REPAIR: r48.8-r3 derives r48.7 readiness from readiness_level, readiness_level, integration_score, blocker_count, operator recommendation, and optional check fields when r48_7_passed is not persisted in the advisory JSON. paper_trading_gate_open=False remains expected before operator sign-off.

R2 repair: source readiness is derived from the full r48.7 evidence set and can override stale explicit false r48_7_passed when all institutional readiness fields are valid.
Smoke output must print version=0.45.7.48-r48.8-r3 and r48_8_status=OPERATOR_SIGNOFF_CONTROLLED_PAPER_PILOT_APPROVAL_R3_PACKAGE_COMPLETED; otherwise the hotfix was not applied.
