# r43.0-r1-r1 patch4 — Legacy r43 Test Contract Repair

This patch replaces only the legacy r43 shadow-validation runtime and adds a direct compatibility test.
It fixes the failed historical contract cases:

- `test_offline_mode_holds`: offline/public-network-false evidence must return `network_used=False` and `r43_passed=False`.
- `test_ready_with_valid_r42_source`: a ready/frozen controlled MICRO sizing r42 source with public evidence must return `network_used=True`, `r43_passed=True`, and `next_extended_paper_observation_allowed=True`.

Safety locks remain hard-false: no credentials, no private endpoint execution, no signed requests, no orders, no live trading, no activation, no runtime/config publish.
