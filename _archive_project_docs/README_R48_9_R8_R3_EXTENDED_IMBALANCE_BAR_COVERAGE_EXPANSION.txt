r48.9-r8-r3 — Extended Imbalance Bar Coverage Expansion
Version: 0.45.7.48-r48.9-r8-r3

Install from project root by extracting this package into:
C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

Run checks:
python tools\audit_r48_9_r8_r3_extended_imbalance_bar_coverage_expansion.py
python -m unittest tests.test_institutional_extended_imbalance_bar_coverage_expansion_r48

Smoke run:
python -u -m data.institutional_extended_imbalance_bar_coverage_expansion_r48 --smoke --overwrite-output --progress

Full run:
python -u -m data.institutional_extended_imbalance_bar_coverage_expansion_r48 --overwrite-output --progress

Outputs:
memory\institutional_event_tape_extended_imbalance_public\r48_9_r8_r3_extended_imbalance_coverage_report.json
memory\institutional_event_tape_extended_imbalance_public\r48_9_r8_r3_pagination_manifest.csv
memory\institutional_event_tape_extended_imbalance_public\r48_9_r8_r3_information_bar_coverage.csv
memory\institutional_event_tape_extended_imbalance_public\r48_9_r8_r3_r9_readiness_contract.csv
memory\institutional_event_tape_extended_imbalance_public\r48_9_r8_r3_extended_information_bar_summary.csv

This is a data-depth expansion only. No replay, no runtime publish, no orders, no paper start, no parameter tuning.
