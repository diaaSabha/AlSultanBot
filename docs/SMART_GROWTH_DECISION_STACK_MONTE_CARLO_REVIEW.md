# Step r10.4 — Decision Stack Monte Carlo / Noise Robustness Review

Scope: Real Data Only / Virtual Trader Only / No Paper Execution / No Orders.

This review evaluates whether the Smart Growth Decision Stack remains stable
when small deterministic noise is applied to decision score inputs. It does not
execute paper trades, submit orders, use API keys, call private endpoints, or
activate live trading.

## Inputs

- `memory/smart_growth_orchestrator_virtual_trader_review`
- `memory/smart_growth_decision_stack_walk_forward_review`

## Outputs

- `memory/smart_growth_decision_stack_monte_carlo_review/decision_stack_monte_carlo_review_report.json`
- `memory/smart_growth_decision_stack_monte_carlo_review/decision_stack_monte_carlo_runs.csv`
- `memory/smart_growth_decision_stack_monte_carlo_review/decision_stack_monte_carlo_decision_samples.csv`

## Success criteria

- `decision_stack_monte_carlo_status=DECISION_STACK_MONTE_CARLO_REVIEW_COMPLETED`
- `decision_stack_monte_carlo_decision=DECISION_STACK_MONTE_CARLO_REVIEW_READY_FOR_RISK_CAPITAL_LAYER`
- `monte_carlo_run_count >= 64`
- `monte_carlo_pass_share_percent >= 80`
- `candidate_survival_rate_created=True`
- `blocker_summary=[]`

## Governance

- No PaperBroker activation
- No paper execution
- No real orders
- No API key
- No private endpoints
- No live trading
