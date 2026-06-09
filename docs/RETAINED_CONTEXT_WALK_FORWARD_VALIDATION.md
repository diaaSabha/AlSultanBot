# CleanFull v0.45.4.2 — Non-Overlapping Walk-Forward Validation / Retained Context Only

This step validates only the retained calibrated context from v0.45.3.7 after v0.45.3.8 prep approval.

Scope:

- Source: retained events from `BREAKOUT_VOLUME_CONFIRMATION` only.
- Window policy: non-overlapping windows where `window_days == step_days`.
- Denominator: all windows, including zero-event windows.
- Zero-trade policy: zero-event windows are never rewarded.
- Runtime boundary: no strategy router, no paper broker, no order path, no live trading.
- Heavy backtest boundary: no full strategy backtest is executed.

This step also resolves the v0.45.3.8 reporting issue where `retained_context_family` may be blank by falling back to `best_context_family=BREAKOUT_VOLUME_CONFIRMATION` and recording the fallback source.
