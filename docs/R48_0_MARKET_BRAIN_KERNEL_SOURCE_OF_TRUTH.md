# r48.0 — Market Brain Kernel Skeleton + Source-of-Truth

## Purpose

r48.0 starts the adaptive trading brain rebuild. It does **not** create a strategy, XGBoost model, online learner, sizing layer, or runtime activation. Its only job is to create one central source-of-truth for the next intelligence layers.

## Why this step exists

r47 closed with a clean project but rejected the static 15m rule path. The next phase must not continue patching range-position / momentum / hurst filters. The project needs one kernel that later layers can plug into:

1. Dynamic Regime Classifier
2. Feature Drift Detector
3. No-Trade Intelligence
4. Adaptive Entry Intelligence MTF
5. XGBoost Probability Gate
6. Online Shadow Learning

## Files added

```text
research/market_brain_constants.py
research/market_brain_contracts.py
research/market_brain_kernel.py
data/market_brain_kernel_r48_smoke.py
tests/test_market_brain_kernel_static.py
tools/audit_r48_0_market_brain_kernel_source_of_truth.py
config/market_brain_source_of_truth.json
docs/R48_0_MARKET_BRAIN_KERNEL_SOURCE_OF_TRUTH.md
README_R48_0.txt
```

## What r48.0 does

- Defines typed contracts: `BrainInput`, `BrainOutput`, `RegimeSnapshot`, `DriftSnapshot`, `EntryIntelligenceSnapshot`, and `ShadowLearningSnapshot`.
- Defines `MarketBrainKernel` as a foundation-only central decision shell.
- Creates a source-of-truth manifest for r48 modules.
- Marks legacy r47 static-rule path as archived context, not as a path to extend.
- Writes a source-of-truth report under `memory/market_brain_kernel_source_of_truth`.

## What r48.0 deliberately does not do

- No strategy signal.
- No XGBoost.
- No online learning updates.
- No Kelly or position sizing.
- No private connectivity.
- No order submission.
- No live runtime activation.

## Acceptance criteria

```text
r48_0_audit_status=PASS
unit test passes
module smoke writes report
source_of_truth_passed=True
audit_clean_full_project remains PASS
full unittest discover remains OK
```

## Next step after approval

```text
r48.1 — Dynamic Regime Classifier + State Stability
```

r48.1 must focus only on regime classification, flip rate, state smoothing, minimum run length, and state confidence.
