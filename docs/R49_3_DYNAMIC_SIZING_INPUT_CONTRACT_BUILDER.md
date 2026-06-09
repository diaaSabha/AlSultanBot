# AlSultanBot r49.3 — Dynamic Sizing Input Contract Builder

## Scope

This Mega Step builds the strict institutional input contract that separates raw source data from executable-grade sizing inputs.
It does **not** calculate dynamic sizing. It compiles and seals immutable inputs for a future Dynamic Sizing Engine.

## Required sources

The builder does not use proxies and does not create default NAV, default alpha, default risk, or default liquidity.
The required artifacts are:

- `memory/institutional_alpha_trigger_review/r49_alpha_trigger_snapshot.csv`
- `memory/institutional_portfolio_state_review/r49_portfolio_state.csv`
- `memory/institutional_atr_geometry_on_extended_information_bars/r48_9_r9_r1_extended_information_bar_geometry_candidates.csv`
- `memory/institutional_l2_ofi_review/r49_l2_ofi_liquidity_snapshot.csv`
- `memory/institutional_tca_review/r49_tca_cost_model.csv`

Optional open-position risk ledger:

- `memory/institutional_portfolio_state_review/r49_open_positions_risk.csv`

If the open-position ledger exists, open risk is calculated as:

```text
SUM(open_size_usd * distance_to_stop_pct / 100)
```

If it does not exist, the explicit `open_risk_usd` field in the portfolio state artifact is used.

## Core modules

### 1. Super-State Aggregator

Aggregates in one review payload:

- alpha trigger state
- portfolio NAV, margin, and open risk
- L2 OFI, micro-price, liquidity, spread
- pre-trade TCA expected slippage
- information-bar NATR and effective risk

### 2. Latency & Sync Guard

The timestamp coherence condition is enforced over market, alpha, and portfolio event times:

```text
ΔT_sync = max(T_market, T_alpha, T_portfolio) - min(T_market, T_alpha, T_portfolio)
```

Default hard gate:

```text
ΔT_sync <= 20 ms
```

If the gate fails, the contract is rejected as stale/desynced data.

### 3. Absolute Risk Capacity Validator

```text
C_risk = NAV * R_global - open_risk_usd
```

When the optional open-position ledger is provided, `open_risk_usd` is calculated from:

```text
Σ(open_size_usd * distance_to_stop_pct / 100)
```

If `C_risk <= 0`, the contract is rejected as risk saturated.

### 4. Input Quality Ratio

```text
IQR = Alpha Score / (E[Cost]_TCA * NATR)
```

Default hard gate:

```text
IQR >= 0.10
```

If the gate fails, the contract is rejected as non-economic input.

### 5. Immutable Compiler and cryptographic seal

Accepted rows are compiled into a frozen dataclass:

```text
SizingInputContract_v1
```

Each accepted contract receives:

- `contract_id`
- `seal_hash_sha256`
- `source_hashes`
- `source_hash_bundle_sha256`

Any mutation attempt on the contract is rejected by the frozen dataclass contract.

## Outputs

Output directory:

```text
memory/institutional_dynamic_sizing_review
```

Main artifact consumed by r49.0-r1:

```text
r49_dynamic_sizing_input.csv
```

Additional artifacts:

```text
r49_3_dynamic_sizing_input_contract_report.json
r49_3_sizing_input_contracts.jsonl
r49_3_source_status.csv
r49_3_rejection_gates.csv
r49_3_input_quality_review.csv
r49_3_dynamic_sizing_input_contract_audit.csv
```

## Decisions

Missing required sources:

```text
DYNAMIC_SIZING_INPUT_CONTRACT_BLOCKED_REQUIRED_SOURCE_ARTIFACTS_NO_PROXY_PASS
```

Schema failures:

```text
DYNAMIC_SIZING_INPUT_CONTRACT_BLOCKED_SCHEMA_FAILURE_NO_PROXY_PASS
```

Sources valid but all rows rejected by sync/risk/IQR gates:

```text
DYNAMIC_SIZING_INPUT_CONTRACT_REJECTED_BY_GATES_NO_SIZING_INPUT
```

At least one accepted immutable sealed contract:

```text
DYNAMIC_SIZING_INPUT_CONTRACT_READY_FOR_R49_STRICT_COST_DRAG_NO_RUNTIME_CHANGE
```

## Governance

This step is review-only:

- No private endpoints
- No signed requests
- No account endpoints
- No order endpoints
- No withdrawal endpoints
- No orders
- No paper start
- No live trading
- No runtime parameter publishing
- No dynamic sizing calculation
- No proxy pass
