# AlSultanBot r56.0 — AutoEdge Discovery Engine Design Contract

**Version:** `0.45.7.56-r56.0`  
**Scope:** Design Contract + Anti-Overfit Search Space Freeze  
**Activation:** No activation, no paper start, no live trading, no orders.

## Purpose

r56.0 freezes the institutional contract for the AutoEdge Discovery Engine before any automated search is allowed.  
It does not run discovery, feature ranking, OOS validation, XGBoost, sizing, orders, or live/paper activation.

The step creates:

- `r56_0_design_contract.json`
- `r56_0_search_space_freeze.json`
- `r56_0_anti_overfit_controls.json`
- `r56_0_frozen_feature_buckets.csv`
- `r56_0_preapproved_economic_mechanisms.csv`
- `r56_0_report.json`
- `r56_0_artifact_manifest.json`

## Frozen Pipeline

| Stage | Name | Partition | Holdout Access | Tuning | Required Output |
|---|---|---:|---:|---:|---|
| S1 | Feature Importance Scan | Train only | No | No | `r56_1_feature_importance.csv` |
| S2 | Automated Condition Generation | Frozen search space | No | No | `r56_2_candidate_conditions_raw.csv` |
| S3 | Economic Logic Filter | Search space + train metadata | No | No | `r56_3_candidate_conditions_filtered.csv` |
| S4 | Train-Only Candidate Construction | Train only | No | No | `r56_4_oos_eligible_candidates.csv` |
| S5 | OOS Walk-Forward Validation | Holdout after candidate lock only | Yes | No | `r56_5_validated_edge_catalog.csv` |

## Gate Matrix

Every later r56.x implementation must enforce these gates. r56.0 only freezes and audits their definitions.

| Gate ID | Threshold | Partition | Hardness | Purpose |
|---|---:|---|---|---|
| `TRAIN_WIN_RATE` | `> 50.0%` | Train only | Hard | Candidate must beat the baseline before lock. |
| `TRAIN_NET_R` | `> 0.0R` | Train only | Hard | Expected value must be positive after costs. |
| `TRAIN_PROFIT_FACTOR` | `>= 1.05` | Train only | Hard | Gross profit must exceed gross loss. |
| `TRAIN_SAMPLE_COUNT` | `>= 500` | Train only | Hard | Reject low-power statistical artifacts. |
| `TRAIN_SYMBOL_COVERAGE` | `>= 4 symbols` | Train only | Hard | Reject single-symbol artifacts. |
| `TRAIN_TOP_SYMBOL_SHARE` | `<= 35%` | Train only | Hard | No one symbol may dominate the result. |
| `MAX_FEATURE_COUNT` | `<= 3` | Search space | Absolute | Prevent combinatorial overfit. |
| `ECONOMIC_RATIONALE` | Non-empty documented mechanism | Search space | Absolute | Reject black-box coincidences. |
| `FDR_CONTROL` | Benjamini-Hochberg `q <= 0.05` | Train only | Hard | Control multiple-testing false discovery risk. |
| `OOS_WIN_RATE` | `> 50.0%` | Holdout only after lock | Hard | Final unseen-data validation. |
| `OOS_NET_R` | `> 0.0R` | Holdout only after lock | Hard | Positive expected value after costs on unseen data. |
| `OOS_PROFIT_FACTOR` | `> 1.0` | Holdout only after lock | Hard | Unseen gross profit must exceed gross loss. |
| `OOS_SAMPLE_COUNT` | `>= 100` | Holdout only after lock | Hard | Minimum OOS inference floor. |
| `OOS_WINDOWS_PASSED` | `>= 3 of 6` | Holdout only after lock | Hard | Reject one-window luck. |
| `NO_OOS_TUNING` | `True` | Holdout only after lock | Absolute | No parameter modification after holdout observation. |

## Source Dependency

r56.1 may not start from arbitrary files. The frozen contract requires the r55.1 expanded derivatives dataset report:

```json
{
  "required_source": "r55_1_report.json",
  "required_key": "dataset_contract_passed",
  "required_value": true
}
```

