from pathlib import Path
required = [
    Path('data/regime_gated_runner_v2_r59_0_r5.py'),
    Path('data/adaptive_edge_router_r59_0.py'),
    Path('tools/audit_r59_0_r5_stale_observation_resolution.py'),
    Path('tests/test_stale_observation_resolution_r59_0_r5.py'),
    Path('R59_0_R5_COMMANDS.txt'),
]
failures=[str(p) for p in required if not p.exists()]
text=Path('data/regime_gated_runner_v2_r59_0_r5.py').read_text(encoding='utf-8') if Path('data/regime_gated_runner_v2_r59_0_r5.py').exists() else ''
tokens=['CLOSED_NET_PROFIT_TARGET','CLOSED_STALE_MAX_TTL_LOSS_LIMIT','slot_freeze_protection_enabled','duplicate_open_prevention_enabled','open_unrealized_net_after_costs_pnl_usd','r59_0_r4_open_observations.csv','r59_0_r4_closed_observations.csv','r59_0_r4_cost_hold_ledger.csv','r59_0_r4_portfolio_pnl_timeseries.csv','MAX_TTL_REACHED_COST_NOT_COVERED_HOLD','real_order_submitted','live_trading']
for t in tokens:
    if t not in text: failures.append('missing token: '+t)
finding_count=len(required)+len(tokens)
print('r59_0_r5_stale_observation_resolution_audit_status=' + ('PASS' if not failures else 'FAIL'))
print('version=0.45.7.59-r59.0-r5-audit')
print(f'finding_count={finding_count}')
print(f'pass_count={finding_count-len(failures)}')
print(f'fail_count={len(failures)}')
print(f'failures={failures}')
raise SystemExit(0 if not failures else 1)
