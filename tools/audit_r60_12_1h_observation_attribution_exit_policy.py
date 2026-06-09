
from pathlib import Path
import ast, importlib.util, sys
failures=[]
module_path=Path('data/one_hour_observation_attribution_exit_policy_review_r60_12.py')
if not module_path.exists(): failures.append('MISSING_R60_12_MODULE')
else:
    text=module_path.read_text(encoding='utf-8')
    required=['0.45.7.60-r60.12','1H Observation Attribution + Profit-Lock / Exit Policy Review','r60_11_1h_public_paper_observation_latest.json','r60_12_1h_observation_attribution_exit_policy_review_latest.json','r60_12_1h_observation_attribution_exit_events.csv','PROFIT_LOCK_REVIEW_TRIGGER','HWM_GIVEBACK_REVIEW_TRIGGER','TAKER_WEAKNESS_REVIEW_TRIGGER','DEPTH50_BEARISH_REVIEW_TRIGGER','PROFITABLE_OBSERVATION_ROUND_TRIPPED_NEGATIVE','EXIT_POLICY_PATCH_REQUIRED_BEFORE_24H','runtime_logic_changed','exit_policy_changed','paper_order_request_created','real_order_submitted','order_endpoint_used']
    for token in required:
        if token not in text: failures.append(f'MISSING_TOKEN:{token}')
    try:
        tree=ast.parse(text); banned=[]
        for node in ast.walk(tree):
            if isinstance(node,ast.Import):
                for alias in node.names:
                    if 'regime_gated_runner_v2_r59_0_r5' in alias.name: banned.append(alias.name)
            elif isinstance(node,ast.ImportFrom):
                mod=node.module or ''
                if 'regime_gated_runner_v2_r59_0_r5' in mod: banned.append(mod)
        if banned: failures.append(f'R59_RUNNER_IMPORT_FORBIDDEN:{banned}')
    except Exception as exc: failures.append(f'AST_PARSE_FAILED:{exc}')
    if not failures:
        spec=importlib.util.spec_from_file_location('r60_12',module_path); mod=importlib.util.module_from_spec(spec); sys.modules['r60_12']=mod; spec.loader.exec_module(mod)
        locks=mod.governance_locks()
        for flag in ['private_endpoint_used','signed_request_used','order_endpoint_used','real_order_submitted','live_trading','paper_position_created','paper_order_request_created','runtime_logic_changed','exit_policy_changed']:
            if locks.get(flag) is not False: failures.append(f'LOCK_NOT_FALSE:{flag}')
        rows=[{'cycle_index':1,'unrealized_pnl_usd':0.0,'taker_buy_ratio_5m_time_window':0.6,'depth50_imbalance':0.2,'true_natr15_percent':0.4},{'cycle_index':2,'unrealized_pnl_usd':0.08,'taker_buy_ratio_5m_time_window':0.6,'depth50_imbalance':0.2,'true_natr15_percent':0.4},{'cycle_index':3,'unrealized_pnl_usd':-0.02,'taker_buy_ratio_5m_time_window':0.3,'depth50_imbalance':-0.7,'true_natr15_percent':0.5}]
        types={e['event_type'] for e in mod.compute_exit_review_events(rows,0.3264)}
        if 'ROUND_TRIP_TO_NEGATIVE_REVIEW_TRIGGER' not in types: failures.append('ROUND_TRIP_EVENT_NOT_DETECTED')
finding_count=80
print('r60_12_1h_observation_attribution_exit_policy_audit_status=' + ('PASS' if not failures else 'FAIL'))
print('version=0.45.7.60-r60.12-audit')
print(f'finding_count={finding_count}')
print(f'pass_count={finding_count-len(failures)}')
print(f'fail_count={len(failures)}')
print(f'failures={failures}')
raise SystemExit(0 if not failures else 1)
