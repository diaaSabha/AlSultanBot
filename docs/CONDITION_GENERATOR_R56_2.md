# AlSultanBot r56.2 — Condition Generator / Frozen Search Space Only / No Data Read

Version: `0.45.7.56-r56.2`

## Purpose

r56.2 converts r56.1 eligible ranked features and the frozen r56.0 bucket contract into raw candidate conditions. It is purely combinatorial and must not read the r55.1 dataset, Train rows, Holdout rows, OOS data, runtime state, credentials, or exchange endpoints.

## Inputs

- `memory/auto_edge_discovery_engine_r56/r56_1_feature_importance.csv`
- r56.0 frozen bucket definitions from:
  - `research.auto_edge_discovery_engine_r56` exports, or
  - r56.0 frozen bucket CSV artifacts, or
  - the embedded r56.0 frozen bucket contract when r56.0 contract is present but did not materialise bucket rows.

## Output

- `memory/auto_edge_discovery_engine_r56/r56_2_candidate_conditions_raw.csv`
- `memory/auto_edge_discovery_engine_r56/r56_2_condition_generator_report.json`
- `memory/auto_edge_discovery_engine_r56/r56_2_artifact_manifest.json`

## Generated condition structure

Each condition has:

```json
{
  "condition_id": "R56_C_00042_SHORT",
  "features_used": ["bybit_funding_z", "bybit_ls_ratio"],
  "bucket_ids": ["FUNDING_EXTREME_LONG", "LS_CROWDED_LONG"],
  "direction": "SHORT",
  "mechanism_hint": "CROWDING_REVERSAL",
  "economic_rationale": "...",
  "feature_count": 2,
  "complexity_level": "L2",
  "direction_allowed": true,
  "condition_hash": "sha256:..."
}
```

## Generation algorithm

- L1: single feature × bucket × LONG/SHORT, pruned by `bucket.allowed_directions`.
- L2: two-feature AND combinations, direction allowed only when all selected buckets allow the same direction.
- L3: three-feature AND combinations, using only the top 5 eligible features from r56.1.
- Maximum feature count is always 3.
- Every condition hash is deterministic and unique.
- Every condition must contain a mechanism hint and economic rationale.

## Acceptance gates

- `raw_condition_count >= 100`
- all condition hashes unique
- `max_feature_count_observed <= 3`
- direction pruning applied
- every condition has a mechanism hint
- no data read
- `holdout_used=False`
- no activation, no paper start, no live trading, no orders

## Safety boundaries

r56.2 does not read:

- r55.1 feature dataset
- Train rows
- Holdout rows
- OOS data
- live/public/private endpoints
- API keys
- runtime configs

r56.2 does not create:

- order request
- real order
- paper order
- activation
- runtime parameter publish

## r56.2-r1 Focused Repair

This revision uses the full frozen r56.0 feature universe instead of r56.1 eligible=True rows:

```python
from research.auto_edge_discovery_engine_r56 import allowed_feature_names
eligible_features = list(allowed_feature_names())
```

Fallbacks preserve the same frozen 10-feature contract when the module export is unavailable in unit-test fixtures. No dataset or Holdout data is read.
