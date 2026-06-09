# Mega Step r27.0 — Cost-Aware Exit + Reward/Risk Repair Mega-Pack

This step repairs the r26 observation problem: win rate was acceptable, but profit factor and net PnL were negative because fees/slippage consumed micro profits.

It adds:
- Cost floor gate
- Micro profit exit guard
- Winner breathing room
- ATR/noise buffer placeholder
- Staged trailing profile comparison
- Break-even only after fees/slippage
- Reward/risk profile comparison
- Before/after performance comparison
- Cost and exit attribution
- Repair blocker matrix

Safety boundaries:
- Paper runtime only.
- Virtual capital only.
- No real credentials.
- No API key activation.
- No private endpoints.
- No real signed requests.
- No external submit.
- No real orders.
- No live trading.


## r27.0 r1 Repair

Fixes a runtime AttributeError in `build_blockers()`:

- Removed invalid access to `metric.required_value`.
- Uses `metric.interpretation` as the blocker required/context field.
- Does not change safety boundaries.
- Does not enable credentials, private endpoints, orders, or live trading.


## r27.0 r2 — Reward/Risk Balance Repair + Candidate Freeze

r2 does not permanently activate the exit logic. It freezes the profitable logic as:

`BREATHING_ROOM_TRAILING_CANDIDATE_R27_R2`

Candidate status:
- Shadow-only.
- Not default runtime behavior.
- Not live-enabled.
- Requires multi-session public paper rerun.

Additional r2 controls:
- Profit factor threshold raised to 1.20.
- Average reward/risk ratio must be >= 0.95.
- Win rate must remain between 45% and 85% to avoid over-filtering.
- Loss compression added through early stop tightening.
- Minimum winner target added so winners are not micro-profit exits.


## r27.0 r2-r1 Repair

Fixes the r2 test failure where `cost_floor_rejection_count` could become zero.

The repair adds a limited cost-floor rejection gate:
- Rejects only the weakest low-quality / low-edge setups.
- Keeps enough losing trades in the sample for honest R:R testing.
- Preserves candidate shadow-only mode.
- Does not activate the candidate as default runtime behavior.
