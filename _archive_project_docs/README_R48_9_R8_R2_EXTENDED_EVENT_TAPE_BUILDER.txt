r48.9-r8-r2 — Extended Institutional Event Tape Builder
Version: 0.45.7.48-r48.9-r8-r2

Install by extracting this zip into:
C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

Run audit:
python tools\audit_r48_9_r8_r2_extended_event_tape_builder.py

Run tests:
python -m unittest tests.test_institutional_extended_event_tape_builder_r48

Smoke run only:
python -u -m data.institutional_extended_event_tape_builder_r48 --smoke --overwrite-output --progress

Full diagnostic run:
python -u -m data.institutional_extended_event_tape_builder_r48 --overwrite-output --progress

Recommended default:
- 9 symbols
- 25,000 aggTrades per symbol
- public /api/v3/aggTrades only
- no klines
- no replay
- no orders
- no paper start
- no runtime publish

Outputs:
memory\institutional_event_tape_extended_public\r48_9_r8_r2_extended_event_tape_report.json
memory\institutional_event_tape_extended_public\r48_9_r8_r2_pagination_manifest.csv
memory\institutional_event_tape_extended_public\r48_9_r8_r2_information_bar_coverage.csv
memory\institutional_event_tape_extended_public\r48_9_r8_r2_r9_readiness_contract.csv
memory\institutional_event_tape_extended_public\r48_9_r8_r2_extended_information_bar_summary.csv

Important:
This step does not approve replay or paper start. It only creates a deep event tape and verifies whether r9-r1 ATR geometry is allowed for review.
