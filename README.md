# AlSultanBot CleanFull Rebuild v0.45.4.2

Professional Labeling & Evaluation Architecture / No Runtime.

This clean project structure is a research-governed foundation for building a Smart Growth Engine without legacy runtime conflicts.

## Current status

- Runtime disabled.
- Live trading disabled.
- No API key.
- No private endpoints.
- No signed requests.
- No order routes.
- No PaperBroker fills.
- No ML / EV / Kelly / leverage.
- Professional labeling architecture contracts added.

## What changed in v0.45.4.2

This version does **not** add a trading runtime. It adds the professional event labeling and evaluation architecture required before any condition-gated trigger test:

1. ATR-adaptive triple-barrier event labeling policy.
2. Contextual trigger filter policy.
3. Cross-sectional ranking policy for true relative strength / top-gainer detection.
4. Cost and slippage hurdle-rate policy.
5. Expectancy-based evaluation policy.
6. Symbol × timeframe × variant reporting policy.
7. Measurement-integrity policy preventing zero-trade winners, fake evidence, and fake benchmarks.

Run:

```powershell
python app.py
python tools/audit_clean_full_project.py
python tools/audit_professional_labeling_architecture.py
python -m unittest discover -s tests
```

## v0.45.4.2 Adaptive Market Intelligence Report Reader + Decision Explainability Review

Run:

```powershell
python tools/audit_adaptive_market_intelligence_mega_step.py
python -u -m research.adaptive_market_intelligence_mega_step --overwrite --progress --smoke
```
