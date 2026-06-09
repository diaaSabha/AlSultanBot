# AlSultanBot r49.4-r1 — Strict Alpha Trigger + Portfolio State Snapshot Completion

Scope: **No Static Alpha Weights Pass / Full Snapshot Freeze / Real TTL Delta / Cross-Asset Exposure Aggregator / No Proxy Pass / No Runtime / No Orders / No Paper Start**.

## Alpha Trigger strict requirements

This step refuses to produce `r49_alpha_trigger_snapshot.csv` unless all of the following are present and schema-valid:

- Public L2/OFI aggregate snapshot: `memory/institutional_l2_ofi_review/r49_l2_ofi_liquidity_snapshot.csv`
- Full raw L2 depth freeze: `memory/institutional_l2_ofi_review/r49_l2_full_depth_snapshot.jsonl`
- TCA cost model with `tca_event_time_ms`
- r9 information-bar geometry candidates with `natr_source_event_time_ms`
- r9 full information-bar geometry rows
- Learned/regression alpha weight matrix: `memory/institutional_alpha_trigger_review/r49_alpha_weight_matrix.csv`

Static/default/hardcoded alpha weights are blockers. The full L2 bid/ask depth and full active information-bar state are embedded in the immutable alpha payload when a trigger is accepted.

The alpha score is:

`alpha_score = sigmoid(w_ofi * F_OFI + w_fracdiff * F_FracDiff + w_speed * F_Speed + w_volcomp * F_VolCompression + bias)`

The adaptive trigger threshold is:

`tau_t = max(trigger_min_threshold, tau_base + gamma_natr * NATR_t)`

The real TTL decay is:

`alpha_after_ttl = alpha_score * exp(-lambda * (processing_event_time_ms - alpha_event_time_ms))`

No fixed TTL shortcut is allowed.

## Portfolio State strict requirements

This step refuses to produce `r49_portfolio_state.csv` unless operator state and positions are present:

- `memory/institutional_portfolio_state_review/r49_portfolio_operator_state_input.csv`
- `memory/institutional_portfolio_state_review/r49_portfolio_positions.csv`

Portfolio beta, gross exposure, net beta exposure, open risk, maintenance margin, leverage, and allowed directions are computed from positions. Manual beta is not accepted as a shortcut.

Margin health:

`MHS = 1 - (sum(maintenance_margin_i) / total_equity)`

Drawdown penalty:

`DD = (high_water_mark - NAV) / high_water_mark`

`penalty = max(0, 1 - DD / MDD_limit)`

Risk-adjusted capital:

`allocated_capital = total_equity * R_base * penalty * MHS_factor`

## Safety boundaries

This step never creates orders, runtime parameters, account requests, private endpoint calls, paper trading, or live trading.
