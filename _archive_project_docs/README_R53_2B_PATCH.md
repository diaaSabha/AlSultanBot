# AlSultanBot r53.2B Patch

Install by copying this patch over the project root.

Run:

```powershell
python tools/audit_r53_2b_candidate_gate_breakeven_review.py
python -m unittest tests.test_candidate_gate_breakeven_review_r53_2b
python -u -m data.candidate_gate_breakeven_review_r53_2b --overwrite-output --progress
```

Optional explicit gate:

```powershell
python -u -m data.candidate_gate_breakeven_review_r53_2b --overwrite-output --progress --dynamic-breakeven-review-gate 0.482
```
