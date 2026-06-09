r50.5 — MID-Vol Micro-Maker Evidence Failure Attribution + Positive Sub-Cell Review

Copy package contents into the project root.

Run:

cd C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2
python -m unittest tests.test_information_bar_mid_vol_micro_maker_failure_attribution_r50_5
python tools\audit_r50_5_mid_vol_micro_maker_failure_attribution.py
python -u -m data.information_bar_mid_vol_micro_maker_failure_attribution_r50_5 --overwrite-output --progress

This step is diagnostic only. It consumes r50.4 artifacts and creates failure attribution, positive sub-cell review, gate pressure analysis, TCA coverage gaps, and sample-size power review.

No redesign. No tuning. No runtime. No orders. No paper start.
