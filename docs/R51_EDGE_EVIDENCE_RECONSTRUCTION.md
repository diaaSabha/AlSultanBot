# r51.0 — Edge Evidence Reconstruction Pack / No Activation

## Purpose

r51.0 converts the r50 failure attribution into a controlled evidence-reconstruction pipeline. It does not approve trading. It fixes the measurement path that made r50 unable to prove edge:

1. Extended sample contract: 1,000,000 public aggTrades per symbol target.
2. Statistical sufficiency gate: 2,600 information bars per symbol/bar-family candidate and 200 replay trades per execution mode.
3. ATR SL/TP replay: replaces fixed 3-bar exit with review-only stop prices and RR=1.35 target.
4. Execution coverage diagnostics: taker diagnostic baseline and calibrated maker cancel guard.
5. r48 brain integration is explicitly deferred to r51.3 and is not faked inside r51.0.

## Governance

Hard locked:

- No private endpoints.
- No signed requests.
- No account endpoints.
- No order endpoints.
- No real orders.
- No paper orders.
- No paper start.
- No runtime parameter publishing.
- No grid search or threshold tuning.
- No XGBoost retraining.
- No sizing modification.

## Commands

### Audit package

```powershell
python tools/audit_r51_edge_evidence_reconstruction.py
```

### Unit test

```powershell
python -m unittest tests.test_edge_evidence_reconstruction_r51
```

### Optional smoke collection, public aggTrades only

```powershell
python -u -m data.extended_public_aggtrade_collection_r51 --overwrite-output --progress --smoke
```

### Full r51.0 collection target

```powershell
python -u -m data.extended_public_aggtrade_collection_r51 --overwrite-output --progress --target-trades-per-symbol 1000000 --max-pages-per-symbol 1100
```

### Edge evidence reconstruction replay

```powershell
python -u -m data.edge_evidence_reconstruction_r51 --overwrite-output --progress
```

## Expected decision logic

r51.0 can only pass review if:

- r50.5 attribution source is present.
- event rows are present.
- extended sample gate passes.
- at least one fixed execution diagnostic mode produces at least 200 trades.
- ATR SL/TP replay produces positive edge metrics after costs.

Even if review passes, paper start remains blocked. The next step remains r51.3 brain integration review or a further r51.1/r51.2 data/execution repair, depending on blockers.
