# AlSultanBot r49.3-r1 — Dynamic Sizing Input Contract Timestamp Coherence Hardening

## Scope
This hotfix hardens r49.3 so the Sizing Input Contract is only created when timestamp coherence covers **all required contract sources**:

1. Market / Public L2 OFI timestamp
2. Alpha Trigger timestamp
3. Portfolio State timestamp
4. TCA Cost Model timestamp
5. NATR / Information-Bar Geometry timestamp

This is review-only. It does not calculate position size, publish runtime parameters, create order intents, create paper orders, or call private endpoints.

## Required Sources

```text
memory\institutional_alpha_trigger_review\r49_alpha_trigger_snapshot.csv
memory\institutional_portfolio_state_review\r49_portfolio_state.csv
memory\institutional_atr_geometry_on_extended_information_bars\r48_9_r9_r1_extended_information_bar_geometry_candidates.csv
memory\institutional_l2_ofi_review\r49_l2_ofi_liquidity_snapshot.csv
memory\institutional_tca_review\r49_tca_cost_model.csv
```

The TCA source must include `tca_event_time_ms`.
The geometry/NATR source must include `natr_source_event_time_ms`.
Missing timestamp columns are schema blockers, not warnings.

## Timestamp Coherence Condition

```text
ΔT_sync = max(T_market, T_alpha, T_portfolio, T_tca, T_natr)
         - min(T_market, T_alpha, T_portfolio, T_tca, T_natr)
```

Default threshold:

```text
τ_max = 20 ms
```

If any timestamp is missing:

```text
CONTRACT_REJECTED_MISSING_SOURCE_TIMESTAMP
```

If all timestamps exist but ΔT_sync exceeds the threshold:

```text
CONTRACT_REJECTED_STALE_OR_DESYNCED_SOURCE
```

## Risk Capacity

```text
C_risk = NAV * R_global - open_risk_usd
```

If `C_risk <= 0`, the contract is rejected as risk saturated.

## Input Quality Ratio

```text
IQR = Alpha Score / (E[Cost]_TCA * NATR)
```

If IQR falls below the configured threshold, the contract is rejected as non-economic.

## Immutable Compiler

Accepted rows are compiled into a frozen dataclass payload with:

```text
seal_hash_sha256
source_hash_bundle_sha256
immutable_payload
```

The contract is not mutable after compilation.

## Governance

```text
No Proxy Pass
No Runtime
No Orders
No Paper Start
No Live Trading
No Private Endpoints
No Signed Requests
No Account Endpoints
No Order Endpoints
No Dynamic Sizing Calculation
RiskEngine remains final authority
```