The next implementation step must load the source report and verify the required key before feature scanning.

## TCA Cost Model Dependency

Stage S4 and Stage S5 must compute `net_r` using the r49.2 institutional TCA cost model. Gross-only returns are not valid for any Train or OOS gate.

Required rule:

```text
stage_4_train_candidate_builder_must_use_tca=True
stage_5_oos_validator_must_use_tca=True
gross_r_allowed_for_gate=False
```

This prevents the same cost-model blind spot that previously made raw edge candidates look better than they were after execution costs.

## TTL / Alpha Decay Requirement

Every discovered edge must be enrolled into a TTL review before portfolio assembly or edge weighting.

```text
edge_ttl_days=30
rolling_30_day_review_required=True
portfolio_assembly_allowed_without_ttl_enrollment=False
```

A candidate edge is retired or quarantined if a rolling 30-day review shows non-positive net R, win rate below its OOS benchmark, profit factor at or below 1.0, or a crowding/regime shift that invalidates the original rationale.

## Anti-Overfit Locks

- Chronological 70/30 split only.
- No non-chronological split.
- Maximum condition complexity: 3 features.
- Train sample minimum: 500.
- Minimum symbol coverage: 4 symbols.
- Top-symbol contribution maximum: 35%.
- Economic rationale required for every candidate.
- Candidate JSON lock and SHA-256 rule hash required before OOS.
- OOS cannot influence feature ranking, thresholds, buckets, or candidate selection.
- Benjamini-Hochberg FDR control required in later train-only candidate testing.
- r49.2 TCA cost model is mandatory for `net_r` in S4/S5.
- 30-day TTL / alpha-decay review enrollment is mandatory before portfolio assembly.

## Safety Boundaries

Required values:

```text
network_used=False
public_network_requests_executed=False
api_key_required=False
private_endpoint_used=False
signed_request_used=False
order_endpoint_used=False
paper_order_created=False
real_order_created=False
paper_start_allowed=False
live_trading=False
activation_created=False
xgb_retrained=False
sizing_modified=False
parameter_tuning_on_oos=False
holdout_used_for_selection=False
economic_rationale_required=True
train_test_split=CHRONOLOGICAL_70_30
max_condition_feature_count=3
```

## Data Module CLI Contract

The data entrypoint owns its own argparse layer and must support:

```powershell
python -u -m data.auto_edge_discovery_engine_r56 --overwrite-output --progress
python -u -m data.auto_edge_discovery_engine_r56 --help
python -u -m data.auto_edge_discovery_engine_r56 --module-level --help
```

The module is still only an entrypoint for contract generation. It must not start discovery, tuning, paper runtime, or live runtime.

## Expected Report Decision

A successful r56.0 run should return:

```text
r56_0_status=AUTO_EDGE_DISCOVERY_ENGINE_DESIGN_CONTRACT_COMPLETED
r56_0_decision=AUTO_EDGE_SEARCH_SPACE_FROZEN_READY_FOR_STAGE_1_IMPLEMENTATION_NO_ACTIVATION
r56_0_passed=True
next_step_allowed=r56.1_FEATURE_IMPORTANCE_SCANNER_TRAIN_ONLY_IMPLEMENTATION
next_activation_allowed=False
```

Additional required report fields:

```text
source_r55_1_dependency_check_created=True
tca_model_dependency_created=True
tca_required_in_stage_4=True
tca_required_in_stage_5=True
gross_r_allowed_for_gate=False
edge_ttl_requirement_created=True
edge_ttl_days=30
rolling_30_day_review_required=True
ttl_enrollment_required_before_portfolio_assembly=True
```

## PowerShell Run Order

```powershell
python tools/audit_r56_auto_edge_discovery_engine.py
python -m unittest tests.test_auto_edge_discovery_engine_r56
python -u -m data.auto_edge_discovery_engine_r56 --overwrite-output --progress
python -m unittest discover -s tests
```

## Approval Rule

Do not mark r56.0 as approved until the local audit, targeted unit test, module run, and full test suite all pass in the user's local project.
