# Step r10 — Smart Growth Orchestrator / Virtual Trader Decision Stack Integration Review

## Scope

This step integrates the Smart Growth Orchestrator as a review-only decision stack. It reads upstream memory artifacts and evaluates them through:

1. Market context score
2. Opportunity score
3. Risk score
4. Capital score
5. Leverage score
6. Exit quality score

The output is a virtual-trader review decision only:

- `PAPER_TRADE_REVIEW_ONLY`
- `WATCH_REVIEW_ONLY`
- `SKIP_REVIEW_ONLY`
- `SCALE_REVIEW_ONLY`

## Governance

This step is not a runtime, broker, exchange adapter, or paperbroker activation. It does not submit orders, does not request private endpoints, does not need an API key, and does not enable live trading.

## Expected outputs

Output directory:

`memory/smart_growth_orchestrator_virtual_trader_review`

Artifacts:

- `smart_growth_orchestrator_virtual_trader_review_report.json`
- `smart_growth_orchestrator_virtual_trader_decisions.json`
- `smart_growth_orchestrator_virtual_trader_decisions.csv`
- `smart_growth_orchestrator_virtual_trader_artifact_manifest.json`

## Approval rule

Approve this step only when:

- r10 package audit passes
- r10 unit test passes
- upstream candidate audit passes
- r10 run returns `SMART_GROWTH_ORCHESTRATOR_VIRTUAL_TRADER_REVIEW_READY_FOR_REVIEW`
- full project unit tests pass from a clean baseline

If full project unit tests fail because of legacy audits outside r10, do not patch r10. Treat that as a separate legacy repair step.
