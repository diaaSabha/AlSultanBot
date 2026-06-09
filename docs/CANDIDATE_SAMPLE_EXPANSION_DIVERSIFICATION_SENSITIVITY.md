# Step r13.16-r1 — Candidate Sample Expansion & Diversification Sensitivity Review

## Purpose

Repair r13.16 package issues and run the intended large-sample sensitivity review.

This step expands the review sample from local `memory/**/*.csv` files and tests whether candidate concentration improves when the sample is larger.

## Fixed in r1

- Defines `STEP_NAME`.
- Exposes literal functions `derive_calibrated_score` and `derive_market_state`.
- Keeps threshold and score weights unchanged.
- Keeps all execution and trading flags disabled.

## Run

```powershell
python tools\audit_step_r13_16_candidate_sample_expansion.py
python -m unittest tests.test_candidate_sample_expansion_diversification_sensitivity -v
python -u -m research.candidate_sample_expansion_diversification_sensitivity --target-expanded-record-count 50000 --minimum-expanded-record-count 20000 --minimum-expanded-candidate-count 300 --overwrite --progress
python -m unittest discover -s tests
```
