# Mega Step r22.2 — Install and Run

```powershell
python tools\audit_step_r22_2_multi_page_dashboard.py
python -m unittest tests.test_multi_page_professional_operator_dashboard_functional_rebuild -v
python -u -m data.multi_page_professional_operator_dashboard_functional_rebuild --overwrite --progress
python -m unittest discover -s tests
```

Open dashboard:

```powershell
start .\memory\multi_page_professional_operator_dashboard_functional_rebuild\index.html
```
