# r49.1 — Public L2/OFI Liquidity Snapshot Builder

## Scope

This Mega Step builds a strict public-market-data L2/OFI liquidity snapshot artifact for the r49.0-r1 Cost-Drag Engine.

It is not a trading step. It does not create orders, does not use account data, does not use API keys, does not use signed requests, and does not publish runtime parameters.

## Architecture

### 1. Local L2 Ledger Synchronizer

The engine creates an in-memory local order book per symbol:

1. Use public REST `/api/v3/depth` only for the initial snapshot.
2. Apply public WebSocket `symbol@depth@100ms` deltas as the update stream.
3. Maintain bids and asks locally in memory.
4. Detect sequence gaps so the consumer knows when a resync is required.

REST polling is not treated as a valid continuous L2 source.

### 2. Spoofing Filter

Large levels that appear and disappear in less than 100 ms are treated as transient spoof candidates. New large levels younger than the minimum rest time are excluded from liquidity and OFI calculations until confirmed.

The output records:

- `pending_spoof_level_count`
- `pending_spoof_notional_usd`
- `spoof_exclusion_count`
- `spoof_excluded_notional_usd`

### 3. Micro-Price

The builder calculates the micro-price:

```text
W_t = (V_bid * P_ask + V_ask * P_bid) / (V_bid + V_ask)
```

This is emitted as `micro_price` and `micro_price_deviation_bps`.

### 4. Multi-Tier Liquidity Density

The builder calculates bid and ask notional depth within 5, 10, and 50 bps of the mid price:

```text
Depth_bid(epsilon) = sum(price_i * qty_i) for bid levels within epsilon of mid
Depth_ask(epsilon) = sum(price_i * qty_i) for ask levels within epsilon of mid
```

The conservative `available_liquidity_usd` is the minimum of 10 bps bid/ask depth.

### 5. Multi-Level Exponential OFI

The builder calculates multi-level exponential OFI across the first 10 book levels:

```text
OFI_net = sum(exp(-lambda * (k - 1)) * OFI_k)
```

Output fields:

- `ofi_net_notional_usd`
- `ofi_score`
- `ofi_signal`
- `ofi_depth_levels_used`
- `ofi_exponential_decay_lambda`

## Output Artifact

Required output for r49.0-r1:

```text
memory/institutional_l2_ofi_review/r49_l2_ofi_liquidity_snapshot.csv
```

Required columns include:

```text
symbol
available_liquidity_usd
ofi_score
spread_bps
micro_price
bid_depth_10bps_usd
ask_depth_10bps_usd
proxy_used
```

## Consumers

This artifact feeds:

- Dynamic Sizing: liquidity depth controls proposed size limits.
- Cost-Drag Engine: replaces theoretical market impact liquidity with L2 liquidity.
- TCA: provides depth and spread context for slippage validation.
- OESM: provides review-only market/limit routing context.

## Governance

The step is public data only:

```text
private_endpoint_used=False
signed_request_used=False
account_endpoint_used=False
order_endpoint_used=False
api_key_required=False
paper_order_created=False
real_order_created=False
paper_trading_started=False
live_trading=False
runtime_parameters_published=False
```
