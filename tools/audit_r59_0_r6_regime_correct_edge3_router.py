from pathlib import Path
import importlib.util
router_path = Path('data/adaptive_edge_router_r59_0.py')
failures = []
if not router_path.exists():
    failures.append('missing data/adaptive_edge_router_r59_0.py')
else:
    text = router_path.read_text(encoding='utf-8')
    for token in ['0.45.7.59-r59.0-r6','EDGE3_BLOCKED_IN_{regime}_MOVEMENT_TOO_SMALL_VS_COST','EDGE3_VOLATILITY_PULLBACK_ALLOWED_IN_{regime}','SIDEWAYS_ALLOW_ETH_FUNDING_SHORT_PRIMARY_EDGE','edge3_policy_contract','private_endpoint_used','real_order_submitted','live_trading']:
        if token not in text:
            failures.append(f'missing token: {token}')
    spec = importlib.util.spec_from_file_location('router', router_path)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    def edge3(regime): return [r for r in mod.route_edges(regime, 0.625) if r['edge_type'] == 'VOLATILITY_PULLBACK'][0]
    if edge3('SIDEWAYS')['allowed']: failures.append('Edge #3 must be BLOCKED in SIDEWAYS')
    if not edge3('HIGH_VOLATILITY')['allowed']: failures.append('Edge #3 must be ALLOWED in HIGH_VOLATILITY')
    if not edge3('BEAR')['allowed']: failures.append('Edge #3 must be ALLOWED in BEAR')
    if not edge3('EXTREME_BULL')['allowed']: failures.append('Edge #3 must be ALLOWED in EXTREME_BULL')
    eth_sideways = [r for r in mod.route_edges('SIDEWAYS', 0.625) if r['edge_type'] == 'FUNDING_SHORT'][0]
    if not eth_sideways['allowed']: failures.append('ETH funding short must remain ALLOWED in SIDEWAYS')
finding_count = 13
print('r59_0_r6_regime_correct_edge3_router_audit_status=' + ('PASS' if not failures else 'FAIL'))
print('version=0.45.7.59-r59.0-r6-audit')
print(f'finding_count={finding_count}')
print(f'pass_count={finding_count-len(failures)}')
print(f'fail_count={len(failures)}')
print(f'failures={failures}')
raise SystemExit(0 if not failures else 1)
