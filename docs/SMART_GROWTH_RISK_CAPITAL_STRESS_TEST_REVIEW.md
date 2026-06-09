# Step r11.1 — Risk & Capital Stress Test Review

Review-only stress test for the Dynamic Risk & Capital Decision Layer.

## Scope

- Real Data Only
- Virtual Trader Only
- No Paper Execution
- No PaperBroker
- No Orders
- No API Key
- No Private Endpoints
- No Signed Requests
- No Live Trading
- No Leverage Activation

## Stress Scenarios

- Baseline control
- High volatility
- Low liquidity/spread proxy
- Loss streak
- Drawdown acceleration
- Portfolio heat spike
- Correlation cluster
- Kelly overpressure
- Combined shock

## Required Gates

- `risk_blocks_bad_conditions=True`
- `capital_reduces_under_stress=True`
- `drawdown_throttle_passed=True`
- `portfolio_heat_guard_passed=True`
- `kelly_cap_guard_passed=True`
- `risk_final_authority=True`
- `blocker_summary=[]`

## Next Step

If this review passes, proceed to Step r11.2 — Portfolio Exposure & Correlation Guard Review.
