# r49.1-r1 — Full L2 Depth Snapshot Freezer

## Scope

This Mega Step creates the missing full-depth L2 artifact required by r49.4-r1 strict alpha/portfolio snapshot completion:

```text
memory/institutional_l2_ofi_review/r49_l2_full_depth_snapshot.jsonl
```

The step is review-only. It does not create orders, does not use private endpoints, does not use API keys, does not start paper trading, and does not publish runtime parameters.

## Implemented modules

1. **Deep Book Aggregator**
   - Fetches public order-book depth from Binance public `/api/v3/depth`.
   - Requests at least 50 levels and freezes up to 50 bid and ask levels per symbol.

2. **Liquidity Density Mapper**
   - Computes bid/ask liquidity buckets within 5, 10, and 50 bps from the mid price.
   - Outputs both quantity and notional USD density.

3. **Asynchronous JSONL Serializer**
   - Uses a background queue writer to serialize full snapshots to JSONL without making the caller write synchronously.

4. **Order Book Imbalance**
   - Computes quantity-based OBI and notional-based OBI over the first 20 levels.

5. **Bid-Ask Spread**
   - Computes spread in price units and BPS relative to the mid price.

6. **Volume-Weighted Slippage Predictor**
   - Simulates buy and sell book sweeps for several notional sizes.
   - Computes fillability, VWAP price, slippage bps, and levels consumed.

7. **Cryptographic Snapshot Seal**
   - Each payload includes a SHA256 hash over its canonical JSON payload excluding the hash field.

## JSONL payload

Each line in `r49_l2_full_depth_snapshot.jsonl` contains:

```json
{
  "snapshot_id": "L2-ADAUSDT-1700000000300",
  "timestamp_ms": 1700000000300,
  "symbol": "ADAUSDT",
  "trigger_source": "DYNAMIC_SIZING_EVALUATION",
  "mid_price": 0.22,
  "micro_price": 0.22001,
  "spread_bps": 4.5,
  "order_book_imbalance": 0.12,
  "liquidity_density": {
    "bid_5bps_qty": 1000.0,
    "ask_5bps_qty": 900.0,
    "bid_5bps_usd": 220.0,
    "ask_5bps_usd": 198.0
  },
  "slippage_predictions": [],
  "l2_state": {
    "bids": [[0.2199, 1000.0]],
    "asks": [[0.2201, 900.0]]
  },
  "cryptographic_hash": "..."
}
```

## Strict behavior

The step blocks if:

- no symbols can be loaded from r9 geometry candidates and no explicit symbols are provided;
- public depth fetch fails;
- fewer than the minimum required depth levels are available;
- proxy data is used;
- contract audit checks fail.

## Outputs

```text
memory/institutional_l2_ofi_review/r49_l2_full_depth_snapshot.jsonl
memory/institutional_l2_ofi_review/r49_1_r1_full_l2_depth_snapshot_report.json
memory/institutional_l2_ofi_review/r49_1_r1_full_l2_depth_snapshot_summary.csv
memory/institutional_l2_ofi_review/r49_1_r1_l2_depth_vwap_slippage_predictions.csv
memory/institutional_l2_ofi_review/r49_1_r1_full_l2_depth_source_status.csv
memory/institutional_l2_ofi_review/r49_1_r1_full_l2_depth_contract_audit.csv
```

## Safety boundaries

```text
No private endpoints
No signed requests
No account endpoint
No order endpoint
No API key
No order intent
No paper order
No real order
No paper start
No live trading
No runtime publish
```


Hotfix note: fixture/offline runs with no explicit symbols are now isolated from project memory; missing fixture-local candidate source blocks correctly.
