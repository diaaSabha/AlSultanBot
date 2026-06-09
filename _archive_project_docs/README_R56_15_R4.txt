AlSultanBot r56.15-r4 — Dedicated r56.15-r3 Read-Only Dashboard
Version: 0.45.7.56-r56.15-r4

Purpose:
- Add a separate read-only dashboard for r56.15-r3.
- Do not modify the old dashboard.
- Do not write dashboard payloads.
- Do not fetch market data.
- Do not control the pump.
- Do not create any paper or real orders.

Apply:
Extract this ZIP into:
C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

Validation:
python tools/audit_r56_15_r4_read_only_dashboard.py
python -m unittest tests.test_r56_15_r4_read_only_dashboard
python -u -m dashboard.r56_15_r3_read_only_dashboard --once
python -m unittest discover -s tests

Run dashboard only after validation:
.\.venv\Scripts\python.exe -u -m dashboard.r56_15_r3_read_only_dashboard --serve --port 8182 --auto-open

Manual browser URL:
http://127.0.0.1:8182/

Keep r56.15-r3 pump running separately. This dashboard is read-only.
