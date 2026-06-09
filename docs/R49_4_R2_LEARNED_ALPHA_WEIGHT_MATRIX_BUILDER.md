# r49.4-r2 — Learned Alpha Weight Matrix Builder

Scope: review-only learned alpha weight matrix generation for the strict Alpha Trigger.

This step is not a trading system, not an order router, not runtime publishing, and not paper start.

## Core modules

1. **Online Learning & Attribution Engine**
   - Learns after every closed information bar observation.
   - Compares predicted edge probability with the next information-bar outcome.
   - Records feature-level attribution rows for OFI, fractional differentiation, dollar-bar speed, and volatility compression.

2. **L1/L2 Regularization Guard**
   - Applies L2 shrinkage and L1 soft-thresholding during online gradient updates.
   - Can prune weak features to zero.

3. **Exponential Forgetting Factor**
   - Maintains recursive error state:
     `E_t = beta * E_{t-1} + (1 - beta) * (y_t - y_hat_t)^2`
   - Uses faster forgetting under higher NATR regimes.

4. **Matrix Versioning Compiler**
   - Produces versioned JSONL payloads.
   - Produces the strict CSV contract consumed by r49.4-r1.
   - Adds cryptographic hash and source bundle hash.

## Mathematical contract

```text
W_{t+1} = W_t - eta * grad(L(W_t)) - L2 * W_t - L1 * sign(W_t)
P_edge = sigmoid(W^T x + b)
softmax(w_i) = exp(w_i / tau) / sum_j exp(w_j / tau)
```

## Outputs

```text
memory\institutional_alpha_weights\r49_learned_weight_matrix.jsonl
memory\institutional_alpha_trigger_review\r49_alpha_weight_matrix.csv
memory\institutional_alpha_weights\r49_4_r2_alpha_learning_observations.csv
memory\institutional_alpha_weights\r49_4_r2_online_learning_attribution.csv
memory\institutional_alpha_weights\r49_4_r2_regularization_pruning_events.csv
memory\institutional_alpha_weights\r49_4_r2_alpha_weight_contract_audit.csv
```

## Safety locks

```text
No Static Weights
No Proxy Pass
No Runtime Publish
No Orders
No Paper Start
No Private Endpoints
No Signed Requests
No API Keys
```
