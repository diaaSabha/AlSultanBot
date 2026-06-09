# r57.14 — Dynamic Regime Symbol-Matched Hedge Repair / No Activation

## Purpose
Repair the r57.12-r1 portfolio failure by converting the static portfolio into a diagnostic dynamic-regime, symbol-matched hedge design.

This step is **review/replay only**:

- No market fetch by r57.14.
- No API keys.
- No private endpoints.
- No signed requests.
- No order endpoints.
- No paper order request.
- No real orders.
- No live trading.
- No runtime activation.

## Source Failure
r57.12-r1 failed as a performance run even though lifecycle TTL was repaired:

- Position TTL = 5 cycles.
- Minimum close age = 2 cycles.
- Continuous refill = enabled.
- Closed positions = 614.
- Total session PnL = -2085.9466 USD.
- Total session R = -20.859466.

r57.13-r1 identified:

- Regime proxy = BULL_PROXY.
- BTC observed move = +2.631434%.
- Regime gate required for short entries.
- Dynamic hedge required.
- Symbol-matched hedge required.

## Layer 1 — Regime Detection Gate

Regime Score = f(BTC_momentum, funding_divergence, breadth)

### BTC Momentum Proxy

`M_btc = (P_btc_now - P_btc_MA20) / P_btc_MA20 * 100`

MA20 is reconstructed from the latest 20 BTC lifecycle price points available in the r57.12-r1 position artifacts.

### Funding Rate Divergence

Funding data is not present in the r57.12-r1 CSV artifacts. r57.14 records this explicitly and uses a neutral diagnostic fallback:

`F_div = 0.0`, source `UNAVAILABLE_NEUTRAL_PROXY`.

This is not fabricated funding data and is not a runtime classifier.

### Cross-Symbol Breadth

`B = (symbols_rising / total_symbols) * 100`

### Classifier

```python
def classify_regime(M_btc, F_div, B):
    bull_score = 0
    if M_btc > +0.5:   bull_score += 2
    if M_btc > +1.0:   bull_score += 1
    if F_div > +0.005: bull_score += 1
    if B > 60:         bull_score += 2

    bear_score = 0
    if M_btc < -0.5:   bear_score += 2
    if F_div < -0.005: bear_score += 1
    if B < 40:         bear_score += 2

    if bull_score >= 4: return "BULL"
    if bear_score >= 4: return "BEAR"
    return "RANGING"
```

## Layer 2 — Dynamic Budget Allocation

Base design:

- Total Risk Budget = 500 USD.
- BASE_SHORT = 300 USD.
- BASE_LONG = 200 USD.

Regime multipliers:

| Regime | SHORTx | LONGx | max positions |
|---|---:|---:|---:|
| BULL | 0.5 | 2.0 | 5 |
| RANGING | 1.0 | 1.0 | 5 |
| BEAR | 2.0 | 0.5 | 7 |

The concrete user-specified BULL allocation is preserved exactly as diagnostic/no-activation even where gross budget is above 500 USD:

- BTC LONG = 200 USD.
- SOL LONG = 100 USD.
- BNB LONG = 100 USD.
- BTC SHORT total = 100 USD.
- SOL SHORT total = 50 USD.
- BNB SHORT total = 50 USD.

## Layer 3 — Symbol-Matched Hedge Coverage

Coverage targets:

- BULL = 100%.
- RANGING = 50%.
- BEAR = 25%.

r57.13 empirical sensitivity:

- BTC short upside loss ≈ 200 USD per 1% up.
- BNB short upside loss ≈ 200 USD per 1% up.
- SOL short upside loss ≈ 200 USD per 1% up.

## Layer 4 — Circuit Breakers

- MAX_SESSION_LOSS = -5R.
- MAX_CYCLE_LOSS = -1R.
- Regime flip guard: no new entries in the flip cycle; confirm next cycle.
- Consecutive loss gate: 3 losing cycles => one cooling cycle and regime re-evaluation.

## Output Artifacts

- `r57_14_dynamic_regime_symbol_matched_hedge_repair_report.json`
- `r57_14_regime_classification.csv`
- `r57_14_dynamic_budget_allocation.csv`
- `r57_14_symbol_hedge_coverage.csv`
- `r57_14_integrated_replay.csv`
- `r57_14_circuit_breaker_events.csv`
- `r57_14_contract_review.json`

## Commands

```powershell
python tools/audit_r57_14_dynamic_regime_symbol_matched_hedge_repair.py
python -m unittest tests.test_dynamic_regime_symbol_matched_hedge_repair_r57_14
python -u -m data.dynamic_regime_symbol_matched_hedge_repair_r57_14 --overwrite --progress
python -m unittest discover -s tests
```
