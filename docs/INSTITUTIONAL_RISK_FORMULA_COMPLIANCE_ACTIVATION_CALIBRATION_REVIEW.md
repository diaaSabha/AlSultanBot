# Step r11.3 — Institutional Risk Formula Compliance + Activation Calibration Review

## Purpose

This step hard-enforces the institutional risk formulas requested for the Smart Growth Engine.

It is not a loose risk proxy. It must expose explicit formula fields.

## Required Formulas

### Dynamic Fractional Kelly

`K = W - ((1 - W) / R)`

Then:

`kelly_capped = min(max(K, 0), max_kelly_cap)`

`fractional_kelly = kelly_capped * kelly_fraction`

### Alpha Multiplier

`Allocated_Risk = Capital * (K * Fraction) * (OpScore / 100)`

### Asymmetric Drawdown Control

`Drawdown_Penalty = (Current_Equity / Peak_Equity) ** gamma`

### Volatility Parity Position Sizing

`Position_Size = Allocated_Risk_Amount / (sigma_current * Multiplier)`

### Correlation Rule

If correlation is above `0.70`, reduce by 50%.

If correlation is above `0.90`, veto.

## Required Output Fields

- win_probability_used
- reward_risk_used
- kelly_raw
- kelly_capped
- fractional_kelly
- opportunity_score_used
- alpha_adjusted_risk_amount
- current_equity
- peak_equity
- drawdown_gamma
- drawdown_penalty
- sigma_current
- volatility_multiplier
- volatility_adjusted_position_size
- portfolio_heat_before
- portfolio_heat_after
- correlation_score
- correlation_action
- final_activation_band

## Governance

- Real Data Only
- Virtual Trader Only
- No Paper Execution
- No PaperBroker
- No Orders
- No API key
- No Private Endpoints
- No Signed Requests
- No Live Trading
- No Leverage Activation
