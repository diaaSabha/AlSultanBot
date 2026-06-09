Mega Step r48.0 — Market Brain Kernel Skeleton + Source-of-Truth
Public Data Only / No Activation

PURPOSE
- Start the Adaptive Trading Brain rebuild.
- Create the central Market Brain Kernel contracts and source-of-truth manifest.
- Stop extending the rejected r47 static 15m rule path.
- Do not build strategy logic, XGBoost, online learning, sizing, or runtime activation in this step.

FILES
- research/market_brain_constants.py
- research/market_brain_contracts.py
- research/market_brain_kernel.py
- data/market_brain_kernel_r48_smoke.py
- tests/test_market_brain_kernel_static.py
- tools/audit_r48_0_market_brain_kernel_source_of_truth.py
- config/market_brain_source_of_truth.json
- docs/R48_0_MARKET_BRAIN_KERNEL_SOURCE_OF_TRUTH.md

POWERSHELL COMMANDS
python tools/audit_r48_0_market_brain_kernel_source_of_truth.py
python -m unittest tests.test_market_brain_kernel_static
python -u -m data.market_brain_kernel_r48_smoke --overwrite-output --progress
python tools/audit_clean_full_project.py
python -m unittest discover -s tests

EXPECTED MODULE OUTPUT
r48_0_status=MARKET_BRAIN_KERNEL_SOURCE_OF_TRUTH_COMPLETED
r48_0_decision=MARKET_BRAIN_KERNEL_SOURCE_OF_TRUTH_READY_FOR_REGIME_CLASSIFIER_REVIEW
foundation_only=True
source_of_truth_passed=True
next_dynamic_regime_classifier_allowed=True
next_feature_drift_detector_allowed=False
next_adaptive_entry_allowed=False
next_xgboost_probability_gate_allowed=False
next_online_shadow_learning_allowed=False

NEXT STEP IF APPROVED
r48.1 — Dynamic Regime Classifier + State Stability
