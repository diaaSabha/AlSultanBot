# Step r10.2 Install and Run

Copy the package contents into the project root:

```powershell
cd C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2
Expand-Archive -Path .\AlSultanBot_Step_r10_2_Decision_Stack_Integrity_No_Leakage_Review.zip -DestinationPath . -Force
```

Run the audit:

```powershell
python tools\audit_step_r10_2_decision_stack_integrity_no_leakage.py
```

Run the unit test:

```powershell
python -m unittest tests.test_smart_growth_decision_stack_integrity_no_leakage_review -v
```

Run the review:

```powershell
python -u -m research.smart_growth_decision_stack_integrity_no_leakage_review --overwrite --progress
```

Optional full suite after local review passes:

```powershell
python -m unittest discover -s tests
```

Expected decision:

```text
DECISION_STACK_INTEGRITY_NO_LEAKAGE_REVIEW_READY_FOR_WALK_FORWARD
```
